"""CSV export (full or blind secret-number) & psychometrics for approved Gradebook data."""

from __future__ import annotations

import csv
import io
from typing import Any

import numpy as np
from django.http import HttpResponse

from exams.models.Exam import Exam
from omr.models.OMRQuestionResult import OMRQuestionResult
from omr.models.OMRSheetResult import OMRSheetResult
from omr.services.gradebook_helpers import (
    approved_envelopes_for_scope,
    calculate_grade_letter,
    parse_int_list,
    resolve_exam_max_score,
)
from omr.services.gradebook_queries import build_gradebook_roster_payload
from omr.services.review_approval_service import gradebook_submission_q
from submissions.models.Submission import Submission


def build_control_csv_response(exam: Exam, query_params: Any) -> HttpResponse:
    """Export 100% of approved-center students to UTF-8 BOM CSV (`full` or `blind_secret`)."""
    qp = query_params.copy()
    qp["all"] = "true"
    mode = str(qp.get("mode") or "full").strip().lower()
    is_blind = mode == "blind_secret"
    payload = build_gradebook_roster_payload(exam, qp)
    records = payload["records"]
    max_score = payload["max_score"]

    output = io.StringIO()
    output.write("\ufeff")
    writer = csv.writer(output)
    writer.writerow(["وزارة التربية والتعليم — الإدارة العامة للامتحانات والكنترول المركزي"])
    writer.writerow([f"كشف رصد الدرجات ({'سري أعمى بدون أسماء' if is_blind else 'رسمي كامل'}): {exam.title}"])
    writer.writerow([f"الدرجة العظمى: {max_score} | الحاضرون: {payload['stats']['present_count']} | الغائبون: {payload['stats']['absent_count']} | نسبة النجاح: {payload['stats']['pass_rate']}%"])
    writer.writerow([])

    if is_blind:
        writer.writerow(["م", "الرقم السري", "النموذج", "المظروف", "الحالة", "الدرجة", "العظمى", "النسبة %", "التقدير", "رقم الإيصال", "سلامة الختم"])
    else:
        writer.writerow(["م", "رقم الجلوس", "الرقم السري", "اسم الطالب", "المركز الامتحاني", "المظروف", "النموذج", "الحالة", "الدرجة", "العظمى", "النسبة %", "التقدير", "حالة الترحيل", "رقم الإيصال", "سلامة الختم"])

    for idx, r in enumerate(records, start=1):
        seal_txt = "سليم" if r["tamper_seal_ok"] is True else ("تحذير: تغيّر!" if r["tamper_seal_ok"] is False else "—")
        score_txt = "غ" if r["status"] == "absent" else r["score"]
        pct_txt = "—" if r["percent"] is None else f"{r['percent']}%"
        if is_blind:
            writer.writerow([idx, r["secret_number"], r["model_code"], r["envelope_code"], r["status_label"], score_txt, r["max_score"], pct_txt, r["grade"]["name_ar"], r["control_receipt_code"] or "—", seal_txt])
        else:
            disp_txt = "مرحّل ومقفل" if r["is_dispatched"] else ("—" if r["status"] == "absent" else "غير مرحّل")
            writer.writerow([idx, r["seat_number"], r["secret_number"], r["student_name"], r["center_name"], r["envelope_code"], r["model_code"], r["status_label"], score_txt, r["max_score"], pct_txt, r["grade"]["name_ar"], disp_txt, r["control_receipt_code"] or "—", seal_txt])

    suffix = "blind" if is_blind else "full"
    resp = HttpResponse(output.getvalue(), content_type="text/csv; charset=utf-8")
    resp["Content-Disposition"] = f'attachment; filename="gradebook_exam_{exam.id}_{suffix}.csv"'
    return resp


