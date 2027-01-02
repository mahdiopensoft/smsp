"""
Targeted tests for asynchronous Celery Exam Approval + SHA-256 Freezing + High-Speed Seating.
Verifies:
1. Pre-flight status endpoint returns real eligible student & model counts.
2. Start endpoint dispatches Celery job, guards against concurrent duplicate jobs,
   and blocks unapprove (409) while an approval job is running.
3. execute_exam_approval_job freezes keys, seats students deterministically via COPY/bulk,
   reaches 100%, and flips exam.is_approved = True.
4. Honest failure rollback: mid-way failure cleans up partial registrations, keeps
   exam.is_approved = False, and marks job as failed with non-empty error_message.
"""
from unittest.mock import MagicMock, patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from academic.models.common.AcademicYear import AcademicYear
from academic.models.common.Student import Student
from exams.models.Exam import Exam
from exams.models.ExamApprovalJob import ExamApprovalJob
from exams.models.ExamModelImportBatch import ExamModelImportBatch
from exams.models.ExamVersion import ExamVersion
from exams.models.StudentExamRegistration import StudentExamRegistration
from exams.services.exam_approval_job_service import execute_exam_approval_job


class ExamApprovalJobTestCase(TestCase):
    databases = {"default", "log", "screen"}

    def setUp(self):
        User = get_user_model()
        self.admin = User.objects.create_superuser(
            username="approval_job_admin",
            password="TestPassword123!",
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.admin)

        self.year = AcademicYear.objects.create(
            hijri_year="1447",
            gregorian_year="2025-2026",
            is_active=True,
        )
        self.exam = Exam.objects.create(
            title="اختبار تجريبي للاعتماد الخلفي",
            uniqueCode="TST-APR-001",
            year=self.year,
            institution_type="school",
            is_approved=False,
        )
        self.v1 = ExamVersion.objects.create(
            exam=self.exam, versionCode="V01", sequence_order=1
        )
        self.v2 = ExamVersion.objects.create(
            exam=self.exam, versionCode="V02", sequence_order=2
        )
        self.students = [
            Student.objects.create(
                name_ar=f"طالب اختبار أول ثاني ثالث {i}",
                academic_number=f"99000{i}",
                is_active=True,
            )
            for i in range(1, 7)
        ]

    def test_status_start_duplicate_guard_and_unapprove_lock(self):
        # 1) Pre-flight status
        r_status = self.client.get(f"/api/exams/exam-archive/{self.exam.id}/approval-job-status/")
        self.assertEqual(r_status.status_code, 200)
        self.assertEqual(r_status.data["models_count"], 2)
        self.assertEqual(r_status.data["eligible_students_count"], 6)
        self.assertFalse(r_status.data["has_active_job"])

        # 2) Start async job (mock Celery .delay so we test HTTP contract deterministically)
        fake_async = MagicMock(id="celery-task-xyz-1")
        with patch("exams.tasks.run_exam_approval_job_task.delay", return_value=fake_async) as mock_delay:
            r_start = self.client.post(f"/api/exams/exam-archive/{self.exam.id}/start-approval-job/")
            self.assertEqual(r_start.status_code, 202)
            self.assertTrue(r_start.data["queued"])
            job_id = r_start.data["job"]["id"]
            self.assertEqual(r_start.data["job"]["celery_task_id"], "celery-task-xyz-1")
            mock_delay.assert_called_once_with(job_id)

            # 3) Duplicate start returns existing active job without spawning a second task
            r_dup = self.client.post(f"/api/exams/exam-archive/{self.exam.id}/start-approval-job/")
            self.assertEqual(r_dup.status_code, 202)
            self.assertTrue(r_dup.data["already_running"])
            self.assertEqual(r_dup.data["job"]["id"], job_id)
            mock_delay.assert_called_once()

        # 4) Unapprove is locked with 409 while approval job is active
        r_unap = self.client.post(f"/api/exams/exam-archive/{self.exam.id}/unapprove/", {}, format="json")
        self.assertEqual(r_unap.status_code, 409)
        self.assertEqual(r_unap.data["code"], "APPROVAL_JOB_RUNNING")

    def test_execute_job_seats_students_and_freezes_keys(self):
        job = ExamApprovalJob.objects.create(
            reference_code=ExamApprovalJob.generate_reference_code(),
            exam=self.exam,
            initiated_by=self.admin,
            status=ExamApprovalJob.Status.QUEUED,
            total_students=6,
            total_models=2,
        )
        res = execute_exam_approval_job(job.id)
        self.assertTrue(res["success"])

        job.refresh_from_db()
        self.exam.refresh_from_db()
        self.v1.refresh_from_db()
        self.v2.refresh_from_db()

        self.assertEqual(job.status, ExamApprovalJob.Status.COMPLETED)
        self.assertEqual(job.progress_percent, 100)
        self.assertEqual(job.processed_students, 6)
        self.assertEqual(job.frozen_models, 2)
        self.assertTrue(self.exam.is_approved)
        self.assertEqual(self.v1.key_status, ExamVersion.KeyStatus.FROZEN)
        self.assertEqual(self.v2.key_status, ExamVersion.KeyStatus.FROZEN)

        regs = list(
            StudentExamRegistration.objects.filter(examVersion__exam=self.exam, is_deleted=False)
            .order_by("seatNumber")
        )
        self.assertEqual(len(regs), 6)
        # Adjacent seated students must alternate strictly between V01 and V02
        for i in range(1, len(regs)):
            self.assertNotEqual(regs[i].examVersion_id, regs[i - 1].examVersion_id)

        # Fast unapprove must clear all registrations & unfreeze keys cleanly
        r_unap = self.client.post(f"/api/exams/exam-archive/{self.exam.id}/unapprove/", {}, format="json")
        self.assertEqual(r_unap.status_code, 200, r_unap.data)
        self.exam.refresh_from_db()
        self.v1.refresh_from_db()
        self.v2.refresh_from_db()
        self.assertFalse(self.exam.is_approved)
        self.assertEqual(self.v1.key_status, ExamVersion.KeyStatus.DRAFT)
        self.assertEqual(self.v2.key_status, ExamVersion.KeyStatus.DRAFT)
        self.assertEqual(StudentExamRegistration.objects.filter(examVersion__exam=self.exam).count(), 0)

    def test_failure_rolls_back_partial_registrations_honestly(self):
        job = ExamApprovalJob.objects.create(
            reference_code=ExamApprovalJob.generate_reference_code(),
            exam=self.exam,
            initiated_by=self.admin,
            status=ExamApprovalJob.Status.QUEUED,
            total_students=6,
            total_models=2,
        )

        def _boom(*args, **kwargs):
            StudentExamRegistration.objects.create(
                student_profile=self.students[0],
                examVersion=self.v1,
                seatNumber="990001",
            )
            raise RuntimeError("Simulated seating disk error")

        with patch("exams.services.exam_approval_job_service.stream_seat_students_for_exam", side_effect=_boom):
            res = execute_exam_approval_job(job.id)

        self.assertFalse(res["success"])
        job.refresh_from_db()
        self.exam.refresh_from_db()
        self.assertEqual(job.status, ExamApprovalJob.Status.FAILED)
        self.assertIn("Simulated seating disk error", job.error_message)
        self.assertFalse(self.exam.is_approved)
        self.assertEqual(
            StudentExamRegistration.objects.filter(examVersion__exam=self.exam).count(),
            0,
        )

    def test_rollback_blocked_during_active_approval_and_deletes_empty_draft_after(self):
        self.exam.creation_mode = "imported_models"
        self.exam.save(update_fields=["creation_mode"])
        batch = ExamModelImportBatch.objects.create(
            exam=self.exam,
            import_mode=ExamModelImportBatch.ImportModeChoices.MINISTRY_PACKAGE,
            models_count=2,
            total_questions_count=0,
            status=ExamModelImportBatch.StatusChoices.COMMITTED,
        )
        ExamVersion.objects.filter(exam=self.exam).update(import_batch=batch)

        # 1) While an ExamApprovalJob is active, rollback MUST be blocked with 409
        active_job = ExamApprovalJob.objects.create(
            reference_code=ExamApprovalJob.generate_reference_code(),
            exam=self.exam,
            initiated_by=self.admin,
            status=ExamApprovalJob.Status.SEATING_STUDENTS,
            total_students=6,
            total_models=2,
        )
        r_blocked = self.client.post(
            f"/api/exams/imported-models/{self.exam.id}/rollback-batch/{batch.id}/",
            {},
            format="json",
        )
        self.assertEqual(r_blocked.status_code, 409)
        self.assertEqual(r_blocked.data["code"], "APPROVAL_JOB_RUNNING")
        self.assertEqual(ExamVersion.objects.filter(exam=self.exam, is_deleted=False).count(), 2)

        # 2) Once job is no longer active (failed), rolling back the ONLY batch deletes the ghost draft exam
        active_job.status = ExamApprovalJob.Status.FAILED
        active_job.save(update_fields=["status"])
        r_ok = self.client.post(
            f"/api/exams/imported-models/{self.exam.id}/rollback-batch/{batch.id}/",
            {},
            format="json",
        )
        self.assertEqual(r_ok.status_code, 200)
        self.assertTrue(r_ok.data["exam_deleted"])
        self.assertEqual(r_ok.data["remaining_models_count"], 0)
        self.exam.refresh_from_db()
        self.assertTrue(self.exam.is_deleted)
