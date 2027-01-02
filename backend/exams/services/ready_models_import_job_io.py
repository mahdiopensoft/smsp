"""Disk payload staging, pre-flight validation builders, serialization, auxiliary asset
persistence, and failure cleanup helpers for asynchronous `ReadyModelsImportJob` execution."""
from __future__ import annotations

import json
import logging
import os
from typing import Any

from django.conf import settings as django_settings
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from bank.models.Question import Question
from exams.models.Exam import Exam
from exams.models.ExamModelImportBatch import ExamModelImportBatch
from exams.models.ExamQuestionOrder import ExamQuestionOrder
from exams.models.ExamVersion import ExamVersion
from exams.models.ReadyModelsImportJob import ReadyModelsImportJob
from exams.services.exam_approval_job_service import check_active_approval_job_guard
from exams.services.excel_models_parser import (
    build_existing_exam_fingerprints,
    validate_and_audit_models,
)
from exams.services.subject_guard import (
    annotate_models_subject_mismatch,
    get_exam_subject_name,
)

logger = logging.getLogger("exams.ready_import_job")

STAGE_LABELS = {
    ReadyModelsImportJob.Status.QUEUED: "في طابور المعالجة بانتظار بدء الحفظ...",
    ReadyModelsImportJob.Status.VALIDATING: "جاري التحقق من النماذج وتجهيز الحزمة...",
    ReadyModelsImportJob.Status.PERSISTING_MODELS: "جاري حفظ النماذج والأسئلة والصور...",
    ReadyModelsImportJob.Status.FINALIZING: "جاري التوثيق النهائي وتفعيل الاختبار...",
    ReadyModelsImportJob.Status.COMPLETED: "تم حفظ جميع النماذج الجاهزة بنجاح.",
    ReadyModelsImportJob.Status.FAILED: "تعذّر إكمال استيراد النماذج.",
}


def serialize_ready_import_job(job: ReadyModelsImportJob | None) -> dict[str, Any] | None:
    if job is None:
        return None
    elapsed_seconds = 0
    if job.started_at:
        elapsed_seconds = max(0, int(((job.finished_at or timezone.now()) - job.started_at).total_seconds()))
    return {
        "id": job.id,
        "reference_code": job.reference_code,
        "operation_mode": job.operation_mode,
        "target_exam_id": job.target_exam_id,
        "exam_title": job.exam_title,
        "status": job.status,
        "is_active": job.status in ReadyModelsImportJob.ACTIVE_STATUSES,
        "stage_label": job.stage_label or STAGE_LABELS.get(job.status, ""),
        "current_model_code": job.current_model_code,
        "total_models": job.total_models,
        "processed_models": job.processed_models,
        "total_questions": job.total_questions,
        "processed_questions": job.processed_questions,
        "progress_percent": job.progress_percent,
        "elapsed_seconds": elapsed_seconds,
        "result": job.result_payload or {},
        "celery_task_id": job.celery_task_id,
        "error_code": job.error_code,
        "error_message": job.error_message,
        "started_at": job.started_at.isoformat() if job.started_at else None,
        "finished_at": job.finished_at.isoformat() if job.finished_at else None,
    }


def save_job_payload(reference_code: str, payload: dict) -> str:
    rel = os.path.join("ready_import_jobs", f"{reference_code}.json")
    abs_path = os.path.join(django_settings.MEDIA_ROOT, rel)
    os.makedirs(os.path.dirname(abs_path), exist_ok=True)
    with open(abs_path, "w", encoding="utf-8") as fp:
        json.dump(payload, fp, ensure_ascii=False)
    return rel


def load_job_payload(rel_path: str) -> dict:
    abs_path = os.path.join(django_settings.MEDIA_ROOT, rel_path)
    if not rel_path or not os.path.exists(abs_path):
        raise FileNotFoundError("ملف بيانات حزمة الاستيراد المؤقت غير موجود.")
    with open(abs_path, "r", encoding="utf-8") as fp:
        return json.load(fp)


def remove_job_payload(rel_path: str) -> None:
    if not rel_path:
        return
    abs_path = os.path.join(django_settings.MEDIA_ROOT, rel_path)
    try:
        if os.path.exists(abs_path):
            os.remove(abs_path)
    except OSError as exc:
        logger.warning("Could not remove temp import job payload %s: %s", abs_path, exc)


