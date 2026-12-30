"""Dedicated service for Archive Review & Audit (`omr-archive-review`).

Strictly locked to envelopes whose grading was officially approved (`status = 'grading_approved'`).
Every manual override writes an immutable `OMRReviewAuditLog` entry and atomically recalculates
both `OMRSheetResult` and `Submission`.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from django.db import transaction
from django.db.models import Count, Q

from exams.models.Exam import Exam
from exams.models.ExamPrintEnvelope import ExamPrintEnvelope
from omr.models.OMRQuestionResult import OMRQuestionResult
from omr.models.OMRReviewAuditLog import OMRReviewAuditLog
from omr.models.OMRSheetResult import OMRSheetResult
from omr.services.archive_grading_queries import (
    REVIEW_ALLOWED_STATUSES,
    _resolve_env_hierarchy,
    list_grading_scope_options,
)
from omr.services.admin_status_service import (
    ADMIN_STATUS_CHOICES, apply_admin_status_dict, get_admin_status_label,
    get_submission_admin_status, normalize_admin_status, sync_registration_presence,
)
from omr.services.review_approval_service import count_blank_unreviewed_by_envelope
from submissions.models.Submission import Submission

REASON_CHOICES = [
    {"value": code, "title": str(label)}
    for code, label in OMRReviewAuditLog.ReasonCode.choices
]


def _user_label(user: Any) -> str:
    if not user:
        return ""
    full = getattr(user, "get_full_name", lambda: "")() or ""
    return full.strip() or getattr(user, "username", "") or ""


def list_review_scope_options(
    *, governorate_id: Any = None, directorate_id: Any = None, center_id: Any = None
) -> dict[str, Any]:
    """Cascading filter options strictly from `grading_approved` envelopes."""
    data = list_grading_scope_options(
        governorate_id=governorate_id,
        directorate_id=directorate_id,
        center_id=center_id,
        allowed_statuses=REVIEW_ALLOWED_STATUSES,
    )
    data["reason_choices"] = REASON_CHOICES
    return data


def list_review_envelopes(
    exam: Exam, *, governorate_id: Any = None, directorate_id: Any = None, center_id: Any = None
) -> dict[str, Any]:
    """List only `grading_approved` envelopes with real review/audit progress counts."""
    envelopes = list(
        ExamPrintEnvelope.objects.filter(exam=exam, is_deleted=False, status__in=REVIEW_ALLOWED_STATUSES)
        .select_related(
            "governorate", "directorate", "exam_center", "exam_center__governorate",
            "exam_center__directorate", "organization", "grading_approved_by",
        )
        .order_by("global_sequence", "envelope_number", "id")
    )
    hier = _resolve_env_hierarchy(exam, envelopes)
    env_ids = [e.id for e in envelopes]
    sub_counts = (
        Submission.objects.filter(envelope_id__in=env_ids, is_deleted=False)
        .values("envelope_id")
        .annotate(
            total=Count("id"),
            needs_review=Count("id", filter=Q(status=Submission.Status.NEEDS_REVIEW)),
            reviewed=Count("id", filter=Q(status=Submission.Status.REVIEWED)),
            completed=Count("id", filter=Q(status=Submission.Status.COMPLETED)),
        )
    )
    sub_map = {r["envelope_id"]: r for r in sub_counts}
    audit_map = dict(
        OMRReviewAuditLog.objects.filter(
            sheet_result__submission__envelope_id__in=env_ids,
            sheet_result__is_deleted=False,
            is_deleted=False,
        )
        .values("sheet_result__submission__envelope_id")
        .annotate(c=Count("id"))
        .values_list("sheet_result__submission__envelope_id", "c")
    )
    blank_map = count_blank_unreviewed_by_envelope(env_ids)

    gid = int(governorate_id) if str(governorate_id or "").isdigit() else None
    did = int(directorate_id) if str(directorate_id or "").isdigit() else None
    cid = int(center_id) if str(center_id or "").isdigit() else None

    rows: list[dict[str, Any]] = []
    totals = {"needs_review": 0, "reviewed": 0, "completed": 0, "done_envs": 0, "audits": 0, "approved_envs": 0}
    for env in envelopes:
        h = hier[env.id]
        if gid is not None and h["gov_id"] != gid:
            continue
        if did is not None and h["dir_id"] != did:
            continue
        if cid is not None and h["ctr_id"] != cid:
            continue
        sc = sub_map.get(env.id, {})
        nr, rv, cp = int(sc.get("needs_review", 0)), int(sc.get("reviewed", 0)), int(sc.get("completed", 0))
        ac, bu = int(audit_map.get(env.id, 0)), int(blank_map.get(env.id, 0))
        is_rev_approved = env.status == ExamPrintEnvelope.Status.REVIEW_APPROVED
        is_ctr_approved = env.center_review_approved_at is not None
        totals["needs_review"] += nr
        totals["reviewed"] += rv
        totals["completed"] += cp
        totals["audits"] += ac
        if is_rev_approved:
            totals["approved_envs"] += 1
        if nr == 0 and bu == 0 and (rv + cp) > 0:
            totals["done_envs"] += 1
        rows.append({
            "id": env.id,
            "envelope_code": env.envelope_code,
            "status": env.status,
            "status_label": env.get_status_display(),
            "school_name": env.organization.name_ar if env.organization else "",
            "governorate_id": h["gov_id"], "governorate_name": h["gov_name"],
            "directorate_id": h["dir_id"], "directorate_name": h["dir_name"],
            "center_id": h["ctr_id"], "center_name": h["ctr_name"],
            "total_sheets": int(sc.get("total", 0)),
            "needs_review_count": nr, "reviewed_count": rv, "completed_count": cp,
            "blank_unreviewed_count": bu, "audit_logs_count": ac,
            "review_done": nr == 0 and bu == 0 and (rv + cp) > 0,
            "review_approved": is_rev_approved,
            "center_review_approved": is_ctr_approved,
            "can_approve_review": (env.status == ExamPrintEnvelope.Status.GRADING_APPROVED and nr == 0 and bu == 0 and (rv + cp) > 0),
            "review_approved_at": env.review_approved_at.isoformat() if env.review_approved_at else None,
            "review_approved_by_name": _user_label(env.review_approved_by) if hasattr(env, "review_approved_by") else "",
            "grading_approved_at": env.grading_approved_at.isoformat() if env.grading_approved_at else None,
            "grading_approved_by_name": _user_label(env.grading_approved_by),
        })

    return {
        "success": True,
        "exam_id": exam.id,
        "exam_title": exam.title,
        "summary": {
            "total_envelopes": len(rows), "done_envelopes": totals["done_envs"],
            "approved_envelopes": totals["approved_envs"],
            "needs_review_sheets": totals["needs_review"], "reviewed_sheets": totals["reviewed"],
            "completed_sheets": totals["completed"], "audit_logs_count": totals["audits"],
        },
        "reason_choices": REASON_CHOICES,
        "results": rows,
    }


def list_review_sheets(envelope: ExamPrintEnvelope) -> tuple[int, dict[str, Any]]:
    """Return student sheets inside one `grading_approved` envelope."""
    if envelope.status not in REVIEW_ALLOWED_STATUSES:
        return 403, {
            "success": False,
            "code": "ENVELOPE_NOT_APPROVED",
            "message": "ممنوع عرض هذا المظروف في شاشة التدقيق قبل اعتماد تصحيحه من شاشة التصحيح.",
        }
    subs = list(
        Submission.objects.filter(envelope=envelope, is_deleted=False)
        .select_related("registration", "registration__student_profile", "exam_version")
        .order_by("registration__envelope_serial", "registration__seatNumber", "id")
    )
    zero_ids = set(
        OMRSheetResult.objects.filter(submission_id__in=[s.id for s in subs], is_deleted=False, total_questions__gt=0, answered_questions=0)
        .values_list("submission_id", flat=True)
    ) if subs else set()
    items = []
    for idx, s in enumerate(subs, start=1):
        sp = getattr(s.registration, "student_profile", None) if s.registration else None
        is_blank = bool((s.layout_result or {}).get("is_blank_sheet") or s.id in zero_ids)
        ast = get_submission_admin_status(s)
        ast_lbl = get_admin_status_label(ast)
        lbl = (ast_lbl if ast != "regular" else ("غير مظلّلة — تحتاج تدقيق" if (is_blank and s.status != Submission.Status.REVIEWED) else ("معتمدة (غير مظلّلة)" if is_blank else s.get_status_display())))
        items.append({
            "id": s.id, "row_number": idx, "is_blank_sheet": is_blank, "admin_status": ast, "admin_status_label": ast_lbl,
            "envelope_serial": getattr(s.registration, "envelope_serial", None) if s.registration else None,
            "secret_number": getattr(s.registration, "secretNumber", "") if s.registration else "",
            "seat_number": getattr(s.registration, "seatNumber", "") if s.registration else "",
            "student_name": getattr(sp, "name_ar", "") if sp else "",
            "model_code": getattr(s.exam_version, "versionCode", "") if s.exam_version else "",
            "status": s.status, "status_label": lbl,
            "total_score": float(s.total_score) if s.total_score is not None else None,
            "confidence": round(float(s.overall_confidence) * 100, 1) if s.overall_confidence is not None else None,
        })
    return 200, {
        "success": True, "envelope_id": envelope.id, "envelope_code": envelope.envelope_code,
        "count": len(items), "admin_status_choices": ADMIN_STATUS_CHOICES, "results": items,
    }


def _norm_choice(val: Any) -> str:
    s = str(val or "").strip().upper()
    return {
        "1": "A", "2": "B", "3": "C", "4": "D", "5": "E",
        "أ": "A", "ب": "B", "ج": "C", "د": "D",
        "صح": "A", "ص": "A", "T": "A", "TRUE": "A",
        "خطأ": "B", "خ": "B", "F": "B", "FALSE": "B",
    }.get(s, s)


def _recalculate_sheet(sr: OMRSheetResult, sub: Submission, mark_reviewed: bool = False) -> dict[str, Any]:
    q_rows = list(OMRQuestionResult.objects.filter(sheet_result=sr, is_deleted=False))
    total_score = sum(Decimal(str(q.marks_awarded or 0)) for q in q_rows)
    max_score = sum(Decimal(str(q.assigned_weight or 0)) for q in q_rows)
    correct = sum(1 for q in q_rows if q.is_correct is True)
    unanswered = sum(1 for q in q_rows if (q.bubble_state or "") == "empty" and not (q.final_marked_choice or q.marked_choice))
    wrong = sum(1 for q in q_rows if q.is_correct is False and (q.bubble_state or "") != "empty")
    answered = len(q_rows) - unanswered
    ambiguous = sum(1 for q in q_rows if q.needs_review)

    new_status = Submission.Status.NEEDS_REVIEW if ambiguous > 0 else (Submission.Status.REVIEWED if mark_reviewed else sub.status)
    if ambiguous == 0 and new_status == Submission.Status.NEEDS_REVIEW:
        new_status = Submission.Status.REVIEWED

    sr.mcq_score = total_score
    sr.mcq_max_score = max_score
    sr.correct_answers = correct
    sr.wrong_answers = wrong
    sr.unanswered = unanswered
    sr.answered_questions = answered
    sr.ambiguous_count = ambiguous
    sr.status = new_status
    sr.save(update_fields=[
        "mcq_score", "mcq_max_score", "correct_answers", "wrong_answers",
        "unanswered", "answered_questions", "ambiguous_count", "status",
    ])
    Submission.objects.filter(pk=sub.id).update(total_score=total_score, mcq_score=total_score, status=new_status)
    return {"total_score": float(total_score), "max_score": float(max_score), "ambiguous": ambiguous, "status": new_status}


def _snapshot(q: OMRQuestionResult) -> dict[str, Any]:
    return {
        "final_marked_choice": q.final_marked_choice or q.marked_choice or "",
        "bubble_state": q.bubble_state or "",
        "is_correct": q.is_correct,
        "marks_awarded": float(q.marks_awarded or 0),
        "needs_review": bool(q.needs_review),
    }


def resolve_question_review(
    *,
    submission_id: int,
    question_number: int,
    final_choice: str,
    reason_code: str,
    reason_text: str,
    reviewer: Any,
    ip_address: str | None = None,
) -> tuple[int, dict[str, Any]]:
    """Manually override one question decision inside an approved envelope with full audit log."""
    authed = reviewer if (reviewer and getattr(reviewer, "is_authenticated", False)) else None
    valid_reasons = {c for c, _ in OMRReviewAuditLog.ReasonCode.choices}
    rc = reason_code if reason_code in valid_reasons else OMRReviewAuditLog.ReasonCode.OTHER
    clean_choice = str(final_choice or "").strip()

    with transaction.atomic():
        sub = (
            Submission.objects.select_for_update(of=("self",))
            .filter(pk=submission_id, is_deleted=False)
            .select_related("envelope")
            .first()
        )
        if not sub or not sub.envelope or sub.envelope.status not in REVIEW_ALLOWED_STATUSES:
            return 403, {"success": False, "code": "NOT_APPROVED_FOR_REVIEW", "message": "هذه الورقة ليست ضمن مظروف معتمد للتدقيق."}
        if sub.envelope.status == ExamPrintEnvelope.Status.REVIEW_APPROVED:
            return 403, {"success": False, "code": "ENVELOPE_REVIEW_LOCKED", "message": "تم اعتماد تدقيق هذا المظروف نهائياً وقفل أوراقه ضد التعديل."}
        sr = OMRSheetResult.objects.filter(submission=sub, is_deleted=False).order_by("-id").first()
        if not sr:
            return 404, {"success": False, "code": "NO_SHEET_RESULT", "message": "لا توجد نتائج تصحيح لهذه الورقة."}
        qr = OMRQuestionResult.objects.select_for_update().filter(
            sheet_result=sr, question_number=question_number, is_deleted=False
        ).first()
        if not qr:
            return 404, {"success": False, "code": "QUESTION_NOT_FOUND", "message": "السؤال غير موجود في نتائج الورقة."}
        if not qr.needs_review:
            return 403, {"success": False, "code": "QUESTION_ALREADY_APPROVED", "message": "هذا السؤال معتمد مسبقاً ولا يُسمح بتعديله."}

        before = _snapshot(qr)
        weight = Decimal(str(qr.assigned_weight or 1))
        if not clean_choice or clean_choice.upper() in ("EMPTY", "BLANK", "فارغ", "ملغي"):
            qr.final_marked_choice = ""
            qr.marked_choice = ""
            qr.bubble_state = OMRQuestionResult.BubbleState.EMPTY
            qr.is_correct = False
            qr.marks_awarded = Decimal("0.00")
        else:
            qr.final_marked_choice = clean_choice
            qr.marked_choice = clean_choice
            qr.bubble_state = OMRQuestionResult.BubbleState.FILLED
            is_corr = _norm_choice(clean_choice) == _norm_choice(qr.correct_choice) if qr.correct_choice else None
            qr.is_correct = is_corr
            qr.marks_awarded = weight if is_corr is True else Decimal("0.00")

        qr.needs_review = False
        qr.is_manually_overridden = True
        qr.save(update_fields=[
            "final_marked_choice", "marked_choice", "bubble_state",
            "is_correct", "marks_awarded", "needs_review", "is_manually_overridden",
        ])
        OMRReviewAuditLog.objects.create(
            sheet_result=sr, question_result=qr, reviewer=authed,
            reason_code=rc, reason_text=(reason_text or "").strip()[:255],
            before_snapshot=before, after_snapshot=_snapshot(qr), ip_address=ip_address,
        )
        totals = _recalculate_sheet(sr, sub, mark_reviewed=True)

    return 200, {"success": True, "message": f"تم اعتماد قرار السؤال س{question_number} وتحديث الدرجة.", **totals}


def confirm_sheet_review(
    *, submission_id: int, reason_code: str, reason_text: str, reviewer: Any, ip_address: str | None = None, admin_status: str = "regular"
) -> tuple[int, dict[str, Any]]:
    """Confirm all remaining `needs_review` questions on one sheet and record official admin status."""
    authed = reviewer if (reviewer and getattr(reviewer, "is_authenticated", False)) else None
    valid_reasons = {c for c, _ in OMRReviewAuditLog.ReasonCode.choices}
    rc = reason_code if reason_code in valid_reasons else OMRReviewAuditLog.ReasonCode.OTHER
    norm_ast = normalize_admin_status(admin_status)
    ast_lbl = get_admin_status_label(norm_ast)
    note = (reason_text or ("اعتماد نتيجة القراءة الآلية بعد الفحص البشري" if norm_ast == "regular" else f"توثيق حالة الورقة: {ast_lbl}")).strip()[:255]

    with transaction.atomic():
        sub = (
            Submission.objects.select_for_update(of=("self",))
            .filter(pk=submission_id, is_deleted=False)
            .select_related("envelope")
            .first()
        )
        if not sub or not sub.envelope or sub.envelope.status not in REVIEW_ALLOWED_STATUSES:
            return 403, {"success": False, "code": "NOT_APPROVED_FOR_REVIEW", "message": "هذه الورقة ليست ضمن مظروف معتمد للتدقيق."}
        if sub.envelope.status == ExamPrintEnvelope.Status.REVIEW_APPROVED:
            return 403, {"success": False, "code": "ENVELOPE_REVIEW_LOCKED", "message": "تم اعتماد تدقيق هذا المظروف نهائياً وقفل أوراقه ضد التعديل."}
        sr = OMRSheetResult.objects.filter(submission=sub, is_deleted=False).order_by("-id").first()
        if not sr:
            return 404, {"success": False, "code": "NO_SHEET_RESULT", "message": "لا توجد نتائج تصحيح لهذه الورقة."}

        flagged = list(OMRQuestionResult.objects.select_for_update().filter(sheet_result=sr, needs_review=True, is_deleted=False))
        for qr in flagged:
            before = _snapshot(qr)
            qr.needs_review = False
            qr.save(update_fields=["needs_review"])
            OMRReviewAuditLog.objects.create(
                sheet_result=sr, question_result=qr, reviewer=authed,
                reason_code=rc, reason_text=note,
                before_snapshot=before, after_snapshot=_snapshot(qr), ip_address=ip_address,
            )
        if not flagged:
            first_q = OMRQuestionResult.objects.filter(sheet_result=sr, is_deleted=False).order_by("question_number").first()
            if first_q:
                snap = _snapshot(first_q)
                blank_rc = OMRReviewAuditLog.ReasonCode.BLANK_CONFIRMED if sr.answered_questions == 0 else rc
                blank_note = note if (sr.answered_questions > 0 or norm_ast != "regular") else "تأكيد واعتماد ورقة فارغة بالكامل (0 إجابة) بعد الفحص البشري"
                OMRReviewAuditLog.objects.create(
                    sheet_result=sr, question_result=first_q, reviewer=authed, reason_code=blank_rc,
                    reason_text=blank_note[:255], before_snapshot=snap, after_snapshot={**snap, "admin_status": norm_ast}, ip_address=ip_address,
                )
        apply_admin_status_dict(sub, norm_ast, note=note, reviewer_label=_user_label(authed))
        sub.save(update_fields=["layout_result"])
        if sub.registration_id:
            sync_registration_presence([sub.registration_id], norm_ast)
        totals = _recalculate_sheet(sr, sub, mark_reviewed=True)
    return 200, {"success": True, "resolved_count": len(flagged), "admin_status": norm_ast, "admin_status_label": ast_lbl, "message": f"تم اعتماد الورقة ({ast_lbl}) وتحديث سجل التدقيق.", **totals}


def list_submission_audit_logs(submission_id: int) -> dict[str, Any]:
    logs = (
        OMRReviewAuditLog.objects.filter(
            sheet_result__submission_id=submission_id, sheet_result__is_deleted=False, is_deleted=False
        )
        .select_related("question_result", "reviewer")
        .order_by("-created_at", "-id")
    )
    items = [
        {
            "id": lg.id,
            "question_number": lg.question_result.question_number if lg.question_result else None,
            "reviewer_name": _user_label(lg.reviewer),
            "reason_label": lg.get_reason_code_display(),
            "reason_text": lg.reason_text or "",
            "before": lg.before_snapshot or {},
            "after": lg.after_snapshot or {},
            "created_at": lg.created_at.isoformat() if lg.created_at else None,
        }
        for lg in logs
    ]
    return {"success": True, "count": len(items), "results": items}
