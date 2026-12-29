"""
Automated verification for Phases 1 + 2 + 3 of High-Volume Exam Printing:
  1. Normalized `DirectPrintJobItem` server-side pagination (10 centers/page + search + status filter).
  2. Hierarchical ZIP packaging (`zip_by_envelope` and `zip_by_center`) with clean Arabic filenames & UTF-8 BOM CSV manifest.
  3. Explicit rejection of `single_pdf` packaging mode (`HTTP 400`).
  4. HMAC-signed zero-RAM streaming downloads (full archive, single center, single envelope).
  5. Real Celery task registration & dedicated `smsp-001.printing` queue routing.
"""
from __future__ import annotations

import io
import os
from pathlib import Path
import sys
import unittest
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
os.environ["DJANGO_ALLOW_ASYNC_UNSAFE"] = "true"

import django  # noqa: E402
django.setup()

from django.conf import settings  # noqa: E402
from django.contrib.auth import get_user_model  # noqa: E402
from django.db import transaction  # noqa: E402
import pypdf  # noqa: E402
from rest_framework.test import APIClient  # noqa: E402

from config.celery import PRINTING_QUEUE_NAME, app_integration  # noqa: E402
from exams.models.DirectPrintJob import DirectPrintJob  # noqa: E402
from exams.models.DirectPrintJobItem import DirectPrintJobItem  # noqa: E402
from exams.models.Exam import Exam  # noqa: E402
from exams.models.ExamPrintEnvelope import ExamPrintEnvelope  # noqa: E402
from exams.services.printing.print_packaging_service import (  # noqa: E402
    build_job_zip_archive,
    write_envelope_artifact,
)


def _make_tiny_pdf_bytes() -> bytes:
    w = pypdf.PdfWriter()
    w.add_blank_page(width=200, height=200)
    b = io.BytesIO()
    w.write(b)
    return b.getvalue()


