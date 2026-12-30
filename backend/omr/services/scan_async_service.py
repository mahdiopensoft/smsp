"""Background async scan ingestion & instant duplicate-resume service (`scan_archive`).

Eliminates double disk copies (saves raw uploads once under `_raw_batches/`), publishes real
progress + live hierarchy tree via the existing IPC/Redis progress store, and pauses cleanly
when duplicates are detected so the user can skip locked/duplicate sheets and archive all new
sheets in seconds without re-uploading or re-decoding QR codes.
"""

from __future__ import annotations

import errno
import json
import logging
import shutil
import threading
import time
from pathlib import Path
from typing import Any

from django.db import close_old_connections
from django.utils import timezone

from academic.models.schools.ExamCenter import ExamCenter
from exams.models.Exam import Exam
from exams.models.ExamPrintEnvelope import ExamPrintEnvelope
from omr.services.archive_path_service import (
    resolve_exam_archive_root,
    resolve_raw_batch_dir,
    save_bytes_atomic,
    to_relative_archive_path,
)
from omr.services.envelope_receipt_service import RECEIVED_ENVELOPE_STATUSES
from omr.services.scan_archive_service import sync_envelope_scan_status
from omr.services.scan_batch_persist import (
    check_envelope_replaceable,
    persist_predecoded_batch,
    replace_envelope_raw_scan,
)
from omr.services.scan_duplicate_guard import (
    inspect_duplicate_envelopes,
    replace_selected_envelopes_and_filter,
    resolve_auto_qr_duplicates,
)
from omr.services.scan_parallel_runner import run_parallel_scan_extraction
from omr.services.scan_progress_service import ScanProgressTracker
from submissions.models.SubmissionBatch import SubmissionBatch

logger = logging.getLogger("omr.scan_async")
MANIFEST_FILENAME = "predecoded_manifest.json"


def _authed_user(user):
    return user if (user and getattr(user, "is_authenticated", False)) else None


def _cleanup_work_root(work_root: str | None) -> None:
    if not work_root:
        return
    p = Path(work_root)
    if p.exists() and p.is_dir() and p.name.startswith("omr_scan_"):
        shutil.rmtree(p, ignore_errors=True)


def _find_batch_raw_dir(exam: Exam, batch_id: int) -> Path | None:
    raw_root = resolve_exam_archive_root(exam) / "_raw_batches"
    if not raw_root.exists():
        return None
    for folder in raw_root.glob(f"*_b{batch_id}"):
        if folder.is_dir():
            return folder
    return None


def _safe_rm_raw_dir(exam: Exam, raw_dir: Path | None) -> None:
    if not raw_dir or not raw_dir.exists() or not raw_dir.is_dir():
        return
    raw_root = (resolve_exam_archive_root(exam) / "_raw_batches").resolve()
    try:
        raw_dir.resolve().relative_to(raw_root)
        shutil.rmtree(raw_dir, ignore_errors=True)
    except ValueError:
        logger.warning("Refused to remove raw_dir outside _raw_batches: %s", raw_dir)


def _save_raw_once(
    exam: Exam,
    batch_id: int,
    uploaded_files: list[Any],
    *,
    scope_label: str,
    batch_meta: dict[str, Any],
) -> tuple[Path, list[tuple[str, Path]]]:
    raw_dir = resolve_raw_batch_dir(exam, batch_id, scope_label=scope_label)
    saved_rel: list[str] = []
    staged: list[tuple[str, Path]] = []
    for idx, up in enumerate(uploaded_files, start=1):
        name = getattr(up, "name", "") or f"upload_{idx}.bin"
        up.seek(0)
        content = up.read()
        if not content:
            continue
        dest = save_bytes_atomic(raw_dir, f"{idx:02d}_{name}", content)
        saved_rel.append(to_relative_archive_path(dest))
        staged.append((name, dest))
    info = {"batch_id": batch_id, "scope": scope_label, "files": saved_rel, "created_at": timezone.now().isoformat(), **batch_meta}
    save_bytes_atomic(raw_dir, "batch_info.json", json.dumps(info, ensure_ascii=False, indent=2).encode("utf-8"))
    return raw_dir, staged


