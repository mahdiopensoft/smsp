"""Persistent Celery/thread background orchestration for `OMRGradingJob` (unified GPU pipeline)."""

from __future__ import annotations

import logging
import threading
import time
from typing import Any

from django.conf import settings
from django.db import close_old_connections, transaction
from django.db.models import Count, Q
from django.utils import timezone

from exams.models.Exam import Exam
from exams.models.ExamPrintEnvelope import ExamPrintEnvelope
from omr.models.OMRGradingJob import OMRGradingJob
from omr.models.OMRGradingJobItem import OMRGradingJobItem
from omr.services.archive_grading_queries import GRADING_ALLOWED_STATUSES, _resolve_env_hierarchy
from omr.services.archive_gpu_pipeline import run_archive_gpu_batched_grading
from omr.services.archive_prep_pool import shutdown_prep_pool
from omr.services.grading_job_queries import ACTIVE_JOB_STATUSES, build_grading_job_summary
from omr.services.grading_job_tracker import (
    JOB_SYNC_LOCK,
    MultiEnvelopeLiveTracker,
    interleave_by_center,
    interleave_sheet_lists,
    load_item_submissions,
    reconcile_item_counts,
    spawn_grading_subprocess,
    sync_job_counters,
)
from submissions.models.Submission import Submission
from submissions.models.SubmissionBatch import SubmissionBatch

logger = logging.getLogger("omr.grading_job_service")


def _dispatch_grading_job(job_id: int, *, run_sync: bool = False) -> str:
    if run_sync:
        run_grading_job_sync(job_id)
        return "sync"
    try:
        from config.celery import GRADING_QUEUE_NAME, app as celery_app
        from omr.tasks import run_grading_job_task

        with celery_app.connection_for_write() as conn:
            conn.ensure_connection(max_retries=0, timeout=0.25)
        res = run_grading_job_task.apply_async(args=[job_id], queue=GRADING_QUEUE_NAME, retry=False)
        OMRGradingJob.objects.filter(pk=job_id).update(celery_task_id=str(res.id or ""), worker_mode="celery")
        return "celery"
    except Exception as exc:
        if getattr(settings, "OMR_GRADING_USE_SUBPROCESS", True):
            try:
                if spawn_grading_subprocess(job_id):
                    return "subprocess"
            except Exception as sub_exc:
                logger.warning("Isolated subprocess spawn failed for job %s (%s).", job_id, sub_exc)
        if not getattr(settings, "OMR_GRADING_ALLOW_THREAD_FALLBACK", True):
            raise
        logger.warning("Celery grading broker unavailable (%s) — launching warm local thread for job %s.", exc, job_id)
        OMRGradingJob.objects.filter(pk=job_id).update(worker_mode="thread_fallback", stage_label="تم بدء عامل الخلفية المحلي...")
        t = threading.Thread(target=run_grading_job_sync, args=(job_id,), daemon=True, name=f"omr_job_{job_id}")
        t.start()
        return "thread_fallback"