def persist_aux_assets(raw_aux: list, prefix: str) -> list[dict]:
    from exams.apis.ImportedExamModelsMVS import _decode_data_uri_to_content_file

    persisted = []
    if not isinstance(raw_aux, list) or not raw_aux:
        return persisted
    aux_dir = os.path.join(django_settings.MEDIA_ROOT, "exam_aux_assets")
    os.makedirs(aux_dir, exist_ok=True)
    for idx_a, aux_item in enumerate(raw_aux, start=1):
        if not isinstance(aux_item, dict):
            continue
        cf = _decode_data_uri_to_content_file(aux_item.get("image"), f"{prefix}_aux{idx_a}")
        if cf:
            dest_path = os.path.join(aux_dir, cf.name)
            with open(dest_path, "wb") as fp:
                fp.write(cf.read())
            persisted.append({
                "role": aux_item.get("role") or "constants",
                "file_name": aux_item.get("file_name") or cf.name,
                "image": f"/media/exam_aux_assets/{cf.name}",
            })
    return persisted


def prepare_append_payload(data: dict, models_list: list, target_exam_id: int | None) -> tuple[dict | None, Exam | None, str, dict | None, int]:
    """Validate append request and return (staged_payload, target_exam, title, error_payload, status_code)."""
    target_exam = Exam.objects.filter(pk=target_exam_id, is_deleted=False).first()
    if not target_exam:
        return None, None, "", {"success": False, "message": "الاختبار غير موجود."}, 404
    if target_exam.is_approved:
        return None, None, "", {"success": False, "message": "الاختبار معتمد ومجمّد؛ لا يمكن إضافة نماذج جديدة بعد الاعتماد."}, 400
    if getattr(target_exam, "creation_mode", "bank_generated") != "imported_models":
        return None, None, "", {"success": False, "message": "هذا الإجراء متاح فقط للاختبارات المستوردة كنماذج جاهزة."}, 400
    if (lock_err := check_active_approval_job_guard(target_exam.id)):
        return None, None, "", lock_err, 409
    if ReadyModelsImportJob.objects.filter(
        target_exam=target_exam, is_deleted=False, status__in=ReadyModelsImportJob.ACTIVE_STATUSES
    ).exists():
        return None, None, "", {
            "success": False,
            "code": "IMPORT_JOB_RUNNING",
            "message": "توجد مهمة استيراد نماذج جارية حالياً لهذا الاختبار؛ يُرجى الانتظار حتى اكتمالها.",
        }, 409

    existing_codes = set(
        ExamVersion.objects.filter(exam=target_exam, is_deleted=False).values_list("versionCode", flat=True)
    )
    report = validate_and_audit_models(
        models_list,
        expected_total_marks=target_exam.total_marks,
        existing_version_codes=existing_codes,
        existing_content_fingerprints=build_existing_exam_fingerprints(target_exam.id),
        strict_media_check=True,
    )
    annotate_models_subject_mismatch(models_list, report, get_exam_subject_name(target_exam))
    if not report["can_commit"]:
        return None, None, "", {
            "success": False,
            "message": f"يتعذر الإضافة لوجود ({report['total_errors']}) أخطاء.",
            "validation_report": report,
            "models": models_list,
        }, 400

    staged = {
        "operation_mode": ReadyModelsImportJob.OperationMode.APPEND,
        "target_exam_id": target_exam.id,
        "import_mode": data.get("import_mode") or ExamModelImportBatch.ImportModeChoices.SEPARATE_FILES,
        "shared_auxiliary_assets": data.get("shared_auxiliary_assets") or [],
        "models": models_list,
        "validation_report": report,
    }
    return staged, target_exam, target_exam.title, None, 200


def check_approved_exam_conflict(
    *,
    institution_type: str,
    year_id: int,
    school_subject_id: int | None = None,
    subject_id: int | None = None,
    class_track_id: int | None = None,
) -> dict[str, Any] | None:
    """Hard block: reject creating/importing a new exam if an approved exam already exists for same scope."""
    qs = Exam.objects.filter(
        is_deleted=False,
        is_approved=True,
        institution_type=institution_type or "school",
        year_id=int(year_id),
    )
    if institution_type == "school":
        subj_q = Q()
        if school_subject_id:
            subj_q |= Q(school_subject_id=int(school_subject_id))
        if subject_id:
            subj_q |= Q(subject_id=int(subject_id))
        if not subj_q:
            return None
        qs = qs.filter(subj_q)
        if class_track_id:
            qs = qs.filter(class_track_id=int(class_track_id))
    else:
        if not subject_id:
            return None
        qs = qs.filter(subject_id=int(subject_id))

    existing = qs.order_by("-id").first()
    if not existing:
        return None
    v_cnt = ExamVersion.objects.filter(exam=existing, is_deleted=False).count()
    return {
        "success": False,
        "code": "APPROVED_EXAM_ALREADY_EXISTS",
        "existing_exam_id": existing.id,
        "existing_exam_code": existing.uniqueCode,
        "message": (
            f"لا يمكن حفظ أو استيراد اختبار جديد: يوجد اختبار معتمد ومجمّد مسبقاً لهذه المادة "
            f"«{existing.title}» ({existing.uniqueCode} • {v_cnt} نموذج)."
        ),
    }


