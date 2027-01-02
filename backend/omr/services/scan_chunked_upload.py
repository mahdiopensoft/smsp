"""Production-grade chunked streaming upload for OMR scan-archive batches.

Eliminates multi-gigabyte in-memory multipart buffering inside Daphne/Gunicorn:
1. `init_chunked_upload()` creates a durable `SubmissionBatch` + `_raw_batches/` dir
   and checks free disk space upfront (clean HTTP 507 before any bytes are sent).
2. `append_upload_chunk()` streams each small bounded chunk (e.g. 50 files / <= 25 MB)
   straight to disk with `shutil.copyfileobj` (constant RAM regardless of batch size).
3. `finalize_chunked_upload()` launches the existing parallel QR worker
   (`_run_extraction_thread` -> ~46 sheets/sec, live tree, duplicate guard).
4. `cancel_chunked_upload()` cleanly deletes staged raw files and marks/removes batch.
"""

from __future__ import annotations

import errno
import json
import logging
import os
import shutil
import threading
import re
from pathlib import Path
from typing import Any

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

_SAFE_NAME_RE = re.compile(r"[^A-Za-z0-9._\-\u0600-\u06FF]+")


def _clean_filename(raw: str) -> str:
    base = Path(str(raw or "file.bin").replace("\\", "/")).name
    stem, ext = os.path.splitext(base)
    clean_stem = _SAFE_NAME_RE.sub("_", stem).strip("._")[:120] or "file"
    clean_ext = re.sub(r"[^A-Za-z0-9.]", "", ext)[:12]
    return f"{clean_stem}{clean_ext}"
from omr.services.envelope_receipt_service import RECEIVED_ENVELOPE_STATUSES
from omr.services.scan_async_service import (
    _authed_user,
    _find_batch_raw_dir,
    _run_extraction_thread,
    _safe_rm_raw_dir,
)
from omr.services.scan_batch_persist import check_envelope_replaceable
from omr.services.scan_progress_service import ScanProgressTracker
from submissions.models.SubmissionBatch import SubmissionBatch

logger = logging.getLogger("omr.scan_chunked_upload")

MIN_FREE_DISK_BYTES = 128 * 1024 * 1024  # 128 MB safety headroom
CHUNK_META_FILE = "chunk_manifest.json"
DEFAULT_CHUNK_MAX_FILES = 50
DEFAULT_CHUNK_MAX_BYTES = 25 * 1024 * 1024


