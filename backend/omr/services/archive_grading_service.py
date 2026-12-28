"""Archive-backed OMR grading executor (grades closed/scanned envelopes directly from disk)."""

from __future__ import annotations

import hashlib
import logging
import os
import tempfile
from typing import Any

from django.utils import timezone

from exams.models.Exam import Exam
from exams.models.ExamPrintEnvelope import ExamPrintEnvelope
from omr.models.OMRProcessingJob import OMRProcessingJob
from omr.services.archive_export_service import resolve_stored_file_path
from omr.services.archive_grading_queries import GRADING_ALLOWED_STATUSES
from omr.services.batch.progress import BatchProgressTracker
from submissions.models.Submission import Submission
from submissions.models.SubmissionBatch import SubmissionBatch

logger = logging.getLogger("omr.archive_grading")


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def grade_archived_envelopes(
    *,
    exam: Exam,
    envelope_ids: list[int],
    user=None,
    progress_token: str | None = None,
    force_regrade: bool = False,
    dpi: int = 220,
) -> tuple[int, dict[str, Any]]:
    """Grade archived sheets inside closed (`scanned`) envelopes directly from disk archive."""
    from omr.api import _process_and_grade_image_file

    clean_ids = sorted({int(x) for x in (envelope_ids or []) if str(x).isdigit()})
    if not clean_ids:
        return 400, {"success": False, "code": "NO_ENVELOPES", "message": "حدد مظروفاً واحداً على الأقل للتصحيح."}

    envelopes = list(
        ExamPrintEnvelope.objects.filter(exam=exam, id__in=clean_ids, is_deleted=False)
        .select_related("exam_center")
        .order_by("id")
    )
    if len(envelopes) != len(clean_ids):
        return 404, {"success": False, "code": "ENVELOPE_NOT_FOUND", "message": "بعض المظاريف المحددة غير موجودة أو لا تخص هذا الاختبار."}

    not_closed = [e.envelope_code for e in envelopes if e.status not in GRADING_ALLOWED_STATUSES]
    if not_closed:
        return 403, {
            "success": False,
            "code": "ENVELOPE_NOT_SCANNED",
            "message": f"ممنوع التصحيح: المظاريف التالية لم يُغلق سحبها بعد من مركز الأرشفة: {', '.join(not_closed)}",
        }

    already_graded = [e.envelope_code for e in envelopes if e.status == ExamPrintEnvelope.Status.GRADED]
    if already_graded and not force_regrade:
        return 409, {
            "success": False,
            "code": "ALREADY_GRADED",
            "message": f"المظاريف التالية تم تصحيحها مسبقاً: {', '.join(already_graded)}. فعّل خيار إعادة التصحيح الصريح إذا لزم.",
        }

    target_statuses = [Submission.Status.ARCHIVED, Submission.Status.FAILED]
    if force_regrade:
        target_statuses.extend([Submission.Status.COMPLETED, Submission.Status.NEEDS_REVIEW])

    submissions = list(
        Submission.objects.filter(exam=exam, envelope_id__in=clean_ids, status__in=target_statuses, is_deleted=False)
        .select_related("envelope", "exam_version", "registration")
        .order_by("envelope_id", "id")
    )
    if not submissions:
        return 400, {"success": False, "code": "NO_ARCHIVED_SHEETS", "message": "لا توجد أوراق مؤرشفة بانتظار التصحيح داخل المظاريف المحددة."}

    authed = user if (user and getattr(user, "is_authenticated", False)) else None
    batch = SubmissionBatch.objects.create(
        name=f"تصحيح من الأرشيف — {exam.title} ({len(envelopes)} مظروف)",
        exam=exam,
        envelope=envelopes[0] if len(envelopes) == 1 else None,
        uploaded_by=authed,
        total_papers=len(submissions),
        intake_mode=SubmissionBatch.IntakeMode.BY_ENVELOPE,
        stage=SubmissionBatch.Stage.QUEUED_FOR_GRADING,
        status=SubmissionBatch.Status.PROCESSING,
    )

    tracker = BatchProgressTracker(progress_token, user_id=getattr(authed, "id", None))
    tracker.extraction_finished(source_total_pages=len(submissions), rejected_files=0, batch_id=batch.id)

    for env in envelopes:
        env.status = ExamPrintEnvelope.Status.GRADING
        env.save(update_fields=["status"])

    completed_cnt = 0
    review_cnt = 0
    failed_cnt = 0
    errors: list[dict[str, Any]] = []
    tpl_cache: dict[str, Any] = {}

    env_totals: dict[int, int] = {}
    for sub in submissions:
        env_totals[sub.envelope_id] = env_totals.get(sub.envelope_id, 0) + 1
    env_progress: list[dict[str, Any]] = [
        {
            "envelope_id": e.id,
            "envelope_code": e.envelope_code,
            "done": 0,
            "total": env_totals.get(e.id, 0),
            "status": "pending",
        }
        for e in envelopes
    ]
    env_prog_map = {item["envelope_id"]: item for item in env_progress}
    env_order_map = {e.id: idx + 1 for idx, e in enumerate(envelopes)}
    tracker.set_extra(
        total_envelopes=len(envelopes),
        current_envelope_index=0,
        current_envelope_code="",
        current_seat="",
        envelopes_progress=list(env_progress),
    )

    for idx, sub in enumerate(submissions, start=1):
        saved_meta = {
            "archive_path": sub.archive_path,
            "envelope_id": sub.envelope_id,
            "source_filename": sub.source_filename,
            "source_page_number": sub.source_page_number,
            "file_sha256": sub.file_sha256,
        }
        disk_path = resolve_stored_file_path(sub.archive_path or str(sub.original_image or ""))
        cur_env_item = env_prog_map.get(sub.envelope_id)
        for item in env_progress:
            if item["envelope_id"] == sub.envelope_id:
                item["status"] = "running"
            elif item["done"] >= item["total"] and item["total"] > 0:
                item["status"] = "done"
        seat_num = getattr(sub.registration, "seatNumber", "") if sub.registration else ""
        tracker.set_extra(
            current_envelope_index=env_order_map.get(sub.envelope_id, 0),
            current_envelope_code=cur_env_item["envelope_code"] if cur_env_item else "",
            current_seat=str(seat_num or ""),
            envelopes_progress=[dict(x) for x in env_progress],
        )
        tracker.begin_sheet(source_index=idx, filename=sub.source_filename or f"sheet_{sub.id}.jpg")

        if disk_path is None:
            sub.status = Submission.Status.FAILED
            sub.error_message = "ملف الصورة غير موجود على السيرفر في مسار الأرشيف."
            sub.save(update_fields=["status", "error_message"])
            failed_cnt += 1
            errors.append({"submission_id": sub.id, "envelope_id": sub.envelope_id, "message": sub.error_message})
            if cur_env_item is not None:
                cur_env_item["done"] += 1
                if cur_env_item["done"] >= cur_env_item["total"]:
                    cur_env_item["status"] = "done"
                tracker.set_extra(envelopes_progress=[dict(x) for x in env_progress])
            tracker.finish_sheet("failed")
            continue

        raw_bytes = disk_path.read_bytes()
        actual_sha = _sha256_bytes(raw_bytes)
        if sub.file_sha256 and actual_sha != sub.file_sha256:
            sub.status = Submission.Status.FAILED
            sub.error_message = "فشل التحقق من بصمة الملف (SHA-256) — الصورة تغيّرت بعد الأرشفة."
            sub.save(update_fields=["status", "error_message"])
            failed_cnt += 1
            errors.append({"submission_id": sub.id, "envelope_id": sub.envelope_id, "message": sub.error_message})
            if cur_env_item is not None:
                cur_env_item["done"] += 1
                if cur_env_item["done"] >= cur_env_item["total"]:
                    cur_env_item["status"] = "done"
                tracker.set_extra(envelopes_progress=[dict(x) for x in env_progress])
            tracker.finish_sheet("failed")
            continue

        fp = OMRProcessingJob.calculate_fingerprint(actual_sha, str(sub.exam_version_id or "auto"))
        job = OMRProcessingJob.objects.create(
            batch=batch, submission=sub, source_file_hash=actual_sha,
            processing_fingerprint=fp, status=OMRProcessingJob.Status.PROCESSING, started_at=timezone.now(),
        )

        tmp_path = ""
        try:
            with tempfile.NamedTemporaryFile(delete=False, suffix=disk_path.suffix or ".jpg") as tf:
                tf.write(raw_bytes)
                tmp_path = tf.name
            res = _process_and_grade_image_file(
                tmp_path,
                original_filename=sub.source_filename or disk_path.name,
                template_id="AUTO", dpi=dpi, exam_obj=exam, target_version=sub.exam_version,
                batch_obj=batch, page_number=idx, request_user=authed,
                render_annotated=False, store_annotated_on_disk=False,
                stage_callback=tracker.stage_callback, envelope_template_cache=tpl_cache,
            )
            Submission.objects.filter(pk=sub.id).update(**saved_meta)
            sub.refresh_from_db(fields=["status", "total_score"])
            if sub.status == Submission.Status.COMPLETED:
                completed_cnt += 1; tracker.finish_sheet("completed")
            elif sub.status == Submission.Status.NEEDS_REVIEW:
                review_cnt += 1; tracker.finish_sheet("needs_review")
            else:
                failed_cnt += 1
                errors.append({"submission_id": sub.id, "envelope_id": sub.envelope_id, "message": res.get("error_message") or "فشل التصحيح."})
                tracker.finish_sheet("failed")
            job.status = OMRProcessingJob.Status.COMPLETED if sub.status != Submission.Status.FAILED else OMRProcessingJob.Status.FAILED
            job.result_summary = {"status": sub.status, "score": float(sub.total_score) if sub.total_score is not None else None}
            job.completed_at = timezone.now()
            job.save(update_fields=["status", "result_summary", "completed_at"])
        except Exception as exc:
            logger.exception("Archive grading failed for submission %s", sub.id)
            sub.status = Submission.Status.FAILED; sub.error_message = str(exc)[:500]
            sub.save(update_fields=["status", "error_message"])
            job.status = OMRProcessingJob.Status.FAILED; job.error_details = str(exc)[:1000]
            job.completed_at = timezone.now()
            job.save(update_fields=["status", "error_details", "completed_at"])
            failed_cnt += 1
            errors.append({"submission_id": sub.id, "envelope_id": sub.envelope_id, "message": str(exc)})
            tracker.finish_sheet("failed")
        finally:
            if cur_env_item is not None:
                cur_env_item["done"] += 1
                if cur_env_item["done"] >= cur_env_item["total"]:
                    cur_env_item["status"] = "done"
                tracker.set_extra(envelopes_progress=[dict(x) for x in env_progress])
            if tmp_path and os.path.exists(tmp_path):
                os.unlink(tmp_path)

    for env in envelopes:
        rem = Submission.objects.filter(envelope=env, is_deleted=False, status__in=[Submission.Status.ARCHIVED, Submission.Status.FAILED]).count()
        env.status = ExamPrintEnvelope.Status.GRADED if rem == 0 else ExamPrintEnvelope.Status.GRADING
        env.save(update_fields=["status"])

    batch.processed_papers = completed_cnt + review_cnt
    batch.failed_papers = failed_cnt
    if failed_cnt == 0:
        batch.status = SubmissionBatch.Status.COMPLETED; batch.stage = SubmissionBatch.Stage.GRADED
    elif (completed_cnt + review_cnt) > 0:
        batch.status = SubmissionBatch.Status.PARTIALLY_COMPLETED
    else:
        batch.status = SubmissionBatch.Status.FAILED
    batch.save(update_fields=["processed_papers", "failed_papers", "status", "stage"])

    msg = f"تم تصحيح {completed_cnt + review_cnt} ورقة ({completed_cnt} مكتمل، {review_cnt} يحتاج مراجعة، {failed_cnt} فشل)."
    tracker.finish(status=batch.status, batch_id=batch.id, message=msg)
    http_code = 200 if failed_cnt == 0 else (207 if (completed_cnt + review_cnt) > 0 else 500)
    return http_code, {
        "success": failed_cnt == 0, "batch_id": batch.id, "batch_status": batch.status, "message": msg,
        "summary": {"total": len(submissions), "completed": completed_cnt, "needs_review": review_cnt, "failed": failed_cnt},
        "errors": errors[:50],
    }
