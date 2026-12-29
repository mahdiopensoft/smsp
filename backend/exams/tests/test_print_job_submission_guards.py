"""
Automated tests for DirectPrintJob single-exam submission concurrency policy:
  1. Running job (`queued`/`rendering`/`spooling`) -> blocked with HTTP 409 `ACTIVE_JOB_IN_PROGRESS`.
  2. Stopped/paused/cancelled/failed job -> requires explicit confirmation (`replace_stopped=True`)
     else returns HTTP 409 `STOPPED_JOB_CONFIRM_REQUIRED`; with `replace_stopped=True` purges old & creates new.
  3. Completed (`completed`/`awaiting_confirmation`) -> starts immediately without confirmation & purges old.
"""
from __future__ import annotations

import os
from pathlib import Path
import shutil
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
os.environ["DJANGO_ALLOW_ASYNC_UNSAFE"] = "true"

import django  # noqa: E402
django.setup()

from django.conf import settings  # noqa: E402
from django.contrib.auth import get_user_model  # noqa: E402
from django.db import transaction  # noqa: E402
from rest_framework.test import APIClient  # noqa: E402

from exams.models.DirectPrintJob import DirectPrintJob  # noqa: E402
from exams.models.Exam import Exam  # noqa: E402
from exams.models.ExamPrintEnvelope import ExamPrintEnvelope  # noqa: E402


