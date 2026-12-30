"""Strict 3-level review approval gates: Sheet -> Envelope -> Center -> Gradebook.

A sheet NEVER enters `كشف الدرجات والرصد` (`ExamGradebookMVS`) unless:
1. All flagged/blank sheets inside its envelope are reviewed (`needs_review == 0`, `blank_unreviewed == 0`).
2. Its envelope has been explicitly review-approved (`status == 'review_approved'`).
3. Its ENTIRE exam center has been explicitly approved for the gradebook (`center_review_approved_at IS NOT NULL`
   on ALL non-deleted envelopes of that center for the exam).
"""

from __future__ import annotations

from typing import Any

from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone

from exams.models.Exam import Exam
from exams.models.ExamPrintEnvelope import ExamPrintEnvelope
from omr.services.archive_grading_queries import _resolve_env_hierarchy
from submissions.models.Submission import Submission

GRADEBOOK_READY_STATUSES = (
    Submission.Status.COMPLETED,
    Submission.Status.REVIEWED,
)


def gradebook_submission_q() -> Q:
    """Strict filter for submissions legally allowed in `كشف الدرجات والرصد`."""
    return Q(
        status__in=GRADEBOOK_READY_STATUSES,
        envelope__status=ExamPrintEnvelope.Status.REVIEW_APPROVED,
        envelope__center_review_approved_at__isnull=False,
    )


def count_blank_unreviewed_by_envelope(env_ids: list[int]) -> dict[int, int]:
    """Count blank sheets (`answered_questions == 0` / `is_blank_sheet`) not yet marked `reviewed`."""
    if not env_ids:
        return {}
    out: dict[int, int] = {}
    subs = (
        Submission.objects.filter(envelope_id__in=env_ids, is_deleted=False)
        .exclude(status=Submission.Status.REVIEWED)
        .only("id", "envelope_id", "layout_result", "status")
    )
    for s in subs:
        lr = s.layout_result or {}
        if lr.get("is_blank_sheet"):
            out[s.envelope_id] = out.get(s.envelope_id, 0) + 1
    return out


def approve_envelope_review(
    *,
    envelope_id: int,
    notes: str = "",
    approver: Any = None,
) -> tuple[int, dict[str, Any]]:
    """Explicitly approve review of ONE envelope after every sheet inside it is cleared."""
    authed = approver if (approver and getattr(approver, "is_authenticated", False)) else None
    clean_notes = (notes or "").strip()[:500]

    with transaction.atomic():
        env = ExamPrintEnvelope.objects.select_for_update().filter(pk=envelope_id, is_deleted=False).first()
        if not env:
            return 404, {"success": False, "code": "ENVELOPE_NOT_FOUND", "message": "المظروف غير موجود."}
        if env.status == ExamPrintEnvelope.Status.REVIEW_APPROVED:
            return 409, {"success": False, "code": "ALREADY_APPROVED", "message": f"تم اعتماد تدقيق المظروف ({env.envelope_code}) مسبقاً."}
        if env.status != ExamPrintEnvelope.Status.GRADING_APPROVED:
            return 403, {
                "success": False,
                "code": "ENVELOPE_NOT_GRADING_APPROVED",
                "message": "لا يمكن اعتماد تدقيق المظروف قبل اعتماد تصحيحه من شاشة التصحيح الآلي.",
            }

        counts = Submission.objects.filter(envelope=env, is_deleted=False).aggregate(
            total=Count("id"),
            needs_review=Count("id", filter=Q(status=Submission.Status.NEEDS_REVIEW)),
            incomplete=Count("id", filter=Q(status__in=[
                Submission.Status.ARCHIVED, Submission.Status.FAILED, Submission.Status.PENDING,
            ])),
            ready=Count("id", filter=Q(status__in=GRADEBOOK_READY_STATUSES)),
        )
        total = int(counts["total"] or 0)
        needs_review = int(counts["needs_review"] or 0)
        incomplete = int(counts["incomplete"] or 0)
        if total == 0:
            return 400, {"success": False, "code": "EMPTY_ENVELOPE", "message": "لا توجد أوراق في هذا المظروف لاعتمادها."}
        if incomplete > 0:
            return 403, {
                "success": False,
                "code": "INCOMPLETE_SHEETS",
                "message": f"لا يمكن اعتماد المظروف: توجد ({incomplete}) ورقة غير مكتملة التصحيح.",
            }
        if needs_review > 0:
            return 403, {
                "success": False,
                "code": "PENDING_REVIEW_SHEETS",
                "message": f"لا يمكن اعتماد المظروف ({env.envelope_code}): توجد ({needs_review}) ورقة بحاجة مراجعة وتدقيق.",
            }
        blank_unrev = count_blank_unreviewed_by_envelope([env.id]).get(env.id, 0)
        if blank_unrev > 0:
            return 403, {
                "success": False,
                "code": "PENDING_BLANK_SHEETS",
                "message": f"لا يمكن اعتماد المظروف ({env.envelope_code}): توجد ({blank_unrev}) ورقة فارغة بالكامل لم يتم فحصها واعتمادها.",
            }

        env.status = ExamPrintEnvelope.Status.REVIEW_APPROVED
        env.review_approved_at = timezone.now()
        env.review_approved_by = authed
        env.review_approval_notes = clean_notes
        env.save(update_fields=["status", "review_approved_at", "review_approved_by", "review_approval_notes"])

    return 200, {
        "success": True,
        "envelope_id": env.id,
        "envelope_code": env.envelope_code,
        "status": env.status,
        "message": f"تم اعتماد تدقيق المظروف ({env.envelope_code}) بنجاح وقفل أوراقه. اعتمد بقية مظاريف المركز ثم اعتمد المركز بالكامل لإحالته للرصد.",
    }


