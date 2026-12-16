"""
capture_baseline_and_gating_audit.py — Captures immutable baseline_before_optimization.json
and empirically evaluates baseline-relative Smart Gating features (FP / FN per class)
across real scanned sheets before ANY optimization is applied.
"""

from __future__ import annotations

import json
import os
import statistics
import subprocess
import sys
import time
from collections import Counter, defaultdict

import cv2
import numpy as np
import psutil

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
import django

django.setup()

import torch
from omr.api import _process_and_grade_image_file, _detect_template_from_sheet
from omr.providers.master_yolo_verifier import get_ai_hardware_status, set_ai_device
from omr.providers.opencv_omr import EMPTY_THRESHOLD, FILLED_THRESHOLD, MM_TO_INCH, OpenCVOMREngine
from submissions.models.Submission import Submission
from templates_engine.builder import TemplateBuilderService


def sample_gpu_util() -> dict:
    try:
        out = subprocess.check_output(
            [
                "nvidia-smi",
                "--query-gpu=utilization.gpu,utilization.memory,memory.used,memory.total",
                "--format=csv,noheader,nounits",
            ],
            text=True,
            timeout=2,
        ).strip()
        parts = [float(x.strip()) for x in out.split(",")]
        return {
            "gpu_util_pct": parts[0],
            "mem_ctrl_util_pct": parts[1],
            "nvidia_smi_vram_used_mb": parts[2],
            "nvidia_smi_vram_total_mb": parts[3],
        }
    except Exception:
        return {"gpu_util_pct": 0.0, "mem_ctrl_util_pct": 0.0, "nvidia_smi_vram_used_mb": 0.0, "nvidia_smi_vram_total_mb": 0.0}


def compute_bubble_reference_features(gray_crop_128x: np.ndarray, binary_safe_darkness: float) -> dict:
    """
    Extract printed-glyph-invariant features from the 1.28x bubble context crop:
      - inner_ring_ink: white annulus between center glyph (r in [0.38R, 0.76R]) where student fill/strokes pass
      - outer_ext_ink : exterior margin outside printed circle rim (r in [1.06R, 1.28R]) where X/slash arms protrude
      - p10_darkness  : darkest 10th-percentile grayscale drop
    """
    h, w = gray_crop_128x.shape[:2]
    if h < 12 or w < 12:
        return {"darkness": binary_safe_darkness, "annulus_ink": 0.0, "ext_ink": 0.0, "fill_otsu": 0.0}

    # Normalize local paper background (90th percentile = white paper brightness around bubble)
    bg = float(np.percentile(gray_crop_128x, 90))
    bg = max(bg, 60.0)
    # Ink map: pixels darker than local paper background by >= 32 gray levels (or 18% of bg)
    thr_drop = max(28.0, 0.16 * bg)
    ink_mask = (bg - gray_crop_128x.astype(np.float32)) >= thr_drop

    cy, cx = (h - 1) / 2.0, (w - 1) / 2.0
    # Remember crop is 1.28x of bubble box (so R_bubble ≈ min(h, w) / (2 * 1.28))
    r_bub = min(h, w) / (2.0 * 1.28)
    yy, xx = np.ogrid[:h, :w]
    rr = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / max(r_bub, 1.0)

    # Annulus between center printed digit (r <= 0.42) and printed circle rim (r ~ 0.86..1.04)
    ann_mask = (rr >= 0.44) & (rr <= 0.78)
    ext_mask = (rr >= 1.08) & (rr <= 1.27)
    core_mask = rr <= 0.80

    ann_ink = float(np.mean(ink_mask[ann_mask])) if np.any(ann_mask) else 0.0
    ext_ink = float(np.mean(ink_mask[ext_mask])) if np.any(ext_mask) else 0.0
    core_ink = float(np.mean(ink_mask[core_mask])) if np.any(core_mask) else 0.0

    return {
        "darkness": float(binary_safe_darkness),
        "annulus_ink": round(ann_ink, 4),
        "ext_ink": round(ext_ink, 4),
        "core_ink": round(core_ink, 4),
    }


