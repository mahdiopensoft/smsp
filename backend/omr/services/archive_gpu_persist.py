"""Policy scoring and atomic PostgreSQL persistence for the parallel archive GPU pipeline."""

from __future__ import annotations

import dataclasses
import hashlib
import json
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


def resolve_exam_template(exam: Exam, submissions: list[Submission]) -> ExamTemplate | None:
    """Resolve the active ExamTemplate once per batch from archived metadata or exam."""
    for sub in submissions:
        tid = (sub.layout_result or {}).get("template_id")
        if str(tid or "").isdigit():
            tpl = ExamTemplate.objects.filter(pk=int(tid), is_deleted=False).first()
            if tpl:
                return tpl
    q_count = 0
    for sub in submissions:
        ver = sub.exam_version
        qs = ((getattr(ver, "answer_key_snapshot", None) or {}).get("questions") or {}) if ver else {}
        if qs:
            q_count = len(qs)
            break
    qs_tpl = ExamTemplate.objects.filter(is_active=True, is_deleted=False).order_by("-id")
    if q_count == 50:
        cand = qs_tpl.filter(name__icontains="50").first()
        if cand:
            return cand
    return qs_tpl.first()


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
    final_status = Submission.Status.NEEDS_REVIEW if ambiguous_cnt > 0 else Submission.Status.COMPLETED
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