def create_and_dispatch_grading_job(
    *,
    exam: Exam,
    job_scope: str = "selected_envelopes",
    envelope_ids: list[int] | None = None,
    center_ids: list[int] | None = None,
    directorate_id: int | None = None,
    governorate_id: int | None = None,
    engine_mode: str = "dual",
    dpi: int = 220,
    force_regrade: bool = False,
    pause_policy: str = "none",
    parallel_workers: int = 1,
    user: Any = None,
    run_sync: bool = False,
) -> tuple[int, dict[str, Any]]:
    """Create a persistent `OMRGradingJob` + normalized items and dispatch to Celery/background."""
    active_job = OMRGradingJob.objects.filter(
        exam=exam, status__in=[OMRGradingJob.Status.QUEUED, OMRGradingJob.Status.RUNNING], is_deleted=False
    ).first()
    if active_job:
        return 409, {
            "success": False,
            "code": "GRADING_JOB_ACTIVE",
            "message": f"توجد مهمة تصحيح جارية بالفعل لهذا الاختبار ({active_job.reference_code}). افتح المتابعة أو أوقفها أولاً.",
            "existing_job": build_grading_job_summary(active_job),
        }

    qs = ExamPrintEnvelope.objects.filter(exam=exam, is_deleted=False, status__in=GRADING_ALLOWED_STATUSES).exclude(
        status=ExamPrintEnvelope.Status.GRADING_APPROVED
    )
    clean_env_ids = sorted({int(x) for x in (envelope_ids or []) if str(x).isdigit()})
    clean_ctr_ids = sorted({int(x) for x in (center_ids or []) if str(x).isdigit()})
    if clean_env_ids:
        qs = qs.filter(id__in=clean_env_ids)
    elif clean_ctr_ids:
        qs = qs.filter(exam_center_id__in=clean_ctr_ids)
    elif directorate_id:
        qs = qs.filter(Q(directorate_id=directorate_id) | Q(exam_center__directorate_id=directorate_id))
    elif governorate_id:
        qs = qs.filter(Q(governorate_id=governorate_id) | Q(exam_center__governorate_id=governorate_id))

    if not force_regrade:
        qs = qs.exclude(status=ExamPrintEnvelope.Status.GRADED)
    envelopes = list(
        qs.select_related("exam_center", "exam_center__governorate", "exam_center__directorate", "governorate", "directorate")
        .order_by("global_sequence", "id")
    )
    if not envelopes:
        return 400, {"success": False, "code": "NO_ELIGIBLE_ENVELOPES", "message": "لا توجد مظاريف مؤهلة للتصحيح ضمن النطاق المحدد."}

    target_statuses = [Submission.Status.ARCHIVED, Submission.Status.FAILED]
    if force_regrade:
        target_statuses.extend([Submission.Status.COMPLETED, Submission.Status.NEEDS_REVIEW])
    counts_map = dict(
        Submission.objects.filter(exam=exam, envelope_id__in=[e.id for e in envelopes], status__in=target_statuses, is_deleted=False)
        .values("envelope_id").annotate(c=Count("id")).values_list("envelope_id", "c")
    )
    envelopes = [e for e in envelopes if counts_map.get(e.id, 0) > 0]
    if not envelopes:
        return 400, {"success": False, "code": "NO_ARCHIVED_SHEETS", "message": "لا توجد أوراق مؤرشفة بانتظار التصحيح في المظاريف المحددة."}

    hier = _resolve_env_hierarchy(exam, envelopes)
    authed = user if (user and getattr(user, "is_authenticated", False)) else None
    valid_scopes = {c.value for c in OMRGradingJob.JobScope}
    scope = job_scope if job_scope in valid_scopes else OMRGradingJob.JobScope.SELECTED_ENVELOPES
    pp = pause_policy if pause_policy in {c.value for c in OMRGradingJob.PausePolicy} else OMRGradingJob.PausePolicy.NONE
    workers = 1 if pp == OMRGradingJob.PausePolicy.EACH_ENVELOPE else max(1, min(4, int(parallel_workers or 1)))

    with transaction.atomic():
        job = OMRGradingJob.objects.create(
            reference_code=OMRGradingJob.generate_reference_code(),
            exam=exam, created_by=authed, job_scope=scope, engine_mode=engine_mode,
            dpi=max(120, min(400, int(dpi or 220))), force_regrade=bool(force_regrade),
            pause_policy=pp, parallel_workers=workers, status=OMRGradingJob.Status.QUEUED,
            stage_label="تم إنشاء المهمة — جاري الإرسال لعامل الخلفية...",
        )
        items = []
        for idx, env in enumerate(envelopes, start=1):
            h = hier[env.id]
            items.append(OMRGradingJobItem(
                job=job, envelope=env, sequence=idx,
                governorate_id_val=h.get("gov_id"), governorate_name=h.get("gov_name") or "",
                directorate_id_val=h.get("dir_id"), directorate_name=h.get("dir_name") or "",
                site_key=f"ctr_{h.get('ctr_id') or 0}", center_code=h.get("ctr_code") or "",
                center_name=h.get("ctr_name") or "مركز غير محدد", envelope_code=env.envelope_code,
                seat_from=env.seat_from or "", seat_to=env.seat_to or "",
                total_sheets=int(counts_map.get(env.id, 0)), status=OMRGradingJobItem.Status.PENDING,
            ))
        OMRGradingJobItem.objects.bulk_create(items, batch_size=500)
        sync_job_counters(job)
        job.save()

    _dispatch_grading_job(job.id, run_sync=run_sync)
    job.refresh_from_db()
    return 202 if not run_sync else 200, {"success": True, "message": f"تم إرسال مهمة التصحيح ({job.reference_code}) إلى الخلفية.", "job": build_grading_job_summary(job)}


