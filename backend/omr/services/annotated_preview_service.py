"""On-demand annotated AI inspection renderer (zero extra disk storage for 1M+ sheets)."""

from __future__ import annotations

import logging
from typing import Any

import cv2
import numpy as np

from omr.models.OMRQuestionResult import OMRQuestionResult
from omr.services.archive_export_service import resolve_stored_file_path
from submissions.models.Submission import Submission
from templates_engine.models.ExamTemplate import ExamTemplate

logger = logging.getLogger("omr.annotated_preview")

# BGR colors matching the official inspection legend
COL_CORRECT = (46, 160, 22)     # green
COL_WRONG = (38, 38, 220)       # red
COL_MULTIPLE = (237, 58, 124)   # purple
COL_HALF = (12, 88, 234)        # orange
COL_CROSSED = (211, 38, 192)    # magenta
COL_ERASED = (150, 130, 30)     # muted teal/gray
COL_EMPTY_DOT = (180, 140, 70)  # subtle blue-gray
COL_MARKED_NO_KEY = (210, 120, 25)  # blue for marked bubble when no answer key exists


def _align_to_template(img: np.ndarray, tpl_data: dict[str, Any], dpi: int) -> np.ndarray:
    """Align raw scanned image to template millimeter space using the exact OpenCVOMREngine contract."""
    try:
        from omr.providers.opencv_omr import OpenCVOMREngine

        engine = OpenCVOMREngine()
        aligned = engine._align_image(img, tpl_data, scan_dpi=dpi)  # noqa: SLF001
        if aligned is not None and aligned.size > 0:
            return aligned
    except Exception as exc:
        logger.warning("Annotated preview alignment failed (falling back to raw image): %s", exc)
    return img


def _q_field(obj: Any, key: str, default: Any = None) -> Any:
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def draw_annotated_sheet_jpeg(
    img: np.ndarray,
    mat: dict[str, Any],
    dpi: int,
    q_results: dict[int, Any],
    *,
    prealigned_img: np.ndarray | None = None,
    ai_results_map: dict[int, dict[str, str]] | None = None,
) -> bytes | None:
    """Draw AI bubble decisions & policy rings on any image aligned to template manifest `mat`."""
    paper_w = float(mat.get("page_width_mm") or 210.0)
    paper_h = float(mat.get("page_height_mm") or 148.5)
    target_w = int(round(paper_w / 25.4 * dpi))
    target_h = int(round(paper_h / 25.4 * dpi))

    if prealigned_img is not None and prealigned_img.size > 0:
        canvas = prealigned_img.copy()
    else:
        canvas = _align_to_template(img, mat, dpi)
    if abs(canvas.shape[1] - target_w) > 40 or abs(canvas.shape[0] - target_h) > 40:
        canvas = cv2.resize(canvas, (target_w, target_h), interpolation=cv2.INTER_AREA)

    px_per_mm_x = canvas.shape[1] / paper_w
    px_per_mm_y = canvas.shape[0] / paper_h

    for mq in mat.get("mcq_questions") or []:
        qid = int(mq.get("question_id") or 0)
        qr = q_results.get(qid)
        if not qr:
            continue
        state = str(_q_field(qr, "bubble_state", "") or "").lower()
        confs = _q_field(qr, "choice_confidences", {}) or {}
        final_marked = _q_field(qr, "final_marked_choice", "") or _q_field(qr, "marked_choice", "")
        is_correct = _q_field(qr, "is_correct", None)
        correct_choice = _q_field(qr, "correct_choice", "")

        marked_set: set[str] = set()
        for raw_m in _q_field(qr, "all_marked_choices", []) or []:
            if str(raw_m or "").strip():
                marked_set.add(str(raw_m).strip())
        if final_marked:
            for part in str(final_marked).split("+"):
                if part.strip():
                    marked_set.add(part.strip())
        if state == "multiple":
            for ch_k, ch_v in confs.items():
                if float(ch_v or 0) >= 0.55:
                    marked_set.add(str(ch_k).strip())

        q_ai_map = (ai_results_map or {}).get(qid) or {}
        for ch in mq.get("choices") or []:
            ch_lbl = str(ch.get("choice") or "").strip()
            br = ch.get("bubble_region") or {}
            cx = int(round((float(br.get("dx_mm", 0)) + float(br.get("width_mm", 3.6)) / 2.0) * px_per_mm_x))
            cy = int(round((float(br.get("dy_mm", 0)) + float(br.get("height_mm", 3.6)) / 2.0) * px_per_mm_y))
            rad = max(7, int(round((float(br.get("width_mm", 3.6)) / 2.0) * px_per_mm_x * 1.12)))

            is_marked = ch_lbl in marked_set
            is_conf_high = float(confs.get(ch_lbl, 0) or 0) >= 0.55
            norm_corr = _norm_lbl(correct_choice)
            norm_ch = _norm_lbl(ch_lbl)
            b_cls = str(q_ai_map.get(ch_lbl) or "").lower()

            if b_cls in ("crossed", "crossed_out", "scribbled", "invalid") or (state == "crossed" and is_marked):
                cv2.rectangle(canvas, (cx - rad, cy - rad), (cx + rad, cy + rad), COL_CROSSED, 2)
                cv2.line(canvas, (cx - rad, cy - rad), (cx + rad, cy + rad), COL_CROSSED, 1)
                cv2.line(canvas, (cx + rad, cy - rad), (cx - rad, cy + rad), COL_CROSSED, 1)
            elif b_cls in ("erased", "smudged"):
                cv2.circle(canvas, (cx, cy), rad + 1, COL_ERASED, 1)
            elif b_cls in ("half_filled", "partial") or (state == "half_filled" and (is_marked or is_conf_high)):
                cv2.circle(canvas, (cx, cy), rad + 1, COL_HALF, 2)
            elif state == "multiple" and (is_marked or is_conf_high or b_cls == "filled"):
                cv2.circle(canvas, (cx, cy), rad + 1, COL_MULTIPLE, 2)
            elif is_marked:
                if is_correct is True:
                    cv2.circle(canvas, (cx, cy), rad + 1, COL_CORRECT, 2)
                elif is_correct is False:
                    cv2.circle(canvas, (cx, cy), rad, COL_WRONG, -1)
                    d = max(4, int(rad * 0.50))
                    cv2.line(canvas, (cx - d, cy - d), (cx + d, cy + d), (255, 255, 255), 2)
                    cv2.line(canvas, (cx + d, cy - d), (cx - d, cy + d), (255, 255, 255), 2)
                else:
                    cv2.circle(canvas, (cx, cy), rad + 1, COL_MARKED_NO_KEY, 2)
            elif is_correct is False and norm_corr and norm_ch == norm_corr:
                cv2.circle(canvas, (cx, cy), rad + 1, COL_CORRECT, 2)
            elif state == "empty":
                cv2.circle(canvas, (cx, cy), 2, COL_EMPTY_DOT, -1)

    ok, buf = cv2.imencode(".jpg", canvas, [int(cv2.IMWRITE_JPEG_QUALITY), 88])
    return buf.tobytes() if ok else None


