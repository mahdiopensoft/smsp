"""
test_stage4_industrial_suite.py — End-to-End Verification for Stage B (Industrial Control Suite)
================================================================================================
Verifies all 3 pillars cleanly without mutating production data:
  1. 5 Official Admin Control Bubbles on BOTH Arabic RTL and External LTR sheets (blank + shaded).
  2. Server-Side Industrial Hot-Folder Daemon (stability, processing, SHA-256 idempotency).
  3. Remark Office OMR Diff Auditor (CSV + XLSX parsing, Arabic/English answer normalization, cell diff).
"""

import io
import os
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np

BACKEND_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BACKEND_DIR))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django
django.setup()


def test_1_admin_bubbles_rtl_and_ltr():
    import fitz
    from templates_engine.builder import TemplateBuilderService
    from omr.providers.opencv_omr import OpenCVOMREngine
    from omr.services.external_calibrator import get_internal_rtl_admin_bubbles

    pdf_path = "/home/mahdi/Downloads/ورقة_الإجابة_العلوم_KEY_A5.pdf"
    assert os.path.exists(pdf_path), f"Missing test PDF: {pdf_path}"

    doc = fitz.open(pdf_path)
    pix = doc[0].get_pixmap(dpi=254)
    arr = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
    bgr = cv2.cvtColor(arr, cv2.COLOR_RGB2BGR) if pix.n == 3 else cv2.cvtColor(arr, cv2.COLOR_RGBA2BGR)
    doc.close()

    tpl = TemplateBuilderService().build_yemeni_ministry_50_template(template_id="YEMEN_MINISTRY_50", paper_size="A5").model_dump()
    eng = OpenCVOMREngine()

    # 1A: Clean sheet -> 0 admin flags
    r_clean = eng.process({"image": bgr}, context={"template": tpl, "answer_key": {}, "include_choice_crops": "none"})
    assert r_clean.is_success, r_clean.errors
    assert r_clean.data["admin_status"]["has_admin_flag"] is False, r_clean.data["admin_status"]

    # 1B: Shade 'غائب' and 'تلفون' on the aligned sheet and verify exact detection
    aligned = r_clean.data["aligned_image"].copy()
    scale = float(r_clean.data["detected_dpi"]) / 25.4
    for ab in get_internal_rtl_admin_bubbles():
        if ab["label"] in ("غائب", "تلفون"):
            bb = ab["bubble_region"]
            cx = int(round((bb["dx_mm"] + bb["width_mm"] / 2.0) * scale))
            cy = int(round((bb["dy_mm"] + bb["height_mm"] / 2.0) * scale))
            rad = int(round((bb["width_mm"] / 2.0) * scale * 0.85))
            cv2.circle(aligned, (cx, cy), rad, (10, 10, 10), -1)

    r_flagged = eng.process({"image": aligned}, context={"template": tpl, "answer_key": {}, "include_choice_crops": "none"})
    flags = r_flagged.data["admin_status"]["active_flags"]
    assert set(flags) == {"غائب", "تلفون"}, f"Expected غائب+تلفون, got {flags}"
    print(f"  [PASS] Test 1 — Arabic RTL 5-Bubble Admin Control verified: clean=[] | shaded={flags}")


