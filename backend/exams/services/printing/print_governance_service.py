"""Centralized Print Lifecycle Governance & Audited Reprint Service.

Single source of truth for forward-only envelope transitions, hard immutability
gates (post-print / post-dispatch / post-receipt / scanning / grading), and
audited full-center / envelope reprinting requiring a documented reason.
"""
from __future__ import annotations

from typing import Any, Iterable, Optional

from django.db import transaction
from django.db.models import Q

from exams.models.DirectPrintJob import DirectPrintJob
from exams.models.ExamDistribution import ExamDistribution
from exams.models.ExamPrintEnvelope import ExamPrintEnvelope
from exams.models.PrintReprintLog import PrintReprintLog

# Canonical forward-only lifecycle status sets
COMPLETED_PRINT_ENVELOPE_STATUSES = (
    ExamPrintEnvelope.Status.PRINTED,
    ExamPrintEnvelope.Status.VERIFIED_SEALED,
    ExamPrintEnvelope.Status.DISPATCHED,
    ExamPrintEnvelope.Status.RECEIVED_FOR_GRADING,
    ExamPrintEnvelope.Status.SCANNING,
    ExamPrintEnvelope.Status.SCANNED,
    ExamPrintEnvelope.Status.GRADING,
    ExamPrintEnvelope.Status.GRADED,
    ExamPrintEnvelope.Status.GRADING_APPROVED,
    ExamPrintEnvelope.Status.REVIEW_APPROVED,
)
PRINT_STARTED_ENVELOPE_STATUSES = (ExamPrintEnvelope.Status.PRINTING,) + COMPLETED_PRINT_ENVELOPE_STATUSES
POST_SEAL_ENVELOPE_STATUSES = COMPLETED_PRINT_ENVELOPE_STATUSES[1:]
POST_DISPATCH_ENVELOPE_STATUSES = COMPLETED_PRINT_ENVELOPE_STATUSES[2:]
POST_RECEIPT_ENVELOPE_STATUSES = COMPLETED_PRINT_ENVELOPE_STATUSES[3:]

RUNNING_PRINT_JOB_STATUSES = (
    DirectPrintJob.Status.QUEUED,
    DirectPrintJob.Status.RENDERING,
    DirectPrintJob.Status.SPOOLING,
)
ACTIVE_PRINT_JOB_STATUSES = RUNNING_PRINT_JOB_STATUSES + (DirectPrintJob.Status.PAUSED_CHECKPOINT,)
LOCKING_PRINT_JOB_STATUSES = ACTIVE_PRINT_JOB_STATUSES + (
    DirectPrintJob.Status.AWAITING_CONFIRMATION,
    DirectPrintJob.Status.COMPLETED,
)

VALID_REPRINT_REASONS = {c[0] for c in PrintReprintLog.Reason.choices}
MIN_REPRINT_NOTE_LEN = 5


def _has_omr_results(exam) -> bool:
    from omr.models.OMRSheetResult import OMRSheetResult
    return OMRSheetResult.objects.filter(submission__exam=exam, is_deleted=False).exists()


def _has_archived_submissions(exam) -> bool:
    from submissions.models.Submission import Submission
    return Submission.objects.filter(exam=exam, is_deleted=False).exists()


def _printed_envelopes_q() -> Q:
    return (
        Q(status__in=PRINT_STARTED_ENVELOPE_STATUSES)
        | Q(questions_printed=True)
        | Q(omr_printed=True)
        | Q(label_printed=True)
    )


def _envelope_track_already_printed(env: ExamPrintEnvelope, document_track: str) -> bool:
    if env.status in COMPLETED_PRINT_ENVELOPE_STATUSES:
        return True
    if document_track == DirectPrintJob.DocumentTrack.QUESTIONS:
        return bool(env.questions_printed)
    if document_track == DirectPrintJob.DocumentTrack.OMR_SHEETS:
        return bool(env.omr_printed)
    if document_track == DirectPrintJob.DocumentTrack.ENVELOPE_COVERS:
        return bool(env.label_printed)
    return bool(env.questions_printed or env.omr_printed or env.label_printed)


