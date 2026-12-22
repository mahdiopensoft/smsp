import csv
import io
import math
from decimal import Decimal, InvalidOperation
from django.db import transaction
from django.db.models import Q

from academic.choices.school_choices import StudentSubjectStatusChoice
from academic.models.schools.StudentSubjectEnrollment import StudentSubjectEnrollment
from exams.models.StudentExamRegistration import StudentExamRegistration
from omr.models.OMRQuestionResult import OMRQuestionResult
from submissions.models.StudentExamGrade import StudentExamGrade
from submissions.models.StudentGradeAdjustmentLog import StudentGradeAdjustmentLog
from submissions.models.Submission import Submission
from submissions.services.grade_posting_service import GradeLedgerError, resolve_exam_class_subject


@transaction.atomic
def adjust_student_grade(
    student_grade: StudentExamGrade,
    *,
    new_grade,
    new_status,
    adjustment_type: str,
    decree_reference: str,
    reason: str,
    user=None,
) -> StudentGradeAdjustmentLog:
    """Apply an audited grievance, re-grading, essay update, or status adjustment to a StudentExamGrade."""
    ref = (decree_reference or '').strip()
    clean_reason = (reason or '').strip()
    if not ref:
        raise GradeLedgerError("رقم المحضر أو قرار اللجنة إلزامي لتوثيق أي تعديل على الدرجة.", code='DECREE_REQUIRED')
    if not clean_reason:
        raise GradeLedgerError("سبب التعديل والمبرر الرسمي إلزامي.", code='REASON_REQUIRED')

    try:
        dec_grade = Decimal(str(new_grade)).quantize(Decimal('0.01'))
    except (InvalidOperation, ValueError, TypeError):
        raise GradeLedgerError("قيمة الدرجة الجديدة غير صالحة.", code='INVALID_GRADE')

    if dec_grade < Decimal('0.00') or dec_grade > student_grade.component_max_grade:
        raise GradeLedgerError(
            f"الدرجة الجديدة ({dec_grade}) يجب أن تكون بين 0 و {student_grade.component_max_grade}.",
            code='GRADE_OUT_OF_RANGE',
        )

    norm_status = StudentSubjectStatusChoice.normalize(new_status)
    if norm_status in StudentSubjectStatusChoice.SPECIAL_CODES:
        dec_grade = Decimal('0.00')

    was_dispatched = student_grade.lifecycle_status == StudentExamGrade.LifecycleStatus.DISPATCHED
    old_grade = student_grade.final_grade
    old_status = student_grade.subject_status
    actor = user if (user and user.is_authenticated) else None

    log = StudentGradeAdjustmentLog.objects.create(
        student_grade=student_grade,
        adjustment_type=adjustment_type or StudentGradeAdjustmentLog.AdjustmentType.GRIEVANCE,
        old_grade=old_grade,
        new_grade=dec_grade,
        old_status=old_status,
        new_status=norm_status,
        decree_reference=ref,
        reason=clean_reason,
        needs_redispatch=was_dispatched,
        changed_by=actor,
        approved_by=actor,
    )

    student_grade.final_grade = dec_grade
    student_grade.subject_status = norm_status
    student_grade.lifecycle_status = StudentExamGrade.LifecycleStatus.REOPENED
    student_grade.is_locked = False
    student_grade.save()
    return log


def build_grade_inspection_payload(student_grade: StudentExamGrade, request=None) -> dict:
    """Return scanned OMR sheet URLs, per-question OMR breakdown, and adjustment history for grievance review."""
    sub = student_grade.submission
    original_url = None
    aligned_url = None
    questions = []

    if sub is not None:
        if sub.original_image:
            original_url = request.build_absolute_uri(sub.original_image.url) if request else sub.original_image.url
        if sub.aligned_image:
            aligned_url = request.build_absolute_uri(sub.aligned_image.url) if request else sub.aligned_image.url

        qrs = OMRQuestionResult.objects.filter(
            sheet_result__submission_id=sub.id, is_deleted=False
        ).order_by('question_number')
        questions = [
            {
                'question_number': qr.question_number,
                'marked_choice': qr.final_marked_choice or qr.marked_choice or '—',
                'correct_choice': qr.correct_choice or '—',
                'is_correct': qr.is_correct,
                'bubble_state': qr.get_bubble_state_display(),
                'marks_awarded': float(qr.marks_awarded or 0),
                'assigned_weight': float(qr.assigned_weight or 0),
                'confidence': round(float(qr.final_confidence or 0) * 100, 1),
            }
            for qr in qrs
        ]

    return {
        'submission_id': sub.id if sub else None,
        'submission_status': sub.get_status_display() if sub else None,
        'original_image_url': original_url,
        'aligned_image_url': aligned_url,
        'overall_confidence': round(float(sub.overall_confidence or 0) * 100, 1) if (sub and sub.overall_confidence is not None) else None,
        'questions': questions,
    }


