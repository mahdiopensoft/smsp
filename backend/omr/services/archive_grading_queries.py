"""Read queries for archive-backed OMR grading (exams, cascading filters, envelopes & results)."""

from __future__ import annotations

from typing import Any

from django.db.models import Count, Q

from academic.models.schools.ExamCenter import ExamCenter
from exams.models.Exam import Exam
from exams.models.ExamPrintEnvelope import ExamPrintEnvelope
from omr.models.OMRQuarantineItem import OMRQuarantineItem
from omr.services.envelope_lookup_service import resolve_envelope_centers
from submissions.models.Submission import Submission

GRADING_ALLOWED_STATUSES = (
    ExamPrintEnvelope.Status.SCANNED,
    ExamPrintEnvelope.Status.GRADING,
    ExamPrintEnvelope.Status.GRADED,
    ExamPrintEnvelope.Status.GRADING_APPROVED,
    ExamPrintEnvelope.Status.REVIEW_APPROVED,
)

REVIEW_ALLOWED_STATUSES = (
    ExamPrintEnvelope.Status.GRADING_APPROVED,
    ExamPrintEnvelope.Status.REVIEW_APPROVED,
)

GRADED_SHEET_STATUSES = (
    Submission.Status.COMPLETED,
    Submission.Status.REVIEWED,
)


def _resolve_env_hierarchy(exam: Exam, envelopes: list[ExamPrintEnvelope]) -> dict[int, dict[str, Any]]:
    resolved_centers = resolve_envelope_centers([e.id for e in envelopes if not e.exam_center_id])
    center_ids = {rc[0] for rc in resolved_centers.values() if rc and rc[0]}
    center_objs = {
        c.id: c
        for c in ExamCenter.objects.filter(id__in=center_ids).select_related("governorate", "directorate")
    }
    meta: dict[int, dict[str, Any]] = {}
    for env in envelopes:
        rc = resolved_centers.get(env.id)
        ctr = env.exam_center or (center_objs.get(rc[0]) if rc else None)
        g_obj = (ctr.governorate if (ctr and ctr.governorate) else None) or env.governorate or exam.governorate
        d_obj = (ctr.directorate if (ctr and ctr.directorate) else None) or env.directorate or exam.directorate
        meta[env.id] = {
            "gov_id": getattr(g_obj, "id", 0) or 0,
            "gov_name": getattr(g_obj, "name_ar", None) or "غير محددة",
            "dir_id": getattr(d_obj, "id", 0) or 0,
            "dir_name": getattr(d_obj, "name_ar", None) or "غير محددة",
            "ctr_id": getattr(ctr, "id", 0) or 0,
            "ctr_name": getattr(ctr, "name_ar", None) or "مركز غير محدد",
            "ctr_code": getattr(ctr, "code", None) or "",
        }
    return meta