def check_exam_unapprove_guard(exam, *, force: bool = False) -> Optional[dict[str, Any]]:
    """Enforce irreversible gates before reverting an approved exam to draft."""
    if _has_omr_results(exam):
        return {
            "success": False,
            "can_force": False,
            "code": "OMR_GRADING_STARTED",
            "message": "لا يمكن إلغاء اعتماد الاختبار بعد البدء في التصحيح الضوئي (OMR) لأوراق الإجابة.",
        }
    if _has_archived_submissions(exam):
        return {
            "success": False,
            "can_force": False,
            "code": "SCAN_ARCHIVE_EXISTS",
            "message": "لا يمكن إلغاء اعتماد الاختبار بعد سحب وأرشفة أوراق الطلاب في نظام المسح الضوئي.",
        }

    post_receipt_cnt = ExamPrintEnvelope.objects.filter(
        exam=exam, is_deleted=False, status__in=POST_RECEIPT_ENVELOPE_STATUSES
    ).count()
    if post_receipt_cnt > 0:
        return {
            "success": False,
            "can_force": False,
            "code": "ENVELOPES_RECEIVED_FOR_GRADING",
            "message": f"لا يمكن إلغاء اعتماد الاختبار لوجود ({post_receipt_cnt}) مظروف تم استلامه بالفعل لمرحلة المسح والتصحيح.",
        }

    completed_env_cnt = ExamPrintEnvelope.objects.filter(
        exam=exam, is_deleted=False, status__in=COMPLETED_PRINT_ENVELOPE_STATUSES
    ).count()
    if completed_env_cnt > 0:
        return {
            "success": False,
            "can_force": False,
            "code": "ENVELOPES_ALREADY_PRINTED",
            "message": (
                f"لا يمكن إلغاء اعتماد الاختبار بعد تأكيد طباعة أو ختم أو تسليم ({completed_env_cnt}) مظروف رسمي؛ "
                "إلغاء الاعتماد يُتلف أكواد الـ QR وتسكين الجلوس المطبوعة على الأوراق."
            ),
        }

    if DirectPrintJob.objects.filter(exam=exam, is_deleted=False, status__in=RUNNING_PRINT_JOB_STATUSES).exists():
        return {
            "success": False,
            "can_force": False,
            "code": "PRINT_JOB_RUNNING",
            "message": "لا يمكن إلغاء اعتماد الاختبار أثناء تنفيذ مهمة طباعة جارية حالياً في الخلفية.",
        }

    has_active_dist = ExamDistribution.objects.filter(
        exam=exam, is_deleted=False
    ).exclude(status=ExamDistribution.Status.CANCELLED).exists()
    if has_active_dist and not force:
        return {
            "success": False,
            "can_force": True,
            "code": "ACTIVE_DISTRIBUTION_CONFIRM",
            "message": "توجد مهمة توزيع نشطة على هذا الاختبار. هل تقبل إلغاء الاعتماد وإلغاء التوزيع المرتبط به؟",
        }

    from omr.models.OMRPrintOrder import OMRPrintOrder
    has_active_print = OMRPrintOrder.objects.filter(
        exam=exam, is_deleted=False
    ).exclude(status=OMRPrintOrder.Status.CANCELLED).exists()
    printing_cnt = ExamPrintEnvelope.objects.filter(exam=exam, is_deleted=False).filter(_printed_envelopes_q()).count()
    if (printing_cnt > 0 or has_active_print) and not force:
        return {
            "success": False,
            "can_force": True,
            "code": "PRINTING_STARTED_CONFIRM",
            "printedEnvelopesCount": printing_cnt,
            "message": (
                f"بدأت مرحلة تجهيز الطباعة على هذا الاختبار ({printing_cnt} مظروف قيد التجهيز). "
                "إذا قبلت إلغاء الاعتماد سيتم إلغاء المظاريف والتسكين المرتبطين به وإعادته لمسودة. هل تؤكد القبول؟"
            ),
        }
    return None


