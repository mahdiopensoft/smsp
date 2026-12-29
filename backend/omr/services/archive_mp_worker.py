"""Isolated GIL-free multiprocessing archive grading worker.

Spawns `fork` CPU prep workers BEFORE initializing CUDA in the parent process
(100% deadlock-free, zero Python GIL contention with Django/Daphne runserver).
Usage: python -m omr.services.archive_mp_worker <spec_json_path> <out_json_path>
"""

from __future__ import annotations

import hashlib
import json
import logging
import multiprocessing as mp
import os
import sys
import threading
import time
from pathlib import Path
from typing import Any

import cv2
import numpy as np

# Ensure backend root is on sys.path before Django setup
BACKEND_DIR = str(Path(__file__).resolve().parents[2])
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

logger = logging.getLogger("omr.archive_mp_worker")

# Module globals inherited cheaply via Linux fork (BEFORE CUDA is imported!)
_G_ENGINE = None
_G_BASE_MAT = None
_G_LONG_MM = 210.0
_G_DEFAULT_DPI = 220


def _init_prep_worker(base_mat: dict[str, Any], long_mm: float, default_dpi: int) -> None:
    """Initialize CPU prep globals inside Windows `spawn` workers without importing CUDA."""
    global _G_ENGINE, _G_BASE_MAT, _G_LONG_MM, _G_DEFAULT_DPI
    from omr.providers.opencv_omr import OpenCVOMREngine

    cv2.setNumThreads(1)
    _G_ENGINE = OpenCVOMREngine()
    _G_BASE_MAT = base_mat
    _G_LONG_MM = long_mm
    _G_DEFAULT_DPI = default_dpi


def _prep_one_worker(task: tuple[int, str, str]) -> dict[str, Any]:
    """Run SHA-256 check, decode, fiducial alignment, and bubble cropping in a GIL-free OS process."""
    sub_id, path_str, expected_sha = task
    t0 = time.perf_counter()
    try:
        p = Path(path_str)
        if not p.is_file():
            return {"ok": False, "sub_id": sub_id, "sha": "", "error": "ملف الصورة غير موجود على السيرفر في مسار الأرشيف.", "ms": 0.0}
        raw = p.read_bytes()
        sha = hashlib.sha256(raw).hexdigest()
        if expected_sha and sha != expected_sha:
            return {"ok": False, "sub_id": sub_id, "sha": sha, "error": "فشل التحقق من بصمة الملف (SHA-256) — الصورة تغيّرت بعد الأرشفة.", "ms": 0.0}
        img = cv2.imdecode(np.frombuffer(raw, dtype=np.uint8), cv2.IMREAD_COLOR)
        if img is None:
            return {"ok": False, "sub_id": sub_id, "sha": sha, "error": "تعذر فك ترميز الصورة المؤرشفة.", "ms": 0.0}
        h, w = img.shape[:2]
        calc_dpi = int(round(max(h, w) / (_G_LONG_MM / 25.4)))
        eff_dpi = calc_dpi if (72 <= calc_dpi <= 2400) else _G_DEFAULT_DPI
        tpl_d = dict(_G_BASE_MAT)
        tpl_d["expected_scan_dpi"] = eff_dpi
        prep = _G_ENGINE.prepare_sheet_candidates(
            input_data={"image": img},
            context={
                "template": tpl_d,
                "dpi": eff_dpi,
                "include_choice_crops": "none",
                "answer_key": {"mcq_answers": {}, "marks_by_question": {}, "mcq_marks_per_question": 1.0},
            },
        )
        # Drop heavy 7MB aligned_image before IPC (annotated previews render on demand from disk)
        prep["aligned_image"] = None
        prep["template"] = None
        prep["mcq_questions"] = None
        ms = (time.perf_counter() - t0) * 1000.0
        return {"ok": True, "sub_id": sub_id, "sha": sha, "dpi": eff_dpi, "prep": prep, "ms": ms}
    except Exception as exc:
        return {"ok": False, "sub_id": sub_id, "sha": "", "error": str(exc), "ms": (time.perf_counter() - t0) * 1000.0}