def list_grading_scope_options(
    *,
    governorate_id: Any = None,
    directorate_id: Any = None,
    center_id: Any = None,
    allowed_statuses: tuple[str, ...] = GRADING_ALLOWED_STATUSES,
) -> dict[str, Any]:
    """Cascading filter options (Gov -> Dir -> Center -> Exam) strictly from envelopes in `allowed_statuses`."""
    envelopes = list(
        ExamPrintEnvelope.objects.filter(is_deleted=False, status__in=allowed_statuses)
        .select_related(
            "exam", "exam__school_subject", "governorate", "directorate",
            "exam_center", "exam_center__governorate", "exam_center__directorate",
        )
    )
    resolved_centers = resolve_envelope_centers([e.id for e in envelopes if not e.exam_center_id])
    center_objs = {
        c.id: c
        for c in ExamCenter.objects.filter(id__in={rc[0] for rc in resolved_centers.values() if rc and rc[0]}).select_related(
            "governorate", "directorate"
        )
    }
    gid = int(governorate_id) if str(governorate_id or "").isdigit() else None
    did = int(directorate_id) if str(directorate_id or "").isdigit() else None
    cid = int(center_id) if str(center_id or "").isdigit() else None

    gov_opts: dict[int, str] = {}
    dir_opts: dict[int, str] = {}
    ctr_opts: dict[int, str] = {}
    exam_opts: dict[int, dict[str, Any]] = {}

    for env in envelopes:
        ex = env.exam
        if not ex or ex.is_deleted:
            continue
        rc = resolved_centers.get(env.id)
        ctr = env.exam_center or (center_objs.get(rc[0]) if rc else None)
        g_obj = (ctr.governorate if (ctr and ctr.governorate) else None) or env.governorate or ex.governorate
        d_obj = (ctr.directorate if (ctr and ctr.directorate) else None) or env.directorate or ex.directorate
        g_id, g_name = getattr(g_obj, "id", 0) or 0, getattr(g_obj, "name_ar", None) or "غير محددة"
        d_id, d_name = getattr(d_obj, "id", 0) or 0, getattr(d_obj, "name_ar", None) or "غير محددة"
        c_id, c_name = getattr(ctr, "id", 0) or 0, getattr(ctr, "name_ar", None) or "مركز غير محدد"

        gov_opts[g_id] = g_name
        if gid is not None and g_id != gid:
            continue
        dir_opts[d_id] = d_name
        if did is not None and d_id != did:
            continue
        ctr_opts[c_id] = c_name
        if cid is not None and c_id != cid:
            continue
        item = exam_opts.setdefault(ex.id, {
            "id": ex.id,
            "title": ex.title,
            "subject_name": ex.school_subject.name_ar if ex.school_subject else "",
            "ready_envelopes": 0,
            "total_envelopes": 0,
        })
        item["total_envelopes"] += 1
        if env.status == ExamPrintEnvelope.Status.SCANNED:
            item["ready_envelopes"] += 1

    return {
        "success": True,
        "has_any_ready": len(envelopes) > 0,
        "governorates": [{"id": k, "name": v} for k, v in sorted(gov_opts.items(), key=lambda x: x[1])],
        "directorates": [{"id": k, "name": v} for k, v in sorted(dir_opts.items(), key=lambda x: x[1])],
        "centers": [{"id": k, "name": v} for k, v in sorted(ctr_opts.items(), key=lambda x: x[1])],
        "exams": sorted(exam_opts.values(), key=lambda x: x["id"], reverse=True),
    }


def list_grading_ready_exams() -> dict[str, Any]:
    """Return ONLY exams that have at least one closed/scanned envelope from omr-scan-archive."""
    env_stats = (
        ExamPrintEnvelope.objects.filter(is_deleted=False, status__in=GRADING_ALLOWED_STATUSES)
        .values("exam_id")
        .annotate(
            ready_envelopes=Count("id", filter=Q(status=ExamPrintEnvelope.Status.SCANNED)),
            grading_envelopes=Count("id", filter=Q(status=ExamPrintEnvelope.Status.GRADING)),
            graded_envelopes=Count("id", filter=Q(status=ExamPrintEnvelope.Status.GRADED)),
            total_envelopes=Count("id"),
        )
    )
    stat_map = {r["exam_id"]: r for r in env_stats}
    exams = Exam.objects.filter(id__in=stat_map.keys(), is_deleted=False).select_related("school_subject").order_by("-id")
    results = [
        {
            "id": ex.id,
            "title": ex.title,
            "unique_code": ex.uniqueCode or "",
            "subject_name": ex.school_subject.name_ar if ex.school_subject else "",
            **stat_map[ex.id],
        }
        for ex in exams
    ]
    return {"success": True, "count": len(results), "results": results}


