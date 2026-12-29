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
