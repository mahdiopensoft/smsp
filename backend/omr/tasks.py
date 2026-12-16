"""
tasks.py — Production Multi-Process Celery Tasks for High-Volume OMR Grading
=============================================================================
Delegates directly to the unified, atomic, security-hardened `process_single_sheet`
pipeline (Control Lock + Duplicate Seat Guard + Baseline Smart Gating + Snapshots)
with per-process `cv2.setNumThreads(1)` to prevent OpenCV/BLAS thread contention
across independent `prefork` worker processes.
"""

from __future__ import annotations

import hashlib
import logging
import os

import cv2
from celery import shared_task
from celery.signals import worker_process_init
from django.utils import timezone

logger = logging.getLogger("omr.tasks")

# Per-process validated template cache (lives safely inside each independent Celery worker process)
_WORKER_TEMPLATE_CACHE: dict = {}


@worker_process_init.connect
def _init_omr_worker_process(**kwargs):
    """Pin each prefork worker process to 1 OpenCV thread and pre-warm AI models once."""
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
    os.environ.setdefault("MKL_NUM_THREADS", "1")
    try:
        cv2.setNumThreads(1)
    except Exception:
        pass
    try:
        from omr.providers.ai_verification import get_ai_verifier
        from omr.providers.master_yolo_verifier import get_master_yolo_verifier

        get_master_yolo_verifier()
        get_ai_verifier()
    except Exception as exc:
        logger.warning("Worker AI pre-warm deferred: %s", exc)


@shared_task(bind=True, max_retries=3, acks_late=True)
def process_omr_sheet_task(
    self,
    file_bytes_hex: str,
    exam_id: int,
    version_id: int = None,
    batch_id: int = None,
    job_id: str = None,
    filename: str = "async_sheet.jpg",
    template_id: str = "AUTO",
    dpi: int = 300,
    page_number: int = 1,
    pipeline_version: str = "4.0",
    model_version: str = "5.1b",
):
    """
    Production Celery worker task for deterministic, idempotent, multi-process OMR grading.
    Runs in an independent OS process (zero Python GIL contention).
    """
    from exams.models.Exam import Exam
    from omr.models.OMRProcessingJob import OMRProcessingJob
    from omr.services.batch.processing.sheet_processor import process_single_sheet
    from submissions.models.SubmissionBatch import SubmissionBatch

    try:
        cv2.setNumThreads(1)
    except Exception:
        pass

    file_bytes = bytes.fromhex(file_bytes_hex)
    source_file_hash = hashlib.sha256(file_bytes).hexdigest()
    v_str = str(version_id) if version_id else "auto"
    fingerprint = OMRProcessingJob.calculate_fingerprint(
        source_file_hash=source_file_hash,
        version_id=v_str,
        pipeline_ver=pipeline_version,
        model_ver=model_version,
    )

    job = OMRProcessingJob.objects.filter(job_id=job_id).first() if job_id else None

    # 1. Idempotency Gate
    existing_job = (
        OMRProcessingJob.objects.filter(
            processing_fingerprint=fingerprint,
            status=OMRProcessingJob.Status.COMPLETED,
            is_deleted=False,
        )
        .select_related("submission")
        .first()
    )
    if existing_job and existing_job.submission:
        logger.info("Idempotent hit for fingerprint %s -> submission #%s", fingerprint, existing_job.submission_id)
        if job:
            job.status = OMRProcessingJob.Status.SKIPPED_IDEMPOTENT
            job.submission = existing_job.submission
            job.result_summary = existing_job.result_summary
            job.completed_at = timezone.now()
            job.save(update_fields=["status", "submission", "result_summary", "completed_at"])
        return {
            "status": "idempotent_skipped",
            "submission_id": existing_job.submission_id,
            "result_summary": existing_job.result_summary,
        }

    worker_host = getattr(self.request, "hostname", "celery_worker")
    if not job:
        job = OMRProcessingJob.objects.create(
            batch_id=batch_id,
            source_file_hash=source_file_hash,
            processing_fingerprint=fingerprint,
            status=OMRProcessingJob.Status.PROCESSING,
            started_at=timezone.now(),
            worker_id=worker_host,
        )
    else:
        job.status = OMRProcessingJob.Status.PROCESSING
        job.started_at = timezone.now()
        job.worker_id = worker_host
        job.save(update_fields=["status", "started_at", "worker_id"])

    try:
        exam_obj = Exam.objects.get(id=exam_id)
        batch_obj = SubmissionBatch.objects.filter(id=batch_id).first() if batch_id else None

        # Per-exam scoped template cache inside this worker process
        exam_cache = _WORKER_TEMPLATE_CACHE.setdefault(int(exam_id), {})

        outcome = process_single_sheet(
            img_name=filename,
            img_bytes=file_bytes,
            source_page_number=page_number,
            next_sheet_sequence_number=page_number,
            exam_obj=exam_obj,
            batch_record=batch_obj,
            template_id=template_id,
            dpi=dpi,
            render_annotated=False,
            skip_blank_pages=True,
            envelope_template_cache=exam_cache,
        )

        summary = outcome.summary or {}
        if outcome.outcome_type in ("completed", "needs_review"):
            job.submission_id = summary.get("submission_id")
            job.status = OMRProcessingJob.Status.COMPLETED
            job.completed_at = timezone.now()
            job.result_summary = {
                "score": float(summary.get("score") or 0.0),
                "max_score": float(summary.get("max_score") or 0.0),
                "confidence": float(summary.get("confidence") or 0.0),
                "status": summary.get("status"),
                "seat_number": summary.get("seat_number"),
            }
            job.save(update_fields=["submission_id", "status", "completed_at", "result_summary"])
            return {
                "status": "success",
                "submission_id": summary.get("submission_id"),
                "job_id": str(job.job_id),
                "summary": job.result_summary,
            }

        job.status = OMRProcessingJob.Status.FAILED
        job.completed_at = timezone.now()
        job.result_summary = {
            "error_code": summary.get("error_code"),
            "error_message": summary.get("error_message"),
            "status": summary.get("status"),
        }
        job.save(update_fields=["status", "completed_at", "result_summary"])
        return {
            "status": "failed",
            "job_id": str(job.job_id),
            "error_code": summary.get("error_code"),
            "error_message": summary.get("error_message"),
        }

    except Exception as exc:
        logger.exception("Celery OMR worker exception for job %s: %s", getattr(job, "job_id", "?"), exc)
        job.status = OMRProcessingJob.Status.FAILED
        job.completed_at = timezone.now()
        job.result_summary = {"error_message": str(exc)}
        job.save(update_fields=["status", "completed_at", "result_summary"])
        raise self.retry(exc=exc, countdown=5)
