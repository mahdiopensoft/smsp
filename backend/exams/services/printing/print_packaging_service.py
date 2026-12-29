"""
Official Naming & Hierarchical ZIP Packaging Engine for High-Volume Exam Printing.
Supports:
  - `zip_by_envelope` (Default): Governorate / Directorate / Center / Envelope PDFs
  - `zip_by_center`:             Governorate / Directorate / Merged Center PDFs
Uses `ZIP_STORED` (zero redundant deflate CPU overhead on compressed PDF streams),
UTF-8 Arabic paths sanitized for Windows & Linux MAX_PATH safety, and includes an
Excel-ready UTF-8 BOM delivery manifest (`فهرس_التسليم_والأعداد.csv`) with SHA-256 hashes.
"""
from __future__ import annotations

import csv
import hashlib
import io
import re
import zipfile
from collections import OrderedDict
from pathlib import Path
from typing import Iterable

from django.conf import settings
from django.utils import timezone
import pypdf

_FORBIDDEN_PATH_RE = re.compile(r'[<>:"/\\|?*\x00-\x1f]+')
_MULTI_SEP_RE = re.compile(r'[\s_]+')

_TRACK_AR_LABELS = {
    'questions': 'أوراق_الأسئلة',
    'omr_sheets': 'أوراق_التظليل_OMR',
    'envelope_covers': 'أغلفة_المظاريف_A3',
}


def sanitize_path_segment(value: str, fallback: str = 'غير_محدد', max_len: int = 58) -> str:
    """Produce a clean Arabic/Latin Windows+Linux safe folder or filename segment."""
    cleaned = _FORBIDDEN_PATH_RE.sub('_', str(value or '').strip())
    cleaned = _MULTI_SEP_RE.sub('_', cleaned).strip('._ ')
    if not cleaned:
        return fallback
    if len(cleaned) > max_len:
        cleaned = cleaned[:max_len].rstrip('._ ')
    return cleaned or fallback


def resolve_exam_name_parts(exam) -> tuple[str, str]:
    """Return clean `(subject_label, stage_or_track_label)` for official filenames."""
    subj = ''
    if getattr(exam, 'subject_id', None) and getattr(exam, 'subject', None):
        subj = getattr(exam.subject, 'name_ar', '') or ''
    elif getattr(exam, 'school_subject_id', None) and getattr(exam, 'school_subject', None):
        subj = getattr(exam.school_subject, 'name_ar', '') or ''
    elif getattr(exam, 'class_subject_id', None) and getattr(exam, 'class_subject', None):
        ss = getattr(exam.class_subject, 'school_subject', None)
        subj = getattr(ss, 'name_ar', '') if ss else ''
    subj = subj.strip() or (getattr(exam, 'title', '') or 'اختبار').strip()

    track = ''
    if getattr(exam, 'class_track_id', None) and getattr(exam, 'class_track', None):
        ct = exam.class_track
        track = getattr(ct, 'name_ar', '') or str(ct)
    return sanitize_path_segment(subj, 'اختبار', 42), sanitize_path_segment(track, '', 36) if track else ''


def build_envelope_pdf_filename(item) -> str:
    """Official human-readable filename for a single envelope PDF inside its center folder."""
    num = str(int(item.envelope_number or 1)).zfill(2)
    s_from = sanitize_path_segment(item.seat_from, '', 18)
    s_to = sanitize_path_segment(item.seat_to, '', 18)
    seat_part = f"_جلوس_{s_from}-{s_to}" if (s_from or s_to) else ''
    sheets = int(item.sheets or 0)
    return f"مظروف_{num}{seat_part}_({sheets}_ورقة).pdf"


def build_center_folder_name(center_code: str, center_name: str) -> str:
    code = sanitize_path_segment(center_code, '', 18)
    name = sanitize_path_segment(center_name, 'مركز', 44)
    return f"{code}_{name}" if (code and not name.startswith(code)) else name


def build_center_pdf_filename(center_code: str, center_name: str, envelopes_count: int, total_sheets: int) -> str:
    base = build_center_folder_name(center_code, center_name)
    return f"{base}_({envelopes_count}_مظروف_{total_sheets}_ورقة).pdf"


def build_official_job_archive_name(job, scope_hint: str = '') -> str:
    """Official human-readable `.zip` filename replacing raw `PRN-..._omr_sheets.pdf`."""
    subj, track = resolve_exam_name_parts(job.exam)
    track_lbl = _TRACK_AR_LABELS.get(job.document_track, 'أوراق_الاختبار')
    mode_lbl = 'حسب_المراكز' if job.packaging_mode == 'zip_by_center' else 'حسب_المظاريف'
    date_str = timezone.localdate().strftime('%Y-%m-%d')
    parts = [subj]
    if track and track not in subj:
        parts.append(track)
    parts.append(track_lbl)
    if scope_hint:
        parts.append(sanitize_path_segment(scope_hint, '', 36))
    parts.extend([mode_lbl, date_str])
    return '_'.join(p for p in parts if p) + '.zip'


