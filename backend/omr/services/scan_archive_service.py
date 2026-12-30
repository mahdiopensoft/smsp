"""Scan-only ingestion & hierarchical archive organizer (`scan_only`, no grading)."""

from __future__ import annotations

import logging
import time
from typing import Any

from django.utils import timezone

from academic.models.schools.ExamCenter import ExamCenter
from exams.models.Exam import Exam
from exams.models.ExamPrintEnvelope import ExamPrintEnvelope
from omr.models.OMRQuarantineItem import OMRQuarantineItem
from omr.services.archive_path_service import (
    resolve_exam_archive_root,
    resolve_raw_batch_dir,
    save_bytes_atomic,
    to_relative_archive_path,
    write_envelope_manifest,
)
from omr.services.envelope_receipt_service import RECEIVED_ENVELOPE_STATUSES
from omr.services.scan_batch_persist import check_envelope_replaceable, persist_predecoded_batch, replace_envelope_raw_scan
from omr.services.scan_duplicate_guard import resolve_auto_qr_duplicates
from omr.services.scan_parallel_runner import run_parallel_scan_extraction
from submissions.models.Submission import Submission
from submissions.models.SubmissionBatch import SubmissionBatch

logger = logging.getLogger("omr.scan_archive")


def _authed_user(user):
    return user if (user and getattr(user, "is_authenticated", False)) else None


def sync_envelope_scan_status(envelope: ExamPrintEnvelope, *, allow_auto_complete: bool | None = None) -> dict[str, Any]:
    """Update envelope status (`received_for_grading` -> `scanning` -> `scanned`) & manifest."""
    if allow_auto_complete is None:
        from omr.config import load_global_scoring_policy

        allow_auto_complete = not bool(load_global_scoring_policy().get("require_manual_scan_approval", True))
    archived_cnt = Submission.objects.filter(envelope=envelope, is_deleted=False).count()
    pending_q = OMRQuarantineItem.objects.filter(
        expected_envelope=envelope,
        status=OMRQuarantineItem.Status.PENDING,
        is_deleted=False,
    ).count()
    expected = (
        int(envelope.received_sheets_count)
        if envelope.received_sheets_count is not None
        else int(envelope.students_count or 0)
    )

    new_status = envelope.status
    if envelope.status in (
        ExamPrintEnvelope.Status.RECEIVED_FOR_GRADING,
        ExamPrintEnvelope.Status.SCANNING,
    ):
        if archived_cnt > 0:
            if allow_auto_complete and expected > 0 and archived_cnt >= expected and pending_q == 0:
                new_status = ExamPrintEnvelope.Status.SCANNED
            else:
                new_status = ExamPrintEnvelope.Status.SCANNING

    if new_status != envelope.status:
        envelope.status = new_status
        envelope.save(update_fields=["status"])

    manifest_path = write_envelope_manifest(envelope)
    return {
        "envelope_id": envelope.id,
        "envelope_code": envelope.envelope_code,
        "status": envelope.status,
        "archived_count": archived_cnt,
        "expected_sheets": expected,
        "pending_quarantine": pending_q,
        "manifest_path": to_relative_archive_path(manifest_path),
    }


