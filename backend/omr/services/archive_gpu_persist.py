"""Policy scoring and atomic PostgreSQL persistence for the parallel archive GPU pipeline."""

from __future__ import annotations

import dataclasses
import hashlib
import json
import logging
from typing import Any

from django.db import transaction
from django.utils import timezone

from exams.models.Exam import Exam
from omr.grading_policy import evaluate_question_score
from omr.models.OMRProcessingJob import OMRProcessingJob
from omr.models.OMRQuestionResult import OMRQuestionResult
from omr.models.OMRSheetResult import OMRSheetResult
from submissions.models.Submission import Submission
from submissions.models.SubmissionBatch import SubmissionBatch
from templates_engine.models.ExamTemplate import ExamTemplate

logger = logging.getLogger("omr.archive_gpu_persist")


def _is_english_text(text: str) -> bool:
    low = (text or "").lower()
    return any(k in low for k in ("ltr", "english", "إنجليز", "انجليز"))


def _tpl_counts(tpl: ExamTemplate) -> tuple[int, int, int]:
    td = tpl.template_data if isinstance(tpl.template_data, dict) else {}
    mqs = td.get("mcq_questions") or []
    tf_cnt = sum(1 for q in mqs if str(q.get("question_type") or q.get("type") or "").lower() in ("true_false", "tf") or len(q.get("choices") or []) == 2)
    return len(mqs), tf_cnt, len(mqs) - tf_cnt


def _build_dynamic_exam_template(
    exam: Exam, sample_ver: Any, *, explicit_paper_layout: str | None = None
) -> ExamTemplate | None:
    """Auto-generate a calibrated active ExamTemplate matching printed geometry (A4/A5 landscape or full A4)."""
    from templates_engine.builder import TemplateBuilderService

    orders = list(sample_ver.question_orders.select_related("question").order_by("orderIndex")) if sample_ver else []
    tf_orders = [
        o for o in orders
        if "true" in str(getattr(o.question, "questionType", "") or "").lower()
        or "tf" in str(getattr(o.question, "questionType", "") or "").lower()
    ]
    tf_ids = {o.id for o in tf_orders}
    mcq_orders = [o for o in orders if o.id not in tf_ids]
    total_q = len(orders)
    if total_q == 0:
        return None
    is_ltr = _is_english_text(f"{exam.title or ''} {getattr(getattr(exam, 'subject', None), 'name', '') or ''}")
    sections = []
    if tf_orders:
        sections.append({"id": "sec_tf", "title": "True / False" if is_ltr else "صح وخطأ", "from_q": tf_orders[0].orderIndex, "to_q": tf_orders[-1].orderIndex, "type": "true_false", "choices": ["T", "F"] if is_ltr else ["صح", "خطأ"]})
    if mcq_orders:
        sections.append({"id": "sec_mcq", "title": "Multiple Choice" if is_ltr else "اختيار من متعدد", "from_q": mcq_orders[0].orderIndex, "to_q": mcq_orders[-1].orderIndex, "type": "mcq", "choices": ["A", "B", "C", "D"] if is_ltr else ["1", "2", "3", "4"]})
    lay = str(explicit_paper_layout or "").strip().lower()
    is_target_a4 = (lay == "full_a4") or (lay == "" and total_q > 60)
    cols_cnt = 3 if total_q <= 30 else (4 if total_q <= 120 else 5)
    inst_type = str(getattr(exam, "institution_type", None) or "school").strip().lower()
    inst_label = {"school": "مدرسي", "university": "جامعي", "institute": "معاهد"}.get(inst_type, "مدرسي")
    dir_label = "إنجليزي LTR" if is_ltr else "عربي"
    size_label = "A4" if is_target_a4 else "A5"
    tpl_name = f"قالب قياسي — {inst_label} ({dir_label}) — {size_label} — {total_q} سؤال ({len(tf_orders)} صح/خطأ + {len(mcq_orders)} اختيار)"
    dyn_cfg: dict[str, Any] = {
        "template_id": f"std_{inst_type}_{'ltr' if is_ltr else 'rtl'}_{size_label.lower()}_{total_q}_{len(tf_orders)}tf",
        "template_name": tpl_name,
        "name": tpl_name,
        "institution_type": inst_type,
        "display_mode": "full_a4" if is_target_a4 else "compact_a5",
        "paper": {"size": size_label, "dpi": 300, "width_mm": 210.0, "height_mm": 297.0 if is_target_a4 else 148.5, "orientation": "portrait" if is_target_a4 else "landscape"},
        "paper_size": size_label,
        "total_mcq": total_q,
        "bound_exam_ids": [int(exam.id)],
        "questions": {
            "metadata": {"num_questions": total_q},
            "layout": {
                "columns_count": cols_cnt,
                "choices_count": 4,
                "row_spacing_mm": 12.8 if is_target_a4 else 5.4,
                "bubble_radius_mm": 2.1,
                "bubble_type": "letters" if is_ltr else "numbers",
                "tf_bubble_type": "english" if is_ltr else "arabic",
                "layout_direction": "ltr" if is_ltr else "rtl",
            },
            "sections": sections,
        },
    }
    dyn_contract = TemplateBuilderService().build_from_designer_config(dyn_cfg)
    dyn_cfg["fiducial_marks"] = [f.model_dump() for f in dyn_contract.fiducial_marks]
    dyn_cfg["mcq_questions"] = [q.model_dump() for q in dyn_contract.mcq_questions]
    w_mm, h_mm = (210.0, 297.0) if is_target_a4 else ((297.0, 210.0) if lay == "a4" else (210.0, 148.5))
    tpl_new, _ = ExamTemplate.objects.update_or_create(
        name=tpl_name,
        defaults={"template_data": dyn_cfg, "paper_width_mm": w_mm, "paper_height_mm": h_mm, "is_active": True, "is_deleted": False},
    )
    logger.info("Auto-generated dynamic template for exam %s: %s (%d Qs: %d TF + %d MCQ, layout=%s)", exam.id, tpl_new.name, total_q, len(tf_orders), len(mcq_orders), lay or "auto")
    return tpl_new


