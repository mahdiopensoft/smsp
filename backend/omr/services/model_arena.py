"""
model_arena.py — Raw Side-by-Side AI Model Comparison Lab (Developer Diagnostics)
================================================================================
Pure read-only evaluation workbench that runs:
  1. Classical OpenCV Physics (raw darkness % & Otsu label)
  2. Master Unified YOLOv8 RAW (master_omr_yolo.pt — zero safeguards, zero CNN fallback)
  3. Certified ResNet CNN v5.1b RAW (omr_bubble_cnn_v2.pt — raw 5-class softmax + Grad-CAM)
on the EXACT SAME bubble crops and returns the exact visual inputs each model saw.

Strictly isolated from production grading logic and telemetry counters.
"""

from __future__ import annotations

import base64
import time
from typing import Any, Dict, List, Optional

import cv2
import numpy as np


def _encode_png_b64(img: np.ndarray, upscale_to: int = 96) -> str:
    """Encode a crop or heatmap to crisp base64 PNG for developer inspection."""
    if img is None or img.size == 0:
        return ""
    out = img
    if out.dtype != np.uint8:
        out = np.clip(out * 255.0 if out.max() <= 1.05 else out, 0, 255).astype(np.uint8)
    h, w = out.shape[:2]
    if upscale_to and max(h, w) < upscale_to:
        scale = upscale_to / float(max(1, max(h, w)))
        out = cv2.resize(out, (max(1, int(round(w * scale))), max(1, int(round(h * scale)))), interpolation=cv2.INTER_NEAREST)
    ok, buf = cv2.imencode(".png", out)
    if not ok:
        return ""
    return "data:image/png;base64," + base64.b64encode(buf.tobytes()).decode("ascii")


