"""
external_calibrator.py — State-Grade External OMR Sheet Calibrator & Ministry Parser
====================================================================================
Enables grading externally printed Ministry exam sheets (identical to Remark's
Form Template concept, backed by 4-corner perspective alignment + AI verification):
  1. Grid-Block Mathematical Calibration -> produces ExamTemplate-compatible JSON.
  2. Official Yemen Ministry QR/Barcode parser (e.g. '7P.4N1534571' / '1534571')
     alongside internal system codes without breaking legacy formats.
  3. 5-Bubble Control Status Reader ('غائب' | 'غش' | 'شغب' | 'تلفون' | 'أخرى').
  4. Visual Calibration Preview Renderer so engineers verify 100% alignment before locking.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np

logger = logging.getLogger("omr.external_calibrator")

MM_TO_INCH = 25.4

DEFAULT_ADMIN_STATUS_LABELS = ("غائب", "غش", "شغب", "تلفون", "أخرى")


def parse_ministry_barcode(qr_val: str = "", barcode_val: str = "") -> Dict[str, Any]:
    """
    Parse official Yemen Ministry QR/Barcode strings alongside internal system formats.
    Examples:
      - Ministry QR:       '7P.4N1534571' -> prefix='7P', serial_number='4', secret_code='1534571'
      - Ministry CODE128:  '1534571'      -> secret_code='1534571'
      - Internal format:   'EXAM_12_VER_A_SEAT_300004' -> exam_id=12, version='A', seat_number='300004'
    """
    qr = (qr_val or "").strip()
    bc = (barcode_val or "").strip()
    parsed: Dict[str, Any] = {
        "format": "unknown",
        "qr_raw": qr,
        "barcode_raw": bc,
        "prefix": "",
        "serial_number": "",
        "secret_code": "",
        "seat_number": "",
        "exam_id": None,
        "version_code": "",
    }

    # 1. Official Ministry QR pattern: e.g., 7P.4N1534571 or <prefix>.<serial>N<secret>
    m_ministry = re.match(r"^([A-Za-z0-9]+)\.(\d+)[A-Za-z](\d{5,})$", qr)
    if m_ministry:
        parsed["format"] = "yemen_ministry"
        parsed["prefix"] = m_ministry.group(1)
        parsed["serial_number"] = m_ministry.group(2)
        parsed["secret_code"] = m_ministry.group(3)
        if not bc:
            parsed["barcode_raw"] = parsed["secret_code"]
        return parsed

    # 2. Internal QuestionBank pattern: EXAM_<id>_VER_<code >_SEAT_<seat>
    combined = f"{qr} {bc}"
    m_internal = re.search(r"EXAM_(\d+)(?:_VER_([A-Za-z0-9]+))?(?:_SEAT_(\d+))?", combined)
    if m_internal:
        parsed["format"] = "internal_questionbank"
        parsed["exam_id"] = int(m_internal.group(1))
        parsed["version_code"] = m_internal.group(2) or ""
        parsed["seat_number"] = m_internal.group(3) or ""
        return parsed

    # 3. Pure numeric Ministry CODE128 barcode fallback (e.g., '1534571')
    if bc.isdigit() and len(bc) >= 5:
        parsed["format"] = "yemen_ministry_barcode_only"
        parsed["secret_code"] = bc
        return parsed

    return parsed


def _make_bubble_zones(cx_mm: float, cy_mm: float, radius_mm: float) -> Tuple[Dict, Dict]:
    d = round(radius_mm * 2.0, 2)
    sd = round(radius_mm * 1.5, 2)
    bubble_region = {
        "dx_mm": round(cx_mm - radius_mm, 2),
        "dy_mm": round(cy_mm - radius_mm, 2),
        "width_mm": d,
        "height_mm": d,
    }
    safe_region = {
        "dx_mm": round(cx_mm - radius_mm * 0.75, 2),
        "dy_mm": round(cy_mm - radius_mm * 0.75, 2),
        "width_mm": sd,
        "height_mm": sd,
    }
    return bubble_region, safe_region


def build_template_from_grid_blocks(
    *,
    name: str,
    paper_size: str = "A5",
    paper_width_mm: float = 210.0,
    paper_height_mm: float = 148.5,
    fiducial_marks: List[Dict[str, float]],
    grid_blocks: List[Dict[str, Any]],
    admin_status_bubbles: Optional[List[Dict[str, Any]]] = None,
    orientation_anchor: Optional[Dict[str, Any]] = None,
    bubble_radius_mm: float = 2.2,
    expected_scan_dpi: int = 254,
) -> Dict[str, Any]:
    """
    Generate a deterministic, ExamTemplate-ready JSON manifest from high-level Grid Blocks.
    Each grid block specifies:
      - start_question (int): first question number in this block
      - rows (int): number of question rows
      - start_y_mm (float), end_y_mm (float): top and bottom row center Y (mm)
      - choice_labels (list[str]): e.g. ['T', 'F'] or ['1', '2', '3', '4']
      - choice_xs_mm (list[float]): center X (mm) of each choice column (or start_x_mm + end_x_mm)
    """
    mcq_questions: List[Dict[str, Any]] = []

    for blk in grid_blocks:
        start_q = int(blk["start_question"])
        rows = int(blk["rows"])
        y0 = float(blk["start_y_mm"])
        y1 = float(blk["end_y_mm"]) if rows > 1 else y0
        r_mm = float(blk.get("bubble_radius_mm", bubble_radius_mm))
        labels = list(blk["choice_labels"])

        if "choice_xs_mm" in blk and blk["choice_xs_mm"]:
            xs = [float(x) for x in blk["choice_xs_mm"]]
        else:
            x0 = float(blk["start_x_mm"])
            x1 = float(blk["end_x_mm"]) if len(labels) > 1 else x0
            xs = [
                x0 + (x1 - x0) * (c / float(max(1, len(labels) - 1)))
                for c in range(len(labels))
            ]

        for r_idx in range(rows):
            cy = y0 + (y1 - y0) * (r_idx / float(max(1, rows - 1))) if rows > 1 else y0
            q_num = start_q + r_idx
            choices = []
            for ch_lbl, cx in zip(labels, xs):
                b_reg, s_reg = _make_bubble_zones(cx, cy, r_mm)
                choices.append({
                    "bubble_id": f"Q{q_num}_{ch_lbl}",
                    "choice": ch_lbl,
                    "bubble_region": b_reg,
                    "safe_region": s_reg,
                })
            mcq_questions.append({"question_id": q_num, "choices": choices})

    mcq_questions.sort(key=lambda item: int(item["question_id"]))

    admin_list = []
    for ab in (admin_status_bubbles or []):
        r_mm = float(ab.get("radius_mm", bubble_radius_mm))
        b_reg, s_reg = _make_bubble_zones(float(ab["cx_mm"]), float(ab["cy_mm"]), r_mm)
        admin_list.append({
            "code": ab.get("code") or ab["label"],
            "label": ab["label"],
            "bubble_region": b_reg,
            "safe_region": s_reg,
        })

    manifest: Dict[str, Any] = {
        "name": name,
        "source_type": "external_calibrated",
        "paper_size": paper_size,
        "paper_width_mm": paper_width_mm,
        "paper_height_mm": paper_height_mm,
        "expected_scan_dpi": expected_scan_dpi,
        "fiducial_marks": fiducial_marks,
        "mcq_questions": mcq_questions,
        "admin_status_bubbles": admin_list,
        "orientation_anchor": orientation_anchor or {"qr_quadrant": "BR"},
        "disable_auto_180_flip": False,
        "total_questions": len(mcq_questions),
    }

    canonical_bytes = json.dumps(
        {"fids": fiducial_marks, "qs": mcq_questions, "admin": admin_list},
        sort_keys=True,
        ensure_ascii=False,
    ).encode("utf-8")
    manifest["geometry_checksum"] = hashlib.sha256(canonical_bytes).hexdigest()[:16]
    return manifest


def get_yemen_ministry_50q_ltr_preset(name: str = "قالب الوزارة الرسمي — 50 سؤال إنجليزي (A5 أفقي)") -> Dict[str, Any]:
    """
    Pre-calibrated grid manifest matching the official Yemen Ministry Grade-9 English A5 sheet
    (20 T/F + 30 MCQ + 5 Admin Control Bubbles + 4 Corner Fiducials + Bottom-Right QR).
    """
    fiducials = [
        {"id": "TL", "x_mm": 5.25,   "y_mm": 5.25,   "width_mm": 5.5, "height_mm": 5.5, "type": "solid_square"},
        {"id": "TR", "x_mm": 199.25, "y_mm": 5.25,   "width_mm": 5.5, "height_mm": 5.5, "type": "solid_square"},
        {"id": "BL", "x_mm": 5.25,   "y_mm": 137.75, "width_mm": 5.5, "height_mm": 5.5, "type": "solid_square"},
        {"id": "BR", "x_mm": 199.25, "y_mm": 137.75, "width_mm": 5.5, "height_mm": 5.5, "type": "solid_square"},
    ]
    grid_blocks = [
        {"start_question": 1,  "rows": 10, "start_y_mm": 24.0, "end_y_mm": 77.82,  "choice_labels": ["T", "F"],             "choice_xs_mm": [22.2, 30.2]},
        {"start_question": 11, "rows": 10, "start_y_mm": 24.0, "end_y_mm": 77.82,  "choice_labels": ["T", "F"],             "choice_xs_mm": [45.6, 53.0]},
        {"start_question": 21, "rows": 15, "start_y_mm": 24.0, "end_y_mm": 107.72, "choice_labels": ["1", "2", "3", "4"],   "choice_xs_mm": [68.7, 76.4, 83.9, 91.2]},
        {"start_question": 36, "rows": 15, "start_y_mm": 24.0, "end_y_mm": 107.72, "choice_labels": ["1", "2", "3", "4"],   "choice_xs_mm": [105.9, 113.1, 120.5, 127.7]},
    ]
    # 5 official control status circles below the student info card (right-to-left: غائب -> أخرى)
    admin_bubbles = [
        {"code": "ABSENT",     "label": "غائب",  "cx_mm": 194.0, "cy_mm": 98.5, "radius_mm": 2.2},
        {"code": "CHEATING",   "label": "غش",    "cx_mm": 183.5, "cy_mm": 98.5, "radius_mm": 2.2},
        {"code": "DISRUPTION", "label": "شغب",   "cx_mm": 173.0, "cy_mm": 98.5, "radius_mm": 2.2},
        {"code": "PHONE",      "label": "تلفون", "cx_mm": 162.5, "cy_mm": 98.5, "radius_mm": 2.2},
        {"code": "OTHER",      "label": "أخرى",  "cx_mm": 152.0, "cy_mm": 98.5, "radius_mm": 2.2},
    ]
    return build_template_from_grid_blocks(
        name=name,
        paper_size="A5",
        paper_width_mm=210.0,
        paper_height_mm=148.5,
        fiducial_marks=fiducials,
        grid_blocks=grid_blocks,
        admin_status_bubbles=admin_bubbles,
        orientation_anchor={"qr_quadrant": "BR", "barcode_band": "TOP"},
        bubble_radius_mm=2.2,
        expected_scan_dpi=254,
    )


def detect_admin_status_bubbles(
    aligned_gray: np.ndarray,
    admin_status_bubbles: List[Dict[str, Any]],
    dpi: int,
    fill_threshold: float = 0.38,
) -> Dict[str, Any]:
    """
    Read the 5 official administrative control circles ('غائب', 'غش', 'شغب', 'تلفون', 'أخرى').
    Returns active flags so absent/cheating papers are immediately routed to Control.
    """
    if not admin_status_bubbles:
        return {"has_admin_flag": False, "active_flags": [], "details": {}}

    h, w = aligned_gray.shape[:2]
    scale = float(dpi) / MM_TO_INCH
    block_size = max(31, min(int(dpi / 6) | 1, 101))
    binary = cv2.adaptiveThreshold(
        aligned_gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, block_size, 8
    )

    active_flags: List[str] = []
    details: Dict[str, Dict[str, Any]] = {}

    for item in admin_status_bubbles:
        label = item.get("label") or item.get("code") or "unknown"
        safe = item.get("safe_region") or item.get("bubble_region") or {}
        sx = max(0, int(round(safe.get("dx_mm", 0.0) * scale)))
        sy = max(0, int(round(safe.get("dy_mm", 0.0) * scale)))
        sw = max(4, int(round(safe.get("width_mm", 3.0) * scale)))
        sh = max(4, int(round(safe.get("height_mm", 3.0) * scale)))

        roi = binary[sy : min(h, sy + sh), sx : min(w, sx + sw)]
        darkness = float(cv2.countNonZero(roi) / float(roi.size)) if roi.size > 0 else 0.0
        is_marked = darkness >= fill_threshold
        details[label] = {
            "code": item.get("code", label),
            "darkness": round(darkness, 4),
            "marked": is_marked,
        }
        if is_marked:
            active_flags.append(label)

    return {
        "has_admin_flag": len(active_flags) > 0,
        "active_flags": active_flags,
        "details": details,
    }


def render_calibration_preview(
    aligned_img: np.ndarray,
    template_data: Dict[str, Any],
    dpi: int,
) -> np.ndarray:
    """Draw every calibrated question circle and admin status circle onto a copy for engineer sign-off."""
    canvas = aligned_img.copy()
    if canvas.ndim == 2:
        canvas = cv2.cvtColor(canvas, cv2.COLOR_GRAY2BGR)
    scale = float(dpi) / MM_TO_INCH

    for q in template_data.get("mcq_questions", []):
        qid = q.get("question_id")
        for idx, ch in enumerate(q.get("choices", [])):
            bb = ch.get("bubble_region", {})
            cx = int(round((bb.get("dx_mm", 0) + bb.get("width_mm", 4.0) / 2.0) * scale))
            cy = int(round((bb.get("dy_mm", 0) + bb.get("height_mm", 4.0) / 2.0) * scale))
            r = max(6, int(round(bb.get("width_mm", 4.0) / 2.0 * scale)))
            cv2.circle(canvas, (cx, cy), r, (220, 120, 0), 2)
            if idx == 0:
                cv2.putText(canvas, f"Q{qid}", (max(2, cx - r - 36), cy + 5), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (180, 0, 180), 1)

    for ab in template_data.get("admin_status_bubbles", []):
        bb = ab.get("bubble_region", {})
        cx = int(round((bb.get("dx_mm", 0) + bb.get("width_mm", 4.0) / 2.0) * scale))
        cy = int(round((bb.get("dy_mm", 0) + bb.get("height_mm", 4.0) / 2.0) * scale))
        r = max(6, int(round(bb.get("width_mm", 4.0) / 2.0 * scale)))
        cv2.circle(canvas, (cx, cy), r, (0, 0, 220), 2)

    return canvas
