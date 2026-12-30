"""Service layer for OMR envelope receipt & strict print-completion intake gate."""

from __future__ import annotations

from typing import Any

from django.db import transaction
from django.db.models import Count, Q, Sum
from django.utils import timezone

from academic.models.schools.ExamCenter import ExamCenter
from exams.models.Exam import Exam
from exams.models.ExamDistribution import ExamDistribution
from exams.models.ExamPrintEnvelope import ExamPrintEnvelope
from omr.models.OMREnvelopeDiscrepancyReport import OMREnvelopeDiscrepancyReport
from omr.models.OMRPrintOrder import OMRPrintOrder
from omr.services.envelope_lookup_service import (
    env_ids_for_center,
    parse_center_ids,
    resolve_envelope_centers,
)

RECEIVED_ENVELOPE_STATUSES = (
    ExamPrintEnvelope.Status.RECEIVED_FOR_GRADING,
    ExamPrintEnvelope.Status.SCANNING,
    ExamPrintEnvelope.Status.SCANNED,
    ExamPrintEnvelope.Status.GRADING,
    ExamPrintEnvelope.Status.GRADED,
    ExamPrintEnvelope.Status.GRADING_APPROVED,
    ExamPrintEnvelope.Status.REVIEW_APPROVED,
)

RECEIPT_LOCKED_STATUSES = (
    ExamPrintEnvelope.Status.SCANNING,
    ExamPrintEnvelope.Status.SCANNED,
    ExamPrintEnvelope.Status.GRADING,
    ExamPrintEnvelope.Status.GRADED,
    ExamPrintEnvelope.Status.GRADING_APPROVED,
    ExamPrintEnvelope.Status.REVIEW_APPROVED,
)

SCANNED_OR_BEYOND_STATUSES = (
    ExamPrintEnvelope.Status.SCANNED,
    ExamPrintEnvelope.Status.GRADING,
    ExamPrintEnvelope.Status.GRADED,
    ExamPrintEnvelope.Status.GRADING_APPROVED,
    ExamPrintEnvelope.Status.REVIEW_APPROVED,
)

RECEIPT_STATUS_LABELS = {
    "pending_receipt": "بانتظار الاستلام",
    "partial_receipt": "استلام جزئي",
    "received_complete": "مكتمل الاستلام",
    "receipt_discrepancy": "مكتمل بعجز / محضر مفتوح",
    "scanning_in_progress": "قيد المسح الآلي",
    "scanned_complete": "مكتمل المسح",
    "no_envelopes": "لا توجد مظاريف مُولَّدة",
}


def _next_reference_code() -> str:
    prefix = f"DIS-{timezone.now().strftime('%Y%m%d')}-"
    seq = OMREnvelopeDiscrepancyReport._base_manager.filter(reference_code__startswith=prefix).count() + 1
    while OMREnvelopeDiscrepancyReport._base_manager.filter(reference_code=f"{prefix}{seq:04d}").exists():
        seq += 1
    return f"{prefix}{seq:04d}"


def _user_display_name(user) -> str:
    if not user:
        return ""
    full = f"{getattr(user, 'first_name', '') or ''} {getattr(user, 'last_name', '') or ''}".strip()
    return full or getattr(user, "username", "") or str(user)


def _serialize_report_item(rep: OMREnvelopeDiscrepancyReport) -> dict[str, Any]:
    return {
        "id": rep.id,
        "reference_code": rep.reference_code,
        "discrepancy_type": rep.discrepancy_type,
        "discrepancy_amount": rep.discrepancy_amount,
        "status": rep.status,
        "notes": rep.notes,
        "reported_by_name": _user_display_name(rep.reported_by),
        "created_at": rep.created_at.isoformat() if rep.created_at else None,
    }


def get_unprinted_approved_exams_count() -> int:
    """Count approved/distributed exams blocked from grading until print completes."""
    distributed_ids = (
        ExamDistribution.objects.filter(is_deleted=False)
        .exclude(status=ExamDistribution.Status.CANCELLED)
        .values_list("exam_id", flat=True)
        .distinct()
    )
    return (
        Exam.objects.filter(is_deleted=False, is_approved=True)
        .filter(Q(creation_mode="imported_models") | Q(id__in=distributed_ids))
        .exclude(omr_print_order__status=OMRPrintOrder.Status.COMPLETED, omr_print_order__is_deleted=False)
        .count()
    )


