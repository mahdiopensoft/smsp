from __future__ import annotations

from pathlib import Path
from urllib.parse import quote

from django.conf import settings
from django.core import signing
from django.http import FileResponse
from rest_framework import status
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS

from exams.models.DirectPrintJob import DirectPrintJob
from exams.models.DirectPrintJobItem import DirectPrintJobItem
from exams.models.Exam import Exam
from exams.models.ExamPrintEnvelope import ExamPrintEnvelope
from exams.models.PrinterDevice import PrinterDevice
from exams.services.printing.center_print_pipeline import _load_job_template_bundle, confirm_job_envelopes_printed, enqueue_direct_print_job, save_job_template_bundle
from exams.services.printing.job_item_state import (
    check_exam_print_job_submission_guard, purge_previous_exam_print_jobs, resolve_target_envelopes_for_job,
)
from exams.services.printing.print_governance_service import check_direct_print_submit_governance, record_audited_bulk_reprint
from exams.services.printing.job_progress_queries import build_job_summary_payload, query_center_job_items, query_paginated_job_centers
from exams.services.printing.print_packaging_service import build_envelope_pdf_filename, build_single_center_download

_DL_SIGNER_SALT = "exams.direct_print.stream_download"
_DL_TOKEN_MAX_AGE = 900  # 15 minutes


def _make_file_response(file_path: Path, filename: str, content_type: str) -> FileResponse:
    resp = FileResponse(file_path.open("rb"), content_type=content_type)
    resp["Content-Length"] = str(file_path.stat().st_size)
    resp["Accept-Ranges"] = "bytes"
    ascii_fallback = "exam_print_package.zip" if content_type == "application/zip" else "exam_print_file.pdf"
    resp["Content-Disposition"] = f'attachment; filename="{ascii_fallback}"; filename*=UTF-8\'\'{quote(filename)}'
    return resp


def _verify_download_token(token: str, expected_job_id: int) -> bool:
    if not token:
        return False
    signer = signing.TimestampSigner(salt=_DL_SIGNER_SALT)
    try:
        raw = signer.unsign(token, max_age=_DL_TOKEN_MAX_AGE)
        parts = raw.split(":")
        return len(parts) >= 2 and parts[0].isdigit() and int(parts[0]) == int(expected_job_id)
    except signing.BadSignature:
        return False


