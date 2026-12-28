"""Decode QR/Barcode labels from uploaded envelope photos or camera captures."""

from __future__ import annotations

import json
import logging
import re
from typing import Any

import cv2
import numpy as np

logger = logging.getLogger(__name__)
ENVELOPE_CODE_RE = re.compile(r"(ENV-[A-Za-z0-9_-]+)", re.IGNORECASE)


def _extract_envelope_code(raw_texts: list[str]) -> tuple[str | None, str | None]:
    """Extract an envelope_code (ENV-...) from decoded QR/barcode strings."""
    cleaned = [t.strip() for t in raw_texts if t and t.strip()]
    if not cleaned:
        return None, None

    # 1. Exact JSON payload containing envelope_code
    for text in cleaned:
        if text.startswith("{") and text.endswith("}"):
            try:
                data = json.loads(text)
            except ValueError:
                data = None
            if isinstance(data, dict):
                for key in ("envelope_code", "envelopeCode", "code", "env"):
                    val = str(data.get(key) or "").strip()
                    if val:
                        return val, text

    # 2. Match ENV-... pattern anywhere in text (URL, pipe-separated, etc.)
    for text in cleaned:
        m = ENVELOPE_CODE_RE.search(text)
        if m:
            return m.group(1), text

    # 3. Pipe-separated fallback or raw single token
    first = cleaned[0]
    if "|" in first:
        for part in first.split("|"):
            p = part.strip()
            if p.upper().startswith("ENV"):
                return p, first
    return first, first


def _decode_pass(gray: np.ndarray) -> list[str]:
    """Run all installed decoders (zxingcpp -> pyzbar -> OpenCV QRCodeDetector)."""
    found: list[str] = []

    try:
        import zxingcpp

        for res in zxingcpp.read_barcodes(gray):
            if res.text and res.text not in found:
                found.append(res.text)
    except Exception as exc:
        logger.warning("zxingcpp barcode decode failed: %s", exc)

    if not found:
        try:
            from pyzbar import pyzbar

            for obj in pyzbar.decode(gray):
                txt = obj.data.decode("utf-8", errors="ignore").strip()
                if txt and txt not in found:
                    found.append(txt)
        except Exception as exc:
            logger.warning("pyzbar barcode decode failed: %s", exc)

    if not found:
        try:
            det = cv2.QRCodeDetector()
            val, _, _ = det.detectAndDecode(gray)
            if val and val.strip():
                found.append(val.strip())
        except Exception as exc:
            logger.warning("OpenCV QRCodeDetector failed: %s", exc)

    return found


def _decode_from_gray(gray: np.ndarray) -> list[str]:
    """Decode QR/barcode from a grayscale image using progressive scale/contrast passes."""
    h, w = gray.shape[:2]
    candidates = [gray]
    if max(h, w) < 1200:
        scale = 1600 / max(1, max(h, w))
        candidates.append(cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC))
    candidates.append(cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 11))
    candidates.append(cv2.equalizeHist(gray))

    for pass_img in candidates:
        raw_texts = _decode_pass(pass_img)
        if raw_texts:
            return raw_texts
    return []


def _extract_pdf_page_grays(pdf_bytes: bytes, max_pages: int = 3) -> list[np.ndarray]:
    """Render first PDF pages (scanned label PDFs) to high-DPI grayscale arrays via PyMuPDF."""
    import fitz

    grays: list[np.ndarray] = []
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    try:
        for page_idx in range(min(len(doc), max_pages)):
            pix = doc[page_idx].get_pixmap(dpi=220, colorspace=fitz.csGRAY)
            arr = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width)
            grays.append(arr.copy())
    finally:
        doc.close()
    return grays


def decode_envelope_code_from_bytes(file_bytes: bytes) -> dict[str, Any]:
    """Decode QR/barcode from an image (JPG/PNG/WebP) or scanned PDF label."""
    if not file_bytes:
        return {"success": False, "code": "EMPTY_IMAGE", "message": "لم تصل أي بيانات ملف."}

    is_pdf = file_bytes[:5] == b"%PDF-"
    raw_texts: list[str] = []

    if is_pdf:
        try:
            page_grays = _extract_pdf_page_grays(file_bytes)
        except Exception as exc:
            logger.warning("PDF label render failed: %s", exc)
            return {"success": False, "code": "INVALID_PDF", "message": "تعذر قراءة ملف PDF. تأكد أنه ملف غير تالف وغير محمي بكلمة مرور."}
        for gray in page_grays:
            raw_texts = _decode_from_gray(gray)
            if raw_texts:
                break
    else:
        arr = np.frombuffer(file_bytes, dtype=np.uint8)
        img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if img is None:
            return {"success": False, "code": "INVALID_IMAGE", "message": "تعذر قراءة الملف. الصيغ المدعومة: JPG أو PNG أو WebP أو PDF."}
        raw_texts = _decode_from_gray(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY))

    envelope_code, raw = _extract_envelope_code(raw_texts)
    if not envelope_code:
        kind = "ملف PDF" if is_pdf else "الصورة"
        return {
            "success": False,
            "code": "NO_BARCODE_FOUND",
            "message": f"لم يتم العثور على باركود أو رمز QR واضح في {kind}. تأكد من وضوح ملصق المظروف.",
        }

    return {
        "success": True,
        "source_type": "pdf" if is_pdf else "image",
        "envelope_code": envelope_code,
        "raw_value": raw,
        "all_detected": raw_texts,
    }
