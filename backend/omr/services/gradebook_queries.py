"""Server-side Gradebook query services (centers readiness, student roster, dispatch receipts)."""

from __future__ import annotations

import json
from typing import Any

from django.db.models import Count

from exams.models.Exam import Exam
from exams.models.ExamPrintEnvelope import ExamPrintEnvelope
from exams.models.StudentExamRegistration import StudentExamRegistration
from omr.services.admin_status_service import (
    ADMIN_STATUS_ABSENT,
    ADMIN_STATUS_REGULAR,
    get_admin_status_label,
    get_submission_admin_status,
)
from omr.services.gradebook_helpers import (
    approved_envelopes_for_scope,
    approved_registrations_q,
    calculate_grade_letter,
    get_exam_envelope_center_map,
    is_submission_dispatched,
    parse_int_list,
    resolve_exam_max_score,
    verify_submission_seal,
)
from omr.services.review_approval_service import GRADEBOOK_READY_STATUSES, gradebook_submission_q
from submissions.models.GradeDispatchBatch import GradeDispatchBatch
from submissions.models.Submission import Submission


def build_exam_gradebook_centers(exam: Exam, *, center_ids: list[int] | None = None) -> dict[str, Any]:
    """Return every exam center with strict review-approval & dispatch readiness metrics."""
    envs, cmap = get_exam_envelope_center_map(exam)
    cset = set(center_ids or [])

    groups: dict[int | None, dict[str, Any]] = {}
    env_to_cid: dict[int, int | None] = {}
    for e in envs:
        cid, ccode, cname = cmap.get(e.id, (None, "", "مركز غير محدد"))
        if cset and cid not in cset:
            continue
        env_to_cid[e.id] = cid
        ctr = e.exam_center
        dir_obj = ctr.directorate if ctr else None
        gov_obj = dir_obj.fk_governorate if dir_obj else None
        g = groups.setdefault(cid, {
            "center_id": cid, "center_code": ccode, "center_name": cname,
            "governorate_id": gov_obj.id if gov_obj else exam.governorate_id,
            "governorate_name": gov_obj.name_ar if gov_obj else (exam.governorate.name_ar if exam.governorate else ""),
            "directorate_id": dir_obj.id if dir_obj else exam.directorate_id,
            "directorate_name": dir_obj.name_ar if dir_obj else (exam.directorate.name_ar if exam.directorate else ""),
            "envelopes_total": 0, "envelopes_review_approved": 0, "approved_for_gradebook": False,
            "center_review_approved_at": None, "envelope_ids": [], "envelope_codes": [],
            "registered_count": 0, "present_count": 0, "blank_count": 0, "absent_count": 0,
            "dispatched_count": 0, "tampered_count": 0, "scores": [], "last_receipt_code": "",
        })
        g["envelopes_total"] += 1
        g["envelope_ids"].append(e.id)
        g["envelope_codes"].append(e.envelope_code)
        if e.status == ExamPrintEnvelope.Status.REVIEW_APPROVED:
            g["envelopes_review_approved"] += 1
        if e.center_review_approved_at and not g["center_review_approved_at"]:
            g["center_review_approved_at"] = e.center_review_approved_at.strftime("%Y-%m-%d %H:%M")

    all_env_ids = list(env_to_cid.keys())
    if all_env_ids:
        reg_counts = dict(
            StudentExamRegistration.objects.filter(examVersion__exam=exam, envelope_id__in=all_env_ids, is_deleted=False)
            .values("envelope_id").annotate(c=Count("id")).values_list("envelope_id", "c")
        )
        for eid, cnt in reg_counts.items():
            cid = env_to_cid.get(eid)
            if cid in groups:
                groups[cid]["registered_count"] += int(cnt)

    approved_subs = list(
        Submission.objects.filter(exam=exam, envelope_id__in=all_env_ids, is_deleted=False)
        .filter(gradebook_submission_q())
        .only("id", "envelope_id", "status", "total_score", "mcq_score", "layout_result")
    ) if all_env_ids else []
    max_score = resolve_exam_max_score(exam, approved_subs)
    pass_threshold = max_score * 0.5

    for s in approved_subs:
        cid = env_to_cid.get(s.envelope_id)
        if cid not in groups:
            continue
        g = groups[cid]
        lr = s.layout_result or {}
        ast = get_submission_admin_status(s)
        if ast == ADMIN_STATUS_ABSENT:
            g["absent_count"] += 1
        else:
            g["present_count"] += 1
            if lr.get("is_blank_sheet"):
                g["blank_count"] += 1
            if s.total_score is not None:
                g["scores"].append(float(s.total_score))
        if is_submission_dispatched(s):
            g["dispatched_count"] += 1
            rc = str(lr.get("control_receipt_code") or "")
            if rc:
                g["last_receipt_code"] = rc
            if verify_submission_seal(s) is False:
                g["tampered_count"] += 1

    rows: list[dict[str, Any]] = []
    for g in groups.values():
        approved = g["envelopes_total"] > 0 and g["envelopes_review_approved"] == g["envelopes_total"] and bool(g["center_review_approved_at"])
        g["approved_for_gradebook"] = approved
        scores = g.pop("scores")
        if approved:
            g["absent_count"] = max(g["absent_count"], g["registered_count"] - g["present_count"])
            g["avg_score"] = round(sum(scores) / len(scores), 2) if scores else 0.0
            passed = sum(1 for v in scores if v >= pass_threshold)
            g["pass_rate"] = round((passed / len(scores)) * 100.0, 1) if scores else 0.0
        else:
            g["absent_count"] = 0
            g["avg_score"] = None
            g["pass_rate"] = None
        if not approved:
            g["dispatch_status"] = "locked"
            g["dispatch_status_label"] = "بانتظار اعتماد التدقيق"
        elif g["present_count"] == 0 and g["absent_count"] == 0:
            g["dispatch_status"] = "empty"
            g["dispatch_status_label"] = "لا توجد سجلات"
        elif g["dispatched_count"] >= g["present_count"] and g["present_count"] > 0:
            g["dispatch_status"] = "dispatched"
            g["dispatch_status_label"] = "مرحل للكنترول"
        elif g["dispatched_count"] > 0:
            g["dispatch_status"] = "partial"
            g["dispatch_status_label"] = "ترحيل جزئي"
        else:
            g["dispatch_status"] = "ready"
            g["dispatch_status_label"] = "جاهز للترحيل"
        rows.append(g)

    rows.sort(key=lambda r: (0 if r["approved_for_gradebook"] else 1, r["center_code"] or "", r["center_name"] or ""))
    approved_rows = [r for r in rows if r["approved_for_gradebook"]]
    return {
        "success": True,
        "exam_id": exam.id,
        "exam_title": exam.title,
        "max_score": max_score,
        "summary": {
            "total_centers": len(rows),
            "approved_centers": len(approved_rows),
            "locked_centers": len(rows) - len(approved_rows),
            "approved_registered": sum(r["registered_count"] for r in approved_rows),
            "approved_present": sum(r["present_count"] for r in approved_rows),
            "approved_absent": sum(r["absent_count"] for r in approved_rows),
            "approved_dispatched": sum(r["dispatched_count"] for r in approved_rows),
            "tampered_count": sum(r["tampered_count"] for r in approved_rows),
        },
        "results": rows,
    }


