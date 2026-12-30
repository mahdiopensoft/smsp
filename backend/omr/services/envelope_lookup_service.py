"""Lookup & ExamCenter display-name helpers for OMR envelope intake."""

from __future__ import annotations

from typing import Any

from django.db.models.functions import Coalesce

from academic.models.schools.ExamCenter import ExamCenter
from exams.models.ExamPrintEnvelope import ExamPrintEnvelope
from exams.models.StudentExamRegistration import StudentExamRegistration
from omr.models.OMRPrintOrder import OMRPrintOrder


def parse_center_id(raw_value: Any) -> int | None:
    if raw_value in (None, "", "all"):
        return None
    text = str(raw_value).strip()
    return int(text) if text.isdigit() else None


def parse_center_ids(raw_value: Any) -> list[int]:
    if raw_value in (None, "", "all"):
        return []
    parts = raw_value if isinstance(raw_value, (list, tuple, set)) else str(raw_value).split(",")
    return sorted({int(str(x).strip()) for x in parts if str(x).strip().isdigit()})


def env_ids_for_center(center_id: Any, exam_ids: list[int] | None = None) -> set[int]:
    """Return ExamPrintEnvelope IDs whose registrations resolve to center_id (single or list)."""
    cids = parse_center_ids(center_id)
    if not cids:
        return set()
    reg_qs = StudentExamRegistration.objects.filter(is_deleted=False, envelope_id__isnull=False)
    if exam_ids is not None:
        reg_qs = reg_qs.filter(examVersion__exam_id__in=exam_ids)
    return set(
        reg_qs.annotate(cid=Coalesce("exam_center_id", "student_profile__exam_center_id"))
        .filter(cid__in=cids)
        .values_list("envelope_id", flat=True)
        .distinct()
    )


def resolve_envelope_centers(env_ids: list[int]) -> dict[int, tuple[int, str, str]]:
    """Map envelope_id -> (center_id, center_name, center_code) from StudentExamRegistration."""
    if not env_ids:
        return {}
    rows = (
        StudentExamRegistration.objects.filter(envelope_id__in=env_ids, is_deleted=False)
        .annotate(cid=Coalesce("exam_center_id", "student_profile__exam_center_id"))
        .exclude(cid__isnull=True)
        .values_list("envelope_id", "cid")
        .distinct()
    )
    env_to_cid: dict[int, int] = {}
    for eid, cid in rows:
        env_to_cid.setdefault(eid, cid)
    centers = {
        c.id: (c.id, c.name_ar, c.code or "")
        for c in ExamCenter.objects.filter(id__in=set(env_to_cid.values()))
    }
    return {eid: centers[cid] for eid, cid in env_to_cid.items() if cid in centers}


