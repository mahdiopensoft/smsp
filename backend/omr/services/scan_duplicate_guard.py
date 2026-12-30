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
            or (fallback_ctrs.get(eid, (None, "", ""))[1] if fallback_ctrs.get(eid) else "")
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
    new_total = max(0, len(batch_shas) - dup_total)
    replaceable_count = sum(1 for r in dup_rows if not r["is_locked"])
    return {
        "duplicate_envelopes": dup_rows,
        "duplicate_sheets_count": dup_total,
        "new_sheets_count": new_total,
        "replaceable_envelopes_count": replaceable_count,
        "can_replace_all": bool(dup_rows) and replaceable_count == len(dup_rows),
        "can_replace_some": replaceable_count > 0,
        "can_skip_and_continue": new_total > 0,
    }


def replace_selected_envelopes_and_filter(
    *,
    exam: Exam,
    items: list[dict[str, Any]],
    target_env_ids: set[int],
    replaced_info: dict[str, Any],
    replace_fn: Any,
) -> tuple[int, dict[str, Any]] | None:
    """Replace only selected unlocked duplicate envelopes; keep new + replaced sheets, skip the rest."""
    dup_info = inspect_duplicate_envelopes(exam, items)
    dup_rows = dup_info["duplicate_envelopes"]
    if not dup_rows:
        return None
    dup_by_id = {int(r["envelope_id"]): r for r in dup_rows}
    chosen_ids = {int(x) for x in target_env_ids if int(x) in dup_by_id}
    if not chosen_ids:
        return 400, {"success": False, "code": "NO_ENVELOPES_SELECTED", "message": "يرجى تحديد مظروف واحد قابل للاستبدال على الأقل."}

    locked_chosen = [dup_by_id[eid]["envelope_code"] for eid in sorted(chosen_ids) if dup_by_id[eid]["is_locked"]]
    if locked_chosen:
        return 409, {
            "success": False,
            "code": "ENVELOPE_ALREADY_GRADED",
            "message": f"لا يمكن استبدال المظاريف المقفلة التالية: {'، '.join(locked_chosen)}",
            **dup_info,
        }

    # Map duplicate SHA -> envelope_id BEFORE deleting selected envelopes so unselected duplicates are skipped cleanly.
    candidate_shas = {str(it.get("sha") or "") for it in items if it.get("ok") and not it.get("is_blank") and it.get("sha")}
    sha_to_env = dict(
        Submission.objects.filter(exam=exam, file_sha256__in=candidate_shas, is_deleted=False, envelope_id__isnull=False)
        .values_list("file_sha256", "envelope_id")
    )
    skip_shas = {sha for sha, eid in sha_to_env.items() if int(eid) not in chosen_ids}
    selected_shas = {sha for sha, eid in sha_to_env.items() if int(eid) in chosen_ids}

    for eid in sorted(chosen_ids):
        env_obj = ExamPrintEnvelope.objects.filter(pk=eid, is_deleted=False).first()
        if env_obj:
            rep_code, rep_payload = replace_fn(exam, env_obj, extra_shas=selected_shas)
            if rep_code != 200:
                return rep_code, rep_payload
            replaced_info["replaced_sheets"] = int(replaced_info.get("replaced_sheets", 0)) + int(rep_payload.get("replaced_sheets", 0))
            replaced_info.setdefault("replaced_batch_ids", []).extend(rep_payload.get("replaced_batch_ids", []))

    kept: list[dict[str, Any]] = []
    skipped = 0
    for it in items:
        sha = str(it.get("sha") or "")
        if it.get("ok") and not it.get("is_blank") and sha in skip_shas:
            skipped += 1
            continue
        kept.append(it)
    items[:] = kept
    replaced_info["skipped_count"] = skipped
    replaced_info["skipped_envelopes"] = [r for r in dup_rows if int(r["envelope_id"]) not in chosen_ids]
    replaced_info["replaced_envelopes"] = [r for r in dup_rows if int(r["envelope_id"]) in chosen_ids]
    return None


def filter_out_duplicate_items(
    exam: Exam,
    items: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Exclude pages whose SHA-256 already exists in archived `Submission` rows (keeps all new sheets)."""
    dup_info = inspect_duplicate_envelopes(exam, items)
    if not dup_info["duplicate_envelopes"]:
        return items, {"skipped_count": 0, "skipped_envelopes": []}

    candidate_shas = {
        str(it.get("sha") or "")
        for it in items
        if it.get("ok") and not it.get("is_blank") and it.get("sha")
    }
    existing_shas = set(
        Submission.objects.filter(exam=exam, file_sha256__in=candidate_shas, is_deleted=False, envelope_id__isnull=False)
        .values_list("file_sha256", flat=True)
    )
    kept: list[dict[str, Any]] = []
    skipped = 0
    for it in items:
        sha = str(it.get("sha") or "")
        if it.get("ok") and not it.get("is_blank") and sha and sha in existing_shas:
            skipped += 1
            continue
        kept.append(it)
    return kept, {"skipped_count": skipped, "skipped_envelopes": dup_info["duplicate_envelopes"]}


def resolve_auto_qr_duplicates(
    *,
    exam: Exam,
    items: list[dict[str, Any]],
    replace_existing: bool,
    replaced_info: dict[str, Any],
    replace_fn: Any,
    skip_duplicates: bool = False,
) -> tuple[int, dict[str, Any]] | None:
    """Return `(200/409, payload)` to pause/abort before quarantine, or `None` to proceed."""
    dup_info = inspect_duplicate_envelopes(exam, items)
    if not dup_info["duplicate_envelopes"]:
        return None
    if skip_duplicates:
        kept, skip_meta = filter_out_duplicate_items(exam, items)
        items[:] = kept
        replaced_info["skipped_count"] = int(skip_meta["skipped_count"])
        replaced_info["skipped_envelopes"] = skip_meta["skipped_envelopes"]
        return None
    if not replace_existing:
        n_env, n_dup, n_new = len(dup_info["duplicate_envelopes"]), dup_info["duplicate_sheets_count"], dup_info["new_sheets_count"]
        if dup_info["can_replace_all"]:
            tail = "يمكنك استبدال نسخها الخام أو تخطي المكرر وأرشفة الأوراق الجديدة فقط." if n_new > 0 else "هل تريد استبدال نسخها الخام وإعادة الفرز بالكامل؟"
        else:
            tail = (
                f"بعض المظاريف مصحّحة/مقفلة ولا يُسمح باستبدالها، لكن يمكنك تخطي المكرر وأرشفة ({n_new}) ورقة جديدة فوراً."
                if n_new > 0
                else "بعض المظاريف مصحّحة أو معتمدة ولا يُسمح باستبدالها."
            )
        # Return HTTP 200 so the shared axios error interceptor does not stack a raw JSON alert behind our confirm dialog
        return 200, {
            "success": False,
            "requires_confirmation": True,
            "code": "DUPLICATE_ENVELOPES_DETECTED",
            "message": f"تم اكتشاف ({n_env}) مظاريف سبق أرشفتها ({n_dup} ورقة مكررة). {tail}",
            **dup_info,
        }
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
