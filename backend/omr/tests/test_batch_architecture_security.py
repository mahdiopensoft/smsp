"""
test_batch_architecture_security.py — Verification Suite for Hardened Modular OMR Batch Pipeline
================================================================================================
Tests:
  1. Atomic Batch Lifecycle (PENDING -> PROCESSING -> COMPLETED / PARTIALLY_COMPLETED / FAILED)
     including guaranteed `finally` finalization on unexpected crash.
  2. ZIP Bomb & Archive Security (excessive ratio, uncompressed ceiling, file count,
     path traversal, nested archive).
  3. Explicit rejection of unsupported upload file types.
  4. Corrupted image detection (CORRUPTED_IMAGE) & strict separation of
     `needs_review` (human review only) vs `processing_failed` + `processing_error`.
  5. Structured exception taxonomy (GPU_ERROR, TEMPLATE_NOT_FOUND, INVALID_EXAM,
     LOCKED_IN_CONTROL, OMR_ENGINE_FAILURE, UNEXPECTED_BUG).
  6. Unified page numbering (`page_number == sheet_sequence_number` contiguous after
     blank duplex skip, matching `total_papers`, while preserving `source_page_number`).
"""

import io
import os
import sys
import zipfile
from types import SimpleNamespace

import cv2
import numpy as np

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
import django

try:
    django.setup()
except Exception:
    pass

from omr.services.batch import (
    ArchivePolicy,
    ProcessingErrorCode,
    classify_processing_exception,
    extract_uploads_with_report,
    normalize_sheet_summary,
    process_batch_uploads,
)


class _FakeUpload:
    def __init__(self, name: str, data: bytes):
        self.name = name
        self._data = data

    def read(self) -> bytes:
        return self._data


class _InMemoryBatchRepository:
    """Tracks every lifecycle state transition in memory without touching production DB."""

    def __init__(self):
        self.transitions = []
        self.record = None
        self.audit_logged = False

    def create_pending_batch(self, *, name, exam_obj, uploaded_by=None):
        self.record = SimpleNamespace(
            id=999,
            name=name,
            exam=exam_obj,
            status="pending",
            total_papers=0,
            processed_papers=0,
            failed_papers=0,
            notes="",
        )
        self.transitions.append("pending")
        return self.record

    def mark_processing(self, batch_record, *, total_papers):
        batch_record.status = "processing"
        batch_record.total_papers = total_papers
        self.transitions.append("processing")

    def finalize_batch(self, batch_record, *, status, total_papers, processed_papers, failed_papers, notes=""):
        batch_record.status = status
        batch_record.total_papers = total_papers
        batch_record.processed_papers = processed_papers
        batch_record.failed_papers = failed_papers
        batch_record.notes = notes
        self.transitions.append(status)

    def record_audit_log(self, **kwargs):
        self.audit_logged = True


def _make_jpg(blank: bool = False) -> bytes:
    img = np.full((220, 220, 3), 255, dtype=np.uint8)
    if not blank:
        cv2.circle(img, (110, 110), 45, (15, 15, 15), -1)
        cv2.rectangle(img, (15, 15), (40, 40), (0, 0, 0), -1)
    ok, buf = cv2.imencode(".jpg", img)
    assert ok
    return buf.tobytes()


