"""
bubble_standardizer.py — Enterprise OMR Bubble Standardization Pipeline
=======================================================================
Replaces legacy BubbleNormalizer with a robust, mathematically sound
pre-conditioning pipeline:
  1. Aspect-Ratio Preserving Symmetric Padding (Zero Distortion Centering).
  2. Adaptive CLAHE Grid Sizing (Eliminates mosaic noise on low DPI).
  3. Image Quality Assessment (IQA: Blur, Low Texture, Contrast).
"""

import cv2
import numpy as np
from typing import Optional, List, Tuple, Dict, Any


OUTPUT_SIZE = 48


class BubbleStandardizer:
    """
    Zero-Skew Illumination-Invariant Bubble Standardizer (v5).
    Exact bit-for-bit parity with AI_Repository/ai_core/contracts/standardizer_v5.py:
      1. Aspect-ratio preserving padding using natural paper tone (no BORDER_REFLECT_101).
      2. No HoughCircles radius*1.30 shrinking (eliminates scale-cliff collapse).
      3. Smooth paper-white illumination division (preserves ink darkness without CLAHE grain).
    """

    def __init__(self, output_size: int = OUTPUT_SIZE, clahe_clip: float = 2.0):
        self.output_size = output_size
        self.clahe_clip = clahe_clip

    def standardize(self, crop: np.ndarray) -> np.ndarray:
        """Main entry point: converts any raw crop to standardized 48x48 float32 in [0, 1]."""
        if crop is None or crop.size == 0:
            return np.ones((self.output_size, self.output_size), dtype=np.float32)

        gray = self._to_gray(crop)
        if gray.dtype != np.uint8:
            scale = 255.0 if float(np.max(gray)) <= 1.05 else 1.0
            gray = np.clip(gray * scale, 0, 255).astype(np.uint8)

        h, w = gray.shape[:2]
        if h < 4 or w < 4:
            return np.ones((self.output_size, self.output_size), dtype=np.float32)

        # 1. Pad to square only when non-square using natural paper tone
        if h != w:
            side = max(h, w)
            bg_val = int(np.percentile(gray, 90))
            top = (side - h) // 2
            bottom = side - h - top
            left = (side - w) // 2
            right = side - w - left
            sq = cv2.copyMakeBorder(gray, top, bottom, left, right, cv2.BORDER_CONSTANT, value=bg_val)
        else:
            sq = gray

        # 2. Smooth illumination normalization using border + image paper-white percentile
        border_pixels = np.concatenate([sq[0, :], sq[-1, :], sq[:, 0], sq[:, -1]])
        paper_est = max(float(np.percentile(border_pixels, 85)), float(np.percentile(sq, 92)), 115.0)
        norm = np.clip(sq.astype(np.float32) / paper_est, 0.0, 1.0)

        # 3. Clean area-preserving resize to 48x48
        if norm.shape[0] != self.output_size or norm.shape[1] != self.output_size:
            interp = cv2.INTER_AREA if norm.shape[0] > self.output_size else cv2.INTER_LINEAR
            norm = cv2.resize(norm, (self.output_size, self.output_size), interpolation=interp)

        return np.clip(norm, 0.0, 1.0).astype(np.float32)

    # Backward compatibility alias
    def normalize(self, crop: np.ndarray) -> np.ndarray:
        return self.standardize(crop)

    def standardize_batch(self, crops: List[np.ndarray]) -> np.ndarray:
        """Batch standardization returning stacked (N, 48, 48) array."""
        if not crops:
            return np.empty((0, self.output_size, self.output_size), dtype=np.float32)
        return np.stack([self.standardize(c) for c in crops], axis=0)

    def normalize_batch(self, crops: List[np.ndarray]) -> np.ndarray:
        return self.standardize_batch(crops)

    @staticmethod
    def _to_gray(img: np.ndarray) -> np.ndarray:
        if img.ndim == 3:
            if img.shape[2] == 4:
                return cv2.cvtColor(img, cv2.COLOR_BGRA2GRAY)
            if img.shape[2] == 1:
                return img[:, :, 0].copy()
            return cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        return img.copy()

    @staticmethod
    def assess_quality(crop: np.ndarray) -> Dict[str, Any]:
        """Fast Image Quality Assessment (IQA) for blur and low contrast."""
        if crop is None or crop.size == 0:
            return {"is_valid": False, "reason": "EMPTY_CROP", "blur_variance": 0.0}

        gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY) if crop.ndim == 3 else crop
        std = float(np.std(gray))
        if std < 10.0:
            return {"is_valid": False, "reason": "LOW_TEXTURE_SOLID", "std_dev": round(std, 2)}

        blur_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())
        is_blurry = blur_var < 15.0
        return {
            "is_valid": not is_blurry,
            "reason": "MOTION_BLUR" if is_blurry else "OK",
            "blur_variance": round(blur_var, 2),
            "std_dev": round(std, 2)
        }