def execute_worker_spec(spec: dict[str, Any]) -> dict[str, Any]:
    """Run full isolated multiprocessing CPU prep -> single GPU consumer -> DB bulk save."""
    import django

    django.setup()
    from django.db import close_old_connections
    from django.utils import timezone

    from exams.models.Exam import Exam
    from exams.models.ExamPrintEnvelope import ExamPrintEnvelope
    from omr.api import _materialize_template_manifest
    from omr.config import OMRConfig
    from omr.models.OMRProcessingJob import OMRProcessingJob
    from omr.providers.opencv_omr import OpenCVOMREngine
    from omr.services.archive_ai_runner import VALID_ENGINE_MODES, run_batch_inference
    from omr.services.archive_export_service import resolve_stored_file_path
    from omr.services.archive_gpu_persist import (
        build_version_cache,
        resolve_exam_template,
        score_and_persist_sheet,
    )
    from omr.services.batch.progress import BatchProgressTracker
    from submissions.models.Submission import Submission
    from submissions.models.SubmissionBatch import SubmissionBatch

    t_wall_0 = time.perf_counter()
    exam = Exam.objects.get(pk=int(spec["exam_id"]))
    batch = SubmissionBatch.objects.get(pk=int(spec["batch_id"]))
    sub_ids = [int(x) for x in spec["submission_ids"]]
    env_ids = [int(x) for x in spec["envelope_ids"]]
    dpi = int(spec.get("dpi") or 220)
    mode = str(spec.get("engine_mode") or "dual")
    mode = mode if mode in VALID_ENGINE_MODES else "dual"
    cpu_workers = max(2, min(12, int(spec.get("cpu_workers") or (os.cpu_count() or 4) // 2)))

    submissions = list(
        Submission.objects.filter(id__in=sub_ids, is_deleted=False)
        .select_related("envelope", "exam_version", "registration")
        .order_by("envelope_id", "id")
    )
    sub_map = {s.id: s for s in submissions}
    envelopes = list(ExamPrintEnvelope.objects.filter(id__in=env_ids, is_deleted=False).order_by("id"))

    tpl = resolve_exam_template(exam, submissions)
    if not tpl or not isinstance(tpl.template_data, dict):
        raise ValueError("لا يوجد قالب نشط مطابق لهذا الاختبار في النظام.")
    base_mat = _materialize_template_manifest(tpl)
    scoring_pol = OMRConfig.from_template(tpl.template_data).scoring
    ver_cache = build_version_cache(submissions, scoring_pol)
    paper_size = str(base_mat.get("paper_size", "A5")).upper()
    long_mm = 297.0 if "A4" in paper_size else 210.0

    # 1. Start GIL-free CPU pool BEFORE importing/initializing CUDA!
    global _G_ENGINE, _G_BASE_MAT, _G_LONG_MM, _G_DEFAULT_DPI
    local_engine = OpenCVOMREngine()
    if hasattr(os, "fork"):
        _G_ENGINE = local_engine
        _G_BASE_MAT = base_mat
        _G_LONG_MM = long_mm
        _G_DEFAULT_DPI = dpi
        cv2.setNumThreads(1)
        close_old_connections()
        pool = mp.get_context("fork").Pool(processes=cpu_workers)
    else:
        close_old_connections()
        pool = mp.get_context("spawn").Pool(
            processes=cpu_workers,
            initializer=_init_prep_worker,
            initargs=(base_mat, long_mm, dpi),
        )

    # 2. NOW initialize CUDA/GPU safely in the parent worker process ONLY!
    from omr.providers.ai_verification import get_ai_verifier

    ai_verifier = get_ai_verifier()

    env_totals: dict[int, int] = {}
    for s in submissions:
        env_totals[s.envelope_id] = env_totals.get(s.envelope_id, 0) + 1
    env_progress = [
        {"envelope_id": e.id, "envelope_code": e.envelope_code, "done": 0, "total": env_totals.get(e.id, 0), "status": "pending"}
        for e in envelopes
    ]
    env_prog_map = {x["envelope_id"]: x for x in env_progress}
    env_order_map = {e.id: i + 1 for i, e in enumerate(envelopes)}

    tracker = BatchProgressTracker(spec.get("progress_token"), user_id=spec.get("user_id"))
    tracker.extraction_finished(source_total_pages=len(submissions), rejected_files=0, batch_id=batch.id)
    tracker.set_extra(total_envelopes=len(envelopes), engine_mode=mode, envelopes_progress=[dict(x) for x in env_progress])

    tasks = [
        (s.id, str(resolve_stored_file_path(s.archive_path or str(s.original_image or "")) or ""), s.file_sha256 or "")
        for s in submissions
    ]

    completed = needs_review = failed = gpu_batches = crops_batched = escalated = 0
    stage_ms = {"extract": 0.0, "align": 0.0, "ai": 0.0, "save": 0.0}
    stage_cnt = {"extract": 0, "align": 0, "ai": 0, "save": 0}
    errors: list[dict[str, Any]] = []
    lock = threading.Lock()

    def _bump_env(env_id: int) -> None:
        item = env_prog_map.get(env_id)
        if item is not None:
            item["done"] += 1
            item["status"] = "done" if item["done"] >= item["total"] else "running"

    def _flush_gpu_micro(micro: list[dict[str, Any]]) -> None:
        nonlocal completed, needs_review, failed, gpu_batches, crops_batched, escalated
        if not micro:
            return
        mega_crops: list = []
        slices: list[tuple[int, int]] = []
        for res in micro:
            sc = res["prep"].get("sheet_ai_crops") or []
            s0 = len(mega_crops)
            mega_crops.extend(sc)
            slices.append((s0, len(mega_crops)))

        last_sub = sub_map[micro[-1]["sub_id"]]
        cur_env = env_prog_map.get(last_sub.envelope_id)
        tracker.set_extra(
            stage="ai",
            stage_label="التحليل المتوازي بالذكاء الاصطناعي",
            current_envelope_index=env_order_map.get(last_sub.envelope_id, 0),
            current_envelope_code=cur_env["envelope_code"] if cur_env else "",
            current_seat=str(getattr(last_sub.registration, "seatNumber", "") if last_sub.registration else ""),
            current_filename=last_sub.source_filename or "",
        )
        t_g0 = time.perf_counter()
        preds, esc = run_batch_inference(ai_verifier, mega_crops, engine_mode=mode)
        gpu_ms = (time.perf_counter() - t_g0) * 1000.0
        gpu_batches += 1
        crops_batched += len(mega_crops)
        escalated += esc
        stage_ms["ai"] += gpu_ms
        stage_cnt["ai"] += len(micro)

        denom = max(len(mega_crops), 1)
        for res, (s0, s1) in zip(micro, slices):
            sub = sub_map[res["sub_id"]]
            prep = res["prep"]
            prep["template"] = base_mat
            prep["mcq_questions"] = base_mat.get("mcq_questions") or []
            share_ms = round(gpu_ms * ((s1 - s0) / denom), 2) if mega_crops else 0.0
            t_db0 = time.perf_counter()
            eng_res = local_engine.finalize_sheet_from_ai_preds(prep, preds[s0:s1], ai_ms=share_ms)
            st, err_msg = score_and_persist_sheet(
                sub=sub, batch=batch, tpl=tpl, engine_res=eng_res,
                scoring_pol=scoring_pol, ver_cache=ver_cache,
                actual_sha=res["sha"], eff_dpi=res["dpi"], elapsed_ms=res["ms"] + share_ms,
            )
            stage_ms["save"] += (time.perf_counter() - t_db0) * 1000.0
            stage_cnt["save"] += 1
            if st == Submission.Status.FAILED:
                failed += 1
                errors.append({"submission_id": sub.id, "envelope_id": sub.envelope_id, "message": err_msg})
                tracker.finish_sheet("failed")
            elif st == Submission.Status.NEEDS_REVIEW:
                needs_review += 1
                tracker.finish_sheet("needs_review")
            else:
                completed += 1
                tracker.finish_sheet("completed")
            with lock:
                _bump_env(sub.envelope_id)
        tracker.set_extra(
            envelopes_progress=[dict(x) for x in env_progress],
            stage_totals_ms={k: round(v, 1) for k, v in stage_ms.items()},
            stage_counts=dict(stage_cnt),
            gpu_batches_executed=gpu_batches,
            total_crops_batched=crops_batched,
            escalated_crops=escalated,
        )

    micro_buf: list[dict[str, Any]] = []
    crops_acc = 0
    try:
        for res in pool.imap_unordered(_prep_one_worker, tasks, chunksize=2):
            if not res["ok"]:
                sub = sub_map[res["sub_id"]]
                Submission.objects.filter(pk=sub.id).update(status=Submission.Status.FAILED, error_message=res["error"][:500])
                if res.get("sha"):
                    OMRProcessingJob.objects.create(
                        batch=batch, submission=sub, source_file_hash=res["sha"],
                        processing_fingerprint=OMRProcessingJob.calculate_fingerprint(res["sha"], str(sub.exam_version_id or "auto")),
                        status=OMRProcessingJob.Status.FAILED, error_details=res["error"][:1000],
                        started_at=timezone.now(), completed_at=timezone.now(),
                    )
                failed += 1
                errors.append({"submission_id": sub.id, "envelope_id": sub.envelope_id, "message": res["error"]})
                _bump_env(sub.envelope_id)
                tracker.finish_sheet("failed")
                continue
            stage_ms["align"] += res["ms"]
            stage_cnt["align"] += 1
            micro_buf.append(res)
            crops_acc += len(res["prep"].get("sheet_ai_crops") or [])
            if crops_acc >= 256:
                _flush_gpu_micro(micro_buf)
                micro_buf = []
                crops_acc = 0
        if micro_buf:
            _flush_gpu_micro(micro_buf)
    finally:
        pool.close()
        pool.join()

    wall_s = max(time.perf_counter() - t_wall_0, 1e-6)
    return {
        "completed": completed,
        "needs_review": needs_review,
        "failed": failed,
        "errors": errors[:50],
        "metrics": {
            "wall_seconds": round(wall_s, 3),
            "sheets_per_sec": round(len(submissions) / wall_s, 2),
            "gpu_batches_executed": gpu_batches,
            "total_crops_batched": crops_batched,
            "escalated_crops": escalated,
            "engine_mode": mode,
            "avg_crops_per_batch": round(crops_batched / max(gpu_batches, 1), 1),
            "stage_totals_ms": {k: round(v, 1) for k, v in stage_ms.items()},
            "stage_counts": dict(stage_cnt),
            "cpu_workers": cpu_workers,
            "db_workers": 1,
            "worker_type": "isolated_mp_fork",
        },
    }


def main() -> None:
    spec_path, out_path = Path(sys.argv[1]), Path(sys.argv[2])
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    try:
        res = execute_worker_spec(spec)
        out_path.write_text(json.dumps({"ok": True, "result": res}, ensure_ascii=False), encoding="utf-8")
    except Exception as exc:
        logger.exception("archive_mp_worker failed")
        out_path.write_text(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False), encoding="utf-8")
        sys.exit(1)


if __name__ == "__main__":
    main()
