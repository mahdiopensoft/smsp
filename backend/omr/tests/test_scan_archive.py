"""Standalone end-to-end verification test for Batch 2B scan-only archive pipeline."""

import io
import os
import sys
import tempfile
import zipfile
from pathlib import Path

import cv2
import django
import fitz
import numpy as np
import qrcode
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import transaction

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from exams.models.Exam import Exam
from exams.models.ExamPrintEnvelope import ExamPrintEnvelope
from exams.models.StudentExamRegistration import StudentExamRegistration
from omr.models.OMRQuarantineItem import OMRQuarantineItem
from omr.services.archive_export_service import (
    build_archive_tree,
    build_archive_zip_bytes,
    resolve_quarantine_item,
)
from omr.services.scan_archive_service import close_envelope_scanning, ingest_scan_batch


def _png_bytes(img_gray: np.ndarray) -> bytes:
    ok, buf = cv2.imencode(".png", img_gray)
    assert ok
    return buf.tobytes()


def _make_pdf(pages_png: list[bytes]) -> bytes:
    doc = fitz.open()
    for p_bytes in pages_png:
        pix = fitz.Pixmap(p_bytes)
        page = doc.new_page(width=pix.width, height=pix.height)
        page.insert_image(page.rect, stream=p_bytes)
    out = doc.tobytes()
    doc.close()
    return out


def run():
    exam = Exam.objects.get(id=11)
    fresh = (
        StudentExamRegistration.objects.filter(
            examVersion__exam=exam,
            is_deleted=False,
            envelope__isnull=False,
        )
        .exclude(submission__isnull=False)
        .select_related("envelope")
        .first()
    )
    assert fresh is not None, "Expected at least one fresh registration on exam 11"
    env = fresh.envelope

    # Build 4 synthetic pages: valid QR, duplex blank, unreadable noisy page, duplicate QR
    qr_img = qrcode.make(f"9P.1N{fresh.seatNumber}").convert("RGB")
    q_buf = io.BytesIO()
    qr_img.save(q_buf, format="PNG")
    valid_qr_png = q_buf.getvalue()

    blank_png = _png_bytes(np.full((700, 500), 252, dtype=np.uint8))

    noise = np.full((700, 500), 250, dtype=np.uint8)
    cv2.putText(noise, "NO QR HERE", (90, 350), cv2.FONT_HERSHEY_SIMPLEX, 1.4, 20, 4)
    unreadable_png = _png_bytes(noise)

    pdf_bytes = _make_pdf([valid_qr_png, blank_png, unreadable_png, valid_qr_png])

    with tempfile.TemporaryDirectory() as td:
        old_dir = os.environ.get("OMR_ARCHIVE_DIR")
        os.environ["OMR_ARCHIVE_DIR"] = td
        try:
            with transaction.atomic():
                # 1. Mark envelope received for testing
                env.status = ExamPrintEnvelope.Status.RECEIVED_FOR_GRADING
                env.received_sheets_count = int(env.students_count or 1)
                env.save(update_fields=["status", "received_sheets_count"])

                # 2. Ingest mixed 4-page PDF in by_envelope mode
                up = SimpleUploadedFile("scanner_batch_01.pdf", pdf_bytes, content_type="application/pdf")
                code, res = ingest_scan_batch(
                    exam=exam,
                    uploaded_files=[up],
                    intake_mode="by_envelope",
                    envelope=env,
                    dpi=150,
                    source_label="test_scan_archive",
                )
                assert code == 200, f"Expected 200, got {code}: {res}"
                assert res["total_extracted"] == 4, res
                assert res["archived_count"] == 1, res
                assert res["quarantined_count"] == 3, res
                assert res["blank_count"] == 1, res
                assert res["reason_counts"].get("unreadable_qr") == 1, res
                assert res["reason_counts"].get("duplicate_seat") == 1 or res["reason_counts"].get("duplicate_file") == 1, res

                # 3. Verify tree counts
                tree = build_archive_tree(exam)
                assert tree["summary"]["total_archived_sheets"] >= 1, tree
                assert tree["summary"]["total_quarantine_pending"] == 3, tree

                # 4. Verify ZIP export contains manifest + raw sheet
                zname, zbytes = build_archive_zip_bytes(exam, envelope=env)
                assert zname.endswith(".zip")
                with zipfile.ZipFile(io.BytesIO(zbytes), "r") as zf:
                    names = zf.namelist()
                    assert any(n.endswith("manifest.json") for n in names), names
                    assert any("/raw/" in n for n in names), names

                # 5. Verify discard requires reason
                q_blank = OMRQuarantineItem.objects.filter(exam=exam, reason="blank_page", status="pending").first()
                assert q_blank is not None
                dc_fail, _ = resolve_quarantine_item(q_blank, "discard", notes="")
                assert dc_fail == 400
                dc_ok, _ = resolve_quarantine_item(q_blank, "discard", notes="وجه خلفي فارغ مؤكد")
                assert dc_ok == 200

                # 6. Verify manual close requires reason when pending/short
                cl_fail, _ = close_envelope_scanning(env, notes="")
                assert cl_fail == 400
                cl_ok, cl_res = close_envelope_scanning(env, notes="إغلاق اختباري موثق")
                assert cl_ok == 200 and cl_res["envelope_status"] == ExamPrintEnvelope.Status.SCANNED

                transaction.set_rollback(True)
        finally:
            if old_dir is None:
                os.environ.pop("OMR_ARCHIVE_DIR", None)
            else:
                os.environ["OMR_ARCHIVE_DIR"] = old_dir

    print("BATCH_2B_TEST_PASS: pdf_extract + qr_route + blank + duplicate + unreadable + tree + zip + quarantine_resolve + manual_close")


if __name__ == "__main__":
    run()