def _run_wave(job: OMRGradingJob, wave_items: list[OMRGradingJobItem], *, cpu_workers: int = 6) -> str:
    """Run 1..4 envelopes through ONE unified GPU pipeline (zero GIL/lock contention)."""
    batches: dict[int, SubmissionBatch] = {}
    items_meta: dict[int, dict[str, Any]] = {}
    env_subs_lists: list[list[Submission]] = []
    env_prog: list[dict[str, Any]] = []
    env_order: dict[int, int] = {}

    for it in wave_items:
        reconcile_item_counts(job, it)
        subs = load_item_submissions(job, it)
        if not subs:
            it.status = OMRGradingJobItem.Status.COMPLETED if it.failed_sheets == 0 else OMRGradingJobItem.Status.FAILED
            it.save()
            continue
        env = it.envelope
        it.status = OMRGradingJobItem.Status.PROCESSING
        it.error_message = ""
        it.save(update_fields=["status", "error_message"])
        env.status = ExamPrintEnvelope.Status.GRADING
        env.save(update_fields=["status"])
        batches[env.id] = SubmissionBatch.objects.create(
            name=f"{job.reference_code} — {env.envelope_code}",
            exam=job.exam, envelope=env, uploaded_by=job.created_by,
            total_papers=len(subs), intake_mode=SubmissionBatch.IntakeMode.BY_ENVELOPE,
            stage=SubmissionBatch.Stage.QUEUED_FOR_GRADING, status=SubmissionBatch.Status.PROCESSING,
        )
        items_meta[env.id] = {
            "item": it, "completed": int(it.completed_sheets or 0),
            "needs_review": int(it.needs_review_sheets or 0), "failed": int(it.failed_sheets or 0),
            "base_el": int(it.elapsed_ms or 0), "target": int(it.total_sheets or len(subs)),
        }
        env_subs_lists.append(subs)
        env_prog.append({"envelope_id": env.id, "envelope_code": env.envelope_code, "done": 0, "total": len(subs), "status": "running"})
        env_order[env.id] = it.sequence

    if not env_subs_lists:
        return "completed"

    all_subs = interleave_sheet_lists(env_subs_lists) if len(env_subs_lists) > 1 else env_subs_lists[0]
    first_batch = next(iter(batches.values()))
    t_wave = time.perf_counter()
    tracker = MultiEnvelopeLiveTracker(job, items_meta, t_wave)
    with JOB_SYNC_LOCK:
        job.refresh_from_db(fields=["status", "parallel_workers"])
        if job.status == OMRGradingJob.Status.RUNNING:
            sync_job_counters(job)
            job.stage_label = f"تجهيز أوراق ({len(items_meta)} مظاريف عبر خط GPU موحّد)..." if len(items_meta) > 1 else f"تجهيز أوراق المظروف {wave_items[0].envelope_code}..."
            job.save(update_fields=["current_envelope_code", "stage_label"])

    try:
        outcome = run_archive_gpu_batched_grading(
            exam=job.exam, submissions=all_subs, batch=first_batch, tracker=tracker,
            env_progress=env_prog, env_order_map=env_order, dpi=job.dpi,
            cpu_workers=cpu_workers, prep_workers=None, db_workers=1, gpu_batch_max_crops=512, gpu_batch_wait_ms=20.0,
            engine_mode=job.engine_mode, should_stop=tracker.check_stop,
            batch_by_envelope=batches, on_sheet_finished=tracker.finish_sheet_for_env,
        )
        wave_ms = int((time.perf_counter() - t_wave) * 1000.0)
        interrupted = outcome.get("interrupted")
        cur_status = OMRGradingJob.objects.filter(pk=job.id).values_list("status", flat=True).first()
        is_paused = interrupted == "paused" or cur_status == OMRGradingJob.Status.PAUSED
        is_cancelled = interrupted == "cancelled" or cur_status == OMRGradingJob.Status.CANCELLED

        for env_id, meta in items_meta.items():
            it = meta["item"]
            batch = batches[env_id]
            reconcile_item_counts(job, it)
            it.elapsed_ms = int(meta.get("done_el_ms", meta["base_el"] + wave_ms))
            if is_paused:
                it.status = OMRGradingJobItem.Status.PAUSED if it.processed_sheets < it.total_sheets else OMRGradingJobItem.Status.COMPLETED
                it.save()
                batch.processed_papers = it.completed_sheets + it.needs_review_sheets
                batch.failed_papers = it.failed_sheets
                batch.status = SubmissionBatch.Status.PARTIALLY_COMPLETED
                batch.save(update_fields=["processed_papers", "failed_papers", "status"])
            elif is_cancelled:
                it.status = OMRGradingJobItem.Status.CANCELLED
                it.save()
                batch.processed_papers = it.completed_sheets + it.needs_review_sheets
                batch.failed_papers = it.failed_sheets
                batch.status = SubmissionBatch.Status.PARTIALLY_COMPLETED
                batch.save(update_fields=["processed_papers", "failed_papers", "status"])
            else:
                it.status = OMRGradingJobItem.Status.COMPLETED if it.failed_sheets == 0 else OMRGradingJobItem.Status.FAILED
                it.save()
                rem = Submission.objects.filter(envelope=it.envelope, is_deleted=False, status__in=[Submission.Status.ARCHIVED, Submission.Status.FAILED]).count()
                it.envelope.status = ExamPrintEnvelope.Status.GRADED if (rem == 0 and it.processed_sheets >= it.total_sheets) else ExamPrintEnvelope.Status.GRADING
                it.envelope.save(update_fields=["status"])
                batch.processed_papers = it.completed_sheets + it.needs_review_sheets
                batch.failed_papers = it.failed_sheets
                batch.status = SubmissionBatch.Status.COMPLETED if it.failed_sheets == 0 else SubmissionBatch.Status.PARTIALLY_COMPLETED
                batch.stage = SubmissionBatch.Stage.GRADED
                batch.save(update_fields=["processed_papers", "failed_papers", "status", "stage"])
        return "paused" if is_paused else ("cancelled" if is_cancelled else "completed")
    except Exception as wave_exc:
        logger.exception("OMRGradingJob %s wave failed", job.id)
        wave_ms = int((time.perf_counter() - t_wave) * 1000.0)
        for env_id, meta in items_meta.items():
            it = meta["item"]
            it.status = OMRGradingJobItem.Status.FAILED
            it.error_message = str(wave_exc)[:500]
            it.elapsed_ms = int(meta.get("done_el_ms", meta["base_el"] + wave_ms))
            it.save(update_fields=["status", "error_message", "elapsed_ms"])
            b = batches[env_id]
            b.status = SubmissionBatch.Status.FAILED
            b.notes = str(wave_exc)[:500]
            b.save(update_fields=["status", "notes"])
        return "failed"
    finally:
        with JOB_SYNC_LOCK:
            j_ref = OMRGradingJob.objects.filter(pk=job.id).first()
            if j_ref:
                sync_job_counters(j_ref)
                j_ref.save()


