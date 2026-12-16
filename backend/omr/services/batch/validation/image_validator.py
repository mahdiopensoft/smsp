"""
image_validator.py — Image integrity & blank-duplex page validation.
"""

from __future__ import annotations

import cv2
import numpy as np

MIN_IMAGE_DIMENSION: int = 80
MAX_IMAGE_DIMENSION: int = 12000


class CorruptedImageError(ValueError):
    """Raised when an extracted image cannot be decoded or has invalid dimensions."""

    def __init__(self, message: str, filename: str = ""):
        super().__init__(message)
        self.code = "CORRUPTED_IMAGE"
        self.message = message
        self.filename = filename


def decode_and_validate_image(img_bytes: bytes, filename: str = "") -> np.ndarray:
    """
    Decode image bytes via OpenCV and verify non-empty valid raster dimensions.
    Raises CorruptedImageError on truncated/unreadable images so they are classified
    cleanly as CORRUPTED_IMAGE instead of generic OMR engine errors.
    """
    if not img_bytes:
        raise CorruptedImageError(f"بيانات الصورة فارغة: {filename}", filename=filename)

    arr = np.frombuffer(img_bytes, dtype=np.uint8)
    gray = cv2.imdecode(arr, cv2.IMREAD_GRAYSCALE)
    if gray is None or gray.size == 0:
        raise CorruptedImageError(f"الصورة تالفة أو غير قابلة للقراءة: {filename}", filename=filename)

    h, w = gray.shape[:2]
    if h < MIN_IMAGE_DIMENSION or w < MIN_IMAGE_DIMENSION:
        raise CorruptedImageError(
            f"أبعاد الصورة صغيرة جداً ({w}x{h}) ولا تصلح لورقة إجابة: {filename}",
            filename=filename,
        )
    if h > MAX_IMAGE_DIMENSION or w > MAX_IMAGE_DIMENSION:
        raise CorruptedImageError(
            f"أبعاد الصورة كبيرة جداً ({w}x{h}) وتتجاوز الحد الآمن: {filename}",
            filename=filename,
        )

    return gray


def is_blank_duplex_page(
    img_bytes: bytes,
    std_thr: float = 10.0,
    mean_thr: float = 240.0,
    *,
    predecoded_gray: np.ndarray | None = None,
) -> bool:
    """Detect blank back pages emitted by high-speed duplex sheet-fed scanners."""
    try:
        gray = predecoded_gray
        if gray is None:
            arr = np.frombuffer(img_bytes, dtype=np.uint8)
            gray = cv2.imdecode(arr, cv2.IMREAD_GRAYSCALE)
        if gray is None:
            return False
        return float(np.std(gray)) < std_thr and float(np.mean(gray)) > mean_thr
    except Exception:
        return False
