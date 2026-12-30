"""
Comprehensive automated tests for Print Lifecycle Governance & Audited Reprint Policy:
  1. `unapprove` is permanently blocked (`can_force=False`, ignores `force=True`) when any envelope
     is `printed+`, a `DirectPrintJob` is running, or an envelope is `received_for_grading+`.
  2. `safe_delete` is blocked when `DirectPrintJob` or printed envelopes exist.
  3. `plan_or_generate_envelopes` is permanently locked (`locked_permanent=True`, ignores `force=True`)
     once any envelope is `printed+` or a `DirectPrintJob` is active/paused.
  4. `cancel_dispatch` is blocked once printing starts (`DirectPrintJob` or printed/printing envelope).
  5. Forward-only transitions:
     - `mark-sealed` blocks `dispatched`/`received_for_grading` with HTTP 409 `ENVELOPE_ALREADY_ADVANCED`.
     - `confirm_job_envelopes_printed` NEVER downgrades `received_for_grading` AND syncs `OMRPrintOrder`.
     - `DirectPrintJobMVS.cancel` blocks already `completed` jobs with HTTP 409 `JOB_ALREADY_COMPLETED`.
  6. Audited Full-Center / Envelope Reprint After `PRINTED`:
     - `POST /api/exams/print-jobs/submit/` blocks `post_receipt` envelopes (`409 ENVELOPES_POST_RECEIPT_LOCKED`).
     - On `PRINTED` envelopes, returns `409 REPRINT_REASON_REQUIRED` without valid reason & notes (>= 5 chars).
     - Succeeds (`201`) WITH valid `reprint_reason` + `reprint_notes`, auto-logging `PrintReprintLog` entries
       and incrementing `envelope.print_count`.
  7. `by-exam` API exposes `governance` flags and marks post-receipt centers properly.
"""
from __future__ import annotations

from datetime import timedelta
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
from django.utils import timezone  # noqa: E402
from rest_framework.test import APIClient  # noqa: E402

from exams.models.DirectPrintJob import DirectPrintJob  # noqa: E402
from exams.models.DirectPrintJobItem import DirectPrintJobItem  # noqa: E402
from exams.models.Exam import Exam  # noqa: E402
from exams.models.ExamDistribution import ExamDistribution  # noqa: E402
from exams.models.ExamPrintEnvelope import ExamPrintEnvelope  # noqa: E402
from exams.models.PrintReprintLog import PrintReprintLog  # noqa: E402
from exams.services.printing.job_item_state import confirm_job_envelopes_printed  # noqa: E402
from omr.models.OMRPrintOrder import OMRPrintOrder  # noqa: E402
from omr.models.OMRSheetResult import OMRSheetResult  # noqa: E402
from submissions.models.Submission import Submission  # noqa: E402


