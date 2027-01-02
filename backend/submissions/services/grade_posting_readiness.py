"""Exact pre-posting readiness & breakdown calculator for ministerial school exams."""

from __future__ import annotations

from decimal import Decimal

from academic.choices.school_choices import GradeCategoryChoice
from exams.models.Exam import Exam
from exams.models.ExamPrintEnvelope import ExamPrintEnvelope
from exams.models.StudentExamRegistration import StudentExamRegistration
from omr.services.admin_status_service import ADMIN_STATUS_ABSENT, get_submission_admin_status
from omr.services.gradebook_helpers import compute_tamper_seal, is_submission_dispatched
from submissions.models.StudentExamGrade import StudentExamGrade
from submissions.models.Submission import Submission

PRESCAN_ENVELOPE_STATUSES = (
    ExamPrintEnvelope.Status.PLANNED,
    ExamPrintEnvelope.Status.PRINTING,
    ExamPrintEnvelope.Status.PRINTED,
    ExamPrintEnvelope.Status.VERIFIED_SEALED,
    ExamPrintEnvelope.Status.DISPATCHED,
    ExamPrintEnvelope.Status.RECEIVED_FOR_GRADING,
    ExamPrintEnvelope.Status.SCANNING,
)

PROCESSING_OR_REVIEW_STATUSES = (
    Submission.Status.PENDING,
    Submission.Status.ALIGNING,
    Submission.Status.OMR_PROCESSING,
    Submission.Status.HTR_PROCESSING,
    Submission.Status.JUDGING,
    Submission.Status.NEEDS_REVIEW,
)