class DirectPrintJobMVS(AllMVS):
    """REST API لطابور مهام الطباعة المباشرة وتغليف المظاريف (/api/exams/print-jobs/)."""

    queryset = DirectPrintJob.objects.all()
    enable_actions = ["list", "retrieve"]

    def get_queryset(self):
        qs = DirectPrintJob.objects.select_related("exam", "printer", "exam_center").filter(is_deleted=False)
        exam_id = self.request.query_params.get("exam_id")
        if exam_id and str(exam_id).isdigit():
            qs = qs.filter(exam_id=int(exam_id))
        if str(self.request.query_params.get("active_only", "")).lower() in ("1", "true", "yes"):
            qs = qs.filter(status__in=[
                DirectPrintJob.Status.QUEUED,
                DirectPrintJob.Status.RENDERING,
                DirectPrintJob.Status.SPOOLING,
                DirectPrintJob.Status.PAUSED_CHECKPOINT,
                DirectPrintJob.Status.AWAITING_CONFIRMATION,
                DirectPrintJob.Status.PARTIALLY_FAILED,
            ])
        return qs.order_by("-id")

    def list(self, request, *args, **kwargs):
        limit = min(50, max(1, int(request.query_params.get("limit") or 20)))
        rows = [build_job_summary_payload(j) for j in self.get_queryset()[:limit]]
        return Response({"success": True, "count": len(rows), "results": rows})

    def retrieve(self, request, *args, **kwargs):
        job = self.get_object()
        return Response({"success": True, "job": build_job_summary_payload(job)})

    @action(detail=False, methods=["post"], url_path="submit")
    def submit(self, request):
        d = request.data
        try:
            exam = Exam.objects.get(pk=d.get("exam_id"), is_deleted=False)
        except (Exam.DoesNotExist, ValueError, TypeError):
            return Response({"success": False, "message": "الاختبار المحدد غير موجود."}, status=status.HTTP_404_NOT_FOUND)

        guard_code, guard_msg, blocking_job = check_exam_print_job_submission_guard(
            exam.id, replace_stopped=bool(d.get("replace_stopped", False)),
        )
        if guard_code:
            return Response(
                {
                    "success": False, "code": guard_code, "message": guard_msg,
                    "existing_job": build_job_summary_payload(blocking_job) if blocking_job else None,
                },
                status=status.HTTP_409_CONFLICT,
            )

        exec_mode = str(d.get("execution_mode") or DirectPrintJob.ExecutionMode.DIRECT_PRINTER)
        packaging_mode = str(d.get("packaging_mode") or DirectPrintJob.PackagingMode.ZIP_BY_ENVELOPE)
        if exec_mode == DirectPrintJob.ExecutionMode.MASTER_PDF and packaging_mode not in (
            DirectPrintJob.PackagingMode.ZIP_BY_ENVELOPE,
            DirectPrintJob.PackagingMode.ZIP_BY_CENTER,
        ):
            return Response(
                {"success": False, "code": "INVALID_PACKAGING_MODE", "message": "نمط التغليف غير مدعوم؛ اختر التنظيم في مجلدات حسب المظاريف أو المراكز."},
                status=status.HTTP_400_BAD_REQUEST,
            )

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

        envelopes, resolved_center_id = resolve_target_envelopes_for_job(exam, d)
        if not envelopes:
            return Response({"success": False, "code": "NO_ENVELOPES", "message": "لا توجد مظاريف مطابقة للنطاق المحدد للطباعة."}, status=status.HTTP_400_BAD_REQUEST)

        reprint_reason, reprint_notes = str(d.get("reprint_reason") or ""), str(d.get("reprint_notes") or "")
        gov_http, gov_err, already_printed = check_direct_print_submit_governance(
            exam, envelopes, track, reprint_reason=reprint_reason, reprint_notes=reprint_notes,
        )
        if gov_err:
            return Response(gov_err, status=gov_http)

        site_keys: set[str] = set()
        total_sheets = 0
        raw_items_data = []
        for seq, env in enumerate(envelopes, start=1):
            sheets = 1 if track == DirectPrintJob.DocumentTrack.ENVELOPE_COVERS else int(env.students_count or env.total_sheets or 0)
            total_sheets += sheets
            sk = f"center:{env.exam_center_id}" if env.exam_center_id else (f"org:{env.organization_id}" if env.organization_id else f"env:{env.id}")
            site_keys.add(sk)
            cname = env.exam_center.name_ar if env.exam_center_id and env.exam_center else (env.organization.name_ar if env.organization_id and env.organization else "—")
            ccode = (env.exam_center.code if env.exam_center_id and env.exam_center and env.exam_center.code else "") or (f"SCH{env.organization_id}" if env.organization_id else "")
            raw_items_data.append((seq, env, sk, ccode, cname, sheets))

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
            packaging_mode=packaging_mode,
            job_scope=job_scope,
            document_track=track,
            paper_layout=paper_layout,
            report_placement=report_placement,
            pause_policy=pause_policy,
            envelope_ids=[e.id for e in envelopes],
            total_centers=len(site_keys),
            total_envelopes=len(envelopes),
            total_sheets=total_sheets,
            requested_by=request.user if request.user.is_authenticated else None,
        )

        DirectPrintJobItem.objects.bulk_create([
            DirectPrintJobItem(
                job=job, envelope=env, sequence=seq,
                governorate_id_val=env.governorate_id,
                governorate_name=env.governorate.name_ar if env.governorate_id and env.governorate else "",
                directorate_id_val=env.directorate_id,
                directorate_name=env.directorate.name_ar if env.directorate_id and env.directorate else "",
                site_key=sk, center_code=ccode, center_name=cname,
                envelope_code=env.envelope_code, envelope_number=env.envelope_number,
                seat_from=env.seat_from or "", seat_to=env.seat_to or "", sheets=sheets,
            )
            for seq, env, sk, ccode, cname, sheets in raw_items_data
        ], batch_size=500)

        # Keep ONLY the latest print job per exam: purge older jobs + their DB items & disk files
        purge_previous_exam_print_jobs(exam.id, keep_job_id=job.id)
        audited_reprints_logged = 0
        if already_printed:
            audited_reprints_logged = record_audited_bulk_reprint(exam, already_printed, track, reason=reprint_reason, notes=reprint_notes, user=request.user, job_ref=ref_code)

        run_sync = bool(d.get("run_sync", False))
        enqueue_direct_print_job(job.id, run_sync=run_sync)
        job.refresh_from_db()

        return Response({
            "success": True,
            "message": f"بدأت مهمة الطباعة السريعة ({ref_code}) لـ {len(site_keys)} مركز ({len(envelopes)} مظروف • {total_sheets} ورقة).",
            "audited_reprints_logged": audited_reprints_logged,
            "job": build_job_summary_payload(job),
        }, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["get"], url_path="summary")
    def summary(self, request, pk=None):
        job = self.get_object()
        return Response({"success": True, "job": build_job_summary_payload(job)})

    @action(detail=True, methods=["get"], url_path="progress")
    def progress(self, request, pk=None):
        job = self.get_object()
        return Response({"success": True, "job": build_job_summary_payload(job)})

    @action(detail=True, methods=["get"], url_path="centers")
    def centers(self, request, pk=None):
        job = self.get_object()
        qp = request.query_params
        gov_raw = qp.get("governorate_id")
        dir_raw = qp.get("directorate_id")
        data = query_paginated_job_centers(
            job,
            page=int(qp.get("page") or 1),
            page_size=int(qp.get("page_size") or 10),
            search=qp.get("search") or "",
            status_filter=qp.get("status") or "all",
            governorate_id=int(gov_raw) if gov_raw and str(gov_raw).isdigit() else None,
            directorate_id=int(dir_raw) if dir_raw and str(dir_raw).isdigit() else None,
        )
        return Response({"success": True, **data})

    @action(detail=True, methods=["get"], url_path="center-items")
    def center_items(self, request, pk=None):
        job = self.get_object()
        site_key = str(request.query_params.get("site_key") or "").strip()
        if not site_key:
            return Response({"success": False, "message": "يجب تحديد مفتاح المركز."}, status=status.HTTP_400_BAD_REQUEST)
        return Response({"success": True, "results": query_center_job_items(job, site_key)})

    @action(detail=True, methods=["post"], url_path="pause")
    def pause(self, request, pk=None):
        job = self.get_object()
        if job.status not in (DirectPrintJob.Status.QUEUED, DirectPrintJob.Status.RENDERING, DirectPrintJob.Status.SPOOLING):
            return Response({"success": False, "message": "المهمة ليست قيد التنفيذ حالياً."}, status=status.HTTP_400_BAD_REQUEST)
        DirectPrintJobItem.objects.filter(job=job, status=DirectPrintJobItem.Status.PROCESSING).update(status=DirectPrintJobItem.Status.PENDING)
        job.status = DirectPrintJob.Status.PAUSED_CHECKPOINT
        job.current_envelope_code = ""
        job.save(update_fields=["status", "current_envelope_code"])
        return Response({"success": True, "message": "تم إيقاف المهمة مؤقتاً؛ يمكنك متابعتها واستئناف المتبقي في أي وقت.", "job": build_job_summary_payload(job)})

    @action(detail=True, methods=["post"], url_path="resume")
    def resume(self, request, pk=None):
        job = self.get_object()
        if job.status not in (
            DirectPrintJob.Status.PAUSED_CHECKPOINT, DirectPrintJob.Status.CANCELLED,
            DirectPrintJob.Status.PARTIALLY_FAILED, DirectPrintJob.Status.FAILED,
        ):
            return Response({"success": False, "message": "المهمة ليست في حالة توقف قابلة للاستئناف."}, status=status.HTTP_400_BAD_REQUEST)
        if job.document_track != DirectPrintJob.DocumentTrack.ENVELOPE_COVERS:
            bundle = _load_job_template_bundle(job.reference_code)
            if not bundle.get("templates") or not bundle.get("slot_boxes"):
                return Response({"success": False, "message": "بيانات قوالب هذه المهمة لم تعد متوفرة؛ يرجى إعداد مهمة طباعة جديدة."}, status=status.HTTP_400_BAD_REQUEST)
        DirectPrintJobItem.objects.filter(
            job=job, status__in=[DirectPrintJobItem.Status.FAILED, DirectPrintJobItem.Status.PROCESSING],
        ).update(status=DirectPrintJobItem.Status.PENDING, error_code="", error_message="")
        job.status = DirectPrintJob.Status.QUEUED
        job.error_code = ""
        job.error_message = ""
        job.finished_at = None
        job.save(update_fields=["status", "error_code", "error_message", "finished_at"])
        enqueue_direct_print_job(job.id)
        return Response({"success": True, "message": "تم استئناف مهمة الطباعة من حيث توقفت للمظاريف المتبقية.", "job": build_job_summary_payload(job)})

    @action(detail=True, methods=["post"], url_path="retry-envelope")
    def retry_envelope(self, request, pk=None):
        job = self.get_object()
        env_id = request.data.get("envelope_id")
        if not env_id or not str(env_id).isdigit():
            return Response({"success": False, "message": "معرّف المظروف غير صالح."}, status=status.HTTP_400_BAD_REQUEST)
        target_id = int(env_id)
        updated = DirectPrintJobItem.objects.filter(job=job, envelope_id=target_id, is_deleted=False).update(
            status=DirectPrintJobItem.Status.PENDING, error_code="", error_message="",
        )
        if not updated:
            return Response({"success": False, "message": "المظروف غير موجود ضمن هذه المهمة."}, status=status.HTTP_404_NOT_FOUND)
        enqueue_direct_print_job(job.id, target_envelope_id=target_id)
        return Response({"success": True, "message": "جاري إعادة تجهيز المظروف المحدد.", "job": build_job_summary_payload(job)})

    @action(detail=True, methods=["post"], url_path="retry-center")
    def retry_center(self, request, pk=None):
        job = self.get_object()
        site_key = str(request.data.get("site_key") or "").strip()
        if not site_key:
            return Response({"success": False, "message": "مفتاح المركز غير صالح."}, status=status.HTTP_400_BAD_REQUEST)
        updated = DirectPrintJobItem.objects.filter(
            job=job, site_key=site_key, status=DirectPrintJobItem.Status.FAILED, is_deleted=False
        ).update(status=DirectPrintJobItem.Status.PENDING, error_code="", error_message="")
        if not updated:
            return Response({"success": False, "message": "لا توجد مظاريف متعثّرة لهذا المركز."}, status=status.HTTP_400_BAD_REQUEST)
        enqueue_direct_print_job(job.id, target_site_key=site_key)
        return Response({"success": True, "message": "جاري إعادة تجهيز المظاريف المتعثّرة لهذا المركز.", "job": build_job_summary_payload(job)})

    @action(detail=True, methods=["post"], url_path="cancel")
    def cancel(self, request, pk=None):
        job = self.get_object()
        if job.status == DirectPrintJob.Status.COMPLETED:
            return Response({"success": False, "code": "JOB_ALREADY_COMPLETED", "message": "لا يمكن إلغاء مهمة طباعة مكتملة ومؤكدة."}, status=status.HTTP_409_CONFLICT)
        DirectPrintJobItem.objects.filter(job=job, status=DirectPrintJobItem.Status.PROCESSING).update(status=DirectPrintJobItem.Status.PENDING)
        job.status = DirectPrintJob.Status.CANCELLED
        job.current_envelope_code = ""
        job.save(update_fields=["status", "current_envelope_code"])
        return Response({"success": True, "message": "تم إيقاف مهمة الطباعة (ويمكنك استئناف المتبقي لاحقاً).", "job": build_job_summary_payload(job)})

    @action(detail=True, methods=["post"], url_path="confirm-printed")
    def confirm_printed(self, request, pk=None):
        job = self.get_object()
        site_key = str(request.data.get("site_key") or "").strip() or None
        try:
            res = confirm_job_envelopes_printed(job, request.user, site_key=site_key)
        except ValueError as exc:
            return Response({"success": False, "message": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        job.refresh_from_db()
        return Response({
            "success": True,
            "message": f"تم تأكيد وتوثيق خروج الأوراق سليمة لـ ({res['confirmed_count']}) مظروف بنجاح.",
            "job": build_job_summary_payload(job),
            "envelopes": res["envelopes"],
        })

    @action(detail=True, methods=["post"], url_path="download-token")
    def download_token(self, request, pk=None):
        """Mint a 15-minute HMAC-signed token for native zero-RAM browser streaming download."""
        job = self.get_object()
        uid = getattr(request.user, "id", 0) or 0
        token = signing.TimestampSigner(salt=_DL_SIGNER_SALT).sign(f"{job.id}:{uid}")
        return Response({"success": True, "token": token})

    def _serve_job_download(self, job: DirectPrintJob, kind: str, site_key: str = "", envelope_id: str = ""):
        if kind == "center":
            items = list(DirectPrintJobItem.objects.filter(job=job, site_key=site_key, is_deleted=False).order_by("sequence", "id"))
            try:
                fpath, fname, ctype = build_single_center_download(job, items)
            except ValueError as exc:
                return Response({"success": False, "message": str(exc)}, status=status.HTTP_404_NOT_FOUND)
            return _make_file_response(fpath, fname, ctype)

        if kind == "envelope" and str(envelope_id).isdigit():
            item = DirectPrintJobItem.objects.filter(job=job, envelope_id=int(envelope_id), is_deleted=False).first()
            if not item or not item.artifact_rel_path:
                return Response({"success": False, "message": "ملف المظروف غير متاح بعد."}, status=status.HTTP_404_NOT_FOUND)
            fpath = Path(settings.MEDIA_ROOT) / item.artifact_rel_path
            if not fpath.is_file():
                return Response({"success": False, "message": "ملف المظروف غير موجود على الخادم."}, status=status.HTTP_404_NOT_FOUND)
            return _make_file_response(fpath, build_envelope_pdf_filename(item), "application/pdf")

        if not job.artifact_rel_path:
            return Response({"success": False, "message": "حزمة الطباعة النهائية غير متاحة بعد."}, status=status.HTTP_404_NOT_FOUND)
        fpath = Path(settings.MEDIA_ROOT) / job.artifact_rel_path
        if not fpath.is_file():
            return Response({"success": False, "message": "ملف الحزمة غير موجود على الخادم."}, status=status.HTTP_404_NOT_FOUND)
        is_zip = fpath.suffix.lower() == ".zip"
        fname = job.artifact_filename or f"{job.reference_code}{'.zip' if is_zip else '.pdf'}"
        return _make_file_response(fpath, fname, "application/zip" if is_zip else "application/pdf")

    @action(detail=True, methods=["get"], url_path="download")
    def download(self, request, pk=None):
        job = self.get_object()
        qp = request.query_params
        return self._serve_job_download(job, str(qp.get("kind") or "archive"), str(qp.get("site_key") or ""), str(qp.get("envelope_id") or ""))

    @action(detail=True, methods=["get"], url_path="stream-download", permission_classes=[AllowAny], authentication_classes=[])
    def stream_download(self, request, pk=None):
        """Native browser streaming download authenticated via 15-min HMAC signed token."""
        qp = request.query_params
        if not str(pk).isdigit() or not _verify_download_token(str(qp.get("token") or ""), int(pk)):
            return Response({"success": False, "message": "رابط التنزيل منتهي الصلاحية أو غير صالح."}, status=status.HTTP_403_FORBIDDEN)
        job = DirectPrintJob.objects.filter(pk=int(pk), is_deleted=False).first()
        if not job:
            return Response({"success": False, "message": "مهمة الطباعة غير موجودة."}, status=status.HTTP_404_NOT_FOUND)
        return self._serve_job_download(job, str(qp.get("kind") or "archive"), str(qp.get("site_key") or ""), str(qp.get("envelope_id") or ""))
