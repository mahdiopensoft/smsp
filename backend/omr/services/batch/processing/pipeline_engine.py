"""
pipeline_engine.py — Production Producer–Consumer GPU-Batching OMR Pipeline.

Architecture:
                    ┌── CPU Worker 1 (decode, QR/barcode, alignment, Smart Gating)
                    ├── CPU Worker 2
Input Queue ────────┼── CPU Worker ...
                    └── CPU Worker N
                           ↓
                    AI Queue (bounded)
                           ↓
                ┌──────────────────────┐
                │ Single GPU Batcher   │
                │ Cross-sheet batching │
                │ ResNet (<=256) +     │
                │ YOLOv8 (<=64)        │
                └──────────┬───────────┘
                           ↓
                 Result Queue (bounded)
                           ↓
                ┌── DB Worker 1 (matching, Control Lock, atomic PostgreSQL write)
                └── DB Worker M

Guarantees:
  - Zero CUDA context contention (single dedicated GPU consumer thread).
  - 100% grading parity with single-sheet `_process_and_grade_image_file`.
  - Validated Envelope Template Cache with per-sheet physical anchor verification.
  - Full error isolation & deadlock-free sentinel shutdown on any exception.
"""

from __future__ import annotations

import copy
import logging
import os
import queue
import tempfile
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple

import cv2
from django.db import close_old_connections, transaction

from ..validation import CorruptedImageError, decode_and_validate_image, is_blank_duplex_page
from .processing_result import (
    ProcessingErrorCode,
    SheetProcessingOutcome,
    build_failure_sheet_summary,
    classify_processing_exception,
    normalize_sheet_summary,
)

logger = logging.getLogger("omr.batch.processing.pipeline")

_SENTINEL = object()


@dataclass
class _SheetJob:
    source_page_number: int
    sheet_sequence_number: int
    img_name: str
    img_bytes: bytes


@dataclass
class _PreparedBundle:
    job: _SheetJob
    tmp_path: str
    prep: dict
    meta: dict
    cpu_prep_ms: float


@dataclass
class _GradedBundle:
    job: _SheetJob
    tmp_path: str
    grade_result: dict
    cpu_prep_ms: float
    gpu_share_ms: float


@dataclass
class PipelineMetrics:
    total_input: int = 0
    processed_sheets: int = 0
    skipped_blank: int = 0
    completed: int = 0
    needs_review: int = 0
    failed: int = 0
    locked: int = 0
    gpu_batches_executed: int = 0
    total_crops_batched: int = 0
    wall_seconds: float = 0.0
    sheets_per_sec: float = 0.0
    avg_crops_per_gpu_batch: float = 0.0
    avg_cpu_prep_ms: float = 0.0
    avg_gpu_batch_ms: float = 0.0
    avg_db_write_ms: float = 0.0
    cpu_cores_total: int = 0
    cpu_workers_used: int = 0
    db_workers_used: int = 0
    outcomes_ordered: List[SheetProcessingOutcome] = field(default_factory=list)


