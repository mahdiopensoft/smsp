"""
sheet_processor.py — Single-sheet validation, temp-file lifecycle, OMR grading, and error classification.
"""

from __future__ import annotations

import logging
import os
import tempfile
from typing import Any, Callable, Optional

from ..validation import CorruptedImageError, decode_and_validate_image, is_blank_duplex_page
from .processing_result import (
    ProcessingErrorCode,
    SheetProcessingOutcome,
    build_failure_sheet_summary,
    classify_processing_exception,
    normalize_sheet_summary,
)

logger = logging.getLogger("omr.batch.processing.sheet")


def process_single_sheet(
    *,
    img_name: str,
    img_bytes: bytes,
    source_page_number: int,
    next_sheet_sequence_number: int,
    exam_obj: Any,
    batch_record: Any,
    template_id: str = "AUTO",
    dpi: int = 300,
    request_user: Any = None,
    request: Any = None,
    render_annotated: bool = False,
    skip_blank_pages: bool = True,
    grade_fn: Optional[Callable[..., dict]] = None,
    stage_callback: Optional[Callable[[str], None]] = None,
    envelope_template_cache: Optional[dict] = None,
) -> SheetProcessingOutcome:
    """
    Validate, optionally skip blank duplex pages, grade one sheet via the OMR engine,
    and classify any failure cleanly without mislabeling technical faults as `needs_review`.
    """
    from submissions.models.Submission import Submission

    # 1. Validate raster integrity first (detects CORRUPTED_IMAGE before hitting OMR)
    try:
        gray = decode_and_validate_image(img_bytes, filename=img_name)
    except CorruptedImageError as img_err:
        logger.warning("Corrupted image at source page %d (%s): %s", source_page_number, img_name, img_err.message)
        return SheetProcessingOutcome(
            outcome_type="failed",
            summary=build_failure_sheet_summary(
                filename=img_name,
                sheet_sequence_number=next_sheet_sequence_number,
                source_page_number=source_page_number,
                error_code=ProcessingErrorCode.CORRUPTED_IMAGE,
                error_message=img_err.message,
            ),
            error_code=ProcessingErrorCode.CORRUPTED_IMAGE,
        )

    # 2. Skip blank duplex back pages using the already-decoded grayscale array
    if skip_blank_pages and is_blank_duplex_page(img_bytes, predecoded_gray=gray):
        logger.info("Auto-skipped blank duplex page (source #%d): %s", source_page_number, img_name)
        return SheetProcessingOutcome(outcome_type="skipped_blank")

    # 3. Grade via unified OMR engine with guaranteed temp-file cleanup
    accepts_stage_cb = False
    accepts_tpl_cache = False
    if grade_fn is None:
        from omr.api import _process_and_grade_image_file
        grade_fn = _process_and_grade_image_file
        accepts_stage_cb = True
        accepts_tpl_cache = True
    elif stage_callback is not None or envelope_template_cache is not None:
        import inspect
        try:
            sig = inspect.signature(grade_fn)
            has_varkw = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in sig.parameters.values())
            accepts_stage_cb = "stage_callback" in sig.parameters or has_varkw
            accepts_tpl_cache = "envelope_template_cache" in sig.parameters or has_varkw
        except Exception:
            accepts_stage_cb = False
            accepts_tpl_cache = False

    suffix = os.path.splitext(img_name)[1] or ".jpg"
    tmp_path = ""
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp_f:
            tmp_f.write(img_bytes)
            tmp_path = tmp_f.name

        user = request_user if (request_user and getattr(request_user, "is_authenticated", False)) else None
        grade_kwargs = dict(
            original_filename=img_name,
            template_id=template_id,
            dpi=dpi,
            exam_obj=exam_obj,
            batch_obj=batch_record,
            page_number=next_sheet_sequence_number,
            request_user=user,
            render_annotated=render_annotated,
            store_annotated_on_disk=render_annotated,
        )
        if accepts_stage_cb and stage_callback is not None:
            grade_kwargs["stage_callback"] = stage_callback
        if accepts_tpl_cache and envelope_template_cache is not None:
            grade_kwargs["envelope_template_cache"] = envelope_template_cache

        raw_res = grade_fn(tmp_path, **grade_kwargs)
        summary = normalize_sheet_summary(
            raw_res,
            img_name,
            next_sheet_sequence_number,
            request=request,
            source_page_number=source_page_number,
        )

        if summary["processing_failed"]:
            return SheetProcessingOutcome(
                outcome_type="failed",
                summary=summary,
                score=0.0,
                error_code=ProcessingErrorCode.OMR_ENGINE_FAILURE,
            )

        if summary["status"] == Submission.Status.COMPLETED:
            return SheetProcessingOutcome(
                outcome_type="completed",
                summary=summary,
                score=summary["score"],
            )

        return SheetProcessingOutcome(
            outcome_type="needs_review",
            summary=summary,
            score=summary["score"],
        )

    except Exception as sheet_err:
        err_code, err_msg = classify_processing_exception(sheet_err)
        if err_code == ProcessingErrorCode.LOCKED_IN_CONTROL:
            logger.info("Sheet locked in control (%s): %s", img_name, err_msg)
            return SheetProcessingOutcome(
                outcome_type="locked",
                summary=build_failure_sheet_summary(
                    filename=img_name,
                    sheet_sequence_number=next_sheet_sequence_number,
                    source_page_number=source_page_number,
                    error_code=err_code,
                    error_message=err_msg,
                ),
                error_code=err_code,
            )

        logger.exception("Error processing sheet %s [%s]: %s", img_name, err_code.value, err_msg)
        return SheetProcessingOutcome(
            outcome_type="failed",
            summary=build_failure_sheet_summary(
                filename=img_name,
                sheet_sequence_number=next_sheet_sequence_number,
                source_page_number=source_page_number,
                error_code=err_code,
                error_message=err_msg,
            ),
            error_code=err_code,
        )
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.unlink(tmp_path)
            except OSError:
                logger.warning("Failed to remove temporary file: %s", tmp_path)
