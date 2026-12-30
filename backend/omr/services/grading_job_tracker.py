"""Database-backed live progress trackers & stop-signal checkers for `OMRGradingJob`."""

from __future__ import annotations

from collections import defaultdict, deque
import logging
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
from typing import Any

from django.conf import settings
from django.db.models import Count, Q, Sum
from django.utils import timezone

from omr.models.OMRGradingJob import OMRGradingJob
from omr.models.OMRGradingJobItem import OMRGradingJobItem
from omr.models.OMRProcessingJob import OMRProcessingJob
from submissions.models.Submission import Submission

JOB_SYNC_LOCK = threading.Lock()
_TRACKER_LOG = logging.getLogger("omr.grading_job_tracker")


def spawn_grading_subprocess(job_id: int) -> bool:
    """Launch grading in an isolated OS process so Daphne's GIL/polling never stalls grading."""
    manage_py = Path(settings.BASE_DIR) / "manage.py"
    if not manage_py.is_file():
        return False
    log_path = Path(tempfile.gettempdir()) / f"omr_grading_job_{job_id}.log"
    child_env = {k: v for k, v in os.environ.items() if k != "RUN_MAIN"}
    with open(log_path, "ab") as log_fh:
        proc = subprocess.Popen(
            [sys.executable, str(manage_py), "run_grading_job", str(job_id)],
            cwd=str(settings.BASE_DIR), stdin=subprocess.DEVNULL, env=child_env,
            stdout=log_fh, stderr=subprocess.STDOUT, start_new_session=True, close_fds=True,
        )
    OMRGradingJob.objects.filter(pk=job_id).update(
        celery_task_id=f"pid:{proc.pid}", worker_mode="subprocess",
        stage_label="تم تشغيل عامل مستقل (معزول عن الخادم) — جاري تهيئة النماذج...",
    )
    _TRACKER_LOG.info("Spawned isolated grading subprocess pid=%s for job=%s (log=%s)", proc.pid, job_id, log_path)
    return True


def reconcile_item_counts(job: OMRGradingJob, item: OMRGradingJobItem) -> None:
    """Reconcile item sheet counters directly from real DB `OMRProcessingJob` + `Submission` rows."""
    sub_ids = list(
        OMRProcessingJob.objects.filter(
            batch__name__startswith=f"{job.reference_code} — {item.envelope_code}",
            status__in=[OMRProcessingJob.Status.COMPLETED, OMRProcessingJob.Status.FAILED],
            is_deleted=False,
        ).values_list("submission_id", flat=True).distinct()
    )
    if not sub_ids:
        return
    by_st = dict(
        Submission.objects.filter(id__in=sub_ids, is_deleted=False)
        .values("status").annotate(c=Count("id")).values_list("status", "c")
    )
    item.completed_sheets = int(by_st.get(Submission.Status.COMPLETED, 0))
    item.needs_review_sheets = int(by_st.get(Submission.Status.NEEDS_REVIEW, 0))
    item.failed_sheets = int(by_st.get(Submission.Status.FAILED, 0))
    item.processed_sheets = item.completed_sheets + item.needs_review_sheets + item.failed_sheets


def interleave_by_center(items: list[OMRGradingJobItem]) -> list[OMRGradingJobItem]:
    """Round-robin across centers so parallel waves process multiple centers simultaneously."""
    buckets: dict[str, deque[OMRGradingJobItem]] = defaultdict(deque)
    order: list[str] = []
    for it in items:
        if it.site_key not in buckets:
            order.append(it.site_key)
        buckets[it.site_key].append(it)
    out: list[OMRGradingJobItem] = []
    while order:
        nxt_order: list[str] = []
        for sk in order:
            if buckets[sk]:
                out.append(buckets[sk].popleft())
            if buckets[sk]:
                nxt_order.append(sk)
        order = nxt_order
    return out


def load_item_submissions(job: OMRGradingJob, item: OMRGradingJobItem) -> list[Submission]:
    statuses = [Submission.Status.ARCHIVED, Submission.Status.FAILED]
    if job.force_regrade:
        statuses.extend([Submission.Status.COMPLETED, Submission.Status.NEEDS_REVIEW])
    qs = Submission.objects.filter(exam=job.exam, envelope=item.envelope, status__in=statuses, is_deleted=False)
    if job.force_regrade and item.processed_sheets > 0:
        already_done = OMRProcessingJob.objects.filter(
            batch__name__startswith=f"{job.reference_code} — {item.envelope_code}",
            status=OMRProcessingJob.Status.COMPLETED, is_deleted=False,
        ).values_list("submission_id", flat=True)
        qs = qs.exclude(id__in=already_done)
    return list(qs.select_related("envelope", "exam_version", "registration").order_by("id"))