def _compute_crop_darkness(gray_crop: np.ndarray) -> Dict[str, Any]:
    """Raw physical darkness + Otsu fill ratio on a single grayscale bubble crop."""
    if gray_crop is None or gray_crop.size == 0:
        return {"darkness_pct": 0.0, "otsu_fill_pct": 0.0, "classical_label": "empty"}
    g = cv2.cvtColor(gray_crop, cv2.COLOR_BGR2GRAY) if gray_crop.ndim == 3 else gray_crop
    h, w = g.shape[:2]
    # Center safe inner 70% darkness
    y0, y1 = int(h * 0.15), max(int(h * 0.15) + 1, int(h * 0.85))
    x0, x1 = int(w * 0.15), max(int(w * 0.15) + 1, int(w * 0.85))
    inner = g[y0:y1, x0:x1]
    _, otsu_full = cv2.threshold(g, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    # Guard against uniform blank crops where Otsu splits noise
    if float(np.std(g)) < 12.0:
        fill_ratio = 0.0
        inner_dark = 0.0
    else:
        fill_ratio = float(cv2.countNonZero(otsu_full)) / float(max(1, otsu_full.size))
        inner_bin = otsu_full[y0:y1, x0:x1]
        inner_dark = float(cv2.countNonZero(inner_bin)) / float(max(1, inner_bin.size))

    if fill_ratio >= 0.55:
        lbl = "filled"
    elif fill_ratio <= 0.28:
        lbl = "empty"
    else:
        lbl = "ambiguous"

    return {
        "darkness_pct": round(inner_dark * 100.0, 1),
        "otsu_fill_pct": round(fill_ratio * 100.0, 1),
        "classical_label": lbl,
    }


def _normalize_label_for_agreement(lbl: str) -> str:
    """Group strictly by raw label string for transparent disagreement reporting."""
    return str(lbl or "unknown").strip().lower()


def _resolve_raw_question_choice(choices_entries: List[Dict[str, Any]], model_key: str) -> Dict[str, Any]:
    """
    Determine what a single model would pick on a question ALL BY ITSELF
    (zero safeguards, zero arbitration — pure raw behavior).
    """
    filled = []
    crossed = []
    partial = []
    for entry in choices_entries:
        m = entry[model_key]
        raw_lbl = str(m.get("raw_label") or m.get("label") or "empty").lower()
        conf = float(m.get("raw_conf_pct", 0.0))
        if raw_lbl == "filled":
            filled.append((entry["choice"], conf))
        elif raw_lbl == "crossed":
            crossed.append((entry["choice"], conf))
        elif raw_lbl in ("half_filled", "erased", "ambiguous"):
            partial.append((entry["choice"], raw_lbl, conf))

    if len(filled) == 1:
        return {"selected": filled[0][0], "status": "single", "detail": f"{filled[0][0]} ({filled[0][1]}%)"}
    if len(filled) > 1:
        joined = "+".join(c for c, _ in filled)
        return {"selected": joined, "status": "multi", "detail": f"متعدد ({joined})"}
    if crossed:
        joined = ",".join(c for c, _ in crossed)
        return {"selected": None, "status": "crossed", "detail": f"مشطوب ({joined})"}
    if partial:
        joined = ",".join(f"{c}:{st}" for c, st, _ in partial)
        return {"selected": None, "status": "partial", "detail": joined}
    return {"selected": None, "status": "blank", "detail": "فارغ"}


def run_raw_model_comparison(
    *,
    mode: str = "sheet",
    sheet_image: Optional[np.ndarray] = None,
    direct_crops: Optional[List[Dict[str, Any]]] = None,
    template_manifest: Optional[Dict[str, Any]] = None,
    scope: str = "all",
    include_gradcam: str = "disagreements",
) -> Dict[str, Any]:
    """
    Execute pure raw A/B comparison of YOLOv8 vs ResNet CNN v5.1b vs Classical OpenCV.

    Parameters
    ----------
    mode : 'sheet' | 'crops'
    sheet_image : BGR numpy array when mode == 'sheet'
    direct_crops : list of {'name': str, 'image': np.ndarray} when mode == 'crops'
    template_manifest : calibrated OMR template dict (defaults to official Yemen Ministry 50Q)
    scope : 'all' (every single bubble on the sheet) | 'ink_only' (darkness >= 22%)
    include_gradcam : 'none' | 'disagreements' | 'all'
    """
    from omr.providers.ai_verification import get_ai_verifier
    from omr.providers.opencv_omr import OpenCVOMREngine
    from omr.rendering import encode_display_jpeg
    from omr.services.external_calibrator import get_yemen_ministry_50q_ltr_preset

    verifier = get_ai_verifier()
    yolo = verifier.yolo_verifier if verifier.is_yolo_ready else None
    cnn_ready = bool(verifier.is_cnn_ready)

    items_meta: List[Dict[str, Any]] = []
    crops_gray: List[np.ndarray] = []
    aligned_preview_b64 = ""
    aligned_bgr: Optional[np.ndarray] = None
    alignment_ms = 0.0

    # ── 1. Extract exact bubble crops ────────────────────────────────────────
    if mode == "crops":
        for idx, item in enumerate(direct_crops or []):
            img = item["image"]
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if img.ndim == 3 else img
            phys = _compute_crop_darkness(gray)
            crops_gray.append(gray)
            items_meta.append({
                "id": f"CROP_{idx + 1}",
                "question_id": idx + 1,
                "choice": item.get("name") or f"صورة #{idx + 1}",
                "darkness_pct": phys["darkness_pct"],
                "otsu_fill_pct": phys["otsu_fill_pct"],
                "classical_label": phys["classical_label"],
            })
    else:
        if sheet_image is None:
            raise ValueError("sheet_image is required for mode='sheet'")
        manifest = template_manifest or get_yemen_ministry_50q_ltr_preset()
        dpi = int(manifest.get("expected_scan_dpi", 254))
        eng = OpenCVOMREngine()

        t_align = time.perf_counter()
        aligned = eng._align_image(sheet_image, manifest, dpi)
        alignment_ms = round((time.perf_counter() - t_align) * 1000.0, 1)
        aligned_bgr = aligned if aligned.ndim == 3 else cv2.cvtColor(aligned, cv2.COLOR_GRAY2BGR)

        gray_sheet = cv2.cvtColor(aligned, cv2.COLOR_BGR2GRAY) if aligned.ndim == 3 else aligned
        block_size = max(31, min(int(dpi / 3.5) | 1, 151))
        binary_sheet = cv2.adaptiveThreshold(
            gray_sheet, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, block_size, 8
        )

        jpg = encode_display_jpeg(aligned, max_dim=1400, quality=84)
        aligned_preview_b64 = "data:image/jpeg;base64," + base64.b64encode(jpg).decode("ascii")
        px_per_mm = float(dpi) / 25.4

        mcq_questions = manifest.get("mcq_questions", [])
        row_prior_offsets, row_pitches, precomputed_hits = eng._compute_sheet_elastic_offsets(
            binary_sheet, mcq_questions, dpi
        )

        for q_idx, q in enumerate(mcq_questions):
            qid = int(q["question_id"])
            extracted = eng._extract_question_candidates(
                binary_sheet,
                gray_sheet,
                qid,
                q.get("choices", []),
                dpi,
                prior_offset=row_prior_offsets.get(q_idx, (0, 0)),
                row_pitch_px=row_pitches.get(q_idx),
                precomputed_centers=precomputed_hits.get(q_idx),
            )
            actual_centers = extracted.get("actual_centers") or {}
            for ch_idx, ch in enumerate(q.get("choices", [])):
                ch_lbl = str(ch["choice"])
                crop = extracted["bubble_crops"].get(ch_lbl)
                if crop is None or crop.size == 0:
                    continue
                dark_pct = round(float(extracted["darkness_values"].get(ch_lbl, 0.0)) * 100.0, 1)
                # Honest physical density label (avoids mislabeling bold printed Arabic 'ص' at ~26% as 'crossed')
                if dark_pct >= 48.0:
                    cls_lbl = "filled"
                elif dark_pct <= 28.0:
                    cls_lbl = "empty"
                else:
                    cls_lbl = "ambiguous"
                if scope == "ink_only" and dark_pct < 22.0 and cls_lbl == "empty":
                    continue
                bb = ch.get("bubble_region", {})
                r_px = max(8, int(round((bb.get("width_mm", 4.4) / 2.0) * px_per_mm)))
                snap = actual_centers.get(ch_lbl)
                if isinstance(snap, (list, tuple)) and len(snap) == 2:
                    cx_px, cy_px = int(snap[0]), int(snap[1])
                else:
                    cx_px = int(round((bb.get("dx_mm", 0.0) + bb.get("width_mm", 4.4) / 2.0) * px_per_mm))
                    cy_px = int(round((bb.get("dy_mm", 0.0) + bb.get("height_mm", 4.4) / 2.0) * px_per_mm))
                crops_gray.append(crop)
                items_meta.append({
                    "id": f"Q{qid}_{ch_lbl}",
                    "question_id": qid,
                    "choice": ch_lbl,
                    "choice_idx": ch_idx,
                    "center_px": [cx_px, cy_px],
                    "radius_px": r_px,
                    "darkness_pct": dark_pct,
                    "otsu_fill_pct": dark_pct,
                    "classical_label": cls_lbl,
                })

    # ── 2. Run YOLOv8 RAW independently (ZERO safeguards, ZERO CNN fallback) ─
    yolo_ms = 0.0
    yolo_preds: List[Dict[str, Any]] = []
    if yolo is not None and crops_gray:
        t0 = time.perf_counter()
        yolo_preds = yolo.predict_batch(crops_gray)
        yolo_ms = round((time.perf_counter() - t0) * 1000.0, 1)
    else:
        yolo_preds = [
            {"label": "unavailable", "raw_prediction": "unavailable", "raw_confidence": 0.0, "confidence": 0.0, "distribution": {}, "detection_succeeded": False, "review_reasons": ["YOLO_NOT_LOADED"]}
            for _ in crops_gray
        ]

    # ── 3. Run ResNet CNN v4 RAW independently (ZERO YOLO, ZERO safeguards) ──
    cnn_ms = 0.0
    cnn_preds: List[Dict[str, Any]] = []
    if cnn_ready and crops_gray:
        t0 = time.perf_counter()
        cnn_preds = verifier._predict_batch_cnn(crops_gray)
        cnn_ms = round((time.perf_counter() - t0) * 1000.0, 1)
    else:
        cnn_preds = [
            {"label": "unavailable", "raw_prediction": "unavailable", "raw_confidence": 0.0, "confidence": 0.0, "distribution": {}, "entropy": 0.0, "review_reasons": ["CNN_NOT_LOADED"]}
            for _ in crops_gray
        ]

    # ── 4. Assemble exact visual crops + raw verdicts + disagreement audit ───
    bubbles_out: List[Dict[str, Any]] = []
    yolo_class_counts: Dict[str, int] = {}
    cnn_class_counts: Dict[str, int] = {}
    agree_count = 0
    disagree_count = 0
    yolo_confs: List[float] = []
    cnn_confs: List[float] = []

    for idx, (meta, crop, yp, cp) in enumerate(zip(items_meta, crops_gray, yolo_preds, cnn_preds)):
        y_raw_lbl = str(yp.get("raw_prediction") or yp.get("label") or "unknown")
        y_raw_conf = round(float(yp.get("raw_confidence", yp.get("confidence", 0.0))) * 100.0, 1)
        y_det_ok = bool(yp.get("detection_succeeded", True))
        if not y_det_ok:
            y_raw_lbl = "no_detection"

        c_raw_lbl = str(cp.get("raw_prediction") or cp.get("label") or "unknown")
        c_raw_conf = round(float(cp.get("raw_confidence", cp.get("confidence", 0.0))) * 100.0, 1)
        c_policy_lbl = str(cp.get("label") or c_raw_lbl)

        yolo_class_counts[y_raw_lbl] = yolo_class_counts.get(y_raw_lbl, 0) + 1
        cnn_class_counts[c_raw_lbl] = cnn_class_counts.get(c_raw_lbl, 0) + 1
        yolo_confs.append(y_raw_conf)
        cnn_confs.append(c_raw_conf)

        disagrees = _normalize_label_for_agreement(y_raw_lbl) != _normalize_label_for_agreement(c_raw_lbl)
        if disagrees:
            disagree_count += 1
        else:
            agree_count += 1

        # Encode exact images each model actually saw
        crop_b64 = _encode_png_b64(crop, upscale_to=96)

        yolo_input_b64 = ""
        if yolo is not None:
            ok, bgr_crop, _ = yolo._validate_crop_input(crop)
            if ok and bgr_crop is not None:
                padded = yolo._prepare_crop(bgr_crop)
                yolo_input_b64 = _encode_png_b64(padded, upscale_to=96)

        cnn_input_b64 = ""
        gradcam_b64 = ""
        if cnn_ready:
            try:
                norm48 = verifier.normalizer.normalize(crop)
                cnn_input_b64 = _encode_png_b64(norm48, upscale_to=96)
                want_cam = (
                    include_gradcam == "all"
                    or mode == "crops"
                    or (include_gradcam == "disagreements" and disagrees)
                )
                if want_cam:
                    cam_bgr = verifier.gradcam_overlay(crop)
                    gradcam_b64 = _encode_png_b64(cam_bgr, upscale_to=96)
            except Exception:
                pass

        bubbles_out.append({
            "index": idx,
            "id": meta["id"],
            "question_id": meta["question_id"],
            "choice": meta["choice"],
            "choice_idx": meta.get("choice_idx", 0),
            "center_px": meta.get("center_px"),
            "radius_px": meta.get("radius_px", 20),
            "disagrees": disagrees,
            "images": {
                "raw_crop_b64": crop_b64,
                "yolo_input_b64": yolo_input_b64,
                "cnn_input_b64": cnn_input_b64,
                "gradcam_b64": gradcam_b64,
            },
            "opencv": {
                "darkness_pct": meta["darkness_pct"],
                "otsu_fill_pct": meta["otsu_fill_pct"],
                "raw_label": meta["classical_label"],
                "raw_conf_pct": meta["darkness_pct"],
            },
            "yolo_raw": {
                "raw_label": y_raw_lbl,
                "label": str(yp.get("label") or y_raw_lbl),
                "raw_conf_pct": y_raw_conf,
                "detection_succeeded": y_det_ok,
                "distribution": {k: round(float(v) * 100.0, 1) for k, v in (yp.get("distribution") or {}).items()},
                "decision_reason": yp.get("decision_reason", ""),
                "review_reasons": yp.get("review_reasons", []),
            },
            "cnn_raw": {
                "raw_label": c_raw_lbl,
                "label": c_policy_lbl,
                "raw_conf_pct": c_raw_conf,
                "entropy": round(float(cp.get("entropy", 0.0)), 3),
                "distribution": {k: round(float(v) * 100.0, 1) for k, v in (cp.get("distribution") or {}).items()},
                "decision_reason": cp.get("decision_reason", ""),
                "review_reasons": cp.get("review_reasons", []),
            },
        })

    # ── 5. Per-question raw A/B comparison (Sheet mode) ──────────────────────
    question_comparison: List[Dict[str, Any]] = []
    if mode == "sheet":
        by_q: Dict[int, List[Dict[str, Any]]] = {}
        for b in bubbles_out:
            by_q.setdefault(int(b["question_id"]), []).append(b)
        for qid in sorted(by_q.keys()):
            entries = by_q[qid]
            y_q = _resolve_raw_question_choice(entries, "yolo_raw")
            c_q = _resolve_raw_question_choice(entries, "cnn_raw")
            o_q = _resolve_raw_question_choice(entries, "opencv")
            q_disagree = (y_q["selected"] != c_q["selected"]) or (y_q["status"] != c_q["status"])
            question_comparison.append({
                "question_id": qid,
                "yolo": y_q,
                "cnn": c_q,
                "opencv": o_q,
                "disagrees": q_disagree,
            })

    total_n = len(bubbles_out)
    agree_pct = round((agree_count / float(total_n)) * 100.0, 1) if total_n else 0.0
    q_disagree_count = sum(1 for q in question_comparison if q["disagrees"])

    # ── 6. Full-Sheet Annotated Overlays (YOLOv8 Raw | CNN v5 Raw | Diff) ────
    sheet_overlays = {
        "yolo_sheet_b64": "",
        "cnn_sheet_b64": "",
        "diff_sheet_b64": "",
        "aligned_width": int(aligned_bgr.shape[1]) if aligned_bgr is not None else 0,
        "aligned_height": int(aligned_bgr.shape[0]) if aligned_bgr is not None else 0,
    }
    if mode == "sheet" and aligned_bgr is not None and bubbles_out:
        q_comp_map = {int(r["question_id"]): r for r in question_comparison}

        def _ascii_choice(ch: str) -> str:
            c = str(ch or "").strip()
            mapping = {"صح": "T", "ص": "T", "خطأ": "F", "خ": "F", "أ": "A", "ا": "A", "ب": "B", "ج": "C", "د": "D", "هـ": "E", "ه": "E"}
            if c in mapping:
                return mapping[c]
            return c if c.isascii() else "?"

        def _draw_single_model_sheet(model_key: str, banner_text: str, banner_bgr: tuple) -> str:
            canvas = aligned_bgr.copy()
            # Top status banner
            cv2.rectangle(canvas, (0, 0), (canvas.shape[1], 44), banner_bgr, -1)
            cv2.putText(canvas, banner_text, (18, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.85, (255, 255, 255), 2, cv2.LINE_AA)

            for b in bubbles_out:
                cxy = b.get("center_px")
                if not cxy:
                    continue
                cx, cy = int(cxy[0]), int(cxy[1])
                r = int(b.get("radius_px", 20))
                lbl = str(b[model_key].get("raw_label", "empty")).lower()
                if lbl == "filled":
                    cv2.circle(canvas, (cx, cy), r + 2, (35, 190, 35), 3)
                    cv2.circle(canvas, (cx, cy), 3, (35, 170, 35), -1)
                elif lbl == "empty":
                    cv2.circle(canvas, (cx, cy), r, (220, 120, 0), 2)
                elif lbl == "crossed":
                    cv2.circle(canvas, (cx, cy), r + 3, (0, 0, 230), 3)
                    cv2.drawMarker(canvas, (cx, cy), (0, 0, 230), cv2.MARKER_TILTED_CROSS, 12, 2)
                else:
                    # half_filled / erased / no_detection
                    cv2.circle(canvas, (cx, cy), r + 2, (0, 140, 255), 3)
                    cv2.putText(canvas, "H" if lbl == "half_filled" else "?", (cx - 5, cy + 5), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 110, 240), 2)

                if b.get("choice_idx", -1) == 0:
                    qc = q_comp_map.get(int(b["question_id"]), {})
                    m_q = qc.get("yolo" if model_key == "yolo_raw" else "cnn", {})
                    st = m_q.get("status", "blank")
                    sel = m_q.get("selected")
                    tag = _ascii_choice(sel) if (st == "single" and sel) else ("!" if st in ("multi", "crossed", "partial") else "-")
                    qcol = (25, 150, 25) if st == "single" else ((0, 0, 220) if st in ("multi", "crossed") else (140, 0, 140))
                    tx = max(2, cx - r - 24)
                    ty = cy + 5
                    cv2.rectangle(canvas, (tx - 2, ty - 12), (tx + 18, ty + 3), (255, 255, 255), -1)
                    cv2.rectangle(canvas, (tx - 2, ty - 12), (tx + 18, ty + 3), qcol, 1)
                    cv2.putText(canvas, tag[:2], (tx + 2, ty - 1), cv2.FONT_HERSHEY_SIMPLEX, 0.42, qcol, 1, cv2.LINE_AA)

            jpg_bytes = encode_display_jpeg(canvas, max_dim=1700, quality=86)
            return "data:image/jpeg;base64," + base64.b64encode(jpg_bytes).decode("ascii")

        def _draw_diff_sheet() -> str:
            canvas = aligned_bgr.copy()
            cv2.rectangle(canvas, (0, 0), (canvas.shape[1], 44), (30, 41, 59), -1)
            cv2.putText(
                canvas,
                f"DIFF VIEW (YOLOv8 vs ResNet CNN v5) | Agreement: {agree_pct}% ({agree_count}/{total_n}) | Disagreements: {disagree_count}",
                (18, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.78, (255, 255, 255), 2, cv2.LINE_AA,
            )
            disagree_bubbles = []
            for b in bubbles_out:
                cxy = b.get("center_px")
                if not cxy:
                    continue
                cx, cy = int(cxy[0]), int(cxy[1])
                r = int(b.get("radius_px", 20))
                if b["disagrees"]:
                    disagree_bubbles.append(b)
                else:
                    lbl = str(b["yolo_raw"].get("raw_label", "empty")).lower()
                    if lbl == "filled":
                        cv2.circle(canvas, (cx, cy), r + 2, (35, 190, 35), 3)
                    elif lbl == "empty":
                        cv2.circle(canvas, (cx, cy), r, (220, 130, 30), 2)
                    else:
                        cv2.circle(canvas, (cx, cy), r + 2, (0, 140, 255), 2)

            # Draw disagreements on top with bright red/magenta boxes + crisp ASCII labels
            for b in disagree_bubbles:
                cx, cy = int(b["center_px"][0]), int(b["center_px"][1])
                r = int(b.get("radius_px", 20))
                y_l = b["yolo_raw"]["raw_label"][:4]
                c_l = b["cnn_raw"]["raw_label"][:4]
                cv2.rectangle(canvas, (cx - r - 6, cy - r - 6), (cx + r + 6, cy + r + 6), (0, 0, 240), 3)
                cv2.circle(canvas, (cx, cy), r + 2, (200, 0, 240), 2)
                ch_ascii = _ascii_choice(b["choice"])
                tag = f"Q{b['question_id']}_{ch_ascii} Y:{y_l}|C:{c_l}"
                tw = len(tag) * 7 + 8
                tx = min(canvas.shape[1] - tw - 4, max(4, cx - tw // 2))
                ty = max(60, cy - r - 10)
                cv2.rectangle(canvas, (tx - 2, ty - 14), (tx + tw, ty + 4), (0, 0, 210), -1)
                cv2.putText(canvas, tag, (tx + 2, ty), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (255, 255, 255), 1, cv2.LINE_AA)

            jpg_bytes = encode_display_jpeg(canvas, max_dim=1700, quality=88)
            return "data:image/jpeg;base64," + base64.b64encode(jpg_bytes).decode("ascii")

        sheet_overlays["yolo_sheet_b64"] = _draw_single_model_sheet(
            "yolo_raw",
            f"YOLOv8 RAW ({yolo_ms}ms) | {yolo_class_counts}",
            (22, 128, 60),
        )
        sheet_overlays["cnn_sheet_b64"] = _draw_single_model_sheet(
            "cnn_raw",
            f"ResNet CNN v5 RAW ({cnn_ms}ms) | {cnn_class_counts}",
            (150, 50, 50),
        )
        sheet_overlays["diff_sheet_b64"] = _draw_diff_sheet()

    return {
        "mode": mode,
        "scope": scope,
        "aligned_preview_b64": aligned_preview_b64,
        "sheet_overlays": sheet_overlays,
        "models_info": {
            "yolo": {
                "ready": yolo is not None,
                "name": "Master Unified YOLOv8",
                "file": "master_omr_yolo.pt",
                "device": getattr(yolo, "device", "cpu") if yolo else "unavailable",
                "imgsz": getattr(yolo, "imgsz", 224) if yolo else 0,
                "pad_ratio": getattr(yolo, "pad_ratio", 0.8) if yolo else 0.0,
                "inference_ms": yolo_ms,
                "ms_per_crop": round(yolo_ms / float(max(1, total_n)), 2),
                "avg_conf_pct": round(sum(yolo_confs) / float(max(1, len(yolo_confs))), 1) if yolo_confs else 0.0,
                "class_counts": yolo_class_counts,
            },
            "cnn": {
                "ready": cnn_ready,
                "name": "Certified ResNet CNN v5",
                "file": "omr_bubble_cnn_v2.pt",
                "device": str(getattr(verifier, "device", "cpu")),
                "input_size": "48x48",
                "inference_ms": cnn_ms,
                "ms_per_crop": round(cnn_ms / float(max(1, total_n)), 2),
                "avg_conf_pct": round(sum(cnn_confs) / float(max(1, len(cnn_confs))), 1) if cnn_confs else 0.0,
                "class_counts": cnn_class_counts,
            },
        },
        "summary": {
            "total_bubbles": total_n,
            "alignment_ms": alignment_ms,
            "agree_count": agree_count,
            "disagree_count": disagree_count,
            "agreement_rate_pct": agree_pct,
            "total_questions": len(question_comparison),
            "question_disagree_count": q_disagree_count,
        },
        "question_comparison": question_comparison,
        "bubbles": bubbles_out,
    }
