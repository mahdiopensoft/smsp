"""
Django Management Command: run_omr_hotfolder
============================================
Runs the industrial server-side OMR Hot-Folder ingestion daemon continuously
(for systemd / supervisor / Windows Service) or once (--once) for cron/tests.

Example:
  python manage.py run_omr_hotfolder --exam-id 29 --template-id AUTO --interval 3
  python manage.py run_omr_hotfolder --watch-dir /srv/scanners/omr --once
"""

import signal
import time
from django.core.management.base import BaseCommand

from omr.services.hotfolder_daemon import HotFolderService


class Command(BaseCommand):
    help = "Run the industrial server-side OMR Hot-Folder scanner ingestion daemon."

    def add_arguments(self, parser):
        parser.add_argument("--watch-dir", type=str, default=None, help="Root Hot-Folder directory (contains inbox/processing/done/failed)")
        parser.add_argument("--exam-id", type=int, default=None, help="Default Exam ID for sheets without embedded exam code")
        parser.add_argument("--template-id", type=str, default="AUTO", help="Template ID or AUTO")
        parser.add_argument("--dpi", type=int, default=300, help="Default scan DPI (default: 300)")
        parser.add_argument("--interval", type=float, default=3.0, help="Polling interval in seconds (default: 3.0)")
        parser.add_argument("--once", action="store_true", help="Run a single sweep and exit cleanly")

    def handle(self, *args, **options):
        svc = HotFolderService(watch_dir=options["watch_dir"])
        if options["exam_id"] is not None or options["template_id"]:
            svc.save_config({
                "default_exam_id": options["exam_id"],
                "default_template_id": options["template_id"],
                "dpi": options["dpi"],
                "poll_interval_sec": options["interval"],
            })

        running = True

        def _stop(signum, frame):
            nonlocal running
            running = False
            self.stdout.write(self.style.WARNING("\nStopping OMR Hot-Folder daemon gracefully..."))

        signal.signal(signal.SIGINT, _stop)
        signal.signal(signal.SIGTERM, _stop)

        self.stdout.write(self.style.SUCCESS(f"OMR Industrial Hot-Folder Active: {svc.inbox}"))
        while running:
            res = svc.sweep_once(
                exam_id=options["exam_id"],
                template_id=options["template_id"],
                dpi=options["dpi"],
            )
            if res.get("files_found", 0) > 0:
                self.stdout.write(
                    f"Sweep: processed={len(res.get('processed', []))} | "
                    f"duplicates={len(res.get('duplicates', []))} | "
                    f"failed={len(res.get('failed', []))}"
                )
            if options["once"]:
                break
            time.sleep(max(0.5, float(options["interval"])))
