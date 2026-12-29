"""
Database state helpers for `DirectPrintJob` & `DirectPrintJobItem`:
  - Backfilling `DirectPrintJobItem` rows for legacy/test jobs
  - Recomputing accurate center/envelope/sheet counters from indexed rows
  - Explicit operator confirmation (`confirm_job_envelopes_printed`)
"""
from __future__ import annotations

import logging
from pathlib import Path
import shutil
from typing import Any, Mapping, Optional

from django.conf import settings
from django.db import transaction
from django.db.models import Count, Q, Sum
from django.utils import timezone

from exams.models.DirectPrintJob import DirectPrintJob
from exams.models.DirectPrintJobItem import DirectPrintJobItem
from exams.models.ExamPrintEnvelope import ExamPrintEnvelope
from exams.models.StudentExamRegistration import StudentExamRegistration
from exams.services.envelope_packing_service import serialize_envelope

logger = logging.getLogger(__name__)

DONE_ITEM_STATUSES = (
    DirectPrintJobItem.Status.SENT_TO_PRINTER,
    DirectPrintJobItem.Status.PDF_READY,
    DirectPrintJobItem.Status.CONFIRMED,
)


def ensure_job_items(job: DirectPrintJob, env_map: Mapping[int, ExamPrintEnvelope]) -> list[DirectPrintJobItem]:
    """Ensure `DirectPrintJobItem` rows exist (backfills transparently if created by legacy caller/tests)."""
    existing = list(DirectPrintJobItem.objects.filter(job=job, is_deleted=False).order_by("sequence", "id"))
    if existing:
        return existing
    to_create = []
    for seq, eid in enumerate(job.envelope_ids or [], start=1):
        env = env_map.get(int(eid))
        if not env:
            continue
        sk = f"center:{env.exam_center_id}" if env.exam_center_id else (f"org:{env.organization_id}" if env.organization_id else f"env:{env.id}")
        cname = env.exam_center.name_ar if env.exam_center_id and env.exam_center else (env.organization.name_ar if env.organization_id and env.organization else "—")
        ccode = (env.exam_center.code if env.exam_center_id and env.exam_center and env.exam_center.code else "") or (f"SCH{env.organization_id}" if env.organization_id else "")
        sheets = 1 if job.document_track == DirectPrintJob.DocumentTrack.ENVELOPE_COVERS else int(env.students_count or env.total_sheets or 0)
        to_create.append(DirectPrintJobItem(
            job=job, envelope=env, sequence=seq,
            governorate_id_val=env.governorate_id, governorate_name=env.governorate.name_ar if env.governorate_id and env.governorate else "",
            directorate_id_val=env.directorate_id, directorate_name=env.directorate.name_ar if env.directorate_id and env.directorate else "",
            site_key=sk, center_code=ccode, center_name=cname,
            envelope_code=env.envelope_code, envelope_number=env.envelope_number,
            seat_from=env.seat_from or "", seat_to=env.seat_to or "", sheets=sheets,
        ))
    if to_create:
        DirectPrintJobItem.objects.bulk_create(to_create, ignore_conflicts=True)
    return list(DirectPrintJobItem.objects.filter(job=job, is_deleted=False).order_by("sequence", "id"))


def sync_job_counters(job: DirectPrintJob, elapsed_delta_ms: int = 0) -> None:
    """Recompute accurate envelope/center/sheet counters directly from indexed `DirectPrintJobItem`."""
    qs = DirectPrintJobItem.objects.filter(job=job, is_deleted=False)
    agg = qs.aggregate(
        done_env=Count("id", filter=Q(status__in=DONE_ITEM_STATUSES)),
        fail_env=Count("id", filter=Q(status=DirectPrintJobItem.Status.FAILED)),
        conf_env=Count("id", filter=Q(status=DirectPrintJobItem.Status.CONFIRMED)),
        done_sheets=Sum("sheets", filter=Q(status__in=DONE_ITEM_STATUSES)),
    )
    center_stats = list(qs.values("site_key").annotate(
        total=Count("id"),
        done=Count("id", filter=Q(status__in=DONE_ITEM_STATUSES)),
    ))
    job.total_centers = len(center_stats)
    job.completed_centers = sum(1 for c in center_stats if c["total"] > 0 and c["done"] >= c["total"])
    job.completed_envelopes = int(agg["done_env"] or 0)
    job.failed_envelopes = int(agg["fail_env"] or 0)
    job.confirmed_envelopes = int(agg["conf_env"] or 0)
    job.processed_sheets = int(agg["done_sheets"] or 0)
    if elapsed_delta_ms > 0:
        job.elapsed_ms = int(job.elapsed_ms or 0) + elapsed_delta_ms