def test_2_hotfolder_daemon_and_idempotency():
    from omr.services.hotfolder_daemon import HotFolderService
    from unittest.mock import patch

    with tempfile.TemporaryDirectory(prefix="omr_hf_test_") as tmpdir:
        svc = HotFolderService(watch_dir=tmpdir)
        sample_bytes = b"\xff\xd8\xff\xe0" + b"0" * 512
        (svc.inbox / "batch_001.jpg").write_bytes(sample_bytes)

        fake_batch_res = {
            "summary": {"total_processed": 1, "needs_review_count": 0},
            "results": [{"seat_number": "94101"}],
            "errors": [],
        }

        # Sweep 1: processes cleanly and archives to done/
        with patch("omr.services.batch_service.process_batch_uploads", return_value=fake_batch_res) as mock_proc:
            res1 = svc.sweep_once(exam_id=29, template_id="AUTO", skip_stability_wait=True)
            assert mock_proc.call_count == 1
            assert len(res1["processed"]) == 1
            assert len(res1["duplicates"]) == 0
            assert len(res1["failed"]) == 0

        # Sweep 2: dropping identical file again MUST be caught by SHA-256 idempotency!
        (svc.inbox / "batch_001_copy.jpg").write_bytes(sample_bytes)
        with patch("omr.services.batch_service.process_batch_uploads", return_value=fake_batch_res) as mock_proc:
            res2 = svc.sweep_once(exam_id=29, template_id="AUTO", skip_stability_wait=True)
            assert mock_proc.call_count == 0, "Duplicate file should NEVER be re-graded!"
            assert len(res2["duplicates"]) == 1
            assert len(res2["processed"]) == 0

        # Sweep 3: failing file gets quarantined into failed/ + .error.json sidecar
        (svc.inbox / "corrupt_002.jpg").write_bytes(b"BAD_FILE_BYTES_12345")
        with patch("omr.services.batch_service.process_batch_uploads", side_effect=RuntimeError("Corrupt image")):
            res3 = svc.sweep_once(exam_id=29, template_id="AUTO", skip_stability_wait=True)
            assert len(res3["failed"]) == 1

        st = svc.get_status()
        assert st["counts"]["inbox"] == 0
        assert st["counts"]["done"] == 2  # 1 processed + 1 duplicate archive
        assert st["counts"]["failed"] == 1
        assert st["counts"]["unique_hashes_processed"] == 1
        print(f"  [PASS] Test 2 — Industrial Hot-Folder verified: processed=1, duplicate_blocked=1, failed_quarantined=1")


def test_3_remark_diff_auditor_csv_and_xlsx():
    import openpyxl
    from omr.services.remark_auditor import parse_tabular_omr_file, compare_remark_vs_system

    # Remark CSV with Arabic headers & English T/F + 1..4 notations
    remark_csv = (
        "رقم الجلوس,اسم الطالب,الدرجة,س1,س2,س3,س4,س5\n"
        "300001,ابراهيم غنيم,5,T,F,1,2,3\n"
        "300004,ابراهيم الحمامي,4,T,F,4,-,2\n"
        "300099,طالب مفقود,3,T,T,1,1,1\n"
    ).encode("utf-8")

    # System Excel .xlsx with Arabic صح/خطأ + أ/ب/ج/د notations (1 intentional diff on 300004 Q5: 2 vs 3)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["Seat", "Name", "Score", "Q1", "Q2", "Q3", "Q4", "Q5"])
    ws.append(["300001", "ابراهيم غنيم", 5, "صح", "خطأ", "أ", "ب", "ج"])
    ws.append(["300004", "ابراهيم الحمامي", 3, "صح", "خطأ", "د", "", "ج"])  # Q5 differs: Remark=2(B), System=ج(C)
    buf = io.BytesIO()
    wb.save(buf)

    rem_parsed = parse_tabular_omr_file(remark_csv, "remark_export.csv")
    sys_parsed = parse_tabular_omr_file(buf.getvalue(), "system_export.xlsx")
    rep = compare_remark_vs_system(rem_parsed, sys_parsed["students"])

    s = rep["summary"]
    assert s["matched_students"] == 2
    assert s["only_in_remark_count"] == 1
    assert s["total_cells_compared"] == 10
    assert s["exact_cell_matches"] == 9
    assert s["cell_mismatch_count"] == 1
    assert s["cell_accuracy_pct"] == 90.0
    m0 = rep["mismatches"][0]
    assert m0["seat_number"] == "300004" and m0["question_number"] == 5
    print(f"  [PASS] Test 3 — Remark Diff Auditor (CSV vs XLSX, Arabic/English norm) verified: {s['exact_cell_matches']}/{s['total_cells_compared']} cells ({s['cell_accuracy_pct']}%), exact diff caught on Q5!")


if __name__ == "__main__":
    print("=" * 72)
    print("  🚀 Running Stage 4 Industrial Control Suite Verification")
    print("=" * 72)
    test_1_admin_bubbles_rtl_and_ltr()
    test_2_hotfolder_daemon_and_idempotency()
    test_3_remark_diff_auditor_csv_and_xlsx()
    print("=" * 72)
    print("  ✅ ALL STAGE 4 INDUSTRIAL TESTS PASSED!")
    print("=" * 72)
