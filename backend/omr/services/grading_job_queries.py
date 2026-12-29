"""Indexed SQL queries & summaries for `OMRGradingJob` and `OMRGradingJobItem`."""

from __future__ import annotations

from typing import Any

from django.db.models import Case, Count, IntegerField, Max, Min, Q, Sum, Value, When
from django.utils import timezone

from omr.models.OMRGradingJob import OMRGradingJob
from omr.models.OMRGradingJobItem import OMRGradingJobItem

ACTIVE_JOB_STATUSES = (
    OMRGradingJob.Status.QUEUED,
    OMRGradingJob.Status.RUNNING,
    OMRGradingJob.Status.PAUSED,
)


def build_grading_job_summary(job: OMRGradingJob) -> dict[str, Any]:
    total_s = int(job.total_sheets or 0)
    done_s = int(job.processed_sheets or 0)
    pct = round((done_s / total_s) * 100.0, 1) if total_s > 0 else (100.0 if job.status == OMRGradingJob.Status.COMPLETED else 0.0)
    pct = min(100.0, max(0.0, pct))
    elapsed_s = (int(job.elapsed_ms or 0)) / 1000.0
    if job.started_at:
        end_ts = job.finished_at or timezone.now()
        wall_s = max(0.0, (end_ts - job.started_at).total_seconds())
        if int(job.parallel_workers or 1) > 1 and wall_s > 0.2:
            elapsed_s = wall_s
    sps = round(done_s / elapsed_s, 2) if (done_s > 0 and elapsed_s > 0.2) else 0.0
    eta_s = int(round((total_s - done_s) / sps)) if (sps > 0 and done_s < total_s and job.status == OMRGradingJob.Status.RUNNING) else None

    return {
        "id": job.id,
        "reference_code": job.reference_code,
        "exam_id": job.exam_id,
        "exam_title": getattr(job.exam, "title", "") if job.exam_id else "",
        "job_scope": job.job_scope,
        "job_scope_label": job.get_job_scope_display(),
        "engine_mode": job.engine_mode,
        "dpi": job.dpi,
        "force_regrade": bool(job.force_regrade),
        "pause_policy": job.pause_policy,
        "parallel_workers": int(job.parallel_workers or 1),
        "worker_mode": job.worker_mode,
        "status": job.status,
        "status_label": job.get_status_display(),
        "stage_label": job.stage_label or "",
        "current_envelope_code": job.current_envelope_code or "",
        "total_centers": int(job.total_centers or 0),
        "completed_centers": int(job.completed_centers or 0),
        "total_envelopes": int(job.total_envelopes or 0),
        "completed_envelopes": int(job.completed_envelopes or 0),
        "failed_envelopes": int(job.failed_envelopes or 0),
        "total_sheets": total_s,
        "processed_sheets": done_s,
        "completed_sheets": int(job.completed_sheets or 0),
        "needs_review_sheets": int(job.needs_review_sheets or 0),
        "failed_sheets": int(job.failed_sheets or 0),
        "progress_pct": pct,
        "elapsed_ms": int(job.elapsed_ms or 0),
        "sheets_per_sec": sps,
        "eta_seconds": eta_s,
        "error_message": job.error_message or "",
        "started_at": job.started_at.isoformat() if job.started_at else None,
        "finished_at": job.finished_at.isoformat() if job.finished_at else None,
        "created_at": job.created_at.isoformat() if job.created_at else None,
    }