def run_grading_job_sync(job_id: int) -> None:
    """Process pending `OMRGradingJobItem`s via ONE unified high-throughput GPU pipeline."""
    close_old_connections()
    job = OMRGradingJob.objects.select_related("exam").filter(pk=job_id, is_deleted=False).first()
    if not job or job.status in (OMRGradingJob.Status.CANCELLED, OMRGradingJob.Status.COMPLETED):
        return

    workers = 1 if job.pause_policy == OMRGradingJob.PausePolicy.EACH_ENVELOPE else max(1, min(4, int(job.parallel_workers or 1)))
    job.status = OMRGradingJob.Status.RUNNING
    job.started_at = job.started_at or timezone.now()
    job.stage_label = f"تهيئة خط GPU الموحّد ({workers} مظاريف متوازية)..." if workers > 1 else "تهيئة محرك الذكاء الاصطناعي والقالب المعتمد..."
    job.error_message = ""
    job.save(update_fields=["status", "started_at", "stage_label", "error_message"])

    try:
        from omr.providers.ai_verification import get_ai_verifier

        get_ai_verifier()
        pending_items = list(
            OMRGradingJobItem.objects.filter(job=job, is_deleted=False)
            .exclude(status__in=[OMRGradingJobItem.Status.COMPLETED, OMRGradingJobItem.Status.CANCELLED])
            .select_related("envelope")
            .order_by("sequence", "id")
        )
        ordered = interleave_by_center(pending_items) if (workers > 1 and len(pending_items) > 1) else pending_items
        cpu_threads = 2  # in-process fallback only; the prep process pool auto-sizes itself (archive_prep_pool)
        for i in range(0, len(ordered), workers):
            job.refresh_from_db(fields=["status"])
            if job.status in (OMRGradingJob.Status.PAUSED, OMRGradingJob.Status.CANCELLED):
                break
            wave = ordered[i : i + workers]
            res = _run_wave(job, wave, cpu_workers=cpu_threads)
            if res in ("paused", "cancelled"):
                break
            if job.pause_policy == OMRGradingJob.PausePolicy.EACH_ENVELOPE and (i + workers) < len(ordered):
                with JOB_SYNC_LOCK:
                    job.refresh_from_db()
                    sync_job_counters(job)
                    job.status = OMRGradingJob.Status.PAUSED
                    job.stage_label = f"توقف مؤقت بعد المظروف {wave[-1].envelope_code} — بانتظار الاستئناف."
                    job.save()
                return

        with JOB_SYNC_LOCK:
            job.refresh_from_db()
            sync_job_counters(job)
            if job.status == OMRGradingJob.Status.PAUSED:
                job.stage_label = f"تم الإيقاف المؤقت — المنجز {job.processed_sheets}/{job.total_sheets} ورقة. يمكنك الاستئناف للمتبقي."
                job.current_envelope_code = ""
                job.save()
                return
            if job.status == OMRGradingJob.Status.CANCELLED:
                OMRGradingJobItem.objects.filter(job=job, status__in=[OMRGradingJobItem.Status.PENDING, OMRGradingJobItem.Status.PAUSED]).update(status=OMRGradingJobItem.Status.CANCELLED)
                job.stage_label = f"أُلغيت المهمة — تم حفظ {job.processed_sheets} ورقة منجزة."
                job.current_envelope_code = ""
                job.finished_at = timezone.now()
                job.save()
                return
            job.current_envelope_code = ""
            job.finished_at = timezone.now()
            if job.failed_envelopes == 0 and job.processed_sheets >= job.total_sheets:
                job.status = OMRGradingJob.Status.COMPLETED
                job.stage_label = "اكتملت مهمة التصحيح بالكامل."
            elif job.completed_envelopes > 0 or job.processed_sheets > 0:
                job.status = OMRGradingJob.Status.PARTIALLY_FAILED
                rem_s = max(0, job.total_sheets - job.processed_sheets)
                job.stage_label = f"اكتملت جزئياً — تعثّر ({job.failed_envelopes}) مظروف / متبقي ({rem_s}) ورقة."
            else:
                job.status = OMRGradingJob.Status.FAILED
                job.stage_label = "فشلت مهمة التصحيح — راجع تفاصيل الأخطاء."
            job.save()
    except Exception as exc:
        logger.exception("Fatal error inside OMRGradingJob id=%s", job_id)
        job.status = OMRGradingJob.Status.FAILED; job.error_message = str(exc)[:500]
        job.stage_label = "حدث خطأ غير متوقع أثناء التصحيح."
        job.finished_at = timezone.now()
        job.save(update_fields=["status", "error_message", "stage_label", "finished_at"])
    finally:
        shutdown_prep_pool()
        close_old_connections()


