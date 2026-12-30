"""Staging and subprocess-polling helpers for parallel OMR scan extraction."""

from __future__ import annotations

import json
import logging
import re
import subprocess
import time
from pathlib import Path
from typing import Any, Iterable

from omr.services.batch.extraction import RejectedUpload, extract_multipage_tiff, extract_zip_images
from omr.services.batch.validation import ArchivePolicy, UploadValidationError, validate_upload_file

logger = logging.getLogger("omr.scan_parallel")
_PAGE_SUFFIX_RE = re.compile(r"_page_(\d+)\.[A-Za-z0-9]+$", re.IGNORECASE)
_PDF_SEQ_STRIDE = 100_000


def extract_page_number(filename: str, fallback: int) -> int:
    match = _PAGE_SUFFIX_RE.search(filename or "")
    return int(match.group(1)) if match else fallback


def stage_disk_paths(
    disk_files: Iterable[tuple[str, Path]],
    in_dir: Path,
    *,
    max_single_bytes: int,
    max_total_bytes: int,
    archive_policy: ArchivePolicy,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[RejectedUpload]]:
    """Stage already-saved `_raw_batches/` files without copying raw PDFs/images a second time."""
    pdfs: list[dict[str, Any]] = []
    images: list[dict[str, Any]] = []
    rejected: list[RejectedUpload] = []
    total_bytes = 0
    seq_counter = 0

    def _register_image(name: str, src_or_bytes: Path | bytes) -> None:
        nonlocal seq_counter
        seq_counter += 1
        ext = Path(name).suffix.lower() or ".jpg"
        if not re.fullmatch(r"\.[a-z0-9]{1,8}", ext):
            ext = ".jpg"
        if isinstance(src_or_bytes, Path):
            img_path = str(src_or_bytes)
        else:
            dst = in_dir / f"img_{seq_counter:06d}{ext}"
            dst.write_bytes(src_or_bytes)
            img_path = str(dst)
        images.append({"seq": seq_counter, "name": name, "page_num": extract_page_number(name, seq_counter), "path": img_path})

    for raw_name, disk_path in disk_files:
        try:
            file_bytes = disk_path.read_bytes()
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
                pdfs.append({"path": str(disk_path), "stem": Path(validated.filename).stem, "seq_offset": seq_counter * _PDF_SEQ_STRIDE})
            elif validated.extension == ".zip":
                for zname, zbytes in extract_zip_images(validated.filename, validated.content, policy=archive_policy):
                    _register_image(zname, zbytes)
            elif validated.extension in (".tif", ".tiff"):
                for tname, tbytes in extract_multipage_tiff(validated.filename, validated.content):
                    _register_image(tname, tbytes)
            else:
                _register_image(validated.filename, disk_path)
        except UploadValidationError as exc:
            logger.warning("Rejected upload [%s] %s: %s", exc.code, raw_name, exc.message)
            rejected.append(RejectedUpload(filename=exc.filename or raw_name, code=exc.code, message=exc.message))
    return pdfs, images, rejected


def poll_worker_subprocess(
    cmd: list[str],
    *,
    cwd: str,
    env: dict[str, str],
    progress_path: Path,
    progress_callback: Any = None,
    timeout: int = 600,
) -> subprocess.CompletedProcess:
    proc = subprocess.Popen(cmd, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    deadline = time.monotonic() + timeout
    last_raw = ""
    while proc.poll() is None:
        if progress_callback and progress_path.exists():
            try:
                raw = progress_path.read_text(encoding="utf-8")
                if raw and raw != last_raw:
                    last_raw = raw
                    progress_callback(json.loads(raw))
            except (OSError, ValueError):
                pass
        if time.monotonic() > deadline:
            proc.kill()
            proc.communicate()
            raise TimeoutError("انتهت مهلة عامل المسح المتوازي (600 ثانية).")
        time.sleep(0.25)
    stdout, stderr = proc.communicate()
    if progress_callback and progress_path.exists():
        try:
            raw = progress_path.read_text(encoding="utf-8")
            if raw and raw != last_raw:
                progress_callback(json.loads(raw))
        except (OSError, ValueError):
            pass
    return subprocess.CompletedProcess(cmd, proc.returncode, stdout, stderr)
