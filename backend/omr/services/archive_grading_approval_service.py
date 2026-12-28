"""Strict envelope & center grading-approval gate before Review & Audit (`omr-archive-review`)."""

from __future__ import annotations

from typing import Any

from django.db import transaction
from django.utils import timezone

from exams.models.Exam import Exam
from exams.models.ExamPrintEnvelope import ExamPrintEnvelope
from omr.models.OMRQuarantineItem import OMRQuarantineItem
from omr.services.envelope_lookup_service import resolve_envelope_centers
from submissions.models.Submission import Submission

GRADED_READY_SHEET_STATUSES = (
    Submission.Status.COMPLETED,
    Submission.Status.NEEDS_REVIEW,
    Submission.Status.REVIEWED,
)


def evaluate_envelope_approval_gate(
    envelope: ExamPrintEnvelope,
    *,
    archived_pending: int,
    failed_count: int,
    graded_total: int,
    quarantine_pending: int,
) -> tuple[bool, str]:
    """Return `(can_approve, block_reason)` for one envelope."""
    if envelope.status == ExamPrintEnvelope.Status.GRADING_APPROVED:
        return False, "تم اعتماد تصحيح هذا المظروف مسبقاً."
    if envelope.status != ExamPrintEnvelope.Status.GRADED:
        return False, "يجب اكتمال تصحيح المظروف أولاً قبل اعتماده."
    if archived_pending > 0:
        return False, f"توجد ({archived_pending}) ورقة لم تُصحَّح بعد داخل المظروف."
    if failed_count > 0:
        return False, f"توجد ({failed_count}) ورقة فاشلة تحتاج إعادة تصحيح قبل الاعتماد."
    if quarantine_pending > 0:
        return False, f"توجد ({quarantine_pending}) ورقة معلّقة في صندوق العزل لهذا المظروف."
    if graded_total <= 0:
        return False, "لا توجد أوراق مصححة داخل هذا المظروف للاعتماد."
    return True, ""


def _envelope_counts(env: ExamPrintEnvelope) -> dict[str, int]:
    qs = Submission.objects.filter(envelope=env, is_deleted=False)
    archived = qs.filter(status=Submission.Status.ARCHIVED).count()
    failed = qs.filter(status=Submission.Status.FAILED).count()
    graded = qs.filter(status__in=GRADED_READY_SHEET_STATUSES).count()
    quarantine = OMRQuarantineItem.objects.filter(
        expected_envelope=env,
        status=OMRQuarantineItem.Status.PENDING,
        is_deleted=False,
    ).count()
    return {"archived": archived, "failed": failed, "graded": graded, "quarantine": quarantine}


def _center_envelopes(exam: Exam, center_id: int) -> list[ExamPrintEnvelope]:
    all_envs = list(
        ExamPrintEnvelope.objects.filter(exam=exam, is_deleted=False)
        .select_related("exam_center")
        .order_by("global_sequence", "envelope_number", "id")
    )
    fallback_map = resolve_envelope_centers([e.id for e in all_envs if not e.exam_center_id])
    matched: list[ExamPrintEnvelope] = []
    for env in all_envs:
        cid = env.exam_center_id or (fallback_map.get(env.id, (0,))[0] if fallback_map.get(env.id) else 0)
        if int(cid or 0) == int(center_id):
            matched.append(env)
    return matched


def _user_label(user: Any) -> str:
    if not user:
        return ""
    full = getattr(user, "get_full_name", lambda: "")() or ""
    return full.strip() or getattr(user, "username", "") or ""