def list_grading_ready_envelopes(
    exam: Exam, *, governorate_id: Any = None, directorate_id: Any = None, center_id: Any = None
) -> dict[str, Any]:
    """List scanned/grading/graded envelopes + real cascading filter options & stats."""
    envelopes = list(
        ExamPrintEnvelope.objects.filter(exam=exam, is_deleted=False, status__in=GRADING_ALLOWED_STATUSES)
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
            pending=Count("id", filter=Q(status=Submission.Status.ARCHIVED)),
            completed=Count("id", filter=Q(status__in=GRADED_SHEET_STATUSES)),
            needs_review=Count("id", filter=Q(status=Submission.Status.NEEDS_REVIEW)),
            failed=Count("id", filter=Q(status=Submission.Status.FAILED)),
        )
    )
    sub_map = {r["envelope_id"]: r for r in sub_counts}
    q_map = dict(
        OMRQuarantineItem.objects.filter(expected_envelope_id__in=env_ids, status=OMRQuarantineItem.Status.PENDING, is_deleted=False)
        .values("expected_envelope_id")
        .annotate(c=Count("id"))
        .values_list("expected_envelope_id", "c")
    )

    from omr.config import load_global_scoring_policy
    from omr.services.archive_grading_approval_service import evaluate_envelope_approval_gate

    full_center_required = str(load_global_scoring_policy().get("scan_to_grading_scope") or "BY_ENVELOPE").upper() == "FULL_CENTER"
    incomplete_center_ids: set[int] = set()
    if full_center_required:
        incomplete_center_ids = set(
            ExamPrintEnvelope.objects.filter(exam=exam, is_deleted=False)
            .exclude(status__in=GRADING_ALLOWED_STATUSES)
            .values_list("exam_center_id", flat=True)
        )

    gid = int(governorate_id) if str(governorate_id or "").isdigit() else None
    did = int(directorate_id) if str(directorate_id or "").isdigit() else None
    cid = int(center_id) if str(center_id or "").isdigit() else None
    gov_opts, dir_opts, ctr_opts = {}, {}, {}
    rows: list[dict[str, Any]] = []
    govs_seen, dirs_seen, ctrs_seen = set(), set(), set()
    ctr_totals: dict[int, dict[str, int]] = {}
    for env in envelopes:
        st = ctr_totals.setdefault(hier[env.id]["ctr_id"], {"total": 0, "approved": 0})
        st["total"] += 1
        if env.status in REVIEW_ALLOWED_STATUSES:
            st["approved"] += 1
    totals = {"pending": 0, "graded": 0, "needs_review": 0, "failed": 0, "ready_envs": 0, "awaiting_approval": 0, "approved_envs": 0}

    for env in envelopes:
        h = hier[env.id]
        gov_opts[h["gov_id"]] = h["gov_name"]
        if gid is not None and h["gov_id"] != gid:
            continue
        dir_opts[h["dir_id"]] = h["dir_name"]
        if did is not None and h["dir_id"] != did:
            continue
        ctr_opts[h["ctr_id"]] = h["ctr_name"]
        if cid is not None and h["ctr_id"] != cid:
            continue
        if full_center_required and h["ctr_id"] in incomplete_center_ids:
            continue
        sc = sub_map.get(env.id, {})
        pending, completed = int(sc.get("pending", 0)), int(sc.get("completed", 0))
        needs_review, failed = int(sc.get("needs_review", 0)), int(sc.get("failed", 0))
        q_pend = int(q_map.get(env.id, 0))
        expected = int(env.received_sheets_count) if env.received_sheets_count is not None else int(env.students_count or 0)
        can_approve, block_reason = evaluate_envelope_approval_gate(
            env, archived_pending=pending, failed_count=failed,
            graded_total=completed + needs_review, quarantine_pending=q_pend,
        )
        c_st = ctr_totals.get(h["ctr_id"], {"total": 0, "approved": 0})
        govs_seen.add(h["gov_id"]); dirs_seen.add(h["dir_id"]); ctrs_seen.add(h["ctr_id"])
        totals["pending"] += pending; totals["graded"] += completed
        totals["needs_review"] += needs_review; totals["failed"] += failed
        if env.status == ExamPrintEnvelope.Status.SCANNED:
            totals["ready_envs"] += 1
        elif env.status == ExamPrintEnvelope.Status.GRADED:
            totals["awaiting_approval"] += 1
        elif env.status in REVIEW_ALLOWED_STATUSES:
            totals["approved_envs"] += 1
        approver = getattr(env, "grading_approved_by", None)
        approver_name = ((getattr(approver, "get_full_name", lambda: "")() or "").strip() or getattr(approver, "username", "")) if approver else ""
        rows.append({
            "id": env.id, "envelope_code": env.envelope_code,
            "school_name": env.organization.name_ar if env.organization else "",
            "governorate_id": h["gov_id"], "governorate_name": h["gov_name"],
            "directorate_id": h["dir_id"], "directorate_name": h["dir_name"],
            "center_id": h["ctr_id"], "center_name": h["ctr_name"], "center_code": h["ctr_code"],
            "status": env.status, "status_label": env.get_status_display(),
            "expected_sheets": expected, "archived_total": int(sc.get("total", 0)),
            "archived_pending": pending, "completed_count": completed,
            "needs_review_count": needs_review, "failed_count": failed, "quarantine_pending": q_pend,
            "can_approve_grading": can_approve, "approval_block_reason": block_reason,
            "grading_approved_at": env.grading_approved_at.isoformat() if env.grading_approved_at else None,
            "grading_approved_by_name": approver_name, "grading_approval_notes": env.grading_approval_notes or "",
            "center_approved_count": c_st["approved"], "center_total_count": c_st["total"],
        })

    return {
        "success": True, "exam_id": exam.id, "exam_title": exam.title,
        "filters": {
            "governorates": [{"id": k, "name": v} for k, v in sorted(gov_opts.items(), key=lambda x: x[1])],
            "directorates": [{"id": k, "name": v} for k, v in sorted(dir_opts.items(), key=lambda x: x[1])],
            "centers": [{"id": k, "name": v} for k, v in sorted(ctr_opts.items(), key=lambda x: x[1])],
        },
        "summary": {
            "total_governorates": len(govs_seen), "total_directorates": len(dirs_seen),
            "total_centers": len(ctrs_seen), "total_envelopes": len(rows),
            "ready_envelopes": totals["ready_envs"], "awaiting_approval_envelopes": totals["awaiting_approval"],
            "approved_envelopes": totals["approved_envs"], "pending_sheets": totals["pending"],
            "graded_sheets": totals["graded"], "needs_review_sheets": totals["needs_review"],
            "failed_sheets": totals["failed"],
        },
        "results": rows,
    }


