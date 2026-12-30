"""Bulk atomic file-move & database persistence for pre-decoded OMR scan batches."""

from __future__ import annotations

import shutil
import time
from pathlib import Path
from typing import Any

from django.conf import settings
from django.db import transaction
from django.db.models import Q

from exams.models.Exam import Exam
from exams.models.ExamPrintEnvelope import ExamPrintEnvelope
from omr.models.OMRQuarantineItem import OMRQuarantineItem
from omr.services.archive_path_service import (
    get_archive_root,
    resolve_exam_archive_root,
    resolve_quarantine_dir,
    resolve_sheet_archive_dir,
    to_relative_archive_path,
)
from omr.services.scan_parallel_runner import (
    extract_page_number,
    move_file_atomic,
    preload_exam_routing_cache,
    route_predecoded_sheet,
)
from submissions.models.Submission import Submission
from submissions.models.SubmissionBatch import SubmissionBatch

_LOCKED_REPLACE_ENV_STATUSES = ("grading", "graded", "grading_approved", "review_approved")
_LOCKED_REPLACE_SUB_STATUSES = (
    Submission.Status.COMPLETED,
    Submission.Status.NEEDS_REVIEW,
    Submission.Status.REVIEWED,
)


def _safe_unlink_relative(rel_path: str) -> None:
    if not rel_path:
        return
    media_root = Path(getattr(settings, "MEDIA_ROOT", ".") or ".").resolve()
    arch_root = get_archive_root().resolve()
    for base in (media_root, arch_root):
        try:
            candidate = (base / rel_path).resolve()
            candidate.relative_to(base)
            if candidate.is_file():
                candidate.unlink()
                return
        except (ValueError, OSError):
            continue


def check_envelope_replaceable(envelope: ExamPrintEnvelope) -> tuple[int, dict[str, Any]] | None:
    """Return `(409, error_payload)` if envelope is graded/approved and cannot be replaced."""
    if envelope.status in _LOCKED_REPLACE_ENV_STATUSES:
        return 409, {
            "success": False,
            "code": "ENVELOPE_ALREADY_GRADED",
            "message": "لا يمكن استبدال النسخة الخام لمظروف تم تصحيحه أو اعتماده — يجب الرجوع للجهة المختصة أولاً.",
        }
    existing_subs = Submission._base_manager.filter(envelope=envelope)
    if existing_subs.filter(status__in=_LOCKED_REPLACE_SUB_STATUSES).exists() or existing_subs.filter(total_score__isnull=False).exists():
        return 409, {
            "success": False,
            "code": "ENVELOPE_ALREADY_GRADED",
            "message": "يحتوي هذا المظروف على أوراق مصححة بالفعل — لا يُسمح باستبدال النسخة الخام فوق نتائج التصحيح.",
        }
    return None


def replace_envelope_raw_scan(
    exam: Exam,
    envelope: ExamPrintEnvelope,
    *,
    extra_shas: set[str] | None = None,
) -> tuple[int, dict[str, Any]]:
    """Safely clear an ungraded envelope's previous raw archive & stale duplicate rows before re-upload."""
    locked_err = check_envelope_replaceable(envelope)
    if locked_err is not None:
        return locked_err

    existing_subs = Submission._base_manager.filter(envelope=envelope)
    old_sub_paths = list(existing_subs.values_list("archive_path", flat=True))
    stale_shas = {s for s in existing_subs.values_list("file_sha256", flat=True) if s}
    if extra_shas:
        stale_shas.update(s for s in extra_shas if s)

    q_filter = Q(expected_envelope=envelope) | Q(resolved_registration__envelope_id=envelope.id)
    if stale_shas:
        q_filter |= Q(exam=exam, reason=OMRQuarantineItem.Reason.DUPLICATE_FILE, file_sha256__in=stale_shas)
    old_q_qs = OMRQuarantineItem._base_manager.filter(q_filter)

    old_batch_ids = sorted(
        {int(bid) for bid in existing_subs.values_list("batch_id", flat=True) if bid is not None}
        | {int(bid) for bid in old_q_qs.values_list("batch_id", flat=True) if bid is not None}
    )
    old_q_paths = list(old_q_qs.values_list("stored_path", flat=True))
    replaced_sheets = existing_subs.filter(is_deleted=False).count()

    with transaction.atomic():
        existing_subs.delete()
        old_q_qs.delete()
        envelope.status = ExamPrintEnvelope.Status.RECEIVED_FOR_GRADING
        envelope.save(update_fields=["status"])

    for rp in old_sub_paths + old_q_paths:
        _safe_unlink_relative(rp)

    raw_root = (resolve_exam_archive_root(exam) / "_raw_batches").resolve()
    removed_batches: list[int] = []
    if raw_root.exists():
        env_code = str(envelope.envelope_code or "")
        for bid in old_batch_ids:
            # Remove only raw batch folders created exclusively for this envelope.
            batch_obj = SubmissionBatch.objects.filter(pk=bid, envelope_id=envelope.id, intake_mode=SubmissionBatch.IntakeMode.BY_ENVELOPE).first()
            if batch_obj is None:
                continue
            for folder in raw_root.glob(f"*_b{bid}"):
                if folder.is_dir() and env_code and env_code in folder.name:
                    try:
                        folder.resolve().relative_to(raw_root)
                        shutil.rmtree(folder)
                        removed_batches.append(bid)
                    except (ValueError, OSError):
                        continue

    return 200, {
        "replaced_sheets": replaced_sheets,
        "replaced_batch_ids": removed_batches or old_batch_ids,
    }


