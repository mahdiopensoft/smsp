"""
Transactional service for safely rolling back an imported ready-models batch.

Enforces strict lifecycle guards:
- Blocks rollback if the exam is already approved.
- Blocks rollback (HTTP 409) if a background Celery `ExamApprovalJob` is active
  or if any version in the batch already has a FROZEN SHA-256 key.
- Automatically soft-deletes an empty draft `imported_models` exam when rolling
  back its last remaining batch leaves 0 active models (preventing ghost exams).
"""
from __future__ import annotations

from typing import Any

from django.db import transaction

from bank.models.AuditLog import AuditLog
from bank.models.Question import Question
from exams.models.Exam import Exam
from exams.models.ExamModelImportBatch import ExamModelImportBatch
from exams.models.ExamQuestionOrder import ExamQuestionOrder
from exams.models.ExamVersion import ExamVersion
from exams.services.exam_approval_job_service import check_active_approval_job_guard


def rollback_imported_models_batch(exam_id: int, batch_id: int, user=None) -> tuple[dict[str, Any], int]:
    """Roll back one committed import batch safely under row-level Exam lock."""
    with transaction.atomic():
        exam = Exam.objects.select_for_update().filter(pk=exam_id, is_deleted=False).first()
        if not exam:
            return {"success": False, "message": "الاختبار غير موجود."}, 404

        batch = ExamModelImportBatch.objects.select_for_update().filter(
            pk=batch_id, exam=exam, is_deleted=False
        ).first()
        if not batch:
            return {"success": False, "message": "دفعة الاستيراد غير موجودة."}, 404

        if exam.is_approved:
            return {
                "success": False,
                "code": "EXAM_ALREADY_APPROVED",
                "message": "لا يمكن التراجع عن دفعة بعد اعتماد الاختبار وتجميد المفاتيح.",
            }, 400

        running_err = check_active_approval_job_guard(exam.id)
        if running_err:
            return running_err, 409

        if batch.status == ExamModelImportBatch.StatusChoices.ROLLED_BACK:
            return {"success": False, "message": "تم التراجع عن هذه الدفعة مسبقاً."}, 400

        versions_qs = ExamVersion.objects.filter(exam=exam, import_batch=batch, is_deleted=False)
        if versions_qs.filter(key_status=ExamVersion.KeyStatus.FROZEN).exists():
            return {
                "success": False,
                "code": "MODELS_FROZEN",
                "message": "لا يمكن التراجع عن الدفعة لأن مفاتيح نماذجها مجمّدة حالياً؛ أوقف أو ألغِ الاعتماد أولاً.",
            }, 409

        version_ids = list(versions_qs.values_list("id", flat=True))
        q_ids = list(
            ExamQuestionOrder.objects.filter(
                examVersion_id__in=version_ids, is_deleted=False
            ).values_list("question_id", flat=True)
        )

        ExamQuestionOrder.objects.filter(examVersion_id__in=version_ids, is_deleted=False).update(is_deleted=True)
        Question.objects.filter(
            id__in=q_ids, source_origin=Question.SourceOriginChoices.IMPORTED_MODEL
        ).update(is_deleted=True)
        versions_qs.update(is_deleted=True)

        batch.status = ExamModelImportBatch.StatusChoices.ROLLED_BACK
        batch.save(update_fields=["status"])

        remaining_models_count = ExamVersion.objects.filter(exam=exam, is_deleted=False).count()
        exam_deleted = False
        if remaining_models_count == 0 and getattr(exam, "creation_mode", "") == "imported_models":
            exam.is_deleted = True
            exam.save(update_fields=["is_deleted"])
            exam_deleted = True

        AuditLog.objects.create(
            user=user if (user and getattr(user, "is_authenticated", False)) else None,
            action=AuditLog.ActionChoices.DELETE,
            resource_type="ExamModelImportBatch",
            resource_id=str(batch.id),
            description=(
                f"التراجع عن دفعة النماذج #{batch.id} ({len(version_ids)} نموذجاً) من مسودة الاختبار '{exam.title}'"
                + (" وإزالة مسودة الاختبار الفارغة تلقائياً." if exam_deleted else ".")
            ),
        )

    msg = (
        f"تم التراجع عن الدفعة #{batch.id} وحذف ({len(version_ids)}) نموذجاً وإزالة مسودة الاختبار الفارغة بنجاح."
        if exam_deleted
        else f"تم التراجع عن الدفعة #{batch.id} وحذف ({len(version_ids)}) نموذجاً بنجاح."
    )
    return {
        "success": True,
        "removed_models_count": len(version_ids),
        "remaining_models_count": remaining_models_count,
        "exam_deleted": exam_deleted,
        "message": msg,
    }, 200
