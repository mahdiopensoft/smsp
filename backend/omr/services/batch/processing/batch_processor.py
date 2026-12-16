"""
batch_processor.py — Atomic batch orchestration with guaranteed terminal lifecycle state.
"""

from __future__ import annotations

import logging
import os
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any, Callable, Dict, Iterable, List, Optional

from django.utils import timezone

from ..extraction import extract_uploads_with_report
from ..persistence import BatchRepository
from ..progress import BatchProgressTracker
from ..validation import ArchivePolicy, is_blank_duplex_page
from .pipeline_engine import run_gpu_batched_pipeline
from .sheet_processor import process_single_sheet

logger = logging.getLogger("omr.batch.processing.batch")
CPU_CORES_TOTAL = os.cpu_count() or 1
_AUTO_WORKERS = min(4, max(1, CPU_CORES_TOTAL // 2))
DEFAULT_PARALLEL_WORKERS = max(
    1,
    min(6, int(os.environ.get("OMR_BATCH_WORKERS", str(_AUTO_WORKERS)))),
)


def run_batch_processing(
    *,
    uploaded_files: Iterable[Any],
    exam_obj: Any,
    template_id: str = "AUTO",
    dpi: int = 300,
    batch_title: Optional[str] = None,
    request_user: Any = None,
    request: Any = None,
    render_annotated: bool = False,
    skip_blank_pages: bool = True,
    archive_policy: ArchivePolicy = ArchivePolicy(),
    repository: BatchRepository = BatchRepository(),
    grade_fn: Optional[Callable[..., dict]] = None,
    progress_token: Optional[str] = None,
    max_workers: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Execute the unified OMR batch lifecycle:
      PENDING -> PROCESSING -> COMPLETED | PARTIALLY_COMPLETED | FAILED

    Guarantees via top-level `try ... finally` that `SubmissionBatch` ALWAYS reaches
    a terminal state with recorded counters and failure reason — even on unexpected crash.
    """
    from submissions.models.SubmissionBatch import SubmissionBatch

    user_id = getattr(request_user, "id", None) if (request_user and getattr(request_user, "is_authenticated", False)) else None
    tracker = BatchProgressTracker(progress_token, user_id=user_id)

    title = batch_title or f"دفعة مسح ضوئي {timezone.now().strftime('%Y-%m-%d %H:%M')}"
    batch_record = repository.create_pending_batch(
        name=title,
        exam_obj=exam_obj,
        uploaded_by=request_user,
    )

    finalized = False
    crash_reason = ""
    effective_total = 0
    processed_papers = 0
    failed_count = 0

    try:
        # Step 1: Validate & extract all uploads (rejects unsupported / zip-bomb files explicitly)
        tracker.start_extraction()
        extraction = extract_uploads_with_report(
            uploaded_files,
            dpi=dpi,
            archive_policy=archive_policy,
        )
        extracted_images = extraction.images
        rejected_dicts = [r.to_dict() for r in extraction.rejected_files]
        tracker.extraction_finished(
            source_total_pages=len(extracted_images),
            rejected_files=len(rejected_dicts),
            batch_id=batch_record.id,
        )

        if not extracted_images:
            fail_reason = (
                rejected_dicts[0]["message"]
                if rejected_dicts
                else "لم يتم العثور على أوراق صالحة داخل الملفات المرفوعة"
            )
            repository.finalize_batch(
                batch_record,
                status=SubmissionBatch.Status.FAILED,
                total_papers=0,
                processed_papers=0,
                failed_papers=len(rejected_dicts),
                notes=f"فشل استخراج الدفعة: {fail_reason}",
            )
            tracker.finish(status=SubmissionBatch.Status.FAILED, batch_id=batch_record.id, message=fail_reason)
            finalized = True
            return {
                "success": False,
                "http_status": 400,
                "batch_id": batch_record.id,
                "batch_status": SubmissionBatch.Status.FAILED,
                "error": fail_reason,
                "message": fail_reason,
                "rejected_files": rejected_dicts,
            }

        # Step 2: Transition PENDING -> PROCESSING
        repository.mark_processing(batch_record, total_papers=len(extracted_images))

        processed_sheets: List[Dict[str, Any]] = []
        success_count = 0
        needs_review_count = 0
        locked_count = 0
        skipped_blank_count = 0
        total_scores = 0.0
        error_breakdown: Counter[str] = Counter()

        # Unified page numbering:
        #   - source_page_number: 1-based original page index in uploaded files
        #   - sheet_sequence_number: 1-based effective non-blank sheet index (matches effective_total)
        sheet_sequence_number = 0
        envelope_template_cache: Dict[str, Any] = {}
        configured_workers = DEFAULT_PARALLEL_WORKERS if max_workers is None else max(1, int(max_workers))
        use_parallel = (
            configured_workers > 1
            and grade_fn is None
            and len(extracted_images) >= 2
        )

        def _record_outcome(outcome):
            nonlocal success_count, needs_review_count, locked_count, failed_count, total_scores, processed_papers
            if outcome.summary is not None:
                processed_sheets.append(outcome.summary)
            if outcome.outcome_type == "completed":
                success_count += 1
                total_scores += outcome.score
            elif outcome.outcome_type == "needs_review":
                needs_review_count += 1
                total_scores += outcome.score
            elif outcome.outcome_type == "locked":
                locked_count += 1
                if outcome.error_code:
                    error_breakdown[outcome.error_code.value] += 1
            else:
                failed_count += 1
                if outcome.error_code:
                    error_breakdown[outcome.error_code.value] += 1
            processed_papers = success_count + needs_review_count

        parallel_runtime: Dict[str, Any] = {
            "pipeline_mode": "gpu_batched_producer_consumer" if use_parallel else "sequential_single_sheet",
            "cpu_cores_total": CPU_CORES_TOTAL,
            "cpu_workers_used": 1,
            "db_workers_used": 1,
            "gpu_batches_executed": 0,
            "total_crops_batched": 0,
            "avg_crops_per_gpu_batch": 0.0,
            "sheets_per_sec": 0.0,
            "wall_seconds": 0.0,
        }

        if not use_parallel:
            import time as _time
            t_seq_0 = _time.perf_counter()
            for source_idx, (img_name, img_bytes) in enumerate(extracted_images):
                source_page_number = source_idx + 1
                tracker.begin_sheet(source_index=source_page_number, filename=img_name)
                outcome = process_single_sheet(
                    img_name=img_name,
                    img_bytes=img_bytes,
                    source_page_number=source_page_number,
                    next_sheet_sequence_number=sheet_sequence_number + 1,
                    exam_obj=exam_obj,
                    batch_record=batch_record,
                    template_id=template_id,
                    dpi=dpi,
                    request_user=request_user,
                    request=request,
                    render_annotated=render_annotated,
                    skip_blank_pages=skip_blank_pages,
                    grade_fn=grade_fn,
                    stage_callback=tracker.stage_callback if tracker.enabled else None,
                    envelope_template_cache=envelope_template_cache,
                )
                tracker.finish_sheet(outcome.outcome_type)
                if outcome.outcome_type == "skipped_blank":
                    skipped_blank_count += 1
                    continue
                sheet_sequence_number += 1
                _record_outcome(outcome)
            seq_wall = max(_time.perf_counter() - t_seq_0, 1e-6)
            parallel_runtime["wall_seconds"] = round(seq_wall, 3)
            parallel_runtime["sheets_per_sec"] = round(sheet_sequence_number / seq_wall, 2)
        else:
            # Live Producer–Consumer GPU-Batching Pipeline:
            # Input Queue -> N CPU Workers -> AI Queue -> Single GPU Micro-Batcher -> Result Queue -> DB Workers
            _, pipe_metrics = run_gpu_batched_pipeline(
                extracted_images=extracted_images,
                exam_obj=exam_obj,
                batch_record=batch_record,
                template_id=template_id,
                dpi=dpi,
                request_user=request_user,
                request=request,
                render_annotated=render_annotated,
                skip_blank_pages=skip_blank_pages,
                cpu_workers=configured_workers,
                db_workers=2,
                gpu_batch_max_crops=128,
                gpu_batch_wait_ms=12.0,
                persist_to_db=True,
                dry_run_rollback=False,
                progress_tracker=tracker,
                include_raw_questions=False,
            )
            skipped_blank_count = pipe_metrics.skipped_blank
            sheet_sequence_number = pipe_metrics.processed_sheets
            for out_obj in pipe_metrics.outcomes_ordered:
                _record_outcome(out_obj)
            parallel_runtime.update({
                "cpu_workers_used": pipe_metrics.cpu_workers_used,
                "db_workers_used": pipe_metrics.db_workers_used,
                "gpu_batches_executed": pipe_metrics.gpu_batches_executed,
                "total_crops_batched": pipe_metrics.total_crops_batched,
                "avg_crops_per_gpu_batch": pipe_metrics.avg_crops_per_gpu_batch,
                "sheets_per_sec": pipe_metrics.sheets_per_sec,
                "wall_seconds": pipe_metrics.wall_seconds,
            })

        effective_total = sheet_sequence_number
        processed_papers = success_count + needs_review_count

        # Collect structured failure diagnostics for every failed/locked sheet
        failure_details: List[Dict[str, Any]] = []
        for s in processed_sheets:
            if s.get("processing_failed") or str(s.get("status", "")).lower() in ("failed", "locked", "duplicate_seat_conflict"):
                p_err = s.get("processing_error") or {}
                failure_details.append({
                    "filename": s.get("filename", ""),
                    "source_page_number": s.get("source_page_number") or s.get("page_number"),
                    "error_code": p_err.get("code") or s.get("error_code") or "PROCESSING_FAILED",
                    "error_message": p_err.get("message") or s.get("error_message") or "فشل في معالجة الورقة",
                })
        for rej in rejected_dicts:
            failure_details.append({
                "filename": rej.get("filename", ""),
                "source_page_number": None,
                "error_code": rej.get("code") or "UPLOAD_REJECTED",
                "error_message": rej.get("message") or "ملف مرفوض",
            })

        first_failure_msg = failure_details[0]["error_message"] if failure_details else ""

        # Snapshot actual AI hardware/model readiness so frontend & logs know whether AI ran on GPU/CPU or failed to load
        ai_runtime: Dict[str, Any] = {}
        try:
            from omr.providers.master_yolo_verifier import get_ai_hardware_status
            ai_runtime = get_ai_hardware_status()
        except Exception as hw_err:
            ai_runtime = {
                "active_device": "unavailable",
                "is_gpu": False,
                "yolo_device": "error",
                "cnn_device": "error",
                "init_error": str(hw_err),
            }

        # Determine exact terminal batch status and honest user-facing message
        if effective_total == 0:
            terminal_status = SubmissionBatch.Status.FAILED
            notes = "جميع الصفحات المرفوعة كانت فارغة وتم تخطيها تلقائياً."
            user_message = notes
        elif failed_count == 0 and not rejected_dicts:
            terminal_status = SubmissionBatch.Status.COMPLETED
            notes = f"اكتملت المعالجة بنجاح ({processed_papers}/{effective_total})."
            user_message = f"اكتملت المعالجة الجماعية بنجاح ({processed_papers}/{effective_total} ورقة)"
        elif processed_papers > 0 or locked_count > 0:
            terminal_status = SubmissionBatch.Status.PARTIALLY_COMPLETED
            notes = (
                f"اكتمل جزئياً: معالجة {processed_papers}/{effective_total}، "
                f"فشل تقني {failed_count}، مرفوض {len(rejected_dicts)}، "
                f"تفصيل الأخطاء: {dict(error_breakdown)}"
            )
            user_message = (
                f"اكتمل التصحيح جزئياً ({processed_papers}/{effective_total} ورقة) — "
                f"فشلت {failed_count + len(rejected_dicts)} ورقة"
                + (f": {first_failure_msg}" if first_failure_msg else "")
            )
        else:
            terminal_status = SubmissionBatch.Status.FAILED
            notes = (
                f"فشلت جميع أوراق الدفعة ({failed_count}/{effective_total}). "
                f"تفصيل الأخطاء: {dict(error_breakdown)}"
            )
            user_message = (
                f"فشل تصحيح المظروف بالكامل ({failed_count}/{effective_total} ورقة)"
                + (f": {first_failure_msg}" if first_failure_msg else "")
            )

        repository.finalize_batch(
            batch_record,
            status=terminal_status,
            total_papers=effective_total,
            processed_papers=processed_papers,
            failed_papers=failed_count,
            notes=notes,
        )
        tracker.finish(
            status=terminal_status,
            batch_id=batch_record.id,
            message=user_message,
        )
        finalized = True

        repository.record_audit_log(
            batch_record=batch_record,
            request_user=request_user,
            effective_total=effective_total,
            success_count=success_count,
            needs_review_count=needs_review_count,
            locked_count=locked_count,
            failed_count=failed_count,
            rejected_count=len(rejected_dicts),
        )

        graded_cnt = max(1, processed_papers)
        return {
            "success": terminal_status != SubmissionBatch.Status.FAILED,
            "http_status": 200,
            "message": user_message,
            "error": first_failure_msg if terminal_status == SubmissionBatch.Status.FAILED else "",
            "batch_id": batch_record.id,
            "batch_name": batch_record.name,
            "batch_status": terminal_status,
            "total_papers": effective_total,
            "source_total_pages": len(extracted_images),
            "skipped_blank_pages": skipped_blank_count,
            "completed_count": success_count,
            "needs_review_count": needs_review_count,
            "locked_count": locked_count,
            "failed_count": failed_count,
            "rejected_files": rejected_dicts,
            "error_breakdown": dict(error_breakdown),
            "failure_details": failure_details,
            "ai_runtime": ai_runtime,
            "parallel_runtime": parallel_runtime,
            "average_score": round(total_scores / float(graded_cnt), 2),
            "sheets": processed_sheets,
        }

    except BaseException as exc:
        crash_reason = f"{type(exc).__name__}: {exc}"
        logger.exception("Unhandled fatal error in OMR batch #%s: %s", batch_record.id, crash_reason)
        raise

    finally:
        # Atomic lifecycle safety net: NEVER leave a batch stuck in PENDING or PROCESSING
        if not finalized:
            try:
                repository.finalize_batch(
                    batch_record,
                    status=SubmissionBatch.Status.FAILED,
                    total_papers=effective_total,
                    processed_papers=processed_papers,
                    failed_papers=failed_count,
                    notes=f"توقف غير متوقع أثناء المعالجة (تم إنهاء الدفعة تلقائياً): {crash_reason or 'Interrupted'}",
                )
            except Exception as finalize_err:
                logger.critical(
                    "Failed to finalize crashed batch #%s: %s",
                    getattr(batch_record, "id", "?"),
                    finalize_err,
                )
            tracker.finish(
                status="failed",
                batch_id=getattr(batch_record, "id", None),
                message=f"توقف غير متوقع: {crash_reason or 'Interrupted'}",
            )