class DirectPrintJobSubmissionGuardTests(unittest.TestCase):
    def _setup_client_and_exam(self):
        exam = Exam.objects.filter(is_deleted=False).first()
        if not exam:
            self.skipTest("No exam in DB")
        user = get_user_model().objects.filter(is_superuser=True).first()
        client = APIClient()
        client.force_authenticate(user)
        return client, exam

    def _cleanup_refs(self, refs: list[str]) -> None:
        jobs_root = Path(settings.MEDIA_ROOT) / "direct_print_jobs"
        for ref in refs:
            if not ref:
                continue
            shutil.rmtree(jobs_root / ref, ignore_errors=True)
            for p in (jobs_root / f"bundle_{ref}.json", jobs_root / f"{ref}.pdf"):
                if p.is_file():
                    p.unlink()

    def test_running_job_blocks_new_submission_even_with_replace_flag(self):
        client, exam = self._setup_client_and_exam()
        with transaction.atomic():
            DirectPrintJob._base_manager.filter(exam=exam).delete()
            env = ExamPrintEnvelope.objects.create(
                exam=exam, envelope_number=1, total_envelopes_in_center=1,
                global_sequence=9801, envelope_code="ENV-GRD-01",
                students_count=5, total_sheets=5, status=ExamPrintEnvelope.Status.PLANNED,
            )
            running = DirectPrintJob.objects.create(
                reference_code="PRN-20990201-0001", exam=exam,
                execution_mode=DirectPrintJob.ExecutionMode.MASTER_PDF,
                packaging_mode=DirectPrintJob.PackagingMode.ZIP_BY_ENVELOPE,
                document_track=DirectPrintJob.DocumentTrack.QUESTIONS,
                envelope_ids=[env.id], total_centers=1, total_envelopes=1, total_sheets=5,
                status=DirectPrintJob.Status.RENDERING,
            )
            resp = client.post(
                "/api/exams/print-jobs/submit/",
                {
                    "exam_id": exam.id, "execution_mode": "master_pdf",
                    "packaging_mode": "zip_by_envelope", "document_track": "envelope_covers",
                    "envelope_ids": [env.id], "replace_stopped": True,
                },
                format="json",
            )
            self.assertEqual(resp.status_code, 409)
            self.assertEqual(resp.data.get("code"), "ACTIVE_JOB_IN_PROGRESS")
            self.assertEqual(resp.data["existing_job"]["id"], running.id)
            self.assertTrue(DirectPrintJob.objects.filter(pk=running.id).exists())
            transaction.set_rollback(True)

    def test_paused_job_requires_confirmation_then_replaces_when_confirmed(self):
        client, exam = self._setup_client_and_exam()
        created_refs: list[str] = []
        with transaction.atomic():
            DirectPrintJob._base_manager.filter(exam=exam).delete()
            env = ExamPrintEnvelope.objects.create(
                exam=exam, envelope_number=1, total_envelopes_in_center=1,
                global_sequence=9802, envelope_code="ENV-GRD-02",
                students_count=5, total_sheets=5, status=ExamPrintEnvelope.Status.PLANNED,
            )
            paused = DirectPrintJob.objects.create(
                reference_code="PRN-20990201-0002", exam=exam,
                execution_mode=DirectPrintJob.ExecutionMode.MASTER_PDF,
                packaging_mode=DirectPrintJob.PackagingMode.ZIP_BY_ENVELOPE,
                document_track=DirectPrintJob.DocumentTrack.QUESTIONS,
                envelope_ids=[env.id], total_centers=1, total_envelopes=1, total_sheets=5,
                status=DirectPrintJob.Status.PAUSED_CHECKPOINT,
            )

            # Without confirmation -> 409 STOPPED_JOB_CONFIRM_REQUIRED
            r_warn = client.post(
                "/api/exams/print-jobs/submit/",
                {
                    "exam_id": exam.id, "execution_mode": "master_pdf",
                    "packaging_mode": "zip_by_envelope", "document_track": "envelope_covers",
                    "envelope_ids": [env.id],
                },
                format="json",
            )
            self.assertEqual(r_warn.status_code, 409)
            self.assertEqual(r_warn.data.get("code"), "STOPPED_JOB_CONFIRM_REQUIRED")
            self.assertTrue(DirectPrintJob.objects.filter(pk=paused.id).exists())

            # With replace_stopped=True -> 201 and old paused job is purged
            with patch("exams.apis.DirectPrintJobMVS.enqueue_direct_print_job") as mock_enq:
                r_ok = client.post(
                    "/api/exams/print-jobs/submit/",
                    {
                        "exam_id": exam.id, "execution_mode": "master_pdf",
                        "packaging_mode": "zip_by_envelope", "document_track": "envelope_covers",
                        "envelope_ids": [env.id], "replace_stopped": True,
                    },
                    format="json",
                )
                self.assertEqual(r_ok.status_code, 201)
                new_ref = r_ok.data["job"]["reference_code"]
                created_refs.append(new_ref)
                mock_enq.assert_called_once()
            self.assertFalse(DirectPrintJob._base_manager.filter(pk=paused.id).exists())
            transaction.set_rollback(True)
        self._cleanup_refs(created_refs)

    def test_completed_job_allows_immediate_start_and_purges_old(self):
        client, exam = self._setup_client_and_exam()
        created_refs: list[str] = []
        with transaction.atomic():
            DirectPrintJob._base_manager.filter(exam=exam).delete()
            env = ExamPrintEnvelope.objects.create(
                exam=exam, envelope_number=1, total_envelopes_in_center=1,
                global_sequence=9803, envelope_code="ENV-GRD-03",
                students_count=5, total_sheets=5, status=ExamPrintEnvelope.Status.PLANNED,
            )
            done = DirectPrintJob.objects.create(
                reference_code="PRN-20990201-0003", exam=exam,
                execution_mode=DirectPrintJob.ExecutionMode.MASTER_PDF,
                packaging_mode=DirectPrintJob.PackagingMode.ZIP_BY_ENVELOPE,
                document_track=DirectPrintJob.DocumentTrack.QUESTIONS,
                envelope_ids=[env.id], total_centers=1, total_envelopes=1, total_sheets=5,
                completed_centers=1, completed_envelopes=1, processed_sheets=5,
                status=DirectPrintJob.Status.COMPLETED,
            )
            with patch("exams.apis.DirectPrintJobMVS.enqueue_direct_print_job"):
                r_ok = client.post(
                    "/api/exams/print-jobs/submit/",
                    {
                        "exam_id": exam.id, "execution_mode": "master_pdf",
                        "packaging_mode": "zip_by_envelope", "document_track": "envelope_covers",
                        "envelope_ids": [env.id],
                    },
                    format="json",
                )
                self.assertEqual(r_ok.status_code, 201)
                created_refs.append(r_ok.data["job"]["reference_code"])
            self.assertFalse(DirectPrintJob._base_manager.filter(pk=done.id).exists())
            transaction.set_rollback(True)
        self._cleanup_refs(created_refs)


if __name__ == "__main__":
    unittest.main(verbosity=2)
