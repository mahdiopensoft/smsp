"""
Asynchronous Celery orchestration & PostgreSQL-persisted progress tracking
for importing ready-made Exam Models (commit new exam OR append to draft exam).
"""
from __future__ import annotations

import logging
import uuid
from typing import Any

from django.db import transaction
from django.utils import timezone

from bank.models.AuditLog import AuditLog
from exams.models.Exam import Exam
from exams.models.ExamModelImportBatch import ExamModelImportBatch
from exams.models.ExamVersion import ExamVersion
from exams.models.ReadyModelsImportJob import ReadyModelsImportJob
from exams.services.exam_approval_job_service import check_active_approval_job_guard
from exams.services.ready_models_import_job_io import (
    STAGE_LABELS,
    check_approved_exam_conflict,
    cleanup_failed_import,
    load_job_payload,
    persist_aux_assets,
    prepare_append_payload,
    prepare_commit_payload,
    remove_job_payload,
    save_job_payload,
    serialize_ready_import_job,
)

logger = logging.getLogger("exams.ready_import_job")


def get_active_ready_import_job(user=None, target_exam_id: int | None = None) -> dict[str, Any]:
    qs = ReadyModelsImportJob.objects.filter(
        is_deleted=False,
        status__in=ReadyModelsImportJob.ACTIVE_STATUSES,
    )
    if target_exam_id:
        qs = qs.filter(target_exam_id=target_exam_id)
    elif user and getattr(user, "is_authenticated", False):
        qs = qs.filter(initiated_by=user)
    job = qs.order_by("-id").first()
    return {"success": True, "has_active_job": job is not None, "job": serialize_ready_import_job(job)}


def get_ready_import_job_status(job_id: int) -> tuple[dict[str, Any], int]:
    job = ReadyModelsImportJob.objects.filter(pk=job_id, is_deleted=False).first()
    if not job:
        return {"success": False, "message": "مهمة الاستيراد غير موجودة."}, 404
    return {"success": True, "job": serialize_ready_import_job(job)}, 200


def start_ready_models_import_job(
    data: dict[str, Any],
    *,
    user=None,
    operation_mode: str = ReadyModelsImportJob.OperationMode.COMMIT,
    target_exam_id: int | None = None,
) -> tuple[dict[str, Any], int]:
    """Validate incoming ready-models payload synchronously, stage to disk, and enqueue Celery task."""
    models_list = data.get("models") or []
    if not models_list:
        return {"success": False, "message": "لا توجد نماذج جاهزة للحفظ."}, 400

    auth_user = user if (user and getattr(user, "is_authenticated", False)) else None
    target_exam = None

    if operation_mode == ReadyModelsImportJob.OperationMode.APPEND:
        staged_payload, target_exam, exam_title, err, code = prepare_append_payload(data, models_list, target_exam_id)
    else:
        staged_payload, exam_title, err, code = prepare_commit_payload(data, models_list)

    if err or staged_payload is None:
        return err or {"success": False, "message": "بيانات غير صالحة."}, code

    report = staged_payload.get("validation_report") or {}
    ref_code = ReadyModelsImportJob.generate_reference_code()
    rel_path = save_job_payload(ref_code, staged_payload)
    total_q = int(report.get("total_questions") or sum(len(m.get("questions") or []) for m in models_list))

    job = ReadyModelsImportJob.objects.create(
        reference_code=ref_code,
        operation_mode=operation_mode,
        target_exam=target_exam,
        exam_title=exam_title,
        initiated_by=auth_user,
        status=ReadyModelsImportJob.Status.QUEUED,
        stage_label=STAGE_LABELS[ReadyModelsImportJob.Status.QUEUED],
        total_models=len(models_list),
        processed_models=0,
        total_questions=total_q,
        processed_questions=0,
        progress_percent=2,
        payload_rel_path=rel_path,
        started_at=timezone.now(),
    )

    from exams.tasks import run_ready_models_import_job_task

    try:
        async_res = run_ready_models_import_job_task.delay(job.id)
        task_id = str(async_res.id or "")
        ReadyModelsImportJob.objects.filter(pk=job.pk).update(celery_task_id=task_id)
        job.celery_task_id = task_id
    except Exception as exc:
        logger.exception("Failed dispatching Celery task for ReadyModelsImportJob id=%s", job.id)
        remove_job_payload(rel_path)
        err_msg = f"تعذّر إرسال مهمة الاستيراد إلى خادم المعالجة الخلفية: {exc}"
        ReadyModelsImportJob.objects.filter(pk=job.pk).update(
            status=ReadyModelsImportJob.Status.FAILED,
            error_code="CELERY_DISPATCH_ERROR",
            error_message=err_msg,
            stage_label=STAGE_LABELS[ReadyModelsImportJob.Status.FAILED],
            finished_at=timezone.now(),
        )
        job.refresh_from_db()
        return {"success": False, "code": "CELERY_DISPATCH_ERROR", "message": err_msg, "job": serialize_ready_import_job(job)}, 503

    return {
        "success": True,
        "queued": True,
        "message": f"بدأت مهمة حفظ ({len(models_list)}) نموذجاً في الخلفية ({job.reference_code}).",
        "job": serialize_ready_import_job(job),
    }, 202


