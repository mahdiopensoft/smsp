"""Pre-persistence duplicate envelope detector for `auto_qr_sort` scan batches.

Detects already-archived envelopes BEFORE moving files or polluting `OMRQuarantineItem`
so the UI can ask the user clearly whether to replace ungraded envelopes or stop cleanly.
"""

from __future__ import annotations

from typing import Any

from django.db.models import Count

from exams.models.Exam import Exam
from exams.models.ExamPrintEnvelope import ExamPrintEnvelope
from omr.services.envelope_lookup_service import resolve_envelope_centers
from submissions.models.Submission import Submission

LOCKED_REPLACE_ENV_STATUSES = ("grading", "graded", "grading_approved", "review_approved")
LOCKED_REPLACE_SUB_STATUSES = (
    Submission.Status.COMPLETED,
    Submission.Status.NEEDS_REVIEW,
    Submission.Status.REVIEWED,
)


def inspect_duplicate_envelopes(exam: Exam, items: list[dict[str, Any]]) -> dict[str, Any]:
    """Compare extracted page SHA-256 digests against archived `Submission` rows of this exam."""
    batch_shas = [str(it.get("sha") or "") for it in items if it.get("ok") and not it.get("is_blank") and it.get("sha")]
    if not batch_shas:
        return {"duplicate_envelopes": [], "duplicate_sheets_count": 0, "new_sheets_count": len(items), "can_replace_all": False}

    unique_shas = set(batch_shas)
    hits = list(
        Submission.objects.filter(exam=exam, file_sha256__in=unique_shas, is_deleted=False, envelope_id__isnull=False)
        .select_related("envelope", "envelope__exam_center")
        .only("id", "file_sha256", "status", "total_score", "envelope_id", "envelope__envelope_code", "envelope__status", "envelope__exam_center__name_ar")
    )
    if not hits:
        return {"duplicate_envelopes": [], "duplicate_sheets_count": 0, "new_sheets_count": len(batch_shas), "can_replace_all": False}

    by_sha_env: dict[str, int] = {}
    env_map: dict[int, ExamPrintEnvelope] = {}
    for s in hits:
        if s.file_sha256 and s.file_sha256 not in by_sha_env:
            by_sha_env[s.file_sha256] = int(s.envelope_id)
        if s.envelope_id not in env_map and s.envelope is not None:
            env_map[int(s.envelope_id)] = s.envelope

    env_ids = sorted(env_map.keys())
    dup_counts: dict[int, int] = {}
    for sha in batch_shas:
        eid = by_sha_env.get(sha)
        if eid is not None:
            dup_counts[eid] = dup_counts.get(eid, 0) + 1

    archived_counts = dict(
        Submission.objects.filter(envelope_id__in=env_ids, is_deleted=False)
        .values("envelope_id").annotate(c=Count("id")).values_list("envelope_id", "c")
    )
    graded_env_ids = set(
        Submission.objects.filter(envelope_id__in=env_ids, is_deleted=False, status__in=LOCKED_REPLACE_SUB_STATUSES)
        .values_list("envelope_id", flat=True).distinct()
    )
    scored_env_ids = set(
        Submission.objects.filter(envelope_id__in=env_ids, is_deleted=False, total_score__isnull=False)
        .values_list("envelope_id", flat=True).distinct()
    )
    fallback_ctrs = resolve_envelope_centers([eid for eid in env_ids if not env_map[eid].exam_center_id])

    dup_rows: list[dict[str, Any]] = []
    for eid in env_ids:
        env = env_map[eid]
        locked = env.status in LOCKED_REPLACE_ENV_STATUSES or eid in graded_env_ids or eid in scored_env_ids
        ctr_name = (
            (env.exam_center.name_ar if getattr(env, "exam_center", None) else "")
            or (fallback_ctrs.get(eid, (None, "", ""))[2] if fallback_ctrs.get(eid) else "")
            or "—"
        )
        lock_reason = "تم تصحيحه أو اعتماده — لا يُسمح باستبدال نسخته الخام." if locked else ""
        dup_rows.append({
            "envelope_id": eid,
            "envelope_code": env.envelope_code,
            "center_name": ctr_name,
            "archived_count": int(archived_counts.get(eid, 0)),
            "duplicate_count": int(dup_counts.get(eid, 0)),
            "status": env.status,
            "status_label": env.get_status_display(),
            "is_locked": locked,
            "lock_reason": lock_reason,
        })

    dup_total = sum(r["duplicate_count"] for r in dup_rows)
    return {
        "duplicate_envelopes": dup_rows,
        "duplicate_sheets_count": dup_total,
        "new_sheets_count": max(0, len(batch_shas) - dup_total),
        "can_replace_all": bool(dup_rows) and all(not r["is_locked"] for r in dup_rows),
    }


def resolve_auto_qr_duplicates(
    *, exam: Exam, items: list[dict[str, Any]], replace_existing: bool, replaced_info: dict[str, Any], replace_fn: Any,
) -> tuple[int, dict[str, Any]] | None:
    """Return `(409, payload)` to abort cleanly before quarantine, or `None` to proceed."""
    dup_info = inspect_duplicate_envelopes(exam, items)
    if not dup_info["duplicate_envelopes"]:
        return None
    if not replace_existing:
        n_env, n_dup = len(dup_info["duplicate_envelopes"]), dup_info["duplicate_sheets_count"]
        tail = "هل تريد استبدال نسخها الخام وإعادة الفرز بالكامل؟" if dup_info["can_replace_all"] else "بعض المظاريف مصحّحة أو معتمدة ولا يُسمح باستبدالها."
        # Return HTTP 200 so the shared axios error interceptor does not stack a raw JSON alert behind our confirm dialog
        return 200, {"success": False, "requires_confirmation": True, "code": "DUPLICATE_ENVELOPES_DETECTED", "message": f"تم اكتشاف ({n_env}) مظاريف سبق أرشفتها ({n_dup} ورقة مكررة). {tail}", **dup_info}
    if not dup_info["can_replace_all"]:
        locked_codes = "، ".join(r["envelope_code"] for r in dup_info["duplicate_envelopes"] if r["is_locked"])
        return 409, {"success": False, "code": "ENVELOPE_ALREADY_GRADED", "message": f"لا يمكن استبدال المظاريف التالية لأنها مصحّحة أو معتمدة: {locked_codes}", **dup_info}
    for r in dup_info["duplicate_envelopes"]:
        env_obj = ExamPrintEnvelope.objects.filter(pk=r["envelope_id"], is_deleted=False).first()
        if env_obj:
            rep_code, rep_payload = replace_fn(exam, env_obj)
            if rep_code != 200:
                return rep_code, rep_payload
            replaced_info["replaced_sheets"] += int(rep_payload.get("replaced_sheets", 0))
            replaced_info["replaced_batch_ids"].extend(rep_payload.get("replaced_batch_ids", []))
    return None