def compute_receipt_status(total: int, received: int, scanned: int, scanning: int, open_disc: int) -> tuple[str, str]:
    if total <= 0:
        code = "no_envelopes"
    elif received == 0:
        code = "pending_receipt"
    elif scanned >= total:
        code = "scanned_complete"
    elif scanning > 0 or scanned > 0:
        code = "scanning_in_progress"
    elif received < total:
        code = "partial_receipt"
    elif open_disc > 0:
        code = "receipt_discrepancy"
    else:
        code = "received_complete"
    return code, RECEIPT_STATUS_LABELS[code]


def build_exam_envelope_summary_map(exam_ids: list[int], center_id: Any = None) -> dict[int, dict[str, Any]]:
    """Aggregate envelope receipt & discrepancy stats per exam (scoped by center_id when set)."""
    if not exam_ids:
        return {}
    env_qs = ExamPrintEnvelope.objects.filter(exam_id__in=exam_ids, is_deleted=False)
    disc_qs = OMREnvelopeDiscrepancyReport.objects.filter(
        exam_id__in=exam_ids, is_deleted=False, status=OMREnvelopeDiscrepancyReport.Status.OPEN
    )
    cids = parse_center_ids(center_id)
    if cids:
        reg_env_ids = env_ids_for_center(cids, exam_ids=exam_ids)
        scope_q = Q(exam_center_id__in=cids) | Q(exam_center_id__isnull=True, id__in=reg_env_ids)
        env_qs = env_qs.filter(scope_q)
        disc_qs = disc_qs.filter(Q(envelope__exam_center_id__in=cids) | Q(envelope_id__in=reg_env_ids))
    env_stats = env_qs.values("exam_id").annotate(
        total=Count("id"),
        received=Count("id", filter=Q(status__in=RECEIVED_ENVELOPE_STATUSES)),
        scanning=Count("id", filter=Q(status=ExamPrintEnvelope.Status.SCANNING)),
        scanned=Count("id", filter=Q(status__in=SCANNED_OR_BEYOND_STATUSES)),
        expected_students=Sum("students_count"), reserve_total=Sum("reserve_count"),
        received_sheets=Sum("received_sheets_count"), absent_total=Sum("absent_count"), damaged_total=Sum("damaged_count"),
    )
    disc_counts = dict(disc_qs.values("exam_id").annotate(c=Count("id")).values_list("exam_id", "c"))

    by_exam: dict[int, dict[str, Any]] = {}
    for row in env_stats:
        eid = row["exam_id"]
        total, received = int(row["total"] or 0), int(row["received"] or 0)
        scanning, scanned = int(row["scanning"] or 0), int(row["scanned"] or 0)
        open_disc = int(disc_counts.get(eid, 0))
        code, label = compute_receipt_status(total, received, scanned, scanning, open_disc)
        by_exam[eid] = {
            "envelopes_total": total,
            "envelopes_received": received,
            "envelopes_scanning": scanning,
            "envelopes_scanned": scanned,
            "envelopes_expected_students": int(row["expected_students"] or 0),
            "envelopes_reserve_total": int(row["reserve_total"] or 0),
            "envelopes_received_sheets": int(row["received_sheets"] or 0),
            "envelopes_absent_total": int(row["absent_total"] or 0),
            "envelopes_damaged_total": int(row["damaged_total"] or 0),
            "open_discrepancies_count": open_disc,
            "receipt_status": code,
            "receipt_status_label": label,
        }

    for eid in exam_ids:
        if eid not in by_exam:
            open_disc = int(disc_counts.get(eid, 0))
            code, label = compute_receipt_status(0, 0, 0, 0, open_disc)
            by_exam[eid] = {
                "envelopes_total": 0, "envelopes_received": 0, "envelopes_scanning": 0, "envelopes_scanned": 0,
                "envelopes_expected_students": 0, "envelopes_reserve_total": 0, "envelopes_received_sheets": 0,
                "envelopes_absent_total": 0, "envelopes_damaged_total": 0, "open_discrepancies_count": open_disc,
                "receipt_status": code, "receipt_status_label": label,
            }
    return by_exam


