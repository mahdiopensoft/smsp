from __future__ import annotations

from pathlib import Path
from urllib.parse import quote

from django.conf import settings
from django.http import FileResponse, HttpResponse
from rest_framework import serializers, status
from rest_framework.decorators import action
from rest_framework.response import Response
from OpenSoftCoreV41.utils.classes.serializers import DynamicFieldsModelSerializer
from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS

from exams.models.DirectPrintJob import DirectPrintJob
from exams.models.Exam import Exam
from exams.models.ExamPrintEnvelope import ExamPrintEnvelope
from exams.models.PrinterDevice import PrinterDevice
from exams.services.printing.center_print_pipeline import (
    confirm_job_envelopes_printed,
    enqueue_direct_print_job,
    save_job_template_bundle,
)


class DirectPrintJobSerializer(DynamicFieldsModelSerializer):
    execution_mode_display = serializers.CharField(source="get_execution_mode_display", read_only=True)
    job_scope_display = serializers.CharField(source="get_job_scope_display", read_only=True)
    document_track_display = serializers.CharField(source="get_document_track_display", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    printer_name = serializers.CharField(source="printer.name", read_only=True, default="")
    center_name = serializers.CharField(source="exam_center.name_ar", read_only=True, default="")
    progress_pct = serializers.SerializerMethodField()
    has_download_pdf = serializers.SerializerMethodField()

    def get_progress_pct(self, obj) -> int:
        if not obj.total_envelopes:
            return 0
        return min(100, int(round((obj.completed_envelopes / obj.total_envelopes) * 100)))

    def get_has_download_pdf(self, obj) -> bool:
        if not obj.artifact_rel_path:
            return False
        return (Path(settings.MEDIA_ROOT) / obj.artifact_rel_path).is_file()

    class Meta:
        model = DirectPrintJob
        fields = "__all__"
        read_only_fields = ["id", "reference_code", "created_at", "is_deleted"]


class DirectPrintJobMVS(AllMVS):
    """REST API لطابور مهام الطباعة المباشرة للمراكز والمظاريف (/api/exams/print-jobs/)."""

    queryset = DirectPrintJob.objects.all()
    serializer_class = DirectPrintJobSerializer
    enable_actions = ["list", "retrieve"]

    def get_queryset(self):
        qs = DirectPrintJob.objects.select_related("exam", "printer", "exam_center").filter(is_deleted=False)
        exam_id = self.request.query_params.get("exam_id")
        if exam_id and str(exam_id).isdigit():
            qs = qs.filter(exam_id=int(exam_id))
        return qs.order_by("-id")

    def list(self, request, *args, **kwargs):
        qs = self.get_queryset()[:30]
        data = self.get_serializer(qs, many=True).data
        return Response({"success": True, "count": len(data), "results": data})

    def _resolve_target_envelopes(self, exam: Exam, data: dict) -> tuple[list[ExamPrintEnvelope], int | None]:
        qs = ExamPrintEnvelope.objects.select_related("exam_center", "organization").filter(exam=exam, is_deleted=False)
        raw_ids = data.get("envelope_ids")
        resolved_center_id: int | None = None

        if isinstance(raw_ids, list) and raw_ids:
            clean_ids = [int(x) for x in raw_ids if str(x).isdigit()]
            qs = qs.filter(id__in=clean_ids)
        else:
            site_raw = str(data.get("exam_center_id") or "").strip()
            if site_raw:
                if site_raw.startswith("org:"):
                    org_id = site_raw.split(":", 1)[1]
                    if org_id.isdigit():
                        qs = qs.filter(exam_center__isnull=True, organization_id=int(org_id))
                elif site_raw.startswith("center:"):
                    cid = site_raw.split(":", 1)[1]
                    if cid.isdigit():
                        resolved_center_id = int(cid)
                        qs = qs.filter(exam_center_id=resolved_center_id)
                elif site_raw.isdigit():
                    resolved_center_id = int(site_raw)
                    qs = qs.filter(exam_center_id=resolved_center_id)

            gov_id = data.get("governorate_id")
            if gov_id and str(gov_id).isdigit():
                qs = qs.filter(governorate_id=int(gov_id))
            dir_id = data.get("directorate_id")
            if dir_id and str(dir_id).isdigit():
                qs = qs.filter(directorate_id=int(dir_id))
            st_val = str(data.get("status_filter") or "").strip()
            if st_val and st_val not in ("all", "all_envelopes"):
                qs = qs.filter(status=st_val)

        envelopes = list(qs.order_by("global_sequence", "envelope_number", "id"))
        if envelopes and resolved_center_id is None and envelopes[0].exam_center_id:
            first_cid = envelopes[0].exam_center_id
            if all(e.exam_center_id == first_cid for e in envelopes):
                resolved_center_id = first_cid
        return envelopes, resolved_center_id

    @action(detail=False, methods=["post"], url_path="submit")
    def submit(self, request):
        d = request.data
        exam_id = d.get("exam_id")
        try:
            exam = Exam.objects.get(pk=exam_id, is_deleted=False)
        except (Exam.DoesNotExist, ValueError, TypeError):
            return Response({"success": False, "message": "الاختبار المحدد غير موجود."}, status=status.HTTP_404_NOT_FOUND)

        exec_mode = str(d.get("execution_mode") or DirectPrintJob.ExecutionMode.DIRECT_PRINTER)
        track = str(d.get("document_track") or DirectPrintJob.DocumentTrack.QUESTIONS)
        paper_layout = str(d.get("paper_layout") or ("a3" if track == "questions" else "compact_a5"))
        report_placement = str(d.get("report_placement") or "end")
        pause_policy = str(d.get("pause_policy") or DirectPrintJob.PausePolicy.NONE)
        job_scope = str(d.get("job_scope") or DirectPrintJob.JobScope.EXAM_CENTER)

        printer = None
        if exec_mode == DirectPrintJob.ExecutionMode.DIRECT_PRINTER:
            pid = d.get("printer_id")
            printer = PrinterDevice.objects.filter(pk=pid, is_deleted=False, is_active=True).first() if pid else None
            if not printer:
                return Response(
                    {"success": False, "code": "PRINTER_REQUIRED", "message": "يرجى اختيار طابعة مفعّلة للإرسال المباشر."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        if track in (DirectPrintJob.DocumentTrack.QUESTIONS, DirectPrintJob.DocumentTrack.OMR_SHEETS):
            if not d.get("templates") or not d.get("slot_boxes"):
                return Response(
                    {"success": False, "code": "TEMPLATES_MISSING", "message": "بيانات القالب الأساسي للطباعة السريعة غير مكتملة."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        envelopes, resolved_center_id = self._resolve_target_envelopes(exam, d)
        if not envelopes:
            return Response(
                {"success": False, "code": "NO_ENVELOPES", "message": "لا توجد مظاريف مطابقة للنطاق المحدد للطباعة."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        items_progress = []
        total_sheets = 0
        for env in envelopes:
            sheets = 1 if track == DirectPrintJob.DocumentTrack.ENVELOPE_COVERS else int(env.students_count or env.total_sheets or 0)
            total_sheets += sheets
            items_progress.append({
                "envelope_id": env.id,
                "envelope_code": env.envelope_code,
                "envelope_number": env.envelope_number,
                "center_name": env.exam_center.name_ar if env.exam_center_id and env.exam_center else (env.organization.name_ar if env.organization_id and env.organization else "—"),
                "seat_from": env.seat_from,
                "seat_to": env.seat_to,
                "sheets": sheets,
                "status": "pending",
                "elapsed_ms": 0,
                "bytes": 0,
                "error": "",
            })

        ref_code = DirectPrintJob.generate_reference_code()
        save_job_template_bundle(ref_code, {
            "templates": d.get("templates") or {},
            "slot_boxes": d.get("slot_boxes") or {},
            "extra_css": d.get("extra_css") or "",
            "width_mm": d.get("width_mm"),
            "height_mm": d.get("height_mm"),
        })

        job = DirectPrintJob.objects.create(
            reference_code=ref_code,
            exam=exam,
            printer=printer,
            exam_center_id=resolved_center_id,
            execution_mode=exec_mode,
            job_scope=job_scope,
            document_track=track,
            paper_layout=paper_layout,
            report_placement=report_placement,
            pause_policy=pause_policy,
            envelope_ids=[e.id for e in envelopes],
            total_envelopes=len(envelopes),
            total_sheets=total_sheets,
            items_progress=items_progress,
            requested_by=request.user if request.user.is_authenticated else None,
        )

        run_sync = bool(d.get("run_sync", False))
        enqueue_direct_print_job(job.id, run_sync=run_sync)
        if run_sync:
            job.refresh_from_db()

        return Response({
            "success": True,
            "message": f"بدأت مهمة الطباعة السريعة ({ref_code}) لـ {len(envelopes)} مظروف ({total_sheets} ورقة).",
            "job": self.get_serializer(job).data,
        }, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["get"], url_path="progress")
    def progress(self, request, pk=None):
        job = self.get_object()
        return Response({"success": True, "job": self.get_serializer(job).data})

    @action(detail=True, methods=["post"], url_path="resume")
    def resume(self, request, pk=None):
        job = self.get_object()
        if job.status not in (
            DirectPrintJob.Status.PAUSED_CHECKPOINT,
            DirectPrintJob.Status.PARTIALLY_FAILED,
            DirectPrintJob.Status.FAILED,
        ):
            return Response({"success": False, "message": "المهمة ليست في حالة توقف قابلة للاستئناف."}, status=status.HTTP_400_BAD_REQUEST)

        updated = []
        for it in (job.items_progress or []):
            copy_it = dict(it)
            if copy_it.get("status") == "failed":
                copy_it["status"] = "pending"
                copy_it["error"] = ""
            updated.append(copy_it)
        job.items_progress = updated
        job.status = DirectPrintJob.Status.QUEUED
        job.save(update_fields=["items_progress", "status"])
        enqueue_direct_print_job(job.id)
        return Response({"success": True, "message": "تم استئناف مهمة الطباعة للمظاريف المتبقية.", "job": self.get_serializer(job).data})

    @action(detail=True, methods=["post"], url_path="retry-envelope")
    def retry_envelope(self, request, pk=None):
        job = self.get_object()
        env_id = request.data.get("envelope_id")
        if not env_id or not str(env_id).isdigit():
            return Response({"success": False, "message": "معرّف المظروف غير صالح."}, status=status.HTTP_400_BAD_REQUEST)
        target_id = int(env_id)
        updated = []
        found = False
        for it in (job.items_progress or []):
            copy_it = dict(it)
            if int(copy_it.get("envelope_id") or 0) == target_id:
                copy_it["status"] = "pending"
                copy_it["error"] = ""
                found = True
            updated.append(copy_it)
        if not found:
            return Response({"success": False, "message": "المظروف غير موجود ضمن هذه المهمة."}, status=status.HTTP_404_NOT_FOUND)
        job.items_progress = updated
        job.save(update_fields=["items_progress"])
        enqueue_direct_print_job(job.id, target_envelope_id=target_id)
        return Response({"success": True, "message": "جاري إعادة إرسال المظروف المحدد.", "job": self.get_serializer(job).data})

    @action(detail=True, methods=["post"], url_path="cancel")
    def cancel(self, request, pk=None):
        job = self.get_object()
        job.status = DirectPrintJob.Status.CANCELLED
        job.save(update_fields=["status"])
        return Response({"success": True, "message": "تم إيقاف وإلغاء مهمة الطباعة.", "job": self.get_serializer(job).data})

    @action(detail=True, methods=["post"], url_path="confirm-printed")
    def confirm_printed(self, request, pk=None):
        job = self.get_object()
        try:
            res = confirm_job_envelopes_printed(job, request.user)
        except ValueError as exc:
            return Response({"success": False, "message": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        job.refresh_from_db()
        return Response({
            "success": True,
            "message": f"تم تأكيد وتوثيق خروج الأوراق سليمة لـ ({res['confirmed_count']}) مظروف بنجاح.",
            "job": self.get_serializer(job).data,
            "envelopes": res["envelopes"],
        })

    @action(detail=True, methods=["get"], url_path="download")
    def download(self, request, pk=None):
        job = self.get_object()
        if not job.artifact_rel_path:
            return Response({"success": False, "message": "ملف PDF المجمّع غير متاح لهذه المهمة."}, status=status.HTTP_404_NOT_FOUND)
        pdf_file = Path(settings.MEDIA_ROOT) / job.artifact_rel_path
        if not pdf_file.is_file():
            return Response({"success": False, "message": "ملف PDF غير موجود على الخادم."}, status=status.HTTP_404_NOT_FOUND)
        fname = f"{job.reference_code}_{job.document_track}_{job.total_sheets}_sheets.pdf"
        if (request.query_params.get("mode") or "").strip().lower() == "blob":
            resp = HttpResponse(pdf_file.read_bytes(), content_type="application/octet-stream")
            resp["X-Artifact-Filename"] = fname
            return resp
        resp = FileResponse(pdf_file.open("rb"), content_type="application/pdf")
        resp["Content-Disposition"] = f"attachment; filename=\"{job.reference_code}.pdf\"; filename*=UTF-8''{quote(fname)}"
        return resp