def lookup_envelope_globally(envelope_code: str) -> tuple[int, dict[str, Any]]:
    """Find an envelope across all exams, enforce completed print gate, and return filter values."""
    code = str(envelope_code or "").strip()
    if not code:
        return 400, {
            "success": False,
            "code": "ENVELOPE_CODE_REQUIRED",
            "message": "رمز المظروف (QR/الباركود) إلزامي.",
        }

    env = (
        ExamPrintEnvelope.objects.filter(envelope_code__iexact=code, is_deleted=False)
        .select_related(
            "exam",
            "exam__class_track",
            "exam__class_track__level",
            "governorate",
            "directorate",
            "exam_center",
            "organization",
            "received_by",
        )
        .first()
    )
    if not env:
        return 404, {
            "success": False,
            "code": "ENVELOPE_NOT_FOUND",
            "message": f"لم يتم العثور على مظروف بالرمز ({code}).",
        }

    exam = env.exam
    order = OMRPrintOrder.objects.filter(exam=exam, is_deleted=False).first()
    if not order or order.status != OMRPrintOrder.Status.COMPLETED:
        return 400, {
            "success": False,
            "code": "PRINT_NOT_COMPLETED",
            "message": f"المظروف ({env.envelope_code}) يتبع اختباراً لم تكتمل طباعته رسمياً بعد: «{exam.title}».",
        }

    ct = getattr(exam, "class_track", None)
    resolved_center_id = env.exam_center_id
    if not resolved_center_id:
        resolved_center_id = (
            StudentExamRegistration.objects.filter(envelope=env, is_deleted=False)
            .annotate(cid=Coalesce("exam_center_id", "student_profile__exam_center_id"))
            .exclude(cid__isnull=True)
            .values_list("cid", flat=True)
            .first()
        )

    resolved_gov_id = env.governorate_id or exam.governorate_id
    resolved_dir_id = env.directorate_id or exam.directorate_id
    if resolved_center_id:
        ec_geo = (
            ExamCenter.objects.filter(id=resolved_center_id)
            .values("governorate_id", "directorate_id")
            .first()
        )
        if ec_geo:
            if ec_geo["governorate_id"]:
                resolved_gov_id = ec_geo["governorate_id"]
            if ec_geo["directorate_id"]:
                resolved_dir_id = ec_geo["directorate_id"]

    filters = {
        "institution_type": exam.institution_type or "school",
        "governorate": resolved_gov_id,
        "directorate": resolved_dir_id,
        "center_id": resolved_center_id,
        "organization": env.organization_id if exam.institution_type != "school" else None,
        "stage": getattr(getattr(ct, "level", None), "stage", None) if ct else None,
        "class_track": exam.class_track_id,
        "subject": exam.school_subject_id or exam.subject_id,
    }
    from omr.services.envelope_receipt_service import serialize_envelope

    return 200, {
        "success": True,
        "envelope_code": env.envelope_code,
        "exam_id": exam.id,
        "exam_title": exam.title,
        "filters": filters,
        "envelope": serialize_envelope(env, {}, resolve_envelope_centers([env.id]).get(env.id)),
    }


def build_exam_center_display_map(
    exam_ids: list[int],
    filter_center_id: Any = None,
) -> dict[int, dict[str, Any]]:
    """Return real ExamCenter names per exam (matching filter_center_id when provided)."""
    if not exam_ids:
        return {}

    rows = (
        StudentExamRegistration.objects.filter(examVersion__exam_id__in=exam_ids, is_deleted=False)
        .annotate(cid=Coalesce("exam_center_id", "student_profile__exam_center_id"))
        .exclude(cid__isnull=True)
        .values_list("examVersion__exam_id", "cid")
        .distinct()
    )
    by_exam_ids: dict[int, set[int]] = {}
    all_cids: set[int] = set()
    for eid, cid in rows:
        by_exam_ids.setdefault(eid, set()).add(cid)
        all_cids.add(cid)

    fcids = parse_center_ids(filter_center_id)
    all_cids.update(fcids)

    center_rows = {
        c["id"]: c
        for c in ExamCenter.objects.filter(id__in=all_cids).values(
            "id", "name_ar", "directorate__name_ar", "directorate__fk_governorate__name_ar"
        )
    }
    out: dict[int, dict[str, Any]] = {}
    for eid in exam_ids:
        cids = sorted(by_exam_ids.get(eid, set()))
        matched_fcids = [c for c in fcids if c in cids]
        scoped_cids = matched_fcids if matched_fcids else cids
        names = [center_rows[c]["name_ar"] for c in scoped_cids if c in center_rows]
        active_cid = scoped_cids[0] if scoped_cids else None
        active_row = center_rows.get(active_cid) if active_cid is not None else None
        out[eid] = {
            "exam_center_name": active_row["name_ar"] if active_row else "",
            "exam_center_directorate": (active_row["directorate__name_ar"] or "") if active_row else "",
            "exam_center_governorate": (active_row["directorate__fk_governorate__name_ar"] or "") if active_row else "",
            "exam_centers_list": names,
            "exam_centers_count": len(names),
        }
    return out