def list_envelope_grading_results(envelope: ExamPrintEnvelope) -> dict[str, Any]:
    rows = (
        Submission.objects.filter(envelope=envelope, is_deleted=False)
        .select_related("registration", "registration__student_profile", "exam_version")
        .order_by("registration__envelope_serial", "registration__seatNumber", "id")
    )
    items = []
    for seq_idx, s in enumerate(rows, start=1):
        sp = getattr(s.registration, "student_profile", None) if s.registration else None
        env_serial = getattr(s.registration, "envelope_serial", None) if s.registration else None
        secret_num = getattr(s.registration, "secretNumber", "") if s.registration else ""
        items.append({
            "id": s.id,
            "row_number": seq_idx,
            "envelope_serial": env_serial,
            "secret_number": secret_num or "",
            "seat_number": getattr(s.registration, "seatNumber", "") if s.registration else "",
            "student_name": getattr(sp, "name_ar", "") if sp else "",
            "model_code": getattr(s.exam_version, "versionCode", "") if s.exam_version else "",
            "status": s.status, "status_label": s.get_status_display(),
            "total_score": float(s.total_score) if s.total_score is not None else None,
            "confidence": round(float(s.overall_confidence) * 100, 1) if s.overall_confidence is not None else None,
            "error_message": s.error_message,
        })
    return {"success": True, "envelope_id": envelope.id, "envelope_code": envelope.envelope_code, "count": len(items), "results": items}


def _describe_policy_reason(q: Any, *, is_tf: bool, marked_raw: str, policy_snap: dict[str, Any]) -> str:
    """Build a concise Arabic explanation showing why the AI/policy awarded this exact score."""
    if getattr(q, "is_manually_overridden", False):
        return "قرار مراجع يدوي موثّق في سجل التدقيق"
    st, marks, weight = str(q.bubble_state or "").lower(), float(q.marks_awarded or 0), float(q.assigned_weight or 1)
    if st == "multiple":
        if is_tf:
            tf_pol = str(policy_snap.get("tf_double_bubble_policy") or "ZERO").upper()
            return "تظليل (صح + خطأ) معاً ← نصف الدرجة (50%) وفق سياسة الصح والخطأ المزدوج" if (0 < marks < weight) else f"تظليل (صح + خطأ) معاً ← اعتمد النظام (0) وفق سياسة الصح والخطأ المزدوج ({'صفر' if tf_pol == 'ZERO' else tf_pol})"
        if 0 < marks < weight:
            return "تظليل مزدوج (أحدهما صحيح) ← نصف الدرجة (50%) وفق سياسة التظليل المزدوج"
        if marks == 0:
            from omr.grading_policy import normalize_choice
            parts = [normalize_choice(p) for p in marked_raw.replace(",", "+").split("+") if p.strip()]
            has_corr = bool(q.correct_choice) and normalize_choice(q.correct_choice) in parts
            return "تظليل مزدوج ← اعتمد النظام (0) وفق سياسة إلغاء التظليل المزدوج" if has_corr else "تظليل مزدوج (كلا الخيارين خطأ) ← اعتمد النظام (0) وفق سياسة التصحيح"
        return "تظليل مزدوج ← اعتمدت الدرجة وفق سياسة التظليل المزدوج"
    simple = {
        "half_filled": "تظليل نصفي/باهت ← محوّل للتدقيق وفق سياسة الدوائر غير المكتملة" if q.needs_review else "تظليل نصفي ← اعتمد وفق سياسة التظليل النصفي",
        "crossed": "علامة شطب ← محوّل للتدقيق وفق سياسة الشطب" if q.needs_review else "علامة شطب ← استُبعدت وفق سياسة الشطب المعتمدة",
        "erased": "أثر مسح ← طُبّقت سياسة آثار المسح",
        "ambiguous": "قراءة غير حاسمة (تعارض/ثقة منخفضة) ← محوّل للتدقيق البشري",
        "empty": "بدون تظليل ← اعتمد النظام (0) وفق سياسة الأسئلة المتروكة",
    }
    return simple.get(st, "تظليل سليم مطابق للإجابة النموذجية" if q.is_correct else "تظليل سليم غير مطابق للإجابة النموذجية")