def confirm_job_envelopes_printed(job: DirectPrintJob, user, *, site_key: Optional[str] = None) -> dict[str, Any]:
    """Explicit operator confirmation («تأكيد خروج الأوراق سليمة») for the whole job or ONE center."""
    items_qs = DirectPrintJobItem.objects.filter(job=job, is_deleted=False, status__in=DONE_ITEM_STATUSES)
    if site_key:
        items_qs = items_qs.filter(site_key=site_key)
    ready_ids = list(items_qs.values_list("envelope_id", flat=True))
    if not ready_ids and not site_key:
        ready_ids = [int(it["envelope_id"]) for it in (job.items_progress or []) if it.get("status") in DONE_ITEM_STATUSES and it.get("envelope_id")]
    if not ready_ids:
        raise ValueError("لا توجد مظاريف جاهزة للتأكيد في النطاق المحدد.")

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
                    is_printed=True, printed_at=now, print_batch=job.reference_code,
                )
            updated_envelopes.append(serialize_envelope(env))

        items_qs.update(status=DirectPrintJobItem.Status.CONFIRMED)
        sync_job_counters(job)
        job.confirmed_at = now
        if job.failed_envelopes == 0 and job.confirmed_envelopes >= job.total_envelopes:
            job.status = DirectPrintJob.Status.COMPLETED
        job.save(update_fields=[
            "total_centers", "completed_centers", "completed_envelopes",
            "confirmed_envelopes", "failed_envelopes", "processed_sheets",
            "confirmed_at", "status",
        ])

    bound_tpl = None
    if track == DirectPrintJob.DocumentTrack.OMR_SHEETS and job.exam_id:
        from omr.services.archive_gpu_persist import ensure_exam_template_for_print

        bound_tpl = ensure_exam_template_for_print(job.exam, paper_layout=job.paper_layout)

    return {
        "confirmed_count": len(updated_envelopes),
        "envelopes": updated_envelopes,
        "omr_template_id": bound_tpl.id if bound_tpl else None,
        "omr_template_name": bound_tpl.name if bound_tpl else "",
    }


def delete_job_disk_artifacts(reference_code: str, artifact_rel_path: str = "") -> int:
    """Safely delete all disk files/folders belonging to one `DirectPrintJob` inside `MEDIA_ROOT/direct_print_jobs`."""
    jobs_root = (Path(settings.MEDIA_ROOT) / "direct_print_jobs").resolve()
    removed = 0

    def _safe_unlink(target: Path) -> None:
        nonlocal removed
        try:
            resolved = target.resolve()
            if not str(resolved).startswith(str(jobs_root)):
                return
            if resolved.is_dir():
                shutil.rmtree(resolved, ignore_errors=False)
                removed += 1
            elif resolved.is_file():
                resolved.unlink()
                removed += 1
        except FileNotFoundError:
            return
        except OSError as exc:
            logger.warning("Could not delete old print job artifact %s: %s", target, exc)

    if reference_code:
        _safe_unlink(jobs_root / reference_code)
        _safe_unlink(jobs_root / f"bundle_{reference_code}.json")
        _safe_unlink(jobs_root / f"{reference_code}.pdf")
    if artifact_rel_path:
        _safe_unlink(Path(settings.MEDIA_ROOT) / artifact_rel_path)
    return removed


