"""Run a single persistent `OMRGradingJob` in an isolated OS process.

Isolates OpenCV/PyTorch grading CPU work from Daphne's ASGI event loop and Python GIL
when no Celery worker broker is running, so live HTTP polling never stalls grading.
"""

from __future__ import annotations

import logging

from django.core.management.base import BaseCommand, CommandError

logger = logging.getLogger("omr.run_grading_job")


class Command(BaseCommand):
    help = "Execute or resume an OMRGradingJob inside an isolated worker process."

    def add_arguments(self, parser) -> None:
        parser.add_argument("job_id", type=int, help="Primary key of OMRGradingJob to run.")

    def handle(self, *args, **options) -> None:
        from omr.services.grading_job_service import run_grading_job_sync

        job_id = int(options["job_id"])
        if job_id <= 0:
            raise CommandError("Invalid job_id.")
        logger.info("Isolated subprocess started for OMRGradingJob id=%s", job_id)
        run_grading_job_sync(job_id)
        logger.info("Isolated subprocess finished for OMRGradingJob id=%s", job_id)
