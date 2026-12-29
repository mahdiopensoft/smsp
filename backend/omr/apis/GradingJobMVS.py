"""REST API for persistent background OMR grading jobs (`/api/omr/grading-jobs/`)."""

from __future__ import annotations

from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from exams.models.Exam import Exam
from omr.models.OMRGradingJob import OMRGradingJob
from omr.services.grading_job_queries import (
    ACTIVE_JOB_STATUSES,
    build_grading_job_summary,
    query_center_grading_items,
    query_paginated_grading_centers,
)
from omr.services.grading_job_service import control_grading_job, create_and_dispatch_grading_job


class GradingJobMVS(viewsets.ViewSet):
    """Manage persistent Celery/background grading jobs mirroring DirectPrintJobMVS."""

    def _get_job(self, pk):
        return OMRGradingJob.objects.select_related("exam").filter(pk=pk, is_deleted=False).first() if str(pk or "").isdigit() else None

    def list(self, request):
        qs = OMRGradingJob.objects.select_related("exam").filter(is_deleted=False)
        exam_id = request.query_params.get("exam_id")
        if str(exam_id or "").isdigit():
            qs = qs.filter(exam_id=int(exam_id))
        if str(request.query_params.get("active_only") or "").lower() in ("1", "true", "yes"):
            qs = qs.filter(status__in=ACTIVE_JOB_STATUSES)
        limit = min(50, max(1, int(request.query_params.get("limit") or 12)))
        rows = [build_grading_job_summary(j) for j in qs.order_by("-id")[:limit]]
        return Response({"success": True, "count": len(rows), "results": rows})

    def retrieve(self, request, pk=None):
        job = self._get_job(pk)
        if not job:
            return Response({"success": False, "message": "مهمة التصحيح غير موجودة."}, status=status.HTTP_404_NOT_FOUND)
        return Response({"success": True, "job": build_grading_job_summary(job)})

    @action(detail=False, methods=["post"], url_path="submit")
    def submit(self, request):
        d = request.data or {}
        exam_id = d.get("exam_id")
        exam = Exam.objects.filter(pk=exam_id, is_deleted=False).first() if str(exam_id or "").isdigit() else None
        if not exam:
            return Response({"success": False, "message": "الاختبار المحدد غير موجود."}, status=status.HTTP_404_NOT_FOUND)

        def _int_list(val):
            if isinstance(val, list):
                return [int(x) for x in val if str(x).isdigit()]
            return []

        dir_raw = d.get("directorate_id")
        gov_raw = d.get("governorate_id")
        dpi_raw = d.get("dpi")
        workers_raw = d.get("parallel_workers")
        code, payload = create_and_dispatch_grading_job(
            exam=exam,
            job_scope=str(d.get("job_scope") or "selected_envelopes"),
            envelope_ids=_int_list(d.get("envelope_ids")),
            center_ids=_int_list(d.get("center_ids")),
            directorate_id=int(dir_raw) if str(dir_raw or "").isdigit() else None,
            governorate_id=int(gov_raw) if str(gov_raw or "").isdigit() else None,
            engine_mode=str(d.get("engine_mode") or "dual"),
            dpi=int(dpi_raw) if str(dpi_raw or "").isdigit() else 220,
            force_regrade=bool(d.get("force_regrade", False)),
            pause_policy=str(d.get("pause_policy") or "none"),
            parallel_workers=int(workers_raw) if str(workers_raw or "").isdigit() else 1,
            user=request.user,
        )
        return Response(payload, status=code)

    @action(detail=True, methods=["get"], url_path="centers")
    def centers(self, request, pk=None):
        job = self._get_job(pk)
        if not job:
            return Response({"success": False, "message": "مهمة التصحيح غير موجودة."}, status=status.HTTP_404_NOT_FOUND)
        return Response(
            query_paginated_grading_centers(
                job,
                page=int(request.query_params.get("page") or 1),
                page_size=int(request.query_params.get("page_size") or 10),
                search=str(request.query_params.get("search") or ""),
                status_filter=str(request.query_params.get("status") or "all"),
                governorate_id=request.query_params.get("governorate_id"),
            )
        )

    @action(detail=True, methods=["get"], url_path=r"centers/(?P<site_key>[^/]+)/items")
    def center_items(self, request, pk=None, site_key: str = ""):
        job = self._get_job(pk)
        if not job:
            return Response({"success": False, "message": "مهمة التصحيح غير موجودة."}, status=status.HTTP_404_NOT_FOUND)
        return Response(query_center_grading_items(job, site_key))

    @action(detail=True, methods=["post"], url_path="pause")
    def pause(self, request, pk=None):
        job = self._get_job(pk)
        if not job:
            return Response({"success": False, "message": "مهمة التصحيح غير موجودة."}, status=status.HTTP_404_NOT_FOUND)
        code, payload = control_grading_job(job, "pause")
        return Response(payload, status=code)

    @action(detail=True, methods=["post"], url_path="resume")
    def resume(self, request, pk=None):
        job = self._get_job(pk)
        if not job:
            return Response({"success": False, "message": "مهمة التصحيح غير موجودة."}, status=status.HTTP_404_NOT_FOUND)
        code, payload = control_grading_job(job, "resume")
        return Response(payload, status=code)

    @action(detail=True, methods=["post"], url_path="cancel")
    def cancel(self, request, pk=None):
        job = self._get_job(pk)
        if not job:
            return Response({"success": False, "message": "مهمة التصحيح غير موجودة."}, status=status.HTTP_404_NOT_FOUND)
        code, payload = control_grading_job(job, "cancel")
        return Response(payload, status=code)