def serialize_envelope(
    env: ExamPrintEnvelope,
    reports_by_env: dict[int, list[dict[str, Any]]],
    resolved_center: tuple[int, str, str] | None = None,
) -> dict[str, Any]:
    is_received = env.status in RECEIVED_ENVELOPE_STATUSES
    expected, received = int(env.students_count or 0), env.received_sheets_count
    absent, damaged = int(env.absent_count or 0), int(env.damaged_count or 0)
    discrepancy = (expected - (int(received) + absent)) if (is_received and received is not None) else None
    rc_id, rc_name, rc_code = resolved_center if resolved_center else (None, "", "")
    center_id = env.exam_center_id or rc_id
    center_name = env.exam_center.name_ar if env.exam_center else rc_name
    center_code = env.exam_center.code if env.exam_center else rc_code
    school_name = env.organization.name_ar if env.organization else ""
    if not school_name and isinstance(env.schools_summary, list) and env.schools_summary:
        first_sch = env.schools_summary[0]
        school_name = first_sch.get("name", "") if isinstance(first_sch, dict) else str(first_sch)
    return {
        "id": env.id, "envelope_code": env.envelope_code, "envelope_number": env.envelope_number,
        "total_envelopes_in_center": env.total_envelopes_in_center, "global_sequence": env.global_sequence,
        "document_stream": env.document_stream, "status": env.status, "status_label": env.get_status_display(),
        "is_received": is_received, "governorate": env.governorate.name_ar if env.governorate else "",
        "directorate": env.directorate.name_ar if env.directorate else "",
        "exam_center_id": center_id, "exam_center_name": center_name,
        "exam_center_code": center_code, "school_name": school_name,
        "seat_from": env.seat_from, "seat_to": env.seat_to,
        "serial_from": env.serial_from, "serial_to": env.serial_to,
        "students_count": expected, "reserve_count": int(env.reserve_count or 0), "total_sheets": int(env.total_sheets or 0),
        "models_summary": env.models_summary or {}, "committees_summary": env.committees_summary or [],
        "schools_summary": env.schools_summary or [], "received_sheets_count": received,
        "absent_count": absent, "damaged_count": damaged, "discrepancy_amount": discrepancy,
        "received_at": timezone.localtime(env.received_at).isoformat() if env.received_at else None,
        "is_receipt_locked": env.status in RECEIPT_LOCKED_STATUSES,
        "received_by_name": _user_display_name(env.received_by),
        "receipt_notes": env.receipt_notes or "", "discrepancy_reports": reports_by_env.get(env.id, []),
    }


def list_exam_envelopes_payload(exam: Exam, center_id: int | str | None = None, search: str | None = None) -> dict[str, Any]:
    """Return envelopes for an exam strictly scoped to center_id when provided (no cross-center leak)."""
    qs = (
        ExamPrintEnvelope.objects.filter(exam=exam, is_deleted=False)
        .select_related("governorate", "directorate", "exam_center", "organization", "received_by")
        .order_by("global_sequence", "envelope_number", "id")
    )
    cids = parse_center_ids(center_id)
    active_center_name = ""
    if cids:
        reg_env_ids = env_ids_for_center(cids, exam_ids=[exam.id])
        qs = qs.filter(Q(exam_center_id__in=cids) | Q(exam_center_id__isnull=True, id__in=reg_env_ids))
        ec_names = list(ExamCenter.objects.filter(id__in=cids).values_list("name_ar", flat=True))
        active_center_name = "، ".join(ec_names)
    if search and str(search).strip():
        q = str(search).strip()
        qs = qs.filter(
            Q(envelope_code__icontains=q) | Q(seat_from__icontains=q) | Q(seat_to__icontains=q)
            | Q(exam_center__name_ar__icontains=q) | Q(exam_center__code__icontains=q)
            | Q(organization__name_ar__icontains=q)
        )

    envelopes = list(qs)
    env_ids = [e.id for e in envelopes]
    resolved_centers = resolve_envelope_centers([e.id for e in envelopes if not e.exam_center_id])
    reports_by_env: dict[int, list[dict[str, Any]]] = {}
    if env_ids:
        for rep in (
            OMREnvelopeDiscrepancyReport.objects.filter(envelope_id__in=env_ids, is_deleted=False)
            .select_related("reported_by").order_by("-created_at", "-id")
        ):
            reports_by_env.setdefault(rep.envelope_id, []).append(_serialize_report_item(rep))

    items = [serialize_envelope(e, reports_by_env, resolved_centers.get(e.id)) for e in envelopes]
    total = len(items)
    received_cnt = sum(1 for x in items if x["is_received"])
    scanning_cnt = sum(1 for x in items if x["status"] == ExamPrintEnvelope.Status.SCANNING)
    scanned_cnt = sum(1 for x in items if x["status"] == ExamPrintEnvelope.Status.SCANNED)
    open_disc = sum(1 for x in items for r in x["discrepancy_reports"] if r["status"] == OMREnvelopeDiscrepancyReport.Status.OPEN)
    status_code, status_label = compute_receipt_status(total, received_cnt, scanned_cnt, scanning_cnt, open_disc)

    return {
        "success": True, "exam_id": exam.id, "exam_title": exam.title,
        "filtered_center_id": (",".join(str(x) for x in cids) if cids else None), "filtered_center_name": active_center_name,
        "summary": {
            "total": total, "received": received_cnt, "pending": max(0, total - received_cnt),
            "expected_students": sum(x["students_count"] for x in items),
            "reserve_total": sum(x["reserve_count"] for x in items),
            "received_sheets": sum(int(x["received_sheets_count"] or 0) for x in items),
            "absent_total": sum(int(x["absent_count"] or 0) for x in items),
            "damaged_total": sum(int(x["damaged_count"] or 0) for x in items),
            "open_discrepancies": open_disc, "receipt_status": status_code, "receipt_status_label": status_label,
        },
        "results": items,
    }