def _finalize_batch_persist(
    *,
    exam: Exam,
    batch: SubmissionBatch,
    items: list[dict[str, Any]],
    rejected: list[dict[str, str]],
    scan_metrics: dict[str, Any],
    work_root: str | None,
    envelope: ExamPrintEnvelope | None,
    mode: str,
    replaced_info: dict[str, Any],
    tracker: ScanProgressTracker,
    t_wall: float,
) -> dict[str, Any]:
    tracker.set_phase("archiving", message=f"جاري فرز وأرشفة ({len(items)}) ورقة وبناء هيكل المجلدات...")
    try:
        persisted = persist_predecoded_batch(
            exam=exam,
            batch=batch,
            items=items,
            expected_envelope=envelope,
            mode=mode,
            on_progress=tracker.record_persist_progress,
        )
    finally:
        _cleanup_work_root(work_root)

    archived_count = persisted["archived_count"]
    pending_q = persisted["pending_quarantined_count"]
    cover_count = persisted["cover_count"]
    blank_count = persisted["blank_count"]
    skipped_count = int(replaced_info.get("skipped_count") or 0)
    total_extracted = len(items) + skipped_count

    batch.total_papers = total_extracted
    batch.processed_papers = archived_count
    batch.quarantined_papers = pending_q
    batch.blank_papers = blank_count
    batch.failed_papers = len(rejected)
    if archived_count == 0 and skipped_count == 0 and total_extracted == 0:
        batch.status = SubmissionBatch.Status.FAILED
    elif pending_q > 0 or rejected:
        batch.status = SubmissionBatch.Status.PARTIALLY_COMPLETED
    else:
        batch.status = SubmissionBatch.Status.COMPLETED
    batch.save(update_fields=["total_papers", "processed_papers", "quarantined_papers", "blank_papers", "failed_papers", "status"])

    envelope_updates = [sync_envelope_scan_status(e) for e in persisted["touched_envelopes"].values()]
    wall_s = time.perf_counter() - t_wall
    parts = [f"تم فرز وأرشفة ({archived_count}) ورقة"]
    if skipped_count > 0:
        parts.append(f"تخطي ({skipped_count}) ورقة مكررة/مقفلة")
    if pending_q > 0:
        parts.append(f"عزل ({pending_q}) صفحة (منها {blank_count} فارغة)")
    cover_note = f" وفُصل ({cover_count}) غلاف تلقائياً." if cover_count > 0 else "."
    msg = "، و".join(parts) + f" خلال {wall_s:.2f} ثانية{cover_note}"
    if batch.status == SubmissionBatch.Status.FAILED:
        msg = f"تعذر استخراج أي صفحات صالحة من الملفات المرفوعة ({len(rejected)} مرفوض)."

    result = {
        "success": batch.status != SubmissionBatch.Status.FAILED,
        "message": msg,
        "batch_id": batch.id,
        "batch_status": batch.status,
        "intake_mode": mode,
        "total_extracted": total_extracted,
        "archived_count": archived_count,
        "quarantined_count": pending_q,
        "pending_quarantined_count": pending_q,
        "skipped_count": skipped_count,
        "cover_count": cover_count,
        "blank_count": blank_count,
        "reason_counts": persisted["reason_counts"],
        "rejected_files": rejected,
        "envelopes": envelope_updates,
        "metrics": {**scan_metrics, "db_seconds": round(persisted["db_seconds"], 3), "wall_seconds": round(wall_s, 3), "pages_per_sec": round(total_extracted / wall_s, 2) if wall_s > 0 else 0.0},
        "replaced_previous_count": int(replaced_info.get("replaced_sheets") or 0),
        "replaced_previous_batches": list(replaced_info.get("replaced_batch_ids") or []),
    }
    tracker.finish(status=batch.status, message=msg, result=result, batch_id=batch.id)
    return result


