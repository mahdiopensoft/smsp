"""
Celery Tasks for High-Volume Exam Direct Printing & Hierarchical ZIP Packaging.
Runs on dedicated queue `<SYSTEM_ID>.printing` (`--pool=threads` on Windows or
`--pool=prefork` on Linux — isolated from eventlet finance events) so nationwide
multi-center print jobs survive browser refreshes (`F5`) and web server restarts.
"""
from __future__ import annotations

import logging
from typing import Optional

from celery import shared_task

logger = logging.getLogger("exams.tasks")


@shared_task(
    bind=True,
    name="exams.run_direct_print_job",
    acks_late=True,
    reject_on_worker_lost=True,
    soft_time_limit=14400,
    time_limit=14700,
)
def run_direct_print_job_task(
    self,
    job_id: int,
    target_envelope_id: Optional[int] = None,
    target_site_key: Optional[str] = None,
) -> dict:
    """Execute or resume a `DirectPrintJob` inside the dedicated Celery printing worker."""
    from exams.services.printing.center_print_pipeline import _run_job_sync

    logger.info(
        "Celery worker started DirectPrintJob id=%s (task_id=%s, target_env=%s, target_site=%s)",
        job_id,
        self.request.id,
        target_envelope_id,
        target_site_key,
    )
    _run_job_sync(
        job_id,
        target_envelope_id=target_envelope_id,
        target_site_key=target_site_key,
    )
    return {"job_id": job_id, "task_id": self.request.id}


@shared_task(
    bind=True,
    name="exams.run_exam_approval_job",
    acks_late=True,
    reject_on_worker_lost=True,
    soft_time_limit=7200,
    time_limit=7500,
)
def run_exam_approval_job_task(self, job_id: int) -> dict:
    """Execute official exam approval, SHA-256 freezing, and high-scale COPY student seating."""
    from exams.services.exam_approval_job_service import execute_exam_approval_job

    logger.info("Celery worker started ExamApprovalJob id=%s (task_id=%s)", job_id, self.request.id)
    result = execute_exam_approval_job(job_id)
    return {"job_id": job_id, "task_id": self.request.id, "success": bool(result.get("success"))}


@shared_task(
    bind=True,
    name="exams.run_ready_models_import_job",
    acks_late=True,
    reject_on_worker_lost=True,
    soft_time_limit=7200,
    time_limit=7500,
)
def run_ready_models_import_job_task(self, job_id: int) -> dict:
    """Persist staged ready-made exam models and questions in Celery with live progress."""
    from exams.services.ready_models_import_job_service import execute_ready_models_import_job

    logger.info("Celery worker started ReadyModelsImportJob id=%s (task_id=%s)", job_id, self.request.id)
    result = execute_ready_models_import_job(job_id)
    return {"job_id": job_id, "task_id": self.request.id, "success": bool(result.get("success"))}