def close_envelope_scanning(
    envelope: ExamPrintEnvelope,
    *,
    notes: str = "",
    user=None,
) -> tuple[int, dict[str, Any]]:
    """Manually mark an envelope `scanned` when counts differ, requiring a documented reason."""
    if envelope.status not in (
        ExamPrintEnvelope.Status.RECEIVED_FOR_GRADING,
        ExamPrintEnvelope.Status.SCANNING,
        ExamPrintEnvelope.Status.SCANNED,
    ):
        return 400, {
            "success": False,
            "code": "ENVELOPE_NOT_RECEIVED",
            "message": "لا يمكن إغلاق سحب مظروف لم يُعتمد استلامه بعد.",
        }

    archived_cnt = Submission.objects.filter(envelope=envelope, is_deleted=False).count()
    pending_q = OMRQuarantineItem.objects.filter(
        expected_envelope=envelope,
        status=OMRQuarantineItem.Status.PENDING,
        is_deleted=False,
    ).count()
    expected = (
        int(envelope.received_sheets_count)
        if envelope.received_sheets_count is not None
        else int(envelope.students_count or 0)
    )
    clean_notes = (notes or "").strip()
    if pending_q > 0:
        return 400, {
            "success": False,
            "code": "QUARANTINE_PENDING",
            "message": (
                f"لا يمكن إغلاق سحب المظروف مع وجود ({pending_q}) أوراق معلّقة في صندوق العزل. "
                "يجب حسم جميع الأوراق المعزولة أولاً."
            ),
        }
    if archived_cnt < expected:
        remaining = expected - archived_cnt
        return 400, {
            "success": False,
            "code": "ENVELOPE_INCOMPLETE",
            "message": (
                f"لا يمكن إغلاق سحب المظروف قبل اكتمال جميع الأوراق المستلمة: "
                f"المؤرشف ({archived_cnt}) من أصل ({expected}) — المتبقي ({remaining}) ورقة."
            ),
        }

    from omr.services.scan_center_close_service import check_sequential_envelope_gate

    seq_ok, seq_msg = check_sequential_envelope_gate(envelope)
    if not seq_ok:
        return 400, {"success": False, "code": "SEQUENTIAL_ORDER_REQUIRED", "message": seq_msg}

    envelope.status = ExamPrintEnvelope.Status.SCANNED
    if clean_notes:
        existing = (envelope.receipt_notes or "").strip()
        stamp = timezone.now().strftime("%Y-%m-%d %H:%M")
        who = getattr(_authed_user(user), "username", "") or "system"
        line = f"[إغلاق سحب يدوي {stamp} - {who}] {clean_notes}"
        envelope.receipt_notes = f"{existing}\n{line}".strip() if existing else line
    envelope.save(update_fields=["status", "receipt_notes"])
    write_envelope_manifest(envelope, extra={"manually_closed": True, "close_notes": clean_notes})

    return 200, {
        "success": True,
        "message": f"تم إغلاق سحب المظروف ({envelope.envelope_code}) واعتماده جاهزاً لمرحلة التصحيح.",
        "envelope_status": envelope.status,
        "archived_count": archived_cnt,
        "expected_sheets": expected,
        "pending_quarantine": pending_q,
    }


def _save_raw_uploads(
    exam: Exam,
    batch_id: int,
    uploaded_files: list[Any],
    *,
    scope_label: str = "",
    batch_meta: dict[str, Any] | None = None,
) -> list[str]:
    """Snapshot original scanner PDFs/TIFFs/ZIPs under `_raw_batches/` for legal audit."""
    import json

    raw_dir = resolve_raw_batch_dir(exam, batch_id, scope_label=scope_label)
    saved: list[str] = []
    for idx, up in enumerate(uploaded_files, start=1):
        name = getattr(up, "name", "") or f"upload_{idx}.bin"
        try:
            up.seek(0)
            content = up.read()
            up.seek(0)
            if content:
                dest = save_bytes_atomic(raw_dir, f"{idx:02d}_{name}", content)
                saved.append(to_relative_archive_path(dest))
        except Exception as exc:
            logger.warning("Failed to archive raw upload %s: %s", name, exc)
    info = {"batch_id": batch_id, "scope": scope_label, "files": saved, "created_at": timezone.now().isoformat()}
    if batch_meta:
        info.update(batch_meta)
    save_bytes_atomic(raw_dir, "batch_info.json", json.dumps(info, ensure_ascii=False, indent=2).encode("utf-8"))
    return saved


