import uuid
from decimal import Decimal
from django.db import transaction
from django.utils import timezone

from academic.choices.school_choices import GradeCategoryChoice, StudentSubjectStatusChoice
from academic.models.schools.SchoolClassSubject import SchoolClassSubject
from academic.models.schools.SchoolMarksDistributionPlan import SchoolMarksDistributionPlan
from academic.models.schools.StudentSubjectEnrollment import StudentSubjectEnrollment
from exams.models.Exam import Exam
from exams.models.StudentExamRegistration import StudentExamRegistration
from submissions.models.GradeDispatchBatch import GradeDispatchBatch
from submissions.models.StudentExamGrade import StudentExamGrade
from submissions.models.Submission import Submission


class GradeLedgerError(Exception):
    """Explicit domain validation error for student grade posting, approval, dispatch, and adjustments."""

    def __init__(self, message: str, code: str = 'GRADE_LEDGER_ERROR', details: dict | None = None):
        super().__init__(message)
        self.message = message
        self.code = code
        self.details = details or {}


def resolve_exam_class_subject(exam: Exam) -> SchoolClassSubject | None:
    """Resolve the SchoolClassSubject linked to a ministerial school exam."""
    if exam.class_subject_id:
        return exam.class_subject
    if exam.class_track_id and exam.school_subject_id:
        return (
            SchoolClassSubject.objects.select_related('marks_system')
            .filter(class_track_id=exam.class_track_id, school_subject_id=exam.school_subject_id, is_deleted=False)
            .first()
        )
    return None


def get_exam_final_distribution_plans(exam: Exam) -> list[SchoolMarksDistributionPlan]:
    """Return active FINAL_EXAM distribution plans eligible for this school exam."""
    cs = resolve_exam_class_subject(exam)
    qs = SchoolMarksDistributionPlan.objects.select_related('fk_marks_system', 'fk_type_of_grade').filter(
        is_deleted=False,
        fk_marks_system__is_deleted=False,
        fk_marks_system__is_active=True,
        fk_type_of_grade__is_deleted=False,
        fk_type_of_grade__category=GradeCategoryChoice.FINAL_EXAM,
    )
    if cs and cs.marks_system_id:
        scoped = list(qs.filter(fk_marks_system_id=cs.marks_system_id).order_by('order', 'id'))
        if scoped:
            return scoped
    return list(qs.order_by('fk_marks_system_id', 'order', 'id'))


def _resolve_exam_max_score(exam: Exam) -> Decimal:
    raw = Decimal(str(exam.total_marks or 0)).quantize(Decimal('0.01'))
    if raw <= 0:
        raise GradeLedgerError("الدرجة الكلية للاختبار غير مضبوطة (يجب أن تكون أكبر من الصفر).", code='INVALID_EXAM_MARKS')
    return raw


def check_exam_posting_readiness(exam: Exam, distribution_plan: SchoolMarksDistributionPlan | None = None) -> dict:
    """Inspect all pre-posting gates for a ministerial school exam (strict score matching, no scaling)."""
    if exam.institution_type != 'school':
        raise GradeLedgerError(
            "رصد الدرجات الرسمية للكنترول مخصص للاختبارات المدرسية الوزارية فقط.",
            code='NON_SCHOOL_EXAM',
        )

    exam_max = _resolve_exam_max_score(exam)
    regs_qs = StudentExamRegistration.objects.filter(examVersion__exam=exam, is_deleted=False)
    total_registered = regs_qs.count()

    subs_qs = Submission.objects.filter(exam=exam, is_deleted=False)
    total_submissions = subs_qs.count()
    pending_review_count = subs_qs.filter(
        status__in=[
            Submission.Status.PENDING,
            Submission.Status.ALIGNING,
            Submission.Status.OMR_PROCESSING,
            Submission.Status.HTR_PROCESSING,
            Submission.Status.JUDGING,
            Submission.Status.NEEDS_REVIEW,
        ]
    ).count()
    failed_count = subs_qs.filter(status=Submission.Status.FAILED).count()
    completed_count = subs_qs.filter(status__in=[Submission.Status.COMPLETED, Submission.Status.REVIEWED]).count()
    unmatched_count = subs_qs.filter(
        status__in=[Submission.Status.COMPLETED, Submission.Status.REVIEWED],
        registration__isnull=True,
    ).count()

    posted_qs = StudentExamGrade.objects.filter(exam=exam, is_deleted=False)
    posted_count = posted_qs.count()
    approved_count = posted_qs.filter(lifecycle_status=StudentExamGrade.LifecycleStatus.APPROVED).count()
    dispatched_count = posted_qs.filter(lifecycle_status=StudentExamGrade.LifecycleStatus.DISPATCHED).count()
    locked_count = posted_qs.filter(is_locked=True).count()

    blockers = []
    if total_registered == 0:
        blockers.append("لا يوجد طلاب مسكّنون في هذا الاختبار.")
    if pending_review_count > 0:
        blockers.append(f"توجد ({pending_review_count}) ورقة ما زالت قيد المعالجة أو بانتظار المراجعة البشرية.")
    if failed_count > 0:
        blockers.append(f"توجد ({failed_count}) ورقة فاشلة المعالجة يجب حسمها أولاً.")
    if unmatched_count > 0:
        blockers.append(f"توجد ({unmatched_count}) ورقة مصححة غير مربوطة برقم جلوس طالب مسكّن.")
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
        'total_submissions': total_submissions,
        'completed_submissions': completed_count,
        'pending_review_count': pending_review_count,
        'failed_count': failed_count,
        'unmatched_count': unmatched_count,
        'absent_expected_count': max(total_registered - completed_count, 0),
        'posted_count': posted_count,
        'approved_count': approved_count,
        'dispatched_count': dispatched_count,
        'locked_count': locked_count,
        'can_post': len(blockers) == 0 and distribution_plan is not None,
        'blockers': blockers,
    }


