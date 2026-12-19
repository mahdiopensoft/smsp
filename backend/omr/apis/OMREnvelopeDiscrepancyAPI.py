"""
OMREnvelopeDiscrepancyAPI.py — Real DB-backed Envelope Discrepancy Reports (محضر عجز/فائض المظروف).
"""

from __future__ import annotations

from django.db import transaction
from django.utils import timezone
from rest_framework import permissions, status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from exams.models.Exam import Exam
from exams.models.ExamPrintEnvelope import ExamPrintEnvelope
from omr.models.OMREnvelopeDiscrepancyReport import OMREnvelopeDiscrepancyReport


def _serialize_report(rep: OMREnvelopeDiscrepancyReport) -> dict:
    return {
        "id": rep.id,
        "reference_code": rep.reference_code,
        "exam_id": rep.exam_id,
        "envelope_id": rep.envelope_id,
        "envelope_code": rep.envelope_code,
        "exam_center": rep.exam_center,
        "hall_number": rep.hall_number,
        "governorate": rep.governorate,
        "expected_count": rep.expected_count,
        "scanned_count": rep.scanned_count,
        "absent_count": rep.absent_count,
        "discrepancy_amount": rep.discrepancy_amount,
        "discrepancy_type": rep.discrepancy_type,
        "status": rep.status,
        "notes": rep.notes,
        "reported_by": (
            (
                rep.reported_by.get_full_name()
                if hasattr(rep.reported_by, "get_full_name")
                else f"{getattr(rep.reported_by, 'first_name', '') or ''} {getattr(rep.reported_by, 'last_name', '') or ''}".strip()
            )
            or getattr(rep.reported_by, "name_ar", None)
            or getattr(rep.reported_by, "username", None)
            or str(rep.reported_by)
            if rep.reported_by
            else ""
        ),
        "created_at": rep.created_at.isoformat() if rep.created_at else None,
    }


def _next_reference_code() -> str:
    today_tag = timezone.now().strftime("%Y%m%d")
    prefix = f"DIS-{today_tag}-"
    existing_count = OMREnvelopeDiscrepancyReport._base_manager.filter(
        reference_code__startswith=prefix
    ).count()
    seq = existing_count + 1
    while OMREnvelopeDiscrepancyReport._base_manager.filter(
        reference_code=f"{prefix}{seq:04d}"
    ).exists():
        seq += 1
    return f"{prefix}{seq:04d}"


@api_view(["GET", "POST"])
@permission_classes([permissions.IsAuthenticated])
def envelope_discrepancy_api(request):
    """
    GET  /api/omr/envelope-discrepancy/?exam_id=...&envelope_code=...
    POST /api/omr/envelope-discrepancy/  -> Create & persist an official discrepancy report.
    """
    if request.method == "GET":
        qs = OMREnvelopeDiscrepancyReport.objects.select_related("reported_by").all()
        exam_id = request.query_params.get("exam_id") or request.query_params.get("exam")
        if exam_id and str(exam_id).isdigit():
            qs = qs.filter(exam_id=int(exam_id))
        env_code = (request.query_params.get("envelope_code") or "").strip()
        if env_code:
            qs = qs.filter(envelope_code=env_code)
        return Response({"results": [_serialize_report(r) for r in qs[:100]]})

    data = request.data or {}
    exam_id = data.get("exam_id") or data.get("exam")
    if not exam_id or not str(exam_id).isdigit():
        return Response(
            {"success": False, "message": "معرّف الاختبار (exam_id) مطلوب لتوثيق محضر العجز/الفائض."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    exam_obj = Exam.objects.filter(id=int(exam_id), is_deleted=False).first()
    if not exam_obj:
        return Response(
            {"success": False, "message": "الاختبار المحدد غير موجود في قاعدة البيانات."},
            status=status.HTTP_404_NOT_FOUND,
        )

    envelope_obj = None
    env_id = data.get("envelope_id")
    env_code = str(data.get("envelope_code") or "").strip()
    if env_id and str(env_id).isdigit():
        envelope_obj = ExamPrintEnvelope.objects.filter(id=int(env_id), exam=exam_obj).first()
    elif env_code:
        envelope_obj = ExamPrintEnvelope.objects.filter(envelope_code=env_code, exam=exam_obj).first()

    try:
        expected_count = max(0, int(data.get("expected_count") or 0))
        scanned_count = max(0, int(data.get("scanned_count") or 0))
        absent_count = max(0, int(data.get("absent_count") or 0))
    except (ValueError, TypeError):
        return Response(
            {"success": False, "message": "قيم الأعداد (المقيدون/الممسوح/الغياب) غير صالحة."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    diff = expected_count - (scanned_count + absent_count)
    if diff > 0:
        disc_type = OMREnvelopeDiscrepancyReport.DiscrepancyType.DEFICIT
    elif diff < 0:
        disc_type = OMREnvelopeDiscrepancyReport.DiscrepancyType.SURPLUS
    else:
        disc_type = OMREnvelopeDiscrepancyReport.DiscrepancyType.BALANCED

    with transaction.atomic():
        ref_code = _next_reference_code()
        report = OMREnvelopeDiscrepancyReport.objects.create(
            reference_code=ref_code,
            exam=exam_obj,
            envelope=envelope_obj,
            envelope_code=env_code or (envelope_obj.envelope_code if envelope_obj else ""),
            exam_center=str(data.get("exam_center") or "").strip(),
            hall_number=str(data.get("hall_number") or "").strip(),
            governorate=str(data.get("governorate") or "").strip(),
            expected_count=expected_count,
            scanned_count=scanned_count,
            absent_count=absent_count,
            discrepancy_amount=diff,
            discrepancy_type=disc_type,
            notes=str(data.get("notes") or "").strip(),
            reported_by=request.user if request.user.is_authenticated else None,
        )

    return Response(
        {
            "success": True,
            "message": f"تم توثيق وحفظ محضر العجز/الفائض رسمياً برقم مرجعي: {report.reference_code}",
            "report": _serialize_report(report),
        },
        status=status.HTTP_201_CREATED,
    )
