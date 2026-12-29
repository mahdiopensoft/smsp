"""
Scalable Server-Side Summary & Paginated Center Progress Queries for `DirectPrintJob`.
Handles thousands of centers / 10,000+ envelopes with lightweight SQL aggregation,
search, status/governorate filters, live throughput & ETA, and legacy fallback.
"""
from __future__ import annotations

from collections import OrderedDict
import math
from pathlib import Path
from typing import Any

from django.conf import settings
from django.db.models import Count, Max, Min, Q, Sum

from exams.models.DirectPrintJob import DirectPrintJob
from exams.models.DirectPrintJobItem import DirectPrintJobItem

_DONE_STATUSES = (
    DirectPrintJobItem.Status.SENT_TO_PRINTER,
    DirectPrintJobItem.Status.PDF_READY,
    DirectPrintJobItem.Status.CONFIRMED,
)


def compute_job_speed_and_eta(job: DirectPrintJob) -> tuple[float, int | None]:
    """Compute live throughput (`sheets_per_sec`) and estimated remaining seconds (`eta_seconds`)."""
    done_sheets = int(job.processed_sheets or 0)
    total_sheets = int(job.total_sheets or 0)
    elapsed_ms = int(job.elapsed_ms or 0)
    if done_sheets <= 0 or elapsed_ms <= 0:
        return 0.0, None
    sps = round(done_sheets / max(0.1, elapsed_ms / 1000.0), 1)
    if job.status not in (
        DirectPrintJob.Status.QUEUED,
        DirectPrintJob.Status.RENDERING,
        DirectPrintJob.Status.SPOOLING,
    ):
        return sps, 0
    rem_sheets = max(0, total_sheets - done_sheets)
    eta = int(math.ceil(rem_sheets / max(0.5, sps))) if rem_sheets > 0 else 0
    return sps, eta


def build_job_summary_payload(job: DirectPrintJob) -> dict[str, Any]:
    """Compact (~700 byte) job summary for high-frequency polling & active-jobs strip."""
    total_env = int(job.total_envelopes or 0)
    done_env = int(job.completed_envelopes or 0)
    fail_env = int(job.failed_envelopes or 0)
    pct = min(100, int(round((done_env / total_env) * 100))) if total_env else 0
    has_artifact = bool(job.artifact_rel_path) and (Path(settings.MEDIA_ROOT) / job.artifact_rel_path).is_file()
    sps, eta = compute_job_speed_and_eta(job)
    resumable_statuses = (
        DirectPrintJob.Status.PAUSED_CHECKPOINT, DirectPrintJob.Status.CANCELLED,
        DirectPrintJob.Status.PARTIALLY_FAILED, DirectPrintJob.Status.FAILED,
    )
    needs_more_work = (done_env < total_env) or (fail_env > 0) or (
        job.execution_mode == DirectPrintJob.ExecutionMode.MASTER_PDF and not has_artifact
    )
    can_resume = (job.status in resumable_statuses) and needs_more_work
    status_display = (
        'متوقف مؤقتاً — بانتظار الاستئناف'
        if job.status == DirectPrintJob.Status.PAUSED_CHECKPOINT
        else job.get_status_display()
    )
    return {
        'id': job.id,
        'reference_code': job.reference_code,
        'exam_id': job.exam_id,
        'exam_title': job.exam.title if job.exam_id and getattr(job, 'exam', None) else '',
        'execution_mode': job.execution_mode,
        'execution_mode_display': job.get_execution_mode_display(),
        'packaging_mode': getattr(job, 'packaging_mode', 'zip_by_envelope'),
        'packaging_mode_display': job.get_packaging_mode_display() if hasattr(job, 'get_packaging_mode_display') else '',
        'job_scope': job.job_scope,
        'job_scope_display': job.get_job_scope_display(),
        'document_track': job.document_track,
        'document_track_display': job.get_document_track_display(),
        'paper_layout': job.paper_layout,
        'report_placement': job.report_placement,
        'pause_policy': job.pause_policy,
        'printer_id': job.printer_id,
        'printer_name': job.printer.name if job.printer_id and getattr(job, 'printer', None) else '',
        'center_name': job.exam_center.name_ar if job.exam_center_id and getattr(job, 'exam_center', None) else '',
        'status': job.status,
        'status_display': status_display,
        'can_resume': can_resume,
        'total_centers': int(job.total_centers or 0),
        'completed_centers': int(job.completed_centers or 0),
        'total_envelopes': total_env,
        'completed_envelopes': done_env,
        'confirmed_envelopes': int(job.confirmed_envelopes or 0),
        'failed_envelopes': fail_env,
        'total_sheets': int(job.total_sheets or 0),
        'processed_sheets': int(job.processed_sheets or 0),
        'progress_pct': pct,
        'current_envelope_code': job.current_envelope_code or '',
        'elapsed_ms': int(job.elapsed_ms or 0),
        'sheets_per_sec': sps,
        'eta_seconds': eta,
        'has_download_pdf': has_artifact,
        'artifact_filename': job.artifact_filename or f"{job.reference_code}.zip",
        'artifact_size_bytes': int(job.artifact_size_bytes or 0),
        'error_code': job.error_code or '',
        'error_message': job.error_message or '',
        'celery_task_id': job.celery_task_id or '',
        'started_at': job.started_at.isoformat() if job.started_at else None,
        'finished_at': job.finished_at.isoformat() if job.finished_at else None,
        'confirmed_at': job.confirmed_at.isoformat() if job.confirmed_at else None,
        'created_at': job.created_at.isoformat() if job.created_at else None,
    }


