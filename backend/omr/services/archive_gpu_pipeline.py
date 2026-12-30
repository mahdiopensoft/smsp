"""Dedicated Producer–Consumer GPU-Batched grading engine for pre-archived OMR sheets.

Zero changes to legacy `pipeline_engine.py` / `omr-scanner`.
Reuses pre-verified DB metadata (registration, exam_version, envelope, sha256) from
`omr-scan-archive` so grading skips redundant QR/barcode decoding and temp-file I/O.

NOTE / غير مفعّل حالياً:
كشف الـ 5 دوائر الإدارية المطبوعة على الورقة (غائب / غش / شغب / تلفون / أخرى) غير مربوط
وغير شغال داخل هذا المسار السريع حتى الآن (`detect_admin_status_bubbles` مفعّل في
`opencv_omr.py` القديم فقط). يتم توثيق الحالات الإدارية يدوياً في شاشة المراجعة والتدقيق.
"""

from __future__ import annotations

import hashlib
import logging
import queue
import threading
import time
from typing import Any

import cv2
import numpy as np
from django.db import close_old_connections
from django.utils import timezone

from exams.models.Exam import Exam
from omr.config import OMRConfig
from omr.models.OMRProcessingJob import OMRProcessingJob
from omr.services.archive_ai_runner import VALID_ENGINE_MODES, run_batch_inference
from omr.services.archive_export_service import resolve_stored_file_path
from omr.services.archive_gpu_persist import (
    build_version_cache,
    resolve_exam_template,
    score_and_persist_sheet,
)
from submissions.models.Submission import Submission
from submissions.models.SubmissionBatch import SubmissionBatch

logger = logging.getLogger("omr.archive_gpu_pipeline")
_SENTINEL = object()
_CV_THREADS_LOCK = threading.Lock()
_CV_ACTIVE_PIPELINES = 0
_CV_SAVED_THREADS: int | None = None


def _acquire_single_cv_thread() -> None:
    global _CV_ACTIVE_PIPELINES, _CV_SAVED_THREADS
    with _CV_THREADS_LOCK:
        if _CV_ACTIVE_PIPELINES == 0:
            _CV_SAVED_THREADS = cv2.getNumThreads()
            cv2.setNumThreads(1)
        _CV_ACTIVE_PIPELINES += 1


def _release_single_cv_thread() -> None:
    global _CV_ACTIVE_PIPELINES, _CV_SAVED_THREADS
    with _CV_THREADS_LOCK:
        _CV_ACTIVE_PIPELINES = max(0, _CV_ACTIVE_PIPELINES - 1)
        if _CV_ACTIVE_PIPELINES == 0 and _CV_SAVED_THREADS is not None:
            cv2.setNumThreads(_CV_SAVED_THREADS)
            _CV_SAVED_THREADS = None