def control_grading_job(job: OMRGradingJob, action_name: str, *, run_sync: bool = False) -> tuple[int, dict[str, Any]]:
    """Pause, resume, or cancel a persistent `OMRGradingJob` safely."""
    if action_name == "pause":
        if job.status not in (OMRGradingJob.Status.QUEUED, OMRGradingJob.Status.RUNNING):
            return 400, {"success": False, "message": "لا يمكن إيقاف مهمة غير جارية."}
        job.status = OMRGradingJob.Status.PAUSED
        job.stage_label = "جاري الإيقاف المؤقت بعد انتهاء الدفعة الحالية..."
        job.save(update_fields=["status", "stage_label"])
        return 200, {"success": True, "message": "سيتم الإيقاف المؤقت بعد نهاية الدفعة الحالية.", "job": build_grading_job_summary(job)}

    if action_name == "cancel":
        if job.status not in ACTIVE_JOB_STATUSES:
            return 400, {"success": False, "message": "المهمة منتهية بالفعل."}
        job.status = OMRGradingJob.Status.CANCELLED
        job.stage_label = "تم طلب الإلغاء — النتائج المكتملة محفوظة."
        job.finished_at = timezone.now()
        job.save(update_fields=["status", "stage_label", "finished_at"])
        OMRGradingJobItem.objects.filter(job=job, status__in=[OMRGradingJobItem.Status.PENDING, OMRGradingJobItem.Status.PAUSED]).update(status=OMRGradingJobItem.Status.CANCELLED)
        return 200, {"success": True, "message": "تم إلغاء المهمة مع حفظ كل ما اكتمل.", "job": build_grading_job_summary(job)}

    if action_name == "resume":
        if job.status not in (OMRGradingJob.Status.PAUSED, OMRGradingJob.Status.PARTIALLY_FAILED, OMRGradingJob.Status.FAILED):
            return 400, {"success": False, "message": "لا توجد مظاريف متوقفة أو متعثرة للاستئناف."}
        if job.status == OMRGradingJob.Status.PAUSED and str(job.stage_label or "").startswith("جاري الإيقاف"):
            return 409, {"success": False, "message": "لا يزال العامل ينهي الدفعة الحالية — انتظر ثوانٍ ثم اضغط استئناف."}
        OMRGradingJobItem.objects.filter(job=job, status__in=[OMRGradingJobItem.Status.FAILED, OMRGradingJobItem.Status.PAUSED]).update(status=OMRGradingJobItem.Status.PENDING, error_message="")
        job.status = OMRGradingJob.Status.QUEUED
        job.stage_label = "جاري استئناف المظاريف المتبقية..."
        job.error_message = ""
        job.finished_at = None
        job.save(update_fields=["status", "stage_label", "error_message", "finished_at"])
        _dispatch_grading_job(job.id, run_sync=run_sync)
        job.refresh_from_db()
        return 202 if not run_sync else 200, {"success": True, "message": "تم استئناف مهمة التصحيح للمتبقي.", "job": build_grading_job_summary(job)}

    return 400, {"success": False, "message": "إجراء غير مدعوم."}