def main():
    set_ai_device("gpu")
    hw = get_ai_hardware_status()
    engine = OpenCVOMREngine()
    _ = engine.ai_verifier  # pre-warm YOLO + ResNet

    # Target sheets: #112 (clean) and #109 (complex/16 ambiguous+crossed+half+multiple), plus extra real sheets for gating audit
    target_ids = [112, 109]
    extra_subs = list(
        Submission.objects.filter(exam__isnull=False, exam_version__isnull=False)
        .exclude(id__in=target_ids)
        .exclude(original_image="")
        .order_by("-id")[:6]
    )
    bench_subs = [Submission.objects.get(id=sid) for sid in target_ids if Submission.objects.filter(id=sid).exists()]
    audit_subs = bench_subs + [s for s in extra_subs if s.original_image and os.path.exists(s.original_image.path)]

    baseline_report = {
        "captured_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "hardware": hw,
        "sheets": {},
        "aggregate": {},
    }

    proc = psutil.Process(os.getpid())
    all_tot_ms = []
    all_gpu_utils = []
    all_cpu_utils = []

    print("=" * 84)
    print("  📌 STEP 1: CAPTURING IMMUTABLE BASELINE (baseline_before_optimization.json)")
    print("=" * 84)

    for sub in bench_subs:
        img_path = sub.original_image.path
        runs_data = []
        last_res = None

        # Warmup once
        _ = _process_and_grade_image_file(
            img_path,
            original_filename=os.path.basename(img_path),
            template_id="AUTO",
            exam_obj=sub.exam,
            render_annotated=False,
            store_annotated_on_disk=False,
        )

        for r in range(3):
            proc.cpu_percent(interval=None)
            t0 = time.perf_counter()
            res = _process_and_grade_image_file(
                img_path,
                original_filename=os.path.basename(img_path),
                template_id="AUTO",
                exam_obj=sub.exam,
                render_annotated=False,
                store_annotated_on_disk=False,
            )
            if torch.cuda.is_available():
                torch.cuda.synchronize()
            wall_ms = (time.perf_counter() - t0) * 1000.0
            cpu_pct = proc.cpu_percent(interval=None)
            gpu_snap = sample_gpu_util()
            timings = res.get("timings", {})
            runs_data.append({
                "wall_ms": round(wall_ms, 2),
                "timings": timings,
                "cpu_util_pct": round(cpu_pct, 1),
                "gpu_util_pct": gpu_snap["gpu_util_pct"],
                "pytorch_vram_mb": round(torch.cuda.memory_allocated(0) / (1024 * 1024), 1) if torch.cuda.is_available() else 0.0,
                "nvidia_smi_vram_mb": gpu_snap["nvidia_smi_vram_used_mb"],
            })
            all_tot_ms.append(wall_ms)
            all_gpu_utils.append(gpu_snap["gpu_util_pct"])
            all_cpu_utils.append(cpu_pct)
            last_res = res

        med_wall = statistics.median([x["wall_ms"] for x in runs_data])
        med_qr = statistics.median([x["timings"].get("qr_detect_ms", 0.0) for x in runs_data])
        med_read = statistics.median([x["timings"].get("read_ms", 0.0) for x in runs_data])
        med_align = statistics.median([x["timings"].get("alignment_ms", 0.0) for x in runs_data])
        med_crop = statistics.median([x["timings"].get("crop_ms", 0.0) for x in runs_data])
        med_ai = statistics.median([x["timings"].get("ai_inference_ms", 0.0) for x in runs_data])
        med_dec = statistics.median([x["timings"].get("decision_ms", 0.0) for x in runs_data])
        med_db = statistics.median([x["timings"].get("db_commit_ms", 0.0) for x in runs_data])
        cpu_prep_ms = round(med_read + med_qr + med_align + med_crop + med_dec, 2)

        # Freeze exact per-question ground truth decisions for 100% parity verification
        frozen_questions = [
            {
                "q": q.get("question_id"),
                "marked_choice": q.get("marked_choice"),
                "final_marked_choice": q.get("final_marked_choice"),
                "bubble_state": q.get("bubble_state"),
                "is_correct": q.get("is_correct"),
                "marks_awarded": q.get("marks_awarded"),
                "needs_review": q.get("needs_review"),
                "ai_results": q.get("ai_results"),
            }
            for q in (last_res.get("questions") or [])
        ]

        sheet_entry = {
            "submission_id": sub.id,
            "filename": os.path.basename(img_path),
            "seat_number": last_res.get("seat_number"),
            "version_code": last_res.get("version_code"),
            "score": last_res.get("score"),
            "max_score": last_res.get("max_score"),
            "total_correct": last_res.get("total_correct"),
            "total_wrong": last_res.get("total_wrong"),
            "total_empty": last_res.get("total_empty"),
            "status": last_res.get("status"),
            "median_metrics": {
                "wall_ms": round(med_wall, 2),
                "papers_per_sec": round(1000.0 / med_wall, 3),
                "cpu_preprocessing_ms": cpu_prep_ms,
                "qr_detect_ms": round(med_qr, 2),
                "alignment_ms": round(med_align, 2),
                "crop_ms": round(med_crop, 2),
                "ai_latency_ms": round(med_ai, 2),
                "db_latency_ms": round(med_db, 2),
                "gpu_util_pct": round(statistics.mean([x["gpu_util_pct"] for x in runs_data]), 1),
                "cpu_util_pct": round(statistics.mean([x["cpu_util_pct"] for x in runs_data]), 1),
                "pytorch_vram_mb": runs_data[-1]["pytorch_vram_mb"],
                "nvidia_smi_vram_mb": runs_data[-1]["nvidia_smi_vram_mb"],
            },
            "runs": runs_data,
            "frozen_questions": frozen_questions,
        }
        baseline_report["sheets"][str(sub.id)] = sheet_entry
        mm = sheet_entry["median_metrics"]
        print(
            f"  Sheet #{sub.id} ({sheet_entry['score']}/{sheet_entry['max_score']}) | "
            f"Wall={mm['wall_ms']}ms ({mm['papers_per_sec']} paper/s) | "
            f"CPU_Prep={mm['cpu_preprocessing_ms']}ms (QR/Tpl={mm['qr_detect_ms']}ms) | "
            f"AI={mm['ai_latency_ms']}ms | DB={mm['db_latency_ms']}ms | "
            f"GPU_Util={mm['gpu_util_pct']}% | VRAM={mm['pytorch_vram_mb']}MB (total proc {mm['nvidia_smi_vram_mb']}MB)"
        )

    mean_wall = statistics.mean([s["median_metrics"]["wall_ms"] for s in baseline_report["sheets"].values()])
    baseline_report["aggregate"] = {
        "mean_wall_ms": round(mean_wall, 2),
        "papers_per_sec": round(1000.0 / mean_wall, 3),
        "mean_gpu_util_pct": round(statistics.mean(all_gpu_utils), 1) if all_gpu_utils else 0.0,
        "mean_cpu_util_pct": round(statistics.mean(all_cpu_utils), 1) if all_cpu_utils else 0.0,
    }

    out_dir = os.path.join(BACKEND_DIR, "omr", "benchmarks")
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, "baseline_before_optimization.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(baseline_report, f, ensure_ascii=False, indent=2)
    print(f"\n  ✅ Saved immutable baseline to: {out_path}")

    # ── STEP 2: Empirical Bubble Feature Audit (FP / FN per class) ──
    print("\n" + "=" * 84)
    print("  🔬 STEP 2: EMPIRICAL BUBBLE FEATURE & THRESHOLD AUDIT ACROSS REAL BUBBLES")
    print("=" * 84)

    records = []  # each item: {gt_class, darkness, row_delta, group_delta, ann_delta, ext_ink, core_delta}
    for sub in audit_subs:
        img_path = sub.original_image.path
        det = _detect_template_from_sheet(img_path, "AUTO", exam_id=sub.exam_id)
        if not det[0]:
            continue
        td_raw = det[0].template_data
        tpl = td_raw if (isinstance(td_raw, dict) and "fiducial_marks" in td_raw and "mcq_questions" in td_raw) else TemplateBuilderService().build_from_designer_config(td_raw)
        if hasattr(tpl, "model_dump"):
            tpl = tpl.model_dump()
        mcq_qs = tpl.get("mcq_questions", [])
        img = cv2.imread(img_path)
        img_h, img_w = img.shape[:2]
        pw_mm = 210.0 if img_w >= img_h else 148.5
        scan_dpi = int(round(img_w / (pw_mm / MM_TO_INCH)))
        aligned = engine._align_image(img, tpl, scan_dpi)
        gray = cv2.cvtColor(aligned, cv2.COLOR_BGR2GRAY)
        block_size = max(min(int(scan_dpi / 3.5) | 1, 151), 31)
        binary = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, block_size, 8)
        ro, rp, ph = engine._compute_sheet_elastic_offsets(binary, mcq_qs, scan_dpi)

        sheet_rows = []
        all_crops = []
        all_refs = []
        for qi, q in enumerate(mcq_qs):
            ext = engine._extract_question_candidates(
                binary, gray, q["question_id"], q.get("choices", []), scan_dpi,
                filled_threshold=FILLED_THRESHOLD, empty_threshold=EMPTY_THRESHOLD,
                prior_offset=ro.get(qi, (0, 0)), row_pitch_px=rp.get(qi), precomputed_centers=ph.get(qi),
            )
            feats_by_ch = {}
            for ch_k, crop_im in ext["bubble_crops"].items():
                feats_by_ch[ch_k] = compute_bubble_reference_features(crop_im, ext["darkness_values"].get(ch_k, 0.0))
                all_crops.append(crop_im)
                all_refs.append((qi, ch_k))
            sheet_rows.append((q, ext, feats_by_ch))

        # Ground-truth from full Dual-AI + physical safeguards (current gold reference)
        preds = engine.ai_verifier.predict_batch(all_crops)
        preds_by_q = [{} for _ in mcq_qs]
        for (qi, ch_k), pr in zip(all_refs, preds):
            preds_by_q[qi][ch_k] = pr

        # Compute per-group sheet baseline (separate for 2-choice T/F vs 4-choice MCQ because ص/خ glyphs != 1/2/3/4!)
        group_min_dark = defaultdict(list)
        group_min_ann = defaultdict(list)
        group_min_core = defaultdict(list)
        for q, ext, feats_by_ch in sheet_rows:
            gkey = len(feats_by_ch)
            if feats_by_ch:
                group_min_dark[gkey].append(min(v["darkness"] for v in feats_by_ch.values()))
                group_min_ann[gkey].append(min(v["annulus_ink"] for v in feats_by_ch.values()))
                group_min_core[gkey].append(min(v["core_ink"] for v in feats_by_ch.values()))

        base_dark = {g: statistics.median(vals) for g, vals in group_min_dark.items() if vals}
        base_ann = {g: statistics.median(vals) for g, vals in group_min_ann.items() if vals}
        base_core = {g: statistics.median(vals) for g, vals in group_min_core.items() if vals}

        for qi, (q, ext, feats_by_ch) in enumerate(sheet_rows):
            fin = engine._finalize_question_result(
                extracted=ext, raw_ai_preds=preds_by_q[qi], choices=q.get("choices", []),
                answer_key={}, marks_per_q=1.0, marks_by_q={},
                filled_threshold=FILLED_THRESHOLD, empty_threshold=EMPTY_THRESHOLD,
                include_choice_crops="none",
            )
            gkey = len(feats_by_ch)
            row_min_d = min(v["darkness"] for v in feats_by_ch.values()) if feats_by_ch else 0.0
            row_min_a = min(v["annulus_ink"] for v in feats_by_ch.values()) if feats_by_ch else 0.0
            for ch_k, ft in feats_by_ch.items():
                # True bubble class: combine finalized ai_results AND raw CNN/YOLO non-empty signals (erased/half_filled/crossed)
                final_lbl = fin["ai_results"].get(ch_k, "empty")
                raw_pr = preds_by_q[qi].get(ch_k, {})
                raw_lbl = raw_pr.get("label", "empty")
                gt = final_lbl if final_lbl != "empty" else ("erased" if raw_lbl == "erased" and float(raw_pr.get("confidence", 0)) >= 0.75 else "empty")
                records.append({
                    "sub_id": sub.id,
                    "q": q["question_id"],
                    "ch": ch_k,
                    "gt": gt,
                    "darkness": ft["darkness"],
                    "group_delta": round(ft["darkness"] - base_dark.get(gkey, row_min_d), 4),
                    "row_delta": round(ft["darkness"] - row_min_d, 4),
                    "ann_ink": ft["annulus_ink"],
                    "ann_delta": round(ft["annulus_ink"] - base_ann.get(gkey, row_min_a), 4),
                    "ext_ink": ft["ext_ink"],
                    "core_delta": round(ft["core_ink"] - base_core.get(gkey, 0.0), 4),
                })

    cls_counts = Counter(r["gt"] for r in records)
    print(f"  Total Real Bubbles Audited: {len(records)} | Class Distribution: {dict(cls_counts)}")
    for cls_name in ["empty", "filled", "half_filled", "crossed", "erased", "ambiguous"]:
        sub_r = [r for r in records if r["gt"] == cls_name]
        if not sub_r:
            continue
        print(
            f"    [{cls_name:11s}] n={len(sub_r):4d} | "
            f"raw_dark=[{min(x['darkness'] for x in sub_r):.3f} .. {max(x['darkness'] for x in sub_r):.3f}] | "
            f"group_delta=[{min(x['group_delta'] for x in sub_r):.3f} .. {max(x['group_delta'] for x in sub_r):.3f}] | "
            f"ann_delta=[{min(x['ann_delta'] for x in sub_r):.3f} .. {max(x['ann_delta'] for x in sub_r):.3f}] | "
            f"ext_ink=[{min(x['ext_ink'] for x in sub_r):.3f} .. {max(x['ext_ink'] for x in sub_r):.3f}]"
        )

    # Evaluate candidate baseline-relative Smart Gating rules:
    # A bubble is sent to AI if (group_delta >= d_thr) OR (ann_delta >= a_thr) OR (ext_ink >= e_thr)
    print("\n  Candidate Baseline-Relative Gating Rules (Target: FN = 0 across ALL non-empty classes!):")
    candidates = [
        ("Legacy (darkness > 0.06)", lambda r: r["darkness"] > 0.06),
        ("Rule A (g_delta>=0.025 | ann_d>=0.025 | ext>=0.020)", lambda r: r["group_delta"] >= 0.025 or r["ann_delta"] >= 0.025 or r["ext_ink"] >= 0.020),
        ("Rule B (g_delta>=0.035 | ann_d>=0.030 | ext>=0.025)", lambda r: r["group_delta"] >= 0.035 or r["ann_delta"] >= 0.030 or r["ext_ink"] >= 0.025),
        ("Rule C (g_delta>=0.045 | ann_d>=0.035 | ext>=0.030)", lambda r: r["group_delta"] >= 0.045 or r["ann_delta"] >= 0.035 or r["ext_ink"] >= 0.030),
        ("Rule D (g_delta>=0.055 | ann_d>=0.040 | ext>=0.035)", lambda r: r["group_delta"] >= 0.055 or r["ann_delta"] >= 0.040 or r["ext_ink"] >= 0.035),
    ]
    for name, pred_fn in candidates:
        sent = [r for r in records if pred_fn(r)]
        skipped = [r for r in records if not pred_fn(r)]
        fp_empty = sum(1 for r in sent if r["gt"] == "empty")
        tn_empty = sum(1 for r in skipped if r["gt"] == "empty")
        fn_by_cls = Counter(r["gt"] for r in skipped if r["gt"] != "empty")
        fn_total = sum(fn_by_cls.values())
        filter_rate = (len(skipped) / max(1, len(records))) * 100.0
        empty_filter_rate = (tn_empty / max(1, cls_counts["empty"])) * 100.0
        print(
            f"    • {name:52s} -> Sent={len(sent):4d}/{len(records)} (Filtered {filter_rate:5.1f}% total, "
            f"{empty_filter_rate:5.1f}% of empty | FP_sent={fp_empty:3d} | FN_missed={fn_total:2d} {dict(fn_by_cls)})"
        )


if __name__ == "__main__":
    main()
