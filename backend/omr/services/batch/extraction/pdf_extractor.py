"""
pdf_extractor.py — Multi-page PDF rasterization via PyMuPDF (fitz).
"""

from __future__ import annotations

import logging
import os
from typing import List, Tuple

from ..validation import UploadValidationError

logger = logging.getLogger("omr.batch.extraction.pdf")

MAX_PDF_PAGES: int = 1000


def extract_pdf_pages(
    filename: str,
    file_bytes: bytes,
    *,
    dpi: int = 300,
    max_pages: int = MAX_PDF_PAGES,
) -> List[Tuple[str, bytes]]:
    """Render each PDF page as a fast JPEG image at the requested DPI."""
    try:
        import fitz
    except ImportError as exc:
        raise UploadValidationError(
            code="PDF_ENGINE_UNAVAILABLE",
            message=f"مكتبة قراءة ملفات PDF (PyMuPDF) غير متوفرة على الخادم: {filename}",
            filename=filename,
        ) from exc

    pages: List[Tuple[str, bytes]] = []
    try:
        doc = fitz.open(stream=file_bytes, filetype="pdf")
    except Exception as exc:
        raise UploadValidationError(
            code="CORRUPTED_PDF",
            message=f"ملف PDF تالف أو غير قابل للقراءة: {filename}",
            filename=filename,
        ) from exc

    try:
        page_count = len(doc)
        if page_count > max_pages:
            raise UploadValidationError(
                code="PDF_TOO_MANY_PAGES",
                message=f"عدد صفحات ملف PDF ({page_count}) يتجاوز الحد الأقصى المسموح ({max_pages}): {filename}",
                filename=filename,
            )
        base = os.path.splitext(filename)[0]
        for p_idx in range(page_count):
            pix = doc[p_idx].get_pixmap(dpi=dpi)
            pages.append((f"{base}_page_{p_idx + 1}.jpg", pix.tobytes("jpeg")))
    finally:
        doc.close()

    return pages
