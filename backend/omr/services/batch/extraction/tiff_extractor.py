"""
tiff_extractor.py — Single and multi-page TIFF extraction (Kodak/Fujitsu scanners).
"""

from __future__ import annotations

import io
import logging
import os
from typing import List, Tuple

logger = logging.getLogger("omr.batch.extraction.tiff")

MAX_TIFF_PAGES: int = 1000


def extract_multipage_tiff(
    filename: str,
    file_bytes: bytes,
    *,
    max_pages: int = MAX_TIFF_PAGES,
) -> List[Tuple[str, bytes]]:
    """Decompose single- or multi-page TIFF files into individual JPEG-encoded pages."""
    pages: List[Tuple[str, bytes]] = []
    try:
        from PIL import Image, ImageSequence

        base = os.path.splitext(filename)[0]
        with Image.open(io.BytesIO(file_bytes)) as im:
            n_frames = getattr(im, "n_frames", 1)
            if n_frames <= 1:
                return [(filename, file_bytes)]
            if n_frames > max_pages:
                logger.warning(
                    "TIFF %s has %d frames (> %d limit); truncating to safe limit.",
                    filename,
                    n_frames,
                    max_pages,
                )
            for idx, frame in enumerate(ImageSequence.Iterator(im)):
                if idx >= max_pages:
                    break
                buf = io.BytesIO()
                rgb = frame.convert("RGB") if frame.mode not in ("L", "RGB") else frame
                rgb.save(buf, format="JPEG", quality=90)
                pages.append((f"{base}_page_{idx + 1}.jpg", buf.getvalue()))
        return pages
    except Exception as exc:
        logger.warning("TIFF decomposition fallback for %s: %s", filename, exc)
        return [(filename, file_bytes)]
