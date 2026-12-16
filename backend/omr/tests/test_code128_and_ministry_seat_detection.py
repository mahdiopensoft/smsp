"""
Regression tests for pure-OpenCV Code-128 fallback, Ministry compact QR/barcode
seat extraction (e.g. '1P.1N100', '1P.AN100', '100'), and Cross-Exam strict isolation.
"""

import os
import sys

import cv2
import numpy as np
from django.test import TestCase

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from omr.api import (
    _CODE128_PATTERNS,
    _decode_code128_band,
    _detect_template_from_sheet,
    _extract_ministry_seat_candidates,
)

_REV_C128 = {v: k for k, v in _CODE128_PATTERNS.items()}


def _render_synthetic_code128(text: str, module_px: int = 3, height: int = 60, rotate_180: bool = False) -> np.ndarray:
    """Render a minimal Code-128B (or C when purely even digits) barcode image for unit tests."""
    if text.isdigit() and len(text) >= 2 and len(text) % 2 == 0:
        syms = [105] + [int(text[i:i + 2]) for i in range(0, len(text), 2)]
    else:
        syms = [104] + [ord(ch) - 32 for ch in text]
    csum = (syms[0] + sum(i * s for i, s in enumerate(syms[1:], start=1))) % 103
    syms.append(csum)

    patterns = [_REV_C128[s] for s in syms] + ["2331112"]
    cols = [255] * (module_px * 10)  # left quiet zone
    for pat in patterns:
        for idx, ch in enumerate(pat):
            val = 0 if (idx % 2 == 0) else 255
            cols.extend([val] * (int(ch) * module_px))
    cols.extend([255] * (module_px * 10))  # right quiet zone
    row = np.array(cols, dtype=np.uint8)[None, :]
    img = np.repeat(row, height, axis=0)
    return cv2.rotate(img, cv2.ROTATE_180) if rotate_180 else img


class Code128AndMinistrySeatTests(TestCase):
    databases = "__all__"

    def test_code128_decode_subsets_and_rotation(self):
        for payload in ("100", "1P.1N100", "1P.PAT09N100", "EXAM_1_VER_PAT09_SEAT_100", "1534571"):
            img = _render_synthetic_code128(payload, module_px=2, height=48)
            self.assertEqual(_decode_code128_band(img), payload)
            flipped = _render_synthetic_code128(payload, module_px=2, height=48, rotate_180=True)
            self.assertEqual(_decode_code128_band(flipped), payload)

    def test_code128_rejects_corrupted_bars(self):
        img = _render_synthetic_code128("100", module_px=3, height=50)
        # Corrupt middle data bars -> Mod-103 / Stop verification must reject
        img[:, img.shape[1] // 2 - 6:img.shape[1] // 2 + 6] = 0
        self.assertEqual(_decode_code128_band(img), "")

    def test_extract_ministry_seat_candidates_priority_and_demo_exclusion(self):
        self.assertEqual(_extract_ministry_seat_candidates("100", "1P.1N100"), ["100"])
        self.assertEqual(_extract_ministry_seat_candidates("1P.1N100"), ["100"])
        self.assertEqual(_extract_ministry_seat_candidates("1P.AN100"), ["100"])
        self.assertEqual(_extract_ministry_seat_candidates("1P.PAT09N100"), ["100"])
        self.assertEqual(_extract_ministry_seat_candidates("EXAM_12_VER_B_SEAT_300004"), ["300004"])
        self.assertEqual(_extract_ministry_seat_candidates("IMP-2-985FA34C|PAT09|100"), ["100"])
        self.assertEqual(
            _extract_ministry_seat_candidates("41848501164148", "YE-MOE-1444-418485-SUB1"),
            [],
        )

    def test_qr_only_ministry_compact_and_cross_exam_guard(self):
        """Ensure a synthetic QR-only sheet ('1P.1N99100') binds cleanly in-exam and fails cross-exam."""
        from academic.models.common.AcademicYear import AcademicYear
        from bank.models.Question import Question
        from exams.models.Exam import Exam
        from exams.models.ExamQuestionOrder import ExamQuestionOrder
        from exams.models.ExamVersion import ExamVersion
        from exams.models.StudentExamRegistration import StudentExamRegistration

        year = AcademicYear.objects.create(hijri_year=1448, gregorian_year=2026)
        ex1 = Exam.objects.create(title="اختبار تجريبي 1", year=year, uniqueCode="TST-EX-1")
        ex2 = Exam.objects.create(title="اختبار تجريبي 2", year=year, uniqueCode="TST-EX-2")
        v1 = ExamVersion.objects.create(exam=ex1, versionCode="PAT09")
        q1 = Question.objects.create(content="سؤال تجريبي؟", questionType="MCQ")
        ExamQuestionOrder.objects.create(examVersion=v1, question=q1, orderIndex=1, assigned_mark=1.0)
        StudentExamRegistration.objects.create(examVersion=v1, seatNumber="99100")

        # Draw white landscape A5 sheet with ONLY QR ('1P.1N99100') encoding compact identity
        qr_raw = cv2.QRCodeEncoder.create().encode("1P.1N99100")
        sheet = np.full((724, 1024, 3), 255, dtype=np.uint8)
        qr_resized = cv2.resize(qr_raw, (160, 160), interpolation=cv2.INTER_NEAREST)
        qr_bgr = cv2.cvtColor(qr_resized, cv2.COLOR_GRAY2BGR)
        sheet[520:680, 820:980] = qr_bgr

        det_ok = _detect_template_from_sheet("synthetic.png", "AUTO", exam_id=ex1.id, preloaded_img=sheet)
        self.assertIsNotNone(det_ok[0])
        self.assertEqual(det_ok[1], "1P.1N99100")
        self.assertEqual(det_ok[2], 1)

        det_cross = _detect_template_from_sheet("synthetic.png", "AUTO", exam_id=ex2.id, preloaded_img=sheet)
        self.assertIsNone(det_cross[0])
        self.assertEqual(det_cross[2], 0)

        # Also verify pure-1D Code-128 top-right seat barcode ('99100') without QR
        sheet_1d = np.full((724, 1024, 3), 255, dtype=np.uint8)
        c128 = _render_synthetic_code128("99100", module_px=2, height=46)
        c128_bgr = cv2.cvtColor(cv2.resize(c128, (320, 48), interpolation=cv2.INTER_NEAREST), cv2.COLOR_GRAY2BGR)
        sheet_1d[24:72, 520:840] = c128_bgr
        det_1d = _detect_template_from_sheet("synthetic_1d.png", "AUTO", exam_id=ex1.id, preloaded_img=sheet_1d)
        self.assertIsNotNone(det_1d[0])
        self.assertEqual(det_1d[1], "99100")
        self.assertEqual(det_1d.barcode, "99100")
