from decimal import Decimal
from django.db import transaction
from django.test import SimpleTestCase

from academic.choices.school_choices import GradeCategoryChoice, StudentSubjectStatusChoice
from academic.models.schools.SchoolMarksDistributionPlan import SchoolMarksDistributionPlan
from academic.models.schools.SchoolMarksSystem import SchoolMarksSystem
from academic.models.schools.SchoolTypeOfGrade import SchoolTypeOfGrade
from exams.models.Exam import Exam
from exams.models.StudentExamRegistration import StudentExamRegistration
from submissions.models.GradeDispatchBatch import GradeDispatchBatch
from submissions.models.StudentExamGrade import StudentExamGrade
from submissions.services.grade_adjustment_service import adjust_student_grade, export_grades_to_csv_bytes
from submissions.services.grade_posting_service import (
    GradeLedgerError,
    approve_and_lock_exam_grades,
    check_exam_posting_readiness,
    dispatch_exam_grades_to_control,
    post_exam_grades,
    rollback_dispatch_batch,
)


class ResultsGradeLedgerSmokeTests(SimpleTestCase):
    databases = {'default'}

    def test_strict_score_matching_and_full_lifecycle(self):
        """Verify strict no-scaling rule, non-final-exam block, and post -> approve -> dispatch -> adjust -> rollback."""
        reg_exam_id = (
            StudentExamRegistration.objects.filter(
                examVersion__exam__institution_type='school',
                examVersion__exam__is_deleted=False,
                examVersion__exam__total_marks__gt=0,
                is_deleted=False,
            )
            .values_list('examVersion__exam_id', flat=True)
            .order_by('-examVersion__exam_id')
            .first()
        )
        exam = Exam.objects.filter(id=reg_exam_id).first() if reg_exam_id else None
        if not exam:
            self.skipTest('No school exam with registrations available in DB.')

        exam_max = Decimal(str(exam.total_marks)).quantize(Decimal('0.01'))
        with transaction.atomic():
            try:
                t_final = SchoolTypeOfGrade.objects.create(
                    name_ar='امتحان نهائي اختباري',
                    category=GradeCategoryChoice.FINAL_EXAM,
                    is_active=True,
                )
                t_cw = SchoolTypeOfGrade.objects.create(
                    name_ar='أعمال سنة اختبارية',
                    category=GradeCategoryChoice.COLLECTOR,
                    is_active=True,
                )
                ms_mis = SchoolMarksSystem.objects.create(
                    name='نظام اختباري غير مطابق',
                    num_number=1,
                    max_grade=int(exam_max) + 20,
                    min_grade=10,
                    is_active=True,
                )
                plan_mis = SchoolMarksDistributionPlan.objects.create(
                    fk_marks_system=ms_mis,
                    fk_type_of_grade=t_final,
                    grade=int(exam_max) + 20,
                    fail_grade=10,
                    order=1,
                )
                r_mis = check_exam_posting_readiness(exam, plan_mis)
                self.assertFalse(r_mis['score_match_ok'])
                self.assertFalse(r_mis['can_post'])
                with self.assertRaises(GradeLedgerError):
                    post_exam_grades(exam, plan_mis)

                ms_exact = SchoolMarksSystem.objects.create(
                    name='نظام اختباري مطابق',
                    num_number=1,
                    max_grade=int(exam_max),
                    min_grade=int(exam_max / 2),
                    is_active=True,
                )
                plan_cw = SchoolMarksDistributionPlan.objects.create(
                    fk_marks_system=ms_exact,
                    fk_type_of_grade=t_cw,
                    grade=int(exam_max),
                    fail_grade=int(exam_max / 2),
                    order=1,
                )
                r_cw = check_exam_posting_readiness(exam, plan_cw)
                self.assertFalse(r_cw['can_post'])

                plan_ok = SchoolMarksDistributionPlan.objects.create(
                    fk_marks_system=ms_exact,
                    fk_type_of_grade=t_final,
                    grade=int(exam_max),
                    fail_grade=int(exam_max / 2),
                    order=2,
                )
                r_ok = check_exam_posting_readiness(exam, plan_ok)
                self.assertTrue(r_ok['score_match_ok'])
                if r_ok['can_post']:
                    posted = post_exam_grades(exam, plan_ok, include_absent=True)
                    self.assertGreater(posted['posted_total'], 0)

                    approved = approve_and_lock_exam_grades(exam)
                    self.assertEqual(approved['approved_count'], posted['posted_total'])

                    batch = dispatch_exam_grades_to_control(exam, notes='اختبار آلي')
                    self.assertTrue(batch.receipt_code.startswith('CTL-'))
                    self.assertEqual(len(batch.batch_checksum), 64)
                    self.assertEqual(batch.status, GradeDispatchBatch.Status.DISPATCHED)

                    csv_bytes = export_grades_to_csv_bytes(StudentExamGrade.objects.filter(dispatch_batch=batch))
                    self.assertIn(batch.receipt_code.encode('utf-8'), csv_bytes)

                    first_grade = StudentExamGrade.objects.filter(dispatch_batch=batch).first()
                    log = adjust_student_grade(
                        first_grade,
                        new_grade=Decimal('15.00') if exam_max >= 15 else Decimal('1.00'),
                        new_status=StudentSubjectStatusChoice.REGULAR,
                        adjustment_type='GRIEVANCE',
                        decree_reference='محضر-2026-01',
                        reason='مراجعة تظلم اختباري',
                    )
                    self.assertTrue(log.needs_redispatch)
                    first_grade.refresh_from_db()
                    self.assertEqual(first_grade.lifecycle_status, StudentExamGrade.LifecycleStatus.REOPENED)

                    rb = rollback_dispatch_batch(batch, reason='اختبار إلغاء الترحيل')
                    self.assertGreaterEqual(rb['reopened_count'], 1)
                    batch.refresh_from_db()
                    self.assertEqual(batch.status, GradeDispatchBatch.Status.ROLLED_BACK)
            finally:
                transaction.set_rollback(True)