def purge_previous_exam_print_jobs(exam_id: int, *, keep_job_id: Optional[int] = None) -> dict[str, int]:
    """
    Keep ONLY the latest `DirectPrintJob` for `exam_id` (`keep_job_id`).
    Hard-deletes all older jobs + their `DirectPrintJobItem` rows from PostgreSQL
    and deletes all associated ZIP/PDF/bundle files from disk so storage never accumulates.
    """
    qs = DirectPrintJob._base_manager.filter(exam_id=exam_id)
    if keep_job_id is not None:
        qs = qs.exclude(pk=keep_job_id)

    old_jobs = list(qs.values("id", "reference_code", "artifact_rel_path", "celery_task_id", "status"))
    if not old_jobs:
        return {"deleted_jobs": 0, "deleted_files": 0}

    active_task_ids = [
        j["celery_task_id"]
        for j in old_jobs
        if j.get("celery_task_id") and j.get("status") in (
            DirectPrintJob.Status.QUEUED, DirectPrintJob.Status.RENDERING, DirectPrintJob.Status.SPOOLING,
        )
    ]
    if active_task_ids:
        try:
            from config.celery import app_integration
            for tid in active_task_ids:
                app_integration.control.revoke(tid, terminate=False)
        except Exception as exc:
            logger.warning("Could not revoke superseded Celery print task(s): %s", exc)

    old_ids = [j["id"] for j in old_jobs]
    with transaction.atomic():
        DirectPrintJobItem._base_manager.filter(job_id__in=old_ids).delete()
        DirectPrintJob._base_manager.filter(id__in=old_ids).delete()

    removed_files = 0
    for j in old_jobs:
        removed_files += delete_job_disk_artifacts(j["reference_code"] or "", j["artifact_rel_path"] or "")

    return {"deleted_jobs": len(old_ids), "deleted_files": removed_files}


def resolve_target_envelopes_for_job(exam, data: Mapping[str, Any]) -> tuple[list[ExamPrintEnvelope], Optional[int]]:
    """Resolve ordered target envelopes & optional single center ID from submit payload."""
    qs = ExamPrintEnvelope.objects.select_related(
        "exam_center", "organization", "governorate", "directorate"
    ).filter(exam=exam, is_deleted=False)
    raw_ids = data.get("envelope_ids")
    resolved_center_id: Optional[int] = None

    if isinstance(raw_ids, list) and raw_ids:
        qs = qs.filter(id__in=[int(x) for x in raw_ids if str(x).isdigit()])
    else:
        site_raw = str(data.get("exam_center_id") or "").strip()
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


RUNNING_JOB_STATUSES = (
    DirectPrintJob.Status.QUEUED,
    DirectPrintJob.Status.RENDERING,
    DirectPrintJob.Status.SPOOLING,
)
STOPPED_REPLACEABLE_STATUSES = (
    DirectPrintJob.Status.PAUSED_CHECKPOINT,
    DirectPrintJob.Status.CANCELLED,
    DirectPrintJob.Status.PARTIALLY_FAILED,
    DirectPrintJob.Status.FAILED,
)


def check_exam_print_job_submission_guard(
    exam_id: int, *, replace_stopped: bool = False
) -> tuple[Optional[str], Optional[str], Optional[DirectPrintJob]]:
    """
    Enforce exam-level single-job concurrency policy:
      1. Running (`queued`/`rendering`/`spooling`) -> ALWAYS block until completed or paused/cancelled.
      2. Stopped/resumable/failed (`paused_checkpoint`/`cancelled`/`partially_failed`/`failed`) ->
         require explicit confirmation (`replace_stopped=True`) warning that the previous job will be deleted.
      3. Completed (`completed`/`awaiting_confirmation`) or none -> allow immediately & purge old job.
    """
    existing = (
        DirectPrintJob.objects.select_related("exam", "printer", "exam_center")
        .filter(exam_id=exam_id, is_deleted=False)
        .order_by("-id")
        .first()
    )
    if not existing:
        return None, None, None
    if existing.status in RUNNING_JOB_STATUSES:
        return (
            "ACTIVE_JOB_IN_PROGRESS",
            f"توجد مهمة طباعة جارية حالياً لهذا الاختبار ({existing.reference_code} — {existing.get_document_track_display()}). "
            "يرجى الانتظار حتى تكتمل أو إيقافها مؤقتاً أولاً.",
            existing,
        )
    if existing.status in STOPPED_REPLACEABLE_STATUSES and not replace_stopped:
        return (
            "STOPPED_JOB_CONFIRM_REQUIRED",
            f"توجد مهمة سابقة موقفة/غير مكتملة ({existing.reference_code} — {existing.completed_envelopes}/{existing.total_envelopes} مظروف). "
            "بدء مهمة جديدة سيؤدي إلى حذفها وإزالة ملفاتها نهائياً.",
            existing,
        )
    return None, None, None
