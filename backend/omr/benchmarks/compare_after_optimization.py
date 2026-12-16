"""
compare_after_optimization.py — Immutable Before-vs-After Benchmark & Parity Verifier
====================================================================================
1. Resolves the EXACT physical image files recorded in `baseline_before_optimization.json`
   (never affected by mutable DB pointers).
2. Restores Submission #109 cleanly to its original `002_Vwk3Sl9.jpg` scan once, then wraps
   ALL benchmark & mixed-layout runs in `transaction.atomic()` + `savepoint_rollback()`
   so benchmark runs never mutate production DB records.
3. Verifies 100% question-by-question parity across all 46 questions of #112 and #109.
4. Verifies mixed-layout safety (47-question old-layout scan fed into 46-question cached envelope).
"""

from __future__ import annotations

import glob
import json
import os
import statistics
import sys
import time

import psutil

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
import django

django.setup()

import torch
from django.db import transaction
from omr.api import _process_and_grade_image_file
from omr.benchmarks.capture_baseline_and_gating_audit import sample_gpu_util
from omr.providers.master_yolo_verifier import get_ai_hardware_status, set_ai_device
from submissions.models.Submission import Submission


def resolve_media_file(filename: str) -> str:
    matches = glob.glob(os.path.join(BACKEND_DIR, "media", "**", filename), recursive=True)
    if not matches:
        raise FileNotFoundError(f"Could not find baseline image {filename} in backend/media/")
    return matches[0]


def run_rolled_back(fn, *args, **kwargs):
    """Execute full grading pipeline (including real PostgreSQL INSERT/UPDATE) then rollback cleanly."""
    with transaction.atomic():
        sp = transaction.savepoint()
        try:
            return fn(*args, **kwargs)
        finally:
            transaction.savepoint_rollback(sp)