def approve_envelope_grading(*, envelope_id: int, user: Any, notes: str = "") -> tuple[int, dict[str, Any]]:
    """Approve one fully-graded envelope so it becomes eligible for Review & Audit."""
    authed = user if (user and getattr(user, "is_authenticated", False)) else None
    clean_notes = (notes or "").strip()[:1000]

    with transaction.atomic():
        env = (
            ExamPrintEnvelope.objects.select_for_update(of=("self",))
            .filter(pk=envelope_id, is_deleted=False)
            .select_related("exam", "exam_center")
            .first()
        )
        if not env:
            return 404, {"success": False, "code": "ENVELOPE_NOT_FOUND", "message": "المظروف غير موجود."}
        if env.status == ExamPrintEnvelope.Status.GRADING_APPROVED:
            return 409, {"success": False, "code": "ALREADY_APPROVED", "message": "تم اعتماد تصحيح هذا المظروف مسبقاً."}

        cnt = _envelope_counts(env)
        can_approve, reason = evaluate_envelope_approval_gate(
            env,
            archived_pending=cnt["archived"],
            failed_count=cnt["failed"],
            graded_total=cnt["graded"],
            quarantine_pending=cnt["quarantine"],
        )
        if not can_approve:
            return 400, {"success": False, "code": "APPROVAL_BLOCKED", "message": reason, "counts": cnt}

        now = timezone.now()
        env.status = ExamPrintEnvelope.Status.GRADING_APPROVED
        env.grading_approved_at = now
        env.grading_approved_by = authed
        env.grading_approval_notes = clean_notes
        env.save(update_fields=["status", "grading_approved_at", "grading_approved_by", "grading_approval_notes"])

    fallback = resolve_envelope_centers([env.id]) if not env.exam_center_id else {}
    center_id = env.exam_center_id or (fallback.get(env.id, (0,))[0] if fallback.get(env.id) else 0)
    center_envs = _center_envelopes(env.exam, center_id) if center_id else [env]
    approved_cnt = sum(1 for e in center_envs if e.status == ExamPrintEnvelope.Status.GRADING_APPROVED)

    return 200, {
        "success": True,
        "envelope_id": env.id,
        "envelope_code": env.envelope_code,
        "status": env.status,
        "status_label": env.get_status_display(),
        "approved_at": env.grading_approved_at.isoformat() if env.grading_approved_at else None,
        "approved_by": _user_label(authed),
        "center_id": center_id,
        "center_approved_count": approved_cnt,
        "center_total_count": len(center_envs),
        "center_fully_approved": approved_cnt == len(center_envs) and len(center_envs) > 0,
        "message": (
            f"تم اعتماد تصحيح المظروف ({env.envelope_code}) وإحالته للمراجعة والتدقيق "
            f"— حالة المركز: {approved_cnt}/{len(center_envs)} مظروف معتمد."
        ),
    }


def approve_center_grading(*, exam: Exam, center_id: int, user: Any, notes: str = "") -> tuple[int, dict[str, Any]]:
    """Atomically approve all remaining `graded` envelopes of a center in one exam."""
    authed = user if (user and getattr(user, "is_authenticated", False)) else None
    clean_notes = (notes or "").strip()[:1000]
    envs = _center_envelopes(exam, center_id)
    if not envs:
        return 404, {"success": False, "code": "CENTER_EMPTY", "message": "لا توجد مظاريف لهذا المركز في هذا الاختبار."}

    env_ids = [e.id for e in envs]
    with transaction.atomic():
        locked = list(
            ExamPrintEnvelope.objects.select_for_update(of=("self",))
            .filter(id__in=env_ids, is_deleted=False)
            .order_by("global_sequence", "envelope_number", "id")
        )
        pending_approval = [e for e in locked if e.status != ExamPrintEnvelope.Status.GRADING_APPROVED]
        if not pending_approval:
            return 409, {"success": False, "code": "CENTER_ALREADY_APPROVED", "message": "جميع مظاريف هذا المركز معتمدة للتدقيق بالفعل."}

        blockers: list[str] = []
        for env in pending_approval:
            cnt = _envelope_counts(env)
            ok, reason = evaluate_envelope_approval_gate(
                env,
                archived_pending=cnt["archived"],
                failed_count=cnt["failed"],
                graded_total=cnt["graded"],
                quarantine_pending=cnt["quarantine"],
            )
            if not ok:
                blockers.append(f"{env.envelope_code}: {reason}")
        if blockers:
            return 400, {
                "success": False,
                "code": "CENTER_APPROVAL_BLOCKED",
                "message": "لا يمكن اعتماد المركز قبل استكمال جميع مظاريفه: " + " | ".join(blockers[:5]),
                "blockers": blockers,
            }

        now = timezone.now()
        approved_codes: list[str] = []
        for env in pending_approval:
            env.status = ExamPrintEnvelope.Status.GRADING_APPROVED
            env.grading_approved_at = now
            env.grading_approved_by = authed
            env.grading_approval_notes = clean_notes
            env.save(update_fields=["status", "grading_approved_at", "grading_approved_by", "grading_approval_notes"])
            approved_codes.append(env.envelope_code)

    return 200, {
        "success": True,
        "exam_id": exam.id,
        "center_id": int(center_id),
        "approved_count": len(approved_codes),
        "center_total_count": len(env_ids),
        "approved_codes": approved_codes,
        "message": f"تم اعتماد تصحيح المركز بالكامل ({len(env_ids)}/{len(env_ids)} مظروف) وإحالته للمراجعة والتدقيق.",
    }