def run_archive_gpu_batched_grading(
    *,
    exam: Exam,
    submissions: list[Submission],
    batch: SubmissionBatch,
    tracker: Any,
    env_progress: list[dict[str, Any]],
    env_order_map: dict[int, int],
    dpi: int = 220,
    cpu_workers: int = 6,
    db_workers: int = 2,
    gpu_batch_max_crops: int = 512,
    gpu_batch_wait_ms: float = 20.0,
    engine_mode: str = "dual",
    should_stop: Any = None,
    batch_by_envelope: dict[int, SubmissionBatch] | None = None,
    on_sheet_finished: Any = None,
) -> dict[str, Any]:
    """Run true parallel CPU-prep -> single GPU micro-batcher -> DB bulk save on archived sheets."""
    from omr.api import _materialize_template_manifest
    from omr.providers.ai_verification import get_ai_verifier
    from omr.providers.opencv_omr import OpenCVOMREngine

    t_wall_0 = time.perf_counter()
    tpl = resolve_exam_template(exam, submissions)
    if not tpl or not isinstance(tpl.template_data, dict):
        raise ValueError("لا يوجد قالب نشط مطابق لهذا الاختبار في النظام.")

    base_mat = _materialize_template_manifest(tpl)
    scoring_pol = OMRConfig.from_template(tpl.template_data).scoring
    ver_cache = build_version_cache(submissions, scoring_pol)
    paper_size = str(base_mat.get("paper_size", "A5")).upper()
    long_mm = 297.0 if "A4" in paper_size else 210.0

    ai_verifier = get_ai_verifier()
    engine = OpenCVOMREngine()
    _acquire_single_cv_thread()

    in_q: queue.Queue = queue.Queue()
    ai_q: queue.Queue = queue.Queue(maxsize=max(16, cpu_workers * 6))
    db_q: queue.Queue = queue.Queue(maxsize=max(16, db_workers * 8))

    mode = engine_mode if engine_mode in VALID_ENGINE_MODES else "dual"
    lock = threading.Lock()
    stop_event = threading.Event()
    stop_reason: list[str] = []
    counters = {"completed": 0, "needs_review": 0, "failed": 0, "gpu_batches": 0, "crops_batched": 0, "escalated_crops": 0}
    stage_ms = {"extract": 0.0, "align": 0.0, "ai": 0.0, "save": 0.0}
    stage_cnt = {"extract": 0, "align": 0, "ai": 0, "save": 0}
    errors: list[dict[str, Any]] = []
    env_prog_map = {item["envelope_id"]: item for item in env_progress}

    def _stage_snapshot() -> dict[str, Any]:
        return {
            "stage_totals_ms": {k: round(v, 1) for k, v in stage_ms.items()},
            "stage_counts": dict(stage_cnt),
            "gpu_batches_executed": counters["gpu_batches"],
            "total_crops_batched": counters["crops_batched"],
            "escalated_crops": counters["escalated_crops"],
            "engine_mode": mode,
            "avg_crops_per_batch": round(counters["crops_batched"] / max(counters["gpu_batches"], 1), 1),
        }

    def _bump_env(env_id: int) -> None:
        item = env_prog_map.get(env_id)
        if item is not None:
            item["done"] += 1
            item["status"] = "done" if item["done"] >= item["total"] else "running"

    def _batch_for(sub: Submission) -> SubmissionBatch:
        return (batch_by_envelope or {}).get(sub.envelope_id, batch)

    def _record_fail(sub: Submission, msg: str, sha: str = "") -> None:
        Submission.objects.filter(pk=sub.id).update(status=Submission.Status.FAILED, error_message=msg[:500])
        if sha:
            OMRProcessingJob.objects.create(
                batch=_batch_for(sub), submission=sub, source_file_hash=sha,
                processing_fingerprint=OMRProcessingJob.calculate_fingerprint(sha, str(sub.exam_version_id or "auto")),
                status=OMRProcessingJob.Status.FAILED, error_details=msg[:1000],
                started_at=timezone.now(), completed_at=timezone.now(),
            )
        with lock:
            counters["failed"] += 1
            errors.append({"submission_id": sub.id, "envelope_id": sub.envelope_id, "message": msg})
            _bump_env(sub.envelope_id)
            env_snap = [dict(x) for x in env_progress]
        tracker.set_extra(envelopes_progress=env_snap)
        if on_sheet_finished is not None:
            on_sheet_finished(sub.envelope_id, "failed")
        else:
            tracker.finish_sheet("failed")

    for seq_idx, sub in enumerate(submissions, start=1):
        in_q.put((seq_idx, sub))
    for _ in range(cpu_workers):
        in_q.put(_SENTINEL)

    def _cpu_worker() -> None:
        try:
            while True:
                item = in_q.get()
                if item is _SENTINEL:
                    in_q.task_done()
                    break
                seq_idx, sub = item
                if not stop_event.is_set() and should_stop is not None:
                    reason = should_stop()
                    if reason:
                        with lock:
                            if not stop_reason:
                                stop_reason.append(str(reason))
                        stop_event.set()
                if stop_event.is_set():
                    in_q.task_done()
                    continue
                t0 = time.perf_counter()
                try:
                    disk_path = resolve_stored_file_path(sub.archive_path or str(sub.original_image or ""))
                    if disk_path is None:
                        _record_fail(sub, "ملف الصورة غير موجود على السيرفر في مسار الأرشيف.")
                        continue
                    t_io_0 = time.perf_counter()
                    raw_bytes = disk_path.read_bytes()
                    actual_sha = hashlib.sha256(raw_bytes).hexdigest()
                    if sub.file_sha256 and actual_sha != sub.file_sha256:
                        _record_fail(sub, "فشل التحقق من بصمة الملف (SHA-256) — الصورة تغيّرت بعد الأرشفة.", actual_sha)
                        continue
                    img = cv2.imdecode(np.frombuffer(raw_bytes, dtype=np.uint8), cv2.IMREAD_COLOR)
                    if img is None:
                        _record_fail(sub, "تعذر فك ترميز الصورة المؤرشفة.", actual_sha)
                        continue
                    io_ms = (time.perf_counter() - t_io_0) * 1000.0
                    t_prep_0 = time.perf_counter()
                    h, w = img.shape[:2]
                    calc_dpi = int(round(max(h, w) / (long_mm / 25.4)))
                    eff_dpi = calc_dpi if (72 <= calc_dpi <= 2400) else (dpi or 220)
                    tpl_dict = dict(base_mat)
                    tpl_dict["expected_scan_dpi"] = eff_dpi
                    prep = engine.prepare_sheet_candidates(
                        input_data={"image": img},
                        context={
                            "template": tpl_dict,
                            "dpi": eff_dpi,
                            "include_choice_crops": "none",
                            "answer_key": {"mcq_answers": {}, "marks_by_question": {}, "mcq_marks_per_question": 1.0},
                        },
                    )
                    prep_ms = (time.perf_counter() - t_prep_0) * 1000.0
                    with lock:
                        stage_ms["extract"] += io_ms
                        stage_cnt["extract"] += 1
                        stage_ms["align"] += prep_ms
                        stage_cnt["align"] += 1
                    ai_q.put((seq_idx, sub, prep, actual_sha, eff_dpi, t0))
                except Exception as exc:
                    logger.exception("Archive CPU prep failed for sub=%s", sub.id)
                    _record_fail(sub, str(exc))
                finally:
                    in_q.task_done()
        finally:
            close_old_connections()

    def _gpu_batcher() -> None:
        wait_s = max(0.002, gpu_batch_wait_ms / 1000.0)
        sentinels_seen = 0
        while sentinels_seen < cpu_workers:
            first = ai_q.get()
            if first is _SENTINEL:
                sentinels_seen += 1
                ai_q.task_done()
                continue
            micro: list[tuple] = [first]
            crops_acc = len(first[2].get("sheet_ai_crops") or [])
            deadline = time.perf_counter() + wait_s
            while crops_acc < gpu_batch_max_crops:
                rem = deadline - time.perf_counter()
                if rem <= 0:
                    break
                try:
                    nxt = ai_q.get(timeout=rem)
                except queue.Empty:
                    break
                if nxt is _SENTINEL:
                    sentinels_seen += 1
                    ai_q.task_done()
                    continue
                micro.append(nxt)
                crops_acc += len(nxt[2].get("sheet_ai_crops") or [])

            mega_crops: list = []
            slices: list[tuple[int, int]] = []
            for entry in micro:
                sc = entry[2].get("sheet_ai_crops") or []
                s0 = len(mega_crops)
                mega_crops.extend(sc)
                slices.append((s0, len(mega_crops)))

            last_sub = micro[-1][1]
            cur_env = env_prog_map.get(last_sub.envelope_id)
            tracker.set_extra(
                stage="ai",
                stage_label="التحليل بالذكاء الاصطناعي (دفعة متوازية)",
                current_envelope_index=env_order_map.get(last_sub.envelope_id, 0),
                current_envelope_code=cur_env["envelope_code"] if cur_env else "",
                current_seat=str(getattr(last_sub.registration, "seatNumber", "") if last_sub.registration else ""),
                current_filename=last_sub.source_filename or "",
            )

            t_g0 = time.perf_counter()
            preds: list = []
            esc_cnt = 0
            gpu_err: Exception | None = None
            if mega_crops:
                try:
                    preds, esc_cnt = run_batch_inference(ai_verifier, mega_crops, engine_mode=mode)
                except Exception as exc:
                    gpu_err = exc
            gpu_ms = (time.perf_counter() - t_g0) * 1000.0
            with lock:
                if mega_crops:
                    counters["gpu_batches"] += 1
                    counters["crops_batched"] += len(mega_crops)
                    counters["escalated_crops"] += esc_cnt
                    stage_ms["ai"] += gpu_ms
                    stage_cnt["ai"] += len(micro)
                snap = _stage_snapshot()
            tracker.set_extra(**snap)

            denom = max(len(mega_crops), 1)
            for entry, (s0, s1) in zip(micro, slices):
                seq_idx, sub, prep, sha, eff_dpi, t0 = entry
                if gpu_err is not None:
                    _record_fail(sub, f"خطأ أثناء التحليل على GPU: {gpu_err}", sha)
                    continue
                try:
                    share_ms = round(gpu_ms * ((s1 - s0) / denom), 2) if mega_crops else 0.0
                    eng_res = engine.finalize_sheet_from_ai_preds(prep, preds[s0:s1], ai_ms=share_ms)
                    db_q.put((seq_idx, sub, eng_res, sha, eff_dpi, t0))
                except Exception as exc:
                    logger.exception("Archive finalize failed for sub=%s", sub.id)
                    _record_fail(sub, str(exc), sha)
            for _ in micro:
                ai_q.task_done()

    def _db_worker() -> None:
        try:
            while True:
                item = db_q.get()
                if item is _SENTINEL:
                    db_q.task_done()
                    break
                _, sub, eng_res, sha, eff_dpi, t0 = item
                try:
                    t_db_0 = time.perf_counter()
                    elapsed_ms = (time.perf_counter() - t0) * 1000.0
                    st, err_msg = score_and_persist_sheet(
                        sub=sub, batch=_batch_for(sub), tpl=tpl, engine_res=eng_res,
                        scoring_pol=scoring_pol, ver_cache=ver_cache,
                        actual_sha=sha, eff_dpi=eff_dpi, elapsed_ms=elapsed_ms,
                    )
                    db_ms = (time.perf_counter() - t_db_0) * 1000.0
                    if st == Submission.Status.FAILED:
                        _record_fail(sub, err_msg, sha)
                        continue
                    with lock:
                        key = "needs_review" if st == Submission.Status.NEEDS_REVIEW else "completed"
                        counters[key] += 1
                        stage_ms["save"] += db_ms
                        stage_cnt["save"] += 1
                        _bump_env(sub.envelope_id)
                        env_snap = [dict(x) for x in env_progress]
                        snap = _stage_snapshot()
                    tracker.set_extra(envelopes_progress=env_snap, **snap)
                    if on_sheet_finished is not None:
                        on_sheet_finished(sub.envelope_id, key)
                    else:
                        tracker.finish_sheet(key)
                except Exception as exc:
                    logger.exception("Archive DB write failed for sub=%s", sub.id)
                    _record_fail(sub, str(exc), sha)
                finally:
                    db_q.task_done()
        finally:
            close_old_connections()

    cpu_threads = [threading.Thread(target=_cpu_worker, daemon=True) for _ in range(cpu_workers)]
    gpu_thread = threading.Thread(target=_gpu_batcher, daemon=True)
    db_threads = [threading.Thread(target=_db_worker, daemon=True) for _ in range(db_workers)]

    try:
        for t in cpu_threads + [gpu_thread] + db_threads:
            t.start()
        for t in cpu_threads:
            t.join()
        for _ in range(cpu_workers):
            ai_q.put(_SENTINEL)
        gpu_thread.join()
        for _ in range(db_workers):
            db_q.put(_SENTINEL)
        for t in db_threads:
            t.join()
    finally:
        _release_single_cv_thread()

    wall_s = max(time.perf_counter() - t_wall_0, 1e-6)
    total = len(submissions)
    return {
        "completed": counters["completed"],
        "needs_review": counters["needs_review"],
        "failed": counters["failed"],
        "interrupted": stop_reason[0] if stop_reason else None,
        "errors": errors[:50],
        "metrics": {
            "wall_seconds": round(wall_s, 3),
            "sheets_per_sec": round(total / wall_s, 2),
            "gpu_batches_executed": counters["gpu_batches"],
            "total_crops_batched": counters["crops_batched"],
            "escalated_crops": counters["escalated_crops"],
            "engine_mode": mode,
            "avg_crops_per_batch": round(counters["crops_batched"] / max(counters["gpu_batches"], 1), 1),
            "stage_totals_ms": {k: round(v, 1) for k, v in stage_ms.items()},
            "stage_counts": dict(stage_cnt),
            "cpu_workers": cpu_workers,
            "db_workers": db_workers,
        },
    }