def receive_exam_envelope(
    exam: Exam, envelope_code: str, received_sheets_count: int, absent_count: int = 0,
    damaged_count: int = 0, notes: str = "", user=None, allow_update: bool = False,
) -> tuple[int, dict[str, Any]]:
    """Record physical receipt of a returned envelope via QR/barcode and auto-report discrepancies."""
    order = OMRPrintOrder.objects.filter(exam=exam, is_deleted=False).first()
    if not order or order.status != OMRPrintOrder.Status.COMPLETED:
        return 400, {"success": False, "code": "PRINT_NOT_COMPLETED", "message": "لا يمكن استلام مظاريف اختبار لم تكتمل طباعته رسمياً في نظام الطباعة."}

    code = str(envelope_code or "").strip()
    if not code:
        return 400, {"success": False, "code": "ENVELOPE_CODE_REQUIRED", "message": "رمز المظروف (الباركود / QR) إلزامي."}

    env = (
        ExamPrintEnvelope.objects.filter(envelope_code__iexact=code, is_deleted=False)
        .select_related("exam", "exam_center", "governorate", "received_by").first()
    )
    if not env:
        return 404, {"success": False, "code": "ENVELOPE_NOT_FOUND", "message": f"لم يتم العثور على مظروف بالرمز ({code})."}
    if env.exam_id != exam.id:
        return 400, {"success": False, "code": "WRONG_EXAM_ENVELOPE", "message": f"هذا المظروف يتبع اختباراً آخر: «{env.exam.title}»."}
    if env.status in RECEIPT_LOCKED_STATUSES:
        return 409, {
            "success": False, "code": "RECEIPT_LOCKED_AFTER_SCAN",
            "message": f"لا يمكن تعديل استلام المظروف ({env.envelope_code}) لأنه دخل مرحلة «{env.get_status_display()}» — بيانات الاستلام مقفلة.",
            "envelope": serialize_envelope(env, {}),
        }
    if env.status in RECEIVED_ENVELOPE_STATUSES and not allow_update:
        who = _user_display_name(env.received_by) or "مستخدم غير محدد"
        when = timezone.localtime(env.received_at).strftime("%Y-%m-%d %H:%M") if env.received_at else "—"
        return 409, {
            "success": False, "code": "ALREADY_RECEIVED",
            "message": f"المظروف ({env.envelope_code}) مسجّل استلامه مسبقاً بواسطة ({who}) بتاريخ ({when}).",
            "envelope": serialize_envelope(env, {}),
        }
    if received_sheets_count < 0 or absent_count < 0 or damaged_count < 0:
        return 400, {"success": False, "code": "INVALID_COUNTS", "message": "الأعداد المدخلة لا يمكن أن تكون سالبة."}
    expected, authed_user = int(env.students_count or 0), (user if (user and getattr(user, "is_authenticated", False)) else None)
    discrepancy = expected - (received_sheets_count + absent_count)
    with transaction.atomic():
        env.status, env.received_at = ExamPrintEnvelope.Status.RECEIVED_FOR_GRADING, timezone.now()
        if authed_user:
            env.received_by = authed_user
        env.received_sheets_count, env.absent_count, env.damaged_count, env.receipt_notes = received_sheets_count, absent_count, damaged_count, (notes or "").strip()
        env.save(update_fields=["status", "received_at", "received_by", "received_sheets_count", "absent_count", "damaged_count", "receipt_notes"])

        created_report = None
        if discrepancy != 0:
            disc_type = OMREnvelopeDiscrepancyReport.DiscrepancyType.DEFICIT if discrepancy > 0 else OMREnvelopeDiscrepancyReport.DiscrepancyType.SURPLUS
            default_note = (
                f"عجز بمقدار ({discrepancy}) ورقة عند استلام المظروف {env.envelope_code}"
                if discrepancy > 0 else f"فائض بمقدار ({abs(discrepancy)}) ورقة عند استلام المظروف {env.envelope_code}"
            )
            final_note = f"{default_note} — {notes.strip()}" if notes and notes.strip() else default_note
            created_report = OMREnvelopeDiscrepancyReport.objects.create(
                reference_code=_next_reference_code(), exam=exam, envelope=env, envelope_code=env.envelope_code,
                exam_center=env.exam_center.name_ar if env.exam_center else "",
                governorate=env.governorate.name_ar if env.governorate else "",
                expected_count=expected, scanned_count=received_sheets_count, absent_count=absent_count,
                discrepancy_amount=discrepancy, discrepancy_type=disc_type,
                status=OMREnvelopeDiscrepancyReport.Status.OPEN, notes=final_note, reported_by=authed_user,
            )

    rep_map = {env.id: [_serialize_report_item(created_report)]} if created_report else {}
    if discrepancy == 0:
        msg = f"تم استلام المظروف ({env.envelope_code}) بنجاح — العدد مطابق ({received_sheets_count} ورقة + {absent_count} غائب)."
    elif discrepancy > 0:
        msg = f"تم استلام المظروف ({env.envelope_code}) بعجز ({discrepancy}) ورقة وتحرير المحضر ({created_report.reference_code})."
    else:
        msg = f"تم استلام المظروف ({env.envelope_code}) بفائض ({abs(discrepancy)}) ورقة وتحرير المحضر ({created_report.reference_code})."
    return 200, {
        "success": True, "message": msg, "discrepancy_amount": discrepancy,
        "report_reference_code": created_report.reference_code if created_report else None,
        "envelope": serialize_envelope(env, rep_map),
    }


