"""QR/barcode decoder, blank-page detector & governance router for scanned OMR sheets."""

from __future__ import annotations

import json
import re
from typing import Any

import cv2
import numpy as np

from exams.models.StudentExamRegistration import StudentExamRegistration
from omr.models.OMRQuarantineItem import OMRQuarantineItem
from omr.services.envelope_barcode_decoder import _decode_pass
from submissions.models.Submission import Submission

# Official sheet QR format from YemeniMinistrySheet.vue: `{subject_code}P.{model_num}N{seat_number}`
SHEET_QR_RE = re.compile(r"^\s*([A-Za-z0-9]+)\s*P\.\s*([A-Za-z0-9]+)\s*N\s*([A-Za-z0-9-]+)\s*$", re.IGNORECASE)
SEAT_ONLY_RE = re.compile(r"^\s*(\d{3,16})\s*$")


def is_blank_page(gray: np.ndarray, ink_threshold: int = 215, max_ink_ratio: float = 0.0025) -> bool:
    """Detect empty duplex back pages without flagging lightly shaded answer sheets."""
    if gray is None or gray.size == 0:
        return True
    h, w = gray.shape[:2]
    # Crop 3% outer scanner-edge margin to ignore dark scanner shadows/borders.
    my, mx = max(1, int(h * 0.03)), max(1, int(w * 0.03))
    inner = gray[my : h - my, mx : w - mx] if (h > 2 * my and w > 2 * mx) else gray
    dark_ratio = float(np.count_nonzero(inner < ink_threshold)) / float(inner.size)
    return dark_ratio < max_ink_ratio and float(np.std(inner)) < 12.0


def parse_sheet_qr_payload(raw_texts: list[str]) -> dict[str, str]:
    """Extract subject_code, model_code, and seat_number from decoded QR/barcode texts."""
    cleaned = [t.strip() for t in raw_texts if t and t.strip()]
    if not cleaned:
        return {"raw": "", "subject_code": "", "model_code": "", "seat_number": ""}

    # 0. Envelope cover / summary report sheet (`ENV|{envelope_code}|CENTER|...`)
    for text in cleaned:
        if text.upper().startswith("ENV|"):
            parts = [p.strip() for p in text.split("|") if p.strip()]
            return {
                "raw": text,
                "exam_code": "",
                "subject_code": "",
                "model_code": "",
                "seat_number": "",
                "is_envelope_cover": "1",
                "envelope_code": parts[1] if len(parts) > 1 else "",
            }

    # 1. Pipe-separated official exam sheet format `{exam_code}|{model_code}|{seat_number}` (3 parts only)
    for text in cleaned:
        if "|" in text:
            parts = [p.strip() for p in text.split("|") if p.strip()]
            if len(parts) == 3 and re.match(r"^[A-Za-z0-9-]+$", parts[-1]):
                return {
                    "raw": text,
                    "exam_code": parts[0],
                    "subject_code": "",
                    "model_code": parts[1],
                    "seat_number": parts[2],
                }

    # 2. Exact Yemeni Ministry QR format `{subj}P.{model}N{seat}`
    for text in cleaned:
        match = SHEET_QR_RE.match(text)
        if match:
            return {
                "raw": text,
                "exam_code": "",
                "subject_code": match.group(1),
                "model_code": match.group(2),
                "seat_number": match.group(3),
            }

    # 3. JSON payload fallback (if custom template emitted JSON)
    for text in cleaned:
        if text.startswith("{") and text.endswith("}"):
            try:
                data = json.loads(text)
            except ValueError:
                data = None
            if isinstance(data, dict):
                seat = str(data.get("seat_number") or data.get("seat") or data.get("seatNumber") or "").strip()
                if seat:
                    return {
                        "raw": text,
                        "exam_code": str(data.get("exam_code") or data.get("uniqueCode") or "").strip(),
                        "subject_code": str(data.get("subject_code") or "").strip(),
                        "model_code": str(data.get("model_code") or data.get("version") or "").strip(),
                        "seat_number": seat,
                    }

    # 4. 1D barcode containing numeric seat_number only
    for text in cleaned:
        match = SEAT_ONLY_RE.match(text)
        if match:
            return {"raw": text, "exam_code": "", "subject_code": "", "model_code": "", "seat_number": match.group(1)}

    return {"raw": cleaned[0], "exam_code": "", "subject_code": "", "model_code": "", "seat_number": ""}


