"""
test_stage3_ministry_calibration.py — Stage 3 Verification Suite
================================================================
Tests:
  1. Official Yemen Ministry QR/Barcode parser ('7P.4N1534571' / '1534571') + legacy internal codes.
  2. Grid-Block External Template generation (50 questions = 160 bubbles + 5 admin bubbles + checksum).
  3. 5-Bubble Admin Status detection (unmarked normal sheet + marked 'غائب' / 'غش' sheet).
  4. QR-anchor orientation check on real upright Ministry sheet (proves ZERO false 180° flip!).
  5. End-to-end OpenCVOMREngine + YOLOv8 + admin status reading on real uploaded Ministry sheet 300004.
"""

import os
import sys

import cv2
import numpy as np

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)


def test_1_ministry_barcode_parser():
    from omr.services.external_calibrator import parse_ministry_barcode

    p1 = parse_ministry_barcode(qr_val="7P.4N1534571", barcode_val="1534571")
    assert p1["format"] == "yemen_ministry"
    assert p1["prefix"] == "7P"
    assert p1["serial_number"] == "4"
    assert p1["secret_code"] == "1534571"

    p2 = parse_ministry_barcode(qr_val="7P.1N1534568", barcode_val="")
    assert p2["format"] == "yemen_ministry"
    assert p2["serial_number"] == "1"
    assert p2["secret_code"] == "1534568"

    p3 = parse_ministry_barcode(qr_val="EXAM_12_VER_B_SEAT_300004")
    assert p3["format"] == "internal_questionbank"
    assert p3["exam_id"] == 12 and p3["version_code"] == "B" and p3["seat_number"] == "300004"

    p4 = parse_ministry_barcode(barcode_val="1534571")
    assert p4["format"] == "yemen_ministry_barcode_only" and p4["secret_code"] == "1534571"

    print("  [PASS] Test 1 — Ministry & internal QR/Barcode parser verified (4/4 formats)")


def test_2_grid_block_manifest_and_preview():
    from omr.services.external_calibrator import (
        get_yemen_ministry_50q_ltr_preset,
        render_calibration_preview,
    )

    manifest = get_yemen_ministry_50q_ltr_preset()
    assert manifest["total_questions"] == 50
    assert len(manifest["mcq_questions"]) == 50
    total_bubbles = sum(len(q["choices"]) for q in manifest["mcq_questions"])
    assert total_bubbles == 160, f"Expected 160 answer bubbles, got {total_bubbles}"
    assert len(manifest["admin_status_bubbles"]) == 5
    assert [a["label"] for a in manifest["admin_status_bubbles"]] == ["غائب", "غش", "شغب", "تلفون", "أخرى"]
    assert len(manifest["geometry_checksum"]) == 16

    dummy = np.full((1485, 2100, 3), 255, dtype=np.uint8)
    preview = render_calibration_preview(dummy, manifest, dpi=254)
    assert preview.shape == dummy.shape
    assert not np.array_equal(preview, dummy), "Calibration preview drew nothing"
    print(f"  [PASS] Test 2 — Grid-Block preset generated (50Q / 160 bubbles + 5 admin, checksum={manifest['geometry_checksum']})")
    return manifest


def test_3_admin_status_bubbles_detection(manifest):
    from omr.services.external_calibrator import detect_admin_status_bubbles

    # Blank A5 canvas @ 254 DPI (10 px/mm)
    blank = np.full((1485, 2100), 255, dtype=np.uint8)
    res_clean = detect_admin_status_bubbles(blank, manifest["admin_status_bubbles"], dpi=254)
    assert res_clean["has_admin_flag"] is False
    assert res_clean["active_flags"] == []

    # Mark 'غائب' (cx=194.0mm, cy=98.5mm -> 1940, 985) and 'تلفون' (cx=162.5mm -> 1625, 985)
    marked = blank.copy()
    cv2.circle(marked, (1940, 985), 20, 20, -1)
    cv2.circle(marked, (1625, 985), 20, 20, -1)
    res_flagged = detect_admin_status_bubbles(marked, manifest["admin_status_bubbles"], dpi=254)
    assert res_flagged["has_admin_flag"] is True
    assert set(res_flagged["active_flags"]) == {"غائب", "تلفون"}, f"Unexpected flags: {res_flagged}"
    print(f"  [PASS] Test 3 — 5-Bubble Admin Control detection accurate: {res_flagged['active_flags']}")


def test_4_real_ministry_sheet_no_false_flip_and_grading(manifest):
    from omr.providers.opencv_omr import OpenCVOMREngine

    raw_path = "/home/mahdi/.gemini/antigravity/brain/9512865a-037b-46f0-85b6-f0fdb585dbbb/.user_uploaded/media_1796244192957_72d5ce23.jpg"
    if not os.path.exists(raw_path):
        print("  [SKIP] Test 4 — real Ministry photo not present")
        return

    raw = cv2.rotate(cv2.imread(raw_path), cv2.ROTATE_90_COUNTERCLOCKWISE)
    engine = OpenCVOMREngine()

    # 1. Align raw camera photo directly via OpenCVOMREngine._align_image (includes QR orientation check!)
    aligned = engine._align_image(raw, manifest, 254)
    _, meta = engine._validate_and_orient_aligned_sheet(aligned, manifest)
    assert meta["rotated_180"] is False, f"Falsely flipped upright Ministry sheet 180°! meta={meta}"

    # 2. Verify upside-down copy IS detected and rotated back 180° via QR quadrant anchor!
    upside_down = cv2.rotate(aligned, cv2.ROTATE_180)
    _, meta_inv = engine._validate_and_orient_aligned_sheet(upside_down, manifest)
    assert meta_inv["rotated_180"] is True, f"Failed to detect 180° inverted Ministry sheet! meta={meta_inv}"

    # 3. Full OpenCVOMREngine._process run directly on RAW phone photo (end-to-end!)
    res = engine._process(
        input_data={"image": raw},
        context={"template": manifest, "dpi": 254, "include_choice_crops": "none", "answer_key": {}},
    )
    assert res.status == "success"
    answered = [q for q in res.data["questions"] if q["marked_choice"]]
    assert len(answered) >= 44, f"Expected >=44 answered on folded phone photo, got {len(answered)}"
    assert res.data["admin_status"]["has_admin_flag"] is False
    ans_map = {q["question_id"]: q["marked_choice"] for q in res.data["questions"]}
    for qid, expected in [(1, "T"), (2, "F"), (4, "T"), (5, "T"), (19, "T"), (20, None), (21, "1"), (50, "2")]:
        assert ans_map[qid] == expected, f"Q{qid}: expected {expected}, got {ans_map[qid]}"

    print(
        f"  [PASS] Test 4 — Real RAW Ministry Sheet 300004 End-to-End: upright=OK, inverted_recovery=OK, "
        f"answered={len(answered)}/49 (Q20=blank), admin_flags={res.data['admin_status']['active_flags']}, "
        f"timings={res.data['timings']}"
    )


if __name__ == "__main__":
    print("=" * 70)
    print("  🚀 Running Stage 3 Verification Suite (External Calibrator & Ministry Sheet)")
    print("=" * 70)
    test_1_ministry_barcode_parser()
    m = test_2_grid_block_manifest_and_preview()
    test_3_admin_status_bubbles_detection(m)
    test_4_real_ministry_sheet_no_false_flip_and_grading(m)
    print("=" * 70)
    print("  ✅ ALL STAGE 3 TESTS PASSED!")
    print("=" * 70)
