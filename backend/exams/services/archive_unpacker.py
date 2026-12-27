"""Multi-format archive unpacker & early multi-subject package guard.

Supports:
  - `.zip` (Python stdlib `zipfile`, offline, zero temp files)
  - `.tar`, `.tar.gz`, `.tgz`, `.tar.bz2`, `.tbz2`, `.tar.xz`, `.txz` (Python stdlib `tarfile`)
  - `.7z`, `.rar` (local `7z` CLI if available, with `rarfile` fallback for `.rar`)

All extractors enforce strict path-traversal protection and skip OS/Office temp files.
"""

from __future__ import annotations

import io
import os
import posixpath
import shutil
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

ZIP_EXTENSIONS = (".zip",)
TAR_EXTENSIONS = (".tar", ".tar.gz", ".tgz", ".tar.bz2", ".tbz2", ".tar.xz", ".txz")
SEVENZ_RAR_EXTENSIONS = (".7z", ".rar")
ARCHIVE_EXTENSIONS = ZIP_EXTENSIONS + TAR_EXTENSIONS + SEVENZ_RAR_EXTENSIONS


def is_archive_filename(filename: str) -> bool:
    """Return True if filename has a supported compressed archive extension."""
    low = (filename or "").lower().strip()
    return low.endswith(ARCHIVE_EXTENSIONS)


def _safe_rel_path(raw_path: str) -> Optional[str]:
    """Normalize archive member path and reject absolute or path-traversal entries."""
    norm = (raw_path or "").replace("\\", "/").lstrip("/")
    if not norm or "\x00" in norm:
        return None
    cleaned = posixpath.normpath(norm)
    if cleaned in ("", ".", "..") or cleaned.startswith("../") or "/../" in cleaned:
        return None
    if len(cleaned) >= 2 and cleaned[1] == ":" and cleaned[0].isalpha():
        return None
    return cleaned


def _find_7z_binary() -> Optional[str]:
    found = shutil.which("7z") or shutil.which("7za") or shutil.which("7zz")
    if found:
        return found
    candidates = [
        Path(sys.prefix) / "bin" / "7z",
        Path(sys.prefix) / "Scripts" / "7z.exe",
        Path(r"C:\Program Files\7-Zip\7z.exe"),
        Path(r"C:\Program Files (x86)\7-Zip\7z.exe"),
    ]
    for cand in candidates:
        if cand.is_file():
            return str(cand)
    return None


def _unpack_zip(raw_bytes: bytes, decode_zip_fn, is_ignored_fn) -> List[Tuple[str, bytes]]:
    entries: List[Tuple[str, bytes]] = []
    with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            rel = _safe_rel_path(decode_zip_fn(info))
            if not rel or is_ignored_fn(rel):
                continue
            entries.append((rel, zf.read(info)))
    return entries


def _unpack_tar(raw_bytes: bytes, is_ignored_fn) -> List[Tuple[str, bytes]]:
    entries: List[Tuple[str, bytes]] = []
    with tarfile.open(fileobj=io.BytesIO(raw_bytes), mode="r:*") as tf:
        for member in tf.getmembers():
            if not member.isfile():
                continue
            rel = _safe_rel_path(member.name)
            if not rel or is_ignored_fn(rel):
                continue
            extracted = tf.extractfile(member)
            if extracted is not None:
                entries.append((rel, extracted.read()))
    return entries