def approve_center_review(
    *,
    exam_id: int,
    center_id: int,
    notes: str = "",
    approver: Any = None,
) -> tuple[int, dict[str, Any]]:
    """Explicitly approve an ENTIRE exam center for Gradebook entry after ALL its envelopes are review_approved."""
    authed = approver if (approver and getattr(approver, "is_authenticated", False)) else None
    clean_notes = (notes or "").strip()[:500]
    exam = Exam.objects.filter(pk=exam_id, is_deleted=False).first()
    if not exam:
        return 404, {"success": False, "code": "EXAM_NOT_FOUND", "message": "الاختبار غير موجود."}

    with transaction.atomic():
        all_envs = list(
            ExamPrintEnvelope.objects.select_for_update(of=("self",))
            .filter(exam=exam, is_deleted=False)
            .select_related("exam_center", "exam_center__governorate", "exam_center__directorate", "governorate", "directorate")
        )
        hier = _resolve_env_hierarchy(exam, all_envs)
        center_envs = [e for e in all_envs if hier.get(e.id, {}).get("ctr_id") == int(center_id)]
        if not center_envs:
            return 404, {"success": False, "code": "CENTER_NOT_FOUND", "message": "لا توجد مظاريف تابعة لهذا المركز ضمن الاختبار."}

        center_name = hier[center_envs[0].id]["ctr_name"] or ""
        unapproved = [e.envelope_code for e in center_envs if e.status != ExamPrintEnvelope.Status.REVIEW_APPROVED]
        if unapproved:
            sample = "، ".join(unapproved[:5])
            return 403, {
                "success": False,
                "code": "CENTER_ENVELOPES_NOT_REVIEW_APPROVED",
                "unapproved_envelopes": unapproved,
                "message": f"ممنوع اعتماد المركز ({center_name}) للرصد قبل اعتماد تدقيق جميع مظاريفه أولاً. المظاريف المتبقية ({len(unapproved)}): {sample}",
            }
        if all(e.center_review_approved_at is not None for e in center_envs):
            return 409, {
                "success": False,
                "code": "CENTER_ALREADY_APPROVED",
                "message": f"تم اعتماد المركز ({center_name}) للرصد مسبقاً.",
            }

        now = timezone.now()
        env_ids = [e.id for e in center_envs]
        ExamPrintEnvelope.objects.filter(id__in=env_ids).update(
            center_review_approved_at=now,
            center_review_approved_by=authed,
        )
        if clean_notes:
            for env in center_envs:
                if not env.review_approval_notes:
                    env.review_approval_notes = clean_notes
                    env.save(update_fields=["review_approval_notes"])

    return 200, {
        "success": True,
        "center_id": int(center_id),
        "center_name": center_name,
        "approved_envelopes_count": len(center_envs),
        "message": f"تم اعتماد تدقيق المركز ({center_name}) بالكامل ({len(center_envs)} مظروف) وترحيل درجاته إلى شاشة كشف الدرجات والرصد.",
    }