from exams.services.printing.print_governance_service import (
    COMPLETED_PRINT_ENVELOPE_STATUSES as COMPLETED_ENVELOPE_STATUSES,
)


def sync_print_order_from_envelopes(exam: Exam) -> dict[str, Any]:
    """Keep OMRPrintOrder.status aligned with real ExamPrintEnvelope completion."""
    qs = ExamPrintEnvelope.objects.filter(exam=exam, is_deleted=False)
    total = qs.count()
    if total == 0:
        return {"synced": False, "reason": "no_envelopes", "total": 0, "completed": 0}

    done = qs.filter(
        Q(status__in=COMPLETED_ENVELOPE_STATUSES)
        | (Q(questions_printed=True) & Q(omr_printed=True) & Q(label_printed=True))
    ).count()
    any_started = done > 0 or qs.filter(
        Q(status=ExamPrintEnvelope.Status.PRINTING) | Q(questions_printed=True) | Q(omr_printed=True) | Q(label_printed=True)
    ).exists()

    now = timezone.now()
    if done >= total:
        target_status = OMRPrintOrder.Status.COMPLETED
    elif any_started:
        target_status = OMRPrintOrder.Status.PRINTING
    else:
        return {"synced": False, "reason": "not_started", "total": total, "completed": done}

    order, _ = OMRPrintOrder.objects.get_or_create(
        exam=exam,
        defaults={
            "order_number": f"PRN-REQ-{exam.uniqueCode or exam.id}",
            "scheduled_print_date": now.date(),
            "status": target_status,
            "printed_at": now if target_status == OMRPrintOrder.Status.COMPLETED else None,
        },
    )
    changed = order.status != target_status or (target_status == OMRPrintOrder.Status.COMPLETED and not order.printed_at)
    if changed:
        order.status = target_status
        if target_status == OMRPrintOrder.Status.COMPLETED and not order.printed_at:
            order.printed_at = now
        order.save(update_fields=["status", "printed_at"])
    return {"synced": changed, "status": order.status, "total": total, "completed": done}
