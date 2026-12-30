"""Strict center-level scan close & optional sequential envelope approval gate."""

from __future__ import annotations

from typing import Any

from django.db import transaction
from django.utils import timezone

from exams.models.Exam import Exam
from exams.models.ExamPrintEnvelope import ExamPrintEnvelope
from omr.config import load_global_scoring_policy
from omr.models.OMRQuarantineItem import OMRQuarantineItem
from omr.services.archive_path_service import write_envelope_manifest
from omr.services.envelope_lookup_service import resolve_envelope_centers
from submissions.models.Submission import Submission

CLOSED_SCAN_STATUSES = (
    ExamPrintEnvelope.Status.SCANNED,
    ExamPrintEnvelope.Status.GRADING,
    ExamPrintEnvelope.Status.GRADED,
    ExamPrintEnvelope.Status.GRADING_APPROVED,
    ExamPrintEnvelope.Status.REVIEW_APPROVED,
)


def _center_envelopes(exam: Exam, center_id: int) -> list[ExamPrintEnvelope]:
    all_envs = list(
        ExamPrintEnvelope.objects.filter(exam=exam, is_deleted=False)
        .select_related("exam_center")
        .order_by("envelope_number", "global_sequence", "id")
    )
    fb = resolve_envelope_centers([e.id for e in all_envs if not e.exam_center_id])
    return [
        e for e in all_envs
        if int((e.exam_center_id or (fb.get(e.id, (0,))[0] if fb.get(e.id) else 0)) or 0) == int(center_id)
    ]


def check_sequential_envelope_gate(envelope: ExamPrintEnvelope) -> tuple[bool, str]:
    """If `require_sequential_envelope_approval` is enabled, enforce envelope #1 -> #2 -> #3 order."""
    if not bool(load_global_scoring_policy().get("require_sequential_envelope_approval", False)):
        return True, ""
    if not envelope.exam_center_id and not envelope.envelope_number:
        return True, ""
    fb = resolve_envelope_centers([envelope.id]) if not envelope.exam_center_id else {}
    cid = envelope.exam_center_id or (fb.get(envelope.id, (0,))[0] if fb.get(envelope.id) else 0)
    if not cid:
        return True, ""
    earlier = [
        e for e in _center_envelopes(envelope.exam, cid)
        if int(e.envelope_number or 0) < int(envelope.envelope_number or 0)
        and e.status not in CLOSED_SCAN_STATUSES
    ]
    if earlier:
        codes = "، ".join(e.envelope_code for e in earlier[:4])
        return False, f"السياسة المفعّلة تشترط اعتماد المظاريف بالتسلسل: يرجى اعتماد ({codes}) قبل ({envelope.envelope_code})."
    return True, ""


def close_center_scanning(
    *, exam: Exam, center_id: int, notes: str = "", user: Any = None
) -> tuple[int, dict[str, Any]]:
    """Atomically close & approve scanning for all envelopes of a center when 100% complete."""
    envs = _center_envelopes(exam, center_id)
    if not envs:
        return 404, {"success": False, "code": "CENTER_EMPTY", "message": "لا توجد مظاريف لهذا المركز في هذا الاختبار."}

    env_ids = [e.id for e in envs]
    authed = user if (user and getattr(user, "is_authenticated", False)) else None
    who = getattr(authed, "username", "") or "system"
    clean_notes = (notes or "").strip()[:1000]

    with transaction.atomic():
        locked = list(
            ExamPrintEnvelope.objects.select_for_update(of=("self",))
            .filter(id__in=env_ids, is_deleted=False)
            .order_by("envelope_number", "global_sequence", "id")
        )
        pending = [e for e in locked if e.status not in CLOSED_SCAN_STATUSES]
        if not pending:
            return 409, {"success": False, "code": "CENTER_ALREADY_SCANNED", "message": "جميع مظاريف هذا المركز معتمد مسحها بالفعل."}

        blockers: list[str] = []
        for env in pending:
            archived_cnt = Submission.objects.filter(envelope=env, is_deleted=False).count()
            pending_q = OMRQuarantineItem.objects.filter(
                expected_envelope=env, status=OMRQuarantineItem.Status.PENDING, is_deleted=False
            ).count()
            expected = int(env.received_sheets_count) if env.received_sheets_count is not None else int(env.students_count or 0)
            if env.status not in (
                ExamPrintEnvelope.Status.RECEIVED_FOR_GRADING,
                ExamPrintEnvelope.Status.SCANNING,
            ):
                blockers.append(f"{env.envelope_code}: لم يُعتمد استلامه بعد")
            elif pending_q > 0:
                blockers.append(f"{env.envelope_code}: {pending_q} عزل معلّق")
            elif expected <= 0 or archived_cnt < expected:
                blockers.append(f"{env.envelope_code}: {archived_cnt}/{expected}")
        if blockers:
            return 400, {
                "success": False,
                "code": "CENTER_SCAN_INCOMPLETE",
                "message": "لا يمكن اعتماد سحب المركز قبل اكتمال جميع مظاريفه: " + " | ".join(blockers[:6]),
                "blockers": blockers,
            }

        stamp = timezone.now().strftime("%Y-%m-%d %H:%M")
        approved_codes: list[str] = []
        for env in pending:
            env.status = ExamPrintEnvelope.Status.SCANNED
            if clean_notes:
                line = f"[اعتماد سحب المركز {stamp} - {who}] {clean_notes}"
                env.receipt_notes = f"{(env.receipt_notes or '').strip()}\n{line}".strip()
            env.save(update_fields=["status", "receipt_notes"])
            write_envelope_manifest(env, extra={"center_closed": True, "close_notes": clean_notes})
            approved_codes.append(env.envelope_code)

    return 200, {
        "success": True,
        "exam_id": exam.id,
        "center_id": int(center_id),
        "approved_count": len(approved_codes),
        "total_envelopes": len(env_ids),
        "approved_codes": approved_codes,
        "message": f"تم اعتماد سحب المركز بالكامل ({len(env_ids)}/{len(env_ids)} مظروف) وأصبح جاهزاً للتصحيح الآلي.",
    }
