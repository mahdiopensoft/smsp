"""
OpenCV OMR Provider — Classical bubble detection using pixel density analysis.
Upgraded to support rigorous geometric coordinates (dx_mm, dy_mm) and confidence zones (safe_region, expanded_region).

Pipeline (per the pl.md specification):
  Aligned Image (from Alignment Engine)
       ↓
  Load Template (bubble regions with coordinates)
       ↓
  For each MCQ question:
     → Crop each bubble region (A, B, C, D)
     → Convert to grayscale → threshold
     → Calculate darkness percentage (black pixels / total pixels)
     → If darkness > 60% → FILLED
     → If 40%-60% → AMBIGUOUS (needs review)
     → If < 40% → EMPTY
       ↓
  Select the darkest bubble as the answer
       ↓
  Calculate confidence score per question
       ↓
  Match against answer key → score

This is the classical approach (Pattern 1 from pl.md):
  OpenCV + Adaptive Threshold + OMR

For Pattern 3 (OpenCV + OMR + AI Verification),
the AI verification layer runs after this via the Verification Engine.
"""

import logging
import os
import time
import cv2
import numpy as np

from core.base_engine import BaseEngine, EngineResult

logger = logging.getLogger("omr")

# Calibrated thresholds from measuring actual printed OMR sheets at 300 DPI:
# - Blank bubble ring (printed outline):  fill_ratio ≈ 0.20-0.25
# - Fully filled bubble:                  fill_ratio ≈ 0.60-0.85
# - Crossed / partially filled:           fill_ratio ≈ 0.30-0.55
# - Erased (smudge):                      fill_ratio ≈ 0.28-0.42
EMPTY_THRESHOLD  = 0.28   # below = only printed ring = EMPTY
FILLED_THRESHOLD = 0.55   # above = solid dark fill    = FILLED
INK_DARK_THR     = 0.25   # darkness in safe region distinguishing crossed vs erased
MM_TO_INCH       = 25.4
DEFAULT_FILLED_THRESHOLD = FILLED_THRESHOLD  # backward compat alias
DEFAULT_AMBIGUOUS_LOW    = EMPTY_THRESHOLD

def normalize_choice(choice) -> str:
    """Standardize Arabic letters, numbers, and True/False symbols to standard uppercase Latin."""
    if choice is None or choice == "":
        return ""
    c = str(choice).strip().upper()
    mapping = {
        "1": "A", "2": "B", "3": "C", "4": "D", "5": "E",
        "أ": "A", "ا": "A", "ب": "B", "ج": "C", "د": "D", "هـ": "E", "ه": "E",
        "صح": "A", "ص": "A", "T": "A", "TRUE": "A", "✓": "A",
        "خطأ": "B", "خ": "B", "F": "B", "FALSE": "B", "✗": "B",
    }
    return mapping.get(c, c)

