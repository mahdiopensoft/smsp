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
from .sheet_processor import process_single_sheet

logger = logging.getLogger("omr.batch.processing.batch")
DEFAULT_PARALLEL_WORKERS = max(1, min(6, int(os.environ.get("OMR_BATCH_WORKERS", "4"))))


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

        if not use_parallel:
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
        else:
            # 1. Fast pre-assignment of deterministic sheet_sequence_number (skips blank duplex pages upfront)
            work_items = []
            for source_idx, (img_name, img_bytes) in enumerate(extracted_images):
                source_page_number = source_idx + 1
                if skip_blank_pages and is_blank_duplex_page(img_bytes):
                    skipped_blank_count += 1
                    tracker.finish_sheet("skipped_blank")
                    continue
                sheet_sequence_number += 1
                work_items.append((source_page_number, sheet_sequence_number, img_name, img_bytes))

            if work_items:
                # 2. Warmup Sheet #1 sequentially to seed validated Envelope Template Cache & GPU singletons cleanly
                first_src, first_seq, first_name, first_bytes = work_items[0]
                tracker.begin_sheet(source_index=first_src, filename=first_name)
                first_outcome = process_single_sheet(
                    img_name=first_name,
                    img_bytes=first_bytes,
                    source_page_number=first_src,
                    next_sheet_sequence_number=first_seq,
                    exam_obj=exam_obj,
                    batch_record=batch_record,
                    template_id=template_id,
                    dpi=dpi,
                    request_user=request_user,
                    request=request,
                    render_annotated=render_annotated,
                    skip_blank_pages=False,
                    grade_fn=grade_fn,
                    stage_callback=tracker.stage_callback if tracker.enabled else None,
                    envelope_template_cache=envelope_template_cache,
                )
                tracker.finish_sheet(first_outcome.outcome_type)
                ordered_outcomes: Dict[int, Any] = {first_seq: first_outcome}

                # 3. Process remaining sheets (2..N) in parallel across CPU workers (C++ OpenCV/zxingcpp release GIL)
                remaining = work_items[1:]
                if remaining:
                    from django.db import close_old_connections

                    def _worker_task(item):
                        src_pg, seq_no, fname, fbytes = item
                        try:
                            close_old_connections()
                            return seq_no, process_single_sheet(
                                img_name=fname,
                                img_bytes=fbytes,
                                source_page_number=src_pg,
                                next_sheet_sequence_number=seq_no,
                                exam_obj=exam_obj,
                                batch_record=batch_record,
                                template_id=template_id,
                                dpi=dpi,
                                request_user=request_user,
                                request=request,
                                render_annotated=render_annotated,
                                skip_blank_pages=False,
                                grade_fn=None,
                                stage_callback=tracker.stage_callback if tracker.enabled else None,
                                envelope_template_cache=envelope_template_cache,
                            )
                        finally:
                            close_old_connections()

                    eff_workers = min(configured_workers, len(remaining))
                    with ThreadPoolExecutor(max_workers=eff_workers) as pool:
                        futs = {pool.submit(_worker_task, it): it for it in remaining}
                        for fut in as_completed(futs):
                            seq_no, out_obj = fut.result()
                            ordered_outcomes[seq_no] = out_obj
                            tracker.finish_sheet(out_obj.outcome_type)

                # 4. Aggregate in strict deterministic sheet_sequence_number order (1..N)
                for seq_no in sorted(ordered_outcomes.keys()):
                    _record_outcome(ordered_outcomes[seq_no])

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
