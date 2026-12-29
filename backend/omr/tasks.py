"""Celery tasks for persistent high-volume OMR archive grading jobs.

Runs on dedicated queue `<SYSTEM_ID>.grading` so AI models stay warm in RAM/GPU
across envelopes and jobs survive browser refreshes (`F5`) and web restarts.
"""

from __future__ import annotations

import logging

from celery import shared_task

logger = logging.getLogger("omr.tasks")


@shared_task(
    bind=True,
    name="omr.run_grading_job",
    acks_late=True,
    reject_on_worker_lost=True,
    soft_time_limit=28800,
    time_limit=29100,
)
def run_grading_job_task(self, job_id: int) -> dict:
    """Execute or resume an `OMRGradingJob` inside the dedicated Celery grading worker."""
    from omr.services.grading_job_service import run_grading_job_sync

    logger.info("Celery worker started OMRGradingJob id=%s (task_id=%s)", job_id, self.request.id)
    run_grading_job_sync(job_id)
    return {"job_id": job_id, "task_id": self.request.id}
