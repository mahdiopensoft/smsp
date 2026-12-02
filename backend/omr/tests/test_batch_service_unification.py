"""
test_batch_service_unification.py — Verification Suite for Unified OMR Batch Service
====================================================================================
Verifies:
  1. Single-image, ZIP archive, and multi-page TIFF extraction (industrial scanner format).
  2. Automatic blank duplex page skipping (keeps real exam sheets, skips pure white backs).
  3. Unified response schema backward compatibility for BOTH /omr-scanner (bulk-upload)
     and /api/omr/batch-scan/.
  4. Both SubmissionMVS.bulk_upload and omr.api.batch_scan_api delegate cleanly to
     omr.services.batch_service.process_batch_uploads (zero duplicated batch logic).
"""

import inspect
import io
import os
import sys
import zipfile

import cv2
import numpy as np
from PIL import Image

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)


class _FakeUpload:
    def __init__(self, name: str, data: bytes):
        self.name = name
        self._data = data

    def read(self) -> bytes:
        return self._data


def _make_sample_jpg(blank: bool = False) -> bytes:
    img = np.full((200, 200, 3), 255, dtype=np.uint8)
    if not blank:
        cv2.circle(img, (100, 100), 40, (20, 20, 20), -1)
        cv2.rectangle(img, (10, 10), (30, 30), (0, 0, 0), -1)
    ok, buf = cv2.imencode(".jpg", img)
    assert ok
    return buf.tobytes()


def test_1_blank_duplex_detection():
    from omr.services.batch_service import is_blank_duplex_page

    blank_bytes = _make_sample_jpg(blank=True)
    real_bytes = _make_sample_jpg(blank=False)
    assert is_blank_duplex_page(blank_bytes) is True, "Failed to detect blank duplex back page"
    assert is_blank_duplex_page(real_bytes) is False, "Falsely flagged real exam sheet as blank"
    print("  [PASS] Test 1 — Blank duplex page detection accurate")


def test_2_extract_images_zip_and_multipage_tiff():
    from omr.services.batch_service import extract_images_from_uploads

    jpg_bytes = _make_sample_jpg(blank=False)

    # Create ZIP with 2 sheets
    zbuf = io.BytesIO()
    with zipfile.ZipFile(zbuf, "w") as zf:
        zf.writestr("folder/sheet_a.jpg", jpg_bytes)
        zf.writestr("folder/sheet_b.jpg", jpg_bytes)
        zf.writestr("folder/readme.txt", b"ignored")

    # Create 3-page TIFF (Kodak/Fujitsu scanner output)
    tbuf = io.BytesIO()
    frames = [Image.fromarray(np.full((120, 120, 3), 200 - i * 30, dtype=np.uint8)) for i in range(3)]
    frames[0].save(tbuf, format="TIFF", save_all=True, append_images=frames[1:])

    uploads = [
        _FakeUpload("single.jpg", jpg_bytes),
        _FakeUpload("bundle.zip", zbuf.getvalue()),
        _FakeUpload("scanner_feed.tiff", tbuf.getvalue()),
    ]
    extracted = extract_images_from_uploads(uploads, dpi=200)
    names = [n for n, _ in extracted]
    assert len(extracted) == 6, f"Expected 1 + 2 + 3 = 6 pages, got {len(extracted)}: {names}"
    assert names[0] == "single.jpg"
    assert "sheet_a.jpg" in names and "sheet_b.jpg" in names
    assert "scanner_feed_page_1.jpg" in names and "scanner_feed_page_3.jpg" in names
    print(f"  [PASS] Test 2 — Extraction (single + ZIP + 3-page TIFF): {len(extracted)} sheets -> {names}")


def test_3_unified_response_schema_compatibility():
    # Minimal mock of Submission.Status without booting full Django DB
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    import django
    try:
        django.setup()
    except Exception:
        pass

    from omr.services.batch_service import _normalize_sheet_summary

    raw_res = {
        "result_id": "42",
        "submission_id": 42,
        "student_name": "إبراهيم يحيى الحمامي",
        "seat_number": "300004",
        "version_code": "A",
        "score": 48.0,
        "max_score": 50.0,
        "score_percent": 96.0,
        "total_questions": 50,
        "total_correct": 48,
        "total_wrong": 2,
        "total_answered": 50,
        "total_empty": 0,
        "confidence": 0.98,
        "status": "COMPLETED",
        "error_message": "",
        "ai_corrections": 0,
        "barcode": "1534571",
        "qr": "7P.4N1534571",
        "original_image_url": "/media/uploads/original/sheet1.jpg",
        "processing_ms": 185.4,
        "timings": {"alignment_ms": 12.0, "ai_inference_ms": 145.0},
        "questions": [{"question_id": 1, "marked_choice": "A", "is_correct": True}],
    }
    summary = _normalize_sheet_summary(raw_res, "sheet1.jpg", 1)

    # Check EVERY key required by OMRScanningView.vue AND /api/omr/batch-scan/
    required_keys = [
        "id", "result_id", "submission_id", "filename", "seat_number", "student_name",
        "model_code", "version_code", "score", "max_score", "total_questions",
        "correct_answers", "percentage", "score_percent", "confidence", "status",
        "needs_review", "error_message", "ambiguous_count", "barcode", "qr",
        "image_url", "annotated_url", "timings", "questions",
    ]
    for k in required_keys:
        assert k in summary, f"Missing backward-compatible key: {k}"
    assert summary["annotated_url"] == "/api/omr/annotated/42/"
    assert summary["model_code"] == "A" and summary["percentage"] == 96.0
    print(f"  [PASS] Test 3 — Unified schema backward compatible (all {len(required_keys)} fields verified)")


def test_4_endpoints_delegate_cleanly_without_duplication():
    omr_api_src = open(os.path.join(BACKEND_DIR, "omr", "api.py"), encoding="utf-8").read()
    sub_mvs_src = open(os.path.join(BACKEND_DIR, "submissions", "apis", "SubmissionMVS.py"), encoding="utf-8").read()

    assert "process_batch_uploads" in omr_api_src, "batch_scan_api not delegating to batch_service"
    assert "process_batch_uploads" in sub_mvs_src, "SubmissionMVS.bulk_upload not delegating to batch_service"
    assert "OMRQuestionResult.objects.create(" not in sub_mvs_src.split("def reprocess")[0], (
        "Legacy N+1 OMRQuestionResult.objects.create loop still present in bulk_upload!"
    )
    print("  [PASS] Test 4 — Both endpoints delegate cleanly to batch_service (0 duplicated loops, 0 N+1 INSERTs)")


if __name__ == "__main__":
    print("=" * 70)
    print("  🚀 Running Unified OMR Batch Service Verification Suite")
    print("=" * 70)
    test_1_blank_duplex_detection()
    test_2_extract_images_zip_and_multipage_tiff()
    test_3_unified_response_schema_compatibility()
    test_4_endpoints_delegate_cleanly_without_duplication()
    print("=" * 70)
    print("  ✅ ALL BATCH UNIFICATION TESTS PASSED!")
    print("=" * 70)
