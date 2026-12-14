"""
rendering.py — On-Demand OMR Annotated Overlay & Grievance Renderer
===================================================================
Clean, single-responsibility module for drawing grading overlays on OMR sheets.
Supports:
  1. Direct overlay rendering from aligned image + template + question results.
  2. On-demand grievance (تظلم) rendering directly from an immutable raw scan
     and frozen PostgreSQL grading records (eliminates storing millions of
     duplicate annotated images on disk during high-volume Ministry runs).
"""

from __future__ import annotations

import logging
import os
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np

logger = logging.getLogger("omr.rendering")


def draw_template_annotated(
    img: np.ndarray,
    questions: List[Dict[str, Any]],
    template: Any,
    dpi: int,
) -> np.ndarray:
    """Draw grading circles/marks onto a copy of the aligned image (never mutates raw input)."""
    canvas = img.copy()
    if canvas.ndim == 2:
        canvas = cv2.cvtColor(canvas, cv2.COLOR_GRAY2BGR)

    scale = float(dpi) / 25.4
    template_data = template.model_dump() if hasattr(template, "model_dump") else (template or {})
    mcq_questions = template_data.get("mcq_questions", [])
    q_map = {int(mq["question_id"]): mq for mq in mcq_questions if "question_id" in mq}

    for q_result in questions:
        raw_qid = q_result.get("question_id") or q_result.get("question_number")
        if raw_qid is None:
            continue
        q_template = q_map.get(int(raw_qid))
        if not q_template:
            continue

        marked = q_result.get("marked_choice") or q_result.get("final_marked_choice")
        candidate = q_result.get("candidate_choice")
        all_marked = set(q_result.get("all_marked_choices") or [])
        bubble_state = str(q_result.get("bubble_state") or "").lower()
        correct = q_result.get("correct_choice")
        is_correct = q_result.get("is_correct")
        actual_centers = q_result.get("actual_centers") or {}
        ai_results = q_result.get("ai_results") or {}

        for choice_data in q_template.get("choices", []):
            ch = choice_data["choice"]
            bubble = choice_data.get("bubble_region", {})
            if ch in actual_centers:
                cx, cy = int(actual_centers[ch][0]), int(actual_centers[ch][1])
            else:
                cx = int((bubble.get("dx_mm", 0) + bubble.get("width_mm", 3.6) / 2.0) * scale)
                cy = int((bubble.get("dy_mm", 0) + bubble.get("height_mm", 3.6) / 2.0) * scale)

            r = int(bubble.get("width_mm", 3.6) / 2.0 * scale)
            mk = max(6, int(r * 0.9))
            ai_state = str(ai_results.get(ch) or "").lower()
            if not ai_state and not ai_results and candidate and ch == candidate and bubble_state in ("crossed", "half_filled", "erased"):
                ai_state = bubble_state
            is_selected = (ai_state in ("filled", "half_filled")) or (not ai_results and ch == marked)

            if is_selected and ch == marked and ai_state not in ("crossed", "half_filled"):
                if is_correct is True:
                    cv2.circle(canvas, (cx, cy), mk, (0, 210, 0), 3)
                elif is_correct is False:
                    cv2.circle(canvas, (cx, cy), mk, (0, 0, 220), -1)
                    d = int(r * 0.4)
                    cv2.line(canvas, (cx - d, cy - d), (cx + d, cy + d), (255, 255, 255), 2)
                    cv2.line(canvas, (cx + d, cy - d), (cx - d, cy + d), (255, 255, 255), 2)
                else:
                    cv2.circle(canvas, (cx, cy), mk, (255, 180, 0), 2)
            elif ai_state == "crossed":
                # دائرة مشطوبة أو علامة خطية غير معتمدة (X / ✓ / —): إطار مربع قرمزي بارز + علامة X داخلية
                pad_b = mk + 3
                cv2.rectangle(canvas, (cx - pad_b, cy - pad_b), (cx + pad_b, cy + pad_b), (165, 0, 215), 3)
                d = max(5, int(r * 0.55))
                cv2.line(canvas, (cx - d, cy - d), (cx + d, cy + d), (165, 0, 215), 2)
                cv2.line(canvas, (cx + d, cy - d), (cx - d, cy + d), (165, 0, 215), 2)
            elif ai_state == "half_filled":
                # نصف مظللة / هلال / حلقة / نقطة: حلقة برتقالية/عسلية مزدوجة بارزة
                cv2.circle(canvas, (cx, cy), mk + 3, (0, 140, 255), 4)
                cv2.circle(canvas, (cx, cy), max(4, mk - 2), (0, 205, 255), 2)
            elif is_selected or ch in all_marked or (bubble_state in ("multiple", "ambiguous") and ai_state in ("filled", "half_filled")):
                # تظليل مزدوج أو متعارض يحتاج تدقيق بشري: حلقة بنفسجية/برتقالية بارزة
                cv2.circle(canvas, (cx, cy), mk + 3, (190, 40, 140), 4)
                cv2.circle(canvas, (cx, cy), max(4, mk - 2), (0, 165, 255), 2)
            elif ai_state == "erased":
                # ممسوحة بممحاة: حلقة سماوية واضحة
                cv2.circle(canvas, (cx, cy), mk + 1, (200, 175, 0), 2)
            else:
                cv2.circle(canvas, (cx, cy), mk, (240, 160, 40), 1)

            cv2.circle(canvas, (cx, cy), 2, (80, 80, 80), -1)

        # Highlight the correct choice in green if the student answered incorrectly
        if correct and marked and marked != correct and is_correct is False:
            for cd in q_template.get("choices", []):
                if cd["choice"] == correct:
                    if correct in actual_centers:
                        cxc, cyc = int(actual_centers[correct][0]), int(actual_centers[correct][1])
                    else:
                        bb = cd.get("bubble_region", {})
                        cxc = int((bb.get("dx_mm", 0) + bb.get("width_mm", 3.6) / 2.0) * scale)
                        cyc = int((bb.get("dy_mm", 0) + bb.get("height_mm", 3.6) / 2.0) * scale)
                    rc = int(cd.get("bubble_region", {}).get("width_mm", 3.6) / 2.0 * scale)
                    cv2.circle(canvas, (cxc, cyc), max(6, int(rc * 0.9)), (0, 210, 0), 2)
                    break

    return canvas