def export_grades_to_csv_bytes(grades_qs) -> bytes:
    """Export official StudentExamGrade records into UTF-8 BOM CSV ready for Control import."""
    buf = io.StringIO()
    buf.write('\ufeff')
    writer = csv.writer(buf)
    writer.writerow([
        'رقم الجلوس', 'الرقم السري', 'اسم الطالب', 'الاختبار', 'المادة',
        'بند التوزيع', 'الدرجة المرصودة', 'الدرجة العظمى', 'الدرجة الصغرى',
        'حالة المادة', 'النتيجة', 'حالة الاعتماد', 'رقم إيصال الكنترول', 'بصمة السلامة',
    ])
    for g in grades_qs:
        student_name = g.student.name_ar if g.student_id and g.student else '—'
        subj_name = g.exam.resolved_subject_name if g.exam_id and g.exam else '—'
        plan_name = g.distribution_plan.fk_type_of_grade.name_ar if g.distribution_plan_id else '—'
        receipt = g.dispatch_batch.receipt_code if g.dispatch_batch_id and g.dispatch_batch else '—'
        writer.writerow([
            g.seat_number,
            g.secret_number or '',
            student_name,
            g.exam.title if g.exam_id else '',
            subj_name or '',
            plan_name,
            str(g.final_grade),
            str(g.component_max_grade),
            str(g.component_fail_grade),
            g.get_subject_status_display(),
            'ناجح' if g.is_pass else 'راسب',
            g.get_lifecycle_status_display(),
            receipt,
            g.integrity_hash[:16],
        ])
    return buf.getvalue().encode('utf-8')


def build_posting_preview_page(exam, distribution_plan=None, *, include_absent: bool = True, search: str = '', page: int = 1, per_page: int = 10) -> dict:
    """Build paginated pre-posting preview rows from registrations + completed OMR submissions."""
    cs = resolve_exam_class_subject(exam)
    comp_max = Decimal(str(distribution_plan.grade if distribution_plan else (exam.total_marks or 0))).quantize(Decimal('0.01'))
    comp_fail = Decimal(str(distribution_plan.fail_grade if distribution_plan else 0)).quantize(Decimal('0.01'))
    status_labels = dict(StudentSubjectStatusChoice.choices)

    regs_qs = StudentExamRegistration.objects.select_related('student_profile').filter(
        examVersion__exam=exam, is_deleted=False
    )
    if search:
        regs_qs = regs_qs.filter(
            Q(seatNumber__icontains=search)
            | Q(secretNumber__icontains=search)
            | Q(student_profile__name_ar__icontains=search)
        )
    if not include_absent:
        done_reg_ids = Submission.objects.filter(
            exam=exam,
            status__in=[Submission.Status.COMPLETED, Submission.Status.REVIEWED],
            is_deleted=False,
            registration_id__isnull=False,
        ).values_list('registration_id', flat=True)
        regs_qs = regs_qs.filter(id__in=done_reg_ids)

    regs_qs = regs_qs.order_by('seatNumber', 'id')
    total = regs_qs.count()
    per_page = max(1, min(100, int(per_page or 10)))
    num_pages = max(1, math.ceil(total / per_page)) if total else 1
    page = min(max(1, int(page or 1)), num_pages)
    offset = (page - 1) * per_page
    page_regs = list(regs_qs[offset:offset + per_page])

    reg_ids = [r.id for r in page_regs]
    sub_by_reg = {
        s.registration_id: s
        for s in Submission.objects.filter(
            exam=exam,
            registration_id__in=reg_ids,
            status__in=[Submission.Status.COMPLETED, Submission.Status.REVIEWED],
            is_deleted=False,
        )
    }
    sse_by_student = {}
    if cs and exam.year_id and page_regs:
        sids = [r.student_profile_id for r in page_regs if r.student_profile_id]
        for sse in StudentSubjectEnrollment.objects.filter(
            class_subject=cs, academic_year_id=exam.year_id, student_id__in=sids, is_deleted=False
        ):
            sse_by_student[sse.student_id] = sse.status

    rows = []
    for reg in page_regs:
        sub = sub_by_reg.get(reg.id)
        existing_st = sse_by_student.get(reg.student_profile_id)
        if sub is not None:
            mcq = Decimal(str(sub.mcq_score or 0)).quantize(Decimal('0.01'))
            essay = Decimal(str(sub.essay_score or 0)).quantize(Decimal('0.01'))
            raw_tot = Decimal(str(sub.total_score if sub.total_score is not None else (mcq + essay))).quantize(Decimal('0.01'))
            subj_st = existing_st if existing_st in StudentSubjectStatusChoice.BARRED_CODES else StudentSubjectStatusChoice.REGULAR
            final_g = Decimal('0.00') if subj_st in StudentSubjectStatusChoice.BARRED_CODES else raw_tot
        else:
            mcq = essay = final_g = Decimal('0.00')
            subj_st = existing_st if existing_st in StudentSubjectStatusChoice.SPECIAL_CODES else StudentSubjectStatusChoice.ABSENT

        is_pass = (subj_st == StudentSubjectStatusChoice.REGULAR) and (final_g >= comp_fail)
        rows.append({
            'id': f'preview-{reg.id}',
            'seat_number': str(reg.seatNumber or ''),
            'secret_number': reg.secretNumber or '',
            'student_name': reg.student_profile.name_ar if reg.student_profile_id and reg.student_profile else '—',
            'raw_mcq_score': str(mcq),
            'raw_essay_score': str(essay),
            'final_grade': str(final_g),
            'component_max_grade': str(comp_max),
            'subject_status': str(subj_st),
            'subject_status_display': str(status_labels.get(subj_st, subj_st)),
            'is_pass': is_pass,
            'lifecycle_status': 'PREVIEW',
            'lifecycle_status_display': 'بانتظار الرصد',
        })

    return {
        'results': rows,
        'count': total,
        'is_preview': True,
        'pagination': {
            'count': total,
            'current_page': page,
            'num_pages': num_pages,
            'page_size': per_page,
            'has_next': page < num_pages,
            'has_previous': page > 1,
            'links': {'next': None, 'previous': None},
        },
    }