def job_dir(reference_code: str) -> Path:
    d = Path(settings.MEDIA_ROOT) / 'direct_print_jobs' / reference_code
    d.mkdir(parents=True, exist_ok=True)
    return d


def write_envelope_artifact(reference_code: str, envelope_code: str, pdf_bytes: bytes) -> tuple[str, str]:
    """Persist one rendered envelope PDF to disk and return `(rel_path, sha256_hex)`."""
    env_dir = job_dir(reference_code) / 'envelopes'
    env_dir.mkdir(parents=True, exist_ok=True)
    safe_code = sanitize_path_segment(envelope_code, 'env', 60)
    out_path = env_dir / f"{safe_code}.pdf"
    out_path.write_bytes(pdf_bytes)
    rel_path = f"direct_print_jobs/{reference_code}/envelopes/{safe_code}.pdf"
    digest = hashlib.sha256(pdf_bytes).hexdigest()
    return rel_path, digest


def _merge_center_pdfs_to_file(items: list, out_file: Path) -> tuple[int, str]:
    """Merge only ONE center's envelope PDFs on disk (low RAM) and return `(size_bytes, sha256_hex)`."""
    writer = pypdf.PdfWriter()
    for it in items:
        if not it.artifact_rel_path:
            continue
        src = Path(settings.MEDIA_ROOT) / it.artifact_rel_path
        if src.is_file():
            writer.append(str(src))
    writer.compress_identical_objects()
    with out_file.open('wb') as fh:
        writer.write(fh)
    raw = out_file.read_bytes()
    return len(raw), hashlib.sha256(raw).hexdigest()