def _bind_exam_to_template(tpl: ExamTemplate, exam_id: int) -> None:
    td = dict(tpl.template_data) if isinstance(tpl.template_data, dict) else {}
    bound = [int(x) for x in (td.get("bound_exam_ids") or []) if str(x).isdigit()]
    if int(exam_id) not in bound:
        bound.append(int(exam_id))
        td["bound_exam_ids"] = bound
        tpl.template_data = td
        tpl.save(update_fields=["template_data"])


def _match_active_template(exam: Exam, sample_ver: Any) -> ExamTemplate | None:
    all_tpls = list(ExamTemplate.objects.filter(is_active=True, is_deleted=False).order_by("-id"))
    for tpl in all_tpls:
        td = tpl.template_data if isinstance(tpl.template_data, dict) else {}
        bound = [int(x) for x in (td.get("bound_exam_ids") or []) if str(x).isdigit()]
        if int(exam.id) in bound:
            return tpl

    q_count, exp_tf, exp_mcq = 0, -1, -1
    if sample_ver:
        q_count = len((getattr(sample_ver, "answer_key_snapshot", None) or {}).get("questions") or {})
        orders = list(sample_ver.question_orders.select_related("question").order_by("orderIndex"))
        if orders:
            q_count = len(orders)
            exp_tf = sum(1 for o in orders if "true" in str(getattr(o.question, "questionType", "") or "").lower() or "tf" in str(getattr(o.question, "questionType", "") or "").lower())
            exp_mcq = q_count - exp_tf

    subj_name = getattr(getattr(exam, "subject", None), "name", "") or ""
    is_exam_ltr = _is_english_text(f"{exam.title or ''} {subj_name}")
    exam_inst = str(getattr(exam, "institution_type", None) or "school").strip().lower()
    candidates: list[tuple[tuple[int, int, int, int, int, int], ExamTemplate]] = []
    for tpl in all_tpls:
        t_tot, t_tf, t_mcq = _tpl_counts(tpl)
        if q_count and t_tot != q_count:
            continue
        t_name = tpl.name or ""
        td = tpl.template_data if isinstance(tpl.template_data, dict) else {}
        t_dir = str(((td.get("questions") or {}).get("layout") or {}).get("layout_direction") or "").strip().lower()
        if (_is_english_text(t_name) or t_dir == "ltr") != is_exam_ltr:
            continue
        t_inst = str(td.get("institution_type") or "school").strip().lower()
        t_inst_norm = "school" if t_inst == "school_en" else t_inst
        inst_hit = 1 if t_inst_norm == exam_inst else 0
        tf_hit = 1 if (exp_tf >= 0 and t_tf == exp_tf and t_mcq == exp_mcq) else 0
        standard_hit = 1 if any(k in t_name for k in ("قالب قياسي", "وزارة التربية", "الثانوية العامة", "نموذج اختبار")) else 0
        title_hit = 1 if (exam.title and exam.title.strip() in t_name) else 0
        candidates.append(((inst_hit, tf_hit, standard_hit, title_hit, 1 if t_tot == q_count else 0, tpl.id), tpl))
    if not candidates:
        return None
    candidates.sort(key=lambda item: item[0], reverse=True)
    return candidates[0][1]


