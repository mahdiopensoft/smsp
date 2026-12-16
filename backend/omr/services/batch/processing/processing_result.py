"""
processing_result.py — Structured error taxonomy, review semantics, and result normalization.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple

from ..validation import CorruptedImageError


class ProcessingErrorCode(str, Enum):
    CORRUPTED_IMAGE = "CORRUPTED_IMAGE"
    STORAGE_FAILED = "STORAGE_FAILED"
    DUPLICATE_SEAT_IN_BATCH = "DUPLICATE_SEAT_IN_BATCH"
    TEMPLATE_NOT_FOUND = "TEMPLATE_NOT_FOUND"
    INVALID_EXAM = "INVALID_EXAM"
    AI_MODEL_UNAVAILABLE = "AI_MODEL_UNAVAILABLE"
    GPU_ERROR = "GPU_ERROR"
    DATABASE_ERROR = "DATABASE_ERROR"
    LOCKED_IN_CONTROL = "LOCKED_IN_CONTROL"
    OMR_ENGINE_FAILURE = "OMR_ENGINE_FAILURE"
    UNEXPECTED_BUG = "UNEXPECTED_BUG"


class ReviewReason(str, Enum):
    AMBIGUOUS = "AMBIGUOUS"
    LOW_CONFIDENCE = "LOW_CONFIDENCE"
    MULTIPLE_MARKS = "MULTIPLE_MARKS"
    NEEDS_HUMAN_AUDIT = "NEEDS_HUMAN_AUDIT"


def classify_processing_exception(exc: Exception) -> Tuple[ProcessingErrorCode, str]:
    """
    Distinguish domain/infrastructure/engine failures instead of lumping every
    exception into a single opaque FAILED/needs_review bucket.
    """
    if isinstance(exc, CorruptedImageError):
        return ProcessingErrorCode.CORRUPTED_IMAGE, exc.message

    if isinstance(exc, PermissionError):
        return ProcessingErrorCode.LOCKED_IN_CONTROL, str(exc) or "الورقة مقفلة ومعتمدة في الكنترول."

    exc_type_name = type(exc).__name__.lower()
    msg = str(exc) or type(exc).__name__
    msg_lower = msg.lower()

    if "storage_failed" in msg_lower:
        return ProcessingErrorCode.STORAGE_FAILED, msg

    if "duplicate_seat_in_batch" in msg_lower:
        return ProcessingErrorCode.DUPLICATE_SEAT_IN_BATCH, msg.replace("DUPLICATE_SEAT_IN_BATCH:", "").strip()

    # Database errors (Django DB / psycopg2)
    try:
        from django.db import DatabaseError
        if isinstance(exc, DatabaseError):
            return ProcessingErrorCode.DATABASE_ERROR, f"خطأ في قاعدة البيانات: {msg}"
    except Exception:
        pass

    # Missing AI dependencies or weights (e.g., torch / ultralytics / zxingcpp not installed on machine)
    if (
        isinstance(exc, (ImportError, ModuleNotFoundError))
        or "neither yolov8 nor cnn" in msg_lower
        or "weights are not loaded" in msg_lower
        or "model_unavailable" in msg_lower
        or "no module named 'torch'" in msg_lower
        or "no module named 'ultralytics'" in msg_lower
        or "no module named 'zxingcpp'" in msg_lower
    ):
        missing_pkg = getattr(exc, "name", None) or ""
        if not missing_pkg:
            for pkg in ("torch", "ultralytics", "zxingcpp", "cv2", "fitz"):
                if f"'{pkg}'" in msg_lower or pkg in msg_lower:
                    missing_pkg = pkg
                    break
        detail = f"المكتبة المفقودة: {missing_pkg} — {msg}" if missing_pkg else msg
        return (
            ProcessingErrorCode.AI_MODEL_UNAVAILABLE,
            f"محرك الذكاء الاصطناعي أو مكتبات القراءة غير جاهزة على هذا الجهاز ({detail})",
        )

    # GPU / CUDA / PyTorch runtime errors
    if (
        "cuda" in msg_lower
        or "cudnn" in msg_lower
        or "outofmemory" in exc_type_name
        or "gpu" in msg_lower
        or "cublas" in msg_lower
    ):
        return ProcessingErrorCode.GPU_ERROR, f"خطأ في معالج الرسوميات (GPU): {msg}"

    # Missing template, unreadable/unregistered sheet barcode/QR, or invalid exam references
    is_arabic = any("\u0600" <= ch <= "\u06ff" for ch in msg)
    is_domain_validation = isinstance(exc, ValueError) or "doesnotexist" in exc_type_name
    if isinstance(exc, LookupError) or is_domain_validation:
        if "template" in msg_lower or "قالب" in msg or "تخطيط" in msg:
            return (
                ProcessingErrorCode.TEMPLATE_NOT_FOUND,
                msg if is_arabic else f"القالب غير موجود أو غير متطابق: {msg}",
            )
        if (
            "exam" in msg_lower or "اختبار" in msg or "version" in msg_lower or "نموذج" in msg
            or "باركود" in msg or "qr" in msg_lower or "barcode" in msg_lower
            or "جلوس" in msg or "seat" in msg_lower or "طالب" in msg or "مسجل" in msg
            or "ورقة" in msg or "تعذر" in msg or "غير معتمدة" in msg
        ):
            return (
                ProcessingErrorCode.INVALID_EXAM,
                msg if is_arabic else f"بيانات الاختبار أو النموذج غير صالحة: {msg}",
            )
        if is_domain_validation:
            return (
                ProcessingErrorCode.INVALID_EXAM,
                msg if is_arabic else "تعذر مطابقة الورقة مع بيانات الاختبار أو الطالب؛ يرجى التأكد من صحة الورقة ووضوحها.",
            )

    # OpenCV / OMR engine failures
    if (
        "cv2" in exc_type_name
        or "omr" in exc_type_name
        or isinstance(exc, RuntimeError)
        or "fiducial" in msg_lower
        or "alignment" in msg_lower
        or "align" in msg_lower
    ):
        return (
            ProcessingErrorCode.OMR_ENGINE_FAILURE,
            msg if is_arabic else "تعذر محاذاة الورقة أو قراءة دوائر التظليل؛ تأكد من ظهور علامات الزوايا الأربع بوضوح.",
        )

    if is_arabic:
        return ProcessingErrorCode.UNEXPECTED_BUG, msg
    return (
        ProcessingErrorCode.UNEXPECTED_BUG,
        "تعذر إتمام معالجة هذه الورقة؛ تأكد من وضوح الصورة وجودتها ثم أعد المحاولة.",
    )


def _build_url(request: Any, rel_path: str) -> str:
    if not rel_path:
        return ""
    if request is not None and hasattr(request, "build_absolute_uri"):
        try:
            return request.build_absolute_uri(rel_path)
        except Exception:
            return rel_path
    return rel_path


def _extract_review_reasons(raw_res: Dict[str, Any], is_needs_review: bool) -> List[str]:
    if not is_needs_review:
        return []
    reasons: List[str] = []
    if int(raw_res.get("ai_corrections") or 0) > 0:
        reasons.append(ReviewReason.AMBIGUOUS.value)
    confidence = float(raw_res.get("confidence") or 1.0)
    if confidence < 0.85:
        reasons.append(ReviewReason.LOW_CONFIDENCE.value)
    questions = raw_res.get("questions") or []
    if any(
        (q.get("status") in ("multiple", "MULTIPLE") or q.get("bubble_state") == "multiple")
        for q in questions
        if isinstance(q, dict)
    ):
        reasons.append(ReviewReason.MULTIPLE_MARKS.value)
    if not reasons:
        reasons.append(ReviewReason.NEEDS_HUMAN_AUDIT.value)
    return reasons


def normalize_sheet_summary(
    raw_res: Dict[str, Any],
    filename: str,
    page_number: int,
    request: Any = None,
    *,
    source_page_number: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Produce a unified response record backward-compatible with BOTH:
      - OMRScanningView.vue (/omr-scanner via bulk-upload)
      - Direct callers of /api/omr/batch-scan/

    Crucial semantic separation:
      - `needs_review` is TRUE only for human-reviewable grading states
        (AMBIGUOUS / LOW_CONFIDENCE / MULTIPLE_MARKS / NEEDS_REVIEW).
      - `processing_failed` + `processing_error` capture technical/system failures
        separately so system errors are never disguised as human-review papers.
      - `page_number` == `sheet_sequence_number` (1-based non-blank sheet index),
        while `source_page_number` preserves the original 1-based page index.
    """
    from submissions.models.Submission import Submission

    sub_id = raw_res.get("submission_id")
    score_val = float(raw_res.get("score") or 0.0)
    max_score_val = float(raw_res.get("max_score") or 0.0)
    score_pct = float(raw_res.get("score_percent") or 0.0)
    sub_status = raw_res.get("status", Submission.Status.COMPLETED)
    err_msg = (raw_res.get("error_message") or "").strip()
    v_code = raw_res.get("version_code") or "A"

    is_failed = sub_status == Submission.Status.FAILED
    is_needs_review = (sub_status == Submission.Status.NEEDS_REVIEW) and not is_failed

    processing_error: Optional[Dict[str, str]] = None
    if is_failed or err_msg:
        err_code = raw_res.get("error_code") or (
            ProcessingErrorCode.OMR_ENGINE_FAILURE.value if is_failed else ""
        )
        if is_failed:
            processing_error = {
                "code": err_code or ProcessingErrorCode.OMR_ENGINE_FAILURE.value,
                "message": err_msg or "فشل في معالجة الورقة.",
            }

    img_url = _build_url(request, raw_res.get("original_image_url") or "")
    annotated_rel = raw_res.get("annotated_image_url") or (
        f"/api/omr/annotated/{sub_id}/" if sub_id else ""
    )
    annotated_url = _build_url(request, annotated_rel)
    src_page = source_page_number if source_page_number is not None else page_number

    return {
        "id": sub_id,
        "result_id": raw_res.get("result_id"),
        "submission_id": sub_id,
        "page_number": page_number,
        "sheet_sequence_number": page_number,
        "source_page_number": src_page,
        "filename": filename,
        "seat_number": raw_res.get("seat_number") or "—",
        "student_name": raw_res.get("student_name") or "",
        "institution_name": raw_res.get("institution_name") or "",
        "exam_id": raw_res.get("exam_id"),
        "exam_title": raw_res.get("exam_title") or "",
        "model_code": v_code,
        "version_code": v_code,
        "score": score_val,
        "max_score": max_score_val,
        "total_questions": raw_res.get("total_questions", 0),
        "correct_answers": raw_res.get("total_correct", 0),
        "total_correct": raw_res.get("total_correct", 0),
        "total_wrong": raw_res.get("total_wrong", 0),
        "total_answered": raw_res.get("total_answered", 0),
        "total_empty": raw_res.get("total_empty", 0),
        "percentage": score_pct,
        "score_percent": score_pct,
        "confidence": float(raw_res.get("confidence") or 0.0),
        "status": sub_status,
        "needs_review": is_needs_review,
        "review_reasons": _extract_review_reasons(raw_res, is_needs_review),
        "processing_failed": is_failed,
        "processing_error": processing_error,
        "error_code": processing_error["code"] if processing_error else None,
        "error_message": err_msg,
        "ambiguous_count": raw_res.get("ai_corrections", 0),
        "ai_corrections": raw_res.get("ai_corrections", 0),
        "barcode": raw_res.get("barcode") or "",
        "qr": raw_res.get("qr") or "",
        "image_url": img_url,
        "annotated_url": annotated_url,
        "processing_ms": raw_res.get("processing_ms", 0.0),
        "timings": raw_res.get("timings", {}),
        "engine_used": raw_res.get("engine_used", "template_driven"),
        "template_id": raw_res.get("template_id"),
        "template_name": raw_res.get("template_name", ""),
        "questions": raw_res.get("questions", []),
    }


