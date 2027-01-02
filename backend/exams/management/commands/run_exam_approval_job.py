"""Run a single durable `ExamApprovalJob` in an isolated OS process.

Used when Celery/Redis is unavailable in local development so high-scale
approval + SHA-256 freezing + COPY seating never blocks Daphne or drops jobs.
"""

from __future__ import annotations

import logging
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

logger = logging.getLogger("exams.run_approval_job")


def spawn_approval_subprocess(job_id: int) -> str | None:
    """Spawn detached worker process for `ExamApprovalJob`; returns `pid:<n>` or None."""
    manage_py = Path(settings.BASE_DIR) / "manage.py"
    if not getattr(settings, "EXAMS_APPROVAL_ALLOW_SUBPROCESS_FALLBACK", True) or not manage_py.is_file():
        return None
    log_path = Path(tempfile.gettempdir()) / f"exam_approval_job_{job_id}.log"
    child_env = {k: v for k, v in os.environ.items() if k != "RUN_MAIN"}
    with open(log_path, "ab") as log_fh:
        proc = subprocess.Popen(
            [sys.executable, str(manage_py), "run_exam_approval_job", str(job_id)],
            cwd=str(settings.BASE_DIR), stdin=subprocess.DEVNULL, env=child_env,
            stdout=log_fh, stderr=subprocess.STDOUT, start_new_session=True, close_fds=True,
        )
    logger.info("Spawned isolated approval subprocess pid=%s for job=%s (log=%s)", proc.pid, job_id, log_path)
    return f"pid:{proc.pid}"


class Command(BaseCommand):
    help = "Execute an ExamApprovalJob inside an isolated worker process."

    def add_arguments(self, parser) -> None:
        parser.add_argument("job_id", type=int, help="Primary key of ExamApprovalJob to execute.")

    def handle(self, *args, **options) -> None:
        from exams.services.exam_approval_job_service import execute_exam_approval_job

        job_id = int(options["job_id"])
        if job_id <= 0:
            raise CommandError("Invalid job_id.")
        logger.info("Isolated subprocess started for ExamApprovalJob id=%s", job_id)
        execute_exam_approval_job(job_id)
        logger.info("Isolated subprocess finished for ExamApprovalJob id=%s", job_id)
