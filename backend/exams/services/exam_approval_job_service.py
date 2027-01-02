"""
Background Celery orchestration & PostgreSQL-persisted progress tracking for
Official Exam Approval + SHA-256 Answer Key Freezing + High-Scale Student Seating.
"""
from __future__ import annotations

import logging
from typing import Any

from django.db import transaction
from django.utils import timezone

from exams.models.Exam import Exam
from exams.models.ExamApprovalJob import ExamApprovalJob
from exams.models.ExamVersion import ExamVersion
from exams.models.StudentExamRegistration import StudentExamRegistration
from exams.services.exam_registration_service import get_eligible_students_queryset
from exams.services.exam_registration_cleanup import fast_delete_exam_registrations
from exams.services.fast_seating_copy_engine import stream_seat_students_for_exam

logger = logging.getLogger("exams.approval_job")

STAGE_LABELS = {
    ExamApprovalJob.Status.QUEUED: "في طابور Celery بانتظار بدء المعالجة...",
    ExamApprovalJob.Status.PREPARING: "جاري التحقق من النماذج وحصر الطلاب المؤهلين...",
    ExamApprovalJob.Status.FREEZING_KEYS: "جاري تجميد مفاتيح الإجابة (SHA-256) وقفل الأسئلة...",
    ExamApprovalJob.Status.SEATING_STUDENTS: "جاري تسكين الطلاب وتوزيع النماذج بالتناوب...",
    ExamApprovalJob.Status.FINALIZING: "جاري الاعتماد النهائي وتوثيق سجل الاختبار...",
    ExamApprovalJob.Status.COMPLETED: "تم اعتماد الاختبار وتسكين جميع الطلاب وتجميد المفاتيح بنجاح.",
    ExamApprovalJob.Status.FAILED: "تعذّر إكمال الاعتماد والتسكين.",
}


def _format_user_name(user) -> str | None:
    if not user:
        return None
    full = f"{getattr(user, 'first_name', '') or ''} {getattr(user, 'last_name', '') or ''}".strip()
    return full or getattr(user, 'username', str(user))


def check_active_approval_job_guard(exam_id: int) -> dict[str, Any] | None:
    """Return a structured 409 payload if an ExamApprovalJob is actively running for exam_id."""
    ref = (
        ExamApprovalJob.objects.filter(
            exam_id=exam_id, is_deleted=False, status__in=ExamApprovalJob.ACTIVE_STATUSES
        )
        .order_by("-id")
        .values_list("reference_code", flat=True)
        .first()
    )
    if not ref:
        return None
    return {
        "success": False,
        "code": "APPROVAL_JOB_RUNNING",
        "message": f"توجد مهمة اعتماد وتسكين جارية حالياً ({ref})؛ لا يمكن تعديل النماذج أو التراجع حتى اكتمال المهمة.",
    }


def serialize_approval_job(job: ExamApprovalJob | None) -> dict[str, Any] | None:
    if job is None:
        return None
    elapsed_seconds = 0
    if job.started_at:
        elapsed_seconds = max(0, int(((job.finished_at or timezone.now()) - job.started_at).total_seconds()))
    return {
        "id": job.id,
        "reference_code": job.reference_code,
        "exam_id": job.exam_id,
        "status": job.status,
        "is_active": job.status in ExamApprovalJob.ACTIVE_STATUSES,
        "stage_label": job.stage_label or STAGE_LABELS.get(job.status, ""),
        "total_students": job.total_students,
        "processed_students": job.processed_students,
        "total_models": job.total_models,
        "frozen_models": job.frozen_models,
        "progress_percent": job.progress_percent,
        "throughput_per_sec": round(float(job.throughput_per_sec or 0.0), 1),
        "eta_seconds": job.eta_seconds,
        "elapsed_seconds": elapsed_seconds,
        "celery_task_id": job.celery_task_id,
        "error_code": job.error_code,
        "error_message": job.error_message,
        "initiated_by_name": _format_user_name(job.initiated_by),
        "started_at": job.started_at.isoformat() if job.started_at else None,
        "finished_at": job.finished_at.isoformat() if job.finished_at else None,
        "created_at": job.created_at.isoformat() if job.created_at else None,
    }


def _class_track_label(exam: Exam) -> str:
    if exam.class_track_id and getattr(exam, "class_track", None):
        lvl = getattr(exam.class_track.level, "name_ar", "") if getattr(exam.class_track, "level", None) else ""
        trk = getattr(exam.class_track.track, "name_ar", "") if getattr(exam.class_track, "track", None) else ""
        joined = " - ".join(filter(None, [lvl, trk]))
        return f" ({joined})" if joined else ""
    return ""


