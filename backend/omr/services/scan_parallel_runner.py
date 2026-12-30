"""Orchestrates CUDA-free parallel scan pre-decoding and bulk in-memory routing."""

from __future__ import annotations

import json
import logging
import os
import re
import shutil
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Iterable

from omr.models.OMRQuarantineItem import OMRQuarantineItem
from omr.services.archive_path_service import _safe_slug
from omr.services.batch.extraction import RejectedUpload, extract_multipage_tiff, extract_zip_images
from omr.services.batch.validation import (
    ArchivePolicy,
    MAX_SINGLE_UPLOAD_BYTES,
    UploadValidationError,
    validate_upload_file,
)
from omr.services.scan_staging_helpers import extract_page_number, poll_worker_subprocess, stage_disk_paths
from omr.services.sheet_qr_router import _allowed_exam_subject_digits, _norm_digits

logger = logging.getLogger("omr.scan_parallel")
_PDF_SEQ_STRIDE = 100_000
MAX_SCAN_TOTAL_UPLOAD_BYTES: int = 2 * 1024 * 1024 * 1024  # 2 GB for full exam-center scan batches


def move_file_atomic(src_path: Path, target_dir: Path, filename: str) -> Path:
    """Move a worker output file atomically into its final archive directory."""
    target_dir.mkdir(parents=True, exist_ok=True)
    stem = _safe_slug(Path(filename).stem, "sheet")
    ext = Path(filename).suffix.lower() or ".jpg"
    if not re.fullmatch(r"\.[a-z0-9]{1,8}", ext):
        ext = ".jpg"
    dest = target_dir / f"{stem}{ext}"
    tmp = target_dir / f".{stem}.{os.getpid()}.tmp"
    shutil.copy2(src_path, tmp)
    os.replace(tmp, dest)
    try:
        src_path.unlink()
    except OSError:
        pass
    return dest


def _stage_uploads(
    uploaded_files: Iterable[Any],
    in_dir: Path,
    *,
    max_single_bytes: int,
    max_total_bytes: int,
    archive_policy: ArchivePolicy,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[RejectedUpload]]:
    pdfs: list[dict[str, Any]] = []
    images: list[dict[str, Any]] = []
    rejected: list[RejectedUpload] = []
    total_bytes = 0
    seq_counter = 0

    def _add_image(name: str, data: bytes) -> None:
        nonlocal seq_counter
        seq_counter += 1
        ext = Path(name).suffix.lower() or ".jpg"
        if not re.fullmatch(r"\.[a-z0-9]{1,8}", ext):
            ext = ".jpg"
        dst = in_dir / f"img_{seq_counter:06d}{ext}"
        dst.write_bytes(data)
        images.append(
            {
                "seq": seq_counter,
                "name": name,
                "page_num": extract_page_number(name, seq_counter),
                "path": str(dst),
            }
        )

    for up_file in uploaded_files:
        raw_name = getattr(up_file, "name", "") or "sheet.jpg"
        try:
            if hasattr(up_file, "seek"):
                up_file.seek(0)
            file_bytes = up_file.read()
            validated = validate_upload_file(raw_name, file_bytes, max_single_bytes=max_single_bytes)
            total_bytes += validated.size_bytes
            if total_bytes > max_total_bytes:
                limit_mb = max_total_bytes // (1024 * 1024)
                raise UploadValidationError(
                    code="BATCH_UPLOAD_TOO_LARGE",
                    message=f"إجمالي حجم الملفات المرفوعة يتجاوز الحد الأقصى ({limit_mb} MB).",
                    filename=validated.filename,
                )

            if validated.extension == ".pdf":
                seq_counter += 1
                pdf_idx = len(pdfs) + 1
                dst = in_dir / f"pdf_{pdf_idx:04d}.pdf"
                dst.write_bytes(validated.content)
                pdfs.append(
                    {
                        "path": str(dst),
                        "stem": Path(validated.filename).stem,
                        "seq_offset": seq_counter * _PDF_SEQ_STRIDE,
                    }
                )
            elif validated.extension == ".zip":
                for zname, zbytes in extract_zip_images(validated.filename, validated.content, policy=archive_policy):
                    _add_image(zname, zbytes)
            elif validated.extension in (".tif", ".tiff"):
                for tname, tbytes in extract_multipage_tiff(validated.filename, validated.content):
                    _add_image(tname, tbytes)
            else:
                _add_image(validated.filename, validated.content)
        except UploadValidationError as exc:
            logger.warning("Rejected upload [%s] %s: %s", exc.code, raw_name, exc.message)
            rejected.append(RejectedUpload(filename=exc.filename or raw_name, code=exc.code, message=exc.message))

    return pdfs, images, rejected