def encode_display_jpeg(img: np.ndarray, max_dim: int = 2048, quality: int = 85) -> bytes:
    """Resize large images for web/print display and encode rapidly as JPEG."""
    h, w = img.shape[:2]
    if max(h, w) > max_dim:
        scale = float(max_dim) / float(max(h, w))
        display = cv2.resize(img, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)
    else:
        display = img
    ok, buf = cv2.imencode(".jpg", display, [cv2.IMWRITE_JPEG_QUALITY, quality])
    return buf.tobytes() if ok else b""


def render_submission_on_demand(submission: Any) -> Tuple[Optional[bytes], str]:
    """
    Reconstruct the annotated grading overlay on-the-fly for grievances (تظلم)
    from the immutable original scanned image and frozen PostgreSQL records.
    Returns (image_bytes, content_type) or (None, "").
    """
    # 1. If a pre-rendered aligned/annotated image already exists on disk, serve it directly
    if getattr(submission, "aligned_image", None) and submission.aligned_image.name:
        try:
            path = submission.aligned_image.path
            if os.path.exists(path):
                with open(path, "rb") as f:
                    data = f.read()
                ctype = "image/jpeg" if path.lower().endswith((".jpg", ".jpeg")) else "image/png"
                return data, ctype
        except Exception as exc:
            logger.warning("Failed reading stored aligned_image for submission %s: %s", submission.id, exc)

    # 2. Otherwise render on-demand from the immutable original_image + DB grading records
    if not getattr(submission, "original_image", None) or not submission.original_image.name:
        return None, ""

    orig_path = submission.original_image.path
    if not os.path.exists(orig_path):
        return None, ""

    raw_img = cv2.imread(orig_path)
    if raw_img is None:
        return None, ""

    layout = getattr(submission, "layout_result", None) or {}
    template_id = layout.get("template_id")
    detected_dpi = int(layout.get("detected_dpi") or 300)

    template_data = None
    if template_id and str(template_id).isdigit():
        from templates_engine.models.ExamTemplate import ExamTemplate
        tpl_obj = ExamTemplate.objects.filter(id=int(template_id)).first()
        if tpl_obj and isinstance(tpl_obj.template_data, dict):
            template_data = tpl_obj.template_data

    # Fallback: if no template metadata available, return raw scan cleanly
    if not template_data:
        return encode_display_jpeg(raw_img), "image/jpeg"

    # Re-align and orient the raw original scan identically to grading time
    from omr.providers.opencv_omr import OpenCVOMREngine
    engine = OpenCVOMREngine()
    aligned = engine._align_image(raw_img, template_data, detected_dpi)
    aligned, _ = engine._validate_and_orient_aligned_sheet(aligned, template_data)

    # Prefer latest frozen OMRQuestionResult rows in PostgreSQL (reflects human review edits too!)
    questions_payload: List[Dict[str, Any]] = []
    sheet_res = None
    if hasattr(submission, "omr_details"):
        sheet_res = submission.omr_details.filter(is_deleted=False).order_by("-id").first()
    if sheet_res is not None:
        raw_omr_by_q = {}
        # Prefer full page-level omr_result (contains per-choice ai_results, all_marked_choices, actual_centers)
        if hasattr(submission, "pages"):
            for pg in submission.pages.filter(is_deleted=False).order_by("page_number"):
                if isinstance(pg.omr_result, list):
                    for item in pg.omr_result:
                        if isinstance(item, dict):
                            qid_k = item.get("question_id") or item.get("question_number")
                            if qid_k is not None:
                                raw_omr_by_q[int(qid_k)] = item
        if isinstance(getattr(submission, "omr_result", None), list):
            for item in submission.omr_result:
                if isinstance(item, dict):
                    qid_k = item.get("question_id") or item.get("question_number")
                    if qid_k is not None and int(qid_k) not in raw_omr_by_q:
                        raw_omr_by_q[int(qid_k)] = item
        for qr in sheet_res.questions.all().order_by("question_number"):
            raw_q = raw_omr_by_q.get(int(qr.question_number), {})
            questions_payload.append({
                "question_id": qr.question_number,
                "candidate_choice": getattr(qr, "candidate_choice", None) or raw_q.get("candidate_choice"),
                "marked_choice": qr.final_marked_choice or qr.marked_choice,
                "correct_choice": qr.correct_choice,
                "is_correct": qr.is_correct,
                "bubble_state": getattr(qr, "bubble_state", None) or raw_q.get("bubble_state") or "",
                "needs_review": bool(getattr(qr, "needs_review", False)),
                "ai_results": raw_q.get("ai_results") or {},
                "all_marked_choices": raw_q.get("all_marked_choices") or [],
                "actual_centers": raw_q.get("actual_centers") or {},
            })
    elif isinstance(getattr(submission, "omr_result", None), list):
        questions_payload = submission.omr_result

    annotated = draw_template_annotated(aligned, questions_payload, template_data, detected_dpi)
    return encode_display_jpeg(annotated), "image/jpeg"