def build_psychometrics_payload(exam: Exam, query_params: Any) -> dict[str, Any]:
    """Item analysis, reliability & grade distribution scoped strictly to approved centers."""
    center_ids = parse_int_list(query_params.get("center_id") or query_params.get("center_ids"))
    approved_env_ids, _ = approved_envelopes_for_scope(exam, center_ids=center_ids)
    subs = list(
        Submission.objects.filter(exam=exam, envelope_id__in=approved_env_ids, is_deleted=False)
        .filter(gradebook_submission_q())
        .only("id", "total_score", "layout_result")
        .order_by("-total_score")
    ) if approved_env_ids else []

    n_students = len(subs)
    max_score = resolve_exam_max_score(exam, subs)
    if n_students == 0:
        return {
            "success": True,
            "exam_title": exam.title,
            "sample_size": 0,
            "max_score": max_score,
            "message": "لا توجد أوراق معتمدة للرصد في النطاق المحدد لإجراء التحليل الإحصائي.",
            "items": [],
            "grade_distribution": [],
            "cronbach_alpha": None,
        }

    scores = [float(s.total_score or 0.0) for s in subs]
    dist_map: dict[str, int] = {"A+": 0, "A": 0, "B+": 0, "B": 0, "C+": 0, "C": 0, "D+": 0, "D": 0, "F": 0}
    for sc in scores:
        pct = (sc / max(max_score, 1.0)) * 100.0
        code = calculate_grade_letter(pct)["code"]
        dist_map[code] = dist_map.get(code, 0) + 1
    grade_distribution = [{"code": k, "count": v, "percent": round((v / n_students) * 100.0, 1)} for k, v in dist_map.items()]
    pass_rate = round((sum(1 for sc in scores if sc >= max_score * 0.5) / n_students) * 100.0, 1)

    if n_students < 2:
        return {
            "success": True,
            "exam_title": exam.title,
            "sample_size": n_students,
            "max_score": max_score,
            "avg_score": round(float(np.mean(scores)), 2),
            "pass_rate": pass_rate,
            "grade_distribution": grade_distribution,
            "cronbach_alpha": None,
            "items": [],
            "message": "يتطلب التحليل السيكومتري للأسئلة ورقتين على الأقل.",
        }

    latest_sr_map: dict[int, int] = {}
    for sr in OMRSheetResult.objects.filter(submission_id__in=[s.id for s in subs], is_deleted=False).order_by("id").values("id", "submission_id"):
        latest_sr_map[sr["submission_id"]] = sr["id"]

    k_split = max(1, int(round(n_students * 0.27)))
    upper_sr = {latest_sr_map[s.id] for s in subs[:k_split] if s.id in latest_sr_map}
    lower_sr = {latest_sr_map[s.id] for s in subs[-k_split:] if s.id in latest_sr_map}
    all_sr = list(latest_sr_map.values())

    q_rows = list(
        OMRQuestionResult.objects.filter(sheet_result_id__in=all_sr, is_deleted=False)
        .values("sheet_result_id", "question_number", "final_marked_choice", "marked_choice", "correct_choice", "is_correct")
    )
    q_stats: dict[int, dict[str, Any]] = {}
    for r in q_rows:
        qn = int(r["question_number"] or 0)
        st = q_stats.setdefault(qn, {
            "question_number": qn, "correct_choice": r["correct_choice"] or "",
            "total": 0, "correct": 0, "upper_ok": 0, "lower_ok": 0,
            "distractors": {"1": 0, "2": 0, "3": 0, "4": 0, "صح": 0, "خطأ": 0, "empty": 0},
        })
        st["total"] += 1
        ch = str(r["final_marked_choice"] or r["marked_choice"] or "").strip()
        if not ch:
            st["distractors"]["empty"] += 1
        elif ch in st["distractors"]:
            st["distractors"][ch] += 1
        if r["is_correct"]:
            st["correct"] += 1
            if r["sheet_result_id"] in upper_sr:
                st["upper_ok"] += 1
            if r["sheet_result_id"] in lower_sr:
                st["lower_ok"] += 1

    items: list[dict[str, Any]] = []
    for qn in sorted(q_stats.keys()):
        st = q_stats[qn]
        p_val = round(st["correct"] / max(1, st["total"]), 3)
        d_val = round((st["upper_ok"] - st["lower_ok"]) / max(1, k_split), 3)
        level = "صعب" if p_val < 0.3 else ("سهل" if p_val > 0.8 else "متوسط")
        items.append({
            "question_number": qn,
            "correct_choice": st["correct_choice"],
            "difficulty_p": p_val,
            "discrimination_d": d_val,
            "difficulty_label": level,
            "total_responses": st["total"],
            "correct_count": st["correct"],
            "distractors": st["distractors"],
        })

    return {
        "success": True,
        "exam_title": exam.title,
        "sample_size": n_students,
        "max_score": max_score,
        "avg_score": round(float(np.mean(scores)), 2),
        "std_dev": round(float(np.std(scores)), 2),
        "pass_rate": pass_rate,
        "grade_distribution": grade_distribution,
        "items": items,
    }
