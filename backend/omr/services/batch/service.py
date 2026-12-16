"""
service.py — Public application service entry point for the modular OMR batch package.
"""

from __future__ import annotations

from typing import Any, Callable, Dict, Iterable, Optional

from .extraction import extract_images_from_uploads, extract_uploads_with_report
from .persistence import BatchRepository
from .processing import (
    ProcessingErrorCode,
    ReviewReason,
    classify_processing_exception,
    normalize_sheet_summary,
    run_batch_processing,
)
from .validation import ArchivePolicy, IMAGE_EXTENSIONS, is_blank_duplex_page


def process_batch_uploads(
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
    repository: Optional[BatchRepository] = None,
    grade_fn: Optional[Callable[..., dict]] = None,
    progress_token: Optional[str] = None,
    max_workers: Optional[int] = None,
) -> Dict[str, Any]:
    """Orchestrate an atomic, security-hardened OMR batch grading run."""
    return run_batch_processing(
        uploaded_files=uploaded_files,
        exam_obj=exam_obj,
        template_id=template_id,
        dpi=dpi,
        batch_title=batch_title,
        request_user=request_user,
        request=request,
        render_annotated=render_annotated,
        skip_blank_pages=skip_blank_pages,
        archive_policy=archive_policy,
        repository=repository or BatchRepository(),
        grade_fn=grade_fn,
        progress_token=progress_token,
        max_workers=max_workers,
    )


__all__ = [
    "ArchivePolicy",
    "BatchRepository",
    "IMAGE_EXTENSIONS",
    "ProcessingErrorCode",
    "ReviewReason",
    "classify_processing_exception",
    "extract_images_from_uploads",
    "extract_uploads_with_report",
    "is_blank_duplex_page",
    "normalize_sheet_summary",
    "process_batch_uploads",
]