def _build_manifest_csv_bytes(rows: list[dict]) -> bytes:
    """Build Excel-compatible UTF-8 BOM CSV manifest summarizing packaged files & SHA-256 checksums."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([
        'م', 'المحافظة', 'المديرية', 'رمز المركز', 'المركز الامتحاني',
        'عدد المظاريف / رمز المظروف', 'من جلوس', 'إلى جلوس', 'عدد الأوراق',
        'المسار داخل الأرشيف', 'بصمة التحقق SHA-256',
    ])
    for idx, r in enumerate(rows, start=1):
        writer.writerow([
            idx, r['gov'], r['dir'], r['center_code'], r['center_name'],
            r['env_label'], r['seat_from'], r['seat_to'], r['sheets'],
            r['arc_path'], r['sha256'],
        ])
    return ('\ufeff' + buf.getvalue()).encode('utf-8')


def build_job_zip_archive(job, ready_items: Iterable) -> tuple[str, str, int]:
    """
    Package all ready envelope PDFs of `job` into a clean hierarchical ZIP (`ZIP_STORED`):
      - `zip_by_envelope`: root / Gov / Dir / Center / Envelope.pdf
      - `zip_by_center`:   root / Gov / Dir / Center.pdf
    Returns `(artifact_rel_path, official_filename, size_bytes)`.
    """
    items_list = list(ready_items)
    if not items_list:
        raise ValueError('لا توجد ملفات مظاريف جاهزة للتغليف في الأرشيف.')

    subj, _ = resolve_exam_name_parts(job.exam)
    track_lbl = _TRACK_AR_LABELS.get(job.document_track, 'أوراق_الاختبار')
    root_folder = sanitize_path_segment(f"{subj}_{track_lbl}", 'حزمة_الطباعة', 56)

    # Group by (gov, dir, site_key) preserving execution order
    gov_order: OrderedDict[str, int] = OrderedDict()
    dir_order: dict[str, OrderedDict[str, int]] = {}
    centers_map: OrderedDict[tuple[str, str, str], list] = OrderedDict()

    for it in items_list:
        gov_n = (it.governorate_name or 'غير_محدد').strip()
        dir_n = (it.directorate_name or 'غير_محدد').strip()
        if gov_n not in gov_order:
            gov_order[gov_n] = len(gov_order) + 1
            dir_order[gov_n] = OrderedDict()
        if dir_n not in dir_order[gov_n]:
            dir_order[gov_n][dir_n] = len(dir_order[gov_n]) + 1
        key = (gov_n, dir_n, it.site_key or it.center_name or str(it.id))
        centers_map.setdefault(key, []).append(it)

    scope_hint = ''
    if len(centers_map) == 1:
        only_items = next(iter(centers_map.values()))
        scope_hint = build_center_folder_name(only_items[0].center_code, only_items[0].center_name)
    elif len(gov_order) == 1:
        only_gov = next(iter(gov_order.keys()))
        only_dirs = dir_order[only_gov]
        scope_hint = f"{only_gov}_{next(iter(only_dirs.keys()))}" if len(only_dirs) == 1 else only_gov

    official_name = build_official_job_archive_name(job, scope_hint=scope_hint)
    rel_zip = f"direct_print_jobs/{job.reference_code}/package.zip"
    zip_path = Path(settings.MEDIA_ROOT) / rel_zip
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    centers_cache_dir = job_dir(job.reference_code) / 'centers'
    if job.packaging_mode == 'zip_by_center':
        centers_cache_dir.mkdir(parents=True, exist_ok=True)

    manifest_rows: list[dict] = []
    with zipfile.ZipFile(zip_path, mode='w', compression=zipfile.ZIP_STORED, allowZip64=True) as zf:
        for (gov_n, dir_n, site_key), c_items in centers_map.items():
            g_idx = str(gov_order[gov_n]).zfill(2)
            d_idx = str(dir_order[gov_n][dir_n]).zfill(2)
            gov_seg = f"{g_idx}_{sanitize_path_segment(gov_n, 'محافظة', 36)}"
            dir_seg = f"{d_idx}_{sanitize_path_segment(dir_n, 'مديرية', 36)}"
            first = c_items[0]

            if job.packaging_mode == 'zip_by_center':
                total_sh = sum(int(x.sheets or 0) for x in c_items)
                pdf_name = build_center_pdf_filename(first.center_code, first.center_name, len(c_items), total_sh)
                safe_sk = sanitize_path_segment(site_key, 'center', 40)
                merged_path = centers_cache_dir / f"{safe_sk}.pdf"
                _, sha_hex = _merge_center_pdfs_to_file(c_items, merged_path)
                arc_path = f"{root_folder}/{gov_seg}/{dir_seg}/{pdf_name}"
                zf.write(merged_path, arcname=arc_path)
                manifest_rows.append({
                    'gov': gov_n, 'dir': dir_n, 'center_code': first.center_code, 'center_name': first.center_name,
                    'env_label': f"{len(c_items)} مظاريف", 'seat_from': first.seat_from,
                    'seat_to': c_items[-1].seat_to, 'sheets': total_sh, 'arc_path': arc_path, 'sha256': sha_hex,
                })
            else:
                center_seg = build_center_folder_name(first.center_code, first.center_name)
                for it in c_items:
                    if not it.artifact_rel_path:
                        continue
                    src = Path(settings.MEDIA_ROOT) / it.artifact_rel_path
                    if not src.is_file():
                        continue
                    env_pdf_name = build_envelope_pdf_filename(it)
                    arc_path = f"{root_folder}/{gov_seg}/{dir_seg}/{center_seg}/{env_pdf_name}"
                    zf.write(src, arcname=arc_path)
                    manifest_rows.append({
                        'gov': gov_n, 'dir': dir_n, 'center_code': it.center_code, 'center_name': it.center_name,
                        'env_label': it.envelope_code, 'seat_from': it.seat_from,
                        'seat_to': it.seat_to, 'sheets': int(it.sheets or 0),
                        'arc_path': arc_path, 'sha256': it.sha256_hex or '',
                    })

        zf.writestr(f"{root_folder}/فهرس_التسليم_والأعداد.csv", _build_manifest_csv_bytes(manifest_rows))

    return rel_zip, official_name, zip_path.stat().st_size


def build_single_center_download(job, center_items: list) -> tuple[Path, str, str]:
    """
    On-demand download for ONE finished center even while other centers are still generating.
    Returns `(file_path, download_filename, content_type)`.
    """
    ready = [it for it in center_items if it.artifact_rel_path and (Path(settings.MEDIA_ROOT) / it.artifact_rel_path).is_file()]
    if not ready:
        raise ValueError('لم تكتمل ملفات هذا المركز بعد للتنزيل.')
    first = ready[0]
    total_sh = sum(int(x.sheets or 0) for x in ready)
    c_dir = job_dir(job.reference_code) / 'centers'
    c_dir.mkdir(parents=True, exist_ok=True)
    safe_sk = sanitize_path_segment(first.site_key or first.center_name, 'center', 40)

    if job.packaging_mode == 'zip_by_center':
        merged_path = c_dir / f"{safe_sk}.pdf"
        if not merged_path.is_file():
            _merge_center_pdfs_to_file(ready, merged_path)
        fname = build_center_pdf_filename(first.center_code, first.center_name, len(ready), total_sh)
        return merged_path, fname, 'application/pdf'

    zip_path = c_dir / f"{safe_sk}.zip"
    center_seg = build_center_folder_name(first.center_code, first.center_name)
    with zipfile.ZipFile(zip_path, mode='w', compression=zipfile.ZIP_STORED, allowZip64=True) as zf:
        for it in ready:
            src = Path(settings.MEDIA_ROOT) / it.artifact_rel_path
            zf.write(src, arcname=f"{center_seg}/{build_envelope_pdf_filename(it)}")
    fname = f"{center_seg}_({len(ready)}_مظروف_{total_sh}_ورقة).zip"
    return zip_path, fname, 'application/zip'
