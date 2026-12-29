"""Stateless side-by-side OMR analysis mode comparator (zero DB writes)."""

from __future__ import annotations

import base64
import copy
import logging
import os
import tempfile
import time
from typing import Any

import cv2
import numpy as np

from exams.models.StudentExamRegistration import StudentExamRegistration
from omr.config import OMRConfig
from omr.grading_policy import evaluate_question_score
from omr.rendering import draw_template_annotated, encode_display_jpeg
from omr.services.archive_ai_runner import VALID_ENGINE_MODES, run_batch_inference
from omr.services.sheet_qr_router import decode_sheet_barcodes, parse_sheet_qr_payload
from templates_engine.models.ExamTemplate import ExamTemplate

logger = logging.getLogger("omr.archive_compare")

MODE_LABELS = {
    "dual": "مزدوج كامل (أعلى تحقّق)",
    "cascade": "تحليل هرمي ذكي (سريع)",
    "cnn_only": "النموذج الأول فقط (5 أصناف)",
    "yolo_only": "النموذج الثاني فقط (3 أصناف)",
}


def list_active_templates() -> dict[str, Any]:
    """Return active exam templates for the optional fallback dropdown."""
    rows = ExamTemplate.objects.filter(is_active=True, is_deleted=False).exclude(name__icontains="سلة المهملات").order_by("-id")
    items = []
    for tpl in rows:
        td = tpl.template_data if isinstance(tpl.template_data, dict) else {}
        q_cnt = int((td.get("questions") or {}).get("metadata", {}).get("num_questions") or len(td.get("mcq_questions") or []) or tpl.total_mcq or 0)
        p_sz = str(td.get("paper_size") or (td.get("paper") or {}).get("size") or "A5").upper()
        items.append({"id": tpl.id, "name": tpl.name, "total_questions": q_cnt, "paper_size": p_sz})
    return {"success": True, "count": len(items), "results": items}