def prepare_commit_payload(data: dict, models_list: list) -> tuple[dict | None, str, dict | None, int]:
    """Validate commit request and return (staged_payload, title, error_payload, status_code)."""
    from exams.apis.ImportedExamModelsMVS import _resolve_exam_subject, _resolve_school_and_legacy_subject

    institution_type = data.get("institution_type") or "school"
    year_id = data.get("year") or data.get("year_id")
    if not year_id:
        from academic.models.common.AcademicYear import AcademicYear
        active_year = (
            AcademicYear.objects.filter(is_active=True, is_deleted=False).first()
            or AcademicYear.objects.filter(is_deleted=False).first()
        )
        year_id = active_year.id if active_year else None
    if not year_id:
        return None, "", {"success": False, "message": "يرجى تحديد العام الدراسي."}, 400

    school_sub_obj = None
    if institution_type == "school":
        school_sub_obj, subject_obj = _resolve_school_and_legacy_subject(
            data.get("school_subject") or data.get("subject") or data.get("subject_id")
        )
        if not school_sub_obj:
            return None, "", {"success": False, "message": "يرجى تحديد المادة الدراسية."}, 400
    else:
        subject_obj = _resolve_exam_subject(
            institution_type=institution_type,
            raw_subject_id=data.get("subject") or data.get("subject_id"),
            raw_semester_subject_id=data.get("semester_subject") or data.get("semester_subject_id"),
            raw_institute_subject_id=data.get("institute_subject") or data.get("institute_subject_id"),
        )
        if not subject_obj:
            return None, "", {"success": False, "message": "يرجى تحديد المادة الدراسية."}, 400

    expected_marks = data.get("total_marks")
    try:
        expected_marks = float(expected_marks) if expected_marks not in (None, "", "null") else None
    except (ValueError, TypeError):
        expected_marks = None

    raw_ct = data.get("class_track") or data.get("class_track_id")
    ct_int = int(raw_ct) if raw_ct else None
    approved_conflict = check_approved_exam_conflict(
        institution_type=institution_type,
        year_id=int(year_id),
        school_subject_id=school_sub_obj.id if school_sub_obj else None,
        subject_id=subject_obj.id if subject_obj else None,
        class_track_id=ct_int,
    )
    if approved_conflict:
        return None, "", approved_conflict, 409

    report = validate_and_audit_models(models_list, expected_total_marks=expected_marks, strict_media_check=True)
    if not report["can_commit"]:
        return None, "", {
            "success": False,
            "message": f"يتعذر الحفظ لوجود ({report['total_errors']}) أخطاء يجب تصحيحها أولاً.",
            "validation_report": report,
            "models": models_list,
        }, 400

    display_subj_name = (school_sub_obj.name_ar if school_sub_obj else None) or (subject_obj.name_ar if subject_obj else "")
    exam_title = (data.get("title") or "").strip() or f"اختبار {display_subj_name} (نماذج جاهزة)"
    staged = {
        "operation_mode": ReadyModelsImportJob.OperationMode.COMMIT,
        "institution_type": institution_type,
        "year_id": int(year_id),
        "school_subject_id": school_sub_obj.id if school_sub_obj else None,
        "subject_id": subject_obj.id if subject_obj else None,
        "class_track_id": ct_int,
        "title": exam_title,
        "total_marks": expected_marks or report.get("computed_total_marks") or 50.0,
        "import_mode": data.get("import_mode") or ExamModelImportBatch.ImportModeChoices.SEPARATE_FILES,
        "shared_auxiliary_assets": data.get("shared_auxiliary_assets") or [],
        "models": models_list,
        "validation_report": report,
    }
    return staged, exam_title, None, 200


def cleanup_failed_import(exam: Exam | None, batch: ExamModelImportBatch | None, is_new_exam: bool) -> None:
    try:
        with transaction.atomic():
            if batch is not None:
                v_ids = list(ExamVersion._base_manager.filter(import_batch=batch).values_list("id", flat=True))
                if v_ids:
                    q_ids = list(ExamQuestionOrder._base_manager.filter(examVersion_id__in=v_ids).values_list("question_id", flat=True))
                    ExamQuestionOrder._base_manager.filter(examVersion_id__in=v_ids).update(is_deleted=True)
                    Question._base_manager.filter(id__in=q_ids, source_origin=Question.SourceOriginChoices.IMPORTED_MODEL).update(is_deleted=True)
                    ExamVersion._base_manager.filter(id__in=v_ids).update(is_deleted=True)
                ExamModelImportBatch._base_manager.filter(pk=batch.pk).update(
                    status=ExamModelImportBatch.StatusChoices.ROLLED_BACK, is_deleted=True
                )
            if is_new_exam and exam is not None:
                Exam._base_manager.filter(pk=exam.pk).update(is_deleted=True)
    except Exception:
        logger.exception("Failed cleaning partial ready-models import state")