def get_approval_status_payload(exam: Exam, include_eligible_count: bool = True) -> dict[str, Any]:
    """Return live pre-flight summary + active/latest Celery approval job for an exam."""
    base_jobs = ExamApprovalJob.objects.filter(exam=exam, is_deleted=False).select_related("initiated_by")
    active_job = base_jobs.filter(status__in=ExamApprovalJob.ACTIVE_STATUSES).order_by("-id").first()
    latest_job = active_job or base_jobs.order_by("-id").first()
    seated_count = StudentExamRegistration.objects.filter(examVersion__exam=exam, is_deleted=False).count()
    models_count = ExamVersion.objects.filter(exam=exam, is_deleted=False).count()

    eligible_count = None
    if include_eligible_count:
        if active_job and active_job.total_students > 0:
            eligible_count = active_job.total_students
        elif exam.is_approved and seated_count > 0:
            eligible_count = seated_count
        else:
            eligible_count = get_eligible_students_queryset(exam).count()

    return {
        "success": True,
        "exam_id": exam.id,
        "exam_title": exam.title,
        "is_approved": bool(exam.is_approved),
        "approved_at": exam.approved_at.isoformat() if exam.approved_at else None,
        "approved_by_name": _format_user_name(exam.approved_by),
        "models_count": models_count,
        "seated_students_count": seated_count,
        "eligible_students_count": eligible_count,
        "has_active_job": active_job is not None,
        "active_job": serialize_approval_job(active_job),
        "job": serialize_approval_job(latest_job),
    }


def start_exam_approval_job(exam: Exam, user=None) -> tuple[dict[str, Any], int]:
    """Validate pre-conditions, persist durable ExamApprovalJob, and enqueue Celery task."""
    existing_seated = StudentExamRegistration.objects.filter(examVersion__exam=exam, is_deleted=False).count()
    if exam.is_approved and existing_seated > 0:
        latest = ExamApprovalJob.objects.filter(exam=exam, is_deleted=False).order_by("-id").first()
        return {
            "success": True,
            "already_approved": True,
            "is_approved": True,
            "studentsCount": existing_seated,
            "message": f"الاختبار معتمد مسبقاً ومُسكّن عليه ({existing_seated:,}) طالب.",
            "job": serialize_approval_job(latest),
        }, 200

    active_versions_count = ExamVersion.objects.filter(exam=exam, is_deleted=False).count()
    if active_versions_count == 0:
        return {
            "success": False,
            "code": "NO_ACTIVE_VERSIONS",
            "message": "لا يمكن اعتماد الاختبار لعدم وجود أي نموذج نشط بداخله.",
        }, 400

    with transaction.atomic():
        Exam.objects.select_for_update().get(pk=exam.pk)
        running = (
            ExamApprovalJob.objects.filter(
                exam=exam, is_deleted=False, status__in=ExamApprovalJob.ACTIVE_STATUSES
            )
            .select_related("initiated_by")
            .order_by("-id")
            .first()
        )
        if running is not None:
            return {
                "success": True,
                "already_running": True,
                "message": "توجد مهمة اعتماد وتسكين جارية حالياً لهذا الاختبار.",
                "job": serialize_approval_job(running),
            }, 202

        eligible_count = existing_seated or get_eligible_students_queryset(exam).count()
        if eligible_count == 0:
            ct_label = _class_track_label(exam)
            return {
                "success": False,
                "code": "NO_ELIGIBLE_STUDENTS",
                "message": (
                    f"لا يمكن اعتماد الاختبار دون تسكين طلاب: لا يوجد طلاب نشطون مطابقون للصف/المسار{ct_label} "
                    f"والنطاق الجغرافي المحدد. يرجى التأكد من توفر وتفعيل بيانات الطلاب أولاً."
                ),
            }, 400

        job = ExamApprovalJob.objects.create(
            reference_code=ExamApprovalJob.generate_reference_code(),
            exam=exam,
            initiated_by=user if (user and getattr(user, "is_authenticated", False)) else None,
            status=ExamApprovalJob.Status.QUEUED,
            stage_label=STAGE_LABELS[ExamApprovalJob.Status.QUEUED],
            total_students=eligible_count,
            processed_students=0,
            total_models=active_versions_count,
            frozen_models=0,
            progress_percent=1,
            started_at=timezone.now(),
        )

    from exams.tasks import run_exam_approval_job_task

    try:
        async_res = run_exam_approval_job_task.delay(job.id)
        task_id = str(async_res.id or "")
        ExamApprovalJob.objects.filter(pk=job.pk).update(celery_task_id=task_id)
        job.celery_task_id = task_id
    except Exception as exc:
        logger.warning("Celery unavailable for ExamApprovalJob id=%s (%s) — trying isolated subprocess.", job.id, exc)
        try:
            from exams.management.commands.run_exam_approval_job import spawn_approval_subprocess

            task_id = spawn_approval_subprocess(job.id)
            if task_id:
                ExamApprovalJob.objects.filter(pk=job.pk).update(
                    celery_task_id=task_id, stage_label="تم تشغيل عامل مستقل محلي — جاري التجهيز والتسكين...",
                )
                job.celery_task_id = task_id
                return {
                    "success": True, "queued": True,
                    "message": f"تم إطلاق مهمة الاعتماد والتسكين ({job.reference_code}) في عامل مستقل لـ ({eligible_count:,}) طالب.",
                    "job": serialize_approval_job(job),
                }, 202
        except Exception as sub_exc:
            logger.exception("Isolated subprocess spawn failed for ExamApprovalJob id=%s", job.id)
            exc = sub_exc
        err_msg = f"تعذّر إرسال مهمة الاعتماد إلى خادم Celery الخلفي: {exc}"
        ExamApprovalJob.objects.filter(pk=job.pk).update(
            status=ExamApprovalJob.Status.FAILED,
            error_code="CELERY_DISPATCH_ERROR",
            error_message=err_msg,
            stage_label=STAGE_LABELS[ExamApprovalJob.Status.FAILED],
            finished_at=timezone.now(),
        )
        job.refresh_from_db()
        return {"success": False, "code": "CELERY_DISPATCH_ERROR", "message": err_msg, "job": serialize_approval_job(job)}, 503

    return {
        "success": True,
        "queued": True,
        "message": f"تم إطلاق مهمة الاعتماد والتسكين ({job.reference_code}) في الخلفية لـ ({eligible_count:,}) طالب.",
        "job": serialize_approval_job(job),
    }, 202