def _stream_file_to_disk(uploaded_file: Any, dest_dir: Path, filename: str) -> Path:
    dest_dir.mkdir(parents=True, exist_ok=True)
    target = dest_dir / _clean_filename(filename)
    tmp = target.with_name(f".{target.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    try:
        with open(tmp, "wb") as out_fh:
            if hasattr(uploaded_file, "chunks"):
                for part in uploaded_file.chunks(chunk_size=1024 * 1024):
                    out_fh.write(part)
            else:
                uploaded_file.seek(0)
                shutil.copyfileobj(uploaded_file, out_fh, length=1024 * 1024)
            out_fh.flush()
        os.replace(tmp, target)
    except OSError:
        tmp.unlink(missing_ok=True)
        raise
    return target


def _check_disk_space(target_dir: Path, required_bytes: int = 0) -> tuple[bool, int]:
    probe = target_dir if target_dir.exists() else target_dir.parent
    while not probe.exists() and probe != probe.parent:
        probe = probe.parent
    free_bytes = shutil.disk_usage(probe).free
    needed = max(MIN_FREE_DISK_BYTES, int(required_bytes or 0) + MIN_FREE_DISK_BYTES)
    return free_bytes >= needed, free_bytes


def init_chunked_upload(
    *,
    exam: Exam,
    progress_token: str,
    total_files: int,
    total_bytes: int = 0,
    intake_mode: str = "auto_qr_sort",
    envelope: ExamPrintEnvelope | None = None,
    center_id: int | None = None,
    dpi: int = 220,
    replace_existing: bool = False,
    skip_duplicates: bool = False,
    user: Any = None,
) -> tuple[int, dict[str, Any]]:
    if total_files <= 0:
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

    archive_root = resolve_exam_archive_root(exam)
    ok_space, free_bytes = _check_disk_space(archive_root, total_bytes)
    if not ok_space:
        free_mb = free_bytes // (1024 * 1024)
        req_mb = (int(total_bytes or 0) + MIN_FREE_DISK_BYTES) // (1024 * 1024)
        return 507, {
            "success": False,
            "code": "DISK_FULL",
            "message": f"مساحة التخزين غير كافية على السيرفر (المتاح {free_mb} MB، المطلوب حوالي {req_mb} MB).",
        }

    center = ExamCenter.objects.filter(id=center_id).first() if center_id else (envelope.exam_center if envelope else None)
    authed = _authed_user(user)
    stamp = timezone.now().strftime("%Y-%m-%d %H:%M")
    batch = SubmissionBatch.objects.create(
        name=f"أرشفة {envelope.envelope_code} ({stamp})" if (mode == SubmissionBatch.IntakeMode.BY_ENVELOPE and envelope) else f"أرشفة فرز آلي ({stamp})",
        exam=exam, exam_center=center, envelope=envelope, uploaded_by=authed, intake_mode=mode,
        stage=SubmissionBatch.Stage.SCAN_ONLY, archive_root_path=to_relative_archive_path(archive_root),
        total_papers=total_files, status=SubmissionBatch.Status.PROCESSING,
        notes="source=web_scan_archive_chunked",
    )
    scope_tag = envelope.envelope_code if (mode == SubmissionBatch.IntakeMode.BY_ENVELOPE and envelope) else "AUTO"
    raw_dir = resolve_raw_batch_dir(exam, batch.id, scope_label=scope_tag)
    meta = {
        "batch_id": batch.id, "exam_id": exam.id, "intake_mode": mode,
        "envelope_id": envelope.id if envelope else None, "dpi": max(120, min(int(dpi or 220), 400)),
        "replace_existing": bool(replace_existing), "skip_duplicates": bool(skip_duplicates),
        "progress_token": progress_token, "total_files": total_files, "files": [],
        "created_at": timezone.now().isoformat(), "uploaded_by": getattr(authed, "username", "") if authed else "",
    }
    save_bytes_atomic(raw_dir, CHUNK_META_FILE, json.dumps(meta, ensure_ascii=False, indent=2).encode("utf-8"))

    tracker = ScanProgressTracker(progress_token, user_id=getattr(authed, "id", None), exam=exam)
    tracker.set_phase("saving_raw", batch_id=batch.id, total_files=total_files, message=f"جاري استقبال ({total_files}) ملف على دفعات...")
    return 201, {
        "success": True, "batch_id": batch.id, "progress_token": progress_token,
        "chunk_max_files": DEFAULT_CHUNK_MAX_FILES, "chunk_max_bytes": DEFAULT_CHUNK_MAX_BYTES,
    }


def append_upload_chunk(*, batch_id: int, uploaded_files: list[Any], start_index: int = 0) -> tuple[int, dict[str, Any]]:
    batch = SubmissionBatch.objects.filter(pk=batch_id, is_deleted=False).select_related("exam").first()
    if not batch or not batch.exam:
        return 404, {"success": False, "message": "الدفعة غير موجودة."}
    if not uploaded_files:
        return 400, {"success": False, "message": "الدفعة الفرعية فارغة."}
    raw_dir = _find_batch_raw_dir(batch.exam, batch.id)
    meta_path = (raw_dir / CHUNK_META_FILE) if raw_dir else None
    if not raw_dir or not meta_path or not meta_path.exists():
        return 404, {"success": False, "message": "مجلد الاستقبال المؤقت غير موجود."}

    saved_entries: list[dict[str, str]] = []
    try:
        for offset, up in enumerate(uploaded_files, start=1):
            idx = int(start_index or 0) + offset
            orig_name = getattr(up, "name", "") or f"file_{idx}.bin"
            dest = _stream_file_to_disk(up, raw_dir, f"{idx:05d}_{orig_name}")
            saved_entries.append({"orig": orig_name, "rel": to_relative_archive_path(dest)})
    except OSError as exc:
        if exc.errno == errno.ENOSPC:
            return 507, {"success": False, "code": "DISK_FULL", "message": "نفدت مساحة القرص على السيرفر أثناء استقبال الملفات."}
        return 500, {"success": False, "code": "CHUNK_SAVE_FAILED", "message": f"تعذر حفظ دفعة الملفات: {exc}"}

    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    meta.setdefault("files", []).extend(saved_entries)
    save_bytes_atomic(raw_dir, CHUNK_META_FILE, json.dumps(meta, ensure_ascii=False).encode("utf-8"))
    return 200, {"success": True, "saved_in_chunk": len(saved_entries), "total_saved": len(meta["files"])}


def finalize_chunked_upload(*, batch_id: int, user: Any = None) -> tuple[int, dict[str, Any]]:
    batch = SubmissionBatch.objects.filter(pk=batch_id, is_deleted=False).select_related("exam").first()
    if not batch or not batch.exam:
        return 404, {"success": False, "message": "الدفعة غير موجودة."}
    raw_dir = _find_batch_raw_dir(batch.exam, batch.id)
    meta_path = (raw_dir / CHUNK_META_FILE) if raw_dir else None
    if not raw_dir or not meta_path or not meta_path.exists():
        return 404, {"success": False, "message": "بيانات الدفعة المؤقتة مفقودة."}

    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    from omr.services.archive_export_service import resolve_stored_file_path

    staged: list[tuple[str, Path]] = []
    for entry in meta.get("files") or []:
        p = resolve_stored_file_path(entry.get("rel") or "")
        if p is not None and p.is_file():
            staged.append((entry.get("orig") or p.name, p))
    if not staged:
        return 400, {"success": False, "code": "NO_FILES", "message": "لم يتم حفظ أي ملفات صالحة لهذه الدفعة."}

    authed = _authed_user(user)
    tracker = ScanProgressTracker(str(meta.get("progress_token") or ""), user_id=getattr(authed, "id", None), exam=batch.exam)
    worker = threading.Thread(
        target=_run_extraction_thread,
        kwargs={
            "exam_id": batch.exam_id, "batch_id": batch.id, "raw_dir": raw_dir, "staged_files": staged,
            "envelope_id": meta.get("envelope_id"), "mode": meta.get("intake_mode") or SubmissionBatch.IntakeMode.AUTO_QR_SORT,
            "dpi": int(meta.get("dpi") or 220), "replace_existing": bool(meta.get("replace_existing")),
            "skip_duplicates": bool(meta.get("skip_duplicates")), "tracker": tracker,
        },
        daemon=True,
    )
    worker.start()
    return 202, {"success": True, "async": True, "batch_id": batch.id, "progress_token": tracker.token, "total_files": len(staged), "message": "اكتمل الرفع — بدأ الفرز المتوازي وقراءة QR."}


def cancel_chunked_upload(*, batch_id: int) -> tuple[int, dict[str, Any]]:
    batch = SubmissionBatch.objects.filter(pk=batch_id, is_deleted=False).select_related("exam").first()
    if not batch or not batch.exam:
        return 200, {"success": True, "cancelled": True, "message": "تم إلغاء الدفعة."}
    raw_dir = _find_batch_raw_dir(batch.exam, batch.id)
    _safe_rm_raw_dir(batch.exam, raw_dir)
    batch.delete()
    return 200, {"success": True, "cancelled": True, "message": "تم إلغاء الرفع وحذف الملفات المؤقتة."}
