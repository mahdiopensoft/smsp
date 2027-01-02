"""
Targeted tests for asynchronous Celery Ready-Made Exam Models Import (`commit` + `append`).
Verifies:
1. start-commit-job validates payload, persists ReadyModelsImportJob, dispatches Celery task (202),
   and execute_ready_models_import_job creates visible Exam + Batch + Versions at 100%.
2. start-append-job appends additional models via Celery and blocks concurrent append (409).
3. Failure mid-way cleans up hidden Exam and partial Batch honestly (zero ghost exams).
"""
from unittest.mock import MagicMock, patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from academic.models.common.AcademicYear import AcademicYear
from academic.models.schools.SchoolSubject import SchoolSubject
from bank.models.Question import Question
from exams.models.Exam import Exam
from exams.models.ExamVersion import ExamVersion
from exams.models.ReadyModelsImportJob import ReadyModelsImportJob
from exams.services.ready_models_import_job_service import execute_ready_models_import_job


def _sample_model(code: str, q_prefix: str) -> dict:
    return {
        "sequence_order": 1,
        "version_code": code,
        "display_label": f"نموذج {code}",
        "source_file_name": f"{code}.xlsx",
        "source_sheet_name": "Sheet1",
        "questions_count": 2,
        "total_marks": 4.0,
        "questions": [
            {
                "order_index": 1,
                "question_type": Question.TypeChoices.TRUE_FALSE,
                "content": f"{q_prefix} سؤال صح وخطأ أول للتحقق من الاستيراد",
                "mark": 2.0,
                "correct_option_index": 0,
                "options": [
                    {"text": "صح", "is_correct": True},
                    {"text": "خطأ", "is_correct": False},
                ],
            },
            {
                "order_index": 2,
                "question_type": Question.TypeChoices.SINGLE_CHOICE,
                "content": f"{q_prefix} سؤال اختيار من متعدد ثانٍ للتحقق",
                "mark": 2.0,
                "correct_option_index": 1,
                "options": [
                    {"text": "الخيار أ", "is_correct": False},
                    {"text": "الخيار ب", "is_correct": True},
                    {"text": "الخيار ج", "is_correct": False},
                    {"text": "الخيار د", "is_correct": False},
                ],
            },
        ],
    }


