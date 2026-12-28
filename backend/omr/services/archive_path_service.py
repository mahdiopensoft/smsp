"""Hierarchical, crash-safe filesystem archive manager for scanned OMR sheets."""

from __future__ import annotations

import hashlib
import json
import os
import re
from pathlib import Path
from typing import Any

from django.conf import settings
from django.utils import timezone

_SAFE_RE = re.compile(r"[^A-Za-z0-9_-]+")


def get_archive_root() -> Path:
    """Return configured archive root (`OMR_ARCHIVE_DIR` or `MEDIA_ROOT/omr_archive`)."""
    env_dir = os.environ.get("OMR_ARCHIVE_DIR", "").strip()
    if env_dir:
        root = Path(env_dir)
    else:
        media_root = Path(getattr(settings, "MEDIA_ROOT", ".") or ".")
        root = media_root / "omr_archive"
    root.mkdir(parents=True, exist_ok=True)
    return root


def _safe_slug(value: Any, fallback: str = "unknown") -> str:
    text = str(value or "").strip()
    cleaned = _SAFE_RE.sub("_", text).strip("_")
    return cleaned[:48] if cleaned else fallback


def compute_sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def resolve_exam_archive_root(exam) -> Path:
    year_obj = getattr(exam, "year", None)
    year_raw = (
        getattr(year_obj, "hijri_year", None)
        or getattr(year_obj, "gregorian_year", None)
        or getattr(exam, "year_id", None)
        or "no_year"
    )
    year_seg = _safe_slug(year_raw, "no_year")
    exam_seg = f"exam_{exam.id}"
    return get_archive_root() / year_seg / exam_seg


def resolve_raw_batch_dir(exam, batch_id: int | str, scope_label: str = "") -> Path:
    day = timezone.now().strftime("%Y-%m-%d")
    scope = _safe_slug(scope_label, "") if scope_label else ""
    folder = f"{day}_{scope}_b{_safe_slug(batch_id)}" if scope else f"{day}_b{_safe_slug(batch_id)}"
    path = resolve_exam_archive_root(exam) / "_raw_batches" / folder
    path.mkdir(parents=True, exist_ok=True)
    return path


def resolve_quarantine_dir(exam, reason: str) -> Path:
    path = resolve_exam_archive_root(exam) / "_quarantine" / _safe_slug(reason, "other")
    path.mkdir(parents=True, exist_ok=True)
    return path


def resolve_envelope_archive_dir(
    exam,
    envelope=None,
    registration=None,
    center_obj=None,
) -> Path:
    """Resolve `gov_{g}/dir_{d}/ctr_{c}_{code}/env_{ENV_CODE}` deterministically."""
    profile = getattr(registration, "student_profile", None) if registration else None
    center = (
        center_obj
        or getattr(registration, "exam_center", None)
        or getattr(profile, "exam_center", None)
        or getattr(envelope, "exam_center", None)
    )
    gov_id = (
        getattr(center, "governorate_id", None)
        or getattr(envelope, "governorate_id", None)
        or getattr(exam, "governorate_id", None)
        or 0
    )
    dir_id = (
        getattr(center, "directorate_id", None)
        or getattr(envelope, "directorate_id", None)
        or getattr(exam, "directorate_id", None)
        or 0
    )
    ctr_id = getattr(center, "id", None) or 0
    ctr_code = _safe_slug(getattr(center, "code", None), "ctr")

    if envelope is not None:
        env_seg = f"env_{_safe_slug(getattr(envelope, 'envelope_code', None), str(envelope.id))}"
    else:
        env_seg = "_unassigned"

    return (
        resolve_exam_archive_root(exam)
        / f"gov_{gov_id}"
        / f"dir_{dir_id}"
        / f"ctr_{ctr_id}_{ctr_code}"
        / env_seg
    )


