"""
OMREnvelopeDiscrepancyAPI.py — Real DB-backed Envelope Discrepancy Reports (محضر عجز/فائض المظروف).
"""

from __future__ import annotations

from django.db import transaction
from django.utils import timezone
from OpenSoftCoreV41.utils.classes.pagination import CustomPageNumberPagination
from OpenSoftCoreV41.utils.helpers.exceptions import (
    ResourceNotFoundException,
    ValidationException,
)
from OpenSoftCoreV41.utils.helpers.exceptions.response_handler import ResponseHandler
from rest_framework import permissions, serializers
from rest_framework.decorators import api_view, permission_classes

from exams.models.Exam import Exam
from exams.models.ExamPrintEnvelope import ExamPrintEnvelope
from omr.models.OMREnvelopeDiscrepancyReport import OMREnvelopeDiscrepancyReport


class DiscrepancyReportCreateSerializer(serializers.Serializer):
    exam_id = serializers.IntegerField(min_value=1, required=False)
    exam = serializers.IntegerField(min_value=1, required=False)
    envelope_id = serializers.IntegerField(min_value=1, required=False, allow_null=True)
    envelope_code = serializers.CharField(max_length=80, required=False, allow_blank=True, default="")
    exam_center = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")
    hall_number = serializers.CharField(max_length=100, required=False, allow_blank=True, default="")
    governorate = serializers.CharField(max_length=120, required=False, allow_blank=True, default="")
    expected_count = serializers.IntegerField(min_value=0, required=False, default=0)
    scanned_count = serializers.IntegerField(min_value=0, required=False, default=0)
    absent_count = serializers.IntegerField(min_value=0, required=False, default=0)
    notes = serializers.CharField(required=False, allow_blank=True, default="")

    def validate(self, attrs):
        resolved_exam_id = attrs.get("exam_id") or attrs.get("exam")
        if not resolved_exam_id:
            raise serializers.ValidationError(
                {"exam_id": "معرّف الاختبار (exam_id) مطلوب لتوثيق محضر العجز/الفائض."}
            )
        attrs["resolved_exam_id"] = resolved_exam_id
        return attrs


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
        qs = (
            OMREnvelopeDiscrepancyReport.objects
            .select_related("reported_by")
            .order_by("-created_at", "-id")
        )
        exam_id = request.query_params.get("exam_id") or request.query_params.get("exam")
        if exam_id is not None and str(exam_id).strip() != "":
            if not str(exam_id).isdigit():
                raise ValidationException(message="معرّف الاختبار (exam_id) يجب أن يكون رقماً صحيحاً.")
            qs = qs.filter(exam_id=int(exam_id))
        env_code = (request.query_params.get("envelope_code") or "").strip()
        if env_code:
            qs = qs.filter(envelope_code=env_code)
        paginator = CustomPageNumberPagination()
        page = paginator.paginate_queryset(qs, request)
        return paginator.get_paginated_response([_serialize_report(r) for r in page])

    serializer = DiscrepancyReportCreateSerializer(data=request.data or {})
    serializer.is_valid(raise_exception=True)
    validated = serializer.validated_data

    exam_id = validated["resolved_exam_id"]
    exam_obj = Exam.objects.filter(id=exam_id, is_deleted=False).first()
    if not exam_obj:
        raise ResourceNotFoundException(resource_name="الاختبار", identifier=exam_id)

    envelope_obj = None
    env_id = validated.get("envelope_id")
    env_code = validated["envelope_code"].strip()
    if env_id:
        envelope_obj = ExamPrintEnvelope.objects.filter(id=env_id, exam=exam_obj).first()
    elif env_code:
        envelope_obj = ExamPrintEnvelope.objects.filter(envelope_code=env_code, exam=exam_obj).first()

    expected_count = validated["expected_count"]
    scanned_count = validated["scanned_count"]
    absent_count = validated["absent_count"]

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
            exam_center=validated["exam_center"].strip(),
            hall_number=validated["hall_number"].strip(),
            governorate=validated["governorate"].strip(),
            expected_count=expected_count,
            scanned_count=scanned_count,
            absent_count=absent_count,
            discrepancy_amount=diff,
            discrepancy_type=disc_type,
            notes=validated["notes"].strip(),
            reported_by=request.user if request.user.is_authenticated else None,
        )

    serialized = _serialize_report(report)
    return ResponseHandler.created(
        data=serialized,
        message=f"تم توثيق وحفظ محضر العجز/الفائض رسمياً برقم مرجعي: {report.reference_code}",
        report=serialized,
    )
