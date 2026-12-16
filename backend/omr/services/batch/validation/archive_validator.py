"""
archive_validator.py — ZIP Bomb & archive security guardrails.
"""

from __future__ import annotations

import os
import zipfile
from dataclasses import dataclass

from .upload_validator import IMAGE_EXTENSIONS, UploadValidationError

# Zip bomb & DoS protection limits
MAX_ZIP_COMPRESSED_BYTES: int = 150 * 1024 * 1024     # 150 MB compressed archive
MAX_ZIP_UNCOMPRESSED_BYTES: int = 500 * 1024 * 1024   # 500 MB total decompressed
MAX_ZIP_ENTRY_BYTES: int = 35 * 1024 * 1024           # 35 MB max single entry
MAX_ZIP_FILE_COUNT: int = 1500                        # Max entries inside archive
MAX_ZIP_COMPRESSION_RATIO: float = 100.0              # Max uncompressed / compressed ratio
NESTED_ARCHIVE_EXTENSIONS = (".zip", ".rar", ".7z", ".tar", ".gz", ".bz2", ".xz")


@dataclass(frozen=True)
class ArchivePolicy:
    max_compressed_bytes: int = MAX_ZIP_COMPRESSED_BYTES
    max_uncompressed_bytes: int = MAX_ZIP_UNCOMPRESSED_BYTES
    max_entry_bytes: int = MAX_ZIP_ENTRY_BYTES
    max_file_count: int = MAX_ZIP_FILE_COUNT
    max_compression_ratio: float = MAX_ZIP_COMPRESSION_RATIO


def _has_path_traversal(member_name: str) -> bool:
    norm = member_name.replace("\\", "/")
    if norm.startswith("/") or norm.startswith("~"):
        return True
    parts = [p for p in norm.split("/") if p]
    return any(p == ".." for p in parts)


def validate_zip_archive(
    zf: zipfile.ZipFile,
    archive_name: str,
    compressed_size: int,
    policy: ArchivePolicy = ArchivePolicy(),
) -> list[zipfile.ZipInfo]:
    """
    Inspect all ZIP headers BEFORE reading any decompressed bytes into memory.
    Protects against:
      - Oversized compressed archive
      - Zip bombs (uncompressed total size & extreme compression ratio)
      - Entry flood (excessive file count)
      - Path traversal (../ or absolute paths)
      - Nested archives (.zip inside .zip)
    Returns the validated list of image ZipInfo entries safe to extract.
    """
    if compressed_size > policy.max_compressed_bytes:
        raise UploadValidationError(
            code="ZIP_TOO_LARGE",
            message=f"حجم الأرشيف المضغوط يتجاوز الحد المسموح: {archive_name}",
            filename=archive_name,
        )

    infos = zf.infolist()
    if len(infos) > policy.max_file_count:
        raise UploadValidationError(
            code="ZIP_TOO_MANY_FILES",
            message=(
                f"عدد الملفات داخل الأرشيف ({len(infos)}) يتجاوز الحد الأقصى المسموح "
                f"({policy.max_file_count}): {archive_name}"
            ),
            filename=archive_name,
        )

    total_uncompressed = 0
    valid_image_entries: list[zipfile.ZipInfo] = []

    for info in infos:
        if info.is_dir():
            continue

        if _has_path_traversal(info.filename):
            raise UploadValidationError(
                code="ZIP_PATH_TRAVERSAL",
                message=f"مسار غير آمن داخل الأرشيف المضغوط: {info.filename}",
                filename=archive_name,
            )

        base_name = os.path.basename(info.filename)
        if not base_name or base_name.startswith(".") or "__MACOSX" in info.filename:
            continue

        ext = os.path.splitext(base_name)[1].lower()
        if ext in NESTED_ARCHIVE_EXTENSIONS:
            raise UploadValidationError(
                code="ZIP_NESTED_ARCHIVE",
                message=f"الأرشيفات المتداخلة غير مسموحة لأسباب أمنية ({base_name}) داخل {archive_name}",
                filename=archive_name,
            )

        if info.file_size > policy.max_entry_bytes:
            raise UploadValidationError(
                code="ZIP_ENTRY_TOO_LARGE",
                message=f"حجم الملف داخل الأرشيف يتجاوز الحد المسموح ({base_name}): {archive_name}",
                filename=archive_name,
            )

        total_uncompressed += info.file_size
        if total_uncompressed > policy.max_uncompressed_bytes:
            raise UploadValidationError(
                code="ZIP_BOMB_DETECTED",
                message=f"الحجم الإجمالي بعد فك الضغط يتجاوز الحد الآمن (اشتباه Zip Bomb): {archive_name}",
                filename=archive_name,
            )

        if info.compress_size > 0:
            ratio = float(info.file_size) / float(info.compress_size)
            if ratio > policy.max_compression_ratio and info.file_size > 1024 * 1024:
                raise UploadValidationError(
                    code="ZIP_BOMB_RATIO",
                    message=(
                        f"نسبة ضغط غير طبيعية ({ratio:.1f}x) في الملف {base_name} "
                        f"(حماية Zip Bomb): {archive_name}"
                    ),
                    filename=archive_name,
                )
        elif info.file_size > 1024 * 1024:
            raise UploadValidationError(
                code="ZIP_BOMB_ZERO_COMPRESSED",
                message=f"بيانات ضغط غير صالحة للملف {base_name}: {archive_name}",
                filename=archive_name,
            )

        if ext in IMAGE_EXTENSIONS:
            valid_image_entries.append(info)

    return valid_image_entries
