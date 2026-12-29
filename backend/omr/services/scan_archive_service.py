"""Scan-only ingestion & hierarchical archive organizer (`scan_only`, no grading)."""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any

from django.db import transaction
from django.utils import timezone

from academic.models.schools.ExamCenter import ExamCenter
from exams.models.Exam import Exam
from exams.models.ExamPrintEnvelope import ExamPrintEnvelope
from omr.models.OMRQuarantineItem import OMRQuarantineItem
from omr.services.archive_path_service import (
    compute_sha256,
    resolve_exam_archive_root,
    resolve_quarantine_dir,
    resolve_raw_batch_dir,
    resolve_sheet_archive_dir,
    save_bytes_atomic,
    to_relative_archive_path,
    write_envelope_manifest,
)
from omr.services.batch.extraction import extract_uploads_with_report
from omr.services.envelope_receipt_service import RECEIVED_ENVELOPE_STATUSES
from omr.services.sheet_qr_router import route_scanned_sheet
from submissions.models.Submission import Submission
from submissions.models.SubmissionBatch import SubmissionBatch

logger = logging.getLogger("omr.scan_archive")
_PAGE_SUFFIX_RE = re.compile(r"_page_(\d+)\.[A-Za-z0-9]+$", re.IGNORECASE)


def _extract_page_number(filename: str, fallback: int) -> int:
    match = _PAGE_SUFFIX_RE.search(filename or "")
    return int(match.group(1)) if match else fallback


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
        },
    )
    outcome = extract_uploads_with_report(uploaded_files, dpi=dpi)
    extracted = outcome.images
    rejected = [r.to_dict() for r in outcome.rejected_files]

    archived_count = 0
    quarantined_count = 0
    blank_count = 0
    touched_envelopes: dict[int, ExamPrintEnvelope] = {}
    if envelope is not None:
        touched_envelopes[envelope.id] = envelope
    reason_counts: dict[str, int] = {}

    for seq_idx, (page_name, page_bytes) in enumerate(extracted, start=1):
        sha = compute_sha256(page_bytes)
        page_num = _extract_page_number(page_name, seq_idx)
        ext = Path(page_name).suffix.lower() or ".jpg"
        decision = route_scanned_sheet(
            exam=exam,
            image_bytes=page_bytes,
            file_sha256=sha,
            expected_envelope=envelope,
            intake_mode=mode,
        )

        if decision["disposition"] == "archive":
            reg = decision["registration"]
            env_obj = decision["envelope"] or envelope
            target_dir = resolve_sheet_archive_dir(exam, envelope=env_obj, registration=reg, kind="raw")
            dest = save_bytes_atomic(target_dir, f"seat_{reg.seatNumber}_{sha[:8]}{ext}", page_bytes)
            rel_path = to_relative_archive_path(dest)
            with transaction.atomic():
                Submission.objects.create(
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
            archived_count += 1
            if env_obj is not None:
                touched_envelopes[env_obj.id] = env_obj
        else:
            reason = decision["reason"] or OMRQuarantineItem.Reason.UNREADABLE_QR
            q_dir = resolve_quarantine_dir(exam, reason)
            dest = save_bytes_atomic(q_dir, f"b{batch.id}_p{seq_idx:04d}_{sha[:8]}{ext}", page_bytes)
            rel_path = to_relative_archive_path(dest)
            OMRQuarantineItem.objects.create(
                exam=exam,
                batch=batch,
                expected_envelope=envelope or decision["envelope"],
                resolved_registration=decision["registration"],
                reason=reason,
                status=OMRQuarantineItem.Status.PENDING,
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
            quarantined_count += 1
            if reason == OMRQuarantineItem.Reason.BLANK_PAGE:
                blank_count += 1
            reason_counts[reason] = reason_counts.get(reason, 0) + 1

    batch.total_papers = len(extracted)
    batch.processed_papers = archived_count
    batch.quarantined_papers = quarantined_count
    batch.blank_papers = blank_count
    batch.failed_papers = len(rejected)
    if archived_count == 0 and (quarantined_count == 0 or len(rejected) > 0) and len(extracted) == 0:
        batch.status = SubmissionBatch.Status.FAILED
    elif quarantined_count > 0 or rejected:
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
    http_code = 400 if batch.status == SubmissionBatch.Status.FAILED else 200
    msg = (
        f"تعذر استخراج أي صفحات صالحة من الملفات المرفوعة ({len(rejected)} مرفوض)."
        if http_code == 400
        else f"تم فرز وأرشفة ({archived_count}) ورقة، وعزل ({quarantined_count}) صفحة للمراجعة (منها {blank_count} فارغة)."
    )
    return http_code, {
        "success": http_code == 200,
        "message": msg,
        "batch_id": batch.id,
        "batch_status": batch.status,
        "intake_mode": mode,
        "total_extracted": len(extracted),
        "archived_count": archived_count,
        "quarantined_count": quarantined_count,
        "blank_count": blank_count,
        "reason_counts": reason_counts,
        "rejected_files": rejected,
        "envelopes": envelope_updates,
    }