def get_submission_question_breakdown(submission: Submission) -> dict[str, Any]:
    """Return real per-question AI grading decisions for one archived/graded submission."""
    from omr.models.OMRQuestionResult import OMRQuestionResult
    from omr.models.OMRSheetResult import OMRSheetResult

    latest_sr = (
        OMRSheetResult.objects.filter(submission=submission, is_deleted=False)
        .order_by("-id")
        .first()
    )
    q_rows = (
        list(OMRQuestionResult.objects.filter(sheet_result=latest_sr, is_deleted=False).order_by("question_number"))
        if latest_sr
        else []
    )
    policy_snap = (submission.layout_result or {}).get("scoring_policy_snapshot") or {}
    questions = []
    for q in q_rows:
        confs = q.choice_confidences or {}
        st = str(q.bubble_state or "").lower()
        marked_raw = q.final_marked_choice or q.marked_choice or ""
        if not marked_raw and st == "multiple" and confs:
            hit_keys = [str(k) for k, v in confs.items() if float(v or 0) >= 0.55]
            marked_raw = " + ".join(hit_keys)
        is_tf = len(q.darkness_values or {}) == 2 or len(confs) == 2 or int(q.question_number or 0) <= 20
        questions.append({
            "question_number": q.question_number,
            "bubble_state": q.bubble_state or "",
            "marked_choice": marked_raw,
            "correct_choice": q.correct_choice or "",
            "is_correct": q.is_correct,
            "assigned_weight": float(q.assigned_weight or 0),
            "marks_awarded": float(q.marks_awarded or 0),
            "confidence": round(float(q.final_confidence) * 100, 1) if q.final_confidence is not None else None,
            "needs_review": bool(q.needs_review),
            "darkness_values": q.darkness_values or {},
            "is_true_false": is_tf,
            "policy_reason": _describe_policy_reason(q, is_tf=is_tf, marked_raw=marked_raw, policy_snap=policy_snap),
        })
    sp = getattr(submission.registration, "student_profile", None) if submission.registration else None
    env_obj = getattr(submission, "envelope", None)
    is_blank_sheet = bool(
        (submission.layout_result or {}).get("is_blank_sheet")
        or (len(questions) > 0 and all(q["bubble_state"] == "empty" and not q["marked_choice"] for q in questions))
    )
    from omr.services.admin_status_service import ADMIN_STATUS_CHOICES, get_admin_status_label, get_submission_admin_status
    ast = get_submission_admin_status(submission)
    return {
        "success": True, "submission_id": submission.id,
        "seat_number": getattr(submission.registration, "seatNumber", "") if submission.registration else "",
        "student_name": getattr(sp, "name_ar", "") if sp else "",
        "model_code": getattr(submission.exam_version, "versionCode", "") if submission.exam_version else "",
        "source_filename": submission.source_filename or "", "envelope_code": env_obj.envelope_code if env_obj else "",
        "is_blank_sheet": is_blank_sheet, "admin_status": ast, "admin_status_label": get_admin_status_label(ast),
        "admin_status_choices": ADMIN_STATUS_CHOICES,
        "total_score": float(submission.total_score) if submission.total_score is not None else None,
        "status": submission.status, "questions": questions,
    }
