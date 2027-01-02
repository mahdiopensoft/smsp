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
        engine_mode = str(data.get("engine_mode") or "dual").strip().lower()

        http_code, payload = grade_archived_envelopes(
            exam=exam,
            envelope_ids=envelope_ids,
            user=request.user,
            progress_token=str(data.get("progress_token") or "").strip() or None,
            force_regrade=bool(data.get("force_regrade", False)),
            dpi=dpi,
            engine_mode=engine_mode,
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

    @action(detail=False, methods=["get"], url_path="annotated-preview")
    def annotated_preview(self, request):
        from django.http import HttpResponse
        from omr.services.annotated_preview_service import render_submission_annotated_jpeg

        sub_id = request.query_params.get("submission_id")
        sub = Submission.objects.filter(pk=sub_id, is_deleted=False).first() if str(sub_id or "").isdigit() else None
        if not sub:
            return Response({"success": False, "message": "الورقة غير موجودة."}, status=status.HTTP_404_NOT_FOUND)
        jpeg = render_submission_annotated_jpeg(sub)
        if not jpeg:
            return Response({"success": False, "message": "تعذر توليد صورة الفحص المؤشّرة."}, status=status.HTTP_404_NOT_FOUND)
        return HttpResponse(jpeg, content_type="image/jpeg")

    @action(detail=False, methods=["get"], url_path="templates")
    def templates(self, request):
        from omr.services.archive_compare_service import list_active_templates

        return Response(list_active_templates())

    @action(detail=False, methods=["post"], url_path="compare-sheet")
    def compare_sheet(self, request):
        from omr.services.archive_compare_service import compare_sheet_modes

        upload = request.FILES.get("file")
        if not upload:
            return Response({"success": False, "message": "يرجى إرفاق صورة أو ملف PDF لورقة إجابة."}, status=status.HTTP_400_BAD_REQUEST)
        data = request.data or {}
        dpi_raw = data.get("dpi")
        dpi = max(120, min(int(dpi_raw), 400)) if str(dpi_raw or "").isdigit() else 220
        exam_id_raw = data.get("exam_id")
        exam_id = int(exam_id_raw) if str(exam_id_raw or "").isdigit() else None
        http_code, payload = compare_sheet_modes(
            file_bytes=upload.read(),
            filename=upload.name or "sheet.jpg",
            mode_left=str(data.get("mode_left") or "cascade").strip().lower(),
            mode_right=str(data.get("mode_right") or "dual").strip().lower(),
            template_id=str(data.get("template_id") or "AUTO").strip(),
            dpi=dpi,
            exam_id=exam_id,
        )
        return Response(payload, status=http_code)

    @action(detail=False, methods=["post"], url_path="approve-envelope")
    def approve_envelope(self, request):
        from omr.services.archive_grading_approval_service import approve_envelope_grading

        data = request.data or {}
        env_id = data.get("envelope_id")
        if not str(env_id or "").isdigit():
            return Response({"success": False, "message": "يرجى تحديد مظروف صالح."}, status=status.HTTP_400_BAD_REQUEST)
        http_code, payload = approve_envelope_grading(
            envelope_id=int(env_id),
            user=request.user,
            notes=str(data.get("notes") or ""),
        )
        return Response(payload, status=http_code)

    @action(detail=False, methods=["post"], url_path="approve-envelopes")
    def approve_envelopes(self, request):
        from omr.services.archive_grading_approval_service import approve_envelopes_bulk

        data = request.data or {}
        raw_ids = data.get("envelope_ids")
        if not isinstance(raw_ids, list) or not raw_ids:
            return Response({"success": False, "message": "يرجى تحديد مظروف واحد على الأقل."}, status=status.HTTP_400_BAD_REQUEST)
        http_code, payload = approve_envelopes_bulk(
            envelope_ids=raw_ids,
            user=request.user,
            notes=str(data.get("notes") or ""),
        )
        return Response(payload, status=http_code)

    @action(detail=False, methods=["post"], url_path="approve-center")
    def approve_center(self, request):
        from omr.services.archive_grading_approval_service import approve_center_grading

        data = request.data or {}
        exam_id = data.get("exam_id")
        center_id = data.get("center_id")
        exam = Exam.objects.filter(pk=exam_id, is_deleted=False).first() if str(exam_id or "").isdigit() else None
        if not exam or not str(center_id or "").isdigit():
            return Response({"success": False, "message": "يرجى تحديد الاختبار والمركز بشكل صالح."}, status=status.HTTP_400_BAD_REQUEST)
        http_code, payload = approve_center_grading(
            exam=exam,
            center_id=int(center_id),
            user=request.user,
            notes=str(data.get("notes") or ""),
        )
        return Response(payload, status=http_code)