class OpenCVOMREngine(BaseEngine):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        # Lazy-load AI verifier to avoid startup delay when not needed
        self._ai_verifier = None

    @property
    def ai_verifier(self):
        if self._ai_verifier is None:
            from omr.providers.ai_verification import get_ai_verifier
            self._ai_verifier = get_ai_verifier()
        return self._ai_verifier

    @property
    def engine_name(self) -> str:
        return "omr"

    def _mm_to_px(self, mm: float, dpi: int) -> int:
        return int(mm * (dpi / MM_TO_INCH))

    def _align_image(self, image: np.ndarray, template: dict, scan_dpi: int) -> np.ndarray:
        """
        Automatic optical alignment using 4 corner fiducial marks.
        If fiducials are detected, corrects rotation and perspective skew.
        """
        try:
            if hasattr(template, "model_dump"):
                template = template.model_dump()
            elif not isinstance(template, dict):
                template = getattr(template, "template_data", {}) or {}

            paper_size = str(template.get("paper_size", "A5")).upper()
            fids_raw = template.get("fiducial_marks", []) or []
            max_fx = max((float(f.get("x_mm", f.get("dx_mm", 0)) or 0) for f in fids_raw if isinstance(f, dict)), default=0.0)
            max_fy = max((float(f.get("y_mm", f.get("dy_mm", 0)) or 0) for f in fids_raw if isinstance(f, dict)), default=0.0)
            if max_fx > 0 and max_fy > 0:
                expected_landscape = max_fx > max_fy
            else:
                expected_landscape = ("LANDSCAPE" in paper_size) or ("A5" in paper_size and "PORTRAIT" not in paper_size)

            # Universal 90°/270° Aspect-Ratio Normalization before fiducial alignment
            # (followed by deterministic QR-quadrant 180° check -> handles 0°, 90°, 180°, 270° cleanly!)
            h, w = image.shape[:2]
            if expected_landscape and h > w * 1.05:
                image = cv2.rotate(image, cv2.ROTATE_90_CLOCKWISE)
                h, w = image.shape[:2]
                logger.info("Auto-rotated portrait input 90° CW to match landscape template (%sx%s)", w, h)
            elif (not expected_landscape) and w > h * 1.05:
                image = cv2.rotate(image, cv2.ROTATE_90_CLOCKWISE)
                h, w = image.shape[:2]
                logger.info("Auto-rotated landscape input 90° CW to match portrait template (%sx%s)", w, h)

            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if len(image.shape) == 3 else image

            thresholds_to_try = []
            try:
                _, otsu = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
                thresholds_to_try.append(otsu)
            except Exception:
                pass
            for th_val in [70, 100, 130, 160]:
                _, th = cv2.threshold(gray, th_val, 255, cv2.THRESH_BINARY_INV)
                thresholds_to_try.append(th)

            if "A4" in paper_size:
                pw_mm = 297.0 if expected_landscape else 210.0
                ph_mm = 210.0 if expected_landscape else 297.0
            else:
                pw_mm = 210.0 if expected_landscape else 148.5
                ph_mm = 148.5 if expected_landscape else 210.0

            # Scale of current input image in px/mm
            curr_scale = max(w / pw_mm, h / ph_mm)
            expected_size_px = 5.5 * curr_scale
            min_sz = max(4.0, expected_size_px * 0.35)
            max_sz = max(expected_size_px * 2.2, 12.0)

            quads = {
                "TL": (0, 0, w // 4, h // 4),
                "TR": (3 * w // 4, 0, w, h // 4),
                "BL": (0, 3 * h // 4, w // 4, h),
                "BR": (3 * w // 4, 3 * h // 4, w, h),
            }

            detected_centers = {}
            for thresh_img in thresholds_to_try:
                for q_id, (qx1, qy1, qx2, qy2) in quads.items():
                    if q_id in detected_centers:
                        continue
                    roi = thresh_img[qy1:qy2, qx1:qx2]
                    cnts, _ = cv2.findContours(roi, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
                    candidates = []
                    for c in cnts:
                        bx, by, bw, bh = cv2.boundingRect(c)
                        if min_sz <= bw <= max_sz and min_sz <= bh <= max_sz:
                            ratio = bw / float(bh)
                            if 0.55 <= ratio <= 1.80:
                                c_roi = roi[by:by+bh, bx:bx+bw]
                                fill = cv2.countNonZero(c_roi) / (bw * bh)
                                if fill > 0.50:
                                    cx_c = float(qx1 + bx + bw / 2.0)
                                    cy_c = float(qy1 + by + bh / 2.0)
                                    # Ignore extreme 4px outer-table border noise
                                    if cx_c < 4 or cx_c > w - 4 or cy_c < 4 or cy_c > h - 4:
                                        continue
                                    tx = 0.0 if "L" in q_id else float(w)
                                    ty = 0.0 if "T" in q_id else float(h)
                                    corner_dist = float(np.hypot(cx_c - tx, cy_c - ty))
                                    size_err = abs(bw - expected_size_px)
                                    # Prefer true corner fiducials over inner QR finder squares
                                    score = corner_dist + size_err * 2.0
                                    candidates.append(((cx_c, cy_c), fill, score))
                    if candidates:
                        candidates.sort(key=lambda item: (item[2], -item[1]))
                        detected_centers[q_id] = candidates[0][0]
                if len(detected_centers) == 4:
                    break

            # 3-corner parallelogram recovery: TL + BR = TR + BL
            if len(detected_centers) == 3:
                if "TL" not in detected_centers and all(k in detected_centers for k in ("TR", "BL", "BR")):
                    detected_centers["TL"] = (
                        detected_centers["TR"][0] + detected_centers["BL"][0] - detected_centers["BR"][0],
                        detected_centers["TR"][1] + detected_centers["BL"][1] - detected_centers["BR"][1]
                    )
                elif "TR" not in detected_centers and all(k in detected_centers for k in ("TL", "BL", "BR")):
                    detected_centers["TR"] = (
                        detected_centers["TL"][0] + detected_centers["BR"][0] - detected_centers["BL"][0],
                        detected_centers["TL"][1] + detected_centers["BR"][1] - detected_centers["BL"][1]
                    )
                elif "BL" not in detected_centers and all(k in detected_centers for k in ("TL", "TR", "BR")):
                    detected_centers["BL"] = (
                        detected_centers["TL"][0] + detected_centers["BR"][0] - detected_centers["TR"][0],
                        detected_centers["TL"][1] + detected_centers["BR"][1] - detected_centers["TR"][1]
                    )
                elif "BR" not in detected_centers and all(k in detected_centers for k in ("TL", "TR", "BL")):
                    detected_centers["BR"] = (
                        detected_centers["TR"][0] + detected_centers["BL"][0] - detected_centers["TL"][0],
                        detected_centers["TR"][1] + detected_centers["BL"][1] - detected_centers["TL"][1]
                    )

            if len(detected_centers) == 4:
                fid_map = {f.get("id"): f for f in template.get("fiducial_marks", [])}
                if not all(k in fid_map for k in ("TL", "TR", "BL", "BR")):
                    # Fallback to standard canonical fiducials dynamically calculated from paper dimensions (pw_mm, ph_mm)
                    if "A4" in paper_size:
                        # A4 standard margin: 10mm offset, 5.5mm fiducials
                        fid_map = {
                            "TL": {"x_mm": 10.0, "y_mm": 10.0, "width_mm": 5.5, "height_mm": 5.5},
                            "TR": {"x_mm": round(pw_mm - 16.0, 1), "y_mm": 10.0, "width_mm": 5.5, "height_mm": 5.5},
                            "BL": {"x_mm": 10.0, "y_mm": round(ph_mm - 16.0, 1), "width_mm": 5.5, "height_mm": 5.5},
                            "BR": {"x_mm": round(pw_mm - 16.0, 1), "y_mm": round(ph_mm - 16.0, 1), "width_mm": 5.5, "height_mm": 5.5},
                        }
                    else:
                        # A5 standard margin: 6mm offset, 5.5mm fiducials
                        fid_map = {
                            "TL": {"x_mm": 6.0, "y_mm": 6.0, "width_mm": 5.5, "height_mm": 5.5},
                            "TR": {"x_mm": round(pw_mm - 11.5, 1), "y_mm": 6.0, "width_mm": 5.5, "height_mm": 5.5},
                            "BL": {"x_mm": 6.0, "y_mm": round(ph_mm - 11.5, 1), "width_mm": 5.5, "height_mm": 5.5},
                            "BR": {"x_mm": round(pw_mm - 11.5, 1), "y_mm": round(ph_mm - 11.5, 1), "width_mm": 5.5, "height_mm": 5.5},
                        }
                if all(k in fid_map for k in ("TL", "TR", "BL", "BR")):
                    scale = scan_dpi / MM_TO_INCH
                    dst_pts = np.float32([
                        [(fid_map["TL"]["x_mm"] + fid_map["TL"]["width_mm"] / 2.0) * scale,
                         (fid_map["TL"]["y_mm"] + fid_map["TL"]["height_mm"] / 2.0) * scale],
                        [(fid_map["TR"]["x_mm"] + fid_map["TR"]["width_mm"] / 2.0) * scale,
                         (fid_map["TR"]["y_mm"] + fid_map["TR"]["height_mm"] / 2.0) * scale],
                        [(fid_map["BL"]["x_mm"] + fid_map["BL"]["width_mm"] / 2.0) * scale,
                         (fid_map["BL"]["y_mm"] + fid_map["BL"]["height_mm"] / 2.0) * scale],
                        [(fid_map["BR"]["x_mm"] + fid_map["BR"]["width_mm"] / 2.0) * scale,
                         (fid_map["BR"]["y_mm"] + fid_map["BR"]["height_mm"] / 2.0) * scale],
                    ])
                    src_pts = np.float32([
                        detected_centers["TL"],
                        detected_centers["TR"],
                        detected_centers["BL"],
                        detected_centers["BR"],
                    ])

                    target_w = int(round(pw_mm * scale))
                    target_h = int(round(ph_mm * scale))

                    M = cv2.getPerspectiveTransform(src_pts, dst_pts)
                    aligned = cv2.warpPerspective(image, M, (target_w, target_h), borderValue=(255, 255, 255))
                    logger.info(f"Aligned sheet using fiducials (target: {target_w}x{target_h} @ {scan_dpi} DPI)")
                    aligned, _ = self._validate_and_orient_aligned_sheet(aligned, template)
                    return aligned
        except Exception as e:
            logger.warning(f"Fiducial alignment skipped: {e}")

        return image

    def _validate_and_orient_aligned_sheet(self, aligned: np.ndarray, template: dict) -> tuple:
        """
        Multi-stage orientation and geometry validation:
        - If template declares orientation_anchor (e.g. {'qr_quadrant': 'BR'}), verifies actual QR quadrant
          so sheets with bottom QR + top barcodes (like official Ministry A5 sheets) are never falsely flipped.
        - If template sets disable_auto_180_flip=True, skips heuristic flipping cleanly.
        - Otherwise preserves legacy header/footer ink + barcode inversion check.
        """
        meta = {"rotated_180": False, "geometry_valid": True, "orientation_confidence": 1.0}
        try:
            h, w = aligned.shape[:2]
            if h < 50 or w < 50:
                meta["geometry_valid"] = False
                return aligned, meta

            if template.get("disable_auto_180_flip"):
                return aligned, meta

            gray = cv2.cvtColor(aligned, cv2.COLOR_BGR2GRAY) if len(aligned.shape) == 3 else aligned

            # Anchor-driven deterministic QR / Barcode orientation check (state-grade external templates)
            anchor = template.get("orientation_anchor")
            if isinstance(anchor, dict) and (anchor.get("qr_quadrant") or anchor.get("barcode_band")):
                expected_q = str(anchor.get("qr_quadrant") or "").upper()
                expected_band = str(anchor.get("barcode_band") or "").upper()
                actual_q = None
                actual_band = None

                scale_qr = min(1.0, 1024.0 / float(max(h, w)))
                qr_gray = cv2.resize(gray, (int(w * scale_qr), int(h * scale_qr))) if scale_qr < 1.0 else gray
                qh, qw = qr_gray.shape[:2]

                # 1. Primary: pyzbar (reads both QRCODE and CODE128 reliably)
                try:
                    from pyzbar import pyzbar
                    for code in pyzbar.decode(qr_gray):
                        cx = code.rect.left + code.rect.width / 2.0
                        cy = code.rect.top + code.rect.height / 2.0
                        if code.type == "QRCODE" and actual_q is None:
                            actual_q = ("T" if cy < qh * 0.5 else "B") + ("L" if cx < qw * 0.5 else "R")
                        elif code.type == "CODE128" and actual_band is None:
                            if cy < qh * 0.30:
                                actual_band = "TOP"
                            elif cy > qh * 0.70:
                                actual_band = "BOTTOM"
                except Exception:
                    pass

                # 2. Fallback: OpenCV QRCodeDetector
                if expected_q and actual_q is None:
                    try:
                        qr_det = cv2.QRCodeDetector()
                        _, pts, _ = qr_det.detectAndDecode(qr_gray)
                        if pts is not None and len(pts) > 0:
                            arr = pts[0]
                            cx = float(np.mean(arr[:, 0]))
                            cy = float(np.mean(arr[:, 1]))
                            actual_q = ("T" if cy < qh * 0.5 else "B") + ("L" if cx < qw * 0.5 else "R")
                    except Exception:
                        pass

                opposite_q = {"TL": "BR", "BR": "TL", "TR": "BL", "BL": "TR"}.get(expected_q)
                opposite_band = {"TOP": "BOTTOM", "BOTTOM": "TOP"}.get(expected_band)
                is_flipped = (expected_q and actual_q == opposite_q) or (
                    actual_q is None and expected_band and actual_band == opposite_band
                )
                if is_flipped:
                    aligned = cv2.rotate(aligned, cv2.ROTATE_180)
                    meta["rotated_180"] = True
                    meta["orientation_confidence"] = 0.99
                    logger.info(
                        f"Anchor orientation mismatch (qr={actual_q}/{expected_q}, band={actual_band}/{expected_band}) -> rotated 180°."
                    )
                # Anchor configured: never apply blind ink heuristic that conflicts with Ministry layouts
                return aligned, meta

            # 0. Universal QR Quadrant Check (Yemeni Ministry A5/A4 sheets ALWAYS have QR at Bottom-Right when upright!)
            # This prevents sheets with authentic TOP barcodes or heavy bottom instruction bars from ever being falsely flipped 180°.
            qr_quad = None
            try:
                scale_qr = min(1.0, 1024.0 / float(max(h, w)))
                qr_gray = cv2.resize(gray, (int(w * scale_qr), int(h * scale_qr))) if scale_qr < 1.0 else gray
                qh, qw = qr_gray.shape[:2]
                try:
                    import zxingcpp
                    for b in zxingcpp.read_barcodes(qr_gray):
                        if "QR" in str(b.format).upper():
                            pos = b.position
                            cx = (pos.top_left.x + pos.top_right.x + pos.bottom_left.x + pos.bottom_right.x) / 4.0
                            cy = (pos.top_left.y + pos.top_right.y + pos.bottom_left.y + pos.bottom_right.y) / 4.0
                            qr_quad = ("T" if cy < qh * 0.5 else "B") + ("L" if cx < qw * 0.5 else "R")
                            break
                except Exception:
                    pass
                if qr_quad is None:
                    qr_det = cv2.QRCodeDetector()
                    _, pts, _ = qr_det.detectAndDecode(qr_gray)
                    if pts is not None and len(pts) > 0:
                        arr = pts[0]
                        cx = float(np.mean(arr[:, 0]))
                        cy = float(np.mean(arr[:, 1]))
                        qr_quad = ("T" if cy < qh * 0.5 else "B") + ("L" if cx < qw * 0.5 else "R")
            except Exception:
                pass

            if qr_quad == "BR":
                # QR is in Bottom-Right -> guaranteed upright!
                return aligned, meta
            if qr_quad == "TL":
                # QR is in Top-Left -> guaranteed 180° inverted!
                aligned = cv2.rotate(aligned, cv2.ROTATE_180)
                meta["rotated_180"] = True
                meta["orientation_confidence"] = 0.99
                logger.info("QR detected in Top-Left (TL) -> rotated inverted sheet 180° to upright orientation.")
                return aligned, meta

            _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)

            # 1. Legacy header band (top 18%) vs footer band (bottom 18%)
            top_band_h = int(h * 0.18)
            bottom_band_y = int(h * 0.82)

            top_ink = cv2.countNonZero(binary[0:top_band_h, :])
            bottom_ink = cv2.countNonZero(binary[bottom_band_y:h, :])

            is_inverted = False
            if bottom_ink > 1.65 * max(1, top_ink):
                is_inverted = True
                logger.info(f"Orientation check: bottom_ink ({bottom_ink}) > 1.65 * top_ink ({top_ink}) -> 180° inversion detected.")

            # 2. Check barcode location if zxingcpp is available
            try:
                import zxingcpp
                barcodes = zxingcpp.read_barcodes(gray)
                for b in barcodes:
                    pos = b.position
                    avg_y = (pos.top_left.y + pos.top_right.y + pos.bottom_left.y + pos.bottom_right.y) / 4.0
                    if avg_y < h * 0.35:
                        is_inverted = True
                        logger.info(f"Barcode detected at y={avg_y:.1f} (< {h*0.35:.1f}) -> confirming 180° inversion.")
                        break
            except Exception:
                pass

            if is_inverted:
                aligned = cv2.rotate(aligned, cv2.ROTATE_180)
                meta["rotated_180"] = True
                meta["orientation_confidence"] = 0.99
                logger.info("Successfully rotated inverted sheet 180° to standard upright orientation.")
        except Exception as e:
            logger.warning(f"Orientation validation error: {e}")

        return aligned, meta

    def _process(self, input_data: dict, context: dict = None) -> EngineResult:
        preloaded_img = input_data.get("image")
        image_path = input_data.get("image_path")
        if preloaded_img is None and (not image_path or not os.path.exists(image_path)):
            return EngineResult(engine_name=self.engine_name, status="error", errors=[f"Image not found: {image_path}"])

        template_raw = (context or {}).get("template", {})
        if hasattr(template_raw, "model_dump"):
            template = template_raw.model_dump()
        elif isinstance(template_raw, dict):
            template = template_raw
        else:
            template = {}

        answer_key = (context or {}).get("answer_key", {})
        mcq_questions = template.get("mcq_questions", [])

        if not mcq_questions:
            return EngineResult(engine_name=self.engine_name, status="skipped", confidence=1.0, data={"message": "No MCQ"})

        image = preloaded_img if preloaded_img is not None else cv2.imread(image_path)
        if image is None:
            return EngineResult(engine_name=self.engine_name, status="error", errors=["Failed to load aligned image"])

        img_h, img_w = image.shape[:2]
        paper_size = str(template.get("paper_size", "A5")).upper()
        if "A4" in paper_size:
            pw_mm = 297.0 if img_w >= img_h else 210.0
        else:
            pw_mm = 210.0 if img_w >= img_h else 148.5

        calc_dpi = int(round(img_w / (pw_mm / MM_TO_INCH)))
        ctx_dpi = (context or {}).get("dpi")
        if template.get("source_type") == "external_calibrated":
            scan_dpi = int(ctx_dpi or template.get("expected_scan_dpi", 254))
        elif ctx_dpi and abs(ctx_dpi - calc_dpi) < 0.15 * calc_dpi:
            scan_dpi = ctx_dpi
        elif 72 <= calc_dpi <= 2400:
            scan_dpi = calc_dpi
        else:
            scan_dpi = template.get("expected_scan_dpi", 300)

        from omr.telemetry import StageTimer
        timer = StageTimer()

        stage_cb = (context or {}).get("stage_callback")
        pre_aligned = input_data.get("aligned_image")

        # Stage 1: Optical fiducial alignment (reuses pre-aligned sheet when verified by Template Cache)
        if pre_aligned is not None:
            image = pre_aligned
            timer.add("alignment_ms", float(input_data.get("pre_alignment_ms") or 0.0))
        else:
            with timer.stage("alignment_ms"):
                image = self._align_image(image, template, scan_dpi)

        if callable(stage_cb):
            try:
                stage_cb("ai")
            except Exception:
                pass

        # Stage 2: Grayscale, adaptive threshold, and sheet-wide bubble crop extraction
        with timer.stage("crop_ms"):
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if len(image.shape) == 3 else image.copy()

            # Dynamic block size based on DPI (~1.5x bubble diameter) to avoid hollowing solid centers even at 488+ DPI
            block_size = min(int(scan_dpi / 3.5) | 1, 151)
            block_size = max(block_size, 31)
            binary = cv2.adaptiveThreshold(
                gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, block_size, 8
            )

            mcq_answers = answer_key.get("mcq_answers", {})
            marks_by_q = answer_key.get("marks_by_question", {})
            marks_per_q = float(answer_key.get("mcq_marks_per_question", 1))

            detection_cfg = template.get("detection") or template.get("template_data", {}).get("detection", {}) or {}
            thresholds_cfg = detection_cfg.get("thresholds", {}) or {}
            filled_threshold = float(thresholds_cfg.get("filled_min", FILLED_THRESHOLD * 100)) / 100.0 if thresholds_cfg.get("filled_min") else FILLED_THRESHOLD
            empty_threshold = float(thresholds_cfg.get("empty_max", EMPTY_THRESHOLD * 100)) / 100.0 if thresholds_cfg.get("empty_max") else EMPTY_THRESHOLD
            enable_ai_verification = detection_cfg.get("ai_verification", True)
            include_crops_mode = (context or {}).get("include_choice_crops", "review_only")

            # Progressive column-coherent elastic tracking handles 3D paper curves & folds
            # (up to ±9 mm continuous warp) without ever jumping across rows.
            row_prior_offsets, row_pitches, precomputed_hits = self._compute_sheet_elastic_offsets(
                binary, mcq_questions, scan_dpi
            )

            extracted_list = []
            sheet_ai_refs = []   # (q_idx, choice_label)
            sheet_ai_crops = []  # flat list of all candidate crops across entire sheet

            for q_idx, q in enumerate(mcq_questions):
                extracted = self._extract_question_candidates(
                    binary, gray, q["question_id"], q.get("choices", []), scan_dpi,
                    filled_threshold=filled_threshold,
                    empty_threshold=empty_threshold,
                    prior_offset=row_prior_offsets.get(q_idx, (0, 0)),
                    row_pitch_px=row_pitches.get(q_idx),
                    precomputed_centers=precomputed_hits.get(q_idx),
                )
                extracted_list.append(extracted)

            # Sheet-wide Per-Symbol Baseline Smart Gating:
            # Printed glyphs inside bubbles ('1','2','3','4','ص','خ') have non-zero printed ink
            # (raw darkness ~0.12-0.25), which made naive `darkness > 0.06` pass 100% of empty bubbles.
            # Measuring excess ink relative to each symbol's 25th-percentile unmarked baseline on the
            # same sheet (clamped to sheet floor + 0.08 so all-marked columns never inflate baseline)
            # filters ~88% of empty bubbles with 0 False Negatives across filled/half_filled/crossed/erased.
            if enable_ai_verification and extracted_list:
                sheet_ai_refs, sheet_ai_crops = self._select_sheet_ai_candidates_baseline_gated(extracted_list)

        # Stage 3: Single sheet-wide batched AI inference (1 forward pass instead of N question passes)
        ai_predictions_by_q = [{} for _ in mcq_questions]
        with timer.stage("ai_inference_ms"):
            if enable_ai_verification and sheet_ai_crops:
                batch_preds = self.ai_verifier.predict_batch(sheet_ai_crops)
                for (q_idx, ch_key), pred in zip(sheet_ai_refs, batch_preds):
                    ai_predictions_by_q[q_idx][ch_key] = pred

        # Stage 4: Physical safeguards + formal decision matrix evaluation
        with timer.stage("decision_ms"):
            question_results = []
            total_correct = 0
            total_answered = 0
            total_ambiguous = 0
            confidences = []

            for q_idx, (q, extracted) in enumerate(zip(mcq_questions, extracted_list)):
                q_result = self._finalize_question_result(
                    extracted=extracted,
                    raw_ai_preds=ai_predictions_by_q[q_idx],
                    choices=q.get("choices", []),
                    answer_key=mcq_answers,
                    marks_per_q=marks_per_q,
                    marks_by_q=marks_by_q,
                    filled_threshold=filled_threshold,
                    empty_threshold=empty_threshold,
                    include_choice_crops=include_crops_mode,
                )
                question_results.append(q_result)

                if q_result["is_correct"]:
                    total_correct += 1
                if q_result["marked_choice"]:
                    total_answered += 1
                if q_result["bubble_state"] == "ambiguous":
                    total_ambiguous += 1
                confidences.append(q_result["final_confidence"])

            avg_confidence = sum(confidences) / len(confidences) if confidences else 0.0
            if total_ambiguous > 0:
                avg_confidence = max(avg_confidence - min(total_ambiguous * 0.05, 0.3), 0.0)

            total_score = round(sum(q.get("marks_awarded", 0.0) for q in question_results), 2)
            max_score = round(sum(q.get("max_mark", marks_per_q) for q in question_results), 2)

            # Optional 5-bubble official control status detection (غائب / غش / شغب / تلفون / أخرى)
            admin_status = {"has_admin_flag": False, "active_flags": [], "details": {}}
            admin_bubbles_cfg = template.get("admin_status_bubbles")
            if not admin_bubbles_cfg and "A5" in str(template.get("paper_size", "")).upper() and len(mcq_questions) in (40, 50, 60):
                from omr.services.external_calibrator import get_internal_rtl_admin_bubbles
                admin_bubbles_cfg = get_internal_rtl_admin_bubbles()
            if admin_bubbles_cfg:
                from omr.services.external_calibrator import detect_admin_status_bubbles
                admin_status = detect_admin_status_bubbles(gray, admin_bubbles_cfg, scan_dpi)

        t_dict = timer.to_dict()
        t_dict["grid_and_ai_ms"] = round(
            t_dict.get("crop_ms", 0.0) + t_dict.get("ai_inference_ms", 0.0) + t_dict.get("decision_ms", 0.0), 2
        )
        return EngineResult(
            engine_name=self.engine_name,
            status="success",
            confidence=round(avg_confidence, 4),
            data={
                "answers": {q["question_id"]: q["marked_choice"] for q in question_results},
                "ambiguous_bubbles": [q["question_id"] for q in question_results if q["bubble_state"] == "ambiguous"],
                "questions": question_results,
                "total_questions": len(mcq_questions),
                "total_score": total_score,
                "max_score": max_score,
                "ambiguous_count": total_ambiguous,
                "detected_dpi": scan_dpi,
                "crops_sent_to_ai": len(sheet_ai_crops),
                "admin_status": admin_status,
                "aligned_image": image,
                "timings": t_dict,
            },
            provider_used="opencv"
        )

    def _find_physical_bubble_center(
        self,
        binary_image: np.ndarray,
        pred_cx: int,
        pred_cy: int,
        bw: int,
        bh: int,
        max_snap_px: int,
        snap_kernel: np.ndarray,
    ):
        """
        Locate the exact physical center of a printed or filled circular bubble near (pred_cx, pred_cy).
        Uses filled-contour distanceTransform core centroid instead of boundingRect midpoint so
        stray pen-lift tails/flicks never shift the bubble center or trick AI into 'crossed'.
        """
        img_h, img_w = binary_image.shape[:2]
        if bw < 6 or bh < 6:
            return None

        win_pad_x = max(int(bw * 0.85), max_snap_px + int(bw * 0.85) + 4)
        win_pad_y = max(int(bh * 0.85), max_snap_px + int(bh * 0.85) + 4)
        wx1 = max(0, pred_cx - win_pad_x)
        wx2 = min(img_w, pred_cx + win_pad_x)
        wy1 = max(0, pred_cy - win_pad_y)
        wy2 = min(img_h, pred_cy + win_pad_y)
        if wx2 <= wx1 or wy2 <= wy1:
            return None

        win_roi = binary_image[wy1:wy2, wx1:wx2]
        closed_roi = cv2.morphologyEx(win_roi, cv2.MORPH_CLOSE, snap_kernel)
        cnts, _ = cv2.findContours(closed_roi, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        exp_r = min(bw, bh) * 0.5
        min_r = max(2.5, exp_r * 0.58)
        max_r = exp_r * 1.42
        min_w, max_w = int(bw * 0.65), int(bw * 1.65)
        min_h, max_h = int(bh * 0.65), int(bh * 1.65)
        max_snap_sq = max_snap_px * max_snap_px

        best_xy = None
        best_dist = float("inf")
        for c in cnts:
            rx, ry, rw, rh = cv2.boundingRect(c)
            if not (min_w <= rw <= max_w and min_h <= rh <= max_h):
                continue

            # Fill the outer contour interior so both empty rings and solid fills become clean disks,
            # then use distanceTransform to find the true inscribed circle center (immune to pen tails).
            mask = np.zeros((rh + 4, rw + 4), dtype=np.uint8)
            shifted = c - np.array([[[rx - 2, ry - 2]]], dtype=c.dtype)
            cv2.drawContours(mask, [shifted], -1, 255, -1)

            dt = cv2.distanceTransform(mask, cv2.DIST_L2, 5)
            max_d = float(dt.max())
            if not (min_r <= max_d <= max_r):
                continue

            # Verify core circularity (reject merged double-blobs or elongated lines)
            core_ys, core_xs = np.where(dt >= max_d * 0.50)
            if core_xs.size == 0:
                continue
            core_w = int(core_xs.max() - core_xs.min()) + 1
            core_h = int(core_ys.max() - core_ys.min()) + 1
            core_ratio = core_w / float(max(1, core_h))
            if not (0.68 <= core_ratio <= 1.48):
                continue

            peak_ys, peak_xs = np.where(dt >= max_d * 0.65)
            if peak_xs.size == 0:
                peak_xs, peak_ys = core_xs, core_ys
            cand_x = int(round(wx1 + rx - 2 + float(np.mean(peak_xs))))
            cand_y = int(round(wy1 + ry - 2 + float(np.mean(peak_ys))))

            dist = (cand_x - pred_cx) ** 2 + (cand_y - pred_cy) ** 2
            if dist <= max_snap_sq and dist < best_dist:
                best_dist = dist
                best_xy = (cand_x, cand_y)

        return best_xy

    def _compute_sheet_elastic_offsets(
        self,
        binary_image: np.ndarray,
        mcq_questions: list,
        dpi: int,
    ) -> tuple:
        """
        Sheet-wide Progressive Column-Coherent Elastic Grid Tracker.
        1. Clusters questions into physical vertical columns automatically (any layout/RTL/LTR).
        2. Pass A: Locks strictly anchored rows within safe radius (< 0.42 * row_pitch).
        3. Pass B: Marches 1 row at a time outward from anchored rows using damped linear
           extrapolation so deep paper folds & 3D curves (up to ±9 mm) track seamlessly
           without ever jumping across adjacent rows.
        4. Pass C: Cross-column IDW fallback if an entire short column shifted > 2.4 mm.
        Returns (row_prior_offsets: dict[q_idx, (dx, dy)], row_pitches: dict[q_idx, int]).
        """
        if not mcq_questions:
            return {}, {}, {}

        k_sz = max(3, int(self._mm_to_px(0.4, dpi)) | 1)
        snap_kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k_sz, k_sz))

        # 1. Extract template geometry per question
        q_geoms = {}
        for q_idx, q in enumerate(mcq_questions):
            ch_list = []
            for ch in q.get("choices", []):
                b = ch.get("bubble_region", ch.get("region", {}))
                bx = self._mm_to_px(b.get("dx_mm", 0), dpi)
                by = self._mm_to_px(b.get("dy_mm", 0), dpi)
                bw = self._mm_to_px(b.get("width_mm", 0), dpi)
                bh = self._mm_to_px(b.get("height_mm", 0), dpi)
                ch_list.append((ch.get("choice"), bx + bw // 2, by + bh // 2, bw, bh))
            if not ch_list:
                continue
            xs = [c[1] for c in ch_list]
            ys = [c[2] for c in ch_list]
            q_geoms[q_idx] = {
                "cx": float(np.mean(xs)),
                "cy": float(np.mean(ys)),
                "span_x": float(max(xs) - min(xs)),
                "choices": ch_list,
            }

        if not q_geoms:
            return {}, {}, {}

        # 2. Group into vertical columns by template x-center
        min_col_gap = self._mm_to_px(8.0, dpi)
        sorted_q_by_x = sorted(q_geoms.keys(), key=lambda i: q_geoms[i]["cx"])
        columns = []
        for q_idx in sorted_q_by_x:
            g = q_geoms[q_idx]
            placed = False
            for col in columns:
                col_cx = float(np.mean([q_geoms[i]["cx"] for i in col]))
                tol = max(min_col_gap, g["span_x"] * 0.45)
                if abs(g["cx"] - col_cx) <= tol:
                    col.append(q_idx)
                    placed = True
                    break
            if not placed:
                columns.append([q_idx])

        default_pitch = self._mm_to_px(5.8, dpi)
        col_pitches = []
        row_pitches = {}
        for col in columns:
            col.sort(key=lambda i: q_geoms[i]["cy"])
            diffs = [
                q_geoms[col[k + 1]]["cy"] - q_geoms[col[k]]["cy"]
                for k in range(len(col) - 1)
                if q_geoms[col[k + 1]]["cy"] - q_geoms[col[k]]["cy"] > 4
            ]
            pitch = int(round(float(np.median(diffs)))) if diffs else default_pitch
            col_pitches.append(pitch)
            for q_idx in col:
                row_pitches[q_idx] = pitch

        spread_tol = self._mm_to_px(1.2, dpi)
        max_total_shift = self._mm_to_px(9.0, dpi)
        max_step_delta = self._mm_to_px(1.3, dpi)

        locked_hits = {}  # q_idx -> {choice_label: (cx, cy)}

        def _probe_row(q_idx: int, prior_dx: int, prior_dy: int, radius_px: int):
            chs = q_geoms[q_idx]["choices"]
            n_ch = len(chs)
            dxs, dys = [], []
            found_map = {}
            for ch_lbl, ecx, ecy, bw, bh in chs:
                found = self._find_physical_bubble_center(
                    binary_image, ecx + prior_dx, ecy + prior_dy, bw, bh, radius_px, snap_kernel
                )
                if found is not None:
                    dxs.append(found[0] - ecx)
                    dys.append(found[1] - ecy)
                    found_map[ch_lbl] = found

            min_hits = 2 if n_ch >= 2 else 1
            if len(dxs) < min_hits:
                return None

            med_dx = float(np.median(dxs))
            med_dy = float(np.median(dys))
            # Check inlier consistency across choices in the row
            inliers = [
                (dx, dy) for dx, dy in zip(dxs, dys)
                if abs(dx - med_dx) <= spread_tol and abs(dy - med_dy) <= spread_tol
            ]
            if len(inliers) < min_hits:
                return None

            final_dx = int(round(float(np.median([p[0] for p in inliers]))))
            final_dy = int(round(float(np.median([p[1] for p in inliers]))))
            if (final_dx * final_dx + final_dy * final_dy) > (max_total_shift * max_total_shift):
                return None
            locked_hits[q_idx] = found_map
            return (final_dx, final_dy)

        locked = {}  # q_idx -> (dx, dy)

        # 3. Pass A: Strict initial anchor lock directly around rigid template coords
        for col, pitch in zip(columns, col_pitches):
            strict_r = max(6, min(self._mm_to_px(2.4, dpi), int(pitch * 0.42)))
            for q_idx in col:
                res = _probe_row(q_idx, 0, 0, strict_r)
                if res is not None:
                    locked[q_idx] = res

        # 4. Pass B: Bidirectional 1-row wave propagation inside each column
        def _propagate_column(col, pitch):
            prop_r = max(6, min(self._mm_to_px(1.8, dpi), int(pitch * 0.36)))
            for _ in range(len(col)):
                progressed = False
                for pos, q_idx in enumerate(col):
                    if q_idx in locked:
                        continue
                    has_up = pos > 0 and col[pos - 1] in locked
                    has_dn = pos + 1 < len(col) and col[pos + 1] in locked
                    if not (has_up or has_dn):
                        continue

                    if has_up and has_dn:
                        ux, uy = locked[col[pos - 1]]
                        dx_n, dy_n = locked[col[pos + 1]]
                        pred_dx = int(round((ux + dx_n) * 0.5))
                        pred_dy = int(round((uy + dy_n) * 0.5))
                    elif has_up:
                        ux, uy = locked[col[pos - 1]]
                        if pos >= 2 and col[pos - 2] in locked:
                            u2x, u2y = locked[col[pos - 2]]
                            step_x = max(-max_step_delta, min(max_step_delta, ux - u2x))
                            step_y = max(-max_step_delta, min(max_step_delta, uy - u2y))
                            pred_dx = int(round(ux + 0.75 * step_x))
                            pred_dy = int(round(uy + 0.75 * step_y))
                        else:
                            pred_dx, pred_dy = ux, uy
                    else:
                        dx_n, dy_n = locked[col[pos + 1]]
                        if pos + 2 < len(col) and col[pos + 2] in locked:
                            d2x, d2y = locked[col[pos + 2]]
                            step_x = max(-max_step_delta, min(max_step_delta, dx_n - d2x))
                            step_y = max(-max_step_delta, min(max_step_delta, dy_n - d2y))
                            pred_dx = int(round(dx_n + 0.75 * step_x))
                            pred_dy = int(round(dy_n + 0.75 * step_y))
                        else:
                            pred_dx, pred_dy = dx_n, dy_n

                    res = _probe_row(q_idx, pred_dx, pred_dy, prop_r)
                    if res is not None:
                        locked[q_idx] = res
                        progressed = True
                if not progressed:
                    break

        for col, pitch in zip(columns, col_pitches):
            _propagate_column(col, pitch)

        # 5. Pass C: Cross-column IDW seeding if an entire column failed Pass A
        if locked:
            for col, pitch in zip(columns, col_pitches):
                if any(q_idx in locked for q_idx in col):
                    continue
                prop_r = max(6, min(self._mm_to_px(2.2, dpi), int(pitch * 0.40)))
                for q_idx in col:
                    gx, gy = q_geoms[q_idx]["cx"], q_geoms[q_idx]["cy"]
                    w_sum, dx_sum, dy_sum = 0.0, 0.0, 0.0
                    for lk_idx, (ldx, ldy) in locked.items():
                        d2 = (gx - q_geoms[lk_idx]["cx"]) ** 2 + (gy - q_geoms[lk_idx]["cy"]) ** 2 + 1.0
                        w = 1.0 / d2
                        w_sum += w
                        dx_sum += w * ldx
                        dy_sum += w * ldy
                    if w_sum > 0:
                        res = _probe_row(q_idx, int(round(dx_sum / w_sum)), int(round(dy_sum / w_sum)), prop_r)
                        if res is not None:
                            locked[q_idx] = res
                if any(q_idx in locked for q_idx in col):
                    _propagate_column(col, pitch)

        # 6. Build final prior map (remaining unlocked rows smoothly inherit nearest locked neighbor)
        priors = dict(locked)
        for col in columns:
            for pos, q_idx in enumerate(col):
                if q_idx in priors:
                    continue
                # Find nearest locked row in the same column
                best_offset = None
                best_step = 9999
                for other_pos, other_idx in enumerate(col):
                    if other_idx in locked and abs(other_pos - pos) < best_step:
                        best_step = abs(other_pos - pos)
                        best_offset = locked[other_idx]
                if best_offset is not None:
                    priors[q_idx] = best_offset
                else:
                    priors[q_idx] = (0, 0)

        return priors, row_pitches, locked_hits

    def _extract_question_candidates(
        self, binary_image: np.ndarray, gray_image: np.ndarray,
        question_id: int, choices: list, dpi: int,
        filled_threshold: float = FILLED_THRESHOLD,
        empty_threshold: float = EMPTY_THRESHOLD,
        prior_offset: tuple = (0, 0),
        row_pitch_px: int = None,
        precomputed_centers: dict = None,
    ) -> dict:
        """Pass 1: Extract physical darkness, classical states, and candidate crops for one question."""
        darkness_values   = {}
        classical_results = {}   # raw OpenCV classification per choice
        bubble_crops      = {}   # raw gray crops per choice (for UI & AI)

        actual_centers = {}
        img_h, img_w = binary_image.shape[:2]
        k_sz = max(3, int(self._mm_to_px(0.4, dpi)) | 1)
        snap_kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k_sz, k_sz))

        prior_dx, prior_dy = int(prior_offset[0]), int(prior_offset[1])
        has_prior = (prior_dx != 0 or prior_dy != 0)
        base_snap_px = self._mm_to_px(1.8 if has_prior else 2.6, dpi)
        if row_pitch_px and row_pitch_px > 10:
            max_snap_px = max(6, min(base_snap_px, int(row_pitch_px * 0.42)))
        else:
            max_snap_px = base_snap_px
        consensus_tol_px_sq = self._mm_to_px(1.4, dpi) ** 2

        # ── Pass 1A: Elastic Row-Consensus Local Bubble Snapping ──────
        # Searches around elastic column prior using distanceTransform core centroids
        # (immune to stray pen-lift tails that otherwise shift boundingRect upward).
        row_meta = []
        matched_pts = []  # (expected_cx, dx, dy)
        for choice_data in choices:
            choice_label = choice_data["choice"]
            safe = choice_data.get("safe_region", choice_data.get("region", {}))
            bubble = choice_data.get("bubble_region", choice_data.get("region", {}))

            bx = self._mm_to_px(bubble.get("dx_mm", 0), dpi)
            by = self._mm_to_px(bubble.get("dy_mm", 0), dpi)
            bw = self._mm_to_px(bubble.get("width_mm", 0), dpi)
            bh = self._mm_to_px(bubble.get("height_mm", 0), dpi)

            expected_cx = bx + bw // 2
            expected_cy = by + bh // 2

            if precomputed_centers is not None and choice_label in precomputed_centers:
                cand_xy = precomputed_centers[choice_label]
            else:
                cand_xy = self._find_physical_bubble_center(
                    binary_image,
                    expected_cx + prior_dx,
                    expected_cy + prior_dy,
                    bw, bh,
                    max_snap_px,
                    snap_kernel,
                )

            if cand_xy is not None:
                matched_pts.append((expected_cx, cand_xy[0] - expected_cx, cand_xy[1] - expected_cy))

            row_meta.append((choice_label, safe, bw, bh, expected_cx, expected_cy, cand_xy))

        if matched_pts:
            med_dx = int(round(float(np.median([p[1] for p in matched_pts]))))
            med_dy = int(round(float(np.median([p[2] for p in matched_pts]))))
        else:
            med_dx, med_dy = prior_dx, prior_dy

        # Fit gentle linear tilt across row choices when >= 3 choices matched (handles slanted folds)
        tilt_slope_y = 0.0
        tilt_ref_x = 0.0
        if len(matched_pts) >= 3:
            m_xs = np.array([p[0] for p in matched_pts], dtype=np.float64)
            m_dys = np.array([p[2] for p in matched_pts], dtype=np.float64)
            x_var = float(np.var(m_xs))
            if x_var > 25.0:
                tilt_ref_x = float(np.mean(m_xs))
                raw_slope = float(np.mean((m_xs - tilt_ref_x) * (m_dys - float(np.mean(m_dys)))) / x_var)
                # Clamp slope to physically plausible paper tilt (<= 0.15 rad ~ 8.5 deg)
                tilt_slope_y = max(-0.15, min(0.15, raw_slope))

        # ── Pass 1B: Extract Darkness & Crops at Consensus-Snapped Centers ──
        for choice_label, safe, bw, bh, expected_cx, expected_cy, cand_xy in row_meta:
            row_dy_est = med_dy + int(round(tilt_slope_y * (expected_cx - tilt_ref_x))) if tilt_slope_y != 0.0 else med_dy
            cons_cx = max(bw // 2, min(img_w - bw // 2, expected_cx + med_dx))
            cons_cy = max(bh // 2, min(img_h - bh // 2, expected_cy + row_dy_est))
            if cand_xy is not None:
                err_sq = (cand_xy[0] - cons_cx) ** 2 + (cand_xy[1] - cons_cy) ** 2
                best_cx, best_cy = cand_xy if err_sq <= consensus_tol_px_sq else (cons_cx, cons_cy)
            else:
                best_cx, best_cy = cons_cx, cons_cy

            actual_centers[choice_label] = (best_cx, best_cy)

            # Refined bubble and safe regions centered on the snapped physical circle
            sw = self._mm_to_px(safe.get("width_mm", 0), dpi)
            sh = self._mm_to_px(safe.get("height_mm", 0), dpi)

            refined_bx = max(0, min(best_cx - bw // 2, img_w - bw))
            refined_by = max(0, min(best_cy - bh // 2, img_h - bh))
            refined_sx = max(0, min(best_cx - sw // 2, img_w - sw))
            refined_sy = max(0, min(best_cy - sh // 2, img_h - sh))

            # 1. First Pass: Pixel Density in Refined Safe Region
            best_darkness = 0.0
            for shift_x in (-2, 0, 2):
                for shift_y in (-2, 0, 2):
                    cur_x = max(0, min(refined_sx + shift_x, img_w - sw))
                    cur_y = max(0, min(refined_sy + shift_y, img_h - sh))
                    safe_roi = binary_image[cur_y:cur_y+sh, cur_x:cur_x+sw]
                    if safe_roi.size > 0:
                        cur_darkness = cv2.countNonZero(safe_roi) / safe_roi.size
                        if cur_darkness > best_darkness:
                            best_darkness = cur_darkness

            darkness = best_darkness
            darkness_values[choice_label] = round(darkness, 4)

            # Extract tight 1.0x ROI for physical OpenCV Otsu fill-ratio,
            # and 1.28x context crop for AI verifiers (YOLOv8 + ResNet CNN v5.1b) so the full
            # printed rim AND any protruding X-cancellation arms outside filled circles are visible
            # without touching adjacent neighbor bubbles (5.4mm vs 5.5mm pitch).
            bubble_gray_roi = gray_image[refined_by:refined_by+bh, refined_bx:refined_bx+bw]
            ctx_w = max(bw, int(round(bw * 1.28)))
            ctx_h = max(bh, int(round(bh * 1.28)))
            ctx_x = max(0, min(best_cx - ctx_w // 2, img_w - ctx_w))
            ctx_y = max(0, min(best_cy - ctx_h // 2, img_h - ctx_h))
            ai_ctx_roi = gray_image[ctx_y:ctx_y+ctx_h, ctx_x:ctx_x+ctx_w]
            if ai_ctx_roi.size > 0:
                bubble_crops[choice_label] = ai_ctx_roi
            elif bubble_gray_roi.size > 0:
                bubble_crops[choice_label] = bubble_gray_roi

            # 2. Otsu fill-ratio on the full bubble bounding box
            if darkness > 0.06 and bubble_gray_roi.size > 0:
                _, bubble_otsu = cv2.threshold(
                    bubble_gray_roi, 0, 255,
                    cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
                fill_ratio = cv2.countNonZero(bubble_otsu) / bubble_otsu.size

                if fill_ratio > filled_threshold or darkness >= filled_threshold:
                    classical_results[choice_label] = "filled"
                elif fill_ratio < empty_threshold and darkness < empty_threshold:
                    classical_results[choice_label] = "empty"
                else:
                    # Ambiguous zone — use safe-region darkness to distinguish
                    if darkness > INK_DARK_THR:
                        classical_results[choice_label] = "crossed"
                    else:
                        classical_results[choice_label] = "erased"
            else:
                classical_results[choice_label] = "empty"

        # Only send candidates with potential ink to AI verifier to ensure fast processing
        crops_for_ai = {
            k: v for k, v in bubble_crops.items()
            if darkness_values.get(k, 0) > 0.06 or classical_results.get(k) != "empty"
        }

        return {
            "question_id": question_id,
            "darkness_values": darkness_values,
            "classical_results": classical_results,
            "bubble_crops": bubble_crops,
            "crops_for_ai": crops_for_ai,
            "actual_centers": actual_centers,
        }

    def prepare_sheet_candidates(self, input_data: dict, context: dict = None) -> dict:
        """
        CPU-only Stage (Producer): Performs fiducial alignment, adaptive thresholding,
        elastic bubble snapping, and baseline-relative Smart Gating WITHOUT touching GPU.
        Returns a self-contained bundle ready for cross-sheet GPU mega-batching.
        """
        from omr.telemetry import StageTimer

        preloaded_img = input_data.get("image")
        image_path = input_data.get("image_path")
        template_raw = (context or {}).get("template", {})
        template = template_raw.model_dump() if hasattr(template_raw, "model_dump") else (template_raw if isinstance(template_raw, dict) else {})
        answer_key = (context or {}).get("answer_key", {})
        mcq_questions = template.get("mcq_questions", [])
        if not mcq_questions:
            return {"status": "skipped", "sheet_ai_crops": [], "sheet_ai_refs": []}

        image = preloaded_img if preloaded_img is not None else cv2.imread(image_path)
        if image is None:
            raise ValueError(f"Failed to load image: {image_path}")

        img_h, img_w = image.shape[:2]
        paper_size = str(template.get("paper_size", "A5")).upper()
        pw_mm = (297.0 if img_w >= img_h else 210.0) if "A4" in paper_size else (210.0 if img_w >= img_h else 148.5)
        calc_dpi = int(round(img_w / (pw_mm / MM_TO_INCH)))
        ctx_dpi = (context or {}).get("dpi")
        if template.get("source_type") == "external_calibrated":
            scan_dpi = int(ctx_dpi or template.get("expected_scan_dpi", 254))
        elif ctx_dpi and abs(ctx_dpi - calc_dpi) < 0.15 * calc_dpi:
            scan_dpi = ctx_dpi
        elif 72 <= calc_dpi <= 2400:
            scan_dpi = calc_dpi
        else:
            scan_dpi = template.get("expected_scan_dpi", 300)

        timer = StageTimer()
        pre_aligned = input_data.get("aligned_image")
        if pre_aligned is not None:
            image = pre_aligned
            timer.add("alignment_ms", float(input_data.get("pre_alignment_ms") or 0.0))
        else:
            with timer.stage("alignment_ms"):
                image = self._align_image(image, template, scan_dpi)

        with timer.stage("crop_ms"):
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if len(image.shape) == 3 else image.copy()
            block_size = max(min(int(scan_dpi / 3.5) | 1, 151), 31)
            binary = cv2.adaptiveThreshold(
                gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, block_size, 8
            )
            detection_cfg = template.get("detection") or template.get("template_data", {}).get("detection", {}) or {}
            thresholds_cfg = detection_cfg.get("thresholds", {}) or {}
            filled_threshold = float(thresholds_cfg.get("filled_min", FILLED_THRESHOLD * 100)) / 100.0 if thresholds_cfg.get("filled_min") else FILLED_THRESHOLD
            empty_threshold = float(thresholds_cfg.get("empty_max", EMPTY_THRESHOLD * 100)) / 100.0 if thresholds_cfg.get("empty_max") else EMPTY_THRESHOLD
            enable_ai_verification = detection_cfg.get("ai_verification", True)

            row_prior_offsets, row_pitches, precomputed_hits = self._compute_sheet_elastic_offsets(
                binary, mcq_questions, scan_dpi
            )
            extracted_list = []
            for q_idx, q in enumerate(mcq_questions):
                extracted = self._extract_question_candidates(
                    binary, gray, q["question_id"], q.get("choices", []), scan_dpi,
                    filled_threshold=filled_threshold,
                    empty_threshold=empty_threshold,
                    prior_offset=row_prior_offsets.get(q_idx, (0, 0)),
                    row_pitch_px=row_pitches.get(q_idx),
                    precomputed_centers=precomputed_hits.get(q_idx),
                )
                extracted_list.append(extracted)

            sheet_ai_refs, sheet_ai_crops = (
                self._select_sheet_ai_candidates_baseline_gated(extracted_list)
                if (enable_ai_verification and extracted_list)
                else ([], [])
            )

        return {
            "status": "ready",
            "template": template,
            "answer_key": answer_key,
            "mcq_questions": mcq_questions,
            "extracted_list": extracted_list,
            "sheet_ai_refs": sheet_ai_refs,
            "sheet_ai_crops": sheet_ai_crops,
            "gray": gray,
            "aligned_image": image,
            "scan_dpi": scan_dpi,
            "filled_threshold": filled_threshold,
            "empty_threshold": empty_threshold,
            "include_crops_mode": (context or {}).get("include_choice_crops", "review_only"),
            "timer": timer,
        }

    def finalize_sheet_from_ai_preds(self, prep: dict, batch_preds: list, ai_ms: float = 0.0) -> EngineResult:
        """
        Post-GPU Stage: Combines cross-sheet GPU batch predictions with physical safeguards
        and decision matrix to produce the exact same EngineResult as `_process`.
        """
        timer = prep["timer"]
        timer.add("ai_inference_ms", ai_ms)
        mcq_questions = prep["mcq_questions"]
        extracted_list = prep["extracted_list"]
        sheet_ai_refs = prep["sheet_ai_refs"]
        answer_key = prep["answer_key"]
        template = prep["template"]
        gray = prep["gray"]
        scan_dpi = prep["scan_dpi"]

        ai_predictions_by_q = [{} for _ in mcq_questions]
        for (q_idx, ch_key), pred in zip(sheet_ai_refs, batch_preds):
            ai_predictions_by_q[q_idx][ch_key] = pred

        mcq_answers = answer_key.get("mcq_answers", {})
        marks_by_q = answer_key.get("marks_by_question", {})
        marks_per_q = float(answer_key.get("mcq_marks_per_question", 1))

        with timer.stage("decision_ms"):
            question_results = []
            total_correct = 0
            total_answered = 0
            total_ambiguous = 0
            confidences = []

            for q_idx, (q, extracted) in enumerate(zip(mcq_questions, extracted_list)):
                q_result = self._finalize_question_result(
                    extracted=extracted,
                    raw_ai_preds=ai_predictions_by_q[q_idx],
                    choices=q.get("choices", []),
                    answer_key=mcq_answers,
                    marks_per_q=marks_per_q,
                    marks_by_q=marks_by_q,
                    filled_threshold=prep["filled_threshold"],
                    empty_threshold=prep["empty_threshold"],
                    include_choice_crops=prep["include_crops_mode"],
                )
                question_results.append(q_result)
                if q_result["is_correct"]:
                    total_correct += 1
                if q_result["marked_choice"]:
                    total_answered += 1
                if q_result["bubble_state"] == "ambiguous":
                    total_ambiguous += 1
                confidences.append(q_result["final_confidence"])

            avg_confidence = sum(confidences) / len(confidences) if confidences else 0.0
            if total_ambiguous > 0:
                avg_confidence = max(avg_confidence - min(total_ambiguous * 0.05, 0.3), 0.0)
            total_score = round(sum(q.get("marks_awarded", 0.0) for q in question_results), 2)
            max_score = round(sum(q.get("max_mark", marks_per_q) for q in question_results), 2)

            admin_status = {"has_admin_flag": False, "active_flags": [], "details": {}}
            admin_bubbles_cfg = template.get("admin_status_bubbles")
            if not admin_bubbles_cfg and "A5" in str(template.get("paper_size", "")).upper() and len(mcq_questions) in (40, 50, 60):
                from omr.services.external_calibrator import get_internal_rtl_admin_bubbles
                admin_bubbles_cfg = get_internal_rtl_admin_bubbles()
            if admin_bubbles_cfg:
                from omr.services.external_calibrator import detect_admin_status_bubbles
                admin_status = detect_admin_status_bubbles(gray, admin_bubbles_cfg, scan_dpi)

        t_dict = timer.to_dict()
        t_dict["grid_and_ai_ms"] = round(
            t_dict.get("crop_ms", 0.0) + t_dict.get("ai_inference_ms", 0.0) + t_dict.get("decision_ms", 0.0), 2
        )
        return EngineResult(
            engine_name=self.engine_name,
            status="success",
            confidence=round(avg_confidence, 4),
            data={
                "answers": {q["question_id"]: q["marked_choice"] for q in question_results},
                "ambiguous_bubbles": [q["question_id"] for q in question_results if q["bubble_state"] == "ambiguous"],
                "questions": question_results,
                "total_questions": len(mcq_questions),
                "total_score": total_score,
                "max_score": max_score,
                "ambiguous_count": total_ambiguous,
                "detected_dpi": scan_dpi,
                "crops_sent_to_ai": len(prep["sheet_ai_crops"]),
                "admin_status": admin_status,
                "aligned_image": prep["aligned_image"],
                "timings": t_dict,
            },
            provider_used="opencv",
        )

    def _select_sheet_ai_candidates_baseline_gated(
        self,
        extracted_list: list,
        *,
        darkness_delta_thr: float = 0.040,
        annulus_delta_thr: float = 0.040,
        exterior_delta_thr: float = 0.055,
    ):
        """
        Baseline-relative Smart Gating across an entire sheet.
        Calibrated on 1,532 real multi-layout Yemeni exam bubbles with 0 False Negatives
        (minimum safety margin >= 2.2x on crossed, 2.7x on filled, 4.4x on half_filled).
        """
        from collections import defaultdict

        mask_cache = {}
        by_symbol_d = defaultdict(list)
        by_symbol_a = defaultdict(list)
        by_symbol_e = defaultdict(list)
        per_q_feats = []

        for ext in extracted_list:
            q_feats = {}
            d_vals = ext["darkness_values"]
            for ch_key, crop in ext["bubble_crops"].items():
                d_val = float(d_vals.get(ch_key, 0.0))
                h, w = crop.shape[:2]
                if h >= 12 and w >= 12:
                    m_key = (h, w)
                    masks = mask_cache.get(m_key)
                    if masks is None:
                        cy, cx = (h - 1) / 2.0, (w - 1) / 2.0
                        r_bub = min(h, w) / (2.0 * 1.28)
                        yy, xx = np.ogrid[:h, :w]
                        rr = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / max(r_bub, 1.0)
                        masks = ((rr >= 0.44) & (rr <= 0.78), (rr >= 1.08) & (rr <= 1.27))
                        mask_cache[m_key] = masks
                    ann_mask, ext_mask = masks
                    sub_crop = crop[::2, ::2] if h > 40 else crop
                    bg = max(float(np.percentile(sub_crop, 90)), 60.0)
                    thr_drop = max(28.0, 0.16 * bg)
                    ink_mask = (bg - crop.astype(np.float32)) >= thr_drop
                    ann_ink = float(np.mean(ink_mask[ann_mask])) if np.any(ann_mask) else 0.0
                    ext_ink = float(np.mean(ink_mask[ext_mask])) if np.any(ext_mask) else 0.0
                else:
                    ann_ink, ext_ink = 0.0, 0.0

                q_feats[ch_key] = (d_val, ann_ink, ext_ink)
                by_symbol_d[ch_key].append(d_val)
                by_symbol_a[ch_key].append(ann_ink)
                by_symbol_e[ch_key].append(ext_ink)
            per_q_feats.append(q_feats)

        all_d = [v for vals in by_symbol_d.values() for v in vals]
        if len(all_d) < 8:
            # Tiny/single-question fallback: send all classical candidates safely
            refs, crops = [], []
            for q_idx, ext in enumerate(extracted_list):
                for ch_key, crop_img in ext["crops_for_ai"].items():
                    refs.append((q_idx, ch_key))
                    crops.append(crop_img)
            return refs, crops

        all_a = [v for vals in by_symbol_a.values() for v in vals]
        all_e = [v for vals in by_symbol_e.values() for v in vals]
        floor_d = float(np.percentile(all_d, 15))
        floor_a = float(np.percentile(all_a, 15))
        floor_e = float(np.percentile(all_e, 15))

        base_d = {k: min(float(np.percentile(v, 25)), floor_d + 0.08) for k, v in by_symbol_d.items()}
        base_a = {k: min(float(np.percentile(v, 25)), floor_a + 0.06) for k, v in by_symbol_a.items()}
        base_e = {k: min(float(np.percentile(v, 25)), floor_e + 0.08) for k, v in by_symbol_e.items()}

        sheet_ai_refs = []
        sheet_ai_crops = []
        for q_idx, (ext, q_feats) in enumerate(zip(extracted_list, per_q_feats)):
            gated_for_q = {}
            for ch_key, (d_val, ann_ink, ext_ink) in q_feats.items():
                has_student_ink = (
                    (d_val - base_d[ch_key]) >= darkness_delta_thr
                    or (ann_ink - base_a[ch_key]) >= annulus_delta_thr
                    or (ext_ink - base_e[ch_key]) >= exterior_delta_thr
                )
                if has_student_ink:
                    crop_img = ext["bubble_crops"][ch_key]
                    gated_for_q[ch_key] = crop_img
                    sheet_ai_refs.append((q_idx, ch_key))
                    sheet_ai_crops.append(crop_img)
                else:
                    # Confirmed bare printed glyph baseline: prevent Otsu glyph noise from lingering as erased/crossed
                    ext["classical_results"][ch_key] = "empty"
            ext["crops_for_ai"] = gated_for_q

        return sheet_ai_refs, sheet_ai_crops

    def _finalize_question_result(
        self,
        extracted: dict,
        raw_ai_preds: dict,
        choices: list,
        answer_key: dict,
        marks_per_q: float,
        marks_by_q: dict = None,
        filled_threshold: float = FILLED_THRESHOLD,
        empty_threshold: float = EMPTY_THRESHOLD,
        include_choice_crops: str = "review_only",
    ) -> dict:
        """Pass 3: Apply physical ink safeguards, evaluate formal decision matrix, and format output."""
        question_id       = extracted["question_id"]
        darkness_values   = extracted["darkness_values"]
        classical_results = extracted["classical_results"]
        bubble_crops      = extracted["bubble_crops"]
        actual_centers    = extracted["actual_centers"]

        ai_results   = dict(classical_results)
        ai_conf_data = {}

        for key, pred in (raw_ai_preds or {}).items():
            classical_lbl = classical_results.get(key, "empty")
            d_val = darkness_values.get(key, 0.0)
            pred_lbl = pred.get("label", "empty")
            pred_conf = float(pred.get("confidence", 0.0))

            # Safeguard 1: If AI returned unknown/failed or low confidence, anchor to physical ink density
            if pred_lbl in ["unknown", "unclassified"] or pred_conf < 0.25:
                if d_val >= filled_threshold:
                    ai_lbl = "filled"
                    pred["label"] = "filled"
                    pred["confidence"] = max(0.85, round(min(0.99, d_val * 2.5), 2))
                elif d_val <= empty_threshold:
                    ai_lbl = "empty"
                    pred["label"] = "empty"
                    pred["confidence"] = 0.95
                else:
                    ai_lbl = classical_lbl
                    pred["label"] = classical_lbl
                    pred["confidence"] = 0.70
            # Safeguard 2: Never downgrade a high-density ink bubble (>=filled_threshold) to empty
            elif d_val >= filled_threshold and pred_lbl == "empty":
                ai_lbl = classical_lbl if classical_lbl != "empty" else "filled"
                pred["confidence"] = max(pred_conf, 0.85)
            # Safeguard 3: Never upgrade a clean white bubble (<=empty_threshold) to filled,
            # and only suppress 'crossed' if ink is bare paper (<0.18) or low confidence (<0.72)
            # so thin pen checkmarks ✓ / slashes (darkness ~0.22-0.28, CNN crossed >=85%) are preserved!
            elif (
                (d_val <= empty_threshold and pred_lbl == "filled")
                or (pred_lbl == "crossed" and (d_val < 0.18 or (d_val <= empty_threshold and pred_conf < 0.72)))
            ):
                ai_lbl = "empty"
                pred["confidence"] = 0.95
            # Safeguard 4: Reject ultra-low-confidence (<50%) YOLO "filled" noise on low-ink empty printed letters
            elif d_val < 0.40 and pred_lbl == "filled" and pred_conf < 0.50:
                ai_lbl = "empty"
                pred["confidence"] = 0.90
            else:
                ai_lbl = pred_lbl

            ai_results[key]   = ai_lbl
            ai_conf_data[key] = pred
            if ai_lbl != classical_lbl:
                logger.debug(
                    f"  [AI] Q{question_id} {key}: "
                    f"{classical_lbl} → {ai_lbl} "
                    f"({pred['confidence']:.0%})"
                )

        from omr.providers.decision_matrix import evaluate_question_bubbles

        vis_confs = {k: pred.get("confidence", 1.0) for k, pred in ai_conf_data.items()}
        dec_res = evaluate_question_bubbles(
            choice_states=ai_results,
            vision_confidences=vis_confs,
            darkness_values=darkness_values,
            roi_valid=True
        )

        candidate_choice    = dec_res.candidate_choice
        final_marked_choice = dec_res.final_marked_choice
        marked_choice       = final_marked_choice  # backward compat: None if needs_review
        bubble_state        = dec_res.bubble_state
        final_confidence    = dec_res.vision_confidence
        decision_confidence = dec_res.decision_confidence
        needs_review        = dec_res.needs_review
        review_priority     = dec_res.review_priority
        reason_code         = dec_res.reason_code

        correct_choice = answer_key.get(str(question_id)) or answer_key.get(int(question_id))
        if final_marked_choice and correct_choice:
            is_correct = (normalize_choice(final_marked_choice) == normalize_choice(correct_choice))
        elif final_marked_choice:
            is_correct = False
        else:
            is_correct = None

        q_weight = float(marks_by_q.get(str(question_id), marks_by_q.get(int(question_id), marks_per_q))) if marks_by_q else marks_per_q
        marks_awarded = q_weight if (is_correct is True) else 0.0

        # Encode base64 PNG crops ONLY when requested or when human review is required
        choice_crops_b64 = {}
        should_encode = (
            include_choice_crops == "all"
            or (include_choice_crops == "review_only" and needs_review)
        )
        if should_encode:
            import base64
            for ch_key, crop_img in bubble_crops.items():
                if crop_img is not None and crop_img.size > 0:
                    _, buf = cv2.imencode('.png', crop_img)
                    choice_crops_b64[ch_key] = "data:image/png;base64," + base64.b64encode(buf).decode()

        return {
            "question_id":         question_id,
            "choices":             [c["choice"] for c in choices],
            "marked_choice":       marked_choice,
            "candidate_choice":    candidate_choice,
            "final_marked_choice": final_marked_choice,
            "all_marked_choices":  [lbl for lbl, st in ai_results.items() if st in ("filled", "half_filled")],
            "correct_choice":      correct_choice,
            "is_correct":          is_correct,
            "marks_awarded":       round(marks_awarded, 2),
            "max_mark":            round(q_weight, 2),
            "bubble_state":        bubble_state,
            "choice_confidences":  darkness_values,
            "ai_results":          ai_results,
            "ai_confidence":       ai_conf_data,
            "choice_crops":        choice_crops_b64,
            "actual_centers":      actual_centers,
            "final_confidence":    round(final_confidence, 4),
            "decision_confidence": round(decision_confidence, 4),
            "needs_review":        needs_review,
            "review_priority":     review_priority,
            "reason_code":         reason_code,
        }

    def _process_question(
        self, binary_image: np.ndarray, gray_image: np.ndarray,
        question_id: int, choices: list, answer_key: dict, marks_per_q: float, dpi: int,
        filled_threshold: float = FILLED_THRESHOLD,
        empty_threshold: float = EMPTY_THRESHOLD,
        enable_ai_verification: bool = True,
        marks_by_q: dict = None
    ) -> dict:
        """Backward-compatible single-question wrapper delegating to the shared pipeline helpers."""
        extracted = self._extract_question_candidates(
            binary_image, gray_image, question_id, choices, dpi,
            filled_threshold=filled_threshold,
            empty_threshold=empty_threshold,
        )
        raw_ai_preds = {}
        if enable_ai_verification and extracted["crops_for_ai"]:
            keys = list(extracted["crops_for_ai"].keys())
            preds = self.ai_verifier.predict_batch([extracted["crops_for_ai"][k] for k in keys])
            raw_ai_preds = dict(zip(keys, preds))

        return self._finalize_question_result(
            extracted=extracted,
            raw_ai_preds=raw_ai_preds,
            choices=choices,
            answer_key=answer_key,
            marks_per_q=marks_per_q,
            marks_by_q=marks_by_q,
            filled_threshold=filled_threshold,
            empty_threshold=empty_threshold,
            include_choice_crops="all",
        )
