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
    if envelope.status in (ExamPrintEnvelope.Status.GRADING_APPROVED, ExamPrintEnvelope.Status.REVIEW_APPROVED):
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
        if env.status in (ExamPrintEnvelope.Status.GRADING_APPROVED, ExamPrintEnvelope.Status.REVIEW_APPROVED):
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
    approved_cnt = sum(1 for e in center_envs if e.status in (ExamPrintEnvelope.Status.GRADING_APPROVED, ExamPrintEnvelope.Status.REVIEW_APPROVED))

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
    """Atomically approve ALL envelopes of one exam center so the complete center reaches Review & Audit."""
    authed = user if (user and getattr(user, "is_authenticated", False)) else None
    clean_notes = (notes or "").strip()[:1000]
    envs = _center_envelopes(exam, center_id)
    if not envs:
        return 404, {"success": False, "code": "CENTER_EMPTY", "message": "لا توجد مظاريف لهذا المركز في هذا الاختبار."}

    env_ids = [e.id for e in envs]
    approved_statuses = (ExamPrintEnvelope.Status.GRADING_APPROVED, ExamPrintEnvelope.Status.REVIEW_APPROVED)

    with transaction.atomic():
        locked = list(
            ExamPrintEnvelope.objects.select_for_update(of=("self",))
            .filter(id__in=env_ids, is_deleted=False)
            .order_by("global_sequence", "envelope_number", "id")
        )
        pending = [e for e in locked if e.status not in approved_statuses]
        if not pending:
            return 409, {
                "success": False,
                "code": "ALREADY_APPROVED",
                "message": f"تم اعتماد جميع مظاريف هذا المركز مسبقاً ({len(locked)}/{len(locked)}).",
            }

        blocked: list[dict[str, Any]] = []
        for env in pending:
            cnt = _envelope_counts(env)
            can_approve, reason = evaluate_envelope_approval_gate(
                env,
                archived_pending=cnt["archived"],
                failed_count=cnt["failed"],
                graded_total=cnt["graded"],
                quarantine_pending=cnt["quarantine"],
            )
            if not can_approve:
                blocked.append({"envelope_id": env.id, "envelope_code": env.envelope_code, "reason": reason, "counts": cnt})

        if blocked:
            details = "؛ ".join(f"{b['envelope_code']}: {b['reason']}" for b in blocked[:5])
            return 400, {
                "success": False,
                "code": "CENTER_APPROVAL_BLOCKED",
                "message": (
                    f"لا يمكن اعتماد المركز قبل جاهزية جميع مظاريفه ({len(locked) - len(blocked)}/{len(locked)} جاهز). "
                    f"{details}"
                ),
                "blocked": blocked,
                "total_count": len(locked),
                "ready_count": len(locked) - len(blocked),
            }

        now = timezone.now()
        for env in pending:
            env.status = ExamPrintEnvelope.Status.GRADING_APPROVED
            env.grading_approved_at = now
            env.grading_approved_by = authed
            env.grading_approval_notes = clean_notes
            env.save(update_fields=["status", "grading_approved_at", "grading_approved_by", "grading_approval_notes"])

    return 200, {
        "success": True,
        "exam_id": exam.id,
        "center_id": int(center_id),
        "newly_approved_count": len(pending),
        "approved_count": len(locked),
        "center_total_count": len(locked),
        "approved_codes": [e.envelope_code for e in pending],
        "approved_at": now.isoformat(),
        "approved_by": _user_label(authed),
        "message": (
            f"تم اعتماد تصحيح المركز بالكامل ({len(locked)}/{len(locked)} مظروف — "
            f"اعتُمد {len(pending)} مظروفاً جديداً) وإحالته للمراجعة والتدقيق."
        ),
    }


def approve_envelopes_bulk(*, envelope_ids: list[int], user: Any, notes: str = "") -> tuple[int, dict[str, Any]]:
    """Approve multiple graded envelopes strictly via `approve_envelope_grading` per envelope."""
    clean_ids = sorted({int(x) for x in (envelope_ids or []) if str(x).isdigit()})
    if not clean_ids:
        return 400, {"success": False, "code": "NO_ENVELOPES", "message": "لم يتم تحديد أي مظاريف للاعتماد."}

    approved_codes: list[str] = []
    skipped: list[dict[str, Any]] = []
    for eid in clean_ids:
        code, payload = approve_envelope_grading(envelope_id=eid, user=user, notes=notes)
        if code == 200:
            approved_codes.append(str(payload.get("envelope_code") or eid))
        else:
            skipped.append({"envelope_id": eid, "code": payload.get("code"), "message": payload.get("message") or "تعذر الاعتماد."})

    if not approved_codes:
        first_msg = skipped[0]["message"] if skipped else "تعذر اعتماد أي من المظاريف المحددة."
        return 400, {"success": False, "code": "BULK_APPROVAL_FAILED", "message": first_msg, "skipped": skipped}

    msg = f"تم اعتماد ({len(approved_codes)}) مظروفاً للتدقيق بنجاح"
    if skipped:
        msg += f" — تعذّر اعتماد ({len(skipped)}) مظروفاً."
    else:
        msg += "."
    return 200, {
        "success": True,
        "approved_count": len(approved_codes),
        "approved_codes": approved_codes,
        "skipped": skipped,
        "message": msg,
    }