def _derive_center_status(r: dict[str, Any], *, job_stopped: bool = False) -> str:
    n = int(r['envelopes_count'] or 0)
    if int(r['failed_count'] or 0) > 0:
        return 'failed'
    if n > 0 and int(r['confirmed_count'] or 0) >= n:
        return 'confirmed'
    if n > 0 and int(r['completed_count'] or 0) >= n:
        return 'sent_to_printer' if int(r['sent_count'] or 0) > 0 else 'pdf_ready'
    if not job_stopped and (int(r['processing_count'] or 0) > 0 or (0 < int(r['completed_count'] or 0) < n)):
        return 'processing'
    if job_stopped and 0 < int(r['completed_count'] or 0) < n:
        return 'paused'
    return 'pending'


def _query_legacy_json_centers(job: DirectPrintJob, *, page: int, page_size: int, search: str, status_filter: str):
    """Backwards-compatible grouping for older jobs created before `DirectPrintJobItem` existed."""
    groups: OrderedDict[str, dict[str, Any]] = OrderedDict()
    for it in (job.items_progress or []):
        cname = str(it.get('center_name') or 'مركز غير محدد').strip()
        sk = str(it.get('site_key') or cname)
        g = groups.get(sk)
        if not g:
            g = {
                'site_key': sk, 'center_code': '', 'center_name': cname,
                'governorate_id': None, 'governorate_name': '', 'directorate_id': None, 'directorate_name': '',
                'envelopes_count': 0, 'completed_count': 0, 'confirmed_count': 0,
                'failed_count': 0, 'processing_count': 0, 'sent_count': 0,
                'total_sheets': 0, 'total_elapsed_ms': 0,
                'seat_from': it.get('seat_from') or '', 'seat_to': it.get('seat_to') or '',
                'can_download_center': False,
            }
            groups[sk] = g
        g['envelopes_count'] += 1
        g['total_sheets'] += int(it.get('sheets') or 0)
        g['total_elapsed_ms'] += int(it.get('elapsed_ms') or 0)
        if it.get('seat_to'):
            g['seat_to'] = it['seat_to']
        st = it.get('status')
        if st == 'confirmed':
            g['confirmed_count'] += 1
            g['completed_count'] += 1
        elif st == 'sent_to_printer':
            g['sent_count'] += 1
            g['completed_count'] += 1
        elif st == 'pdf_ready':
            g['completed_count'] += 1
        elif st == 'processing':
            g['processing_count'] += 1
        elif st == 'failed':
            g['failed_count'] += 1

    rows = []
    q_low = (search or '').strip().lower()
    for g in groups.values():
        g['status'] = _derive_center_status(g)
        if q_low and q_low not in g['center_name'].lower():
            continue
        if status_filter and status_filter != 'all' and g['status'] != status_filter:
            continue
        rows.append(g)

    total = len(rows)
    num_pages = max(1, math.ceil(total / page_size))
    page = max(1, min(page, num_pages))
    start = (page - 1) * page_size
    return {
        'results': rows[start:start + page_size],
        'pagination': {'count': total, 'num_pages': num_pages, 'current_page': page, 'page_size': page_size},
        'governorates': [],
    }