def _decode_uploaded_bytes(file_bytes: bytes, filename: str, dpi: int) -> tuple[np.ndarray | None, str]:
    """Decode any uploaded image or the first page of a PDF into a BGR numpy array."""
    ext = os.path.splitext(filename or "")[1].lower()
    if ext == ".pdf":
        try:
            import fitz

            with fitz.open(stream=file_bytes, filetype="pdf") as doc:
                if len(doc) == 0:
                    return None, "ملف PDF فارغ ولا يحتوي على صفحات."
                scale = max(1.0, float(dpi or 220) / 72.0)
                pix = doc[0].get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False)
                arr = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
                return cv2.cvtColor(arr, cv2.COLOR_RGB2BGR), ""
        except Exception as exc:
            logger.warning("PDF decode failed for %s: %s", filename, exc)
            return None, f"تعذر قراءة ملف PDF: {exc}"

    img = cv2.imdecode(np.frombuffer(file_bytes, dtype=np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        return None, "تعذر فك ترميز الصورة المرفوعة؛ يرجى استخدام JPG/PNG/PDF صالح."
    return img, ""


def _resolve_registration_and_key(gray: np.ndarray, exam_id: int | None) -> tuple[dict[str, Any], dict[str, str], dict[str, float]]:
    """Best-effort lookup of student registration and answer key via QR/barcode (read-only)."""
    raw_codes = decode_sheet_barcodes(gray)
    parsed = parse_sheet_qr_payload(raw_codes)
    seat = (parsed.get("seat_number") or "").strip()
    meta: dict[str, Any] = {
        "detected_qr": parsed.get("raw") or "",
        "seat_number": seat,
        "model_code": parsed.get("model_code") or "",
        "student_name": "",
        "exam_title": "",
        "exam_id": None,
        "has_answer_key": False,
    }
    if not seat:
        return meta, {}, {}

    qs = (
        StudentExamRegistration.objects.filter(seatNumber=seat, is_deleted=False)
        .select_related("student_profile", "examVersion", "examVersion__exam")
    )
    reg = None
    det_exam_code = (parsed.get("exam_code") or "").strip()
    det_model_code = (parsed.get("model_code") or "").strip()
    if det_exam_code:
        reg = qs.filter(examVersion__exam__uniqueCode__iexact=det_exam_code).first()
    if reg is None and det_model_code:
        reg = qs.filter(examVersion__versionCode__iexact=det_model_code).order_by("-id").first()
    if reg is None and not det_exam_code and not det_model_code:
        reg = qs.filter(examVersion__exam_id=exam_id).first() if exam_id else qs.order_by("-id").first()
    if reg is None:
        return meta, {}, {}

    sp = getattr(reg, "student_profile", None)
    ver = getattr(reg, "examVersion", None)
    exam_obj = getattr(ver, "exam", None) if ver else None
    meta.update({
        "student_name": getattr(sp, "name_ar", "") if sp else "",
        "exam_title": exam_obj.title if exam_obj else "",
        "exam_id": exam_obj.id if exam_obj else None,
        "model_code": getattr(ver, "versionCode", "") or meta["model_code"],
    })
    if ver is None:
        return meta, {}, {}

    v_key, v_marks = ver.get_answer_key_and_weights()
    meta["has_answer_key"] = bool(v_key)
    return meta, {str(k): str(v) for k, v in v_key.items()}, {str(k): float(v) for k, v in v_marks.items()}


def _sync_cuda_if_needed(device_used: str) -> None:
    if not device_used.startswith("cuda"):
        return
    try:
        import torch

        if torch.cuda.is_available():
            torch.cuda.synchronize()
    except Exception as exc:
        logger.debug("CUDA sync skipped: %s", exc)


def _evaluate_single_pane(
    *,
    mode: str,
    img: np.ndarray,
    base_prep: dict[str, Any],
    crops: list[Any],
    engine: Any,
    ai_verifier: Any,
    mat: dict[str, Any],
    eff_dpi: int,
    scoring_pol: Any,
    v_key: dict[str, str],
    v_marks: dict[str, float],
    has_key: bool,
    prep_ms: float,
    device_used: str,
) -> dict[str, Any]:
    """Run one inference mode over pre-extracted crops, apply scoring policy & draw overlay."""
    prep_copy = dict(base_prep)
    prep_copy["timer"] = copy.deepcopy(base_prep["timer"])

    _sync_cuda_if_needed(device_used)
    t_ai_0 = time.perf_counter()
    preds, esc_cnt = run_batch_inference(ai_verifier, crops, engine_mode=mode)
    _sync_cuda_if_needed(device_used)
    ai_ms = (time.perf_counter() - t_ai_0) * 1000.0

    t_fin_0 = time.perf_counter()
    eng_res = engine.finalize_sheet_from_ai_preds(prep_copy, preds, ai_ms=ai_ms)
    finalize_ms = (time.perf_counter() - t_fin_0) * 1000.0

    questions_raw = (eng_res.data or {}).get("questions") or []
    counts = {"correct": 0, "wrong": 0, "multiple": 0, "crossed": 0, "half_filled": 0, "erased": 0, "empty": 0, "review": 0}
    total_score = 0.0
    max_score = 0.0
    q_list: list[dict[str, Any]] = []
    render_qs: list[dict[str, Any]] = []

    for q_item in questions_raw:
        qid_str = str(q_item.get("question_id") or q_item.get("q") or 0)
        qid_int = int(qid_str) if qid_str.isdigit() else 0
        exp = v_key.get(qid_str) if has_key else None
        w = float(v_marks.get(qid_str, 1.0)) if has_key else 1.0
        max_score += w

        m_choice = q_item.get("marked_choice") or q_item.get("marked")
        all_marked = q_item.get("all_marked_choices") or ([m_choice] if m_choice else [])
        b_state = str(q_item.get("bubble_state") or ("filled" if m_choice else "empty")).lower()
        q_choices = q_item.get("choices") or []
        q_dark = q_item.get("darkness_values") or {}
        q_confs = q_item.get("choice_confidences") or {}
        q_ai_res = q_item.get("ai_results") or {}
        q_type = str(q_item.get("question_type") or q_item.get("type") or "").lower()
        is_tf = "true" in q_type or "false" in q_type or q_type == "tf" or len(q_choices) == 2 or len(q_dark) == 2 or len(q_confs) == 2

        dec = evaluate_question_score(
            marked_choice=m_choice, all_marked_choices=all_marked, bubble_state=b_state,
            correct_choice=exp, max_mark=w, policy=scoring_pol,
            choice_confidences=q_confs, is_true_false=is_tf,
        )
        final_choice = str(m_choice or "")
        final_state = b_state
        if dec.status_code in ("DOMINANT_FILL_CORRECT", "DOMINANT_FILL_WRONG") and all_marked:
            final_choice = str(max(all_marked, key=lambda ch: float(q_confs.get(ch, 0.0))))
            final_state = "filled"
        elif final_state == "multiple" and not final_choice and all_marked:
            final_choice = " + ".join(str(x) for x in all_marked)
        elif final_state == "multiple" and not final_choice and q_confs:
            final_choice = " + ".join(str(k) for k, v in q_confs.items() if float(v or 0) >= 0.55)

        total_score += float(dec.marks_awarded)
        if dec.needs_review:
            counts["review"] += 1
        if final_state in ("multiple", "crossed", "half_filled", "erased", "empty"):
            counts[final_state] += 1
        if final_state != "empty" and dec.is_correct is True and final_state != "multiple":
            counts["correct"] += 1
        elif final_state not in ("empty", "multiple", "crossed") and dec.is_correct is False:
            counts["wrong"] += 1

        q_conf = float(q_item.get("confidence") or q_item.get("final_confidence") or 0.0)
        q_conf_pct = round(q_conf if q_conf > 1.0 else q_conf * 100.0, 1)
        row = {
            "question_number": qid_int, "is_true_false": is_tf, "bubble_state": final_state,
            "marked_choice": final_choice, "all_marked_choices": [str(x) for x in all_marked],
            "correct_choice": str(exp or ""), "is_correct": dec.is_correct if has_key else None,
            "assigned_weight": round(w, 2), "marks_awarded": round(float(dec.marks_awarded), 2) if has_key else None,
            "confidence": q_conf_pct, "needs_review": bool(dec.needs_review),
            "status_code": dec.status_code, "choice_confidences": q_confs, "ai_results": q_ai_res,
        }
        q_list.append(row)
        render_qs.append({
            "question_id": qid_int, "marked_choice": final_choice or None,
            "candidate_choice": q_item.get("candidate_choice"),
            "all_marked_choices": [str(x) for x in all_marked],
            "bubble_state": final_state, "correct_choice": exp,
            "is_correct": dec.is_correct if has_key else None,
            "actual_centers": q_item.get("actual_centers") or {},
            "ai_results": q_ai_res,
        })

    q_list.sort(key=lambda r: r["question_number"])
    canvas_src = base_prep.get("aligned_image")
    canvas_img = draw_template_annotated(canvas_src if canvas_src is not None else img, render_qs, mat, eff_dpi)
    ann_bytes = encode_display_jpeg(canvas_img, max_dim=1850, quality=86)
    ann_b64 = f"data:image/jpeg;base64,{base64.b64encode(ann_bytes).decode('ascii')}" if ann_bytes else ""

    return {
        "mode": mode, "mode_label": MODE_LABELS.get(mode, mode), "device_used": device_used,
        "prep_ms": round(prep_ms, 1), "ai_ms": round(ai_ms, 1), "finalize_ms": round(finalize_ms, 1),
        "total_ms": round(prep_ms + ai_ms + finalize_ms, 1), "total_crops": len(crops),
        "escalated_crops": int(esc_cnt), "total_questions": len(q_list),
        "score": round(total_score, 2) if has_key else None, "max_score": round(max_score, 2) if has_key else None,
        "score_percent": round((total_score / max(max_score, 1.0)) * 100.0, 1) if has_key else None,
        "counts": counts, "annotated_image_data_url": ann_b64, "questions": q_list,
    }


def _compute_diffs(left_qs: list[dict[str, Any]], right_qs: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], float]:
    l_map = {q["question_number"]: q for q in left_qs}
    r_map = {q["question_number"]: q for q in right_qs}
    diffs: list[dict[str, Any]] = []
    max_conf_delta = 0.0
    def _row(qnum: int) -> dict[str, Any]:
        lq, rq = l_map.get(qnum) or {}, r_map.get(qnum) or {}
        return {
            "question_number": qnum,
            "left_state": lq.get("bubble_state", ""), "right_state": rq.get("bubble_state", ""),
            "left_choice": lq.get("marked_choice", ""), "right_choice": rq.get("marked_choice", ""),
            "left_marks": lq.get("marks_awarded"), "right_marks": rq.get("marks_awarded"),
            "confidence_delta": round(abs(float(lq.get("confidence") or 0.0) - float(rq.get("confidence") or 0.0)), 1),
        }

    for qnum in sorted(set(l_map.keys()) | set(r_map.keys())):
        lq, rq = l_map.get(qnum) or {}, r_map.get(qnum) or {}
        conf_delta = round(abs(float(lq.get("confidence") or 0.0) - float(rq.get("confidence") or 0.0)), 1)
        if conf_delta > max_conf_delta:
            max_conf_delta = conf_delta
        if (lq.get("bubble_state"), lq.get("marked_choice"), lq.get("is_correct"), lq.get("marks_awarded")) != (
            rq.get("bubble_state"), rq.get("marked_choice"), rq.get("is_correct"), rq.get("marks_awarded")
        ):
            diffs.append(_row(qnum))
    return diffs, max_conf_delta


def compare_sheet_modes(
    *,
    file_bytes: bytes,
    filename: str,
    mode_left: str = "cascade",
    mode_right: str = "dual",
    template_id: str = "AUTO",
    dpi: int = 220,
    exam_id: int | None = None,
) -> tuple[int, dict[str, Any]]:
    """Compare two OMR engine modes side-by-side on any uploaded sheet without saving to DB."""
    if not file_bytes:
        return 400, {"success": False, "message": "لم يتم رفع أي ملف."}
    ml = mode_left if mode_left in VALID_ENGINE_MODES else "cascade"
    mr = mode_right if mode_right in VALID_ENGINE_MODES else "dual"
    eff_dpi_req = max(120, min(int(dpi or 220), 400))

    img, decode_err = _decode_uploaded_bytes(file_bytes, filename, eff_dpi_req)
    if img is None:
        return 400, {"success": False, "message": decode_err}

    from omr.api import _detect_template_from_sheet, _materialize_template_manifest
    from omr.providers.ai_verification import get_ai_verifier
    from omr.providers.master_yolo_verifier import resolve_ai_device
    from omr.providers.opencv_omr import OpenCVOMREngine

    tmp_path = ""
    try:
        with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as tf:
            tmp_path = tf.name
        ok, enc = cv2.imencode(".jpg", img, [int(cv2.IMWRITE_JPEG_QUALITY), 95])
        if ok:
            with open(tmp_path, "wb") as tf:
                tf.write(enc.tobytes())

        det = _detect_template_from_sheet(
            tmp_path,
            requested_template_id=str(template_id or "AUTO"),
            original_filename=filename,
            exam_id=exam_id,
            preloaded_img=img,
        )
        tpl = det[0] if det else None
        if not tpl or not isinstance(tpl.template_data, dict):
            reason = getattr(det, "reason", "") or "تعذر التعرف على قالب الورقة تلقائياً. يرجى اختيار القالب يدوياً من القائمة."
            return 400, {"success": False, "message": reason}
    finally:
        if tmp_path and os.path.exists(tmp_path):
            os.remove(tmp_path)

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    sheet_meta, v_key, v_marks = _resolve_registration_and_key(gray, exam_id)
    has_key = bool(sheet_meta.get("has_answer_key"))

    mat = _materialize_template_manifest(tpl)
    scoring_pol = OMRConfig.from_template(tpl.template_data).scoring
    paper_size = str(mat.get("paper_size", "A5")).upper()
    long_mm = 297.0 if "A4" in paper_size else 210.0
    h, w = img.shape[:2]
    calc_dpi = int(round(max(h, w) / (long_mm / 25.4)))
    eff_dpi = calc_dpi if (72 <= calc_dpi <= 2400) else eff_dpi_req
    tpl_dict = dict(mat)
    tpl_dict["expected_scan_dpi"] = eff_dpi

    engine = OpenCVOMREngine()
    t_prep_0 = time.perf_counter()
    base_prep = engine.prepare_sheet_candidates(
        input_data={"image": img},
        context={
            "template": tpl_dict,
            "dpi": eff_dpi,
            "include_choice_crops": "none",
            "answer_key": {"mcq_answers": {}, "marks_by_question": {}, "mcq_marks_per_question": 1.0},
        },
    )
    prep_ms = (time.perf_counter() - t_prep_0) * 1000.0
    crops = list(base_prep.get("sheet_ai_crops") or [])

    ai_verifier = get_ai_verifier()
    device_used = resolve_ai_device()

    left_res = _evaluate_single_pane(
        mode=ml, img=img, base_prep=base_prep, crops=crops, engine=engine,
        ai_verifier=ai_verifier, mat=mat, eff_dpi=eff_dpi, scoring_pol=scoring_pol,
        v_key=v_key, v_marks=v_marks, has_key=has_key, prep_ms=prep_ms, device_used=device_used,
    )
    right_res = _evaluate_single_pane(
        mode=mr, img=img, base_prep=base_prep, crops=crops, engine=engine,
        ai_verifier=ai_verifier, mat=mat, eff_dpi=eff_dpi, scoring_pol=scoring_pol,
        v_key=v_key, v_marks=v_marks, has_key=has_key, prep_ms=prep_ms, device_used=device_used,
    )
    diffs, max_conf_delta = _compute_diffs(left_res["questions"], right_res["questions"])

    return 200, {
        "success": True, "filename": filename, "template_id": tpl.id, "template_name": tpl.name,
        "detected_dpi": eff_dpi, "device_used": device_used, "sheet_meta": sheet_meta,
        "left": left_res, "right": right_res, "diffs": diffs, "diff_count": len(diffs),
        "max_confidence_delta": max_conf_delta, "total_questions": left_res["total_questions"],
    }