def interleave_sheet_lists(env_subs: list[list[Submission]]) -> list[Submission]:
    """Round-robin sheets across active envelopes so all active centers advance together in ONE GPU pipeline."""
    out: list[Submission] = []
    max_len = max((len(lst) for lst in env_subs), default=0)
    for idx in range(max_len):
        for lst in env_subs:
            if idx < len(lst):
                out.append(lst[idx])
    return out


def sync_job_counters(job: OMRGradingJob) -> None:
    """Recompute all aggregate job counters from `OMRGradingJobItem` rows in SQL."""
    items = OMRGradingJobItem.objects.filter(job=job, is_deleted=False)
    agg = items.aggregate(
        tot_env=Count("id"),
        done_env=Count("id", filter=Q(status=OMRGradingJobItem.Status.COMPLETED)),
        fail_env=Count("id", filter=Q(status=OMRGradingJobItem.Status.FAILED)),
        tot_s=Sum("total_sheets"),
        proc_s=Sum("processed_sheets"),
        comp_s=Sum("completed_sheets"),
        rev_s=Sum("needs_review_sheets"),
        fail_s=Sum("failed_sheets"),
        el_ms=Sum("elapsed_ms"),
    )
    center_rows = items.values("site_key").annotate(
        total=Count("id"),
        done=Count("id", filter=Q(status=OMRGradingJobItem.Status.COMPLETED)),
    )
    active_codes = list(
        items.filter(status=OMRGradingJobItem.Status.PROCESSING)
        .order_by("sequence", "id")
        .values_list("envelope_code", flat=True)[:4]
    )
    job.total_centers = len(center_rows)
    job.completed_centers = sum(1 for r in center_rows if r["total"] > 0 and r["done"] >= r["total"])
    job.total_envelopes = int(agg["tot_env"] or 0)
    job.completed_envelopes = int(agg["done_env"] or 0)
    job.failed_envelopes = int(agg["fail_env"] or 0)
    job.total_sheets = int(agg["tot_s"] or 0)
    job.processed_sheets = int(agg["proc_s"] or 0)
    job.completed_sheets = int(agg["comp_s"] or 0)
    job.needs_review_sheets = int(agg["rev_s"] or 0)
    job.failed_sheets = int(agg["fail_s"] or 0)
    if job.started_at:
        end_ts = job.finished_at or timezone.now()
        job.elapsed_ms = max(0, int((end_ts - job.started_at).total_seconds() * 1000.0))
    else:
        job.elapsed_ms = int(agg["el_ms"] or 0)
    if active_codes:
        job.current_envelope_code = " + ".join(active_codes)[:80]


class DbLiveTracker:
    """Writes live stage/sheet progress for a single item to PostgreSQL & checks stop signals."""

    def __init__(self, job: OMRGradingJob, item: OMRGradingJobItem, started_perf: float, base_elapsed_ms: int = 0):
        self.job_id = job.id
        self.item_id = item.id
        self.started_perf = started_perf
        self.base_elapsed_ms = int(base_elapsed_ms or 0)
        self.completed = int(item.completed_sheets or 0)
        self.needs_review = int(item.needs_review_sheets or 0)
        self.failed = int(item.failed_sheets or 0)
        self.lock = threading.Lock()
        self.last_flush = 0.0
        self.last_stage_label = ""
        self.last_stop_check = 0.0
        self.cached_stop: str | None = None

    def check_stop(self) -> str | None:
        now = time.perf_counter()
        if self.cached_stop is not None:
            return self.cached_stop
        if (now - self.last_stop_check) < 0.2:
            return None
        self.last_stop_check = now
        st = OMRGradingJob.objects.filter(pk=self.job_id).values_list("status", flat=True).first()
        if st == OMRGradingJob.Status.PAUSED:
            self.cached_stop = "paused"
        elif st == OMRGradingJob.Status.CANCELLED:
            self.cached_stop = "cancelled"
        return self.cached_stop

    def _flush(self, *, force: bool = False, stage_label: str | None = None) -> None:
        now = time.perf_counter()
        if not force and (now - self.last_flush) < 0.5:
            return
        self.last_flush = now
        proc = self.completed + self.needs_review + self.failed
        el_ms = self.base_elapsed_ms + int((now - self.started_perf) * 1000.0)
        OMRGradingJobItem.objects.filter(pk=self.item_id).update(
            processed_sheets=proc, completed_sheets=self.completed,
            needs_review_sheets=self.needs_review, failed_sheets=self.failed, elapsed_ms=el_ms,
        )
        with JOB_SYNC_LOCK:
            job = OMRGradingJob.objects.filter(pk=self.job_id).first()
            if job:
                sync_job_counters(job)
                fields = [
                    "total_centers", "completed_centers", "total_envelopes", "completed_envelopes",
                    "failed_envelopes", "total_sheets", "processed_sheets", "completed_sheets",
                    "needs_review_sheets", "failed_sheets", "elapsed_ms", "current_envelope_code",
                ]
                if stage_label and job.status == OMRGradingJob.Status.RUNNING:
                    job.stage_label = stage_label[:180]
                    fields.append("stage_label")
                job.save(update_fields=fields)

    def extraction_finished(self, **_kwargs) -> None:
        pass

    def set_extra(self, **kwargs) -> None:
        lbl = kwargs.get("stage_label")
        if lbl:
            with self.lock:
                self._flush(force=False, stage_label=str(lbl))

    def finish_sheet(self, outcome: str) -> None:
        with self.lock:
            if outcome == "completed":
                self.completed += 1
            elif outcome == "needs_review":
                self.needs_review += 1
            else:
                self.failed += 1
            self._flush(force=False)


