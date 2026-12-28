"""
Pipelined High-Volume Center & Envelope Direct Print Coordinator (XObject VDP + LAN Spooling).
Keeps envelopes in `PRINTING` («قيد الطباعة») until explicit operator confirmation.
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
from django.db import close_old_connections, connection, transaction
from django.utils import timezone
import pypdf

from exams.models.DirectPrintJob import DirectPrintJob
from exams.models.ExamPrintEnvelope import ExamPrintEnvelope
from exams.models.StudentExamRegistration import StudentExamRegistration
from exams.services.envelope_packing_service import serialize_envelope
from exams.services.envelope_vector_pdf import _read_cache, _rewrite_local_asset_urls, _write_cache, render_html_to_vector_pdf
from exams.services.printing.envelope_report_and_cover_html import build_envelope_cover_sheet_html, build_envelope_report_sheet_html
from exams.services.printing.pdf_xobject_overlay import render_vdp_from_request_data
from exams.services.printing.printer_transports import PrinterTransportError, dispatch_pdf_to_printer
from exams.services.qr_pattern_service import format_omr_qr_value

logger = logging.getLogger(__name__)
_PRINT_JOB_EXECUTOR = ThreadPoolExecutor(max_workers=2, thread_name_prefix="direct-print-job")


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
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _paper_dimensions_mm(document_track: str, paper_layout: str) -> tuple[float, float, str]:
    if document_track == "envelope_covers":
        return 420.0, 297.0, "A3"
    if document_track == "questions":
        if paper_layout == "a4":
            return 210.0, 297.0, "A4"
        return 420.0, 297.0, "A3"
    if paper_layout == "full_a4":
        return 297.0, 210.0, "A4"
    return 210.0, 148.5, "A5"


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
    subject_code = exam.subject_id or exam.id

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


def _render_single_envelope_pdf(
    env: ExamPrintEnvelope,
    exam,
    job: DirectPrintJob,
    bundle: Mapping[str, Any],
) -> tuple[bytes, int]:
    width_mm, height_mm, _ = _paper_dimensions_mm(job.document_track, job.paper_layout)

    if job.document_track == "envelope_covers":
        cover_html = build_envelope_cover_sheet_html(env, exam=exam)
        pdf_b = render_html_to_vector_pdf(
            body_html=cover_html,
            extra_css=str(bundle.get("extra_css") or ""),
            title=f"غلاف_{env.envelope_code}",
            width_mm=width_mm,
            height_mm=height_mm,
            use_cache=False,
        )
        return pdf_b, 1

    templates = bundle.get("templates") or {}
    slot_boxes = bundle.get("slot_boxes") or {}
    extra_css = str(bundle.get("extra_css") or "")
    if not templates or not slot_boxes:
        raise ValueError("قوالب النماذج الأساسية غير متوفرة لتوليد أوراق المظروف.")

    roster, sheet_order = _build_envelope_roster(env, exam)
    if not roster:
        raise ValueError(f"لا يوجد طلاب مسكّنون داخل المظروف ({env.envelope_code}).")

    start_html = ""
    end_html = ""
    if job.report_placement == "start":
        start_html = build_envelope_report_sheet_html(
            env, exam=exam, document_track=job.document_track,
            paper_layout=job.paper_layout, sheet_order=sheet_order, position_label="بداية",
        )
    elif job.report_placement == "end":
        end_html = build_envelope_report_sheet_html(
            env, exam=exam, document_track=job.document_track,
            paper_layout=job.paper_layout, sheet_order=sheet_order, position_label="نهاية",
        )

    pdf_b = render_vdp_from_request_data(
        templates=templates, slot_boxes=slot_boxes, roster=roster, extra_css=extra_css,
        report_start_html=start_html, report_end_html=end_html, title=f"{job.reference_code}_{env.envelope_code}",
        width_mm=float(bundle.get("width_mm") or width_mm), height_mm=float(bundle.get("height_mm") or height_mm),
        rewrite_fn=_rewrite_local_asset_urls, html_pdf_fn=render_html_to_vector_pdf,
        cache_reader=_read_cache, cache_writer=_write_cache,
    )
    return pdf_b, len(roster)


def _mark_envelope_in_printing(env: ExamPrintEnvelope, user) -> None:
    """Keep envelope in `PRINTING` («قيد الطباعة») until explicit operator confirmation."""
    if env.status not in (ExamPrintEnvelope.Status.PRINTED, ExamPrintEnvelope.Status.VERIFIED_SEALED, ExamPrintEnvelope.Status.DISPATCHED):
        env.status = ExamPrintEnvelope.Status.PRINTING
    env.print_count = (env.print_count or 0) + 1
    env.printed_at = timezone.now()
    if user:
        env.printed_by = user
    env.save(update_fields=["status", "print_count", "printed_at", "printed_by"])


def _run_job_sync(job_id: int, target_envelope_id: Optional[int] = None) -> None:
    if not connection.in_atomic_block:
        close_old_connections()
    t_job_start = time.monotonic()
    try:
        job = DirectPrintJob.objects.select_related("exam", "exam__subject", "exam__school_subject", "exam__year", "printer", "requested_by").get(pk=job_id)
        if job.status == DirectPrintJob.Status.CANCELLED:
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

        progress_items = list(job.items_progress or [])
        progress_by_id = {int(it["envelope_id"]): it for it in progress_items if it.get("envelope_id")}
        env_map = {
            e.id: e
            for e in ExamPrintEnvelope.objects.select_related(
                "exam_center", "governorate", "directorate", "organization", "settings_profile"
            ).filter(id__in=job.envelope_ids, is_deleted=False)
        }

        master_writer = pypdf.PdfWriter() if job.execution_mode == DirectPrintJob.ExecutionMode.MASTER_PDF else None

        for idx, env_id in enumerate(job.envelope_ids):
            job.refresh_from_db(fields=["status"])
            if job.status == DirectPrintJob.Status.CANCELLED:
                return

            item = progress_by_id.get(int(env_id))
            if not item:
                continue
            if target_envelope_id is not None and int(env_id) != int(target_envelope_id):
                continue
            if target_envelope_id is None and item.get("status") in ("sent_to_printer", "pdf_ready", "confirmed"):
                continue

            env = env_map.get(int(env_id))
            if not env:
                item["status"] = "failed"
                item["error"] = "المظروف غير موجود."
                continue

            t_env = time.monotonic()
            item["status"] = "processing"
            job.current_envelope_code = env.envelope_code
            job.items_progress = progress_items
            job.save(update_fields=["current_envelope_code", "items_progress"])

            try:
                pdf_bytes, sheets_cnt = _render_single_envelope_pdf(env, job.exam, job, bundle)
                if job.execution_mode == DirectPrintJob.ExecutionMode.DIRECT_PRINTER:
                    if not job.printer:
                        raise PrinterTransportError("NO_PRINTER", "لم يتم تحديد طابعة للإرسال المباشر.")
                    dispatch_pdf_to_printer(
                        job.printer,
                        pdf_bytes,
                        job_name=f"{job.reference_code}_{env.envelope_code}",
                        paper_size=paper_label,
                    )
                    item["status"] = "sent_to_printer"
                else:
                    assert master_writer is not None
                    master_writer.append(io.BytesIO(pdf_bytes))
                    item["status"] = "pdf_ready"

                _mark_envelope_in_printing(env, job.requested_by)
                item["sheets"] = sheets_cnt
                item["bytes"] = len(pdf_bytes)
                item["elapsed_ms"] = int((time.monotonic() - t_env) * 1000)
                item["error"] = ""
            except PrinterTransportError as pt_exc:
                item["status"] = "failed"
                item["error_code"] = pt_exc.code
                item["error"] = pt_exc.message
                job.error_code = pt_exc.code
                job.error_message = pt_exc.message
            except Exception as exc:
                logger.exception("DirectPrintJob %s failed on envelope %s", job.reference_code, env.envelope_code)
                item["status"] = "failed"
                item["error_code"] = "RENDER_ERROR"
                item["error"] = str(exc)
                job.error_code = "RENDER_ERROR"
                job.error_message = str(exc)

            done_items = [x for x in progress_items if x.get("status") in ("sent_to_printer", "pdf_ready", "confirmed")]
            fail_items = [x for x in progress_items if x.get("status") == "failed"]
            job.completed_envelopes = len(done_items)
            job.failed_envelopes = len(fail_items)
            job.processed_sheets = sum(int(x.get("sheets") or 0) for x in done_items)
            job.items_progress = progress_items
            job.elapsed_ms = (job.elapsed_ms or 0) + int((time.monotonic() - t_job_start) * 1000)
            t_job_start = time.monotonic()

            has_more_pending = any(
                x.get("status") == "pending" for x in progress_items[idx + 1 :]
            )
            if (
                job.execution_mode == DirectPrintJob.ExecutionMode.DIRECT_PRINTER
                and job.pause_policy == DirectPrintJob.PausePolicy.EACH_ENVELOPE
                and item["status"] == "sent_to_printer"
                and has_more_pending
                and target_envelope_id is None
            ):
                job.status = DirectPrintJob.Status.PAUSED_CHECKPOINT
                job.save()
                return

            job.save()

        if master_writer is not None and job.completed_envelopes > 0:
            master_writer.compress_identical_objects()
            buf = io.BytesIO()
            master_writer.write(buf)
            final_pdf = buf.getvalue()
            rel_name = f"direct_print_jobs/{job.reference_code}.pdf"
            out_file = Path(settings.MEDIA_ROOT) / rel_name
            out_file.write_bytes(final_pdf)
            job.artifact_rel_path = rel_name
            job.artifact_size_bytes = len(final_pdf)

        job.current_envelope_code = ""
        job.finished_at = timezone.now()
        if job.failed_envelopes > 0 and job.completed_envelopes == 0:
            job.status = DirectPrintJob.Status.FAILED
        elif job.failed_envelopes > 0:
            job.status = DirectPrintJob.Status.PARTIALLY_FAILED
        else:
            job.status = DirectPrintJob.Status.AWAITING_CONFIRMATION
        job.save()
    except Exception as fatal_exc:
        logger.exception("Fatal error in DirectPrintJob %s", job_id)
        DirectPrintJob.objects.filter(pk=job_id).update(
            status=DirectPrintJob.Status.FAILED,
            error_code="FATAL_PIPELINE_ERROR",
            error_message=str(fatal_exc),
            finished_at=timezone.now(),
        )
    finally:
        if not connection.in_atomic_block:
            close_old_connections()


def enqueue_direct_print_job(job_id: int, *, target_envelope_id: Optional[int] = None, run_sync: bool = False) -> None:
    """Schedule `job_id` onto the background print worker pool (or run synchronously in tests)."""
    if run_sync:
        _run_job_sync(job_id, target_envelope_id=target_envelope_id)
        return
    _PRINT_JOB_EXECUTOR.submit(_run_job_sync, job_id, target_envelope_id)


def confirm_job_envelopes_printed(job: DirectPrintJob, user) -> dict[str, Any]:
    """
    Explicit operator confirmation («تأكيد خروج الأوراق سليمة»):
    transitions dispatched envelopes' track flag to True and updates envelope status
    to `PRINTED` only when all 3 tracks are complete.
    """
    ready_ids = [
        int(it["envelope_id"])
        for it in (job.items_progress or [])
        if it.get("status") in ("sent_to_printer", "pdf_ready", "confirmed") and it.get("envelope_id")
    ]
    if not ready_ids:
        raise ValueError("لا توجد مظاريف مرسلة جاهزة للتأكيد في هذه المهمة.")

    now = timezone.now()
    track = job.document_track
    updated_envelopes = []

    with transaction.atomic():
        envelopes = list(ExamPrintEnvelope.objects.select_for_update().filter(id__in=ready_ids, is_deleted=False))
        for env in envelopes:
            if track == DirectPrintJob.DocumentTrack.QUESTIONS:
                env.questions_printed = True
            elif track == DirectPrintJob.DocumentTrack.OMR_SHEETS:
                env.omr_printed = True
            elif track == DirectPrintJob.DocumentTrack.ENVELOPE_COVERS:
                env.label_printed = True

            all_done = env.questions_printed and env.omr_printed and env.label_printed
            if env.status not in (ExamPrintEnvelope.Status.VERIFIED_SEALED, ExamPrintEnvelope.Status.DISPATCHED):
                env.status = ExamPrintEnvelope.Status.PRINTED if all_done else ExamPrintEnvelope.Status.PRINTING
            env.printed_at = now
            if user and getattr(user, "is_authenticated", False):
                env.printed_by = user
            env.save()

            if track in (DirectPrintJob.DocumentTrack.QUESTIONS, DirectPrintJob.DocumentTrack.OMR_SHEETS):
                StudentExamRegistration.objects.filter(envelope=env, is_deleted=False).update(
                    is_printed=True,
                    printed_at=now,
                    print_batch=job.reference_code,
                )
            updated_envelopes.append(serialize_envelope(env))

        new_progress = []
        for it in (job.items_progress or []):
            copy_it = dict(it)
            if int(copy_it.get("envelope_id") or 0) in ready_ids and copy_it.get("status") in ("sent_to_printer", "pdf_ready"):
                copy_it["status"] = "confirmed"
            new_progress.append(copy_it)

        job.items_progress = new_progress
        job.confirmed_envelopes = len(envelopes)
        job.confirmed_at = now
        if job.failed_envelopes == 0:
            job.status = DirectPrintJob.Status.COMPLETED
        job.save(update_fields=["items_progress", "confirmed_envelopes", "confirmed_at", "status"])

    return {
        "confirmed_count": len(updated_envelopes),
        "envelopes": updated_envelopes,
    }