def check_exam_safe_delete_guard(exam) -> Optional[dict[str, Any]]:
    """Enforce strict ministry gates before soft-deleting an exam."""
    if exam.is_approved:
        return {
            "success": False,
            "requires_unapprove": True,
            "code": "EXAM_APPROVED",
            "message": "لا يمكن حذف اختبار معتمد رسمياً مباشرةً؛ يرجى «إلغاء الاعتماد (إعادة لمسودة)» أولاً ثم حذفه.",
        }
    if ExamDistribution.objects.filter(exam=exam, is_deleted=False).exclude(status=ExamDistribution.Status.CANCELLED).exists():
        return {"success": False, "code": "ACTIVE_DISTRIBUTION", "message": "لا يمكن حذف الاختبار لوجود مهمة توزيع نشطة عليه؛ يرجى إلغاء التوزيع أولاً."}

    from omr.models.OMRPrintOrder import OMRPrintOrder
    if OMRPrintOrder.objects.filter(exam=exam, is_deleted=False).exclude(status=OMRPrintOrder.Status.CANCELLED).exists():
        return {"success": False, "code": "ACTIVE_PRINT_ORDER", "message": "لا يمكن حذف الاختبار لوجود أمر طباعة نشط عليه؛ يرجى إلغاء أمر الطباعة أولاً."}

    if DirectPrintJob.objects.filter(exam=exam, is_deleted=False, status__in=LOCKING_PRINT_JOB_STATUSES).exists():
        return {"success": False, "code": "ACTIVE_PRINT_JOB", "message": "لا يمكن حذف الاختبار لوجود مهمة طباعة نشطة أو مكتملة مرتبطة به."}

    if _has_omr_results(exam) or _has_archived_submissions(exam):
        return {"success": False, "code": "OMR_DATA_EXISTS", "message": "لا يمكن حذف الاختبار لوجود أوراق إجابة مؤرشفة أو مصحّحة (OMR) مرتبطة به."}

    if ExamPrintEnvelope.objects.filter(exam=exam, is_deleted=False).filter(_printed_envelopes_q()).exists():
        return {"success": False, "code": "PRINTED_ENVELOPES_EXIST", "message": "لا يمكن حذف الاختبار لوجود مظاريف مطبوعة أو مختومة أو مستلمة مسجلة عليه."}
    return None


def check_cancel_dispatch_guard(exam) -> Optional[dict[str, Any]]:
    """Block cancelling exam distribution once printing, envelopes, or OMR archival/grading started."""
    from omr.models.OMRPrintOrder import OMRPrintOrder
    if OMRPrintOrder.objects.filter(
        exam=exam, is_deleted=False, status__in=[OMRPrintOrder.Status.PRINTING, OMRPrintOrder.Status.COMPLETED]
    ).exists():
        return {"success": False, "code": "PRINT_ORDER_ACTIVE", "message": "لا يمكن إلغاء مهمة التوزيع بعد بدء أو اكتمال طباعة الاختبار في المطبعة السرية."}

    if DirectPrintJob.objects.filter(exam=exam, is_deleted=False, status__in=LOCKING_PRINT_JOB_STATUSES).exists():
        return {"success": False, "code": "PRINT_JOB_ACTIVE", "message": "لا يمكن إلغاء مهمة التوزيع لوجود مهمة طباعة/تغليف جارية أو مؤكدة على هذا الاختبار."}

    if ExamPrintEnvelope.objects.filter(exam=exam, is_deleted=False).filter(_printed_envelopes_q()).exists():
        return {"success": False, "code": "ENVELOPES_PRINTING_OR_PRINTED", "message": "لا يمكن إلغاء مهمة التوزيع بعد بدء طباعة أو ختم مظاريف الاختبار."}

    if _has_archived_submissions(exam) or _has_omr_results(exam):
        return {"success": False, "code": "OMR_ARCHIVED_OR_GRADED", "message": "لا يمكن إلغاء مهمة التوزيع بعد بدء المسح والأرشفة أو التصحيح الضوئي لأوراق الطلاب."}
    return None


def check_envelope_regeneration_guard(exam, *, force: bool = False) -> Optional[dict[str, Any]]:
    """Protect envelopes from regeneration once printing is running or any envelope is printed/received."""
    if DirectPrintJob.objects.filter(exam=exam, is_deleted=False, status__in=ACTIVE_PRINT_JOB_STATUSES).exists():
        return {
            "success": False,
            "locked_permanent": True,
            "requires_force": False,
            "code": "PRINT_JOB_ACTIVE",
            "message": "لا يمكن إعادة توليد خطة المظاريف أثناء وجود مهمة طباعة جارية أو متوقفة مؤقتاً على هذا الاختبار.",
        }

    if _has_archived_submissions(exam) or _has_omr_results(exam):
        return {
            "success": False,
            "locked_permanent": True,
            "requires_force": False,
            "code": "OMR_DATA_EXISTS",
            "message": "لا يمكن إعادة توليد المظاريف بعد بدء سحب وأرشفة أو تصحيح أوراق الاختبار.",
        }

    completed_cnt = ExamPrintEnvelope.objects.filter(
        exam=exam, is_deleted=False, status__in=COMPLETED_PRINT_ENVELOPE_STATUSES
    ).count()
    if completed_cnt > 0:
        return {
            "success": False,
            "locked_permanent": True,
            "requires_force": False,
            "code": "ENVELOPES_LOCKED_AFTER_PRINT",
            "message": (
                f"تم قفل إعادة توليد المظاريف نهائياً لوجود ({completed_cnt}) مظروف مؤكّدة طباعته أو مختوم أو مُسلّم؛ "
                "يمكنك فقط إعادة طباعة مظروف/مركز بكتابة سبب التوثيق الأمني."
            ),
        }

    if not force:
        in_progress_cnt = ExamPrintEnvelope.objects.filter(
            exam=exam, is_deleted=False
        ).filter(_printed_envelopes_q()).count()
        if in_progress_cnt > 0:
            return {
                "success": False,
                "locked_permanent": False,
                "requires_force": True,
                "code": "ENVELOPES_IN_PROGRESS_CONFIRM",
                "message": (
                    f"توجد ({in_progress_cnt}) مظاريف قيد التجهيز للطباعة ولم تُؤكّد بعد. "
                    "هل تريد إعادة توليد المظاريف بشكل إجباري؟"
                ),
            }
    return None


