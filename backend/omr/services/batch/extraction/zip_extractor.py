"""
zip_extractor.py — Zip-bomb-hardened ZIP archive extraction.
"""

from __future__ import annotations

import io
import os
import zipfile
from typing import List, Tuple

from ..validation import ArchivePolicy, UploadValidationError, validate_zip_archive
from .tiff_extractor import extract_multipage_tiff

_READ_CHUNK_SIZE = 64 * 1024  # 64 KB


def _read_entry_bounded(
    zf: zipfile.ZipFile,
    info: zipfile.ZipInfo,
    *,
    max_entry_bytes: int,
    remaining_budget: int,
    archive_name: str,
) -> bytes:
    """
    Stream-read a ZIP entry with hard byte ceilings to defeat spoofed ZIP headers
    where ZipInfo.file_size under-reports the real decompressed payload size.
    """
    chunks: List[bytes] = []
    read_total = 0
    cap = min(max_entry_bytes, remaining_budget)
    with zf.open(info, "r") as stream:
        while True:
            chunk = stream.read(_READ_CHUNK_SIZE)
            if not chunk:
                break
            read_total += len(chunk)
            if read_total > cap:
                raise UploadValidationError(
                    code="ZIP_BOMB_DETECTED",
                    message=(
                        f"تجاوز حجم البيانات الفعلي بعد فك الضغط الحد الآمن "
                        f"(حماية Zip Bomb): {archive_name}"
                    ),
                    filename=archive_name,
                )
            chunks.append(chunk)
    return b"".join(chunks)


def extract_zip_images(
    archive_name: str,
    file_bytes: bytes,
    *,
    policy: ArchivePolicy = ArchivePolicy(),
) -> List[Tuple[str, bytes]]:
    """
    Validate and extract image entries from a ZIP archive with full Zip Bomb protection.
    """
    try:
        zf = zipfile.ZipFile(io.BytesIO(file_bytes))
    except zipfile.BadZipFile as exc:
        raise UploadValidationError(
            code="CORRUPTED_ZIP",
            message=f"ملف ZIP تالف أو غير صالح: {archive_name}",
            filename=archive_name,
        ) from exc

    extracted: List[Tuple[str, bytes]] = []
    with zf:
        valid_entries = validate_zip_archive(
            zf,
            archive_name=archive_name,
            compressed_size=len(file_bytes),
            policy=policy,
        )
        remaining_budget = policy.max_uncompressed_bytes
        for info in valid_entries:
            zname = os.path.basename(info.filename)
            zbytes = _read_entry_bounded(
                zf,
                info,
                max_entry_bytes=policy.max_entry_bytes,
                remaining_budget=remaining_budget,
                archive_name=archive_name,
            )
            remaining_budget -= len(zbytes)
            if zname.lower().endswith((".tif", ".tiff")):
                extracted.extend(extract_multipage_tiff(zname, zbytes))
            else:
                extracted.append((zname, zbytes))

    return extracted
