"""
upload_validator.py — Strict upload file validation before extraction.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Tuple

IMAGE_EXTENSIONS: Tuple[str, ...] = (".png", ".jpg", ".jpeg", ".tif", ".tiff", ".webp")
ARCHIVE_EXTENSIONS: Tuple[str, ...] = (".zip",)
DOCUMENT_EXTENSIONS: Tuple[str, ...] = (".pdf",)
SUPPORTED_UPLOAD_EXTENSIONS: Tuple[str, ...] = (
    IMAGE_EXTENSIONS + ARCHIVE_EXTENSIONS + DOCUMENT_EXTENSIONS
)

# Production upload safety limits (bytes)
MAX_SINGLE_UPLOAD_BYTES: int = 150 * 1024 * 1024  # 150 MB per uploaded file/archive
MAX_TOTAL_UPLOAD_BYTES: int = 250 * 1024 * 1024   # 250 MB per batch request


class UploadValidationError(ValueError):
    """Raised when an uploaded file fails security or format validation."""

    def __init__(self, code: str, message: str, filename: str = ""):
        super().__init__(message)
        self.code = code
        self.message = message
        self.filename = filename


@dataclass(frozen=True)
class ValidatedUpload:
    filename: str
    extension: str
    content: bytes
    size_bytes: int


def validate_upload_file(
    filename: str,
    file_bytes: bytes,
    *,
    max_single_bytes: int = MAX_SINGLE_UPLOAD_BYTES,
) -> ValidatedUpload:
    """
    Validate file name, extension, non-empty payload, and size ceiling.
    Rejects unsupported extensions explicitly instead of silently ignoring them.
    """
    safe_name = os.path.basename((filename or "").strip())
    if not safe_name:
        raise UploadValidationError(
            code="INVALID_FILENAME",
            message="اسم الملف المرفوع غير صالح أو فارغ.",
            filename=filename or "",
        )

    ext = os.path.splitext(safe_name)[1].lower()
    if ext not in SUPPORTED_UPLOAD_EXTENSIONS:
        raise UploadValidationError(
            code="UNSUPPORTED_FILE_TYPE",
            message=f"نوع الملف غير مدعوم ({ext or 'بدون امتداد'}). الأنواع المسموحة: JPG, PNG, WEBP, TIFF, PDF, ZIP.",
            filename=safe_name,
        )

    if not file_bytes:
        raise UploadValidationError(
            code="EMPTY_FILE",
            message=f"الملف فارغ (0 بايت): {safe_name}",
            filename=safe_name,
        )

    size_bytes = len(file_bytes)
    if size_bytes > max_single_bytes:
        limit_mb = max_single_bytes // (1024 * 1024)
        raise UploadValidationError(
            code="FILE_TOO_LARGE",
            message=f"حجم الملف يتجاوز الحد الأقصى المسموح ({limit_mb} MB): {safe_name}",
            filename=safe_name,
        )

    return ValidatedUpload(
        filename=safe_name,
        extension=ext,
        content=file_bytes,
        size_bytes=size_bytes,
    )