def check_direct_print_submit_governance(
    exam,
    envelopes: Iterable[ExamPrintEnvelope],
    document_track: str,
    *,
    reprint_reason: str = "",
    reprint_notes: str = "",
) -> tuple[int, Optional[dict[str, Any]], list[ExamPrintEnvelope]]:
    """
    Validate exam/envelope printability and enforce audited reprint reason for already-printed centers/envelopes.
    Returns (http_status, error_payload_or_None, already_printed_envelopes).
    """
    env_list = list(envelopes)
    if not exam.is_approved:
        return 400, {
            "success": False,
            "code": "EXAM_NOT_APPROVED",
            "message": "لا يمكن بدء الطباعة لاختبار غير معتمد رسمياً.",
        }, []

    post_receipt = [e for e in env_list if e.status in POST_RECEIPT_ENVELOPE_STATUSES]
    if post_receipt:
        return 409, {
            "success": False,
            "code": "ENVELOPES_POST_RECEIPT_LOCKED",
            "locked_envelopes_count": len(post_receipt),
            "message": (
                f"الطباعة مقفلة نهائياً لوجود ({len(post_receipt)}) مظروف تم استلامه بالفعل لمرحلة المسح والتصحيح (OMR)."
            ),
        }, []

    from submissions.models.Submission import Submission
    from omr.models.OMRSheetResult import OMRSheetResult
    env_ids = [e.id for e in env_list if e.id]
    env_has_omr = bool(env_ids) and (
        Submission.objects.filter(envelope_id__in=env_ids, is_deleted=False).exists()
        or OMRSheetResult.objects.filter(submission__envelope_id__in=env_ids, is_deleted=False).exists()
    )
    already_printed = [e for e in env_list if _envelope_track_already_printed(e, document_track)]
    legacy_unlinked_omr = bool(already_printed) and Submission.objects.filter(exam=exam, envelope__isnull=True, is_deleted=False).exists()
    if env_has_omr or legacy_unlinked_omr:
        return 409, {"success": False, "code": "EXAM_OMR_LOCKED", "message": "الطباعة مقفلة نهائياً بعد بدء سحب أو تصحيح أوراق هذا المظروف/الاختبار في نظام OMR."}, []

    if already_printed:
        clean_reason = (reprint_reason or "").strip().lower()
        clean_notes = (reprint_notes or "").strip()
        if clean_reason not in VALID_REPRINT_REASONS or len(clean_notes) < MIN_REPRINT_NOTE_LEN:
            return 409, {
                "success": False, "code": "REPRINT_REASON_REQUIRED", "reprint_envelopes_count": len(already_printed),
                "message": f"توجد ({len(already_printed)}) مظاريف سبق تأكيد طباعتها ضمن هذا النطاق. يُسمح بإعادة الطباعة الكاملة للمركز/المظاريف فقط بعد تحديد نوع السبب وكتابة مبرّر واضح (5 أحرف على الأقل) للتوثيق الأمني.",
            }, already_printed
    return 200, None, already_printed


