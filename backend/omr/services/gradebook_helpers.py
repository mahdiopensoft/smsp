"""Shared calculation, tamper-seal, and canonical scope helpers for OMR Gradebook."""

from __future__ import annotations

import hashlib
from decimal import Decimal
from typing import Any

from django.db.models import Q

from exams.models.Exam import Exam
from exams.models.ExamPrintEnvelope import ExamPrintEnvelope
from omr.services.envelope_lookup_service import resolve_envelope_centers
from submissions.models.Submission import Submission


def calculate_grade_letter(percent: float) -> dict[str, str]:
    """Return Arabic academic grade band for a percentage score."""
    if percent >= 90:
        return {"code": "A+", "name_ar": "ممتاز مرتفع", "color": "success"}
    if percent >= 85:
        return {"code": "A", "name_ar": "ممتاز", "color": "success"}
    if percent >= 80:
        return {"code": "B+", "name_ar": "جيد جداً مرتفع", "color": "primary"}
    if percent >= 75:
        return {"code": "B", "name_ar": "جيد جداً", "color": "primary"}
    if percent >= 70:
        return {"code": "C+", "name_ar": "جيد مرتفع", "color": "info"}
    if percent >= 65:
        return {"code": "C", "name_ar": "جيد", "color": "info"}
    if percent >= 60:
        return {"code": "D+", "name_ar": "مقبول مرتفع", "color": "warning"}
    if percent >= 50:
        return {"code": "D", "name_ar": "مقبول", "color": "warning"}
    return {"code": "F", "name_ar": "راسب", "color": "error"}


def resolve_exam_max_score(exam: Exam, sample_submissions: list[Submission] | None = None) -> float:
    """Resolve true max score from graded snapshot first, then Exam.total_marks."""
    if sample_submissions:
        for sub in sample_submissions:
            lr = sub.layout_result or {}
            ms = lr.get("max_score")
            if ms is not None:
                try:
                    val = float(ms)
                    if val > 0:
                        return round(val, 2)
                except (TypeError, ValueError):
                    continue
    raw = getattr(exam, "total_marks", None)
    try:
        val = float(raw)
        if val > 0:
            return round(val, 2)
    except (TypeError, ValueError):
        pass
    return 100.0


def compute_tamper_seal(sub_id: int, total_score: Any, mcq_score: Any, dispatched_at: str) -> str:
    """Deterministic SHA-256 short seal binding submission ID, scores, and dispatch timestamp."""
    t_str = str(Decimal(str(total_score or 0)).quantize(Decimal("0.01")))
    m_str = str(Decimal(str(mcq_score or 0)).quantize(Decimal("0.01")))
    payload = f"{sub_id}:{t_str}:{m_str}:{dispatched_at}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def verify_submission_seal(sub: Submission) -> bool | None:
    """Return True if seal matches, False if tampered, None if not dispatched or legacy seal."""
    lr = sub.layout_result or {}
    if not is_submission_dispatched(sub):
        return None
    seal = str(lr.get("tamper_seal") or "")
    disp_at = str(lr.get("dispatched_at") or "")
    if not seal or not disp_at:
        return None
    expected_new = compute_tamper_seal(sub.id, sub.total_score, sub.mcq_score, disp_at)
    if seal == expected_new:
        return True
    expected_legacy = hashlib.sha256(f"{sub.id}:{sub.total_score}:{sub.mcq_score}:{disp_at}".encode()).hexdigest()[:16]
    return seal == expected_legacy


def is_submission_dispatched(sub: Submission) -> bool:
    lr = sub.layout_result or {}
    val = lr.get("dispatched_to_control")
    return val is True or str(val).lower() == "true"


def get_exam_envelope_center_map(exam: Exam) -> tuple[list[ExamPrintEnvelope], dict[int, tuple[int | None, str, str]]]:
    """Return active envelopes for an exam mapped to `(center_id, center_code, center_name)`."""
    envs = list(
        ExamPrintEnvelope.objects.filter(exam=exam, is_deleted=False)
        .select_related("exam_center", "exam_center__directorate", "exam_center__directorate__fk_governorate")
        .order_by("envelope_code", "id")
    )
    missing_ids = [e.id for e in envs if not e.exam_center_id]
    fallback = resolve_envelope_centers(missing_ids) if missing_ids else {}
    center_map: dict[int, tuple[int | None, str, str]] = {}
    for e in envs:
        if e.exam_center_id and e.exam_center:
            center_map[e.id] = (e.exam_center_id, str(e.exam_center.code or ""), str(e.exam_center.name_ar or ""))
        elif e.id in fallback:
            center_map[e.id] = fallback[e.id]
        else:
            center_map[e.id] = (None, "", "مركز غير محدد")
    return envs, center_map


def parse_int_list(raw: Any) -> list[int]:
    """Parse comma-separated string or list of ints safely."""
    if not raw:
        return []
    if isinstance(raw, (list, tuple, set)):
        items = raw
    else:
        items = str(raw).split(",")
    out: list[int] = []
    for x in items:
        s = str(x).strip()
        if s.isdigit():
            val = int(s)
            if val not in out:
                out.append(val)
    return out


def approved_envelopes_for_scope(exam: Exam, *, center_ids: list[int] | None = None, envelope_id: int | None = None) -> tuple[list[int], dict[int, tuple[int | None, str, str]]]:
    """Return IDs of envelopes strictly approved for Gradebook entry within the requested scope."""
    envs, cmap = get_exam_envelope_center_map(exam)
    allowed_ids: list[int] = []
    cset = set(center_ids or [])
    for e in envs:
        if e.status != ExamPrintEnvelope.Status.REVIEW_APPROVED or e.center_review_approved_at is None:
            continue
        if envelope_id and e.id != envelope_id:
            continue
        cid = cmap.get(e.id, (None, "", ""))[0]
        if cset and cid not in cset:
            continue
        allowed_ids.append(e.id)
    return allowed_ids, cmap


def approved_registrations_q(approved_env_ids: list[int]) -> Q:
    """Restrict registrations strictly to envelopes that passed full center review approval."""
    if not approved_env_ids:
        return Q(pk__in=[])
    return Q(envelope_id__in=approved_env_ids)
