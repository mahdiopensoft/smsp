"""Dedicated API ViewSet for OMR Scan-Only Ingestion, Archive Tree & Quarantine."""

from __future__ import annotations

import mimetypes

from django.db.models import Q
from django.http import FileResponse, HttpResponse
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from exams.models.Exam import Exam
from exams.models.ExamPrintEnvelope import ExamPrintEnvelope
from omr.models.OMRQuarantineItem import OMRQuarantineItem
from omr.services.archive_disk_tree import (
    build_blueprint_disk_tree,
    inspect_disk_children,
    inspect_disk_tree,
)
from omr.services.archive_node_stats import compute_archive_node_stats
from omr.services.archive_export_service import (
    build_archive_tree,
    build_archive_zip_bytes,
    list_envelope_archived_files,
    quarantine_assign_policy,
    resolve_quarantine_item,
    resolve_stored_file_path,
)
from omr.services.archive_grading_queries import list_grading_scope_options
from omr.services.envelope_receipt_service import RECEIVED_ENVELOPE_STATUSES
from omr.services.scan_archive_service import close_envelope_scanning, ingest_scan_batch
from submissions.models.Submission import Submission


class ScanArchiveMVS(viewsets.ViewSet):
    """Manage scan-only archiving, folder tree browsing, ZIP export, and quarantine."""

    @action(detail=False, methods=["post"], url_path="upload")
    def upload(self, request):
        exam_id = (request.data or {}).get("exam_id")
        exam = Exam.objects.filter(pk=exam_id, is_deleted=False).first() if str(exam_id or "").isdigit() else None
        if not exam:
            return Response({"success": False, "message": "الاختبار غير موجود."}, status=status.HTTP_404_NOT_FOUND)

        files = list(request.FILES.getlist("files") or request.FILES.getlist("file") or [])
        if not files and request.FILES.get("image"):
            files = [request.FILES["image"]]

        env_id = (request.data or {}).get("envelope_id")
        env = ExamPrintEnvelope.objects.filter(pk=env_id, is_deleted=False).first() if str(env_id or "").isdigit() else None
        center_raw = (request.data or {}).get("center_id")
        center_id = int(center_raw) if str(center_raw or "").isdigit() else None
        dpi_raw = (request.data or {}).get("dpi")
        dpi = int(dpi_raw) if str(dpi_raw or "").isdigit() else 220
        dpi = max(120, min(dpi, 400))

        replace_existing = str((request.data or {}).get("replace_existing") or "").strip().lower() in ("1", "true", "yes")
        skip_duplicates = str((request.data or {}).get("skip_duplicates") or "").strip().lower() in ("1", "true", "yes")
        async_mode = str((request.data or {}).get("async_mode") or "").strip().lower() in ("1", "true", "yes")
        progress_token = str((request.data or {}).get("progress_token") or "").strip()
        if async_mode and progress_token:
            from omr.services.scan_async_service import start_async_scan_batch
            http_code, payload = start_async_scan_batch(
                exam=exam, uploaded_files=files, progress_token=progress_token,
                intake_mode=str((request.data or {}).get("intake_mode") or "auto_qr_sort"),
                envelope=env, center_id=center_id, dpi=dpi, user=request.user,
                replace_existing=replace_existing, skip_duplicates=skip_duplicates,
            )
            return Response(payload, status=http_code)

        http_code, payload = ingest_scan_batch(
            exam=exam,
            uploaded_files=files,
            intake_mode=str((request.data or {}).get("intake_mode") or "auto_qr_sort"),
            envelope=env,
            center_id=center_id,
            dpi=dpi,
            user=request.user,
            replace_existing=replace_existing,
            skip_duplicates=skip_duplicates,
        )
        return Response(payload, status=http_code)

    @action(detail=False, methods=["post"], url_path="init-upload")
    def init_upload(self, request):
        from omr.services.scan_chunked_upload import init_chunked_upload
        data = request.data or {}
        exam_id = data.get("exam_id")
        exam = Exam.objects.filter(pk=exam_id, is_deleted=False).first() if str(exam_id or "").isdigit() else None
        if not exam:
            return Response({"success": False, "message": "الاختبار غير موجود."}, status=status.HTTP_404_NOT_FOUND)
        env_id = data.get("envelope_id")
        env = ExamPrintEnvelope.objects.filter(pk=env_id, is_deleted=False).first() if str(env_id or "").isdigit() else None
        center_raw = data.get("center_id")
        dpi_raw = data.get("dpi")
        code, payload = init_chunked_upload(
            exam=exam, progress_token=str(data.get("progress_token") or "").strip(),
            total_files=int(data.get("total_files") or 0) if str(data.get("total_files") or "").isdigit() else 0,
            total_bytes=int(data.get("total_bytes") or 0) if str(data.get("total_bytes") or "").isdigit() else 0,
            intake_mode=str(data.get("intake_mode") or "auto_qr_sort"),
            envelope=env, center_id=int(center_raw) if str(center_raw or "").isdigit() else None,
            dpi=int(dpi_raw) if str(dpi_raw or "").isdigit() else 220,
            replace_existing=str(data.get("replace_existing") or "").lower() in ("1", "true", "yes"),
            skip_duplicates=str(data.get("skip_duplicates") or "").lower() in ("1", "true", "yes"),
            user=request.user,
        )
        return Response(payload, status=code)

    @action(detail=False, methods=["post"], url_path="upload-chunk")
    def upload_chunk(self, request):
        from omr.services.scan_chunked_upload import append_upload_chunk
        data = request.data or {}
        batch_id = data.get("batch_id")
        if not str(batch_id or "").isdigit():
            return Response({"success": False, "message": "معرّف الدفعة غير صالح."}, status=status.HTTP_400_BAD_REQUEST)
        files = list(request.FILES.getlist("files") or request.FILES.getlist("file") or [])
        start_raw = data.get("start_index")
        code, payload = append_upload_chunk(
            batch_id=int(batch_id), uploaded_files=files,
            start_index=int(start_raw) if str(start_raw or "").isdigit() else 0,
        )
        return Response(payload, status=code)

    @action(detail=False, methods=["post"], url_path="finalize-upload")
    def finalize_upload(self, request):
        from omr.services.scan_chunked_upload import finalize_chunked_upload
        batch_id = (request.data or {}).get("batch_id")
        if not str(batch_id or "").isdigit():
            return Response({"success": False, "message": "معرّف الدفعة غير صالح."}, status=status.HTTP_400_BAD_REQUEST)
        code, payload = finalize_chunked_upload(batch_id=int(batch_id), user=request.user)
        return Response(payload, status=code)

    @action(detail=False, methods=["post"], url_path="cancel-upload")
    def cancel_upload(self, request):
        from omr.services.scan_chunked_upload import cancel_chunked_upload
        batch_id = (request.data or {}).get("batch_id")
        if not str(batch_id or "").isdigit():
            return Response({"success": False, "message": "معرّف الدفعة غير صالح."}, status=status.HTTP_400_BAD_REQUEST)
        code, payload = cancel_chunked_upload(batch_id=int(batch_id))
        return Response(payload, status=code)

    @action(detail=False, methods=["post"], url_path="resume-batch")
    def resume_batch(self, request):
        from omr.services.scan_async_service import resume_scan_batch
        data = request.data or {}
        batch_id = data.get("batch_id")
        if not str(batch_id or "").isdigit():
            return Response({"success": False, "message": "معرّف الدفعة غير صالح."}, status=status.HTTP_400_BAD_REQUEST)
        raw_ids = data.get("envelope_ids")
        env_ids = [int(x) for x in raw_ids if str(x).isdigit()] if isinstance(raw_ids, list) else None
        http_code, payload = resume_scan_batch(
            batch_id=int(batch_id),
            decision=str(data.get("decision") or "").strip(),
            progress_token=str(data.get("progress_token") or "").strip(),
            envelope_ids=env_ids,
            user=request.user,
        )
        return Response(payload, status=http_code)

    @action(detail=False, methods=["get"], url_path="scope-options")
    def scope_options(self, request):
        return Response(
            list_grading_scope_options(
                governorate_id=request.query_params.get("governorate_id"),
                directorate_id=request.query_params.get("directorate_id"),
                center_id=request.query_params.get("center_id"),
                allowed_statuses=RECEIVED_ENVELOPE_STATUSES,
            )
        )

    @action(detail=False, methods=["get"], url_path="tree")
    def tree(self, request):
        exam_id = request.query_params.get("exam_id")
        exam = Exam.objects.filter(pk=exam_id, is_deleted=False).first() if str(exam_id or "").isdigit() else None
        if not exam:
            return Response({"success": False, "message": "يرجى تحديد اختبار صالح."}, status=status.HTTP_400_BAD_REQUEST)
        return Response(build_archive_tree(exam, center_id=request.query_params.get("center_id")))

    @action(detail=False, methods=["get"], url_path="disk-tree")
    def disk_tree(self, request):
        exam_id = request.query_params.get("exam_id")
        exam = Exam.objects.filter(pk=exam_id, is_deleted=False).first() if str(exam_id or "").isdigit() else None
        if not exam:
            return Response({"success": False, "message": "يرجى تحديد اختبار صالح."}, status=status.HTTP_400_BAD_REQUEST)
        mode = (request.query_params.get("mode") or "real").strip().lower()
        if mode == "blueprint":
            return Response(build_blueprint_disk_tree(exam))
        if (request.query_params.get("lazy") or "").strip() in ("1", "true"):
            parent_key = request.query_params.get("parent_key") or ""
            payload = inspect_disk_children(exam, parent_key=parent_key)
            return Response(payload, status=status.HTTP_200_OK if payload.get("success") else status.HTTP_400_BAD_REQUEST)
        return Response(inspect_disk_tree(exam))

    @action(detail=False, methods=["get"], url_path="node-stats")
    def node_stats(self, request):
        exam_id = request.query_params.get("exam_id")
        exam = Exam.objects.filter(pk=exam_id, is_deleted=False).first() if str(exam_id or "").isdigit() else None
        if not exam:
            return Response({"success": False, "message": "يرجى تحديد اختبار صالح."}, status=status.HTTP_400_BAD_REQUEST)
        level = (request.query_params.get("level") or "").strip().lower()
        raw_id = request.query_params.get("id")
        node_id = int(raw_id) if str(raw_id or "").isdigit() else 0
        payload = compute_archive_node_stats(exam, level=level, node_id=node_id)
        return Response(payload, status=status.HTTP_200_OK if payload.get("success") else status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=["get"], url_path="envelope-files")
    def envelope_files(self, request):
        env_id = request.query_params.get("envelope_id")
        env = ExamPrintEnvelope.objects.filter(pk=env_id, is_deleted=False).first() if str(env_id or "").isdigit() else None
        if not env:
            return Response({"success": False, "message": "المظروف غير موجود."}, status=status.HTTP_404_NOT_FOUND)
        return Response(list_envelope_archived_files(env))

    @action(detail=False, methods=["post"], url_path="close-envelope")
    def close_envelope(self, request):
        env_id = (request.data or {}).get("envelope_id")
        env = ExamPrintEnvelope.objects.filter(pk=env_id, is_deleted=False).first() if str(env_id or "").isdigit() else None
        if not env:
            return Response({"success": False, "message": "المظروف غير موجود."}, status=status.HTTP_404_NOT_FOUND)
        http_code, payload = close_envelope_scanning(
            env,
            notes=str((request.data or {}).get("notes") or ""),
            user=request.user,
        )
        return Response(payload, status=http_code)

    @action(detail=False, methods=["post"], url_path="close-center")
    def close_center(self, request):
        from omr.services.scan_center_close_service import close_center_scanning

        data = request.data or {}
        exam_id, center_id = data.get("exam_id"), data.get("center_id")
        exam = Exam.objects.filter(pk=exam_id, is_deleted=False).first() if str(exam_id or "").isdigit() else None
        if not exam or not str(center_id or "").isdigit():
            return Response({"success": False, "message": "يرجى تحديد الاختبار والمركز بشكل صالح."}, status=status.HTTP_400_BAD_REQUEST)
        http_code, payload = close_center_scanning(
            exam=exam, center_id=int(center_id), notes=str(data.get("notes") or ""), user=request.user
        )
        return Response(payload, status=http_code)

    @action(detail=False, methods=["get"], url_path="export-zip")
    def export_zip(self, request):
        env_id = request.query_params.get("envelope_id")
        env = ExamPrintEnvelope.objects.filter(pk=env_id, is_deleted=False).select_related("exam").first() if str(env_id or "").isdigit() else None
        if env:
            exam = env.exam
        else:
            exam_id = request.query_params.get("exam_id")
            exam = Exam.objects.filter(pk=exam_id, is_deleted=False).first() if str(exam_id or "").isdigit() else None
        if not exam:
            return Response({"success": False, "message": "يرجى تحديد الاختبار أو المظروف."}, status=status.HTTP_400_BAD_REQUEST)

        zip_name, zip_bytes = build_archive_zip_bytes(
            exam,
            envelope=env,
            center_id=request.query_params.get("center_id"),
        )
        resp = HttpResponse(zip_bytes, content_type="application/zip")
        resp["Content-Disposition"] = f'attachment; filename="{zip_name}"'
        return resp

    @action(detail=False, methods=["get"], url_path="quarantine")
    def quarantine(self, request):
        qs = (
            OMRQuarantineItem.objects.filter(is_deleted=False)
            .select_related("exam", "expected_envelope", "resolved_by")
            .order_by("-created_at", "-id")
        )
        exam_id = request.query_params.get("exam_id")
        if str(exam_id or "").isdigit():
            qs = qs.filter(exam_id=int(exam_id))
        st = (request.query_params.get("status") or "").strip()
        if st and st != "all":
            qs = qs.filter(status=st)
        reason = (request.query_params.get("reason") or "").strip()
        if reason and reason != "all":
            qs = qs.filter(reason=reason)
        search_q = (request.query_params.get("search") or "").strip()
        if search_q:
            qs = qs.filter(
                Q(source_filename__icontains=search_q)
                | Q(detected_seat__icontains=search_q)
                | Q(detected_qr__icontains=search_q)
                | Q(details__icontains=search_q)
                | Q(expected_envelope__envelope_code__icontains=search_q)
            )

        total_count = qs.count()
        page_size = max(1, min(100, int(request.query_params.get("page_size") or 10)))
        num_pages = max(1, (total_count + page_size - 1) // page_size)
        cur_page = min(max(1, int(request.query_params.get("page") or 1)), num_pages)
        offset = (cur_page - 1) * page_size

        items = []
        for q in qs[offset : offset + page_size]:
            can_assign, block_msg = quarantine_assign_policy(q.reason)
            det_qr = q.detected_qr
            det_seat = q.detected_seat
            dup_source = ""
            if q.reason == OMRQuarantineItem.Reason.DUPLICATE_FILE:
                d_txt = q.details or ""
                if "مؤرشف" in d_txt or "أرشفتها" in d_txt:
                    dup_source = "archived"
                    block_msg = "ملف صورة مكرر (SHA-256) لورقة سبق أرشفتها مسبقاً — يُسمح بالاستبعاد الموثّق فقط."
                elif "صندوق العزل" in d_txt or "عزلها" in d_txt:
                    dup_source = "quarantined"
                    block_msg = "ملف صورة مكرر (SHA-256) لورقة سبق عزلها في صندوق العزل — يُسمح بالاستبعاد الموثّق فقط."
                if (not det_qr or not det_seat) and dup_source == "archived" and q.file_sha256:
                    from submissions.models.Submission import Submission as _Sub
                    orig = _Sub.objects.filter(exam_id=q.exam_id, file_sha256=q.file_sha256, is_deleted=False).select_related("registration").first()
                    if orig:
                        layout = orig.layout_result or {}
                        det_qr = det_qr or str(layout.get("qr") or "").strip()
                        det_seat = det_seat or str(layout.get("seat_number") or (orig.registration.seatNumber if orig.registration else "") or "").strip()
            items.append(
                {
                    "id": q.id,
                    "exam_id": q.exam_id,
                    "exam_title": q.exam.title if q.exam else "",
                    "batch_id": q.batch_id,
                    "envelope_code": q.expected_envelope.envelope_code if q.expected_envelope else "",
                    "reason": q.reason,
                    "reason_label": q.get_reason_display(),
                    "status": q.status,
                    "status_label": q.get_status_display(),
                    "can_assign": can_assign,
                    "assign_block_reason": block_msg,
                    "duplicate_source": dup_source,
                    "detected_qr": det_qr,
                    "detected_seat": det_seat,
                    "source_filename": q.source_filename,
                    "source_page_number": q.source_page_number,
                    "sha256": q.file_sha256,
                    "details": q.details,
                    "resolution_notes": q.resolution_notes,
                    "created_at": q.created_at.isoformat() if q.created_at else None,
                }
            )
        return Response({
            "success": True,
            "count": total_count,
            "results": items,
            "pagination": {
                "count": total_count,
                "total": total_count,
                "num_pages": num_pages,
                "current_page": cur_page,
                "page_size": page_size,
            },
        })

    @action(detail=False, methods=["post"], url_path=r"quarantine/(?P<item_id>\d+)/resolve")
    def quarantine_resolve(self, request, item_id=None):
        item = OMRQuarantineItem.objects.filter(pk=item_id, is_deleted=False).select_related("exam", "expected_envelope").first()
        if not item:
            return Response({"success": False, "message": "السجل المعزول غير موجود."}, status=status.HTTP_404_NOT_FOUND)
        data = request.data or {}
        http_code, payload = resolve_quarantine_item(
            item=item,
            action=str(data.get("action") or "").strip(),
            seat_number=str(data.get("seat_number") or "").strip(),
            notes=str(data.get("notes") or "").strip(),
            user=request.user,
        )
        return Response(payload, status=http_code)

    @action(detail=False, methods=["get"], url_path="file-preview")
    def file_preview(self, request):
        kind = (request.query_params.get("kind") or "").strip()
        raw_id = request.query_params.get("id")
        if not str(raw_id or "").isdigit():
            return Response({"success": False, "message": "معرف غير صالح."}, status=status.HTTP_400_BAD_REQUEST)

        rel_path = ""
        if kind == "quarantine":
            obj = OMRQuarantineItem.objects.filter(pk=int(raw_id), is_deleted=False).first()
            rel_path = obj.stored_path if obj else ""
        elif kind == "archived":
            obj = Submission.objects.filter(pk=int(raw_id), is_deleted=False).first()
            rel_path = (obj.archive_path or str(obj.original_image or "")) if obj else ""
        else:
            return Response({"success": False, "message": "نوع الملف غير مدعوم."}, status=status.HTTP_400_BAD_REQUEST)

        disk_path = resolve_stored_file_path(rel_path)
        if disk_path is None:
            return Response({"success": False, "message": "الملف غير موجود على السيرفر."}, status=status.HTTP_404_NOT_FOUND)
        mime, _ = mimetypes.guess_type(str(disk_path))
        return FileResponse(open(disk_path, "rb"), content_type=mime or "application/octet-stream")
