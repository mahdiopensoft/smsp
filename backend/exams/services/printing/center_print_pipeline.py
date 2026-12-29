"""
Pipelined High-Volume Center & Envelope Direct Print Coordinator (XObject VDP + Celery + ZIP).
Persists per-envelope progress in `DirectPrintJobItem` (zero giant JSON rewrites),
writes every envelope PDF directly to disk (zero in-RAM OOM), packages hierarchical
ZIP archives (`zip_by_envelope` / `zip_by_center`), and keeps envelopes in `PRINTING`
until explicit operator confirmation.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import io
import json
import logging
import time
from pathlib import Path
from typing import Any, Mapping, Optional

from django.conf import settings
from django.db import close_old_connections, connection
from django.utils import timezone
import pypdf

from exams.models.DirectPrintJob import DirectPrintJob
from exams.models.DirectPrintJobItem import DirectPrintJobItem
from exams.models.ExamPrintEnvelope import ExamPrintEnvelope
from exams.models.StudentExamRegistration import StudentExamRegistration
from exams.services.envelope_vector_pdf import _read_cache, _rewrite_local_asset_urls, _write_cache, render_html_to_vector_pdf
from exams.services.printing.envelope_report_and_cover_html import (
    build_envelope_cover_sheet_html,
    build_envelope_report_sheet_html,
    get_official_envelope_cover_css,
)
from exams.services.printing.job_item_state import (
    DONE_ITEM_STATUSES as _DONE_ITEM_STATUSES,
    confirm_job_envelopes_printed,
    ensure_job_items as _ensure_job_items,
    sync_job_counters as _sync_job_counters,
)
from exams.services.printing.pdf_xobject_overlay import render_vdp_from_request_data
from exams.services.printing.print_packaging_service import build_job_zip_archive, write_envelope_artifact
from exams.services.printing.printer_transports import PrinterTransportError, dispatch_pdf_to_printer
from exams.services.qr_pattern_service import format_omr_qr_value

logger = logging.getLogger(__name__)
_PRINT_JOB_EXECUTOR = ThreadPoolExecutor(max_workers=2, thread_name_prefix="direct-print-job")
__all__ = ["confirm_job_envelopes_printed", "enqueue_direct_print_job", "save_job_template_bundle", "_run_job_sync", "_build_envelope_roster"]


def _jobs_storage_dir() -> Path:
    target = Path(settings.MEDIA_ROOT) / "direct_print_jobs"
    target.mkdir(parents=True, exist_ok=True)
    return target


def save_job_template_bundle(reference_code: str, bundle: Mapping[str, Any]) -> Path:
    path = _jobs_storage_dir() / f"bundle_{reference_code}.json"
    path.write_text(json.dumps(dict(bundle), ensure_ascii=False), encoding="utf-8")
    return path


def _load_job_template_bundle(reference_code: str) -> dict[str, Any]:
    path = _jobs_storage_dir() / f"bundle_{reference_code}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def _paper_dimensions_mm(document_track: str, paper_layout: str) -> tuple[float, float, str]:
    if document_track == "envelope_covers":
        return 420.0, 297.0, "A3"
    if document_track == "questions":
        return (210.0, 297.0, "A4") if paper_layout == "a4" else (420.0, 297.0, "A3")
    return (297.0, 210.0, "A4") if paper_layout == "full_a4" else (210.0, 148.5, "A5")


def _build_envelope_roster(env: ExamPrintEnvelope, exam) -> tuple[list[dict[str, Any]], str]:
    sheet_order = env.settings_profile.sheet_order if env.settings_profile else "ascending"
    order_field = "-envelope_serial" if sheet_order == "descending" else "envelope_serial"
    regs = (
        StudentExamRegistration.objects.filter(envelope=env, is_deleted=False)
        .select_related("student_profile", "examVersion", "exam_center")
        .order_by(order_field, "id")
    )
    center_name = (
        env.exam_center.name_ar if env.exam_center_id and env.exam_center
        else (env.organization.name_ar if env.organization_id and env.organization else "—")
    )
    center_code = (
        env.exam_center.code if env.exam_center_id and env.exam_center and env.exam_center.code
        else (str(env.organization_id) if env.organization_id else "")
    )
    gov_name = env.governorate.name_ar if env.governorate_id and env.governorate else "—"
    dir_name = env.directorate.name_ar if env.directorate_id and env.directorate else "—"
    exam_code_base = exam.uniqueCode or str(exam.id)
    qr_pattern = env.settings_profile.omr_qr_pattern if env.settings_profile else None
    subject_code = exam.subject_id or exam.school_subject_id or exam.id

    roster: list[dict[str, Any]] = []
    for r in regs:
        p = r.student_profile
        v_code = r.examVersion.versionCode if r.examVersion else "A"
        m_seq = getattr(r.examVersion, "sequence_order", 1) if r.examVersion else 1
        seat = str(r.seatNumber or "").strip()
        secret = str(r.secretNumber or "").strip()
        r_center_name = (r.exam_center.name_ar if r.exam_center_id and r.exam_center else None) or center_name
        r_center_code = (r.exam_center.code if r.exam_center_id and r.exam_center and r.exam_center.code else None) or center_code
        photo_url = p.student_image.url if p and getattr(p, "student_image", None) else ""
        qr_val = format_omr_qr_value(
            qr_pattern, exam_id=exam.id, exam_code=exam_code_base, subject_code=subject_code,
            model_code=v_code, model_sequence=m_seq, seat_number=seat, secret_number=secret,
        )
        roster.append({
            "version_id": str(r.examVersion_id or ""), "student_name": p.name_ar if p else "-",
            "seat_number": seat, "secret_number": secret or v_code, "envelope_no": str(env.envelope_number),
            "center_name": r_center_name, "center_code": r_center_code, "governorate_name": gov_name,
            "directorate_name": dir_name, "watermark": seat or v_code, "student_photo": photo_url,
            "qr_value": qr_val, "barcode_value": f"EXAM_{exam.id}_VER_{v_code}_SEAT_{seat}",
        })
    return roster, sheet_order


def _render_single_envelope_pdf(env: ExamPrintEnvelope, exam, job: DirectPrintJob, bundle: Mapping[str, Any]) -> tuple[bytes, int]:
    width_mm, height_mm, _ = _paper_dimensions_mm(job.document_track, job.paper_layout)
    if job.document_track == "envelope_covers":
        cover_html = build_envelope_cover_sheet_html(env, exam=exam)
        cover_css = get_official_envelope_cover_css() + "\n" + str(bundle.get("extra_css") or "")
        pdf_b = render_html_to_vector_pdf(
            body_html=cover_html, extra_css=cover_css,
            title=f"غلاف_{env.envelope_code}", width_mm=width_mm, height_mm=height_mm, use_cache=False,
        )
        return pdf_b, 1

    templates = bundle.get("templates") or {}
    slot_boxes = bundle.get("slot_boxes") or {}
    if not templates or not slot_boxes:
        raise ValueError("قوالب النماذج الأساسية غير متوفرة لتوليد أوراق المظروف.")
    roster, sheet_order = _build_envelope_roster(env, exam)
    if not roster:
        raise ValueError(f"لا يوجد طلاب مسكّنون داخل المظروف ({env.envelope_code}).")

    start_html, end_html = "", ""
    if job.report_placement == "start":
        start_html = build_envelope_report_sheet_html(
            env, exam=exam, document_track=job.document_track, paper_layout=job.paper_layout,
            sheet_order=sheet_order, position_label="بداية",
        )
    elif job.report_placement == "end":
        end_html = build_envelope_report_sheet_html(
            env, exam=exam, document_track=job.document_track, paper_layout=job.paper_layout,
            sheet_order=sheet_order, position_label="نهاية",
        )

    pdf_b = render_vdp_from_request_data(
        templates=templates, slot_boxes=slot_boxes, roster=roster, extra_css=str(bundle.get("extra_css") or ""),
        report_start_html=start_html, report_end_html=end_html, title=f"{job.reference_code}_{env.envelope_code}",
        width_mm=float(bundle.get("width_mm") or width_mm), height_mm=float(bundle.get("height_mm") or height_mm),
        rewrite_fn=_rewrite_local_asset_urls, html_pdf_fn=render_html_to_vector_pdf,
        cache_reader=_read_cache, cache_writer=_write_cache,
    )
    reader = pypdf.PdfReader(io.BytesIO(pdf_b))
    if len(reader.pages) < len(roster):
        raise RuntimeError(f"تلف في عدد صفحات المظروف {env.envelope_code}: الناتج {len(reader.pages)} أقل من عدد الطلاب {len(roster)}.")
    return pdf_b, len(roster)


def _mark_envelope_in_printing(env: ExamPrintEnvelope, user) -> None:
    if env.status not in (ExamPrintEnvelope.Status.PRINTED, ExamPrintEnvelope.Status.VERIFIED_SEALED, ExamPrintEnvelope.Status.DISPATCHED):
        env.status = ExamPrintEnvelope.Status.PRINTING
    env.print_count = (env.print_count or 0) + 1
    env.printed_at = timezone.now()
    if user:
        env.printed_by = user
    env.save(update_fields=["status", "print_count", "printed_at", "printed_by"])


_STOPPED_STATUSES = (DirectPrintJob.Status.CANCELLED, DirectPrintJob.Status.PAUSED_CHECKPOINT)
_JOB_COUNTER_FIELDS = [
    "total_centers", "completed_centers", "completed_envelopes",
    "confirmed_envelopes", "failed_envelopes", "processed_sheets",
    "elapsed_ms", "error_code", "error_message",
]


def _get_live_job_status(job_id: int) -> Optional[str]:
    return DirectPrintJob.objects.filter(pk=job_id).values_list("status", flat=True).first()


def _run_job_sync(job_id: int, target_envelope_id: Optional[int] = None, target_site_key: Optional[str] = None) -> None:
    if not connection.in_atomic_block:
        close_old_connections()
    t_tick = time.monotonic()
    try:
        job = DirectPrintJob.objects.select_related(
            "exam", "exam__subject", "exam__school_subject", "exam__class_subject__school_subject",
            "exam__class_track", "exam__year", "printer", "requested_by",
        ).get(pk=job_id)
        if job.status in _STOPPED_STATUSES:
            return

        bundle = _load_job_template_bundle(job.reference_code)
        _, _, paper_label = _paper_dimensions_mm(job.document_track, job.paper_layout)

        job.status = (
            DirectPrintJob.Status.SPOOLING
            if job.execution_mode == DirectPrintJob.ExecutionMode.DIRECT_PRINTER
            else DirectPrintJob.Status.RENDERING
        )
        if not job.started_at:
            job.started_at = timezone.now()
        job.error_code = ""
        job.error_message = ""
        job.save(update_fields=["status", "started_at", "error_code", "error_message"])

        env_map = {
            e.id: e
            for e in ExamPrintEnvelope.objects.select_related(
                "exam_center", "governorate", "directorate", "organization", "settings_profile"
            ).filter(id__in=job.envelope_ids, is_deleted=False)
        }
        items = _ensure_job_items(job, env_map)
        targeted_mode = target_envelope_id is not None or bool(target_site_key)

        for idx, item in enumerate(items):
            live_status = _get_live_job_status(job_id)
            if live_status is None:
                logger.info("DirectPrintJob %s was superseded and purged; stopping cleanly.", job_id)
                return
            if live_status in _STOPPED_STATUSES:
                DirectPrintJob.objects.filter(pk=job.id).update(current_envelope_code="")
                return
            if target_envelope_id is not None and int(item.envelope_id) != int(target_envelope_id):
                continue
            if target_site_key and item.site_key != target_site_key:
                continue
            if not targeted_mode and item.status in _DONE_ITEM_STATUSES:
                continue

            env = env_map.get(int(item.envelope_id))
            if not env:
                item.status = DirectPrintJobItem.Status.FAILED
                item.error_message = "المظروف غير موجود."
                item.save(update_fields=["status", "error_message"])
                continue

            t_env = time.monotonic()
            item.status = DirectPrintJobItem.Status.PROCESSING
            item.error_code = ""
            item.error_message = ""
            item.save(update_fields=["status", "error_code", "error_message"])
            job.current_envelope_code = env.envelope_code
            job.save(update_fields=["current_envelope_code"])

            try:
                pdf_bytes, sheets_cnt = _render_single_envelope_pdf(env, job.exam, job, bundle)
                if job.execution_mode == DirectPrintJob.ExecutionMode.DIRECT_PRINTER:
                    if not job.printer:
                        raise PrinterTransportError("NO_PRINTER", "لم يتم تحديد طابعة للإرسال المباشر.")
                    dispatch_pdf_to_printer(
                        job.printer, pdf_bytes,
                        job_name=f"{job.reference_code}_{env.envelope_code}", paper_size=paper_label,
                    )
                    item.status = DirectPrintJobItem.Status.SENT_TO_PRINTER
                else:
                    rel_path, sha_hex = write_envelope_artifact(job.reference_code, env.envelope_code, pdf_bytes)
                    item.artifact_rel_path = rel_path
                    item.sha256_hex = sha_hex
                    item.status = DirectPrintJobItem.Status.PDF_READY

                _mark_envelope_in_printing(env, job.requested_by)
                item.sheets = sheets_cnt
                item.size_bytes = len(pdf_bytes)
                item.elapsed_ms = int((time.monotonic() - t_env) * 1000)
                item.save(update_fields=["status", "sheets", "size_bytes", "elapsed_ms", "artifact_rel_path", "sha256_hex"])
            except PrinterTransportError as pt_exc:
                item.status = DirectPrintJobItem.Status.FAILED
                item.error_code = pt_exc.code
                item.error_message = pt_exc.message
                item.save(update_fields=["status", "error_code", "error_message"])
                job.error_code, job.error_message = pt_exc.code, pt_exc.message
            except Exception as exc:
                logger.exception("DirectPrintJob %s failed on envelope %s", job.reference_code, env.envelope_code)
                item.status = DirectPrintJobItem.Status.FAILED
                item.error_code = "RENDER_ERROR"
                item.error_message = str(exc)
                item.save(update_fields=["status", "error_code", "error_message"])
                job.error_code, job.error_message = "RENDER_ERROR", str(exc)

            delta_ms = int((time.monotonic() - t_tick) * 1000)
            t_tick = time.monotonic()
            _sync_job_counters(job, elapsed_delta_ms=delta_ms)
            # Save counters only so an external pause/cancel click is NEVER overwritten by stale in-memory status
            job.save(update_fields=_JOB_COUNTER_FIELDS)

            live_after = _get_live_job_status(job_id)
            if live_after is None or live_after in _STOPPED_STATUSES:
                DirectPrintJob.objects.filter(pk=job.id).update(current_envelope_code="")
                return

            has_more_pending = any(x.status == DirectPrintJobItem.Status.PENDING for x in items[idx + 1 :])
            if (
                job.execution_mode == DirectPrintJob.ExecutionMode.DIRECT_PRINTER
                and job.pause_policy == DirectPrintJob.PausePolicy.EACH_ENVELOPE
                and item.status == DirectPrintJobItem.Status.SENT_TO_PRINTER
                and has_more_pending
                and not targeted_mode
            ):
                job.status = DirectPrintJob.Status.PAUSED_CHECKPOINT
                job.current_envelope_code = ""
                job.save(update_fields=["status", "current_envelope_code"])
                return

        live_before_finish = _get_live_job_status(job_id)
        if live_before_finish is None or live_before_finish in _STOPPED_STATUSES:
            DirectPrintJob.objects.filter(pk=job.id).update(current_envelope_code="")
            return

        _sync_job_counters(job)
        if job.execution_mode == DirectPrintJob.ExecutionMode.MASTER_PDF and job.completed_envelopes > 0:
            ready_items = list(
                DirectPrintJobItem.objects.filter(job=job, is_deleted=False, status__in=_DONE_ITEM_STATUSES)
                .exclude(artifact_rel_path="")
                .order_by("sequence", "id")
            )
            if ready_items:
                rel_zip, official_name, size_b = build_job_zip_archive(job, ready_items)
                job.artifact_rel_path = rel_zip
                job.artifact_filename = official_name
                job.artifact_size_bytes = size_b

        job.current_envelope_code = ""
        job.finished_at = timezone.now()
        if job.failed_envelopes > 0 and job.completed_envelopes == 0:
            job.status = DirectPrintJob.Status.FAILED
        elif job.failed_envelopes > 0:
            job.status = DirectPrintJob.Status.PARTIALLY_FAILED
        else:
            job.status = DirectPrintJob.Status.AWAITING_CONFIRMATION
        job.save()
    except DirectPrintJob.DoesNotExist:
        logger.info("DirectPrintJob %s no longer exists (superseded/purged); exiting cleanly.", job_id)
        return
    except Exception as fatal_exc:
        logger.exception("Fatal error in DirectPrintJob %s", job_id)
        DirectPrintJob.objects.filter(pk=job_id).update(
            status=DirectPrintJob.Status.FAILED, error_code="FATAL_PIPELINE_ERROR",
            error_message=str(fatal_exc), finished_at=timezone.now(),
        )
    finally:
        if not connection.in_atomic_block:
            close_old_connections()


def enqueue_direct_print_job(
    job_id: int,
    *,
    target_envelope_id: Optional[int] = None,
    target_site_key: Optional[str] = None,
    run_sync: bool = False,
) -> str:
    """Dispatch `job_id` to dedicated Celery `printing` queue (survives F5 & server restart)."""
    if run_sync:
        _run_job_sync(job_id, target_envelope_id=target_envelope_id, target_site_key=target_site_key)
        return "sync"
    try:
        from config.celery import PRINTING_QUEUE_NAME
        from exams.tasks import run_direct_print_job_task

        res = run_direct_print_job_task.apply_async(
            args=[job_id, target_envelope_id, target_site_key],
            queue=PRINTING_QUEUE_NAME,
            retry=False,
        )
        DirectPrintJob.objects.filter(pk=job_id).update(celery_task_id=str(res.id or ""))
        return str(res.id or "celery")
    except Exception as exc:
        if not getattr(settings, "DIRECT_PRINT_ALLOW_THREAD_FALLBACK", True):
            raise
        logger.warning("Celery broker unavailable (%s); falling back to background thread for job %s.", exc, job_id)
        _PRINT_JOB_EXECUTOR.submit(_run_job_sync, job_id, target_envelope_id, target_site_key)
        return "local_thread"