def ingest_scan_batch(
    exam: Exam,
    uploaded_files: list[Any],
    *,
    intake_mode: str = "auto_qr_sort",
    envelope: ExamPrintEnvelope | None = None,
    center_id: int | None = None,
    dpi: int = 220,
    user=None,
    source_label: str = "web_scan_archive",
    replace_existing: bool = False,
    skip_duplicates: bool = False,
) -> tuple[int, dict[str, Any]]:
    """Extract, QR-route, and archive scanned sheets without triggering grading."""
    if not uploaded_files:
        return 400, {"success": False, "code": "NO_FILES", "message": "لم يتم اختيار أي ملفات للرفع."}

    valid_modes = {c.value for c in SubmissionBatch.IntakeMode}
    mode = intake_mode if intake_mode in valid_modes else SubmissionBatch.IntakeMode.AUTO_QR_SORT

    if mode == SubmissionBatch.IntakeMode.BY_ENVELOPE:
        if envelope is None:
            return 400, {"success": False, "code": "ENVELOPE_REQUIRED", "message": "يجب تحديد المظروف أولاً عند السحب بنمط المظروف."}
        if envelope.exam_id != exam.id:
            return 400, {"success": False, "code": "WRONG_EXAM_ENVELOPE", "message": "المظروف المحدد يتبع اختباراً آخر."}
        if envelope.status not in RECEIVED_ENVELOPE_STATUSES:
            return 400, {"success": False, "code": "ENVELOPE_NOT_RECEIVED", "message": "لا يمكن سحب أوراق مظروف لم يُعتمد استلامه بعد."}
    else:
        has_received = ExamPrintEnvelope.objects.filter(
            exam=exam,
            status__in=RECEIVED_ENVELOPE_STATUSES,
            is_deleted=False,
        ).exists()
        if not has_received:
            return 400, {
                "success": False,
                "code": "NO_RECEIVED_ENVELOPES",
                "message": "لا توجد مظاريف معتمد استلامها لهذا الاختبار بعد — يرجى اعتماد الاستلام من شاشة الاستلام والتجهيز أولاً.",
            }

    replaced_info: dict[str, Any] = {"replaced_sheets": 0, "replaced_batch_ids": []}
    if replace_existing and mode == SubmissionBatch.IntakeMode.BY_ENVELOPE and envelope is not None:
        locked_err = check_envelope_replaceable(envelope)
        if locked_err is not None:
            return locked_err

    center = ExamCenter.objects.filter(id=center_id).first() if center_id else (envelope.exam_center if envelope else None)
    authed = _authed_user(user)
    stamp = timezone.now().strftime("%Y-%m-%d %H:%M")
    batch_name = (
        f"أرشفة {envelope.envelope_code} ({stamp})"
        if (mode == SubmissionBatch.IntakeMode.BY_ENVELOPE and envelope)
        else f"أرشفة فرز آلي ({stamp})"
    )
    batch = SubmissionBatch.objects.create(
        name=batch_name,
        exam=exam,
        exam_center=center,
        envelope=envelope,
        uploaded_by=authed,
        intake_mode=mode,
        stage=SubmissionBatch.Stage.SCAN_ONLY,
        archive_root_path=to_relative_archive_path(resolve_exam_archive_root(exam)),
        status=SubmissionBatch.Status.PROCESSING,
        notes=f"source={source_label}",
    )

    scope_tag = (
        envelope.envelope_code
        if (mode == SubmissionBatch.IntakeMode.BY_ENVELOPE and envelope)
        else ("HOTFOLDER" if mode == SubmissionBatch.IntakeMode.HOTFOLDER else "AUTO")
    )
    _save_raw_uploads(
        exam,
        batch.id,
        uploaded_files,
        scope_label=scope_tag,
        batch_meta={
            "exam_id": exam.id,
            "intake_mode": mode,
            "envelope_code": envelope.envelope_code if envelope else "",
            "uploaded_by": getattr(authed, "username", "") if authed else "",
            "source_label": source_label,
            "replaced_previous_batches": replaced_info["replaced_batch_ids"],
            "replaced_previous_sheets": replaced_info["replaced_sheets"],
        },
    )
    t_wall = time.perf_counter()
    try:
        items, rejected, scan_metrics = run_parallel_scan_extraction(uploaded_files, dpi=dpi)
    except Exception as exc:
        logger.exception("Parallel scan extraction failed for batch %s", batch.id)
        batch.status = SubmissionBatch.Status.FAILED
        batch.notes = f"{batch.notes}; error={exc}"
        batch.save(update_fields=["status", "notes"])
        return 500, {
            "success": False,
            "code": "PARALLEL_SCAN_FAILED",
            "message": f"تعذر تنفيذ المسح المتوازي للدفعة: {exc}",
            "batch_id": batch.id,
        }

    tmp_ctx = scan_metrics.pop("_tmp_ctx", None)
    if mode == SubmissionBatch.IntakeMode.AUTO_QR_SORT:
        dup_err = resolve_auto_qr_duplicates(
            exam=exam, items=items, replace_existing=replace_existing,
            skip_duplicates=skip_duplicates,
            replaced_info=replaced_info, replace_fn=replace_envelope_raw_scan,
        )
        if dup_err is not None:
            if tmp_ctx is not None:
                tmp_ctx.cleanup()
            batch.delete()
            return dup_err
    elif replace_existing and mode == SubmissionBatch.IntakeMode.BY_ENVELOPE and envelope is not None and any(it.get("ok") for it in items):
        batch_shas = {str(it.get("sha") or "") for it in items if it.get("sha")}
        rep_code, rep_payload = replace_envelope_raw_scan(exam, envelope, extra_shas=batch_shas)
        if rep_code != 200:
            if tmp_ctx is not None:
                tmp_ctx.cleanup()
            batch.delete()
            return rep_code, rep_payload
        replaced_info = rep_payload
    try:
        persisted = persist_predecoded_batch(
            exam=exam,
            batch=batch,
            items=items,
            expected_envelope=envelope,
            mode=mode,
        )
    finally:
        if tmp_ctx is not None:
            tmp_ctx.cleanup()

    archived_count = persisted["archived_count"]
    pending_quarantined_count = persisted["pending_quarantined_count"]
    cover_count = persisted["cover_count"]
    blank_count = persisted["blank_count"]
    reason_counts = persisted["reason_counts"]
    touched_envelopes = persisted["touched_envelopes"]
    db_s = persisted["db_seconds"]

    total_extracted = len(items)
    batch.total_papers = total_extracted
    batch.processed_papers = archived_count
    batch.quarantined_papers = pending_quarantined_count
    batch.blank_papers = blank_count
    batch.failed_papers = len(rejected)
    if archived_count == 0 and (pending_quarantined_count == 0 or len(rejected) > 0) and total_extracted == 0:
        batch.status = SubmissionBatch.Status.FAILED
    elif pending_quarantined_count > 0 or rejected:
        batch.status = SubmissionBatch.Status.PARTIALLY_COMPLETED
    else:
        batch.status = SubmissionBatch.Status.COMPLETED
    batch.save(
        update_fields=[
            "total_papers",
            "processed_papers",
            "quarantined_papers",
            "blank_papers",
            "failed_papers",
            "status",
        ]
    )

    envelope_updates = [sync_envelope_scan_status(env_obj) for env_obj in touched_envelopes.values()]
    wall_s = time.perf_counter() - t_wall
    metrics = {
        **scan_metrics,
        "db_seconds": round(db_s, 3),
        "wall_seconds": round(wall_s, 3),
        "pages_per_sec": round(total_extracted / wall_s, 2) if wall_s > 0 else 0.0,
    }
    http_code = 400 if batch.status == SubmissionBatch.Status.FAILED else 200
    cover_note = f" وفُصل ({cover_count}) غلاف/تقرير مظروف تلقائياً." if cover_count > 0 else ""
    if http_code == 400:
        msg = f"تعذر استخراج أي صفحات صالحة من الملفات المرفوعة ({len(rejected)} مرفوض)."
    elif pending_quarantined_count > 0:
        msg = (
            f"تم فرز وأرشفة ({archived_count}) ورقة، وعزل ({pending_quarantined_count}) صفحة للمراجعة "
            f"(منها {blank_count} فارغة) خلال {wall_s:.2f} ثانية.{cover_note}"
        )
    else:
        msg = f"تم فرز وأرشفة ({archived_count}) ورقة بنجاح خلال {wall_s:.2f} ثانية.{cover_note}"
    return http_code, {
        "success": http_code == 200,
        "message": msg,
        "batch_id": batch.id,
        "batch_status": batch.status,
        "intake_mode": mode,
        "total_extracted": total_extracted,
        "archived_count": archived_count,
        "quarantined_count": pending_quarantined_count,
        "pending_quarantined_count": pending_quarantined_count,
        "cover_count": cover_count,
        "blank_count": blank_count,
        "reason_counts": reason_counts,
        "rejected_files": rejected,
        "envelopes": envelope_updates,
        "metrics": metrics,
        "replaced_previous_count": replaced_info["replaced_sheets"],
        "replaced_previous_batches": replaced_info["replaced_batch_ids"],
    }