class PrintPackagingPaginationAndCeleryTests(unittest.TestCase):
    def test_celery_print_task_registered_and_routed_to_printing_queue(self):
        import exams.tasks  # noqa: F401

        self.assertIn("exams.run_direct_print_job", app_integration.tasks)
        route = (app_integration.conf.task_routes or {}).get("exams.run_direct_print_job") or {}
        self.assertEqual(route.get("queue"), PRINTING_QUEUE_NAME)
        self.assertTrue(PRINTING_QUEUE_NAME.endswith(".printing"))

    def test_submit_rejects_single_pdf_packaging_mode(self):
        exam = Exam.objects.filter(is_deleted=False).first()
        if not exam:
            self.skipTest("No exam in DB")
        client = APIClient()
        user = get_user_model().objects.filter(is_superuser=True).first()
        client.force_authenticate(user)
        resp = client.post(
            "/api/exams/print-jobs/submit/",
            {
                "exam_id": exam.id,
                "execution_mode": "master_pdf",
                "packaging_mode": "single_pdf",
                "document_track": "envelope_covers",
            },
            format="json",
        )
        self.assertEqual(resp.status_code, 400)
        self.assertEqual((resp.data or {}).get("code"), "INVALID_PACKAGING_MODE")

    def test_paginated_centers_hierarchical_zip_and_streaming_downloads(self):
        exam = Exam.objects.select_related("subject", "school_subject", "class_track").filter(is_deleted=False).first()
        if not exam:
            self.skipTest("No exam in DB")

        user = get_user_model().objects.filter(is_superuser=True).first()
        client = APIClient()
        client.force_authenticate(user)
        tiny_pdf = _make_tiny_pdf_bytes()
        created_ref = None

        with transaction.atomic():
            ref = DirectPrintJob.generate_reference_code()
            created_ref = ref
            envs = []
            for idx in range(1, 13):
                envs.append(ExamPrintEnvelope.objects.create(
                    exam=exam,
                    envelope_number=1,
                    total_envelopes_in_center=1,
                    global_sequence=9000 + idx,
                    envelope_code=f"ENV-TST-{idx:02d}-01",
                    seat_from=str(900000 + idx * 100),
                    seat_to=str(900099 + idx * 100),
                    students_count=100,
                    total_sheets=100,
                    status=ExamPrintEnvelope.Status.PRINTING,
                ))

            job = DirectPrintJob.objects.create(
                reference_code=ref,
                exam=exam,
                execution_mode=DirectPrintJob.ExecutionMode.MASTER_PDF,
                packaging_mode=DirectPrintJob.PackagingMode.ZIP_BY_ENVELOPE,
                job_scope=DirectPrintJob.JobScope.FILTERED_BATCH,
                document_track=DirectPrintJob.DocumentTrack.OMR_SHEETS,
                envelope_ids=[e.id for e in envs],
                total_centers=12,
                completed_centers=12,
                total_envelopes=12,
                completed_envelopes=12,
                total_sheets=1200,
                processed_sheets=1200,
                elapsed_ms=6000,
                status=DirectPrintJob.Status.AWAITING_CONFIRMATION,
            )

            items = []
            for idx, env in enumerate(envs, start=1):
                rel, sha = write_envelope_artifact(ref, env.envelope_code, tiny_pdf)
                items.append(DirectPrintJobItem(
                    job=job,
                    envelope=env,
                    sequence=idx,
                    governorate_id_val=1 if idx <= 6 else 2,
                    governorate_name="الأمانة" if idx <= 6 else "تعز",
                    directorate_id_val=10 if idx <= 6 else 20,
                    directorate_name="السبعين" if idx <= 6 else "القاهرة",
                    site_key=f"center:{700 + idx}",
                    center_code=str(700 + idx),
                    center_name=f"مركز اختبار رقم {idx}",
                    envelope_code=env.envelope_code,
                    envelope_number=1,
                    seat_from=env.seat_from,
                    seat_to=env.seat_to,
                    sheets=100,
                    status=DirectPrintJobItem.Status.PDF_READY,
                    elapsed_ms=500,
                    size_bytes=len(tiny_pdf),
                    artifact_rel_path=rel,
                    sha256_hex=sha,
                ))
            DirectPrintJobItem.objects.bulk_create(items)
            saved_items = list(DirectPrintJobItem.objects.filter(job=job).order_by("sequence"))

            # 1. Verify `zip_by_envelope` folder hierarchy, official name, and UTF-8 BOM CSV manifest
            rel_zip, official_name, sz = build_job_zip_archive(job, saved_items)
            self.assertGreater(sz, 0)
            self.assertTrue(official_name.endswith(".zip"))
            self.assertNotIn(ref, official_name)
            self.assertIn("حسب_المظاريف", official_name)
            with zipfile.ZipFile(Path(settings.MEDIA_ROOT) / rel_zip, "r") as zf:
                names = zf.namelist()
                self.assertTrue(any("01_الأمانة/01_السبعين/701_مركز_اختبار_رقم_1/مظروف_01_" in n for n in names))
                manifest_name = next((n for n in names if n.endswith("فهرس_التسليم_والأعداد.csv")), None)
                self.assertIsNotNone(manifest_name)
                manifest_raw = zf.read(manifest_name).decode("utf-8-sig")
                self.assertIn("مركز اختبار رقم 1", manifest_raw)

            # 2. Verify `zip_by_center` folder hierarchy
            job.packaging_mode = DirectPrintJob.PackagingMode.ZIP_BY_CENTER
            rel_zip_c, official_name_c, _ = build_job_zip_archive(job, saved_items)
            self.assertIn("حسب_المراكز", official_name_c)
            with zipfile.ZipFile(Path(settings.MEDIA_ROOT) / rel_zip_c, "r") as zf:
                c_names = zf.namelist()
                self.assertTrue(any("01_الأمانة/01_السبعين/701_مركز_اختبار_رقم_1_(1_مظروف_100_ورقة).pdf" in n for n in c_names))

            job.packaging_mode = DirectPrintJob.PackagingMode.ZIP_BY_ENVELOPE
            job.artifact_rel_path = rel_zip
            job.artifact_filename = official_name
            job.artifact_size_bytes = sz
            job.save()

            # 3. Verify server-side paginated centers endpoint (10 per page -> 2 pages for 12 centers)
            r_p1 = client.get(f"/api/exams/print-jobs/{job.id}/centers/?page=1&page_size=10")
            self.assertEqual(r_p1.status_code, 200)
            self.assertEqual(len(r_p1.data["results"]), 10)
            self.assertEqual(r_p1.data["pagination"]["num_pages"], 2)
            self.assertEqual(r_p1.data["pagination"]["count"], 12)
            self.assertEqual(len(r_p1.data["governorates"]), 2)

            r_p2 = client.get(f"/api/exams/print-jobs/{job.id}/centers/?page=2&page_size=10")
            self.assertEqual(r_p2.status_code, 200)
            self.assertEqual(len(r_p2.data["results"]), 2)

            r_search = client.get(f"/api/exams/print-jobs/{job.id}/centers/?search=رقم 11")
            self.assertEqual(len(r_search.data["results"]), 1)
            self.assertEqual(r_search.data["results"][0]["center_code"], "711")

            r_items = client.get(f"/api/exams/print-jobs/{job.id}/center-items/?site_key=center:701")
            self.assertEqual(r_items.status_code, 200)
            self.assertEqual(len(r_items.data["results"]), 1)
            self.assertTrue(r_items.data["results"][0]["has_pdf"])

            # 4. Verify HMAC signed streaming download (archive, single center, single envelope, and reject bad token)
            tok_resp = client.post(f"/api/exams/print-jobs/{job.id}/download-token/")
            self.assertEqual(tok_resp.status_code, 200)
            tok = tok_resp.data["token"]

            anon = APIClient()
            self.assertEqual(anon.get(f"/api/exams/print-jobs/{job.id}/stream-download/?token=bad").status_code, 403)

            dl_arc = anon.get(f"/api/exams/print-jobs/{job.id}/stream-download/?token={tok}&kind=archive")
            self.assertEqual(dl_arc.status_code, 200)
            self.assertEqual(dl_arc["Content-Type"], "application/zip")

            dl_ctr = anon.get(f"/api/exams/print-jobs/{job.id}/stream-download/?token={tok}&kind=center&site_key=center:701")
            self.assertEqual(dl_ctr.status_code, 200)

            dl_env = anon.get(f"/api/exams/print-jobs/{job.id}/stream-download/?token={tok}&kind=envelope&envelope_id={envs[0].id}")
            self.assertEqual(dl_env.status_code, 200)
            self.assertEqual(dl_env["Content-Type"], "application/pdf")

            transaction.set_rollback(True)

        # Close streamed file handles outside atomic block so request_finished doesn't close test DB conn early
        for resp_obj in (dl_arc, dl_ctr, dl_env):
            resp_obj.close()

        # Cleanup temp test artifact folder on disk
        if created_ref:
            import shutil
            shutil.rmtree(Path(settings.MEDIA_ROOT) / "direct_print_jobs" / created_ref, ignore_errors=True)

    def test_purge_keeps_only_latest_job_per_exam_and_deletes_old_files(self):
        from exams.services.printing.job_item_state import purge_previous_exam_print_jobs

        exam = Exam.objects.filter(is_deleted=False).first()
        if not exam:
            self.skipTest("No exam in DB")
        tiny_pdf = _make_tiny_pdf_bytes()
        created_refs: list[str] = []
        jobs_root = Path(settings.MEDIA_ROOT) / "direct_print_jobs"

        with transaction.atomic():
            env = ExamPrintEnvelope.objects.create(
                exam=exam, envelope_number=1, total_envelopes_in_center=1,
                global_sequence=9991, envelope_code="ENV-PRG-01",
                students_count=10, total_sheets=10, status=ExamPrintEnvelope.Status.PLANNED,
            )
            old_job = DirectPrintJob.objects.create(
                reference_code="PRN-20990101-0001", exam=exam,
                execution_mode=DirectPrintJob.ExecutionMode.MASTER_PDF,
                packaging_mode=DirectPrintJob.PackagingMode.ZIP_BY_ENVELOPE,
                document_track=DirectPrintJob.DocumentTrack.OMR_SHEETS,
                envelope_ids=[env.id], total_centers=1, total_envelopes=1, total_sheets=10,
                artifact_rel_path="direct_print_jobs/PRN-20990101-0001/package.zip",
            )
            created_refs.append(old_job.reference_code)
            rel_old, sha_old = write_envelope_artifact(old_job.reference_code, env.envelope_code, tiny_pdf)
            (jobs_root / f"bundle_{old_job.reference_code}.json").write_text("{}", encoding="utf-8")
            (jobs_root / f"{old_job.reference_code}.pdf").write_bytes(tiny_pdf)
            DirectPrintJobItem.objects.create(
                job=old_job, envelope=env, sequence=1, site_key="center:1",
                center_name="مركز قديم", envelope_code=env.envelope_code,
                sheets=10, status=DirectPrintJobItem.Status.PDF_READY,
                artifact_rel_path=rel_old, sha256_hex=sha_old,
            )

            new_job = DirectPrintJob.objects.create(
                reference_code="PRN-20990101-0002", exam=exam,
                execution_mode=DirectPrintJob.ExecutionMode.MASTER_PDF,
                packaging_mode=DirectPrintJob.PackagingMode.ZIP_BY_ENVELOPE,
                document_track=DirectPrintJob.DocumentTrack.OMR_SHEETS,
                envelope_ids=[env.id], total_centers=1, total_envelopes=1, total_sheets=10,
            )
            created_refs.append(new_job.reference_code)
            write_envelope_artifact(new_job.reference_code, env.envelope_code, tiny_pdf)
            (jobs_root / f"bundle_{new_job.reference_code}.json").write_text("{}", encoding="utf-8")

            res = purge_previous_exam_print_jobs(exam.id, keep_job_id=new_job.id)
            self.assertGreaterEqual(res["deleted_jobs"], 1)
            self.assertFalse(DirectPrintJob._base_manager.filter(pk=old_job.id).exists())
            self.assertFalse(DirectPrintJobItem._base_manager.filter(job_id=old_job.id).exists())
            self.assertFalse((jobs_root / old_job.reference_code).exists())
            self.assertFalse((jobs_root / f"bundle_{old_job.reference_code}.json").exists())
            self.assertFalse((jobs_root / f"{old_job.reference_code}.pdf").exists())

            # Latest job & its files MUST remain intact
            self.assertTrue(DirectPrintJob._base_manager.filter(pk=new_job.id).exists())
            self.assertTrue((jobs_root / new_job.reference_code).exists())
            self.assertTrue((jobs_root / f"bundle_{new_job.reference_code}.json").exists())
            transaction.set_rollback(True)

        import shutil
        for r in created_refs:
            shutil.rmtree(jobs_root / r, ignore_errors=True)
            for extra in (jobs_root / f"bundle_{r}.json", jobs_root / f"{r}.pdf"):
                if extra.is_file():
                    extra.unlink()

    def test_pause_and_cancel_preserve_progress_and_resume_remaining(self):
        from unittest.mock import patch

        exam = Exam.objects.filter(is_deleted=False).first()
        if not exam:
            self.skipTest("No exam in DB")
        user = get_user_model().objects.filter(is_superuser=True).first()
        client = APIClient()
        client.force_authenticate(user)
        tiny_pdf = _make_tiny_pdf_bytes()
        created_ref = None

        with transaction.atomic():
            ref = DirectPrintJob.generate_reference_code()
            created_ref = ref
            e1 = ExamPrintEnvelope.objects.create(
                exam=exam, envelope_number=1, total_envelopes_in_center=2,
                global_sequence=9911, envelope_code="ENV-RES-01", students_count=5, total_sheets=5,
                status=ExamPrintEnvelope.Status.PRINTING,
            )
            e2 = ExamPrintEnvelope.objects.create(
                exam=exam, envelope_number=2, total_envelopes_in_center=2,
                global_sequence=9912, envelope_code="ENV-RES-02", students_count=5, total_sheets=5,
                status=ExamPrintEnvelope.Status.PLANNED,
            )
            job = DirectPrintJob.objects.create(
                reference_code=ref, exam=exam,
                execution_mode=DirectPrintJob.ExecutionMode.MASTER_PDF,
                packaging_mode=DirectPrintJob.PackagingMode.ZIP_BY_ENVELOPE,
                document_track=DirectPrintJob.DocumentTrack.ENVELOPE_COVERS,
                envelope_ids=[e1.id, e2.id], total_centers=1, completed_centers=0,
                total_envelopes=2, completed_envelopes=1, total_sheets=2, processed_sheets=1,
                status=DirectPrintJob.Status.RENDERING,
            )
            rel1, sha1 = write_envelope_artifact(ref, e1.envelope_code, tiny_pdf)
            i1 = DirectPrintJobItem.objects.create(
                job=job, envelope=e1, sequence=1, site_key="center:801", center_name="مركز استئناف",
                envelope_code=e1.envelope_code, envelope_number=1, sheets=1,
                status=DirectPrintJobItem.Status.PDF_READY, artifact_rel_path=rel1, sha256_hex=sha1,
            )
            i2 = DirectPrintJobItem.objects.create(
                job=job, envelope=e2, sequence=2, site_key="center:801", center_name="مركز استئناف",
                envelope_code=e2.envelope_code, envelope_number=2, sheets=1,
                status=DirectPrintJobItem.Status.PROCESSING,
            )

            # 1. Pause cleanly stops job, resets stale PROCESSING -> PENDING, marks can_resume=True
            r_pause = client.post(f"/api/exams/print-jobs/{job.id}/pause/")
            self.assertEqual(r_pause.status_code, 200)
            self.assertEqual(r_pause.data["job"]["status"], DirectPrintJob.Status.PAUSED_CHECKPOINT)
            self.assertTrue(r_pause.data["job"]["can_resume"])
            i1.refresh_from_db()
            i2.refresh_from_db()
            self.assertEqual(i1.status, DirectPrintJobItem.Status.PDF_READY)
            self.assertEqual(i2.status, DirectPrintJobItem.Status.PENDING)

            # 2. Cancel also stays resumable when remaining envelopes exist
            r_cancel = client.post(f"/api/exams/print-jobs/{job.id}/cancel/")
            self.assertEqual(r_cancel.status_code, 200)
            self.assertEqual(r_cancel.data["job"]["status"], DirectPrintJob.Status.CANCELLED)
            self.assertTrue(r_cancel.data["job"]["can_resume"])

            # 3. Resume from CANCELLED re-enqueues without touching completed item i1
            with patch("exams.apis.DirectPrintJobMVS.enqueue_direct_print_job") as mock_enq:
                r_res = client.post(f"/api/exams/print-jobs/{job.id}/resume/")
                self.assertEqual(r_res.status_code, 200)
                self.assertEqual(r_res.data["job"]["status"], DirectPrintJob.Status.QUEUED)
                mock_enq.assert_called_once_with(job.id)
            i1.refresh_from_db()
            self.assertEqual(i1.status, DirectPrintJobItem.Status.PDF_READY)
            transaction.set_rollback(True)

        if created_ref:
            import shutil
            shutil.rmtree(Path(settings.MEDIA_ROOT) / "direct_print_jobs" / created_ref, ignore_errors=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