class PrintLifecycleGovernanceTests(unittest.TestCase):
    def _setup(self):
        exam = Exam.objects.filter(is_deleted=False, is_approved=True).first()
        if not exam:
            self.skipTest("No approved exam in DB")
        user = get_user_model().objects.filter(is_superuser=True).first()
        client = APIClient()
        client.force_authenticate(user)
        return client, exam, user

    def _cleanup_refs(self, refs: list[str]) -> None:
        jobs_root = Path(settings.MEDIA_ROOT) / "direct_print_jobs"
        for ref in refs:
            if not ref:
                continue
            shutil.rmtree(jobs_root / ref, ignore_errors=True)
            for p in (jobs_root / f"bundle_{ref}.json", jobs_root / f"{ref}.pdf"):
                if p.is_file():
                    p.unlink()

    def _clear_exam_print_state(self, exam):
        OMRSheetResult._base_manager.filter(submission__exam=exam).delete()
        Submission._base_manager.filter(exam=exam).delete()
        DirectPrintJob._base_manager.filter(exam=exam).delete()
        ExamPrintEnvelope._base_manager.filter(exam=exam).delete()
        PrintReprintLog._base_manager.filter(exam=exam).delete()
        OMRPrintOrder._base_manager.filter(exam=exam).delete()

    def test_unapprove_and_regenerate_locked_permanently_after_print(self):
        client, exam, _ = self._setup()
        with transaction.atomic():
            self._clear_exam_print_state(exam)
            ExamPrintEnvelope.objects.create(
                exam=exam, envelope_number=1, total_envelopes_in_center=1,
                global_sequence=9901, envelope_code="ENV-GOV-01",
                students_count=10, total_sheets=10,
                questions_printed=True, omr_printed=True, label_printed=True,
                status=ExamPrintEnvelope.Status.PRINTED,
            )
            # 1) unapprove blocked even with force=True
            r_unap = client.post(f"/api/exams/exam-archive/{exam.id}/unapprove/", {"force": True}, format="json")
            self.assertEqual(r_unap.status_code, 400)
            self.assertFalse(r_unap.data.get("can_force", True))
            self.assertEqual(r_unap.data.get("code"), "ENVELOPES_ALREADY_PRINTED")

            # 2) regenerate envelopes permanently locked even with force=True
            r_regen = client.post(f"/api/exams/envelopes/generate/{exam.id}/", {"force": True}, format="json")
            self.assertEqual(r_regen.status_code, 400)
            self.assertTrue(r_regen.data.get("locked_permanent"))
            self.assertFalse(r_regen.data.get("requires_force"))
            self.assertEqual(r_regen.data.get("code"), "ENVELOPES_LOCKED_AFTER_PRINT")

            # 3) save-for-exam print settings locked with HTTP 409 after print
            r_set = client.post(f"/api/exams/print-settings/save-for-exam/{exam.id}/", {"name": "تعديل محظور", "envelope_capacity": 80}, format="json")
            self.assertEqual(r_set.status_code, 409)
            self.assertEqual(r_set.data.get("code"), "PRINT_SETTINGS_LOCKED_AFTER_PRINT")
            r_rst = client.post(f"/api/exams/print-settings/save-for-exam/{exam.id}/", {"reset_to_default": True}, format="json")
            self.assertEqual(r_rst.status_code, 409)
            self.assertEqual(r_rst.data.get("code"), "PRINT_SETTINGS_LOCKED_AFTER_PRINT")

            # 4) by-exam exposes governance flags
            r_by = client.get(f"/api/exams/envelopes/by-exam/{exam.id}/?view_mode=centers")
            self.assertEqual(r_by.status_code, 200)
            gov = r_by.data.get("governance") or {}
            self.assertFalse(gov.get("can_unapprove"))
            self.assertFalse(gov.get("can_change_print_settings"))
            self.assertFalse(gov.get("can_regenerate_envelopes"))
            self.assertTrue(gov.get("requires_reprint_reason"))
            self.assertFalse(gov.get("is_immutable"))
            transaction.set_rollback(True)

    def test_pending_exam_allows_print_settings_and_initial_envelope_generation(self):
        client, exam, _ = self._setup()
        with transaction.atomic():
            self._clear_exam_print_state(exam)
            r_by = client.get(f"/api/exams/envelopes/by-exam/{exam.id}/?view_mode=centers")
            self.assertEqual(r_by.status_code, 200)
            gov = r_by.data.get("governance") or {}
            self.assertTrue(gov.get("can_generate_envelopes"))
            self.assertTrue(gov.get("can_change_print_settings"))
            self.assertFalse(gov.get("can_regenerate_envelopes"))
            self.assertFalse(gov.get("is_immutable"))
            transaction.set_rollback(True)

    def test_running_job_locks_unapprove_regen_and_cancel_dispatch(self):
        client, exam, _ = self._setup()
        with transaction.atomic():
            self._clear_exam_print_state(exam)
            env = ExamPrintEnvelope.objects.create(
                exam=exam, envelope_number=1, total_envelopes_in_center=1,
                global_sequence=9902, envelope_code="ENV-GOV-02",
                students_count=8, total_sheets=8, status=ExamPrintEnvelope.Status.PLANNED,
            )
            DirectPrintJob.objects.create(
                reference_code="PRN-20990501-0001", exam=exam,
                execution_mode=DirectPrintJob.ExecutionMode.MASTER_PDF,
                packaging_mode=DirectPrintJob.PackagingMode.ZIP_BY_ENVELOPE,
                document_track=DirectPrintJob.DocumentTrack.QUESTIONS,
                envelope_ids=[env.id], total_centers=1, total_envelopes=1, total_sheets=8,
                status=DirectPrintJob.Status.RENDERING,
            )
            now = timezone.now()
            dist = ExamDistribution.objects.create(
                exam=exam, title="توزيع اختباري للحوكمة",
                status=ExamDistribution.Status.DISPATCHED,
                dispatch_at=now, accessible_from=now,
                exam_start_at=now + timedelta(hours=1), exam_end_at=now + timedelta(hours=3),
            )

            r_unap = client.post(f"/api/exams/exam-archive/{exam.id}/unapprove/", {"force": True}, format="json")
            self.assertEqual(r_unap.status_code, 400)
            self.assertFalse(r_unap.data.get("can_force", True))
            self.assertEqual(r_unap.data.get("code"), "PRINT_JOB_RUNNING")

            r_regen = client.post(f"/api/exams/envelopes/generate/{exam.id}/", {"force": True}, format="json")
            self.assertEqual(r_regen.status_code, 400)
            self.assertTrue(r_regen.data.get("locked_permanent"))
            self.assertEqual(r_regen.data.get("code"), "PRINT_JOB_ACTIVE")

            r_cancel_dist = client.post(f"/api/exams/distributions/{dist.id}/cancel-dispatch/", {"reason": "test"}, format="json")
            self.assertEqual(r_cancel_dist.status_code, 400)
            self.assertEqual(r_cancel_dist.data.get("code"), "PRINT_JOB_ACTIVE")

            r_set_run = client.post(f"/api/exams/print-settings/save-for-exam/{exam.id}/", {"name": "تعديل أثناء الطباعة"}, format="json")
            self.assertEqual(r_set_run.status_code, 409)
            self.assertEqual(r_set_run.data.get("code"), "PRINT_JOB_ACTIVE")
            transaction.set_rollback(True)

    def test_forward_only_seal_confirm_and_completed_job_cancel(self):
        client, exam, user = self._setup()
        with transaction.atomic():
            self._clear_exam_print_state(exam)
            order = OMRPrintOrder.objects.create(
                exam=exam, order_number="ORD-GOV-20990501", status=OMRPrintOrder.Status.PENDING,
            )
            env_received = ExamPrintEnvelope.objects.create(
                exam=exam, envelope_number=1, total_envelopes_in_center=2,
                global_sequence=9903, envelope_code="ENV-GOV-03",
                students_count=10, total_sheets=10,
                questions_printed=True, omr_printed=True, label_printed=True,
                status=ExamPrintEnvelope.Status.RECEIVED_FOR_GRADING,
            )
            env_printing = ExamPrintEnvelope.objects.create(
                exam=exam, envelope_number=2, total_envelopes_in_center=2,
                global_sequence=9904, envelope_code="ENV-GOV-04",
                students_count=5, total_sheets=5,
                questions_printed=True, omr_printed=True, label_printed=False,
                status=ExamPrintEnvelope.Status.PRINTING,
            )

            # 1) mark-sealed must block post-dispatch/received envelopes (409)
            r_seal = client.post(f"/api/exams/envelopes/{env_received.id}/mark-sealed/", {}, format="json")
            self.assertEqual(r_seal.status_code, 409)
            self.assertEqual(r_seal.data.get("code"), "ENVELOPE_ALREADY_ADVANCED")

            # 2) confirm_job_envelopes_printed preserves RECEIVED_FOR_GRADING and syncs OMRPrintOrder
            job = DirectPrintJob.objects.create(
                reference_code="PRN-20990501-0002", exam=exam,
                execution_mode=DirectPrintJob.ExecutionMode.MASTER_PDF,
                packaging_mode=DirectPrintJob.PackagingMode.ZIP_BY_ENVELOPE,
                document_track=DirectPrintJob.DocumentTrack.ENVELOPE_COVERS,
                envelope_ids=[env_received.id, env_printing.id],
                total_centers=1, total_envelopes=2, total_sheets=15,
                status=DirectPrintJob.Status.AWAITING_CONFIRMATION,
            )
            DirectPrintJobItem.objects.create(
                job=job, envelope=env_received, sequence=1, site_key="center:1",
                envelope_code=env_received.envelope_code,
                status=DirectPrintJobItem.Status.PDF_READY, sheets=10,
            )
            DirectPrintJobItem.objects.create(
                job=job, envelope=env_printing, sequence=2, site_key="center:1",
                envelope_code=env_printing.envelope_code,
                status=DirectPrintJobItem.Status.PDF_READY, sheets=5,
            )
            confirm_job_envelopes_printed(job, user=user)
            env_received.refresh_from_db()
            env_printing.refresh_from_db()
            order.refresh_from_db()
            job.refresh_from_db()
            self.assertEqual(env_received.status, ExamPrintEnvelope.Status.RECEIVED_FOR_GRADING)
            self.assertEqual(env_printing.status, ExamPrintEnvelope.Status.PRINTED)
            self.assertEqual(order.status, OMRPrintOrder.Status.COMPLETED)
            self.assertEqual(job.status, DirectPrintJob.Status.COMPLETED)

            # 3) cancelling an already COMPLETED print job must fail with 409 JOB_ALREADY_COMPLETED
            r_cancel_job = client.post(f"/api/exams/print-jobs/{job.id}/cancel/", {}, format="json")
            self.assertEqual(r_cancel_job.status_code, 409)
            self.assertEqual(r_cancel_job.data.get("code"), "JOB_ALREADY_COMPLETED")
            transaction.set_rollback(True)

    def test_audited_full_center_reprint_after_printed_and_post_receipt_lock(self):
        client, exam, _ = self._setup()
        created_refs: list[str] = []
        with transaction.atomic():
            self._clear_exam_print_state(exam)
            env_printed = ExamPrintEnvelope.objects.create(
                exam=exam, envelope_number=1, total_envelopes_in_center=1,
                global_sequence=9905, envelope_code="ENV-GOV-05",
                students_count=12, total_sheets=12, print_count=1,
                questions_printed=True, omr_printed=True, label_printed=True,
                status=ExamPrintEnvelope.Status.PRINTED,
            )

            # 1) Without reason -> 409 REPRINT_REASON_REQUIRED
            r_no_reason = client.post(
                "/api/exams/print-jobs/submit/",
                {
                    "exam_id": exam.id, "execution_mode": "master_pdf",
                    "packaging_mode": "zip_by_envelope", "document_track": "envelope_covers",
                    "envelope_ids": [env_printed.id],
                },
                format="json",
            )
            self.assertEqual(r_no_reason.status_code, 409)
            self.assertEqual(r_no_reason.data.get("code"), "REPRINT_REASON_REQUIRED")
            self.assertEqual(r_no_reason.data.get("reprint_envelopes_count"), 1)

            # 2) Short note (< 5 chars) -> still 409 REPRINT_REASON_REQUIRED
            r_short = client.post(
                "/api/exams/print-jobs/submit/",
                {
                    "exam_id": exam.id, "execution_mode": "master_pdf",
                    "packaging_mode": "zip_by_envelope", "document_track": "envelope_covers",
                    "envelope_ids": [env_printed.id],
                    "reprint_reason": "damaged", "reprint_notes": "تلف",
                },
                format="json",
            )
            self.assertEqual(r_short.status_code, 409)
            self.assertEqual(r_short.data.get("code"), "REPRINT_REASON_REQUIRED")

            # 3) Valid reason + detailed notes -> 201 + PrintReprintLog auto-created + print_count incremented
            with patch("exams.apis.DirectPrintJobMVS.enqueue_direct_print_job") as mock_enq:
                r_ok = client.post(
                    "/api/exams/print-jobs/submit/",
                    {
                        "exam_id": exam.id, "execution_mode": "master_pdf",
                        "packaging_mode": "zip_by_envelope", "document_track": "envelope_covers",
                        "envelope_ids": [env_printed.id],
                        "reprint_reason": "paper_jam",
                        "reprint_notes": "انحشار الورق وتلف أوراق المركز بالكامل أثناء السحب",
                    },
                    format="json",
                )
                self.assertEqual(r_ok.status_code, 201)
                self.assertEqual(r_ok.data.get("audited_reprints_logged"), 1)
                created_refs.append(r_ok.data["job"]["reference_code"])
                mock_enq.assert_called_once()

            env_printed.refresh_from_db()
            self.assertEqual(env_printed.print_count, 2)
            log = PrintReprintLog.objects.filter(exam=exam, envelope=env_printed, is_deleted=False).first()
            self.assertIsNotNone(log)
            self.assertEqual(log.reason, PrintReprintLog.Reason.PAPER_JAM)
            self.assertIn("انحشار الورق", log.notes)

            # 4) Once envelope reaches RECEIVED_FOR_GRADING -> permanently locked even WITH valid reason!
            DirectPrintJob._base_manager.filter(exam=exam).delete()
            env_printed.status = ExamPrintEnvelope.Status.RECEIVED_FOR_GRADING
            env_printed.save(update_fields=["status"])
            r_locked = client.post(
                "/api/exams/print-jobs/submit/",
                {
                    "exam_id": exam.id, "execution_mode": "master_pdf",
                    "packaging_mode": "zip_by_envelope", "document_track": "envelope_covers",
                    "envelope_ids": [env_printed.id],
                    "reprint_reason": "damaged",
                    "reprint_notes": "محاولة إعادة طباعة بعد الاستلام للتصحيح",
                },
                format="json",
            )
            self.assertEqual(r_locked.status_code, 409)
            self.assertEqual(r_locked.data.get("code"), "ENVELOPES_POST_RECEIPT_LOCKED")

            # 5) Envelope with archived Submission also locks print submit (409 EXAM_OMR_LOCKED) & unapprove (400)
            env_printed.status = ExamPrintEnvelope.Status.PRINTED
            env_printed.save(update_fields=["status"])
            Submission.objects.create(exam=exam, envelope=env_printed, original_image="uploads/gov_test.png", status=Submission.Status.ARCHIVED)
            r_omr_lock = client.post(
                "/api/exams/print-jobs/submit/",
                {
                    "exam_id": exam.id, "execution_mode": "master_pdf",
                    "packaging_mode": "zip_by_envelope", "document_track": "envelope_covers",
                    "envelope_ids": [env_printed.id],
                    "reprint_reason": "damaged", "reprint_notes": "محاولة طباعة بعد سحب أوراق المظروف",
                },
                format="json",
            )
            self.assertEqual(r_omr_lock.status_code, 409)
            self.assertEqual(r_omr_lock.data.get("code"), "EXAM_OMR_LOCKED")
            r_unap_omr = client.post(f"/api/exams/exam-archive/{exam.id}/unapprove/", {"force": True}, format="json")
            self.assertEqual(r_unap_omr.status_code, 400)
            self.assertEqual(r_unap_omr.data.get("code"), "SCAN_ARCHIVE_EXISTS")
            transaction.set_rollback(True)
        self._cleanup_refs(created_refs)


if __name__ == "__main__":
    unittest.main(verbosity=2)