def test_1_zip_bomb_and_archive_security():
    # A) High compression ratio bomb (>100x on >1MB entry)
    zbuf_ratio = io.BytesIO()
    with zipfile.ZipFile(zbuf_ratio, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("bomb.jpg", b"\x00" * (2 * 1024 * 1024))
    out_ratio = extract_uploads_with_report([_FakeUpload("bomb.zip", zbuf_ratio.getvalue())])
    assert len(out_ratio.images) == 0
    assert out_ratio.rejected_files[0].code == "ZIP_BOMB_RATIO"

    # B) Path traversal attack
    zbuf_trav = io.BytesIO()
    with zipfile.ZipFile(zbuf_trav, "w") as zf:
        zf.writestr("../../etc/passwd.jpg", _make_jpg())
    out_trav = extract_uploads_with_report([_FakeUpload("trav.zip", zbuf_trav.getvalue())])
    assert len(out_trav.images) == 0
    assert out_trav.rejected_files[0].code == "ZIP_PATH_TRAVERSAL"

    # C) Nested ZIP rejection
    zbuf_nested = io.BytesIO()
    with zipfile.ZipFile(zbuf_nested, "w") as zf:
        zf.writestr("inner.zip", b"PK\x03\x04dummy")
    out_nested = extract_uploads_with_report([_FakeUpload("nested.zip", zbuf_nested.getvalue())])
    assert len(out_nested.images) == 0
    assert out_nested.rejected_files[0].code == "ZIP_NESTED_ARCHIVE"

    # D) Too many files policy
    zbuf_many = io.BytesIO()
    jpg = _make_jpg()
    with zipfile.ZipFile(zbuf_many, "w") as zf:
        for i in range(5):
            zf.writestr(f"s_{i}.jpg", jpg)
    out_many = extract_uploads_with_report(
        [_FakeUpload("many.zip", zbuf_many.getvalue())],
        archive_policy=ArchivePolicy(max_file_count=3),
    )
    assert len(out_many.images) == 0
    assert out_many.rejected_files[0].code == "ZIP_TOO_MANY_FILES"
    print("  [PASS] Test 1 — ZIP bomb, path traversal, nested archive, and file-count guardrails")


def test_2_explicit_unsupported_file_rejection():
    out = extract_uploads_with_report([
        _FakeUpload("malware.exe", b"MZ\x90\x00"),
        _FakeUpload("notes.txt", b"hello"),
        _FakeUpload("valid.jpg", _make_jpg()),
    ])
    assert len(out.images) == 1
    assert len(out.rejected_files) == 2
    assert all(r.code == "UNSUPPORTED_FILE_TYPE" for r in out.rejected_files)
    print("  [PASS] Test 2 — Unsupported file types explicitly rejected with structured codes")


def test_3_error_classification_and_needs_review_separation():
    assert classify_processing_exception(PermissionError("locked"))[0] == ProcessingErrorCode.LOCKED_IN_CONTROL
    assert classify_processing_exception(RuntimeError("CUDA out of memory"))[0] == ProcessingErrorCode.GPU_ERROR
    assert classify_processing_exception(ValueError("Template not found"))[0] == ProcessingErrorCode.TEMPLATE_NOT_FOUND
    assert classify_processing_exception(ValueError("Invalid exam version"))[0] == ProcessingErrorCode.INVALID_EXAM
    assert classify_processing_exception(RuntimeError("fiducial alignment failed"))[0] == ProcessingErrorCode.OMR_ENGINE_FAILURE
    assert classify_processing_exception(KeyError("oops"))[0] == ProcessingErrorCode.UNEXPECTED_BUG

    # Error message alone MUST NOT set needs_review=True when status is FAILED or COMPLETED
    failed_summary = normalize_sheet_summary(
        {"status": "failed", "error_message": "engine crash"},
        "bad.jpg",
        1,
    )
    assert failed_summary["needs_review"] is False
    assert failed_summary["processing_failed"] is True
    assert failed_summary["processing_error"]["code"] == ProcessingErrorCode.OMR_ENGINE_FAILURE.value

    review_summary = normalize_sheet_summary(
        {"status": "needs_review", "ai_corrections": 2, "confidence": 0.72},
        "ambig.jpg",
        2,
    )
    assert review_summary["needs_review"] is True
    assert review_summary["processing_failed"] is False
    assert review_summary["processing_error"] is None
    assert "AMBIGUOUS" in review_summary["review_reasons"]
    assert "LOW_CONFIDENCE" in review_summary["review_reasons"]
    print("  [PASS] Test 3 — Error taxonomy & strict needs_review vs processing_failed separation")


def test_4_unified_page_numbering_and_corrupted_image():
    repo = _InMemoryBatchRepository()
    real_jpg = _make_jpg(blank=False)
    blank_jpg = _make_jpg(blank=True)

    def _mock_grade(tmp_path, **kwargs):
        return {
            "submission_id": 100 + kwargs["page_number"],
            "status": "completed",
            "score": 45.0,
            "max_score": 50.0,
            "score_percent": 90.0,
            "confidence": 0.99,
        }

    # Source pages: [1: real, 2: blank (skipped), 3: real, 4: corrupted]
    res = process_batch_uploads(
        uploaded_files=[
            _FakeUpload("p1.jpg", real_jpg),
            _FakeUpload("p2_blank.jpg", blank_jpg),
            _FakeUpload("p3.jpg", real_jpg),
            _FakeUpload("p4_corrupt.jpg", b"not-a-valid-jpeg"),
        ],
        exam_obj=SimpleNamespace(id=1),
        repository=repo,
        grade_fn=_mock_grade,
    )

    assert repo.transitions == ["pending", "processing", "partially_completed"]
    assert res["source_total_pages"] == 4
    assert res["skipped_blank_pages"] == 1
    assert res["total_papers"] == 3  # effective_total matches contiguous page numbers 1, 2, 3
    assert [s["page_number"] for s in res["sheets"]] == [1, 2, 3]
    assert [s["source_page_number"] for s in res["sheets"]] == [1, 3, 4]
    assert res["sheets"][2]["processing_failed"] is True
    assert res["sheets"][2]["needs_review"] is False
    assert res["sheets"][2]["error_code"] == "CORRUPTED_IMAGE"
    print("  [PASS] Test 4 — Unified page_number semantics, blank skip, and CORRUPTED_IMAGE handling")


def test_5_atomic_lifecycle_on_fatal_crash():
    repo = _InMemoryBatchRepository()

    def _fatal_boom(*args, **kwargs):
        raise KeyboardInterrupt("Simulated sudden worker interruption")

    crashed = False
    try:
        process_batch_uploads(
            uploaded_files=[_FakeUpload("p1.jpg", _make_jpg())],
            exam_obj=SimpleNamespace(id=1),
            repository=repo,
            grade_fn=_fatal_boom,
        )
    except KeyboardInterrupt:
        crashed = True

    assert crashed is True
    assert repo.transitions == ["pending", "processing", "failed"]
    assert repo.record.status == "failed"
    assert "KeyboardInterrupt" in repo.record.notes
    print("  [PASS] Test 5 — Atomic batch lifecycle: crashed batch guaranteed to finalize as FAILED")


if __name__ == "__main__":
    print("=" * 72)
    print("  🛡️  Running Hardened Modular OMR Batch Architecture & Security Suite")
    print("=" * 72)
    test_1_zip_bomb_and_archive_security()
    test_2_explicit_unsupported_file_rejection()
    test_3_error_classification_and_needs_review_separation()
    test_4_unified_page_numbering_and_corrupted_image()
    test_5_atomic_lifecycle_on_fatal_crash()
    print("=" * 72)
    print("  ✅ ALL ARCHITECTURE & SECURITY TESTS PASSED!")
    print("=" * 72)