def persist_predecoded_batch(
    *,
    exam: Exam,
    batch: SubmissionBatch,
    items: list[dict[str, Any]],
    expected_envelope: ExamPrintEnvelope | None,
    mode: str,
    on_progress: Any = None,
) -> dict[str, Any]:
    """Route pre-decoded worker items in memory, move files atomically & bulk-insert rows."""
    t_db = time.perf_counter()
    cache = preload_exam_routing_cache(exam, items=items)
    total_items = len(items)
    archived_count = 0
    quarantined_count = 0
    pending_quarantined_count = 0
    cover_count = 0
    blank_count = 0
    reason_counts: dict[str, int] = {}
    env_deltas: dict[int, dict[str, int]] = {}
    touched_envelopes: dict[int, ExamPrintEnvelope] = {}
    if expected_envelope is not None:
        touched_envelopes[expected_envelope.id] = expected_envelope

    subs_to_create: list[Submission] = []
    qs_to_create: list[OMRQuarantineItem] = []

    for seq_idx, item in enumerate(items, start=1):
        page_name = str(item.get("name") or f"page_{seq_idx}.jpg")
        sha = str(item.get("sha") or "")
        page_num = int(item.get("page_num") or extract_page_number(page_name, seq_idx))
        src_path = Path(item["path"]) if item.get("path") else None
        ext = src_path.suffix.lower() if src_path else (Path(page_name).suffix.lower() or ".jpg")
        decision = route_predecoded_sheet(item, cache=cache, expected_envelope=expected_envelope, intake_mode=mode)

        if decision["disposition"] == "archive" and src_path is not None and src_path.exists():
            reg = decision["registration"]
            env_obj = decision["envelope"] or expected_envelope
            target_dir = resolve_sheet_archive_dir(exam, envelope=env_obj, registration=reg, kind="raw")
            dest = move_file_atomic(src_path, target_dir, f"seat_{reg.seatNumber}_{sha[:8]}{ext}")
            rel_path = to_relative_archive_path(dest)
            subs_to_create.append(
                Submission(
                    batch=batch,
                    exam=exam,
                    exam_version=reg.examVersion,
                    registration=reg,
                    envelope=env_obj,
                    original_image=rel_path,
                    archive_path=rel_path,
                    source_filename=page_name,
                    source_page_number=page_num,
                    file_sha256=sha,
                    status=Submission.Status.ARCHIVED,
                    current_engine="scan_archive",
                    layout_result={"qr": decision["detected_qr"], "seat_number": reg.seatNumber},
                )
            )
            if sha:
                cache["sub_shas"][sha] = {
                    "batch_id": str(batch.id),
                    "qr": decision["detected_qr"],
                    "seat_number": str(reg.seatNumber or ""),
                    "envelope_code": env_obj.envelope_code if env_obj else "",
                }
            cache["archived_reg_ids"].add(int(reg.id))
            archived_count += 1
            if env_obj is not None:
                touched_envelopes[env_obj.id] = env_obj
                ed = env_deltas.setdefault(int(env_obj.id), {"archived": 0, "quarantined": 0})
                ed["archived"] += 1
        else:
            reason = decision["reason"] or OMRQuarantineItem.Reason.UNREADABLE_QR
            is_cover = bool(decision.get("is_envelope_cover"))
            q_dir = resolve_quarantine_dir(exam, reason)
            if src_path is not None and src_path.exists():
                dest = move_file_atomic(src_path, q_dir, f"b{batch.id}_p{seq_idx:04d}_{sha[:8]}{ext}")
                rel_path = to_relative_archive_path(dest)
            else:
                rel_path = ""
            status = OMRQuarantineItem.Status.DISCARDED if is_cover else OMRQuarantineItem.Status.PENDING
            qs_to_create.append(
                OMRQuarantineItem(
                    exam=exam,
                    batch=batch,
                    expected_envelope=expected_envelope or decision["envelope"],
                    resolved_registration=decision["registration"],
                    reason=reason,
                    status=status,
                    detected_qr=decision["detected_qr"],
                    detected_seat=decision["detected_seat"],
                    detected_subject_code=decision["detected_subject_code"],
                    detected_model_code=decision["detected_model_code"],
                    source_filename=page_name,
                    source_page_number=page_num,
                    file_sha256=sha,
                    stored_path=rel_path,
                    details=decision["details"],
                )
            )
            if sha and status == OMRQuarantineItem.Status.PENDING:
                cache["q_shas"][sha] = {
                    "batch_id": str(batch.id),
                    "detected_qr": decision["detected_qr"],
                    "detected_seat": decision["detected_seat"],
                }
            if is_cover:
                cover_count += 1
            else:
                quarantined_count += 1
                pending_quarantined_count += 1
                if reason == OMRQuarantineItem.Reason.BLANK_PAGE:
                    blank_count += 1
                reason_counts[reason] = reason_counts.get(reason, 0) + 1
                q_env = expected_envelope or decision["envelope"]
                if q_env is not None:
                    ed = env_deltas.setdefault(int(q_env.id), {"archived": 0, "quarantined": 0})
                    ed["quarantined"] += 1
        if on_progress and (seq_idx % 15 == 0 or seq_idx == total_items):
            on_progress(done=seq_idx, total=total_items, archived_count=archived_count, quarantined_count=pending_quarantined_count, cover_count=cover_count, blank_count=blank_count, env_deltas=env_deltas)

    with transaction.atomic():
        if subs_to_create:
            Submission.objects.bulk_create(subs_to_create, batch_size=500)
        if qs_to_create:
            OMRQuarantineItem.objects.bulk_create(qs_to_create, batch_size=500)

    return {
        "archived_count": archived_count,
        "quarantined_count": quarantined_count,
        "pending_quarantined_count": pending_quarantined_count,
        "cover_count": cover_count,
        "blank_count": blank_count,
        "reason_counts": reason_counts,
        "touched_envelopes": touched_envelopes,
        "db_seconds": time.perf_counter() - t_db,
    }