def decode_sheet_barcodes(gray: np.ndarray) -> list[str]:
    """Run fast-first multi-pass QR/barcode decoding optimized for full-page OMR scans."""
    h, w = gray.shape[:2]
    all_found: list[str] = []

    def _collect(img_pass: np.ndarray) -> bool:
        for text in _decode_pass(img_pass):
            if text not in all_found:
                all_found.append(text)
        return any(
            SHEET_QR_RE.match(t) or t.upper().startswith("ENV|") or ("|" in t and len(t.split("|")) == 3)
            for t in all_found
        )

    # Fast pass 1: crisp scans read cleanly at 1400px (5-6x faster than full A4/A5)
    if max(h, w) > 1500:
        scale = 1400.0 / float(max(h, w))
        if _collect(cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)):
            return all_found

    if _collect(gray):
        return all_found

    if max(h, w) < 1100:
        scale = 1500.0 / float(max(1, max(h, w)))
        if _collect(cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)):
            return all_found

    _collect(cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 11))
    return all_found


def _norm_digits(value: Any) -> str:
    digits = re.sub(r"\D+", "", str(value or ""))
    return digits.lstrip("0") or ("0" if digits else "")


def _allowed_exam_subject_digits(exam) -> set[str]:
    """Return authoritative numeric subject IDs matching format_omr_qr_value (`exam.subject_id or exam.id`)."""
    allowed: set[str] = set()
    for val in (getattr(exam, "subject_id", None), getattr(exam, "school_subject_id", None)):
        norm = _norm_digits(val)
        if norm:
            allowed.add(norm)
    if not allowed:
        norm_id = _norm_digits(getattr(exam, "id", None))
        if norm_id:
            allowed.add(norm_id)
    return allowed


