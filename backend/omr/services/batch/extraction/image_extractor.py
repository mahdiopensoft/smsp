"""
image_extractor.py — Unified extraction coordinator across images, TIFF, PDF, and ZIP.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Iterable, List, Tuple

from ..validation import (
    ArchivePolicy,
    MAX_SINGLE_UPLOAD_BYTES,
    MAX_TOTAL_UPLOAD_BYTES,
    UploadValidationError,
    validate_upload_file,
)
from .pdf_extractor import extract_pdf_pages
from .tiff_extractor import extract_multipage_tiff
from .zip_extractor import extract_zip_images

logger = logging.getLogger("omr.batch.extraction")


@dataclass
class RejectedUpload:
    filename: str
    code: str
    message: str

    def to_dict(self) -> dict[str, str]:
        return {
            "filename": self.filename,
            "code": self.code,
            "message": self.message,
        }


@dataclass
class ExtractionOutcome:
    images: List[Tuple[str, bytes]] = field(default_factory=list)
    rejected_files: List[RejectedUpload] = field(default_factory=list)


def extract_uploads_with_report(
    uploaded_files: Iterable[Any],
    *,
    dpi: int = 300,
    max_single_bytes: int = MAX_SINGLE_UPLOAD_BYTES,
    max_total_bytes: int = MAX_TOTAL_UPLOAD_BYTES,
    archive_policy: ArchivePolicy = ArchivePolicy(),
) -> ExtractionOutcome:
    """
    Validate and extract all uploaded files.
    Unlike legacy silent-ignore behavior, unsupported or malicious uploads are
    explicitly captured in `outcome.rejected_files` with structured error codes.
    """
    outcome = ExtractionOutcome()
    total_bytes = 0

    for up_file in uploaded_files:
        raw_name = getattr(up_file, "name", "") or "sheet.jpg"
        try:
            file_bytes = up_file.read()
            validated = validate_upload_file(
                raw_name,
                file_bytes,
                max_single_bytes=max_single_bytes,
            )
            total_bytes += validated.size_bytes
            if total_bytes > max_total_bytes:
                limit_mb = max_total_bytes // (1024 * 1024)
                raise UploadValidationError(
                    code="BATCH_UPLOAD_TOO_LARGE",
                    message=f"إجمالي حجم الملفات المرفوعة يتجاوز الحد الأقصى ({limit_mb} MB).",
                    filename=validated.filename,
                )

            if validated.extension == ".zip":
                outcome.images.extend(
                    extract_zip_images(
                        validated.filename,
                        validated.content,
                        policy=archive_policy,
                    )
                )
            elif validated.extension == ".pdf":
                outcome.images.extend(
                    extract_pdf_pages(validated.filename, validated.content, dpi=dpi)
                )
            elif validated.extension in (".tif", ".tiff"):
                outcome.images.extend(
                    extract_multipage_tiff(validated.filename, validated.content)
                )
            else:
                outcome.images.append((validated.filename, validated.content))

        except UploadValidationError as exc:
            logger.warning("Rejected upload [%s] %s: %s", exc.code, raw_name, exc.message)
            outcome.rejected_files.append(
                RejectedUpload(
                    filename=exc.filename or raw_name,
                    code=exc.code,
                    message=exc.message,
                )
            )

    return outcome


def extract_images_from_uploads(
    uploaded_files: Iterable[Any],
    dpi: int = 300,
) -> List[Tuple[str, bytes]]:
    """Backward-compatible helper returning only the extracted `(filename, bytes)` list."""
    return extract_uploads_with_report(uploaded_files, dpi=dpi).images