def resolve_sheet_archive_dir(
    exam,
    envelope=None,
    registration=None,
    kind: str = "raw",
    center_obj=None,
) -> Path:
    safe_kind = _safe_slug(kind, "raw")
    path = (
        resolve_envelope_archive_dir(
            exam,
            envelope=envelope,
            registration=registration,
            center_obj=center_obj,
        )
        / safe_kind
    )
    path.mkdir(parents=True, exist_ok=True)
    return path


def save_bytes_atomic(target_dir: Path, filename: str, data: bytes) -> Path:
    """Write bytes atomically (`.tmp` -> rename) so power loss never leaves corrupt files."""
    target_dir.mkdir(parents=True, exist_ok=True)
    stem = _safe_slug(Path(filename).stem, "sheet")
    ext = Path(filename).suffix.lower() or ".png"
    if not re.fullmatch(r"\.[a-z0-9]{1,8}", ext):
        ext = ".png"
    dest = target_dir / f"{stem}{ext}"
    tmp = target_dir / f".{stem}.{os.getpid()}.tmp"
    with open(tmp, "wb") as fh:
        fh.write(data)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, dest)
    return dest


def to_relative_archive_path(abs_path: Path) -> str:
    """Return path relative to MEDIA_ROOT when inside MEDIA_ROOT, else relative to archive root."""
    media_root = Path(getattr(settings, "MEDIA_ROOT", ".") or ".").resolve()
    resolved = abs_path.resolve()
    try:
        return str(resolved.relative_to(media_root))
    except ValueError:
        return str(resolved.relative_to(get_archive_root().resolve()))


def write_envelope_manifest(envelope, extra: dict[str, Any] | None = None) -> Path:
    """Persist `manifest.json` inside the envelope's folder for backup & offline audit."""
    from academic.models.schools.ExamCenter import ExamCenter
    from omr.models.OMRQuarantineItem import OMRQuarantineItem
    from omr.services.envelope_lookup_service import resolve_envelope_centers
    from submissions.models.Submission import Submission

    center_obj = envelope.exam_center
    if center_obj is None:
        rc = resolve_envelope_centers([envelope.id]).get(envelope.id)
        if rc and rc[0]:
            center_obj = ExamCenter.objects.filter(id=rc[0]).first()

    env_dir = resolve_envelope_archive_dir(envelope.exam, envelope=envelope, center_obj=center_obj)
    env_dir.mkdir(parents=True, exist_ok=True)

    archived_qs = (
        Submission.objects.filter(envelope=envelope, is_deleted=False)
        .select_related("registration", "exam_version")
        .order_by("id")
    )
    files = [
        {
            "submission_id": s.id,
            "seat_number": getattr(s.registration, "seatNumber", "") if s.registration else "",
            "model_code": getattr(s.exam_version, "versionCode", "") if s.exam_version else "",
            "archive_path": s.archive_path,
            "source_filename": s.source_filename,
            "source_page_number": s.source_page_number,
            "sha256": s.file_sha256,
            "status": s.status,
        }
        for s in archived_qs
    ]
    quarantine_pending = OMRQuarantineItem.objects.filter(
        expected_envelope=envelope,
        status=OMRQuarantineItem.Status.PENDING,
        is_deleted=False,
    ).count()

    manifest = {
        "envelope_id": envelope.id,
        "envelope_code": envelope.envelope_code,
        "exam_id": envelope.exam_id,
        "envelope_status": envelope.status,
        "expected_students": int(envelope.students_count or 0),
        "received_sheets_count": envelope.received_sheets_count,
        "archived_sheets_count": len(files),
        "quarantine_pending_count": quarantine_pending,
        "updated_at": timezone.now().isoformat(),
        "files": files,
    }
    if extra:
        manifest.update(extra)

    manifest_path = env_dir / "manifest.json"
    tmp_path = env_dir / f".manifest.{os.getpid()}.tmp"
    payload = json.dumps(manifest, ensure_ascii=False, indent=2).encode("utf-8")
    with open(tmp_path, "wb") as fh:
        fh.write(payload)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp_path, manifest_path)
    return manifest_path