@transaction.atomic
def post_exam_grades(exam: Exam, distribution_plan: SchoolMarksDistributionPlan, user=None, include_absent: bool = True) -> dict:
    """Post all verified OMR submissions + absent/special registrations into StudentExamGrade (strict match, no scaling)."""
    readiness = check_exam_posting_readiness(exam, distribution_plan)
    if not readiness['can_post']:
        raise GradeLedgerError(
            "تعذّر رصد الدرجات قبل استيفاء متطلبات الجاهزية: " + " | ".join(readiness['blockers']),
            code='POSTING_PRECONDITION_FAILED',
            details={'blockers': readiness['blockers']},
        )

    cs = resolve_exam_class_subject(exam)
    exam_max = _resolve_exam_max_score(exam)
    comp_max = Decimal(str(distribution_plan.grade)).quantize(Decimal('0.01'))
    comp_fail = Decimal(str(distribution_plan.fail_grade or 0)).quantize(Decimal('0.01'))

    regs = list(
        StudentExamRegistration.objects.select_related('student_profile', 'exam_center')
        .filter(examVersion__exam=exam, is_deleted=False)
        .order_by('seatNumber', 'id')
    )
    subs = list(
        Submission.objects.filter(
            exam=exam,
            status__in=[Submission.Status.COMPLETED, Submission.Status.REVIEWED],
            is_deleted=False,
        )
    )
    sub_by_reg_id = {s.registration_id: s for s in subs if s.registration_id}

    enrollment_status_by_student = {}
    if cs and exam.year_id:
        for sse in StudentSubjectEnrollment.objects.filter(
            class_subject=cs, academic_year_id=exam.year_id, is_deleted=False
        ):
            enrollment_status_by_student[sse.student_id] = sse.status

    now = timezone.now()
    actor = user if (user and user.is_authenticated) else None
    created_count = updated_count = absent_count = present_count = 0

    for reg in regs:
        sub = sub_by_reg_id.get(reg.id)
        if sub is None and not include_absent:
            continue

        existing_status = enrollment_status_by_student.get(reg.student_profile_id)
        if sub is not None:
            raw_mcq = Decimal(str(sub.mcq_score or 0)).quantize(Decimal('0.01'))
            raw_essay = Decimal(str(sub.essay_score or 0)).quantize(Decimal('0.01'))
            raw_total = Decimal(str(sub.total_score if sub.total_score is not None else (raw_mcq + raw_essay))).quantize(Decimal('0.01'))
            if raw_total > comp_max:
                raise GradeLedgerError(
                    f"درجة الطالب (جلوس {reg.seatNumber}: {raw_total}) تتجاوز الدرجة الكبرى للبند ({comp_max}).",
                    code='SCORE_EXCEEDS_MAX',
                )
            subj_status = (
                existing_status
                if existing_status in StudentSubjectStatusChoice.BARRED_CODES
                else StudentSubjectStatusChoice.REGULAR
            )
            final_grade = Decimal('0.00') if subj_status in StudentSubjectStatusChoice.BARRED_CODES else raw_total
            present_count += 1
        else:
            raw_mcq = raw_essay = raw_total = final_grade = Decimal('0.00')
            subj_status = (
                existing_status
                if existing_status in StudentSubjectStatusChoice.SPECIAL_CODES
                else StudentSubjectStatusChoice.ABSENT
            )
            absent_count += 1

        _grade_obj, created = StudentExamGrade.objects.update_or_create(
            exam=exam,
            registration=reg,
            is_deleted=False,
            defaults={
                'academic_year_id': exam.year_id,
                'student_id': reg.student_profile_id,
                'submission': sub,
                'class_subject': cs,
                'distribution_plan': distribution_plan,
                'exam_center_id': reg.exam_center_id,
                'seat_number': str(reg.seatNumber or ''),
                'secret_number': reg.secretNumber,
                'raw_mcq_score': raw_mcq,
                'raw_essay_score': raw_essay,
                'raw_total_score': raw_total,
                'raw_max_score': exam_max,
                'final_grade': final_grade,
                'component_max_grade': comp_max,
                'component_fail_grade': comp_fail,
                'subject_status': subj_status,
                'lifecycle_status': StudentExamGrade.LifecycleStatus.POSTED,
                'is_locked': False,
                'posted_by': actor,
                'posted_at': now,
            },
        )
        if created:
            created_count += 1
        else:
            updated_count += 1

    return {
        'exam_id': exam.id,
        'distribution_plan_id': distribution_plan.id,
        'posted_total': created_count + updated_count,
        'created_count': created_count,
        'updated_count': updated_count,
        'present_count': present_count,
        'absent_count': absent_count,
    }