def _update_job(job_id: int, **fields) -> None:
    ExamApprovalJob.objects.filter(pk=job_id).update(**fields)


def _cleanup_partial_registrations(exam_id: int) -> None:
    """Fast FK-safe SQL delete of partial unapproved registrations on failure."""
    fast_delete_exam_registrations(exam_id)


def execute_exam_approval_job(job_id: int) -> dict[str, Any]:
    """Execute 4-stage Approval + SHA-256 Freezing + COPY Seating in Celery worker."""
    from bank.models.Question import Question

    job = ExamApprovalJob.objects.select_related("exam", "initiated_by").get(pk=job_id)
    exam, user = job.exam, job.initiated_by
    _update_job(
        job_id,
        status=ExamApprovalJob.Status.PREPARING,
        stage_label=STAGE_LABELS[ExamApprovalJob.Status.PREPARING],
        started_at=job.started_at or timezone.now(),
        progress_percent=3,
        error_code="",
        error_message="",
    )

    try:
        active_versions = list(
            ExamVersion.objects.filter(exam=exam, is_deleted=False).order_by("sequence_order", "versionCode", "id")
        )
        if not active_versions:
            raise ValueError("لا يمكن اعتماد الاختبار لعدم وجود أي نموذج نشط بداخله.")

        existing_count = StudentExamRegistration.objects.filter(examVersion__exam=exam, is_deleted=False).count()
        if not exam.is_approved and existing_count > 0:
            _cleanup_partial_registrations(exam.id)
            existing_count = 0

        eligible_count = existing_count or get_eligible_students_queryset(exam).count()
        if eligible_count == 0:
            raise ValueError(
                f"لا يمكن اعتماد الاختبار دون تسكين طلاب: لا يوجد طلاب نشطون مطابقون للصف/المسار{_class_track_label(exam)}."
            )

        total_models = len(active_versions)
        _update_job(
            job_id,
            status=ExamApprovalJob.Status.FREEZING_KEYS,
            stage_label=f"جاري تجميد مفاتيح الإجابة (SHA-256) لـ {total_models} نموذجاً...",
            total_students=eligible_count,
            total_models=total_models,
            frozen_models=0,
            progress_percent=6,
        )

        frozen_count = 0
        for idx, version in enumerate(active_versions, start=1):
            if not version.content_hash:
                version.content_hash = version.compute_content_hash()
                version.save(update_fields=["content_hash"])
            version.freeze_key(user=user, force=True)
            frozen_count = idx
            if idx == total_models or idx % max(1, total_models // 6) == 0:
                _update_job(
                    job_id,
                    frozen_models=frozen_count,
                    progress_percent=min(15, 6 + int(round((idx / total_models) * 9))),
                    stage_label=f"جاري تجميد مفاتيح الإجابة ({frozen_count} / {total_models}) وقفل الأسئلة...",
                )

        Question.objects.filter(exam_appearances__examVersion__exam=exam, is_deleted=False).update(is_locked=True)
        _update_job(
            job_id,
            status=ExamApprovalJob.Status.SEATING_STUDENTS,
            stage_label=f"جاري ترتيب وتسكين ({eligible_count:,}) طالب على ({total_models}) نموذجاً...",
            progress_percent=16,
        )

        def _on_chunk_progress(processed: int, total: int, rate: float, eta: int | None) -> None:
            pct = min(96, 16 + int(round((processed / max(total, 1)) * 80)))
            _update_job(
                job_id,
                processed_students=processed,
                total_students=total,
                progress_percent=pct,
                throughput_per_sec=rate,
                eta_seconds=eta,
                stage_label=f"جاري تسكين الطلاب وتوزيع النماذج ({processed:,} / {total:,})...",
            )

        if existing_count > 0:
            seated_count = existing_count
            _on_chunk_progress(seated_count, seated_count, 0.0, 0)
        else:
            seated_count = stream_seat_students_for_exam(exam, active_versions, on_progress=_on_chunk_progress)

        if seated_count <= 0:
            raise ValueError("تعذر تسكين أي طالب على نماذج الاختبار؛ تم التراجع عن الاعتماد.")

        _update_job(
            job_id,
            status=ExamApprovalJob.Status.FINALIZING,
            stage_label=STAGE_LABELS[ExamApprovalJob.Status.FINALIZING],
            processed_students=seated_count,
            total_students=seated_count,
            progress_percent=98,
            eta_seconds=0,
        )

        approved_now = timezone.now()
        with transaction.atomic():
            locked_exam = Exam.objects.select_for_update().get(pk=exam.pk)
            if locked_exam.is_deleted or not ExamVersion.objects.filter(exam=locked_exam, is_deleted=False).exists():
                raise ValueError("تعذّر إكمال الاعتماد لأن الاختبار أو نماذجه حُذفت أثناء المعالجة؛ تم التراجع عن التسكين.")
            if not locked_exam.is_approved:
                locked_exam.is_approved = True
                locked_exam.approved_at = approved_now
                locked_exam.approved_by = user
                locked_exam.save(update_fields=["is_approved", "approved_at", "approved_by"])

            ExamApprovalJob.objects.filter(pk=job_id).update(
                status=ExamApprovalJob.Status.COMPLETED,
                stage_label=(
                    f"تم اعتماد الاختبار وتسكين ({seated_count:,}) طالب بالتناوب على "
                    f"({frozen_count}) نموذجاً وتجميد المفاتيح بنجاح."
                ),
                processed_students=seated_count,
                total_students=seated_count,
                frozen_models=frozen_count,
                progress_percent=100,
                eta_seconds=0,
                finished_at=approved_now,
            )

        job.refresh_from_db()
        return {"success": True, "job": serialize_approval_job(job)}

    except Exception as exc:
        logger.exception("ExamApprovalJob id=%s failed for exam_id=%s", job_id, exam.id)
        try:
            exam.refresh_from_db(fields=["is_approved"])
            if not exam.is_approved:
                _cleanup_partial_registrations(exam.id)
        except Exception:
            logger.exception("Failed cleaning partial registrations for exam_id=%s", exam.id)

        _update_job(
            job_id,
            status=ExamApprovalJob.Status.FAILED,
            stage_label=STAGE_LABELS[ExamApprovalJob.Status.FAILED],
            error_code=type(exc).__name__,
            error_message=str(exc) or "حدث خطأ غير متوقع أثناء تسكين الطلاب واعتماد الاختبار.",
            eta_seconds=None,
            finished_at=timezone.now(),
        )
        job.refresh_from_db()
        return {"success": False, "job": serialize_approval_job(job)}
