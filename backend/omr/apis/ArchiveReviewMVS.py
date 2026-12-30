"""Dedicated API ViewSet for Archive Review & Audit (`omr-archive-review`)."""

from __future__ import annotations

from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from exams.models.Exam import Exam
from exams.models.ExamPrintEnvelope import ExamPrintEnvelope
from omr.services.archive_review_service import (
    confirm_sheet_review,
    list_review_envelopes,
    list_review_scope_options,
    list_review_sheets,
    list_submission_audit_logs,
    resolve_question_review,
)
from omr.services.review_approval_service import (
    approve_center_review,
    approve_envelope_review,
    confirm_blank_sheets_bulk,
)


def _client_ip(request) -> str | None:
    fwd = request.META.get("HTTP_X_FORWARDED_FOR")
    if fwd:
        return fwd.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


class ArchiveReviewMVS(viewsets.ViewSet):
    """Review & audit only envelopes officially approved from `omr-archive-grading`."""

    @action(detail=False, methods=["get"], url_path="scope-options")
    def scope_options(self, request):
        return Response(
            list_review_scope_options(
                governorate_id=request.query_params.get("governorate_id"),
                directorate_id=request.query_params.get("directorate_id"),
                center_id=request.query_params.get("center_id"),
            )
        )

    @action(detail=False, methods=["get"], url_path="envelopes")
    def envelopes(self, request):
        exam_id = request.query_params.get("exam_id")
        exam = Exam.objects.filter(pk=exam_id, is_deleted=False).first() if str(exam_id or "").isdigit() else None
        if not exam:
            return Response({"success": False, "message": "يرجى تحديد اختبار صالح."}, status=status.HTTP_400_BAD_REQUEST)
        return Response(
            list_review_envelopes(
                exam,
                governorate_id=request.query_params.get("governorate_id"),
                directorate_id=request.query_params.get("directorate_id"),
                center_id=request.query_params.get("center_id"),
            )
        )

    @action(detail=False, methods=["get"], url_path="sheets")
    def sheets(self, request):
        env_id = request.query_params.get("envelope_id")
        env = ExamPrintEnvelope.objects.filter(pk=env_id, is_deleted=False).first() if str(env_id or "").isdigit() else None
        if not env:
            return Response({"success": False, "message": "المظروف غير موجود."}, status=status.HTTP_404_NOT_FOUND)
        code, payload = list_review_sheets(env)
        return Response(payload, status=code)

    @action(detail=False, methods=["post"], url_path="resolve-question")
    def resolve_question(self, request):
        data = request.data or {}
        sub_id = data.get("submission_id")
        q_num = data.get("question_number")
        if not str(sub_id or "").isdigit() or not str(q_num or "").isdigit():
            return Response({"success": False, "message": "بيانات الورقة أو السؤال غير صالحة."}, status=status.HTTP_400_BAD_REQUEST)
        code, payload = resolve_question_review(
            submission_id=int(sub_id),
            question_number=int(q_num),
            final_choice=str(data.get("final_choice") or ""),
            reason_code=str(data.get("reason_code") or "OTHER"),
            reason_text=str(data.get("reason_text") or ""),
            reviewer=request.user,
            ip_address=_client_ip(request),
        )
        return Response(payload, status=code)

    @action(detail=False, methods=["post"], url_path="confirm-sheet")
    def confirm_sheet(self, request):
        data = request.data or {}
        sub_id = data.get("submission_id")
        if not str(sub_id or "").isdigit():
            return Response({"success": False, "message": "رقم الورقة غير صالح."}, status=status.HTTP_400_BAD_REQUEST)
        code, payload = confirm_sheet_review(
            submission_id=int(sub_id),
            reason_code=str(data.get("reason_code") or "OTHER"),
            reason_text=str(data.get("reason_text") or ""),
            admin_status=str(data.get("admin_status") or "regular"),
            reviewer=request.user,
            ip_address=_client_ip(request),
        )
        return Response(payload, status=code)

    @action(detail=False, methods=["get"], url_path="audit-logs")
    def audit_logs(self, request):
        sub_id = request.query_params.get("submission_id")
        if not str(sub_id or "").isdigit():
            return Response({"success": False, "message": "رقم الورقة غير صالح."}, status=status.HTTP_400_BAD_REQUEST)
        return Response(list_submission_audit_logs(int(sub_id)))

    @action(detail=False, methods=["post"], url_path="approve-envelope")
    def approve_envelope(self, request):
        data = request.data or {}
        env_id = data.get("envelope_id")
        if not str(env_id or "").isdigit():
            return Response({"success": False, "message": "رقم المظروف غير صالح."}, status=status.HTTP_400_BAD_REQUEST)
        code, payload = approve_envelope_review(
            envelope_id=int(env_id), notes=str(data.get("notes") or ""), approver=request.user,
        )
        return Response(payload, status=code)

    @action(detail=False, methods=["post"], url_path="confirm-blank-bulk")
    def confirm_blank_bulk(self, request):
        data = request.data or {}
        env_id = data.get("envelope_id")
        if not str(env_id or "").isdigit():
            return Response({"success": False, "message": "رقم المظروف غير صالح."}, status=status.HTTP_400_BAD_REQUEST)
        sub_ids = data.get("submission_ids")
        code, payload = confirm_blank_sheets_bulk(
            envelope_id=int(env_id),
            admin_status=str(data.get("admin_status") or "regular"),
            submission_ids=sub_ids if isinstance(sub_ids, list) else None,
            reason_text=str(data.get("reason_text") or ""),
            reviewer=request.user, ip_address=_client_ip(request),
        )
        return Response(payload, status=code)

    @action(detail=False, methods=["post"], url_path="approve-center")
    def approve_center(self, request):
        data = request.data or {}
        exam_id, center_id = data.get("exam_id"), data.get("center_id")
        if not str(exam_id or "").isdigit() or not str(center_id or "").isdigit():
            return Response({"success": False, "message": "بيانات الاختبار أو المركز غير صالحة."}, status=status.HTTP_400_BAD_REQUEST)
        code, payload = approve_center_review(
            exam_id=int(exam_id), center_id=int(center_id), notes=str(data.get("notes") or ""), approver=request.user,
        )
        return Response(payload, status=code)
