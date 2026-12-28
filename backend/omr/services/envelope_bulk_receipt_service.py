"""Bulk receipt approval & downstream intake-gate helpers for OMR."""

from __future__ import annotations

from typing import Any

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from exams.models.Exam import Exam
from exams.models.ExamPrintEnvelope import ExamPrintEnvelope
from omr.models.OMRPrintOrder import OMRPrintOrder
from omr.services.envelope_lookup_service import env_ids_for_center, parse_center_id, resolve_envelope_centers
from omr.services.envelope_receipt_service import (
    RECEIVED_ENVELOPE_STATUSES,
    compute_receipt_status,
)


def get_exam_ids_ready_for_scanning(exam_ids: list[int] | None = None) -> set[int]:
    """Return exam IDs that have at least one center with ALL its envelopes approved/received."""
    qs = ExamPrintEnvelope.objects.filter(is_deleted=False)
    if exam_ids is not None:
        qs = qs.filter(exam_id__in=exam_ids)

    envelopes = list(qs.values("id", "exam_id", "exam_center_id", "status"))
    if not envelopes:
        return set()

    unresolved = [e["id"] for e in envelopes if not e["exam_center_id"]]
    resolved_map = resolve_envelope_centers(unresolved)

    by_exam_center: dict[tuple[int, int], list[bool]] = {}
    for env in envelopes:
        cid = env["exam_center_id"] or (resolved_map[env["id"]][0] if env["id"] in resolved_map else 0)
        is_rcv = env["status"] in RECEIVED_ENVELOPE_STATUSES
        by_exam_center.setdefault((env["exam_id"], cid), []).append(is_rcv)

    return {
        eid
        for (eid, _cid), flags in by_exam_center.items()
        if flags and all(flags)
    }


def bulk_receive_exam_envelopes(
    exam: Exam,
    envelope_ids: list[Any],
    center_id: Any = None,
    confirm_all_received: bool = False,
    notes: str = "",
    user=None,
) -> tuple[int, dict[str, Any]]:
    """Quickly approve physical receipt for multiple checked envelopes in one atomic transaction."""
    order = OMRPrintOrder.objects.filter(exam=exam, is_deleted=False).first()
    if not order or order.status != OMRPrintOrder.Status.COMPLETED:
        return 400, {
            "success": False,
            "code": "PRINT_NOT_COMPLETED",
            "message": "لا يمكن اعتماد استلام مظاريف اختبار لم تكتمل طباعته رسمياً في نظام الطباعة.",
        }

    if not confirm_all_received:
        return 400, {
            "success": False,
            "code": "CONFIRMATION_REQUIRED",
            "message": "يجب تحديد مربع الإقرار الرسمي باستلام المظاريف ومطابقة أعدادها قبل الاعتماد.",
        }

    clean_ids: list[int] = []
    for raw in (envelope_ids or []):
        text = str(raw).strip()
        if text.isdigit():
            clean_ids.append(int(text))
    if not clean_ids:
        return 400, {
            "success": False,
            "code": "NO_ENVELOPES_SELECTED",
            "message": "يرجى تحديد مظروف واحد على الأقل لاعتماد استلامه.",
        }

    scope_qs = ExamPrintEnvelope.objects.filter(exam=exam, is_deleted=False)
    cid = parse_center_id(center_id)
    if cid is not None:
        reg_env_ids = env_ids_for_center(cid, exam_ids=[exam.id])
        scope_qs = scope_qs.filter(Q(exam_center_id=cid) | Q(exam_center_id__isnull=True, id__in=reg_env_ids))

    target_envelopes = list(scope_qs.filter(id__in=clean_ids).order_by("global_sequence", "envelope_number", "id"))
    if len(target_envelopes) != len(set(clean_ids)):
        return 400, {
            "success": False,
            "code": "ENVELOPE_SCOPE_MISMATCH",
            "message": "بعض المظاريف المحددة لا تتبع هذا الاختبار أو المركز الامتحاني المحدد.",
        }

    authed_user = user if (user and getattr(user, "is_authenticated", False)) else None
    now = timezone.now()
    note_text = (notes or "").strip() or "اعتماد استلام سريع ومطابقة جماعية للمركز"

    approved_count = 0
    skipped_count = 0
    total_sheets_received = 0
    with transaction.atomic():
        for env in target_envelopes:
            if env.status in RECEIVED_ENVELOPE_STATUSES:
                skipped_count += 1
                continue
            env.status = ExamPrintEnvelope.Status.RECEIVED_FOR_GRADING
            env.received_at = now
            if authed_user:
                env.received_by = authed_user
            env.received_sheets_count = int(env.students_count or 0)
            env.absent_count = 0
            env.damaged_count = 0
            env.receipt_notes = note_text
            env.save(
                update_fields=[
                    "status",
                    "received_at",
                    "received_by",
                    "received_sheets_count",
                    "absent_count",
                    "damaged_count",
                    "receipt_notes",
                ]
            )
            approved_count += 1
            total_sheets_received += int(env.received_sheets_count or 0)

    scoped_all = list(scope_qs.values_list("status", flat=True))
    total = len(scoped_all)
    received = sum(1 for st in scoped_all if st in RECEIVED_ENVELOPE_STATUSES)
    scanning = sum(1 for st in scoped_all if st == ExamPrintEnvelope.Status.SCANNING)
    scanned = sum(1 for st in scoped_all if st == ExamPrintEnvelope.Status.SCANNED)
    status_code, status_label = compute_receipt_status(total, received, scanned, scanning, 0)

    if approved_count == 0 and skipped_count > 0:
        msg = f"جميع المظاريف المحددة ({skipped_count}) معتمدة ومستلمة مسبقاً."
    else:
        msg = f"تم اعتماد استلام ({approved_count}) مظروف بإجمالي ({total_sheets_received}) ورقة وإتاحة المركز لمرحلة المسح الآلي."

    return 200, {
        "success": True,
        "message": msg,
        "approved_count": approved_count,
        "skipped_count": skipped_count,
        "total_sheets_received": total_sheets_received,
        "receipt_status": status_code,
        "receipt_status_label": status_label,
        "ready_for_scanning": total > 0 and received >= total,
    }