def _unpack_with_7z(filename: str, raw_bytes: bytes, is_ignored_fn) -> List[Tuple[str, bytes]]:
    sevenz = _find_7z_binary()
    if not sevenz:
        raise ValueError(
            f"صيغة الأرشيف «{filename}» تتطلب أداة 7-Zip على الخادم وهي غير مثبّتة حالياً. "
            "يرجى ضغط المجلد بصيغة .zip أو تثبيت 7-Zip."
        )
    ext = Path(filename).suffix.lower() or ".7z"
    entries: List[Tuple[str, bytes]] = []
    with tempfile.TemporaryDirectory(prefix="exam_archive_") as tmp_dir:
        tmp_path = Path(tmp_dir)
        archive_path = tmp_path / f"upload{ext}"
        out_dir = tmp_path / "extracted"
        out_dir.mkdir(parents=True, exist_ok=True)
        archive_path.write_bytes(raw_bytes)

        proc = subprocess.run(
            [sevenz, "x", "-y", f"-o{out_dir}", str(archive_path)],
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
        if proc.returncode != 0:
            err = (proc.stderr or proc.stdout or "").strip()
            raise ValueError(f"تعذر فك ضغط الملف «{filename}»: {err or 'الأرشيف تالف أو محمي بكلمة مرور.'}")

        out_root = out_dir.resolve()
        for root, _, fnames in os.walk(out_dir):
            for fname in fnames:
                fp = (Path(root) / fname).resolve()
                try:
                    rel_raw = fp.relative_to(out_root).as_posix()
                except ValueError:
                    continue
                rel = _safe_rel_path(rel_raw)
                if not rel or is_ignored_fn(rel):
                    continue
                entries.append((rel, fp.read_bytes()))
    return entries


def unpack_archive_to_entries(
    filename: str,
    raw_bytes: bytes,
    decode_zip_fn,
    is_ignored_fn,
) -> List[Tuple[str, bytes]]:
    """Extract supported archive bytes (.zip, .tar.*, .7z, .rar) into (rel_path, bytes) pairs."""
    low = (filename or "").lower().strip()
    if low.endswith(ZIP_EXTENSIONS):
        try:
            return _unpack_zip(raw_bytes, decode_zip_fn, is_ignored_fn)
        except zipfile.BadZipFile as exc:
            raise ValueError(f"ملف ZIP «{filename}» تالف أو غير صالح.") from exc
    if low.endswith(TAR_EXTENSIONS):
        try:
            return _unpack_tar(raw_bytes, is_ignored_fn)
        except tarfile.TarError as exc:
            raise ValueError(f"ملف الأرشيف «{filename}» تالف أو غير صالح.") from exc
    if low.endswith(SEVENZ_RAR_EXTENSIONS):
        return _unpack_with_7z(filename, raw_bytes, is_ignored_fn)
    raise ValueError(f"صيغة الأرشيف غير مدعومة: «{filename}». الصيغ المدعومة: ZIP, RAR, 7z, TAR.")


def detect_multiple_subject_groups(
    anchor_dirs: List[str],
    clean_segment_fn: Callable[[str], str],
    extract_pat_num_fn: Callable[[str, int], int],
) -> Optional[str]:
    """Block mixing multiple subjects/model-sets inside a single exam upload.

    Single subject folder (e.g. `فيزياء/PAT 1..30`) -> returns None (allowed).
    Multiple subject/group folders (e.g. `فيزياء/PAT 1..30` + `كيمياء/PAT 1..30`) -> returns Arabic error.
    """
    if len(anchor_dirs) < 2:
        return None

    groups: Dict[str, List[str]] = {}
    for d in anchor_dirs:
        parent = os.path.dirname(d) if d else ""
        groups.setdefault(parent, []).append(d)

    if len(groups) < 2:
        return None

    non_empty_parents = sorted([p for p in groups if p])
    has_root_models = "" in groups

    # Case 1: 2+ distinct non-empty parent directories containing model folders
    # (e.g. `المواد/فيزياء/PAT 1..30` and `المواد/كيمياء/PAT 1..30`).
    # Case 2: models both at root AND inside a subfolder with overlapping PAT numbers.
    should_block = len(non_empty_parents) >= 2
    if not should_block and has_root_models and len(non_empty_parents) == 1:
        root_nums = {
            extract_pat_num_fn(clean_segment_fn(os.path.basename(d)), i)
            for i, d in enumerate(groups[""], start=1)
        }
        sub_nums = {
            extract_pat_num_fn(clean_segment_fn(os.path.basename(d)), i)
            for i, d in enumerate(groups[non_empty_parents[0]], start=1)
        }
        should_block = bool(root_nums & sub_nums)

    if not should_block:
        return None

    labels: List[str] = []
    for p in non_empty_parents:
        leaf = clean_segment_fn(os.path.basename(p)) or p
        count = len(groups[p])
        labels.append(f"«{leaf}» ({count} نموذج)")
    if has_root_models:
        labels.append(f"«المجلد الرئيسي» ({len(groups[''])} نموذج)")

    preview = "، ".join(labels[:6])
    extra = f" و({len(labels) - 6}) مجموعات أخرى" if len(labels) > 6 else ""
    return (
        f"تم اكتشاف أكثر من مادة أو مجموعة نماذج داخل الحزمة المرفوعة ({preview}{extra}). "
        "يُمنع خلط أكثر من مادة في اختبار واحد — يرجى رفع كل مادة (أو مجموعة نماذج) على حدة."
    )