@transaction.atomic
def approve_and_lock_exam_grades(exam: Exam, user=None) -> dict:
    """Approve and lock all POSTED/REOPENED grades for an exam prior to Control dispatch."""
    grades = list(
        StudentExamGrade.objects.filter(
            exam=exam,
            is_deleted=False,
            lifecycle_status__in=[StudentExamGrade.LifecycleStatus.POSTED, StudentExamGrade.LifecycleStatus.REOPENED],
        )
    )
    if not grades:
        raise GradeLedgerError("لا توجد درجات مرصودة جاهزة للاعتماد والقفل في هذا الاختبار.", code='NO_GRADES_TO_APPROVE')

    now = timezone.now()
    actor = user if (user and user.is_authenticated) else None
    for g in grades:
        g.lifecycle_status = StudentExamGrade.LifecycleStatus.APPROVED
        g.is_locked = True
        g.approved_by = actor
        g.approved_at = now
        g.save()

    return {'approved_count': len(grades), 'approved_at': now.isoformat()}


@transaction.atomic
def dispatch_exam_grades_to_control(exam: Exam, user=None, notes: str = '') -> GradeDispatchBatch:
    """Create a persisted GradeDispatchBatch with official receipt code & SHA-256 seal for approved grades."""
    grades = list(
        StudentExamGrade.objects.select_related('distribution_plan').filter(
            exam=exam,
            is_deleted=False,
            lifecycle_status=StudentExamGrade.LifecycleStatus.APPROVED,
        )
    )
    if not grades:
        raise GradeLedgerError(
            "لا توجد درجات معتمدة ومقفلة جاهزة للترحيل؛ يرجى اعتماد الدرجات وقفلها أولاً.",
            code='NO_APPROVED_GRADES',
        )

    now = timezone.now()
    actor = user if (user and user.is_authenticated) else None
    receipt_code = f"CTL-{now.strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
    present_cnt = sum(1 for g in grades if g.subject_status == StudentSubjectStatusChoice.REGULAR)
    absent_cnt = len(grades) - present_cnt

    batch = GradeDispatchBatch.objects.create(
        receipt_code=receipt_code,
        exam=exam,
        distribution_plan=grades[0].distribution_plan,
        target_system=GradeDispatchBatch.TargetSystem.CONTROL,
        status=GradeDispatchBatch.Status.DISPATCHED,
        students_count=len(grades),
        present_count=present_cnt,
        absent_count=absent_cnt,
        dispatched_by=actor,
        dispatched_at=now,
        notes=(notes or '').strip(),
    )

    hashes = []
    for g in grades:
        g.lifecycle_status = StudentExamGrade.LifecycleStatus.DISPATCHED
        g.is_locked = True
        g.dispatch_batch = batch
        g.save()
        hashes.append(g.integrity_hash)

    batch.batch_checksum = GradeDispatchBatch.compute_checksum(receipt_code, hashes)
    batch.save(update_fields=['batch_checksum'])
    return batch


@transaction.atomic
def rollback_dispatch_batch(batch: GradeDispatchBatch, reason: str, user=None) -> dict:
    """Officially roll back a dispatched batch with mandatory audit reason."""
    clean_reason = (reason or '').strip()
    if not clean_reason:
        raise GradeLedgerError("يرجى إدخال مبرر إلغاء الترحيل قبل المتابعة.", code='ROLLBACK_REASON_REQUIRED')
    if batch.status == GradeDispatchBatch.Status.ROLLED_BACK:
        raise GradeLedgerError("هذه الدفعة ملغاة مسبقاً.", code='ALREADY_ROLLED_BACK')

    now = timezone.now()
    actor = user if (user and user.is_authenticated) else None
    grades = list(StudentExamGrade.objects.filter(dispatch_batch=batch, is_deleted=False))
    for g in grades:
        g.lifecycle_status = StudentExamGrade.LifecycleStatus.REOPENED
        g.is_locked = False
        g.dispatch_batch = None
        g.save()

    batch.status = GradeDispatchBatch.Status.ROLLED_BACK
    batch.rolled_back_by = actor
    batch.rolled_back_at = now
    batch.rollback_reason = clean_reason
    batch.save()
    return {'reopened_count': len(grades), 'receipt_code': batch.receipt_code}