def render_submission_annotated_jpeg(submission: Submission) -> bytes | None:
    """Render a crisp JPEG showing exact AI bubble detections & policy decisions on the student's real sheet."""
    disk_path = resolve_stored_file_path(submission.archive_path or str(submission.original_image or ""))
    if disk_path is None or not disk_path.is_file():
        return None

    raw = np.fromfile(str(disk_path), dtype=np.uint8)
    img = cv2.imdecode(raw, cv2.IMREAD_COLOR)
    if img is None:
        return None

    layout = submission.layout_result or {}
    tpl_id = layout.get("template_id")
    dpi = int(layout.get("detected_dpi") or 220)
    tpl = ExamTemplate.objects.filter(pk=int(tpl_id)).first() if str(tpl_id or "").isdigit() else None
    if not tpl or not isinstance(tpl.template_data, dict):
        ok, buf = cv2.imencode(".jpg", img, [int(cv2.IMWRITE_JPEG_QUALITY), 88])
        return buf.tobytes() if ok else None

    from omr.api import _materialize_template_manifest
    from omr.models.OMRSheetResult import OMRSheetResult

    mat = _materialize_template_manifest(tpl)
    latest_sr = OMRSheetResult.objects.filter(submission=submission, is_deleted=False).order_by("-id").first()
    q_results = (
        {int(qr.question_number): qr for qr in OMRQuestionResult.objects.filter(sheet_result=latest_sr, is_deleted=False)}
        if latest_sr
        else {}
    )
    ai_results_map: dict[int, dict[str, str]] = {}
    raw_omr = submission.omr_result
    raw_q_list = raw_omr if isinstance(raw_omr, list) else (raw_omr.get("questions") if isinstance(raw_omr, dict) else [])
    for q_item in raw_q_list or []:
        if isinstance(q_item, dict) and isinstance(q_item.get("ai_results"), dict):
            qn = int(q_item.get("question_number") or q_item.get("question_id") or 0)
            if qn > 0:
                ai_results_map[qn] = {str(k).strip(): str(v).strip() for k, v in q_item["ai_results"].items()}
    return draw_annotated_sheet_jpeg(img, mat, dpi, q_results, ai_results_map=ai_results_map)


def _norm_lbl(val: Any) -> str:
    s = str(val or "").strip().upper()
    return {
        "1": "A", "2": "B", "3": "C", "4": "D", "5": "E",
        "أ": "A", "ب": "B", "ج": "C", "د": "D",
        "صح": "A", "ص": "A", "T": "A", "TRUE": "A",
        "خطأ": "B", "خ": "B", "F": "B", "FALSE": "B",
    }.get(s, s)