class MultiEnvelopeLiveTracker:
    """Unified single-pipeline tracker updating multiple envelopes & centers live with zero GIL contention."""

    def __init__(self, job: OMRGradingJob, items_meta: dict[int, dict[str, Any]], started_perf: float):
        self.job_id = job.id
        self.started_perf = started_perf
        self.items_meta = items_meta  # env_id -> {item, completed, needs_review, failed, base_el, target}
        self.dirty_envs: set[int] = set()
        self.lock = threading.Lock()
        self.last_flush = 0.0
        self.last_stage_label = ""
        self.last_stop_check = 0.0
        self.cached_stop: str | None = None

    def check_stop(self) -> str | None:
        now = time.perf_counter()
        if self.cached_stop is not None:
            return self.cached_stop
        if (now - self.last_stop_check) < 0.2:
            return None
        self.last_stop_check = now
        st = OMRGradingJob.objects.filter(pk=self.job_id).values_list("status", flat=True).first()
        if st == OMRGradingJob.Status.PAUSED:
            self.cached_stop = "paused"
        elif st == OMRGradingJob.Status.CANCELLED:
            self.cached_stop = "cancelled"
        return self.cached_stop

    def _flush(self, *, force: bool = False, stage_label: str | None = None) -> None:
        now = time.perf_counter()
        if not force and (now - self.last_flush) < 0.5:
            return
        self.last_flush = now
        to_write = list(self.dirty_envs) if not force else list(self.items_meta.keys())
        self.dirty_envs.clear()
        el_delta = int((now - self.started_perf) * 1000.0)
        for env_id in to_write:
            m = self.items_meta.get(env_id)
            if not m or m.get("marked_done"):
                continue
            proc = m["completed"] + m["needs_review"] + m["failed"]
            el_val = m["base_el"] + el_delta
            update_kw: dict[str, Any] = {
                "processed_sheets": proc,
                "completed_sheets": m["completed"],
                "needs_review_sheets": m["needs_review"],
                "failed_sheets": m["failed"],
                "elapsed_ms": el_val,
            }
            if proc >= m["target"]:
                m["marked_done"] = True
                m["done_el_ms"] = el_val
                update_kw["status"] = OMRGradingJobItem.Status.COMPLETED if m["failed"] == 0 else OMRGradingJobItem.Status.FAILED
            OMRGradingJobItem.objects.filter(pk=m["item"].id).update(**update_kw)
        with JOB_SYNC_LOCK:
            job = OMRGradingJob.objects.filter(pk=self.job_id).first()
            if job:
                sync_job_counters(job)
                fields = [
                    "total_centers", "completed_centers", "total_envelopes", "completed_envelopes",
                    "failed_envelopes", "total_sheets", "processed_sheets", "completed_sheets",
                    "needs_review_sheets", "failed_sheets", "elapsed_ms", "current_envelope_code",
                ]
                if stage_label and job.status == OMRGradingJob.Status.RUNNING:
                    pw = int(job.parallel_workers or 1)
                    job.stage_label = (f"{stage_label} ({pw} مظاريف متوازية)" if pw > 1 else stage_label)[:180]
                    fields.append("stage_label")
                job.save(update_fields=fields)

    def extraction_finished(self, **_kwargs) -> None:
        pass

    def set_extra(self, **kwargs) -> None:
        lbl = kwargs.get("stage_label")
        if lbl:
            lbl_s = str(lbl)
            with self.lock:
                changed = lbl_s != self.last_stage_label
                if changed or (time.perf_counter() - self.last_flush) >= 0.5:
                    self.last_stage_label = lbl_s
                    self._flush(force=False, stage_label=lbl_s)

    def finish_sheet_for_env(self, env_id: int, outcome: str) -> None:
        with self.lock:
            m = self.items_meta.get(env_id)
            if m:
                if outcome == "completed":
                    m["completed"] += 1
                elif outcome == "needs_review":
                    m["needs_review"] += 1
                else:
                    m["failed"] += 1
                self.dirty_envs.add(env_id)
                done_now = (m["completed"] + m["needs_review"] + m["failed"]) >= m["target"]
                self._flush(force=done_now)