def build_gradebook_roster_payload(exam: Exam, query_params: Any) -> dict[str, Any]:
    """Build strictly-gated student gradebook roster (absent counted ONLY in approved centers)."""
    center_ids = parse_int_list(query_params.get("center_id") or query_params.get("center_ids"))
    env_param = query_params.get("envelope_id")
    env_id = int(env_param) if (env_param and str(env_param).isdigit()) else None

    approved_env_ids, cmap = approved_envelopes_for_scope(exam, center_ids=center_ids, envelope_id=env_id)
    regs_qs = (
        StudentExamRegistration.objects.filter(examVersion__exam=exam, is_deleted=False)
        .filter(approved_registrations_q(approved_env_ids))
        .select_related("student_profile", "examVersion", "envelope", "exam_center")
        .order_by("envelope__envelope_code", "envelope_serial", "seatNumber", "id")
    )
    subs_list = list(
        Submission.objects.filter(exam=exam, envelope_id__in=approved_env_ids, is_deleted=False)
        .filter(gradebook_submission_q())
        .only("id", "registration_id", "envelope_id", "status", "total_score", "mcq_score", "overall_confidence", "layout_result")
    ) if approved_env_ids else []
    sub_by_reg = {int(s.registration_id): s for s in subs_list if s.registration_id}
    max_score = resolve_exam_max_score(exam, subs_list)
    pass_threshold = max_score * 0.5

    all_regs = list(regs_qs)
    search = str(query_params.get("search") or "").strip().lower()
    st_filter = str(query_params.get("status") or query_params.get("result_status") or "").strip().lower()
    disp_filter = str(query_params.get("dispatch_status") or "").strip().lower()
    model_filter = str(query_params.get("version") or query_params.get("model_code") or "").strip().lower()

    present_cnt = 0
    absent_cnt = 0
    blank_cnt = 0
    dispatched_cnt = 0
    tampered_cnt = 0
    passed_cnt = 0
    score_vals: list[float] = []
    full_rows: list[dict[str, Any]] = []

    for reg in all_regs:
        sub = sub_by_reg.get(reg.id)
        sp = reg.student_profile
        cid, ccode, cname = cmap.get(reg.envelope_id or -1, (reg.exam_center_id, "", ""))
        env_code = reg.envelope.envelope_code if reg.envelope else ""
        model_code = reg.examVersion.versionCode if reg.examVersion else ""
        s_name = getattr(sp, "name_ar", "") if sp else ""
        seat = str(reg.seatNumber or "")
        secret = str(reg.secretNumber or "")

        ast = ADMIN_STATUS_ABSENT if sub is None else get_submission_admin_status(sub)
        if sub is None or ast == ADMIN_STATUS_ABSENT:
            absent_cnt += 1
            row_status, row_status_label = "absent", ("غائب (معتمد بالورقة)" if sub is not None else "غائب")
            score_val, pct = None, 0.0
            grade = {"code": "غ", "name_ar": "غائب", "color": "error"}
            dispatched = is_submission_dispatched(sub) if sub is not None else False
            if dispatched:
                dispatched_cnt += 1
            lr = (sub.layout_result or {}) if sub is not None else {}
            receipt_code, dispatched_at = str(lr.get("control_receipt_code") or ""), str(lr.get("dispatched_at") or "")
            seal_ok = verify_submission_seal(sub) if sub is not None else None
            if seal_ok is False:
                tampered_cnt += 1
            is_blank = bool(lr.get("is_blank_sheet")) if sub is not None else False
        else:
            present_cnt += 1
            lr = sub.layout_result or {}
            is_blank = bool(lr.get("is_blank_sheet"))
            if is_blank:
                blank_cnt += 1
            score_val = round(float(sub.total_score or 0.0), 2)
            score_vals.append(score_val)
            pct = round((score_val / max(max_score, 1.0)) * 100.0, 1)
            if score_val >= pass_threshold:
                passed_cnt += 1
            grade = calculate_grade_letter(pct)
            dispatched = is_submission_dispatched(sub)
            if dispatched:
                dispatched_cnt += 1
            receipt_code, dispatched_at = str(lr.get("control_receipt_code") or ""), str(lr.get("dispatched_at") or "")
            seal_ok = verify_submission_seal(sub)
            if seal_ok is False:
                tampered_cnt += 1
            if ast != ADMIN_STATUS_REGULAR:
                row_status, row_status_label = ast, get_admin_status_label(ast)
            elif is_blank:
                row_status, row_status_label = "blank_reviewed", "حاضر (ورقة غير مظلّلة)"
            elif sub.status == Submission.Status.REVIEWED:
                row_status, row_status_label = "reviewed", "معتمد بعد التدقيق"
            elif sub.status in GRADEBOOK_READY_STATUSES:
                row_status, row_status_label = "present", "حاضر ومصحّح"
            else:
                row_status, row_status_label = sub.status, sub.get_status_display()

        if st_filter == "present" and row_status == "absent":
            continue
        if st_filter == "absent" and row_status != "absent":
            continue
        if st_filter == "blank" and not is_blank:
            continue
        if st_filter == "passed" and not (score_val is not None and score_val >= pass_threshold):
            continue
        if st_filter == "failed" and not (score_val is not None and score_val < pass_threshold):
            continue
        if disp_filter == "dispatched" and not dispatched:
            continue
        if disp_filter == "pending" and (dispatched or row_status == "absent"):
            continue
        if model_filter and model_code.lower() != model_filter:
            continue
        if search and not any(search in v.lower() for v in (seat, secret, s_name, env_code, cname, receipt_code)):
            continue

        full_rows.append({
            "registration_id": reg.id,
            "submission_id": sub.id if sub else None,
            "envelope_id": reg.envelope_id,
            "envelope_code": env_code,
            "envelope_serial": reg.envelope_serial,
            "center_id": cid,
            "center_code": ccode,
            "center_name": cname,
            "seat_number": seat,
            "secret_number": secret,
            "student_name": s_name,
            "model_code": model_code,
            "status": row_status,
            "status_label": row_status_label,
            "is_blank_sheet": is_blank,
            "score": score_val,
            "max_score": max_score,
            "percent": pct if score_val is not None else None,
            "grade": grade,
            "is_dispatched": dispatched,
            "control_receipt_code": receipt_code,
            "dispatched_at": dispatched_at,
            "tamper_seal_ok": seal_ok,
        })

    total_filtered = len(full_rows)
    fetch_all = str(query_params.get("all") or "").lower() == "true"
    try:
        page = max(1, int(query_params.get("page") or 1))
    except (ValueError, TypeError):
        page = 1
    try:
        page_size = min(200, max(1, int(query_params.get("page_size") or 10)))
    except (ValueError, TypeError):
        page_size = 10

    num_pages = 1 if fetch_all else max(1, (total_filtered + page_size - 1) // page_size)
    cur_page = min(page, num_pages)
    slice_rows = full_rows if fetch_all else full_rows[(cur_page - 1) * page_size : cur_page * page_size]

    avg_score = round(sum(score_vals) / len(score_vals), 2) if score_vals else 0.0
    pass_rate = round((passed_cnt / len(score_vals)) * 100.0, 1) if score_vals else 0.0

    return {
        "success": True,
        "exam_id": exam.id,
        "exam_title": exam.title,
        "approved_envelopes_count": len(approved_env_ids),
        "max_score": max_score,
        "stats": {
            "registered_count": len(all_regs),
            "present_count": present_cnt,
            "completed_count": present_cnt,
            "blank_count": blank_cnt,
            "absent_count": absent_cnt,
            "dispatched_count": dispatched_cnt,
            "pending_dispatch_count": max(0, present_cnt - dispatched_cnt),
            "tampered_count": tampered_cnt,
            "is_fully_dispatched": present_cnt > 0 and dispatched_cnt >= present_cnt,
            "avg_score": avg_score,
            "highest_score": round(max(score_vals), 2) if score_vals else 0.0,
            "lowest_score": round(min(score_vals), 2) if score_vals else 0.0,
            "passed_count": passed_cnt,
            "pass_rate": pass_rate,
        },
        "records": slice_rows,
        "results": slice_rows,
        "count": total_filtered,
        "pagination": {
            "count": total_filtered,
            "total": total_filtered,
            "num_pages": num_pages,
            "current_page": cur_page,
            "page_size": page_size if not fetch_all else total_filtered,
        },
    }


def build_dispatch_receipts_list(exam: Exam) -> dict[str, Any]:
    """List persisted GradeDispatchBatch receipts for an exam with parsed scope metadata."""
    batches = list(
        GradeDispatchBatch.objects.filter(exam=exam, is_deleted=False)
        .select_related("dispatched_by", "rolled_back_by")
        .order_by("-dispatched_at", "-id")
    )
    rows: list[dict[str, Any]] = []
    for b in batches:
        meta: dict[str, Any] = {}
        if b.notes:
            try:
                parsed = json.loads(b.notes)
                if isinstance(parsed, dict):
                    meta = parsed
            except (ValueError, TypeError):
                meta = {"note": b.notes}
        rows.append({
            "id": b.id,
            "receipt_code": b.receipt_code,
            "status": b.status,
            "status_label": b.get_status_display(),
            "students_count": b.students_count,
            "present_count": b.present_count,
            "absent_count": b.absent_count,
            "batch_checksum": b.batch_checksum,
            "center_ids": meta.get("center_ids") or [],
            "center_names": meta.get("center_names") or [],
            "envelope_codes": meta.get("envelope_codes") or [],
            "avg_score": meta.get("avg_score"),
            "pass_rate": meta.get("pass_rate"),
            "max_score": meta.get("max_score"),
            "dispatched_by": getattr(b.dispatched_by, "username", "") if b.dispatched_by else "—",
            "dispatched_at": b.dispatched_at.strftime("%Y-%m-%d %H:%M:%S") if b.dispatched_at else "",
            "rolled_back_by": getattr(b.rolled_back_by, "username", "") if b.rolled_back_by else "",
            "rolled_back_at": b.rolled_back_at.strftime("%Y-%m-%d %H:%M:%S") if b.rolled_back_at else "",
            "rollback_reason": b.rollback_reason or "",
        })
    return {"success": True, "count": len(rows), "results": rows}