def _update_import_job(job_id: int, **fields) -> None:
    ReadyModelsImportJob.objects.filter(pk=job_id).update(**fields)


def execute_ready_models_import_job(job_id: int) -> dict[str, Any]:
    """Execute staged ReadyModelsImportJob model-by-model in Celery with real live progress."""
    from exams.apis.ImportedExamModelsMVS import _persist_single_model
    from exams.services.excel_reader import cleanup_staged_images_from_models

    job = ReadyModelsImportJob.objects.select_related("target_exam", "initiated_by").get(pk=job_id)
    user = job.initiated_by
    exam: Exam | None = None
    batch: ExamModelImportBatch | None = None
    is_new_exam = job.operation_mode == ReadyModelsImportJob.OperationMode.COMMIT

    _update_import_job(
        job_id,
        status=ReadyModelsImportJob.Status.VALIDATING,
        stage_label=STAGE_LABELS[ReadyModelsImportJob.Status.VALIDATING],
        progress_percent=5,
        error_code="",
        error_message="",
    )

    try:
        payload = load_job_payload(job.payload_rel_path)
        models_list = payload.get("models") or []
        report = payload.get("validation_report") or {}
        import_mode = payload.get("import_mode") or ExamModelImportBatch.ImportModeChoices.SEPARATE_FILES
        raw_aux = payload.get("shared_auxiliary_assets") or []

        files_summary = [
            {
                "version_code": m.get("version_code"),
                "display_label": m.get("display_label"),
                "file_name": m.get("source_file_name"),
                "sheet_name": m.get("source_sheet_name"),
                "questions_count": m.get("questions_count", 0),
                "total_marks": m.get("total_marks", 0),
            }
            for m in models_list
        ]

        if is_new_exam:
            class_track_id = payload.get("class_track_id")
            school_subject_id = payload.get("school_subject_id")
            if (conflict := check_approved_exam_conflict(
                institution_type=payload.get("institution_type") or "school",
                year_id=int(payload["year_id"]),
                school_subject_id=school_subject_id,
                subject_id=payload.get("subject_id"),
                class_track_id=class_track_id,
            )):
                raise ValueError(conflict["message"])
            class_subject_id = None
            if payload.get("institution_type") == "school" and class_track_id and school_subject_id:
                from academic.models.schools.SchoolClassSubject import SchoolClassSubject
                cs = SchoolClassSubject.objects.filter(
                    class_track_id=class_track_id, school_subject_id=school_subject_id, is_deleted=False
                ).first()
                if cs:
                    class_subject_id = cs.id

            subj_token = school_subject_id or payload.get("subject_id") or 0
            exam = Exam.objects.create(
                uniqueCode=f"IMP-{subj_token}-{uuid.uuid4().hex[:8].upper()}",
                title=payload["title"],
                institution_type=payload.get("institution_type") or "school",
                year_id=int(payload["year_id"]),
                subject_id=payload.get("subject_id"),
                school_subject_id=school_subject_id,
                class_subject_id=class_subject_id,
                class_track_id=class_track_id,
                bloom_enabled=False,
                models_mode="uniform",
                creation_mode="imported_models",
                distribution_policy="continuous_ordered_by_hall",
                total_marks=payload.get("total_marks") or 50.0,
                is_approved=False,
                is_deleted=True,
            )
            max_seq = 0
            persisted_aux = persist_aux_assets(raw_aux, f"exam{exam.id}")
        else:
            exam = Exam.objects.get(pk=payload["target_exam_id"], is_deleted=False)
            if exam.is_approved:
                raise ValueError("الاختبار معتمد ومجمّد؛ لا يمكن إضافة نماذج جديدة بعد الاعتماد.")
            if (lock_err := check_active_approval_job_guard(exam.id)):
                raise ValueError(lock_err["message"])
            max_seq = (
                ExamVersion.objects.filter(exam=exam, is_deleted=False)
                .order_by("-sequence_order")
                .values_list("sequence_order", flat=True)
                .first()
                or 0
            )
            persisted_aux = persist_aux_assets(raw_aux, f"exam{exam.id}_append")

        if persisted_aux:
            report = {**report, "shared_auxiliary_assets": persisted_aux}

        batch = ExamModelImportBatch.objects.create(
            exam=exam,
            uploaded_by=user,
            import_mode=import_mode,
            files_summary=files_summary,
            models_count=len(models_list),
            total_questions_count=int(report.get("total_questions") or 0),
            validation_report=report,
            status=ExamModelImportBatch.StatusChoices.PREVIEWED,
        )

        total_models = len(models_list)
        _update_import_job(
            job_id,
            target_exam_id=exam.id,
            status=ReadyModelsImportJob.Status.PERSISTING_MODELS,
            stage_label=f"جاري حفظ النماذج والأسئلة (0 / {total_models})...",
            progress_percent=8,
        )

        created_versions = []
        total_q_saved = 0
        for idx, m_payload in enumerate(models_list, start=1):
            m_payload["sequence_order"] = max_seq + idx if not is_new_exam else int(m_payload.get("sequence_order") or idx)
            v_code = str(m_payload.get("version_code") or f"M{idx:02d}")
            _update_import_job(job_id, current_model_code=v_code)
            with transaction.atomic():
                ver, q_cnt = _persist_single_model(exam, m_payload, batch, user)
            total_q_saved += q_cnt
            created_versions.append({
                "id": ver.id,
                "versionCode": ver.versionCode,
                "sequence_order": ver.sequence_order,
                "display_label": ver.display_label,
                "content_hash": ver.content_hash,
                "questions_count": q_cnt,
            })
            pct = min(94, 8 + int(round((idx / max(total_models, 1)) * 86)))
            _update_import_job(
                job_id,
                processed_models=idx,
                processed_questions=total_q_saved,
                current_model_code=ver.versionCode,
                progress_percent=pct,
                stage_label=f"جاري حفظ النماذج والأسئلة ({idx} / {total_models}) — {ver.versionCode}",
            )

        _update_import_job(
            job_id,
            status=ReadyModelsImportJob.Status.FINALIZING,
            stage_label=STAGE_LABELS[ReadyModelsImportJob.Status.FINALIZING],
            progress_percent=97,
        )

        with transaction.atomic():
            if is_new_exam:
                Exam._base_manager.filter(pk=exam.pk).update(is_deleted=False)
            ExamModelImportBatch.objects.filter(pk=batch.pk).update(
                status=ExamModelImportBatch.StatusChoices.COMMITTED,
                total_questions_count=total_q_saved,
            )
            AuditLog.objects.create(
                user=user,
                action=AuditLog.ActionChoices.CREATE if is_new_exam else AuditLog.ActionChoices.UPDATE,
                resource_type="ExamModelImportBatch",
                resource_id=str(batch.id),
                description=(
                    f"استيراد ({len(created_versions)}) نموذج جاهز للاختبار '{exam.title}' بإجمالي ({total_q_saved}) سؤال."
                    if is_new_exam
                    else f"إضافة دفعة ({len(created_versions)}) نماذج جاهزة للاختبار '{exam.title}'."
                ),
            )

        cleanup_staged_images_from_models(models_list)
        remove_job_payload(job.payload_rel_path)

        msg = (
            f"تم حفظ {len(created_versions)} نموذجاً جاهزاً بنجاح ({total_q_saved} سؤالاً معزولاً وبصمة SHA-256)."
            if is_new_exam
            else f"تمت إضافة {len(created_versions)} نموذجاً بنجاح إلى الاختبار."
        )
        result_payload = {
            "exam_id": exam.id,
            "exam_title": exam.title,
            "unique_code": exam.uniqueCode,
            "batch_id": batch.id,
            "models_count": len(created_versions),
            "total_questions": total_q_saved,
            "total_marks": exam.total_marks,
            "versions": created_versions,
            "message": msg,
        }
        _update_import_job(
            job_id,
            status=ReadyModelsImportJob.Status.COMPLETED,
            stage_label=msg,
            processed_models=len(created_versions),
            processed_questions=total_q_saved,
            total_questions=total_q_saved,
            progress_percent=100,
            result_payload=result_payload,
            finished_at=timezone.now(),
        )
        job.refresh_from_db()
        return {"success": True, "job": serialize_ready_import_job(job)}

    except Exception as exc:
        logger.exception("ReadyModelsImportJob id=%s failed", job_id)
        cleanup_failed_import(exam, batch, is_new_exam)
        remove_job_payload(job.payload_rel_path)
        _update_import_job(
            job_id,
            status=ReadyModelsImportJob.Status.FAILED,
            stage_label=STAGE_LABELS[ReadyModelsImportJob.Status.FAILED],
            error_code=type(exc).__name__,
            error_message=str(exc) or "حدث خطأ غير متوقع أثناء حفظ النماذج الجاهزة.",
            finished_at=timezone.now(),
        )
        job.refresh_from_db()
        return {"success": False, "job": serialize_ready_import_job(job)}