def route_scanned_sheet(
    exam,
    image_bytes: bytes,
    file_sha256: str,
    expected_envelope=None,
    intake_mode: str = "auto_qr_sort",
) -> dict[str, Any]:
    """Classify one scanned page image into `archive` or a strict `quarantine` reason."""
    base: dict[str, Any] = {
        "disposition": "quarantine",
        "reason": "",
        "details": "",
        "registration": None,
        "envelope": None,
        "detected_qr": "",
        "detected_seat": "",
        "detected_subject_code": "",
        "detected_model_code": "",
    }

    if not image_bytes:
        return {**base, "reason": OMRQuarantineItem.Reason.CORRUPT_FILE, "details": "ملف فارغ بلا بيانات."}

    arr = np.frombuffer(image_bytes, dtype=np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if img is None:
        return {**base, "reason": OMRQuarantineItem.Reason.CORRUPT_FILE, "details": "تعذر فك ترميز الصورة."}

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    if is_blank_page(gray):
        return {**base, "reason": OMRQuarantineItem.Reason.BLANK_PAGE, "details": "صفحة بيضاء فارغة (وجه خلفي غير مطبوع)."}

    existing_sub = (
        Submission.objects.filter(exam=exam, file_sha256=file_sha256, is_deleted=False)
        .select_related("registration", "envelope")
        .first()
    )
    if existing_sub is not None:
        layout = existing_sub.layout_result or {}
        orig_qr = str(layout.get("qr") or "").strip()
        orig_seat = str(layout.get("seat_number") or (existing_sub.registration.seatNumber if existing_sub.registration else "") or "").strip()
        orig_env = existing_sub.envelope.envelope_code if existing_sub.envelope else ""
        seat_note = f" — جلوس ({orig_seat})" if orig_seat else ""
        env_note = f" في المظروف ({orig_env})" if orig_env else ""
        return {
            **base,
            "reason": OMRQuarantineItem.Reason.DUPLICATE_FILE,
            "detected_qr": orig_qr,
            "detected_seat": orig_seat,
            "details": f"سبق أرشفتها مسبقاً (مطابقة SHA-256){seat_note}{env_note}، دفعة #{existing_sub.batch_id}.",
        }
    existing_q = (
        OMRQuarantineItem.objects.filter(
            exam=exam,
            file_sha256=file_sha256,
            status=OMRQuarantineItem.Status.PENDING,
            is_deleted=False,
        )
        .first()
    )
    if existing_q is not None:
        return {
            **base,
            "reason": OMRQuarantineItem.Reason.DUPLICATE_FILE,
            "detected_qr": existing_q.detected_qr or "",
            "detected_seat": existing_q.detected_seat or "",
            "details": f"سبق عزلها في صندوق العزل (مطابقة SHA-256)، دفعة #{existing_q.batch_id}.",
        }

    raw_codes = decode_sheet_barcodes(gray)
    parsed = parse_sheet_qr_payload(raw_codes)
    base.update(
        {
            "detected_qr": parsed["raw"],
            "detected_seat": parsed["seat_number"],
            "detected_subject_code": parsed["subject_code"],
            "detected_model_code": parsed["model_code"],
        }
    )

    if parsed.get("is_envelope_cover"):
        env_lbl = parsed.get("envelope_code") or ""
        return {
            **base,
            "is_envelope_cover": True,
            "reason": OMRQuarantineItem.Reason.BLANK_PAGE,
            "details": f"صفحة غلاف/تقرير مظروف ({env_lbl}) — فُصلت تلقائياً وليست ورقة إجابة طالب.",
        }

    if not parsed["seat_number"]:
        return {
            **base,
            "reason": OMRQuarantineItem.Reason.UNREADABLE_QR,
            "details": "لم يُقرأ رمز QR أو رقم جلوس واضح من الورقة.",
        }

    # Check explicit exam_code mismatch (pipe-separated format `{exam_code}|{model}|{seat}`)
    detected_exam_code = (parsed.get("exam_code") or "").strip()
    expected_exam_code = (getattr(exam, "uniqueCode", None) or "").strip()
    if detected_exam_code and expected_exam_code and detected_exam_code.lower() != expected_exam_code.lower():
        return {
            **base,
            "reason": OMRQuarantineItem.Reason.WRONG_EXAM,
            "details": f"رمز الاختبار في الورقة ({detected_exam_code}) لا يطابق هذا الاختبار ({expected_exam_code}).",
        }

    # Check subject mismatch against authoritative numeric subject IDs (e.g. exam.subject_id used in QR printing).
    allowed_subj_digits = _allowed_exam_subject_digits(exam)
    detected_subj_digits = _norm_digits(parsed["subject_code"])
    if allowed_subj_digits and detected_subj_digits and detected_subj_digits not in allowed_subj_digits:
        expected_label = " / ".join(sorted(allowed_subj_digits))
        return {
            **base,
            "reason": OMRQuarantineItem.Reason.WRONG_EXAM,
            "details": f"رمز المادة في الورقة ({parsed['subject_code']}) لا يطابق مادة الاختبار ({expected_label}).",
        }

    reg = (
        StudentExamRegistration.objects.filter(
            examVersion__exam=exam,
            seatNumber=parsed["seat_number"],
            is_deleted=False,
        )
        .select_related(
            "examVersion",
            "envelope",
            "envelope__exam_center",
            "exam_center",
            "student_profile",
            "student_profile__exam_center",
        )
        .first()
    )
    if not reg:
        return {
            **base,
            "reason": OMRQuarantineItem.Reason.UNKNOWN_SEAT,
            "details": f"رقم الجلوس ({parsed['seat_number']}) غير مسجّل ضمن هذا الاختبار.",
        }

    actual_envelope = reg.envelope
    if (
        intake_mode == "by_envelope"
        and expected_envelope is not None
        and actual_envelope is not None
        and actual_envelope.id != expected_envelope.id
    ):
        return {
            **base,
            "registration": reg,
            "envelope": actual_envelope,
            "reason": OMRQuarantineItem.Reason.WRONG_ENVELOPE,
            "details": (
                f"الورقة (جلوس {parsed['seat_number']}) تتبع المظروف ({actual_envelope.envelope_code}) "
                f"وليس المظروف المفتوح ({expected_envelope.envelope_code})."
            ),
        }

    if Submission.objects.filter(registration=reg, is_deleted=False).exists():
        return {
            **base,
            "registration": reg,
            "envelope": actual_envelope,
            "reason": OMRQuarantineItem.Reason.DUPLICATE_SEAT,
            "details": f"يوجد ورقة مؤرشفة أو مصححة مسبقاً للطالب رقم الجلوس ({parsed['seat_number']}).",
        }

    return {
        **base,
        "disposition": "archive",
        "reason": "",
        "details": "ورقة مطابقة وجاهزة للأرشفة.",
        "registration": reg,
        "envelope": actual_envelope,
    }