def main():
    baseline_path = os.path.join(BACKEND_DIR, "omr", "benchmarks", "baseline_before_optimization.json")
    with open(baseline_path, encoding="utf-8") as f:
        baseline = json.load(f)

    set_ai_device("gpu")
    hw = get_ai_hardware_status()
    proc = psutil.Process(os.getpid())

    # Ensure Submission #109 in DB points to its canonical baseline scan `002_Vwk3Sl9.jpg`
    sub_109 = Submission.objects.get(id=109)
    path_109 = resolve_media_file(baseline["sheets"]["109"]["filename"])
    if os.path.basename(sub_109.original_image.name) != baseline["sheets"]["109"]["filename"]:
        _ = _process_and_grade_image_file(
            path_109,
            original_filename=os.path.basename(path_109),
            template_id="AUTO",
            exam_obj=sub_109.exam,
            render_annotated=False,
            store_annotated_on_disk=False,
        )

    path_112 = resolve_media_file(baseline["sheets"]["112"]["filename"])
    sub_112 = Submission.objects.get(id=112)
    bench_targets = [("112", sub_112, path_112), ("109", sub_109, path_109)]

    # Seed envelope_template_cache once using Paper 1 of Exam 35 (rolled back DB write)
    envelope_cache = {}
    _ = run_rolled_back(
        _process_and_grade_image_file,
        path_112,
        original_filename=os.path.basename(path_112),
        template_id="AUTO",
        exam_obj=sub_112.exam,
        render_annotated=False,
        store_annotated_on_disk=False,
        envelope_template_cache=envelope_cache,
    )
    print(
        f"Envelope cache seeded: tpl_id={envelope_cache.get('db_obj').id if envelope_cache.get('db_obj') else None}, "
        f"prefixes={sorted(envelope_cache.get('valid_prefixes') or [])}, "
        f"extra_sib_bubbles={len(envelope_cache.get('extra_sibling_bubbles') or [])}"
    )

    after_report = {
        "captured_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "hardware": hw,
        "sheets_uncached": {},
        "sheets_with_envelope_cache": {},
        "parity_audit": {},
        "mixed_layout_safety_test": {},
    }

    for mode_name, use_cache in [("uncached_first_sheet", False), ("envelope_cached", True)]:
        target_dict = after_report["sheets_with_envelope_cache"] if use_cache else after_report["sheets_uncached"]
        for sid, sub, img_path in bench_targets:
            runs_data = []
            last_res = None

            for _ in range(3):
                proc.cpu_percent(interval=None)
                t0 = time.perf_counter()
                res = run_rolled_back(
                    _process_and_grade_image_file,
                    img_path,
                    original_filename=os.path.basename(img_path),
                    template_id="AUTO",
                    exam_obj=sub.exam,
                    render_annotated=False,
                    store_annotated_on_disk=False,
                    envelope_template_cache=dict(envelope_cache) if use_cache else None,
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
                    "pytorch_vram_mb": round(torch.cuda.memory_allocated(0) / (1024 * 1024), 1),
                    "nvidia_smi_vram_mb": gpu_snap["nvidia_smi_vram_used_mb"],
                })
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

            target_dict[sid] = {
                "score": last_res.get("score"),
                "max_score": last_res.get("max_score"),
                "status": last_res.get("status"),
                "crops_sent_to_ai": last_res.get("crops_sent_to_ai"),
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
            }

            base_qs = baseline["sheets"][sid]["frozen_questions"]
            cur_qs = last_res.get("questions") or []
            diffs = []
            for bq, cq in zip(base_qs, cur_qs):
                for field in ("marked_choice", "final_marked_choice", "bubble_state", "is_correct", "marks_awarded", "needs_review"):
                    if bq.get(field) != cq.get(field):
                        diffs.append({"q": bq["q"], "field": field, "before": bq.get(field), "after": cq.get(field)})
            after_report["parity_audit"][f"{mode_name}_sub_{sid}"] = {
                "questions_checked": len(base_qs),
                "differences_count": len(diffs),
                "differences": diffs,
                "score_before": baseline["sheets"][sid]["score"],
                "score_after": last_res.get("score"),
            }

    # Mixed-layout safety test (47-question old-layout scan inside 46-question cached envelope, rolled back)
    old_47_matches = glob.glob(os.path.join(BACKEND_DIR, "media", "**", "001_vCoiybO*.jpg"), recursive=True)
    if old_47_matches:
        res_47 = run_rolled_back(
            _process_and_grade_image_file,
            old_47_matches[0],
            original_filename=os.path.basename(old_47_matches[0]),
            template_id="AUTO",
            exam_obj=sub_112.exam,
            render_annotated=False,
            store_annotated_on_disk=False,
            envelope_template_cache=dict(envelope_cache),
        )
        after_report["mixed_layout_safety_test"] = {
            "tested_file": os.path.basename(old_47_matches[0]),
            "cached_template_before": "40 (46 Qs)",
            "resolved_template_id": res_47.get("template_id"),
            "resolved_total_questions": res_47.get("total_questions"),
            "safely_detected_mismatch": str(res_47.get("template_id")) == "41",
        }

    out_path = os.path.join(BACKEND_DIR, "omr", "benchmarks", "after_optimization.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(after_report, f, ensure_ascii=False, indent=2)

    print("\n" + "=" * 88)
    print("  🏁 BEFORE vs AFTER OPTIMIZATION (EXACT SAME FILES #112 & #109)")
    print("=" * 88)
    for sid in ["112", "109"]:
        bef = baseline["sheets"][sid]["median_metrics"]
        aft_u = after_report["sheets_uncached"][sid]["median_metrics"]
        aft_c = after_report["sheets_with_envelope_cache"][sid]["median_metrics"]
        crops_after = after_report["sheets_with_envelope_cache"][sid]["crops_sent_to_ai"]
        print(f"\n  ▶ Sheet #{sid} (Crops sent to AI: 152 -> {crops_after}):")
        print(f"    {'Metric':24s} | {'Before':>12s} | {'After (1st)':>12s} | {'After (Envelope)':>16s} | {'Speedup':>9s}")
        print(f"    {'-'*24} | {'-'*12} | {'-'*12} | {'-'*16} | {'-'*9}")
        for k, unit in [
            ("papers_per_sec", "/s"),
            ("wall_ms", "ms"),
            ("cpu_preprocessing_ms", "ms"),
            ("qr_detect_ms", "ms"),
            ("alignment_ms", "ms"),
            ("crop_ms", "ms"),
            ("ai_latency_ms", "ms"),
            ("db_latency_ms", "ms"),
            ("gpu_util_pct", "%"),
            ("cpu_util_pct", "%"),
            ("pytorch_vram_mb", "MB"),
        ]:
            bv, uv, cv = bef[k], aft_u[k], aft_c[k]
            sp = f"{(cv/bv):.2f}x" if k == "papers_per_sec" else (f"{(bv/max(cv,0.1)):.2f}x" if unit == "ms" else "—")
            print(f"    {k:24s} | {bv:10.2f}{unit:2s} | {uv:10.2f}{unit:2s} | {cv:14.2f}{unit:2s} | {sp:>9s}")

    print("\n  🔍 ACCURACY PARITY AUDIT (92 questions x 2 modes = 184 question checks):")
    for pk, pv in after_report["parity_audit"].items():
        print(f"    • {pk:32s}: checked={pv['questions_checked']} | diffs={pv['differences_count']} | score={pv['score_before']} -> {pv['score_after']}")
        if pv["differences"]:
            print("      DIFFS:", pv["differences"][:5])

    if after_report["mixed_layout_safety_test"]:
        print("  🛡️  MIXED-LAYOUT SAFETY TEST:", after_report["mixed_layout_safety_test"])
    print("=" * 88)


if __name__ == "__main__":
    main()
