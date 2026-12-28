"""Dedicated API ViewSet for archive-backed OMR grading (closed/scanned envelopes only)."""

from __future__ import annotations

from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from exams.models.Exam import Exam
from exams.models.ExamPrintEnvelope import ExamPrintEnvelope
from omr.services.archive_grading_queries import (
    get_submission_question_breakdown,
    list_envelope_grading_results,
    list_grading_ready_envelopes,
    list_grading_ready_exams,
    list_grading_scope_options,
)
from submissions.models.Submission import Submission
from omr.services.archive_grading_service import grade_archived_envelopes


class ArchiveGradingMVS(viewsets.ViewSet):
    """Browse scanned envelopes from archive and run real OMR grading directly from disk."""

    @action(detail=False, methods=["get"], url_path="scope-options")
    def scope_options(self, request):
        return Response(
            list_grading_scope_options(
                governorate_id=request.query_params.get("governorate_id"),
                directorate_id=request.query_params.get("directorate_id"),
                center_id=request.query_params.get("center_id"),
            )
        )

    @action(detail=False, methods=["get"], url_path="exams")
    def exams(self, request):
        return Response(list_grading_ready_exams())

    @action(detail=False, methods=["get"], url_path="envelopes")
    def envelopes(self, request):
        exam_id = request.query_params.get("exam_id")
        exam = Exam.objects.filter(pk=exam_id, is_deleted=False).first() if str(exam_id or "").isdigit() else None
        if not exam:
            return Response({"success": False, "message": "يرجى تحديد اختبار صالح."}, status=status.HTTP_400_BAD_REQUEST)
        return Response(
            list_grading_ready_envelopes(
                exam,
                governorate_id=request.query_params.get("governorate_id"),
                directorate_id=request.query_params.get("directorate_id"),
                center_id=request.query_params.get("center_id"),
            )
        )

    @action(detail=False, methods=["post"], url_path="start")
    def start(self, request):
        data = request.data or {}
        exam_id = data.get("exam_id")
        exam = Exam.objects.filter(pk=exam_id, is_deleted=False).first() if str(exam_id or "").isdigit() else None
        if not exam:
            return Response({"success": False, "message": "الاختبار غير موجود."}, status=status.HTTP_404_NOT_FOUND)
        envelope_ids = data.get("envelope_ids") or []
        if not isinstance(envelope_ids, list):
            return Response({"success": False, "message": "صيغة قائمة المظاريف غير صالحة."}, status=status.HTTP_400_BAD_REQUEST)
        dpi_raw = data.get("dpi")
        dpi = max(120, min(int(dpi_raw), 400)) if str(dpi_raw or "").isdigit() else 220

        http_code, payload = grade_archived_envelopes(
            exam=exam,
            envelope_ids=envelope_ids,
            user=request.user,
            progress_token=str(data.get("progress_token") or "").strip() or None,
            force_regrade=bool(data.get("force_regrade", False)),
            dpi=dpi,
        )
        return Response(payload, status=http_code)

    @action(detail=False, methods=["get"], url_path="envelope-results")
    def envelope_results(self, request):
        env_id = request.query_params.get("envelope_id")
        env = ExamPrintEnvelope.objects.filter(pk=env_id, is_deleted=False).first() if str(env_id or "").isdigit() else None
        if not env:
            return Response({"success": False, "message": "المظروف غير موجود."}, status=status.HTTP_404_NOT_FOUND)
        return Response(list_envelope_grading_results(env))

    @action(detail=False, methods=["get"], url_path="submission-details")
    def submission_details(self, request):
        sub_id = request.query_params.get("submission_id")
        sub = (
            Submission.objects.filter(pk=sub_id, is_deleted=False)
            .select_related("registration", "registration__student_profile", "exam_version")
            .first()
            if str(sub_id or "").isdigit()
            else None
        )
        if not sub:
            return Response({"success": False, "message": "الورقة غير موجودة."}, status=status.HTTP_404_NOT_FOUND)
        return Response(get_submission_question_breakdown(sub))