def _resolve_template_and_prepare_cpu(
    *,
    img_bytes: bytes,
    tmp_path: str,
    img_name: str,
    template_id: str,
    dpi: int,
    exam_id: Optional[int],
    include_choice_crops: str,
    envelope_template_cache: dict,
    cache_lock: threading.Lock,
    engine: Any,
) -> Tuple[dict, dict]:
    """
    CPU-only template resolution + fiducial alignment + Smart Gating.
    Mirrors `_grade_with_template` exactly up to the GPU inference boundary.
    """
    import numpy as np
    from omr.api import (
        _detect_template_from_sheet,
        _extract_exam_identity_prefixes,
        _fast_validate_aligned_sheet_compatibility,
        _materialize_template_manifest,
        _read_fast_sheet_codes,
    )

    t0 = time.perf_counter()
    t_read_0 = time.perf_counter()
    arr = np.frombuffer(img_bytes, dtype=np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    read_ms = round((time.perf_counter() - t_read_0) * 1000.0, 2)
    if img is None:
        raise ValueError(f"تعذر قراءة صورة ورقة الإجابة: {img_name}")
    img_h, img_w = img.shape[:2]

    is_auto = (
        not template_id
        or str(template_id).strip().upper() in ("AUTO", "OMR_AUTO")
    )

    template = None
    db_obj = None
    detected_code = None
    detected_barcode = ""
    detected_qr = ""
    pre_aligned_img = None
    pre_alignment_ms = 0.0
    cache_hit = False

    t_detect_0 = time.perf_counter()
    if is_auto and envelope_template_cache.get("template_dict") is not None:
        fast_code, fast_bc, fast_qr, img_upright = _read_fast_sheet_codes(img)
        sheet_prefixes = _extract_exam_identity_prefixes(fast_code, fast_bc, fast_qr)
        cached_prefixes = envelope_template_cache.get("valid_prefixes") or set()
        if fast_code and sheet_prefixes and (sheet_prefixes & cached_prefixes):
            cand_tpl = dict(envelope_template_cache["template_dict"])
            p_size = str(cand_tpl.get("paper_size", "A5")).upper()
            uh, uw = img_upright.shape[:2]
            long_mm_c = 297.0 if "A4" in p_size else 210.0
            calc_dpi_c = int(round(max(uw, uh) / (long_mm_c / 25.4)))
            eff_dpi_c = calc_dpi_c if (72 <= calc_dpi_c <= 2400) else (dpi or 300)
            cand_tpl["expected_scan_dpi"] = eff_dpi_c

            t_al_0 = time.perf_counter()
            aligned_try = engine._align_image(img_upright, cand_tpl, eff_dpi_c)
            al_try_ms = round((time.perf_counter() - t_al_0) * 1000.0, 2)

            if _fast_validate_aligned_sheet_compatibility(
                aligned_try,
                cand_tpl,
                eff_dpi_c,
                envelope_template_cache.get("extra_sibling_bubbles") or [],
            ):
                img = img_upright
                img_h, img_w = uh, uw
                db_obj = envelope_template_cache.get("db_obj")
                template = cand_tpl
                detected_code = fast_code
                detected_barcode = fast_bc or (
                    fast_code if fast_code and "EXAM_" not in fast_code and "|" not in fast_code else ""
                )
                detected_qr = fast_qr
                pre_aligned_img = aligned_try
                pre_alignment_ms = al_try_ms
                cache_hit = True

    qr_detect_ms = round((time.perf_counter() - t_detect_0) * 1000.0, 1)

    if not cache_hit:
        try:
            from templates_engine.models.ExamTemplate import ExamTemplate
        except ImportError:
            from templates_engine.models import ExamTemplate
        from django.db.models import Q

        t_det_full_0 = time.perf_counter()
        detect_res = _detect_template_from_sheet(
            tmp_path,
            template_id,
            original_filename=img_name,
            exam_id=exam_id,
            preloaded_img=img,
        )
        qr_detect_ms = round((time.perf_counter() - t_det_full_0) * 1000.0, 1)
        detected_db_obj = detect_res[0]
        detected_code = detect_res[1]
        detected_barcode = getattr(detect_res, "barcode", "") or (
            detected_code if detected_code and "EXAM_" not in detected_code and "|" not in detected_code else ""
        )
        detected_qr = getattr(detect_res, "qr", "")

        if is_auto:
            db_obj = detected_db_obj
            if not db_obj:
                fail_reason = (getattr(detect_res, "reason", "") or "").strip()
                raise ValueError(
                    fail_reason
                    or "تعذر التعرف على ورقة الإجابة: تأكد من وضوح الباركود أو رمز الـ QR ومطابقتهما للاختبار المختار."
                )
        else:
            if str(template_id).isdigit():
                db_obj = ExamTemplate.objects.filter(id=int(template_id), is_active=True).first()
            if not db_obj:
                db_obj = ExamTemplate.objects.filter(
                    Q(template_data__template_id=template_id) | Q(name__icontains=str(template_id)),
                    is_active=True,
                ).first()
            if not db_obj:
                raise ValueError(
                    f"القالب المحدد ({template_id}) غير موجود أو غير مفعّل في النظام. "
                    f"لا يمكن التبديل التلقائي لقالب آخر عند اختيار قالب صريح."
                )

        if db_obj and db_obj.template_data:
            td_raw = db_obj.template_data
            if (
                isinstance(td_raw, dict)
                and "fiducial_marks" in td_raw
                and "mcq_questions" in td_raw
                and ("questions" not in td_raw or td_raw.get("preserve_saved_coords"))
            ):
                template = td_raw
            else:
                from templates_engine.builder import TemplateBuilderService
                builder = TemplateBuilderService()
                template = builder.build_from_designer_config(td_raw)

        if is_auto and db_obj and template is not None:
            with cache_lock:
                if envelope_template_cache.get("template_dict") is None:
                    tpl_as_dict = template.model_dump() if hasattr(template, "model_dump") else dict(template)
                    cur_q_ids = {str(q.get("question_id")) for q in (tpl_as_dict.get("mcq_questions") or [])}
                    extra_sib_bubbles = []
                    try:
                        sib_qs = ExamTemplate.objects.filter(is_active=True, is_deleted=False).exclude(id=db_obj.id)
                        base_title = (db_obj.name or "").split("(")[0].strip()
                        if base_title:
                            for sib in sib_qs.filter(name__icontains=base_title)[:4]:
                                sib_man = _materialize_template_manifest(sib) or {}
                                for sq in (sib_man.get("mcq_questions") or []):
                                    if str(sq.get("question_id")) not in cur_q_ids:
                                        extra_sib_bubbles.extend(sq.get("choices") or [])
                    except Exception:
                        pass
                    valid_prefixes = _extract_exam_identity_prefixes(
                        detected_code, detected_barcode, detected_qr, exam_id=exam_id
                    )
                    try:
                        if exam_id:
                            from exams.models.Exam import Exam
                            ex_u = Exam.objects.filter(id=exam_id).values_list("uniqueCode", flat=True).first()
                            if ex_u:
                                valid_prefixes.add(f"QR_{ex_u.strip()}")
                    except Exception:
                        pass
                    envelope_template_cache.update({
                        "db_obj": db_obj,
                        "template_dict": copy.deepcopy(tpl_as_dict),
                        "valid_prefixes": valid_prefixes,
                        "extra_sibling_bubbles": extra_sib_bubbles[:12],
                    })

    if template is None:
        raise ValueError("تعذر تحميل تخطيط الأسئلة لهذه الورقة؛ تأكد من ربط أسئلة النموذج بالاختبار.")

    template_dict = template.model_dump() if hasattr(template, "model_dump") else dict(template)
    paper_size = str(template_dict.get("paper_size", "A5")).upper()
    long_mm = 297.0 if "A4" in paper_size else 210.0
    calc_dpi = int(round(max(img_w, img_h) / (long_mm / 25.4)))
    effective_dpi = calc_dpi if (72 <= calc_dpi <= 2400) else (dpi or 300)
    template_dict["expected_scan_dpi"] = effective_dpi

    # Extract fallback answer key from template if present
    answer_key = {}
    if db_obj and isinstance(db_obj.template_data, dict):
        tpl_key = db_obj.template_data.get("answer_key") or db_obj.template_data.get("model_answers")
        if isinstance(tpl_key, dict):
            if "mcq_answers" in tpl_key and isinstance(tpl_key["mcq_answers"], dict):
                answer_key = {str(k): v for k, v in tpl_key["mcq_answers"].items()}
            else:
                answer_key = {str(k): v for k, v in tpl_key.items()}

    engine_input = {"image_path": tmp_path, "image": img}
    if pre_aligned_img is not None:
        engine_input["aligned_image"] = pre_aligned_img
        engine_input["pre_alignment_ms"] = pre_alignment_ms

    prep = engine.prepare_sheet_candidates(
        input_data=engine_input,
        context={
            "template": template_dict,
            "dpi": effective_dpi,
            "include_choice_crops": include_choice_crops,
            "answer_key": {
                "mcq_answers": answer_key,
                "marks_by_question": {},
                "mcq_marks_per_question": 1.0,
            },
        },
    )

    meta = {
        "t0": t0,
        "read_ms": read_ms,
        "qr_detect_ms": qr_detect_ms,
        "effective_dpi": effective_dpi,
        "db_obj": db_obj,
        "template_id_arg": template_id,
        "barcode": detected_barcode or detected_code or "",
        "qr": detected_qr or "",
    }
    return prep, meta


def _wrap_engine_result_to_grade_dict(
    engine_result: Any,
    meta: dict,
    render_annotated: bool = False,
) -> dict:
    """Convert EngineResult from `finalize_sheet_from_ai_preds` into `_grade_with_template` contract."""
    data = engine_result.data or {}
    questions_raw = data.get("questions", [])
    scan_dpi_used = data.get("detected_dpi", meta["effective_dpi"])
    aligned_img = data.pop("aligned_image", None)

    annotated_bytes = b""
    rendering_ms = 0.0
    if render_annotated and aligned_img is not None:
        from omr.rendering import draw_template_annotated, encode_display_jpeg
        t_render_0 = time.perf_counter()
        db_obj = meta.get("db_obj")
        tpl = db_obj.template_data if (db_obj and isinstance(db_obj.template_data, dict)) else {}
        annotated = draw_template_annotated(aligned_img, questions_raw, tpl, scan_dpi_used)
        annotated_bytes = encode_display_jpeg(annotated, max_dim=2048, quality=85)
        rendering_ms = round((time.perf_counter() - t_render_0) * 1000.0, 2)

    engine_timings = data.get("timings", {})
    elapsed_ms = (time.perf_counter() - meta["t0"]) * 1000.0
    timings = {
        "read_ms": meta["read_ms"],
        "qr_detect_ms": meta["qr_detect_ms"],
        "engine_ms": round(
            engine_timings.get("alignment_ms", 0.0)
            + engine_timings.get("crop_ms", 0.0)
            + engine_timings.get("ai_inference_ms", 0.0)
            + engine_timings.get("decision_ms", 0.0),
            2,
        ),
        "alignment_ms": engine_timings.get("alignment_ms", 0.0),
        "crop_ms": engine_timings.get("crop_ms", 0.0),
        "ai_inference_ms": engine_timings.get("ai_inference_ms", 0.0),
        "decision_ms": engine_timings.get("decision_ms", 0.0),
        "rendering_ms": rendering_ms,
        "total_ms": round(elapsed_ms, 1),
    }

    total_questions = data.get("total_questions", len(questions_raw))
    total_answered = sum(
        1 for q in questions_raw
        if q.get("marked_choice") or q.get("bubble_state") in ("multiple", "crossed", "half_filled", "ambiguous")
    )
    total_correct = sum(1 for q in questions_raw if q.get("is_correct") is True)
    total_wrong = sum(
        1 for q in questions_raw
        if q.get("is_correct") is False and (
            q.get("marked_choice") or q.get("bubble_state") in ("multiple", "crossed", "half_filled", "ambiguous")
        )
    )
    total_empty = sum(
        1 for q in questions_raw
        if not q.get("marked_choice") and (q.get("bubble_state") or "empty") == "empty"
    )
    total_missing_detection = max(0, total_questions - len(questions_raw))
    final_score = float(data.get("total_score", total_correct))
    final_max = float(data.get("max_score", total_questions))
    score_pct = round((final_score / max(final_max, 1.0)) * 100, 1)
    db_obj = meta.get("db_obj")

    return {
        "total_questions": total_questions,
        "total_answered": total_answered,
        "total_correct": total_correct,
        "total_wrong": total_wrong,
        "total_empty": total_empty,
        "total_missing_detection": total_missing_detection,
        "score": round(final_score, 2),
        "max_score": round(final_max, 2),
        "score_percent": score_pct,
        "ai_corrections": data.get("ambiguous_count", 0),
        "crops_sent_to_ai": data.get("crops_sent_to_ai", 0),
        "detected_dpi": scan_dpi_used,
        "processing_ms": round(elapsed_ms, 1),
        "timings": timings,
        "questions": questions_raw,
        "annotated_image": annotated_bytes,
        "engine_used": "template_driven",
        "barcode": meta["barcode"],
        "qr": meta["qr"],
        "template_id": str(db_obj.id if db_obj else meta["template_id_arg"]),
        "template_name": db_obj.name if db_obj else "النموذج المعياري",
        "switched_notice": "",
        "admin_status": data.get("admin_status", {"has_admin_flag": False, "active_flags": [], "details": {}}),
    }


def run_gpu_batched_pipeline(
    *,
    extracted_images: List[Tuple[str, bytes]],
    exam_obj: Any,
    batch_record: Any = None,
    template_id: str = "AUTO",
    dpi: int = 300,
    request_user: Any = None,
    request: Any = None,
    render_annotated: bool = False,
    skip_blank_pages: bool = True,
    cpu_workers: int = 4,
    db_workers: int = 2,
    gpu_batch_max_crops: int = 128,
    gpu_batch_wait_ms: float = 12.0,
    persist_to_db: bool = True,
    dry_run_rollback: bool = False,
    stage_callback: Optional[Callable[[str], None]] = None,
    progress_tracker: Any = None,
    include_raw_questions: bool = True,
) -> Tuple[List[Dict[str, Any]], PipelineMetrics]:
    """
    Execute the full Producer–Consumer GPU-Batching Pipeline over a list of `(filename, bytes)`.
    Returns `(ordered_summaries, PipelineMetrics)`.
    """
    from omr.api import _process_and_grade_image_file
    from omr.providers.ai_verification import get_ai_verifier
    from omr.providers.opencv_omr import OpenCVOMREngine
    from submissions.models.Submission import Submission

    t_wall_0 = time.perf_counter()
    cpu_cores_total = os.cpu_count() or 1
    metrics = PipelineMetrics(total_input=len(extracted_images), cpu_cores_total=cpu_cores_total)
    if not extracted_images:
        return [], metrics

    # Pre-assign deterministic sheet_sequence_number (1..M) while skipping blank duplex pages upfront
    work_jobs: List[_SheetJob] = []
    outcomes_by_page: Dict[int, SheetProcessingOutcome] = {}
    seq_counter = 0
    for idx, (img_name, img_bytes) in enumerate(extracted_images):
        src_page = idx + 1
        if skip_blank_pages and is_blank_duplex_page(img_bytes):
            outcomes_by_page[src_page] = SheetProcessingOutcome(outcome_type="skipped_blank")
            if progress_tracker is not None and getattr(progress_tracker, "enabled", False):
                progress_tracker.finish_sheet("skipped_blank")
            continue
        seq_counter += 1
        work_jobs.append(_SheetJob(
            source_page_number=src_page,
            sheet_sequence_number=seq_counter,
            img_name=img_name,
            img_bytes=img_bytes,
        ))

    if not work_jobs:
        metrics.skipped_blank = len(outcomes_by_page)
        metrics.wall_seconds = round(max(time.perf_counter() - t_wall_0, 1e-6), 3)
        return [], metrics

    # Prevent OpenCV internal thread-oversubscription across CPU worker threads
    prev_cv_threads = cv2.getNumThreads()
    cv2.setNumThreads(1)

    # Pre-warm AI verifier singleton on main thread before spawning GPU consumer
    ai_verifier = get_ai_verifier()
    engine = OpenCVOMREngine()
    envelope_template_cache: Dict[str, Any] = {}
    cache_lock = threading.Lock()
    results_lock = threading.Lock()

    cpu_prep_times: List[float] = []
    gpu_batch_times: List[float] = []
    db_write_times: List[float] = []

    n_cpu = max(1, min(int(cpu_workers), len(work_jobs)))
    n_db = max(1, min(int(db_workers), 1 if len(work_jobs) <= 5 else len(work_jobs)))
    metrics.cpu_workers_used = n_cpu
    metrics.db_workers_used = n_db

    input_q: queue.Queue = queue.Queue()
    ai_q: queue.Queue = queue.Queue(maxsize=max(16, n_cpu * 4))
    result_q: queue.Queue = queue.Queue(maxsize=max(16, n_db * 8))

    resolved_exam_id = exam_obj.id if exam_obj else None
    include_crops_mode = "review_only" if batch_record is not None else "review_only"
    user = request_user if (request_user and getattr(request_user, "is_authenticated", False)) else None

    effective_stage_cb = stage_callback or (
        progress_tracker.stage_callback if (progress_tracker is not None and getattr(progress_tracker, "enabled", False)) else None
    )

    def _record_outcome(page_num: int, outcome: SheetProcessingOutcome) -> None:
        with results_lock:
            outcomes_by_page[page_num] = outcome
        if progress_tracker is not None and getattr(progress_tracker, "enabled", False):
            progress_tracker.finish_sheet(outcome.outcome_type)

    def _prepare_one_job(job: _SheetJob) -> None:
        tmp_path = ""
        try:
            if progress_tracker is not None and getattr(progress_tracker, "enabled", False):
                progress_tracker.begin_sheet(source_index=job.source_page_number, filename=job.img_name)
            t_c0 = time.perf_counter()
            try:
                decode_and_validate_image(job.img_bytes, filename=job.img_name)
            except CorruptedImageError as img_err:
                _record_outcome(
                    job.source_page_number,
                    SheetProcessingOutcome(
                        outcome_type="failed",
                        summary=build_failure_sheet_summary(
                            filename=job.img_name,
                            sheet_sequence_number=job.sheet_sequence_number,
                            source_page_number=job.source_page_number,
                            error_code=ProcessingErrorCode.CORRUPTED_IMAGE,
                            error_message=img_err.message,
                        ),
                        error_code=ProcessingErrorCode.CORRUPTED_IMAGE,
                    ),
                )
                return

            suffix = os.path.splitext(job.img_name)[1] or ".jpg"
            with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tf:
                tf.write(job.img_bytes)
                tmp_path = tf.name

            if callable(effective_stage_cb):
                try:
                    effective_stage_cb("align")
                except Exception:
                    pass

            prep, meta = _resolve_template_and_prepare_cpu(
                img_bytes=job.img_bytes,
                tmp_path=tmp_path,
                img_name=job.img_name,
                template_id=template_id,
                dpi=dpi,
                exam_id=resolved_exam_id,
                include_choice_crops=include_crops_mode,
                envelope_template_cache=envelope_template_cache,
                cache_lock=cache_lock,
                engine=engine,
            )
            cpu_ms = (time.perf_counter() - t_c0) * 1000.0
            with results_lock:
                cpu_prep_times.append(cpu_ms)

            ai_q.put(_PreparedBundle(
                job=job,
                tmp_path=tmp_path,
                prep=prep,
                meta=meta,
                cpu_prep_ms=cpu_ms,
            ))
        except Exception as exc:
            if tmp_path and os.path.exists(tmp_path):
                try:
                    os.unlink(tmp_path)
                except OSError:
                    pass
            err_code, err_msg = classify_processing_exception(exc)
            _record_outcome(
                job.source_page_number,
                SheetProcessingOutcome(
                    outcome_type="failed",
                    summary=build_failure_sheet_summary(
                        filename=job.img_name,
                        sheet_sequence_number=job.sheet_sequence_number,
                        source_page_number=job.source_page_number,
                        error_code=err_code,
                        error_message=err_msg,
                    ),
                    error_code=err_code,
                ),
            )

    # ── Stage 1: CPU Workers ─────────────────────────────────────────────────
    def _cpu_worker():
        close_old_connections()
        try:
            while True:
                item = input_q.get()
                if item is _SENTINEL:
                    input_q.task_done()
                    break
                try:
                    _prepare_one_job(item)
                finally:
                    input_q.task_done()
        finally:
            close_old_connections()

    # ── Stage 2: Single Dedicated GPU Micro-Batcher ──────────────────────────
    def _gpu_batcher():
        wait_s = max(0.001, gpu_batch_wait_ms / 1000.0)
        done = False
        while not done:
            first = ai_q.get()
            if first is _SENTINEL:
                ai_q.task_done()
                break

            batch: List[_PreparedBundle] = [first]
            crops_acc = len(first.prep.get("sheet_ai_crops") or [])
            deadline = time.perf_counter() + wait_s

            while crops_acc < gpu_batch_max_crops:
                remaining = deadline - time.perf_counter()
                if remaining <= 0:
                    break
                try:
                    nxt = ai_q.get(timeout=remaining)
                except queue.Empty:
                    break
                if nxt is _SENTINEL:
                    ai_q.task_done()
                    done = True
                    break
                batch.append(nxt)
                crops_acc += len(nxt.prep.get("sheet_ai_crops") or [])

            # Flatten all crops across sheets in this micro-batch
            mega_crops = []
            slices: List[Tuple[int, int]] = []
            for b in batch:
                s_crops = b.prep.get("sheet_ai_crops") or []
                start = len(mega_crops)
                mega_crops.extend(s_crops)
                slices.append((start, len(mega_crops)))

            t_g0 = time.perf_counter()
            if callable(effective_stage_cb):
                try:
                    effective_stage_cb("ai")
                except Exception:
                    pass
            mega_preds: List[Dict[str, Any]] = []
            gpu_err: Optional[Exception] = None
            if mega_crops:
                try:
                    mega_preds = ai_verifier.predict_batch(mega_crops)
                except Exception as exc:
                    gpu_err = exc
            gpu_ms = (time.perf_counter() - t_g0) * 1000.0

            with results_lock:
                if mega_crops:
                    metrics.gpu_batches_executed += 1
                    metrics.total_crops_batched += len(mega_crops)
                    gpu_batch_times.append(gpu_ms)

            n_total_crops = max(len(mega_crops), 1)
            for b, (s0, s1) in zip(batch, slices):
                try:
                    if gpu_err is not None:
                        raise gpu_err
                    sheet_preds = mega_preds[s0:s1]
                    share_ms = round(gpu_ms * ((s1 - s0) / n_total_crops), 2) if mega_crops else 0.0
                    eng_res = engine.finalize_sheet_from_ai_preds(b.prep, sheet_preds, ai_ms=share_ms)
                    grade_dict = _wrap_engine_result_to_grade_dict(
                        eng_res,
                        b.meta,
                        render_annotated=render_annotated,
                    )
                    result_q.put(_GradedBundle(
                        job=b.job,
                        tmp_path=b.tmp_path,
                        grade_result=grade_dict,
                        cpu_prep_ms=b.cpu_prep_ms,
                        gpu_share_ms=share_ms,
                    ))
                except Exception as exc:
                    if b.tmp_path and os.path.exists(b.tmp_path):
                        try:
                            os.unlink(b.tmp_path)
                        except OSError:
                            pass
                    err_code, err_msg = classify_processing_exception(exc)
                    _record_outcome(
                        b.job.source_page_number,
                        SheetProcessingOutcome(
                            outcome_type="failed",
                            summary=build_failure_sheet_summary(
                                filename=b.job.img_name,
                                sheet_sequence_number=b.job.sheet_sequence_number,
                                source_page_number=b.job.source_page_number,
                                error_code=err_code,
                                error_message=err_msg,
                            ),
                            error_code=err_code,
                        ),
                    )
                finally:
                    ai_q.task_done()

    # ── Stage 3: DB Writer Workers ───────────────────────────────────────────
    def _db_worker():
        close_old_connections()
        try:
            while True:
                item = result_q.get()
                if item is _SENTINEL:
                    result_q.task_done()
                    break
                bundle: _GradedBundle = item
                job = bundle.job
                try:
                    t_d0 = time.perf_counter()
                    if not persist_to_db:
                        raw_res = bundle.grade_result
                    elif dry_run_rollback:
                        with transaction.atomic():
                            raw_res = _process_and_grade_image_file(
                                bundle.tmp_path,
                                original_filename=job.img_name,
                                template_id=template_id,
                                dpi=dpi,
                                exam_obj=exam_obj,
                                batch_obj=batch_record,
                                page_number=job.sheet_sequence_number,
                                request_user=user,
                                render_annotated=render_annotated,
                                store_annotated_on_disk=False,
                                stage_callback=effective_stage_cb,
                                envelope_template_cache=envelope_template_cache,
                                precomputed_grade_result=bundle.grade_result,
                            )
                            transaction.set_rollback(True)
                    else:
                        raw_res = _process_and_grade_image_file(
                            bundle.tmp_path,
                            original_filename=job.img_name,
                            template_id=template_id,
                            dpi=dpi,
                            exam_obj=exam_obj,
                            batch_obj=batch_record,
                            page_number=job.sheet_sequence_number,
                            request_user=user,
                            render_annotated=render_annotated,
                            store_annotated_on_disk=render_annotated,
                            stage_callback=effective_stage_cb,
                            envelope_template_cache=envelope_template_cache,
                            precomputed_grade_result=bundle.grade_result,
                        )
                    db_ms = (time.perf_counter() - t_d0) * 1000.0
                    with results_lock:
                        db_write_times.append(db_ms)

                    summary = normalize_sheet_summary(
                        raw_res,
                        job.img_name,
                        job.sheet_sequence_number,
                        request=request,
                        source_page_number=job.source_page_number,
                    )
                    if summary["processing_failed"]:
                        out = SheetProcessingOutcome(
                            outcome_type="failed",
                            summary=summary,
                            score=0.0,
                            error_code=ProcessingErrorCode.OMR_ENGINE_FAILURE,
                        )
                    elif summary["status"] == Submission.Status.COMPLETED:
                        out = SheetProcessingOutcome(
                            outcome_type="completed",
                            summary=summary,
                            score=summary["score"],
                        )
                    else:
                        out = SheetProcessingOutcome(
                            outcome_type="needs_review",
                            summary=summary,
                            score=summary["score"],
                        )
                    # Attach raw questions ONLY when caller explicitly requests parity inspection
                    if include_raw_questions:
                        summary["_questions"] = raw_res.get("questions", [])
                    _record_outcome(job.source_page_number, out)
                except Exception as exc:
                    err_code, err_msg = classify_processing_exception(exc)
                    o_type = "locked" if err_code == ProcessingErrorCode.LOCKED_IN_CONTROL else "failed"
                    _record_outcome(
                        job.source_page_number,
                        SheetProcessingOutcome(
                            outcome_type=o_type,
                            summary=build_failure_sheet_summary(
                                filename=job.img_name,
                                sheet_sequence_number=job.sheet_sequence_number,
                                source_page_number=job.source_page_number,
                                error_code=err_code,
                                error_message=err_msg,
                            ),
                            error_code=err_code,
                        ),
                    )
                finally:
                    if bundle.tmp_path and os.path.exists(bundle.tmp_path):
                        try:
                            os.unlink(bundle.tmp_path)
                        except OSError:
                            pass
                    result_q.task_done()
        finally:
            close_old_connections()

    # ── Launch Pipeline Threads ──────────────────────────────────────────────
    cpu_threads = [threading.Thread(target=_cpu_worker, name=f"omr-cpu-{i}", daemon=True) for i in range(n_cpu)]
    gpu_thread = threading.Thread(target=_gpu_batcher, name="omr-gpu-batcher", daemon=True)
    db_threads = [threading.Thread(target=_db_worker, name=f"omr-db-{i}", daemon=True) for i in range(n_db)]

    try:
        for t in db_threads:
            t.start()
        gpu_thread.start()

        # Seed validated Envelope Template Cache on Sheet #1 so Sheets 2..N hit cache immediately
        # while Sheet #1 overlaps into GPU/DB stages without blocking.
        if work_jobs:
            _prepare_one_job(work_jobs[0])
            for job in work_jobs[1:]:
                input_q.put(job)

        for t in cpu_threads:
            t.start()

        # Enqueue stop sentinels for CPU workers
        for _ in range(n_cpu):
            input_q.put(_SENTINEL)
        for t in cpu_threads:
            t.join()

        # Signal GPU batcher to drain & stop
        ai_q.put(_SENTINEL)
        gpu_thread.join()

        # Signal DB workers to drain & stop
        for _ in range(n_db):
            result_q.put(_SENTINEL)
        for t in db_threads:
            t.join()
    finally:
        cv2.setNumThreads(prev_cv_threads)

    # ── Aggregate Ordered Results & Metrics ──────────────────────────────────
    ordered_summaries: List[Dict[str, Any]] = []
    ordered_outcomes: List[SheetProcessingOutcome] = []
    for page_num in sorted(outcomes_by_page.keys()):
        out = outcomes_by_page[page_num]
        if out.outcome_type == "skipped_blank":
            metrics.skipped_blank += 1
            continue
        metrics.processed_sheets += 1
        ordered_outcomes.append(out)
        if out.outcome_type == "completed":
            metrics.completed += 1
        elif out.outcome_type == "needs_review":
            metrics.needs_review += 1
        elif out.outcome_type == "locked":
            metrics.locked += 1
        else:
            metrics.failed += 1
        if out.summary is not None:
            ordered_summaries.append(out.summary)
    metrics.outcomes_ordered = ordered_outcomes

    wall_s = max(time.perf_counter() - t_wall_0, 1e-6)
    metrics.wall_seconds = round(wall_s, 3)
    metrics.sheets_per_sec = round(metrics.processed_sheets / wall_s, 2)
    metrics.avg_crops_per_gpu_batch = (
        round(metrics.total_crops_batched / metrics.gpu_batches_executed, 1)
        if metrics.gpu_batches_executed
        else 0.0
    )
    metrics.avg_cpu_prep_ms = round(sum(cpu_prep_times) / len(cpu_prep_times), 1) if cpu_prep_times else 0.0
    metrics.avg_gpu_batch_ms = round(sum(gpu_batch_times) / len(gpu_batch_times), 1) if gpu_batch_times else 0.0
    metrics.avg_db_write_ms = round(sum(db_write_times) / len(db_write_times), 1) if db_write_times else 0.0

    return ordered_summaries, metrics