class ReadyModelsImportJobTestCase(TestCase):
    databases = {"default", "log", "screen"}

    def setUp(self):
        User = get_user_model()
        self.admin = User.objects.create_superuser(
            username="ready_import_admin",
            password="TestPassword123!",
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.admin)

        self.year = AcademicYear.objects.create(
            hijri_year="1447",
            gregorian_year="2025-2026",
            is_active=True,
        )
        self.school_subject = SchoolSubject.objects.create(
            name_ar="الفيزياء",
            name_en="Physics",
        )

    def test_commit_and_append_jobs_end_to_end(self):
        fake_async = MagicMock(id="celery-imp-1")
        with patch("exams.tasks.run_ready_models_import_job_task.delay", return_value=fake_async) as mock_delay:
            r_start = self.client.post(
                "/api/exams/imported-models/start-commit-job/",
                {
                    "institution_type": "school",
                    "year": self.year.id,
                    "subject": self.school_subject.id,
                    "title": "اختبار الفيزياء التجريبي",
                    "total_marks": 4,
                    "import_mode": "separate_files",
                    "models": [_sample_model("PAT01", "نموذج1"), _sample_model("PAT02", "نموذج2")],
                },
                format="json",
            )
            self.assertEqual(r_start.status_code, 202, r_start.data)
            job_id = r_start.data["job"]["id"]
            mock_delay.assert_called_once_with(job_id)

        # Execute in worker
        res = execute_ready_models_import_job(job_id)
        self.assertTrue(res["success"], res)

        r_status = self.client.get(f"/api/exams/imported-models/import-job-status/{job_id}/")
        self.assertEqual(r_status.status_code, 200)
        job_data = r_status.data["job"]
        self.assertEqual(job_data["status"], "completed")
        self.assertEqual(job_data["progress_percent"], 100)
        self.assertEqual(job_data["processed_models"], 2)
        self.assertEqual(job_data["processed_questions"], 4)

        exam_id = job_data["result"]["exam_id"]
        exam = Exam.objects.get(pk=exam_id, is_deleted=False)
        self.assertEqual(ExamVersion.objects.filter(exam=exam, is_deleted=False).count(), 2)

        # Append one more model via Celery job + verify concurrent append returns 409
        with patch("exams.tasks.run_ready_models_import_job_task.delay", return_value=MagicMock(id="celery-imp-2")):
            r_app = self.client.post(
                f"/api/exams/imported-models/{exam_id}/start-append-job/",
                {
                    "import_mode": "separate_files",
                    "models": [_sample_model("PAT03", "نموذج3")],
                },
                format="json",
            )
            self.assertEqual(r_app.status_code, 202, r_app.data)
            append_job_id = r_app.data["job"]["id"]

            r_dup = self.client.post(
                f"/api/exams/imported-models/{exam_id}/start-append-job/",
                {
                    "import_mode": "separate_files",
                    "models": [_sample_model("PAT04", "نموذج4")],
                },
                format="json",
            )
            self.assertEqual(r_dup.status_code, 409)
            self.assertEqual(r_dup.data["code"], "IMPORT_JOB_RUNNING")

        res_app = execute_ready_models_import_job(append_job_id)
        self.assertTrue(res_app["success"], res_app)
        self.assertEqual(ExamVersion.objects.filter(exam=exam, is_deleted=False).count(), 3)

    def test_commit_job_failure_cleans_up_hidden_exam(self):
        with patch("exams.tasks.run_ready_models_import_job_task.delay", return_value=MagicMock(id="celery-fail-1")):
            r_start = self.client.post(
                "/api/exams/imported-models/start-commit-job/",
                {
                    "institution_type": "school",
                    "year": self.year.id,
                    "subject": self.school_subject.id,
                    "title": "اختبار سيفشل منتصف الطريق",
                    "total_marks": 4,
                    "import_mode": "separate_files",
                    "models": [_sample_model("PAT01", "فشل1")],
                },
                format="json",
            )
            self.assertEqual(r_start.status_code, 202)
            job_id = r_start.data["job"]["id"]

        with patch("exams.apis.ImportedExamModelsMVS._persist_single_model", side_effect=RuntimeError("Simulated disk error")):
            res = execute_ready_models_import_job(job_id)

        self.assertFalse(res["success"])
        job = ReadyModelsImportJob.objects.get(pk=job_id)
        self.assertEqual(job.status, ReadyModelsImportJob.Status.FAILED)
        self.assertIn("Simulated disk error", job.error_message)
        self.assertEqual(Exam.objects.filter(title="اختبار سيفشل منتصف الطريق", is_deleted=False).count(), 0)

    def test_commit_blocked_when_approved_exam_exists(self):
        Exam.objects.create(
            uniqueCode="IMP-APR-EXIST",
            title="اختبار الفيزياء المعتمد",
            institution_type="school",
            year=self.year,
            school_subject=self.school_subject,
            creation_mode="imported_models",
            total_marks=4,
            is_approved=True,
        )
        payload = {
            "institution_type": "school",
            "year": self.year.id,
            "subject": self.school_subject.id,
            "title": "محاولة استيراد ثانية لنفس المادة",
            "total_marks": 4,
            "import_mode": "separate_files",
            "models": [_sample_model("PAT01", "مكرر")],
        }
        r_async = self.client.post("/api/exams/imported-models/start-commit-job/", payload, format="json")
        self.assertEqual(r_async.status_code, 409)
        self.assertEqual(r_async.data["code"], "APPROVED_EXAM_ALREADY_EXISTS")

        r_sync = self.client.post("/api/exams/imported-models/commit/", payload, format="json")
        self.assertEqual(r_sync.status_code, 409)
        self.assertEqual(r_sync.data["code"], "APPROVED_EXAM_ALREADY_EXISTS")
