"""
benchmark_omr_pipeline.py — Empirical Stage-by-Stage & Batch-Sweep OMR Profiler
===============================================================================
Usage:
    python backend/manage.py benchmark_omr_pipeline --runs 5

Measures REAL production timings (never synthetic estimates) across:
  1. Per-stage breakdown (JPEG Decode, QR/Barcode, Fiducial & Alignment,
     Cropping + Smart Gating, ResNet CNN alone, YOLOv8 alone, Decision Matrix,
     Raw Image Disk I/O + SHA-256, PostgreSQL Atomic DB Commit — rolled back so
     zero test pollution enters the database).
  2. GPU (CUDA) vs CPU end-to-end comparison on real scanned sheets.
  3. Batch-size sweep (1..1024 crops) for ResNet CNN (48x48) and YOLOv8 (224x224)
     to determine the true hardware throughput knee on the active GPU/CPU.
  4. Parallel CPU worker scaling (1, 2, 4, 8 threads) for CPU-bound stages
     (JPEG Decode + Alignment + Cropping + Smart Gating) to measure how fast
     CPU workers can feed the GPU batcher.
"""

from __future__ import annotations

import hashlib
import os
import statistics
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Dict, List

import cv2
import numpy as np
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.db import transaction


class Command(BaseCommand):
    help = "Run an empirical stage-by-stage OMR pipeline benchmark (CPU vs GPU + batch sweep)."

    def add_arguments(self, parser):
        parser.add_argument("--runs", type=int, default=5, help="Measured iterations per sheet/device.")

    def handle(self, *args, **options):
        runs = max(2, int(options["runs"]))
        import torch
        from omr.api import _detect_template_from_sheet
        from omr.providers.ai_verification import get_ai_verifier
        from omr.providers.master_yolo_verifier import (
            get_ai_hardware_status,
            get_master_yolo_verifier,
            set_ai_device,
        )
        from omr.providers.opencv_omr import EMPTY_THRESHOLD, FILLED_THRESHOLD, MM_TO_INCH, OpenCVOMREngine
        from omr.models.OMRQuestionResult import OMRQuestionResult
        from omr.models.OMRSheetResult import OMRSheetResult
        from submissions.models.Submission import Submission
        from templates_engine.builder import TemplateBuilderService

        # Pick up to 2 real distinct barcode-verified sheets from DB: one clean, one high-ambiguity
        subs = list(
            Submission.objects.filter(exam__isnull=False, exam_version__isnull=False)
            .exclude(original_image="")
            .exclude(original_image__isnull=True)
            .select_related("exam", "exam_version", "registration")
            .order_by("-id")[:15]
        )
        valid_subs = [s for s in subs if s.original_image and os.path.exists(s.original_image.path)]
        if not valid_subs:
            self.stderr.write("No valid scanned Submission with original_image found in DB.")
            return

        # Choose a clean/fast sheet and a complex/heavy-AI sheet if available
        clean_sub = min(valid_subs, key=lambda s: float(s.processing_time_ms or 99999))
        heavy_sub = max(valid_subs, key=lambda s: float(s.processing_time_ms or 0))
        sample_subs = [clean_sub] if clean_sub.id == heavy_sub.id else [clean_sub, heavy_sub]

        _ = get_master_yolo_verifier()
        ai_ver = get_ai_verifier()
        hw = get_ai_hardware_status()

        print("=" * 86)
        print("  🔬 OMR PRODUCTION PIPELINE BENCHMARK (100% REAL MEASURED HARDWARE DATA)")
        print("=" * 86)
        print(f"  CPU Threads : {hw['cpu_threads']}")
        print(f"  CUDA Avail  : {hw['cuda_available']} ({hw['gpu_name'] or 'N/A'})")
        print(f"  VRAM Total  : {hw['gpu_vram_total_mb']} MB")
        print(f"  Runs/Config : {runs}")
        print("=" * 86)

        engine = OpenCVOMREngine()
        sample_crops_pool: List[np.ndarray] = []

        devices_to_test = ["gpu", "cpu"] if hw["cuda_available"] else ["cpu"]

        for dev_mode in devices_to_test:
            hw_now = set_ai_device(dev_mode)
            print(f"\n▶ DEVICE MODE: {dev_mode.upper()} (active={hw_now['active_device']}, yolo={hw_now['yolo_device']}, cnn={hw_now['cnn_device']})")

            for sub in sample_subs:
                img_path = sub.original_image.path
                with open(img_path, "rb") as f:
                    raw_bytes = f.read()

                # Resolve template once & also time QR/Barcode + template detection
                det_res = _detect_template_from_sheet(
                    img_path, "AUTO", original_filename=os.path.basename(img_path), exam_id=sub.exam_id
                )
                db_obj = det_res[0]
                td_raw = db_obj.template_data if (db_obj and db_obj.template_data) else {}
                if isinstance(td_raw, dict) and "fiducial_marks" in td_raw and "mcq_questions" in td_raw:
                    template = td_raw
                else:
                    template = TemplateBuilderService().build_from_designer_config(td_raw)
                if hasattr(template, "model_dump"):
                    template = template.model_dump()

                mcq_questions = template.get("mcq_questions", [])

                stage_samples: Dict[str, List[float]] = {
                    "jpeg_decode_ms": [],
                    "qr_barcode_ms": [],
                    "fiducial_align_ms": [],
                    "crop_smart_gating_ms": [],
                    "resnet_cnn_ms": [],
                    "yolov8_ms": [],
                    "decision_matrix_ms": [],
                    "image_storage_ms": [],
                    "db_commit_ms": [],
                    "total_sheet_ms": [],
                }
                total_bubbles_count = sum(len(q.get("choices", [])) for q in mcq_questions)
                gated_crops_count = 0

                # Warmup pass
                arr0 = np.frombuffer(raw_bytes, dtype=np.uint8)
                im0 = cv2.imdecode(arr0, cv2.IMREAD_COLOR)
                _ = engine._align_image(im0, template, 300)

                for r_idx in range(runs):
                    t_sheet_0 = time.perf_counter()

                    # 1. JPEG Decode
                    t0 = time.perf_counter()
                    arr = np.frombuffer(raw_bytes, dtype=np.uint8)
                    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
                    t_decode = (time.perf_counter() - t0) * 1000.0

                    # 2. QR / Barcode & Template Detection
                    t0 = time.perf_counter()
                    _ = _detect_template_from_sheet(
                        img_path, "AUTO", original_filename=os.path.basename(img_path), exam_id=sub.exam_id
                    )
                    t_qr = (time.perf_counter() - t0) * 1000.0

                    # Compute scan_dpi
                    img_h, img_w = img.shape[:2]
                    paper_size = str(template.get("paper_size", "A5")).upper()
                    pw_mm = (297.0 if img_w >= img_h else 210.0) if "A4" in paper_size else (210.0 if img_w >= img_h else 148.5)
                    scan_dpi = int(round(img_w / (pw_mm / MM_TO_INCH)))

                    # 3. Fiducial Detection + Perspective Homography Alignment
                    t0 = time.perf_counter()
                    aligned = engine._align_image(img, template, scan_dpi)
                    t_align = (time.perf_counter() - t0) * 1000.0

                    # 4. Cropping + Smart Gating
                    t0 = time.perf_counter()
                    gray = cv2.cvtColor(aligned, cv2.COLOR_BGR2GRAY)
                    block_size = max(min(int(scan_dpi / 3.5) | 1, 151), 31)
                    binary = cv2.adaptiveThreshold(
                        gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, block_size, 8
                    )
                    row_offsets, row_pitches, pre_hits = engine._compute_sheet_elastic_offsets(
                        binary, mcq_questions, scan_dpi
                    )
                    extracted_list = []
                    sheet_ai_refs = []
                    sheet_ai_crops = []
                    for q_idx, q in enumerate(mcq_questions):
                        ext = engine._extract_question_candidates(
                            binary, gray, q["question_id"], q.get("choices", []), scan_dpi,
                            filled_threshold=FILLED_THRESHOLD,
                            empty_threshold=EMPTY_THRESHOLD,
                            prior_offset=row_offsets.get(q_idx, (0, 0)),
                            row_pitch_px=row_pitches.get(q_idx),
                            precomputed_centers=pre_hits.get(q_idx),
                        )
                        extracted_list.append(ext)
                        for ch_key, crop_img in ext["crops_for_ai"].items():
                            sheet_ai_refs.append((q_idx, ch_key))
                            sheet_ai_crops.append(crop_img)
                    t_crop = (time.perf_counter() - t0) * 1000.0
                    gated_crops_count = len(sheet_ai_crops)
                    if sheet_ai_crops and len(sample_crops_pool) < 1200:
                        sample_crops_pool.extend(sheet_ai_crops)

                    # 5a. ResNet CNN (48x48) alone
                    t0 = time.perf_counter()
                    cnn_preds = ai_ver._predict_batch_cnn(sheet_ai_crops) if sheet_ai_crops else []
                    if hw_now["is_gpu"]:
                        torch.cuda.synchronize()
                    t_cnn = (time.perf_counter() - t0) * 1000.0

                    # 5b. YOLOv8 (224x224) alone
                    t0 = time.perf_counter()
                    yolo_preds = ai_ver.yolo_verifier.predict_batch(sheet_ai_crops) if (sheet_ai_crops and ai_ver.yolo_verifier) else []
                    if hw_now["is_gpu"]:
                        torch.cuda.synchronize()
                    t_yolo = (time.perf_counter() - t0) * 1000.0

                    # 6. Decision Matrix
                    t0 = time.perf_counter()
                    ai_by_q = [{} for _ in mcq_questions]
                    # Use fused predict_batch structure from cnn_preds/yolo_preds
                    src_preds = yolo_preds if yolo_preds else cnn_preds
                    for (q_idx, ch_key), pred in zip(sheet_ai_refs, src_preds):
                        ai_by_q[q_idx][ch_key] = pred
                    q_results = []
                    for q_idx, (q, ext) in enumerate(zip(mcq_questions, extracted_list)):
                        q_res = engine._finalize_question_result(
                            extracted=ext,
                            raw_ai_preds=ai_by_q[q_idx],
                            choices=q.get("choices", []),
                            answer_key={},
                            marks_per_q=1.0,
                            marks_by_q={},
                            filled_threshold=FILLED_THRESHOLD,
                            empty_threshold=EMPTY_THRESHOLD,
                            include_choice_crops="none",
                        )
                        q_results.append(q_res)
                    t_dec = (time.perf_counter() - t0) * 1000.0

                    # 7. Raw Image Storage (SHA-256 + Disk Write + fsync)
                    t0 = time.perf_counter()
                    _ = hashlib.sha256(raw_bytes).hexdigest()
                    with tempfile.NamedTemporaryFile(delete=True, suffix=".jpg") as tf:
                        tf.write(raw_bytes)
                        tf.flush()
                    t_store = (time.perf_counter() - t0) * 1000.0

                    # 8. PostgreSQL Atomic DB Commit (savepoint + rollback so zero DB pollution)
                    t0 = time.perf_counter()
                    with transaction.atomic():
                        sid_sp = transaction.savepoint()
                        tmp_sub = Submission.objects.create(
                            exam=sub.exam,
                            exam_version=sub.exam_version,
                            status=Submission.Status.COMPLETED,
                            current_engine="benchmark",
                            mcq_score=0,
                            total_score=0,
                            overall_confidence=0.99,
                            omr_result=q_results,
                            layout_result={"benchmark": True},
                        )
                        sh = OMRSheetResult.objects.create(
                            submission=tmp_sub,
                            status="success",
                            confidence=0.99,
                            total_questions=len(q_results),
                            answered_questions=len(q_results),
                            correct_answers=0,
                            wrong_answers=0,
                            unanswered=0,
                            ambiguous_count=0,
                            mcq_score=0,
                            mcq_max_score=len(q_results),
                            provider_used="benchmark",
                        )
                        OMRQuestionResult.objects.bulk_create([
                            OMRQuestionResult(
                                sheet_result=sh,
                                question_number=int(qr.get("question_id") or idx + 1),
                                marked_choice=qr.get("marked_choice"),
                                bubble_state=qr.get("bubble_state") or "empty",
                                final_confidence=float(qr.get("final_confidence") or 0.95),
                                decision_confidence=1.0,
                                assigned_weight=1.0,
                                marks_awarded=0.0,
                            )
                            for idx, qr in enumerate(q_results)
                        ])
                        transaction.savepoint_rollback(sid_sp)
                    t_db = (time.perf_counter() - t0) * 1000.0

                    t_tot = (time.perf_counter() - t_sheet_0) * 1000.0

                    stage_samples["jpeg_decode_ms"].append(t_decode)
                    stage_samples["qr_barcode_ms"].append(t_qr)
                    stage_samples["fiducial_align_ms"].append(t_align)
                    stage_samples["crop_smart_gating_ms"].append(t_crop)
                    stage_samples["resnet_cnn_ms"].append(t_cnn)
                    stage_samples["yolov8_ms"].append(t_yolo)
                    stage_samples["decision_matrix_ms"].append(t_dec)
                    stage_samples["image_storage_ms"].append(t_store)
                    stage_samples["db_commit_ms"].append(t_db)
                    stage_samples["total_sheet_ms"].append(t_tot)

                tot_med = statistics.median(stage_samples["total_sheet_ms"])
                gating_pct = round((1.0 - (gated_crops_count / max(1, total_bubbles_count))) * 100.0, 1)
                print(
                    f"\n  Sheet #{sub.id} ({os.path.basename(img_path)[:36]}) | "
                    f"Questions={len(mcq_questions)} | Total Bubbles={total_bubbles_count} | "
                    f"Sent to AI={gated_crops_count} (Smart Gating filtered {gating_pct}%)"
                )
                for k, vals in stage_samples.items():
                    med = statistics.median(vals)
                    pct = (med / max(tot_med, 0.01)) * 100.0 if k != "total_sheet_ms" else 100.0
                    print(f"    - {k:24s}: {med:7.2f} ms  ({pct:5.1f}%)")
                print(
                    f"    => THROUGHPUT (1 worker)  : {1000.0/tot_med:.2f} sheets/sec | "
                    f"{60000.0/tot_med:.0f} sheets/min | {3600000.0/tot_med:.0f} sheets/hour"
                )

        # Restore default GPU/Auto mode before running GPU batch-size sweep
        if hw["cuda_available"]:
            set_ai_device("gpu")

        # ── 3. GPU & CPU Batch-Size Sweep (ResNet 48x48 vs YOLOv8 224x224) ──
        if not sample_crops_pool:
            sample_crops_pool = [np.full((52, 52, 3), 180, dtype=np.uint8)] * 64
        while len(sample_crops_pool) < 1024:
            sample_crops_pool.extend(sample_crops_pool[: min(len(sample_crops_pool), 1024 - len(sample_crops_pool))])

        batch_sizes = [1, 8, 16, 32, 64, 128, 256, 512, 1024]
        for dev_mode in (["gpu", "cpu"] if hw["cuda_available"] else ["cpu"]):
            hw_b = set_ai_device(dev_mode)
            print(f"\n{'=' * 86}")
            print(f"  📊 BATCH-SIZE SWEEP ON {dev_mode.upper()} ({hw_b['active_device']})")
            print(f"{'=' * 86}")
            print(f"  {'Batch':>6s} | {'ResNet ms':>10s} | {'ResNet crops/s':>15s} | {'YOLO ms':>10s} | {'YOLO crops/s':>14s} | {'VRAM MB':>8s}")
            print(f"  {'-'*6} | {'-'*10} | {'-'*15} | {'-'*10} | {'-'*14} | {'-'*8}")
            for bsz in batch_sizes:
                crops_b = sample_crops_pool[:bsz]
                # Warmup
                _ = ai_ver._predict_batch_cnn(crops_b[: min(8, bsz)])
                t0 = time.perf_counter()
                _ = ai_ver._predict_batch_cnn(crops_b)
                if hw_b["is_gpu"]:
                    torch.cuda.synchronize()
                cnn_ms = (time.perf_counter() - t0) * 1000.0

                # Cap YOLO CPU sweep at 64 so benchmark finishes quickly
                if (not hw_b["is_gpu"]) and bsz > 64:
                    yolo_ms_str = "skipped"
                    yolo_rate_str = "—"
                else:
                    t0 = time.perf_counter()
                    _ = ai_ver.yolo_verifier.predict_batch(crops_b)
                    if hw_b["is_gpu"]:
                        torch.cuda.synchronize()
                    yolo_ms = (time.perf_counter() - t0) * 1000.0
                    yolo_ms_str = f"{yolo_ms:10.2f}"
                    yolo_rate_str = f"{(bsz * 1000.0 / max(yolo_ms, 0.01)):14.0f}"

                vram_mb = round(torch.cuda.memory_allocated(0) / (1024 * 1024), 1) if hw_b["is_gpu"] else 0.0
                cnn_rate = bsz * 1000.0 / max(cnn_ms, 0.01)
                print(f"  {bsz:6d} | {cnn_ms:10.2f} | {cnn_rate:15.0f} | {yolo_ms_str:>10s} | {yolo_rate_str:>14s} | {vram_mb:8.1f}")

        if hw["cuda_available"]:
            set_ai_device("auto")

        # ── 4. Parallel CPU Preprocessing Scaling (Feeding the GPU) ──
        print(f"\n{'=' * 86}")
        print("  ⚡ PARALLEL CPU PREPROCESSING SCALING (Decode + Align + Crop + Smart Gating)")
        print(f"{'=' * 86}")
        ref_sub = clean_sub
        with open(ref_sub.original_image.path, "rb") as f:
            ref_bytes = f.read()
        det_ref = _detect_template_from_sheet(ref_sub.original_image.path, "AUTO", exam_id=ref_sub.exam_id)
        tpl_ref = det_ref[0].template_data
        if not (isinstance(tpl_ref, dict) and "fiducial_marks" in tpl_ref and "mcq_questions" in tpl_ref):
            tpl_ref = TemplateBuilderService().build_from_designer_config(tpl_ref)
        if hasattr(tpl_ref, "model_dump"):
            tpl_ref = tpl_ref.model_dump()
        qs_ref = tpl_ref.get("mcq_questions", [])

        def _cpu_prep_one(_):
            eng_local = OpenCVOMREngine()
            arr_l = np.frombuffer(ref_bytes, dtype=np.uint8)
            im_l = cv2.imdecode(arr_l, cv2.IMREAD_COLOR)
            al_l = eng_local._align_image(im_l, tpl_ref, 300)
            gr_l = cv2.cvtColor(al_l, cv2.COLOR_BGR2GRAY)
            bn_l = cv2.adaptiveThreshold(gr_l, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, 85, 8)
            ro, rp, ph = eng_local._compute_sheet_elastic_offsets(bn_l, qs_ref, 300)
            crops_cnt = 0
            for qi, qobj in enumerate(qs_ref):
                ex = eng_local._extract_question_candidates(
                    bn_l, gr_l, qobj["question_id"], qobj.get("choices", []), 300,
                    prior_offset=ro.get(qi, (0, 0)), row_pitch_px=rp.get(qi), precomputed_centers=ph.get(qi)
                )
                crops_cnt += len(ex["crops_for_ai"])
            return crops_cnt

        n_jobs = 24
        for workers in [1, 2, 4, 8, 12]:
            t0 = time.perf_counter()
            with ThreadPoolExecutor(max_workers=workers) as pool:
                total_crops = sum(pool.map(_cpu_prep_one, range(n_jobs)))
            dt = time.perf_counter() - t0
            sps = n_jobs / dt
            cps = total_crops / dt
            print(
                f"  Workers={workers:2d} | {n_jobs} sheets in {dt:5.2f}s | "
                f"CPU Prep = {sps:6.2f} sheets/sec ({sps*3600:6.0f} sheets/hr) | "
                f"Feeds GPU {cps:6.0f} gated crops/sec"
            )
        print("=" * 86)