def record_audited_bulk_reprint(exam, envelopes: Iterable[ExamPrintEnvelope], document_track: str, *, reason: str, notes: str, user=None, job_ref: str = "") -> int:
    """Persist audited PrintReprintLog entries for an authorized full-center/envelope reprint."""
    env_list = list(envelopes)
    if not env_list:
        return 0
    doc_type_map = {
        DirectPrintJob.DocumentTrack.QUESTIONS: PrintReprintLog.DocumentType.QUESTION_PAPER,
        DirectPrintJob.DocumentTrack.OMR_SHEETS: PrintReprintLog.DocumentType.OMR_SHEET,
        DirectPrintJob.DocumentTrack.ENVELOPE_COVERS: PrintReprintLog.DocumentType.ENVELOPE_LABEL,
    }
    doc_type = doc_type_map.get(document_track, PrintReprintLog.DocumentType.FULL_ENVELOPE)
    clean_reason = reason if reason in VALID_REPRINT_REASONS else PrintReprintLog.Reason.OTHER
    final_notes = f"{f'[مهمة إعادة طباعة {job_ref}] ' if job_ref else ''}{(notes or '').strip()}"
    authed = user if (user and getattr(user, "is_authenticated", False)) else None
    logs = [
        PrintReprintLog(
            exam=exam, envelope=env, document_type=doc_type, reason=clean_reason, notes=final_notes,
            copies_count=max(1, int(env.students_count or env.total_sheets or 1)), reprinted_by=authed,
        )
        for env in env_list
    ]
    with transaction.atomic():
        PrintReprintLog.objects.bulk_create(logs)
        for env in env_list:
            env.print_count = int(env.print_count or 0) + 1
        ExamPrintEnvelope.objects.bulk_update(env_list, ["print_count"])
    return len(logs)


def check_print_settings_change_guard(exam) -> Optional[dict[str, Any]]:
    """Block changing or resetting exam print settings once printing started/completed or OMR began."""
    if DirectPrintJob.objects.filter(
        exam=exam, is_deleted=False,
        status__in=ACTIVE_PRINT_JOB_STATUSES + (DirectPrintJob.Status.AWAITING_CONFIRMATION,),
    ).exists():
        return {"success": False, "code": "PRINT_JOB_ACTIVE", "message": "لا يمكن تغيير أو اعتماد إعدادات طباعة جديدة أثناء وجود مهمة طباعة جارية أو بانتظار التأكيد على هذا الاختبار."}
    if _has_archived_submissions(exam) or _has_omr_results(exam):
        return {"success": False, "code": "OMR_DATA_EXISTS", "message": "لا يمكن تغيير إعدادات الطباعة والمظاريف بعد بدء سحب وأرشفة أو تصحيح أوراق الاختبار."}
    from omr.models.OMRPrintOrder import OMRPrintOrder
    if (
        ExamPrintEnvelope.objects.filter(exam=exam, is_deleted=False).filter(_printed_envelopes_q()).exists()
        or OMRPrintOrder.objects.filter(exam=exam, is_deleted=False, status__in=[OMRPrintOrder.Status.PRINTING, OMRPrintOrder.Status.COMPLETED]).exists()
    ):
        return {"success": False, "code": "PRINT_SETTINGS_LOCKED_AFTER_PRINT", "message": "تم قفل تغيير أو اعتماد إعدادات الطباعة والمظاريف بعد بدء أو تأكيد طباعة الاختبار؛ الإعداد الحالي للقراءة فقط."}
    return None


def build_governance_flags(status_code: str, counts: Optional[dict[str, Any]] = None) -> dict[str, Any]:
    """Compute UI-ready governance capability flags directly from authoritative print status."""
    c = counts or {}
    total, printed, received = int(c.get("total", 0)), int(c.get("printed", 0)), int(c.get("received", 0))
    printing, any_track = int(c.get("printing", 0)), int(c.get("any_track", 0))
    is_immutable = status_code == "received_for_grading" or (total > 0 and received >= total)
    is_running = status_code in ("queued", "printing")
    is_paused = status_code == "paused"
    locked_statuses = ("printed", "partially_printed", "sealed", "dispatched", "awaiting_confirmation")
    can_change_settings = not is_immutable and not is_running and not is_paused and status_code not in locked_statuses and printed == 0 and printing == 0 and any_track == 0
    can_regenerate = can_change_settings and total > 0

    lock_reason = ""
    if is_immutable:
        lock_reason = "تم استلام المظاريف لمرحلة المسح والتصحيح — السجل مقفل نهائياً للقراءة فقط."
    elif is_running:
        lock_reason = "توجد مهمة طباعة جارية حالياً — يرجى انتظار اكتمالها أو إيقافها مؤقتاً."
    elif printed > 0:
        lock_reason = "تم تأكيد الطباعة؛ تغيير إعدادات الطباعة وإعادة توليد المظاريف مقفلة، ويُسمح بإعادة الطباعة الكاملة للمركز بشرط كتابة سبب."

    return {
        "can_unapprove": not is_immutable and not is_running and printed == 0,
        "can_change_print_settings": can_change_settings,
        "can_generate_envelopes": not is_immutable and total == 0,
        "can_regenerate_envelopes": can_regenerate,
        "can_start_print": not is_immutable and total > 0 and not is_running,
        "requires_reprint_reason": not is_immutable and printed > 0,
        "is_immutable": is_immutable,
        "is_running": is_running,
        "lock_reason": lock_reason,
    }