def query_paginated_grading_centers(
    job: OMRGradingJob,
    *,
    page: int = 1,
    page_size: int = 10,
    search: str = "",
    status_filter: str = "all",
    governorate_id: str | int | None = None,
) -> dict[str, Any]:
    """Aggregate `OMRGradingJobItem` by center in SQL with server-side pagination."""
    base_qs = OMRGradingJobItem.objects.filter(job=job, is_deleted=False)
    gov_rows = list(
        base_qs.exclude(governorate_id_val__isnull=True)
        .values("governorate_id_val", "governorate_name")
        .distinct()
        .order_by("governorate_name")
    )
    governorates = [{"id": r["governorate_id_val"], "name": r["governorate_name"] or "—"} for r in gov_rows]

    qs = base_qs
    if str(governorate_id or "").isdigit():
        qs = qs.filter(governorate_id_val=int(governorate_id))
    clean_q = (search or "").strip()
    if clean_q:
        qs = qs.filter(
            Q(center_name__icontains=clean_q)
            | Q(center_code__icontains=clean_q)
            | Q(governorate_name__icontains=clean_q)
            | Q(directorate_name__icontains=clean_q)
            | Q(envelope_code__icontains=clean_q)
        )

    grouped = (
        qs.values("site_key", "center_code", "center_name", "governorate_name", "directorate_name")
        .annotate(
            first_seq=Min("sequence"),
            envelopes_count=Count("id"),
            completed_count=Count("id", filter=Q(status=OMRGradingJobItem.Status.COMPLETED)),
            failed_count=Count("id", filter=Q(status=OMRGradingJobItem.Status.FAILED)),
            processing_count=Count("id", filter=Q(status=OMRGradingJobItem.Status.PROCESSING)),
            pending_count=Count("id", filter=Q(status__in=[OMRGradingJobItem.Status.PENDING, OMRGradingJobItem.Status.PAUSED])),
            total_sheets=Sum("total_sheets"),
            processed_sheets=Sum("processed_sheets"),
            completed_sheets=Sum("completed_sheets"),
            needs_review_sheets=Sum("needs_review_sheets"),
            failed_sheets=Sum("failed_sheets"),
            total_elapsed_ms=Sum("elapsed_ms"),
            max_elapsed_ms=Max("elapsed_ms"),
            seat_from=Min("seat_from"),
            seat_to=Max("seat_to"),
            status_rank=Case(
                When(processing_count__gt=0, then=Value(0)),
                When(failed_count__gt=0, then=Value(1)),
                default=Value(2),
                output_field=IntegerField(),
            ),
        )
        .order_by("first_seq", "site_key")
    )

    st = (status_filter or "all").strip().lower()
    if st == "processing":
        grouped = grouped.filter(processing_count__gt=0)
    elif st == "completed":
        grouped = grouped.filter(failed_count=0, pending_count=0, processing_count=0)
    elif st == "failed":
        grouped = grouped.filter(failed_count__gt=0)
    elif st == "pending":
        grouped = grouped.filter(pending_count__gt=0, processing_count=0)

    total = grouped.count()
    size = max(1, min(50, int(page_size or 10)))
    num_pages = max(1, (total + size - 1) // size)
    cur_page = min(max(1, int(page or 1)), num_pages)
    offset = (cur_page - 1) * size
    page_rows = list(grouped[offset : offset + size])

    pw = max(1, int(job.parallel_workers or 1))
    results = []
    for r in page_rows:
        if r["processing_count"] > 0:
            c_status, c_label = "processing", f"جاري ({r['completed_count']}/{r['envelopes_count']})"
        elif r["failed_count"] > 0:
            c_status, c_label = "failed", f"تعثّر ({r['failed_count']})"
        elif r["completed_count"] >= r["envelopes_count"] and r["envelopes_count"] > 0:
            c_status, c_label = "completed", "مكتمل"
        else:
            c_status, c_label = "pending", "بالانتظار"
        env_c = int(r["envelopes_count"] or 0)
        sum_el = int(r["total_elapsed_ms"] or 0)
        max_el = int(r["max_elapsed_ms"] or 0)
        # Avoid inflating center elapsed time by summing concurrent wave durations
        eff_el = max_el if (pw > 1 and env_c <= pw) else (int(round(sum_el / min(pw, max(1, env_c)))) if pw > 1 else sum_el)
        results.append({
            "site_key": r["site_key"],
            "center_code": r["center_code"] or "",
            "center_name": r["center_name"] or "—",
            "governorate_name": r["governorate_name"] or "",
            "directorate_name": r["directorate_name"] or "",
            "envelopes_count": env_c,
            "completed_count": int(r["completed_count"] or 0),
            "failed_count": int(r["failed_count"] or 0),
            "total_sheets": int(r["total_sheets"] or 0),
            "processed_sheets": int(r["processed_sheets"] or 0),
            "completed_sheets": int(r["completed_sheets"] or 0),
            "needs_review_sheets": int(r["needs_review_sheets"] or 0),
            "failed_sheets": int(r["failed_sheets"] or 0),
            "total_elapsed_ms": eff_el,
            "seat_from": r["seat_from"] or "",
            "seat_to": r["seat_to"] or "",
            "status": c_status,
            "status_label": c_label,
        })

    return {
        "success": True,
        "results": results,
        "governorates": governorates,
        "pagination": {"count": total, "total": total, "num_pages": num_pages, "current_page": cur_page, "page_size": size},
    }


def query_center_grading_items(job: OMRGradingJob, site_key: str) -> dict[str, Any]:
    rows = OMRGradingJobItem.objects.filter(job=job, site_key=site_key, is_deleted=False).order_by("sequence", "id")
    items = [
        {
            "id": it.id,
            "envelope_id": it.envelope_id,
            "envelope_code": it.envelope_code,
            "seat_from": it.seat_from,
            "seat_to": it.seat_to,
            "total_sheets": it.total_sheets,
            "processed_sheets": it.processed_sheets,
            "completed_sheets": it.completed_sheets,
            "needs_review_sheets": it.needs_review_sheets,
            "failed_sheets": it.failed_sheets,
            "status": it.status,
            "status_label": it.get_status_display(),
            "elapsed_ms": it.elapsed_ms,
            "error_message": it.error_message or "",
        }
        for it in rows
    ]
    return {"success": True, "count": len(items), "results": items}