def ensure_exam_template_for_print(exam: Exam, *, paper_layout: str | None = None) -> ExamTemplate | None:
    """Resolve or create and bind the authoritative active ExamTemplate at OMR print approval."""
    sample_ver = exam.versions.filter(is_deleted=False).order_by("id").first()
    matched = _match_active_template(exam, sample_ver)
    if matched is not None:
        _bind_exam_to_template(matched, exam.id)
        return matched
    if sample_ver is not None:
        return _build_dynamic_exam_template(exam, sample_ver, explicit_paper_layout=paper_layout)
    return None


def resolve_exam_template(exam: Exam, submissions: list[Submission]) -> ExamTemplate | None:
    """Resolve exact matching ExamTemplate (saved ID -> bound print ID -> direction/counts -> dynamic)."""
    for sub in submissions:
        tid = (sub.layout_result or {}).get("template_id")
        if str(tid or "").isdigit():
            tpl = ExamTemplate.objects.filter(pk=int(tid), is_deleted=False).first()
            if tpl:
                return tpl
    sample_ver = next((s.exam_version for s in submissions if s.exam_version), None)
    matched = _match_active_template(exam, sample_ver)
    if matched is not None:
        return matched
    if sample_ver is not None:
        try:
            return _build_dynamic_exam_template(exam, sample_ver)
        except Exception:
            logger.exception("Dynamic template generation failed for exam %s", exam.id)
            raise
    return None