def _run_extraction_thread(
    *, exam_id: int, batch_id: int, raw_dir: Path, staged_files: list[tuple[str, Path]],
    envelope_id: int | None, mode: str, dpi: int, replace_existing: bool,
    skip_duplicates: bool, tracker: ScanProgressTracker,
) -> None:
    close_old_connections()
    t_wall = time.perf_counter()
    work_root: str | None = None
    try:
        exam = Exam.objects.get(pk=exam_id)
        batch = SubmissionBatch.objects.get(pk=batch_id)
        envelope = ExamPrintEnvelope.objects.filter(pk=envelope_id, is_deleted=False).first() if envelope_id else None
        tracker.set_phase("extracting_qr", message="جاري استخراج الصفحات وقراءة رمز QR بالتوازي...")

        items, rejected, scan_metrics = run_parallel_scan_extraction(
            [],
            dpi=dpi,
            staged_disk_files=staged_files,
            progress_callback=tracker.update_extraction,
            keep_temp_dir=True,
        )
        scan_metrics.pop("_tmp_ctx", None)
        work_root = scan_metrics.pop("_work_root", None)
        tracker.set_phase("checking_duplicates", workers=int(scan_metrics.get("workers") or 0), message="جاري فحص المظاريف المكررة والمقفلة...")

        replaced_info: dict[str, Any] = {"replaced_sheets": 0, "replaced_batch_ids": [], "skipped_count": 0}
        if mode == SubmissionBatch.IntakeMode.AUTO_QR_SORT:
            dup_res = resolve_auto_qr_duplicates(
                exam=exam,
                items=items,
                replace_existing=replace_existing,
                skip_duplicates=skip_duplicates,
                replaced_info=replaced_info,
                replace_fn=replace_envelope_raw_scan,
            )
            if dup_res is not None:
                _code, dup_payload = dup_res
                if dup_payload.get("code") == "DUPLICATE_ENVELOPES_DETECTED":
                    manifest = {
                        "batch_id": batch.id, "exam_id": exam.id, "envelope_id": envelope_id, "mode": mode,
                        "work_root": work_root, "items": items, "rejected": rejected, "scan_metrics": scan_metrics,
                    }
                    save_bytes_atomic(raw_dir, MANIFEST_FILENAME, json.dumps(manifest, ensure_ascii=False).encode("utf-8"))
                    batch.status = SubmissionBatch.Status.PENDING
                    batch.total_papers = len(items)
                    batch.save(update_fields=["status", "total_papers"])
                    tracker.pause_for_confirmation(batch_id=batch.id, dup_payload=dup_payload, rejected_count=len(rejected))
                    return
                _cleanup_work_root(work_root)
                batch.status = SubmissionBatch.Status.FAILED
                batch.notes = f"{batch.notes}; blocked={dup_payload.get('code')}"
                batch.save(update_fields=["status", "notes"])
                tracker.finish(status="failed", message=dup_payload.get("message") or "تعذر استبدال المظاريف المقفلة.", batch_id=batch.id)
                return
            if replaced_info.get("skipped_envelopes"):
                tracker.mark_duplicate_envelopes(replaced_info["skipped_envelopes"])
        elif replace_existing and mode == SubmissionBatch.IntakeMode.BY_ENVELOPE and envelope is not None and any(it.get("ok") for it in items):
            batch_shas = {str(it.get("sha") or "") for it in items if it.get("sha")}
            rep_code, rep_payload = replace_envelope_raw_scan(exam, envelope, extra_shas=batch_shas)
            if rep_code != 200:
                _cleanup_work_root(work_root)
                batch.status = SubmissionBatch.Status.FAILED
                batch.save(update_fields=["status"])
                tracker.finish(status="failed", message=rep_payload.get("message") or "تعذر استبدال المظروف.", batch_id=batch.id)
                return
            replaced_info.update(rep_payload)

        _finalize_batch_persist(
            exam=exam, batch=batch, items=items, rejected=rejected, scan_metrics=scan_metrics,
            work_root=work_root, envelope=envelope, mode=mode, replaced_info=replaced_info,
            tracker=tracker, t_wall=t_wall,
        )
    except Exception as exc:
        logger.exception("Async scan batch %s failed", batch_id)
        _cleanup_work_root(work_root)
        SubmissionBatch.objects.filter(pk=batch_id).update(status=SubmissionBatch.Status.FAILED, notes=f"error={exc}")
        tracker.finish(status="failed", message=f"فشل تنفيذ المسح المتوازي للدفعة: {exc}", batch_id=batch_id)
    finally:
        close_old_connections()