def run_parallel_scan_extraction(
    uploaded_files: Iterable[Any],
    *,
    dpi: int = 220,
    workers: int | None = None,
    work_dir: Path | None = None,
    staged_disk_files: list[tuple[str, Path]] | None = None,
    progress_callback: Any = None,
    keep_temp_dir: bool = False,
    max_single_bytes: int = MAX_SINGLE_UPLOAD_BYTES,
    max_total_bytes: int = MAX_SCAN_TOTAL_UPLOAD_BYTES,
    archive_policy: ArchivePolicy = ArchivePolicy(),
) -> tuple[list[dict[str, Any]], list[dict[str, str]], dict[str, Any]]:
    """Stage uploads and execute isolated multi-core PDF rendering + QR pre-decoding."""
    t0 = time.perf_counter()
    owns_dir = work_dir is None
    tmp_ctx = tempfile.TemporaryDirectory(prefix="omr_scan_") if (owns_dir and not keep_temp_dir) else None
    root = Path(tmp_ctx.name) if tmp_ctx else (Path(tempfile.mkdtemp(prefix="omr_scan_")) if owns_dir else Path(work_dir))  # type: ignore[arg-type]
    in_dir, out_dir = root / "in", root / "out"
    in_dir.mkdir(parents=True, exist_ok=True); out_dir.mkdir(parents=True, exist_ok=True)
    if staged_disk_files is not None:
        pdfs, images, rejected = stage_disk_paths(staged_disk_files, in_dir, max_single_bytes=max_single_bytes, max_total_bytes=max_total_bytes, archive_policy=archive_policy)
    else:
        pdfs, images, rejected = _stage_uploads(uploaded_files, in_dir, max_single_bytes=max_single_bytes, max_total_bytes=max_total_bytes, archive_policy=archive_policy)
    stage_s = time.perf_counter() - t0
    if not pdfs and not images:
        return [], [r.to_dict() for r in rejected], {"workers": 0, "parallel_used": False, "stage_seconds": round(stage_s, 3), "prep_seconds": 0.0, "subprocess_seconds": 0.0, "_tmp_ctx": tmp_ctx, "_work_root": str(root)}

    worker_count = max(2, min(12, int(workers or max(2, (os.cpu_count() or 4) // 2))))
    spec_path, out_path, progress_path = root / "spec.json", root / "results.json", root / "progress.json"
    spec_path.write_text(json.dumps({"dpi": int(dpi), "workers": worker_count, "out_dir": str(out_dir), "pdfs": pdfs, "images": images}, ensure_ascii=False), encoding="utf-8")

    t_sub = time.perf_counter()
    backend_dir = str(Path(__file__).resolve().parents[2])
    worker_script = str(Path(__file__).resolve().with_name("scan_parallel_worker.py"))
    existing_pp = os.environ.get("PYTHONPATH")
    env = {**os.environ, "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "CUDA_VISIBLE_DEVICES": "", "PYTHONPATH": backend_dir + (os.pathsep + existing_pp if existing_pp else "")}
    proc = poll_worker_subprocess([sys.executable, worker_script, str(spec_path), str(out_path), str(progress_path)], cwd=backend_dir, env=env, progress_path=progress_path, progress_callback=progress_callback, timeout=600)
    sub_s = time.perf_counter() - t_sub
    if proc.returncode != 0 or not out_path.exists():
        detail = (proc.stderr or proc.stdout or "unknown worker error").strip()[-500:]
        raise RuntimeError(f"فشل عامل المسح المتوازي (code={proc.returncode}): {detail}")

    payload = json.loads(out_path.read_text(encoding="utf-8"))
    results = payload.get("results") or []
    return results, [r.to_dict() for r in rejected], {"workers": int(payload.get("workers") or worker_count), "parallel_used": True, "stage_seconds": round(stage_s, 3), "prep_seconds": float(payload.get("prep_seconds") or 0.0), "subprocess_seconds": round(sub_s, 3), "_tmp_ctx": tmp_ctx, "_work_root": str(root)}


def preload_exam_routing_cache(exam, *, items: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Load duplicate SHAs, archived registration IDs & active seats scoped strictly to this batch (O(batch_size))."""
    from exams.models.StudentExamRegistration import StudentExamRegistration
    from submissions.models.Submission import Submission

    batch_shas: set[str] = set()
    batch_seats: set[str] = set()
    if items is not None:
        for it in items:
            sha = str(it.get("sha") or "").strip()
            if sha:
                batch_shas.add(sha)
            seat = str((it.get("parsed") or {}).get("seat_number") or "").strip()
            if seat:
                batch_seats.add(seat)

    regs_by_seat: dict[str, Any] = {}
    reg_qs = StudentExamRegistration.objects.filter(examVersion__exam=exam, is_deleted=False).select_related(
        "examVersion", "envelope", "envelope__exam_center", "exam_center", "student_profile", "student_profile__exam_center"
    )
    if items is not None:
        reg_qs = reg_qs.filter(seatNumber__in=batch_seats) if batch_seats else reg_qs.none()
    batch_reg_ids: set[int] = set()
    for reg in reg_qs:
        seat_key = str(reg.seatNumber or "").strip()
        if seat_key and seat_key not in regs_by_seat:
            regs_by_seat[seat_key] = reg
            batch_reg_ids.add(int(reg.id))

    sub_shas: dict[str, dict[str, str]] = {}
    archived_reg_ids: set[int] = set()
    if items is None or batch_shas or batch_reg_ids:
        from django.db.models import Q

        sub_qs = Submission.objects.filter(exam=exam, is_deleted=False)
        if items is not None:
            cond = Q()
            if batch_shas:
                cond |= Q(file_sha256__in=batch_shas)
            if batch_reg_ids:
                cond |= Q(registration_id__in=batch_reg_ids)
            sub_qs = sub_qs.filter(cond)
        for s in sub_qs.select_related("registration", "envelope").only(
            "id", "batch_id", "file_sha256", "layout_result", "registration_id", "registration__seatNumber", "envelope__envelope_code"
        ):
            if s.registration_id:
                archived_reg_ids.add(int(s.registration_id))
            if s.file_sha256 and s.file_sha256 not in sub_shas:
                layout = s.layout_result or {}
                seat = str(layout.get("seat_number") or (s.registration.seatNumber if s.registration else "") or "").strip()
                sub_shas[s.file_sha256] = {
                    "batch_id": str(s.batch_id or ""),
                    "qr": str(layout.get("qr") or "").strip(),
                    "seat_number": seat,
                    "envelope_code": s.envelope.envelope_code if s.envelope else "",
                }

    q_shas: dict[str, dict[str, str]] = {}
    if items is None or batch_shas:
        q_qs = (
            OMRQuarantineItem.objects.filter(exam=exam, status=OMRQuarantineItem.Status.PENDING, is_deleted=False)
            .exclude(reason=OMRQuarantineItem.Reason.DUPLICATE_FILE)
        )
        if items is not None:
            q_qs = q_qs.filter(file_sha256__in=batch_shas)
        for q in q_qs.only("batch_id", "file_sha256", "detected_qr", "detected_seat"):
            if q.file_sha256 and q.file_sha256 not in q_shas:
                q_shas[q.file_sha256] = {
                    "batch_id": str(q.batch_id or ""),
                    "detected_qr": q.detected_qr or "",
                    "detected_seat": q.detected_seat or "",
                }

    return {
        "sub_shas": sub_shas,
        "q_shas": q_shas,
        "archived_reg_ids": archived_reg_ids,
        "regs_by_seat": regs_by_seat,
        "allowed_subj_digits": _allowed_exam_subject_digits(exam),
        "expected_exam_code": (getattr(exam, "uniqueCode", None) or "").strip().lower(),
    }


def route_predecoded_sheet(
    item: dict[str, Any],
    *,
    cache: dict[str, Any],
    expected_envelope=None,
    intake_mode: str = "auto_qr_sort",
) -> dict[str, Any]:
    """Apply identical QR governance rules using worker-predecoded data (zero SQL/CV)."""
    parsed = item.get("parsed") or {}
    sha = str(item.get("sha") or "")
    base: dict[str, Any] = {
        "disposition": "quarantine",
        "reason": "",
        "details": "",
        "registration": None,
        "envelope": None,
        "detected_qr": str(parsed.get("raw") or ""),
        "detected_seat": str(parsed.get("seat_number") or ""),
        "detected_subject_code": str(parsed.get("subject_code") or ""),
        "detected_model_code": str(parsed.get("model_code") or ""),
    }

    if not item.get("ok") or not item.get("path"):
        return {**base, "reason": OMRQuarantineItem.Reason.CORRUPT_FILE, "details": f"تعذر فك ترميز الصورة: {item.get('error') or 'corrupt'}"}
    if item.get("is_blank"):
        return {**base, "reason": OMRQuarantineItem.Reason.BLANK_PAGE, "details": "صفحة بيضاء فارغة (وجه خلفي غير مطبوع)."}

    dup_sub = cache["sub_shas"].get(sha)
    if dup_sub is not None:
        seat_note = f" — جلوس ({dup_sub['seat_number']})" if dup_sub["seat_number"] else ""
        env_note = f" في المظروف ({dup_sub['envelope_code']})" if dup_sub["envelope_code"] else ""
        return {
            **base,
            "reason": OMRQuarantineItem.Reason.DUPLICATE_FILE,
            "detected_qr": dup_sub["qr"],
            "detected_seat": dup_sub["seat_number"],
            "details": f"سبق أرشفتها مسبقاً (مطابقة SHA-256){seat_note}{env_note}، دفعة #{dup_sub['batch_id']}.",
        }
    dup_q = cache["q_shas"].get(sha)
    if dup_q is not None:
        return {
            **base,
            "reason": OMRQuarantineItem.Reason.DUPLICATE_FILE,
            "detected_qr": dup_q["detected_qr"],
            "detected_seat": dup_q["detected_seat"],
            "details": f"سبق عزلها في صندوق العزل (مطابقة SHA-256)، دفعة #{dup_q['batch_id']}.",
        }

    if parsed.get("is_envelope_cover"):
        env_lbl = parsed.get("envelope_code") or ""
        return {
            **base,
            "is_envelope_cover": True,
            "reason": OMRQuarantineItem.Reason.BLANK_PAGE,
            "details": f"صفحة غلاف/تقرير مظروف ({env_lbl}) — فُصلت تلقائياً وليست ورقة إجابة طالب.",
        }

    seat = base["detected_seat"].strip()
    if not seat:
        return {**base, "reason": OMRQuarantineItem.Reason.UNREADABLE_QR, "details": "لم يُقرأ رمز QR أو رقم جلوس واضح من الورقة."}

    det_exam = str(parsed.get("exam_code") or "").strip().lower()
    exp_exam = cache["expected_exam_code"]
    if det_exam and exp_exam and det_exam != exp_exam:
        return {**base, "reason": OMRQuarantineItem.Reason.WRONG_EXAM, "details": f"رمز الاختبار في الورقة ({parsed.get('exam_code')}) لا يطابق هذا الاختبار."}

    allowed_subj = cache["allowed_subj_digits"]
    det_subj = _norm_digits(base["detected_subject_code"])
    if allowed_subj and det_subj and det_subj not in allowed_subj:
        return {**base, "reason": OMRQuarantineItem.Reason.WRONG_EXAM, "details": f"رمز المادة في الورقة ({base['detected_subject_code']}) لا يطابق مادة الاختبار ({' / '.join(sorted(allowed_subj))})."}

    reg = cache["regs_by_seat"].get(seat)
    if reg is None:
        return {**base, "reason": OMRQuarantineItem.Reason.UNKNOWN_SEAT, "details": f"رقم الجلوس ({seat}) غير مسجّل ضمن هذا الاختبار."}

    actual_env = reg.envelope
    if intake_mode == "by_envelope" and expected_envelope is not None and actual_env is not None and actual_env.id != expected_envelope.id:
        return {
            **base,
            "registration": reg,
            "envelope": actual_env,
            "reason": OMRQuarantineItem.Reason.WRONG_ENVELOPE,
            "details": f"الورقة (جلوس {seat}) تتبع المظروف ({actual_env.envelope_code}) وليس المظروف المفتوح ({expected_envelope.envelope_code}).",
        }
    if int(reg.id) in cache["archived_reg_ids"]:
        return {**base, "registration": reg, "envelope": actual_env, "reason": OMRQuarantineItem.Reason.DUPLICATE_SEAT, "details": f"يوجد ورقة مؤرشفة أو مصححة مسبقاً للطالب رقم الجلوس ({seat})."}

    return {**base, "disposition": "archive", "reason": "", "details": "ورقة مطابقة وجاهزة للأرشفة.", "registration": reg, "envelope": actual_env}
