"""
batch_service.py — Thin Orchestrator Facade for the Modular OMR Batch Pipeline.
==============================================================================
Delegates all extraction, validation, processing, error classification, and
persistence responsibilities to `omr.services.batch.*` while maintaining 100%
backward compatibility for:
  - POST /api/submissions/submissions/bulk-upload/
  - POST /api/omr/batch-scan/
  - Server-Side Hot-Folder Industrial Scanner Daemon
  - Existing unit/integration test suites
"""

from __future__ import annotations

from omr.services.batch.extraction import (
    ExtractionOutcome,
    RejectedUpload,
    extract_images_from_uploads,
    extract_uploads_with_report,
)
from omr.services.batch.persistence import BatchRepository
from omr.services.batch.processing import (
    ProcessingErrorCode,
    ReviewReason,
    classify_processing_exception,
    normalize_sheet_summary as _normalize_sheet_summary,
)
from omr.services.batch.service import process_batch_uploads
from omr.services.batch.validation import (
    ArchivePolicy,
    CorruptedImageError,
    IMAGE_EXTENSIONS,
    UploadValidationError,
    is_blank_duplex_page,
)

__all__ = [
    "ArchivePolicy",
    "BatchRepository",
    "CorruptedImageError",
    "ExtractionOutcome",
    "IMAGE_EXTENSIONS",
    "ProcessingErrorCode",
    "RejectedUpload",
    "ReviewReason",
    "UploadValidationError",
    "_normalize_sheet_summary",
    "classify_processing_exception",
    "extract_images_from_uploads",
    "extract_uploads_with_report",
    "is_blank_duplex_page",
    "process_batch_uploads",
]