def start_async_scan_batch(
    *, exam: Exam, uploaded_files: list[Any], progress_token: str, intake_mode: str = "auto_qr_sort",
    envelope: ExamPrintEnvelope | None = None, center_id: int | None = None, dpi: int = 220,
    user=None, replace_existing: bool = False, skip_duplicates: bool = False,
) -> tuple[int, dict[str, Any]]:
    """Validate, save raw files once, launch background parallel scan, and return HTTP 202."""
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
        if replace_existing:
            locked_err = check_envelope_replaceable(envelope)
            if locked_err is not None:
                return locked_err
    elif not ExamPrintEnvelope.objects.filter(exam=exam, status__in=RECEIVED_ENVELOPE_STATUSES, is_deleted=False).exists():
        return 400, {"success": False, "code": "NO_RECEIVED_ENVELOPES", "message": "لا توجد مظاريف معتمد استلامها لهذا الاختبار بعد."}

    center = ExamCenter.objects.filter(id=center_id).first() if center_id else (envelope.exam_center if envelope else None)
    authed = _authed_user(user)
    stamp = timezone.now().strftime("%Y-%m-%d %H:%M")
    batch = SubmissionBatch.objects.create(
        name=f"أرشفة {envelope.envelope_code} ({stamp})" if (mode == SubmissionBatch.IntakeMode.BY_ENVELOPE and envelope) else f"أرشفة فرز آلي ({stamp})",
        exam=exam, exam_center=center, envelope=envelope, uploaded_by=authed, intake_mode=mode,
        stage=SubmissionBatch.Stage.SCAN_ONLY, archive_root_path=to_relative_archive_path(resolve_exam_archive_root(exam)),
        status=SubmissionBatch.Status.PROCESSING, notes="source=web_scan_archive_async",
    )
    tracker = ScanProgressTracker(progress_token, user_id=getattr(authed, "id", None), exam=exam)
    tracker.set_phase("saving_raw", batch_id=batch.id, total_files=len(uploaded_files), message=f"جاري حفظ ({len(uploaded_files)}) ملف أصلي...")

    scope_tag = envelope.envelope_code if (mode == SubmissionBatch.IntakeMode.BY_ENVELOPE and envelope) else "AUTO"
    try:
        raw_dir, staged = _save_raw_once(exam, batch.id, uploaded_files, scope_label=scope_tag, batch_meta={"exam_id": exam.id, "intake_mode": mode, "envelope_code": envelope.envelope_code if envelope else "", "uploaded_by": getattr(authed, "username", "") if authed else ""})
    except OSError as exc:
        _safe_rm_raw_dir(exam, _find_batch_raw_dir(exam, batch.id)); batch.delete()
        if exc.errno == errno.ENOSPC:
            tracker.finish(status="failed", message="لا توجد مساحة تخزين كافية على السيرفر.", batch_id=batch.id)
            return 507, {"success": False, "code": "DISK_FULL", "message": "لا توجد مساحة تخزين كافية على السيرفر لحفظ الملفات المرفوعة — يرجى تحرير مساحة ثم المحاولة مجدداً."}
        tracker.finish(status="failed", message=f"تعذر حفظ الملفات: {exc}", batch_id=batch.id)
        return 500, {"success": False, "code": "RAW_SAVE_FAILED", "message": f"تعذر حفظ الملفات على السيرفر: {exc}"}
    worker = threading.Thread(
        target=_run_extraction_thread,
        kwargs={
            "exam_id": exam.id, "batch_id": batch.id, "raw_dir": raw_dir, "staged_files": staged,
            "envelope_id": envelope.id if envelope else None, "mode": mode, "dpi": dpi,
            "replace_existing": replace_existing, "skip_duplicates": skip_duplicates, "tracker": tracker,
        },
        daemon=True,
    )
    worker.start()
    return 202, {"success": True, "async": True, "batch_id": batch.id, "progress_token": tracker.token, "total_files": len(staged), "message": "بدأ الفرز والأرشفة في الخلفية."}