def build_version_cache(submissions: list[Submission], scoring_pol: Any) -> dict[int, tuple]:
    """Preload answer keys, weights, snapshots, and hashes once per ExamVersion."""
    cache: dict[int, tuple] = {}
    pol_dict = dataclasses.asdict(scoring_pol) if dataclasses.is_dataclass(scoring_pol) else dict(getattr(scoring_pol, "__dict__", {}))
    pol_hash = hashlib.sha256(json.dumps(pol_dict, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")).hexdigest()
    for sub in submissions:
        ver = sub.exam_version
        if not ver or ver.id in cache:
            continue
        v_key, v_marks = ver.get_answer_key_and_weights()
        ak_snap = {
            str(k): {"correct": v_key.get(k), "weight": float(v_marks.get(k, 1.0))}
            for k in sorted(v_key.keys(), key=lambda x: int(x) if str(x).isdigit() else str(x))
        }
        ak_hash = hashlib.sha256(json.dumps(ak_snap, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()
        cache[ver.id] = (v_key, v_marks, ak_snap, ak_hash, pol_dict, pol_hash)
    return cache


def score_and_persist_sheet(
    *,
    sub: Submission,
    batch: SubmissionBatch,
    tpl: ExamTemplate,
    engine_res: Any,
    scoring_pol: Any,
    ver_cache: dict[int, tuple],
    actual_sha: str,
    eff_dpi: int,
    elapsed_ms: float,
) -> tuple[str, str]:
    """Apply active scoring policy (incl. tf_double_bubble_policy) and persist atomically."""
    data = engine_res.data or {}
    questions_raw = data.get("questions") or []
    ver_entry = ver_cache.get(sub.exam_version_id) if sub.exam_version_id else None
    if ver_entry is None:
        return Submission.Status.FAILED, "نموذج الاختبار غير مرتبط بهذه الورقة في الأرشيف."

    v_key, v_marks, ak_snap, ak_hash, pol_dict, pol_hash = ver_entry
    re_score = 0.0
    re_max = 0.0
    re_correct = 0
    re_wrong = 0
    re_empty = 0
    re_answered = 0
    ambiguous_cnt = 0
    conf_vals: list[float] = []
    q_objs_data: list[dict[str, Any]] = []

    for q_item in questions_raw:
        qid_str = str(q_item.get("question_id") or q_item.get("q") or 1)
        exp = v_key.get(qid_str)
        w = float(v_marks.get(qid_str, 1.0))
        re_max += w
        m_choice = q_item.get("marked_choice") or q_item.get("marked")
        all_marked = q_item.get("all_marked_choices") or ([m_choice] if m_choice else [])
        b_state = str(q_item.get("bubble_state") or ("filled" if m_choice else "empty")).lower()
        q_choices = q_item.get("choices") or []
        q_dark = q_item.get("darkness_values") or {}
        q_confs = q_item.get("choice_confidences") or {}
        q_type = str(q_item.get("question_type") or q_item.get("type") or "").lower()
        is_tf = (
            "true" in q_type or "false" in q_type or q_type == "tf"
            or len(q_choices) == 2 or len(q_dark) == 2 or len(q_confs) == 2
            or (bool(all_marked) and all(str(c).strip().upper() in ("صح", "ص", "خطأ", "خ", "T", "F", "TRUE", "FALSE") for c in all_marked))
        )

        dec = evaluate_question_score(
            marked_choice=m_choice, all_marked_choices=all_marked, bubble_state=b_state,
            correct_choice=exp, max_mark=w, policy=scoring_pol,
            choice_confidences=q_confs, is_true_false=is_tf,
        )
        final_choice = m_choice
        final_state = b_state
        if dec.status_code in ("DOMINANT_FILL_CORRECT", "DOMINANT_FILL_WRONG") and all_marked:
            final_choice = max(all_marked, key=lambda ch: float(q_confs.get(ch, 0.0)))
            final_state = "filled"

        re_score += dec.marks_awarded
        if dec.needs_review:
            ambiguous_cnt += 1
        if final_state == "empty" and not final_choice:
            re_empty += 1
        else:
            re_answered += 1
            if dec.is_correct is True:
                re_correct += 1
            elif dec.is_correct is False:
                re_wrong += 1

        q_conf = float(q_item.get("confidence") or q_item.get("final_confidence") or 0.0)
        if q_conf > 1.0:
            q_conf = q_conf / 100.0
        conf_vals.append(q_conf)
        q_objs_data.append({
            "question_number": int(qid_str) if qid_str.isdigit() else 0,
            "marked_choice": str(final_choice or ""),
            "candidate_choice": str(m_choice or ""),
            "final_marked_choice": str(final_choice or ""),
            "original_marked_choice": str(m_choice or ""),
            "original_bubble_state": b_state,
            "correct_choice": str(exp or ""),
            "is_correct": dec.is_correct,
            "bubble_state": final_state,
            "choice_confidences": q_confs,
            "final_confidence": round(q_conf, 4),
            "decision_confidence": round(q_conf, 4),
            "needs_review": bool(dec.needs_review),
            "assigned_weight": w,
            "marks_awarded": dec.marks_awarded,
            "darkness_values": q_dark or None,
        })

    overall_conf = round(sum(conf_vals) / len(conf_vals), 4) if conf_vals else 0.0
    is_blank_sheet = len(questions_raw) > 0 and re_answered == 0
    final_status = Submission.Status.NEEDS_REVIEW if (ambiguous_cnt > 0 or is_blank_sheet) else Submission.Status.COMPLETED
    score_pct = round((re_score / max(re_max, 1.0)) * 100.0, 1)
    prev_layout = dict(sub.layout_result or {})
    prev_layout.update({
        "template_id": tpl.id,
        "template_name": tpl.name,
        "detected_dpi": eff_dpi,
        "max_score": round(re_max, 2),
        "score_percent": score_pct,
        "total_questions": len(questions_raw),
        "ambiguous_count": ambiguous_cnt,
        "is_blank_sheet": is_blank_sheet,
        "answer_key_hash": ak_hash,
        "scoring_policy_hash": pol_hash,
        "answer_key_snapshot": ak_snap,
        "scoring_policy_snapshot": pol_dict,
    })

    fp = OMRProcessingJob.calculate_fingerprint(actual_sha, str(sub.exam_version_id or "auto"))
    with transaction.atomic():
        Submission.objects.filter(pk=sub.id).update(
            batch=batch, status=final_status, total_score=round(re_score, 2),
            mcq_score=round(re_score, 2), overall_confidence=overall_conf,
            error_message="", current_engine="archive_gpu_batched",
            layout_result=prev_layout,
        )
        old_sr_ids = list(
            OMRSheetResult.objects.filter(submission=sub, is_deleted=False).values_list("id", flat=True)
        )
        if old_sr_ids:
            OMRQuestionResult.objects.filter(sheet_result_id__in=old_sr_ids, is_deleted=False).update(is_deleted=True)
            OMRSheetResult.objects.filter(id__in=old_sr_ids).update(is_deleted=True)
        sr = OMRSheetResult.objects.create(
            submission=sub, status=final_status, confidence=overall_conf,
            total_questions=len(questions_raw), answered_questions=re_answered,
            correct_answers=re_correct, wrong_answers=re_wrong,
            unanswered=re_empty, ambiguous_count=ambiguous_cnt,
            mcq_score=round(re_score, 2), mcq_max_score=round(re_max, 2),
            provider_used="archive_gpu_batched", processing_time_ms=round(elapsed_ms, 1),
            template_version=str(tpl.id),
        )
        OMRQuestionResult.objects.bulk_create([
            OMRQuestionResult(sheet_result=sr, **qd) for qd in q_objs_data
        ])
        OMRProcessingJob.objects.create(
            batch=batch, submission=sub, source_file_hash=actual_sha,
            processing_fingerprint=fp, status=OMRProcessingJob.Status.COMPLETED,
            started_at=timezone.now(), completed_at=timezone.now(),
            result_summary={"status": final_status, "score": round(re_score, 2), "ambiguous": ambiguous_cnt},
        )
    return final_status, ""