def build_failure_sheet_summary(
    *,
    filename: str,
    sheet_sequence_number: int,
    source_page_number: int,
    error_code: ProcessingErrorCode,
    error_message: str,
) -> Dict[str, Any]:
    """
    Construct a structured failure record.
    Critically: `needs_review=False`, `processing_failed=True`, `processing_error={code, message}`.
    """
    from submissions.models.Submission import Submission

    is_locked = error_code == ProcessingErrorCode.LOCKED_IN_CONTROL
    is_dup = error_code == ProcessingErrorCode.DUPLICATE_SEAT_IN_BATCH
    status_val = (
        "locked_in_control" if is_locked
        else ("duplicate_seat_conflict" if is_dup else Submission.Status.FAILED)
    )
    label_val = (
        "مقفل بالكنترول" if is_locked
        else ("تعارض: ورقة مكررة لنفس الطالب" if is_dup else "خطأ في المعالجة")
    )
    return {
        "id": None,
        "result_id": None,
        "submission_id": None,
        "page_number": sheet_sequence_number,
        "sheet_sequence_number": sheet_sequence_number,
        "source_page_number": source_page_number,
        "filename": filename,
        "seat_number": "—",
        "student_name": label_val,
        "model_code": "—",
        "version_code": "—",
        "score": 0.0,
        "max_score": 0.0,
        "percentage": 0.0,
        "score_percent": 0.0,
        "confidence": 1.0 if is_locked else 0.0,
        "status": status_val,
        "needs_review": False,
        "review_reasons": [],
        "processing_failed": not is_locked,
        "processing_error": {
            "code": error_code.value,
            "message": error_message,
        },
        "error_code": error_code.value,
        "error_message": error_message,
        "error": error_message,
        "questions": [],
    }


@dataclass
class SheetProcessingOutcome:
    outcome_type: str  # "completed" | "needs_review" | "locked" | "failed" | "skipped_blank"
    summary: Optional[Dict[str, Any]] = None
    score: float = 0.0
    error_code: Optional[ProcessingErrorCode] = None