def resume_scan_batch(*, batch_id: int, decision: str, progress_token: str, envelope_ids: list[int] | None = None, user=None) -> tuple[int, dict[str, Any]]:
    """Resume a paused batch from cached `predecoded_manifest.json` (zero re-upload/re-decode)."""
    batch = SubmissionBatch.objects.filter(pk=batch_id, is_deleted=False).select_related("exam").first()
    if not batch or not batch.exam:
        return 404, {"success": False, "message": "الدفعة غير موجودة."}
    raw_dir = _find_batch_raw_dir(batch.exam, batch.id)
    manifest_path = (raw_dir / MANIFEST_FILENAME) if raw_dir else None
    if not manifest_path or not manifest_path.exists():
        return 404, {"success": False, "code": "MANIFEST_MISSING", "message": "انتهت صلاحية بيانات الفرز المؤقتة — يرجى إعادة رفع الدفعة."}
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    work_root = manifest.get("work_root")
    if decision == "cancel":
        _cleanup_work_root(work_root); manifest_path.unlink(missing_ok=True); _safe_rm_raw_dir(batch.exam, raw_dir); batch.delete()
        return 200, {"success": True, "cancelled": True, "message": "تم إلغاء الدفعة وحذف ملفاتها المؤقتة."}
    if decision not in ("skip_duplicates", "replace_existing", "replace_unlocked", "replace_selected"):
        return 400, {"success": False, "message": "قرار غير صالح."}

    exam = batch.exam
    items: list[dict[str, Any]] = manifest.get("items") or []
    rejected: list[dict[str, str]] = manifest.get("rejected") or []
    scan_metrics: dict[str, Any] = manifest.get("scan_metrics") or {}
    replaced_info: dict[str, Any] = {"replaced_sheets": 0, "replaced_batch_ids": [], "skipped_count": 0}
    if decision in ("replace_unlocked", "replace_selected"):
        if decision == "replace_unlocked":
            target_ids = {int(r["envelope_id"]) for r in inspect_duplicate_envelopes(exam, items)["duplicate_envelopes"] if not r["is_locked"]}
        else:
            target_ids = {int(x) for x in (envelope_ids or [])}
        dup_res = replace_selected_envelopes_and_filter(exam=exam, items=items, target_env_ids=target_ids, replaced_info=replaced_info, replace_fn=replace_envelope_raw_scan)
    else:
        dup_res = resolve_auto_qr_duplicates(
            exam=exam, items=items, replace_existing=(decision == "replace_existing"),
            skip_duplicates=(decision == "skip_duplicates"), replaced_info=replaced_info, replace_fn=replace_envelope_raw_scan,
        )
    if dup_res is not None:
        return dup_res

    manifest_path.unlink(missing_ok=True)
    batch.status = SubmissionBatch.Status.PROCESSING
    batch.save(update_fields=["status"])
    authed = _authed_user(user)
    tracker = ScanProgressTracker(progress_token, user_id=getattr(authed, "id", None), exam=exam)
    if replaced_info.get("skipped_envelopes"):
        tracker.mark_duplicate_envelopes(replaced_info["skipped_envelopes"])
    tracker.set_phase("archiving", batch_id=batch.id, total_sheets=len(items), skipped_count=int(replaced_info.get("skipped_count") or 0), message="جاري أرشفة الأوراق الجديدة...")

    def _run_resume() -> None:
        close_old_connections()
        try:
            _finalize_batch_persist(
                exam=Exam.objects.get(pk=exam.id), batch=SubmissionBatch.objects.get(pk=batch.id),
                items=items, rejected=rejected, scan_metrics=scan_metrics, work_root=work_root,
                envelope=None, mode=manifest.get("mode") or SubmissionBatch.IntakeMode.AUTO_QR_SORT,
                replaced_info=replaced_info, tracker=tracker, t_wall=time.perf_counter(),
            )
        except Exception as exc:
            logger.exception("Resume scan batch %s failed", batch.id)
            _cleanup_work_root(work_root)
            SubmissionBatch.objects.filter(pk=batch.id).update(status=SubmissionBatch.Status.FAILED, notes=f"resume_error={exc}")
            tracker.finish(status="failed", message=f"فشل إكمال الأرشفة: {exc}", batch_id=batch.id)
        finally:
            close_old_connections()

    threading.Thread(target=_run_resume, daemon=True).start()
    return 202, {"success": True, "async": True, "batch_id": batch.id, "progress_token": tracker.token, "skipped_count": int(replaced_info.get("skipped_count") or 0), "message": "جاري استكمال أرشفة الأوراق الجديدة."}