def compute_exam_posting_readiness(exam: Exam, distribution_plan, *, exam_max: Decimal, error_cls) -> dict:
    """Compute exact, non-overlapping readiness counts separating unscanned, ungraded, review, and real absence."""
    if exam.institution_type != 'school':
        raise error_cls(
            "رصد الدرجات الرسمية للكنترول مخصص للاختبارات المدرسية الوزارية فقط.",
            code='NON_SCHOOL_EXAM',
        )

    regs_qs = StudentExamRegistration.objects.filter(examVersion__exam=exam, is_deleted=False)
    total_registered = regs_qs.count()

    # Exact envelope scan status breakdown
    unscanned_envs_qs = ExamPrintEnvelope.objects.filter(
        exam=exam, is_deleted=False, status__in=PRESCAN_ENVELOPE_STATUSES
    )
    unscanned_envelopes_count = unscanned_envs_qs.count()
    unscanned_students_count = regs_qs.filter(
        envelope__status__in=PRESCAN_ENVELOPE_STATUSES
    ).count() + regs_qs.filter(envelope__isnull=True).count()
    scanned_registered_count = max(0, total_registered - unscanned_students_count)

    subs_qs = Submission.objects.filter(exam=exam, is_deleted=False)
    total_submissions = subs_qs.count()
    ungraded_submissions_count = subs_qs.filter(status=Submission.Status.ARCHIVED).count()
    pending_review_count = subs_qs.filter(status__in=PROCESSING_OR_REVIEW_STATUSES).count()
    failed_count = subs_qs.filter(status=Submission.Status.FAILED).count()

    completed_subs = list(
        subs_qs.filter(status__in=[Submission.Status.COMPLETED, Submission.Status.REVIEWED])
        .only('id', 'registration_id', 'total_score', 'mcq_score', 'layout_result')
    )
    completed_count = len(completed_subs)
    unmatched_count = sum(1 for s in completed_subs if not s.registration_id)
    not_dispatched_count = sum(1 for s in completed_subs if not is_submission_dispatched(s))
    tampered_count = sum(
        1 for s in completed_subs
        if is_submission_dispatched(s)
        and (s.layout_result or {}).get('tamper_seal')
        and (s.layout_result or {}).get('dispatched_at')
        and compute_tamper_seal(s.id, s.total_score, s.mcq_score, (s.layout_result or {})['dispatched_at'])
        != (s.layout_result or {})['tamper_seal']
    )

    # Real expected absence = inside SCANNED envelopes with no submission, OR explicitly marked absent
    marked_absent_count = sum(1 for s in completed_subs if get_submission_admin_status(s) == ADMIN_STATUS_ABSENT)
    scanned_with_any_sub = regs_qs.exclude(
        envelope__status__in=PRESCAN_ENVELOPE_STATUSES
    ).exclude(envelope__isnull=True).filter(
        submission__exam=exam, submission__is_deleted=False
    ).values('id').distinct().count()
    absent_expected_count = max(0, scanned_registered_count - scanned_with_any_sub) + marked_absent_count

    posted_qs = StudentExamGrade.objects.filter(exam=exam, is_deleted=False)
    posted_count = posted_qs.count()
    approved_count = posted_qs.filter(lifecycle_status=StudentExamGrade.LifecycleStatus.APPROVED).count()
    dispatched_count = posted_qs.filter(lifecycle_status=StudentExamGrade.LifecycleStatus.DISPATCHED).count()
    locked_count = posted_qs.filter(is_locked=True).count()

    blockers: list[str] = []
    if total_registered == 0:
        blockers.append("لا يوجد طلاب مسكّنون في هذا الاختبار.")
    if unscanned_envelopes_count > 0:
        blockers.append(
            f"يوجد ({unscanned_envelopes_count}) مظروف لم يُسحب بعد ({unscanned_students_count} طالب). يجب سحبها وتصحيحها قبل الرصد."
        )
    if ungraded_submissions_count > 0:
        blockers.append(f"توجد ({ungraded_submissions_count}) ورقة مسحوبة لم تُصحَّح بعد.")
    if pending_review_count > 0:
        blockers.append(f"توجد ({pending_review_count}) ورقة ما زالت قيد المعالجة أو بانتظار المراجعة البشرية.")
    if failed_count > 0:
        blockers.append(f"توجد ({failed_count}) ورقة فاشلة المعالجة يجب حسمها أولاً.")
    if unmatched_count > 0:
        blockers.append(f"توجد ({unmatched_count}) ورقة مصححة غير مربوطة برقم جلوس طالب مسكّن.")
    if not_dispatched_count > 0:
        blockers.append(
            f"توجد ({not_dispatched_count}) ورقة لم تُرحَّل بعد من شاشة كشف الدرجات والترحيل. يجب ترحيلها وختمها أولاً."
        )
    if tampered_count > 0:
        blockers.append(
            f"تحذير أمني: تم رصد ({tampered_count}) ورقة تختلف درجتها الحالية عن بصمة الختم وقت الترحيل (SHA-256)."
        )
    if locked_count > 0:
        blockers.append(f"توجد ({locked_count}) درجة معتمدة ومقفلة مسبقاً لهذا الاختبار؛ لا يمكن إعادة الرصد الكلي فوق سجل مقفل.")

    score_match_ok = True
    plan_max = None
    if distribution_plan is not None:
        if distribution_plan.fk_type_of_grade.category != GradeCategoryChoice.FINAL_EXAM:
            score_match_ok = False
            blockers.append("يجب اختيار بند توزيع مصنّف كـ «امتحان نهائي» فقط.")
        plan_max = Decimal(str(distribution_plan.grade)).quantize(Decimal('0.01'))
        if exam_max != plan_max:
            score_match_ok = False
            blockers.append(
                f"عدم تطابق الدرجة: الدرجة النهائية للاختبار ({exam_max}) لا تطابق الدرجة الكبرى لبند التوزيع ({plan_max}). يُشترط التطابق التام."
            )

    return {
        'exam_id': exam.id,
        'exam_title': exam.title,
        'exam_code': exam.uniqueCode,
        'exam_max_score': float(exam_max),
        'plan_max_score': float(plan_max) if plan_max is not None else None,
        'score_match_ok': score_match_ok,
        'total_registered': total_registered,
        'scanned_registered_count': scanned_registered_count,
        'unscanned_envelopes_count': unscanned_envelopes_count,
        'unscanned_students_count': unscanned_students_count,
        'ungraded_submissions_count': ungraded_submissions_count,
        'total_submissions': total_submissions,
        'completed_submissions': completed_count,
        'pending_review_count': pending_review_count,
        'failed_count': failed_count,
        'unmatched_count': unmatched_count,
        'not_dispatched_count': not_dispatched_count,
        'tampered_count': tampered_count,
        'absent_expected_count': absent_expected_count,
        'posted_count': posted_count,
        'approved_count': approved_count,
        'dispatched_count': dispatched_count,
        'locked_count': locked_count,
        'can_post': len(blockers) == 0 and distribution_plan is not None,
        'blockers': blockers,
    }