def query_paginated_job_centers(
    job: DirectPrintJob,
    *,
    page: int = 1,
    page_size: int = 10,
    search: str = '',
    status_filter: str = 'all',
    governorate_id: int | None = None,
    directorate_id: int | None = None,
) -> dict[str, Any]:
    """Server-paginated SQL grouping of `DirectPrintJobItem` rows by center (handles 10,000+ items)."""
    base_qs = DirectPrintJobItem.objects.filter(job=job, is_deleted=False)
    if not base_qs.exists():
        return _query_legacy_json_centers(job, page=page, page_size=page_size, search=search, status_filter=status_filter)

    govs = list(
        base_qs.exclude(governorate_id_val__isnull=True)
        .values('governorate_id_val', 'governorate_name')
        .distinct()
        .order_by('governorate_name')
    )
    gov_options = [{'id': g['governorate_id_val'], 'name': g['governorate_name']} for g in govs]

    qs = base_qs
    if governorate_id:
        qs = qs.filter(governorate_id_val=governorate_id)
    if directorate_id:
        qs = qs.filter(directorate_id_val=directorate_id)
    q_str = (search or '').strip()
    if q_str:
        qs = qs.filter(
            Q(center_name__icontains=q_str)
            | Q(center_code__icontains=q_str)
            | Q(governorate_name__icontains=q_str)
            | Q(directorate_name__icontains=q_str)
            | Q(envelope_code__icontains=q_str)
            | Q(seat_from__icontains=q_str)
            | Q(seat_to__icontains=q_str)
        )

    grouped = list(
        qs.values(
            'site_key', 'center_code', 'center_name',
            'governorate_id_val', 'governorate_name',
            'directorate_id_val', 'directorate_name',
        )
        .annotate(
            min_seq=Min('sequence'),
            envelopes_count=Count('id'),
            completed_count=Count('id', filter=Q(status__in=_DONE_STATUSES)),
            confirmed_count=Count('id', filter=Q(status=DirectPrintJobItem.Status.CONFIRMED)),
            failed_count=Count('id', filter=Q(status=DirectPrintJobItem.Status.FAILED)),
            processing_count=Count('id', filter=Q(status=DirectPrintJobItem.Status.PROCESSING)),
            sent_count=Count('id', filter=Q(status=DirectPrintJobItem.Status.SENT_TO_PRINTER)),
            ready_files_count=Count('id', filter=Q(status__in=_DONE_STATUSES) & ~Q(artifact_rel_path='')),
            total_sheets=Sum('sheets'),
            total_elapsed_ms=Sum('elapsed_ms'),
            seat_from=Min('seat_from'),
            seat_to=Max('seat_to'),
        )
        .order_by('min_seq', 'site_key')
    )

    is_archive_mode = job.execution_mode == DirectPrintJob.ExecutionMode.MASTER_PDF
    job_stopped = job.status in (DirectPrintJob.Status.PAUSED_CHECKPOINT, DirectPrintJob.Status.CANCELLED)
    normalized = []
    for r in grouped:
        st = _derive_center_status(r, job_stopped=job_stopped)
        if status_filter and status_filter != 'all':
            if status_filter == 'completed' and st not in ('pdf_ready', 'sent_to_printer', 'confirmed'):
                continue
            elif status_filter != 'completed' and st != status_filter:
                continue
        n_env = int(r['envelopes_count'] or 0)
        ready_files = int(r['ready_files_count'] or 0)
        normalized.append({
            'site_key': r['site_key'],
            'center_code': r['center_code'] or '',
            'center_name': r['center_name'] or 'مركز غير محدد',
            'governorate_id': r['governorate_id_val'],
            'governorate_name': r['governorate_name'] or '',
            'directorate_id': r['directorate_id_val'],
            'directorate_name': r['directorate_name'] or '',
            'envelopes_count': n_env,
            'completed_count': int(r['completed_count'] or 0),
            'confirmed_count': int(r['confirmed_count'] or 0),
            'failed_count': int(r['failed_count'] or 0),
            'processing_count': int(r['processing_count'] or 0),
            'total_sheets': int(r['total_sheets'] or 0),
            'total_elapsed_ms': int(r['total_elapsed_ms'] or 0),
            'seat_from': r['seat_from'] or '',
            'seat_to': r['seat_to'] or '',
            'status': st,
            'can_download_center': is_archive_mode and n_env > 0 and ready_files >= n_env,
        })

    total = len(normalized)
    page_size = max(1, min(100, int(page_size or 10)))
    num_pages = max(1, math.ceil(total / page_size))
    page = max(1, min(int(page or 1), num_pages))
    start = (page - 1) * page_size
    return {
        'results': normalized[start:start + page_size],
        'pagination': {'count': total, 'num_pages': num_pages, 'current_page': page, 'page_size': page_size},
        'governorates': gov_options,
    }


def query_center_job_items(job: DirectPrintJob, site_key: str) -> list[dict[str, Any]]:
    """Return all individual envelope rows for ONE expanded center."""
    qs = DirectPrintJobItem.objects.filter(job=job, site_key=site_key, is_deleted=False).order_by('sequence', 'id')
    if not qs.exists() and job.items_progress:
        return [
            {
                'envelope_id': it.get('envelope_id'),
                'envelope_code': it.get('envelope_code'),
                'envelope_number': it.get('envelope_number') or 1,
                'seat_from': it.get('seat_from') or '',
                'seat_to': it.get('seat_to') or '',
                'sheets': int(it.get('sheets') or 0),
                'status': it.get('status') or 'pending',
                'elapsed_ms': int(it.get('elapsed_ms') or 0),
                'error': it.get('error') or '',
                'has_pdf': False,
            }
            for it in job.items_progress
            if str(it.get('site_key') or it.get('center_name') or '').strip() == str(site_key).strip()
        ]
    out = []
    for it in qs:
        has_pdf = bool(it.artifact_rel_path) and (Path(settings.MEDIA_ROOT) / it.artifact_rel_path).is_file()
        out.append({
            'id': it.id,
            'envelope_id': it.envelope_id,
            'envelope_code': it.envelope_code,
            'envelope_number': it.envelope_number,
            'seat_from': it.seat_from,
            'seat_to': it.seat_to,
            'sheets': it.sheets,
            'status': it.status,
            'elapsed_ms': it.elapsed_ms,
            'size_bytes': it.size_bytes,
            'error': it.error_message or '',
            'has_pdf': has_pdf,
        })
    return out
