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


def get_internal_rtl_admin_bubbles() -> List[Dict[str, Any]]:
    """
    Exact measured millimeter coordinates of the 5 official Control Status bubbles
    ('غائب', 'غش', 'شغب', 'تلفون', 'أخرى') on internal QuestionBank A5 Arabic RTL sheets.
    """
    specs = [
        ("ABSENT",     "غائب",  192.0, 90.5, 2.3),
        ("CHEATING",   "غش",    178.9, 90.5, 2.3),
        ("DISRUPTION", "شغب",   166.0, 90.5, 2.3),
        ("PHONE",      "تلفون", 153.0, 90.5, 2.3),
        ("OTHER",      "أخرى",  140.0, 90.5, 2.3),
    ]
    out = []
    for code, lbl, cx, cy, r_mm in specs:
        b_reg, s_reg = _make_bubble_zones(cx, cy, r_mm)
        out.append({"code": code, "label": lbl, "bubble_region": b_reg, "safe_region": s_reg})
    return out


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
        {"code": "ABSENT",     "label": "غائب",  "cx_mm": 194.4, "cy_mm": 98.7, "radius_mm": 2.2},
        {"code": "CHEATING",   "label": "غش",    "cx_mm": 183.8, "cy_mm": 98.7, "radius_mm": 2.2},
        {"code": "DISRUPTION", "label": "شغب",   "cx_mm": 173.3, "cy_mm": 98.6, "radius_mm": 2.2},
        {"code": "PHONE",      "label": "تلفون", "cx_mm": 162.9, "cy_mm": 98.2, "radius_mm": 2.2},
        {"code": "OTHER",      "label": "أخرى",  "cx_mm": 152.9, "cy_mm": 97.9, "radius_mm": 2.2},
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
    k_sz = max(3, int(round(0.4 * scale)) | 1)
    snap_kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k_sz, k_sz))
    max_snap_px = int(round(2.4 * scale))
    max_snap_sq = max_snap_px ** 2

    for item in admin_status_bubbles:
        label = item.get("label") or item.get("code") or "unknown"
        bb = item.get("bubble_region") or item.get("safe_region") or {}
        safe = item.get("safe_region") or bb

        bw = max(8, int(round(bb.get("width_mm", 4.4) * scale)))
        bh = max(8, int(round(bb.get("height_mm", 4.4) * scale)))
        exp_cx = int(round((bb.get("dx_mm", 0.0) + bb.get("width_mm", 4.4) / 2.0) * scale))
        exp_cy = int(round((bb.get("dy_mm", 0.0) + bb.get("height_mm", 4.4) / 2.0) * scale))

        # Local contour snap so printed admin circles stay dead-center even across folds
        pad_x = max_snap_px + bw // 2 + 4
        pad_y = max_snap_px + bh // 2 + 4
        wx1, wy1 = max(0, exp_cx - pad_x), max(0, exp_cy - pad_y)
        wx2, wy2 = min(w, exp_cx + pad_x), min(h, exp_cy + pad_y)
        cx, cy = exp_cx, exp_cy
        if wx2 > wx1 and wy2 > wy1:
            closed = cv2.morphologyEx(binary[wy1:wy2, wx1:wx2], cv2.MORPH_CLOSE, snap_kernel)
            cnts, _ = cv2.findContours(closed, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            best_d = float("inf")
            for c in cnts:
                rx, ry, rw, rh = cv2.boundingRect(c)
                if int(bw * 0.65) <= rw <= int(bw * 1.38) and int(bh * 0.65) <= rh <= int(bh * 1.38):
                    if 0.78 <= (rw / float(max(1, rh))) <= 1.28:
                        cand_x = wx1 + rx + rw // 2
                        cand_y = wy1 + ry + rh // 2
                        d_sq = (cand_x - exp_cx) ** 2 + (cand_y - exp_cy) ** 2
                        if d_sq <= max_snap_sq and d_sq < best_d:
                            best_d = d_sq
                            cx, cy = cand_x, cand_y

        sw = max(4, int(round(safe.get("width_mm", 3.0) * scale)))
        sh = max(4, int(round(safe.get("height_mm", 3.0) * scale)))
        sx = max(0, min(w - sw, cx - sw // 2))
        sy = max(0, min(h - sh, cy - sh // 2))

        roi = binary[sy : min(h, sy + sh), sx : min(w, sx + sw)]
        darkness = float(cv2.countNonZero(roi) / float(roi.size)) if roi.size > 0 else 0.0
        is_marked = darkness >= fill_threshold
        details[label] = {
            "code": item.get("code", label),
            "darkness": round(darkness, 4),
            "marked": is_marked,
            "center_px": [int(cx), int(cy)],
        }
        if is_marked:
            active_flags.append(label)

    return {
        "has_admin_flag": len(active_flags) > 0,
        "active_flags": active_flags,
        "details": details,
    }


def apply_manifest_offsets(
    manifest: Dict[str, Any],
    *,
    offset_x_mm: float = 0.0,
    offset_y_mm: float = 0.0,
    admin_offset_x_mm: float = 0.0,
    admin_offset_y_mm: float = 0.0,
    radius_delta_mm: float = 0.0,
) -> Dict[str, Any]:
    """
    Apply surgical millimeter micro-adjustments to answer bubbles and/or admin control bubbles
    without mutating the input manifest, and recompute geometry_checksum deterministically.
    """
    if (
        abs(offset_x_mm) < 1e-6
        and abs(offset_y_mm) < 1e-6
        and abs(admin_offset_x_mm) < 1e-6
        and abs(admin_offset_y_mm) < 1e-6
        and abs(radius_delta_mm) < 1e-6
    ):
        return manifest

    updated = json.loads(json.dumps(manifest, ensure_ascii=False))

    def _shift_item(item: Dict[str, Any], dx: float, dy: float, dr: float) -> None:
        bb = item.get("bubble_region")
        if not bb:
            return
        old_r = float(bb.get("width_mm", 4.4)) / 2.0
        cx = float(bb.get("dx_mm", 0.0)) + old_r + dx
        cy = float(bb.get("dy_mm", 0.0)) + old_r + dy
        new_r = max(1.0, min(5.0, old_r + dr))
        new_bb, new_safe = _make_bubble_zones(cx, cy, new_r)
        item["bubble_region"] = new_bb
        item["safe_region"] = new_safe

    for q in updated.get("mcq_questions", []):
        for ch in q.get("choices", []):
            _shift_item(ch, offset_x_mm, offset_y_mm, radius_delta_mm)

    for ab in updated.get("admin_status_bubbles", []):
        _shift_item(ab, admin_offset_x_mm, admin_offset_y_mm, radius_delta_mm)

    updated["calibration_offsets"] = {
        "offset_x_mm": round(offset_x_mm, 2),
        "offset_y_mm": round(offset_y_mm, 2),
        "admin_offset_x_mm": round(admin_offset_x_mm, 2),
        "admin_offset_y_mm": round(admin_offset_y_mm, 2),
        "radius_delta_mm": round(radius_delta_mm, 2),
    }

    canonical_bytes = json.dumps(
        {
            "fids": updated.get("fiducial_marks", []),
            "qs": updated.get("mcq_questions", []),
            "admin": updated.get("admin_status_bubbles", []),
        },
        sort_keys=True,
        ensure_ascii=False,
    ).encode("utf-8")
    updated["geometry_checksum"] = hashlib.sha256(canonical_bytes).hexdigest()[:16]
    return updated


def detect_barcodes_with_boxes(aligned_img: np.ndarray) -> List[Dict[str, Any]]:
    """
    Detect all QR codes and 1D barcodes (CODE128, etc.) on the aligned sheet using localized
    zones so multiple identical barcodes (e.g. top-left, top-right, bottom-left) are NEVER
    merged by pyzbar into an oversized bounding box spanning the page.
    """
    gray = cv2.cvtColor(aligned_img, cv2.COLOR_BGR2GRAY) if aligned_img.ndim == 3 else aligned_img
    ih, iw = gray.shape[:2]
    found: List[Dict[str, Any]] = []
    seen_boxes: List[Tuple[str, str, int, int]] = []

    def _is_valid_box(ctype: str, bw: int, bh: int) -> bool:
        if bw <= 8 or bh <= 8:
            return False
        if "QR" in ctype:
            return bw <= int(iw * 0.35) and bh <= int(ih * 0.35)
        return bw <= int(iw * 0.45) and bh <= int(ih * 0.22)

    def _add_candidate(ctype: str, val: str, x: int, y: int, bw: int, bh: int) -> None:
        if not val or not _is_valid_box(ctype, bw, bh):
            return
        cx, cy = x + bw // 2, y + bh // 2
        for s_type, s_val, s_cx, s_cy in seen_boxes:
            if s_type == ctype and s_val == val and abs(cx - s_cx) < 120 and abs(cy - s_cy) < 120:
                return
        seen_boxes.append((ctype, val, cx, cy))
        found.append({
            "type": ctype,
            "value": val,
            "bbox": [int(x), int(y), int(bw), int(bh)],
        })

    # Localized zones matching official Ministry & internal OMR layouts
    zones = [
        (0, 0, int(iw * 0.46), int(ih * 0.18)),                     # Top-Left CODE128
        (int(iw * 0.44), 0, iw, int(ih * 0.18)),                    # Top-Right CODE128
        (0, int(ih * 0.78), int(iw * 0.45), ih),                    # Bottom-Left CODE128
        (int(iw * 0.65), int(ih * 0.65), iw, ih),                   # Bottom-Right QRCODE
        (0, 0, int(iw * 0.35), int(ih * 0.35)),                     # Top-Left QRCODE (alt)
    ]

    try:
        from pyzbar import pyzbar
        for zx1, zy1, zx2, zy2 in zones:
            crop = gray[zy1:zy2, zx1:zx2]
            if crop.size == 0:
                continue
            for code in pyzbar.decode(crop):
                val = code.data.decode("utf-8", errors="ignore").strip()
                ctype = str(code.type or "UNKNOWN").upper()
                r = code.rect
                _add_candidate(ctype, val, zx1 + int(r.left), zy1 + int(r.top), int(r.width), int(r.height))

        # Full-page fallback ONLY if localized zones found nothing
        if not found:
            for code in pyzbar.decode(gray):
                val = code.data.decode("utf-8", errors="ignore").strip()
                ctype = str(code.type or "UNKNOWN").upper()
                r = code.rect
                _add_candidate(ctype, val, int(r.left), int(r.top), int(r.width), int(r.height))
    except Exception:
        pass

    # Fallback QR detection via OpenCV if pyzbar missed QR
    if not any("QR" in item["type"] for item in found):
        try:
            det = cv2.QRCodeDetector()
            val, pts, _ = det.detectAndDecode(gray)
            if val and pts is not None and len(pts) > 0:
                arr = pts[0]
                x0, y0 = int(np.min(arr[:, 0])), int(np.min(arr[:, 1]))
                x1, y1 = int(np.max(arr[:, 0])), int(np.max(arr[:, 1]))
                _add_candidate("QRCODE", val.strip(), x0, y0, max(1, x1 - x0), max(1, y1 - y0))
        except Exception:
            pass

    return found


def render_calibration_preview(
    aligned_img: np.ndarray,
    template_data: Dict[str, Any],
    dpi: int,
    *,
    question_results: Optional[List[Dict[str, Any]]] = None,
    admin_status: Optional[Dict[str, Any]] = None,
    barcodes: Optional[List[Dict[str, Any]]] = None,
) -> np.ndarray:
    """
    Render high-precision engineering calibration markers over the aligned sheet:
      - Cyan boxes + crosshairs on all 4 corner Fiducial markers (TL/TR/BL/BR)
      - Teal bounding boxes + decoded text on QR & CODE128 barcodes
      - Every answer bubble with center crosshair:
          * Bright Green thick ring + fill highlight = Confirmed selected answer
          * Amber/Orange double ring = Needs human review / crossed / ambiguous
          * Crisp Blue ring = Clean empty bubble on grid
      - Every Admin Control Bubble (غائب / غش / شغب / تلفون / أخرى):
          * Thick Red double ring + ACTIVE tag if marked
          * Crisp Red ring + center crosshair if empty
    """
    canvas = aligned_img.copy()
    if canvas.ndim == 2:
        canvas = cv2.cvtColor(canvas, cv2.COLOR_GRAY2BGR)
    scale = float(dpi) / MM_TO_INCH

    # 1. Corner Fiducials (Cyan rectangles + center crosshairs + ID)
    for fid in template_data.get("fiducial_marks", []):
        fx = int(round(float(fid.get("x_mm", 0.0)) * scale))
        fy = int(round(float(fid.get("y_mm", 0.0)) * scale))
        fw = max(12, int(round(float(fid.get("width_mm", 5.5)) * scale)))
        fh = max(12, int(round(float(fid.get("height_mm", 5.5)) * scale)))
        fcx, fcy = fx + fw // 2, fy + fh // 2
        cv2.rectangle(canvas, (fx - 4, fy - 4), (fx + fw + 4, fy + fh + 4), (210, 190, 0), 2)
        cv2.line(canvas, (fcx - 10, fcy), (fcx + 10, fcy), (210, 190, 0), 2)
        cv2.line(canvas, (fcx, fcy - 10), (fcx, fcy + 10), (210, 190, 0), 2)
        fid_id = str(fid.get("id", "FID"))
        lbl_x = fx + fw + 8 if fx < canvas.shape[1] // 2 else max(4, fx - 38)
        lbl_y = fy + fh if fy < canvas.shape[0] // 2 else max(18, fy - 6)
        cv2.putText(canvas, fid_id, (lbl_x, lbl_y), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (180, 140, 0), 2)

    # 2. Detected QR & Barcodes (Teal boxes + decoded values)
    for bc in (barcodes or []):
        bx, by, bw, bh = bc.get("bbox", [0, 0, 0, 0])
        if bw > 0 and bh > 0:
            cv2.rectangle(canvas, (bx - 4, by - 4), (bx + bw + 4, by + bh + 4), (180, 150, 0), 2)
            tag = f"{bc.get('type', 'CODE')}: {bc.get('value', '')}"
            ty = max(18, by - 8)
            cv2.putText(canvas, tag[:36], (max(4, bx), ty), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (160, 120, 0), 2)

    # Index live question results by question_id if provided
    q_map: Dict[int, Dict[str, Any]] = {}
    for qr in (question_results or []):
        try:
            q_map[int(qr["question_id"])] = qr
        except Exception:
            pass

    # 3. Answer Bubbles (160 circles + crosshairs + live reading color-coding)
    for q in template_data.get("mcq_questions", []):
        qid = int(q.get("question_id", 0))
        qres = q_map.get(qid)
        selected_choice = qres.get("final_marked_choice") or qres.get("marked_choice") if qres else None
        needs_review = bool(qres.get("needs_review")) if qres else False
        ai_results = (qres.get("ai_results") or {}) if qres else {}
        actual_centers = (qres.get("actual_centers") or {}) if qres else {}

        for idx, ch in enumerate(q.get("choices", [])):
            ch_lbl = str(ch.get("choice", ""))
            bb = ch.get("bubble_region", {})
            cx = int(round((bb.get("dx_mm", 0) + bb.get("width_mm", 4.0) / 2.0) * scale))
            cy = int(round((bb.get("dy_mm", 0) + bb.get("height_mm", 4.0) / 2.0) * scale))
            r = max(6, int(round(bb.get("width_mm", 4.0) / 2.0 * scale)))

            # If engine snapped to exact printed center, draw crosshair at snapped center
            snap = actual_centers.get(ch_lbl)
            draw_cx, draw_cy = (int(snap[0]), int(snap[1])) if (isinstance(snap, (list, tuple)) and len(snap) == 2) else (cx, cy)

            ch_state = str(ai_results.get(ch_lbl, "")).lower()
            is_selected = selected_choice is not None and str(selected_choice) == ch_lbl
            is_flagged = needs_review and (ch_state in ("filled", "half_filled", "crossed", "erased") or is_selected)

            if is_selected and not needs_review:
                # Confirmed student answer -> Bright Green thick ring + center dot
                cv2.circle(canvas, (draw_cx, draw_cy), r + 2, (40, 185, 40), 3)
                cv2.circle(canvas, (draw_cx, draw_cy), 3, (30, 160, 30), -1)
            elif is_flagged or ch_state in ("crossed", "half_filled"):
                # Review / crossed / ambiguous -> Orange double ring
                cv2.circle(canvas, (draw_cx, draw_cy), r + 3, (0, 140, 255), 2)
                cv2.circle(canvas, (draw_cx, draw_cy), r - 1, (0, 140, 255), 2)
                cv2.drawMarker(canvas, (draw_cx, draw_cy), (0, 110, 255), cv2.MARKER_TILTED_CROSS, 8, 2)
            else:
                # Clean empty grid bubble -> Crisp Blue ring + precision center crosshair
                cv2.circle(canvas, (draw_cx, draw_cy), r, (220, 120, 0), 2)
                cv2.line(canvas, (draw_cx - 3, draw_cy), (draw_cx + 3, draw_cy), (220, 120, 0), 1)
                cv2.line(canvas, (draw_cx, draw_cy - 3), (draw_cx, draw_cy + 3), (220, 120, 0), 1)

            if idx == 0:
                # Place compact status pill cleanly between printed Q-number and first bubble (zero overlap)
                q_color = (25, 145, 25) if (selected_choice and not needs_review) else ((0, 115, 245) if needs_review else (160, 0, 160))
                tag = f"{selected_choice}" if selected_choice else ("!" if needs_review else "-")
                tx = max(2, cx - r - 24)
                ty = cy + 5
                cv2.rectangle(canvas, (tx - 2, ty - 12), (tx + 18, ty + 3), (255, 255, 255), -1)
                cv2.rectangle(canvas, (tx - 2, ty - 12), (tx + 18, ty + 3), q_color, 1)
                cv2.putText(canvas, tag, (tx + 2, ty - 1), cv2.FONT_HERSHEY_SIMPLEX, 0.42, q_color, 1, cv2.LINE_AA)

    # 4. Admin Control Status Bubbles (غائب / غش / شغب / تلفون / أخرى)
    admin_details = (admin_status or {}).get("details") or {}
    for ab in template_data.get("admin_status_bubbles", []):
        bb = ab.get("bubble_region", {})
        cx = int(round((bb.get("dx_mm", 0) + bb.get("width_mm", 4.0) / 2.0) * scale))
        cy = int(round((bb.get("dy_mm", 0) + bb.get("height_mm", 4.0) / 2.0) * scale))
        r = max(6, int(round(bb.get("width_mm", 4.0) / 2.0 * scale)))
        lbl = ab.get("label") or ab.get("code") or ""
        info = admin_details.get(lbl) or {}
        snap_c = info.get("center_px")
        if isinstance(snap_c, (list, tuple)) and len(snap_c) == 2:
            cx, cy = int(snap_c[0]), int(snap_c[1])
        is_marked = bool(info.get("marked"))

        if is_marked:
            cv2.circle(canvas, (cx, cy), r + 4, (0, 0, 230), 3)
            cv2.circle(canvas, (cx, cy), r - 1, (0, 0, 230), 2)
            cv2.putText(canvas, str(ab.get("code", "FLAG")), (max(2, cx - 22), max(16, cy - r - 8)), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 0, 220), 2)
        else:
            cv2.circle(canvas, (cx, cy), r, (0, 0, 220), 2)
            cv2.line(canvas, (cx - 4, cy), (cx + 4, cy), (0, 0, 220), 1)
            cv2.line(canvas, (cx, cy - 4), (cx, cy + 4), (0, 0, 220), 1)

    return canvas
