import hashlib
from decimal import Decimal
from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _
from OpenSoftCoreV41.utils.abstract_models.soft_delete_model import SoftDeleteModel
from academic.choices.school_choices import StudentSubjectStatusChoice


class StudentExamGrade(SoftDeleteModel):
    """Official persisted student final-exam grade record ready for Control dispatch."""

    class LifecycleStatus(models.TextChoices):
        POSTED = 'POSTED', _("مرصود")
        APPROVED = 'APPROVED', _("معتمد ومقفل")
        DISPATCHED = 'DISPATCHED', _("مُرحّل للكنترول")
        REOPENED = 'REOPENED', _("مفتوح للتظلم / التعديل")

    exam = models.ForeignKey(
        'exams.Exam',
        on_delete=models.PROTECT,
        related_name='student_exam_grades',
        verbose_name=_("الاختبار"),
    )
    academic_year = models.ForeignKey(
        'academic.AcademicYear',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='student_exam_grades',
        verbose_name=_("العام الدراسي"),
    )
    student = models.ForeignKey(
        'academic.Student',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='exam_grades',
        verbose_name=_("الطالب"),
    )
    registration = models.ForeignKey(
        'exams.StudentExamRegistration',
        on_delete=models.PROTECT,
        related_name='official_grades',
        verbose_name=_("تسجيل الطالب والجلوس"),
    )
    submission = models.ForeignKey(
        'submissions.Submission',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='official_grades',
        verbose_name=_("ورقة التصحيح الآلي"),
    )
    class_subject = models.ForeignKey(
        'academic.SchoolClassSubject',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='student_exam_grades',
        verbose_name=_("مادة مسار الصف"),
    )
    distribution_plan = models.ForeignKey(
        'academic.SchoolMarksDistributionPlan',
        on_delete=models.PROTECT,
        related_name='student_exam_grades',
        verbose_name=_("بند التوزيع (الامتحان النهائي)"),
    )
    exam_center = models.ForeignKey(
        'academic.ExamCenter',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='student_exam_grades',
        verbose_name=_("المركز الامتحاني"),
    )
    seat_number = models.CharField(max_length=50, db_index=True, verbose_name=_("رقم الجلوس"))
    secret_number = models.CharField(max_length=50, null=True, blank=True, db_index=True, verbose_name=_("الرقم السري"))

    # Raw OMR / Paper Scores (strictly matched to distribution_plan.grade — no scaling)
    raw_mcq_score = models.DecimalField(
        max_digits=6, decimal_places=2, default=Decimal('0.00'),
        validators=[MinValueValidator(Decimal('0.00'))],
        verbose_name=_("درجة الخيارات الخام"),
    )
    raw_essay_score = models.DecimalField(
        max_digits=6, decimal_places=2, default=Decimal('0.00'),
        validators=[MinValueValidator(Decimal('0.00'))],
        verbose_name=_("درجة المقالي الخام"),
    )
    raw_total_score = models.DecimalField(
        max_digits=6, decimal_places=2, default=Decimal('0.00'),
        validators=[MinValueValidator(Decimal('0.00'))],
        verbose_name=_("إجمالي الورقة الخام"),
    )
    raw_max_score = models.DecimalField(
        max_digits=6, decimal_places=2, default=Decimal('100.00'),
        validators=[MinValueValidator(Decimal('1.00'))],
        verbose_name=_("الدرجة العظمى للورقة"),
    )

    # Official Posted Final-Exam Component Grade
    final_grade = models.DecimalField(
        max_digits=6, decimal_places=2, default=Decimal('0.00'),
        validators=[MinValueValidator(Decimal('0.00'))],
        verbose_name=_("الدرجة المرصودة النهائية"),
    )
    component_max_grade = models.DecimalField(
        max_digits=6, decimal_places=2, default=Decimal('100.00'),
        verbose_name=_("الدرجة العظمى للبند"),
    )
    component_fail_grade = models.DecimalField(
        max_digits=6, decimal_places=2, default=Decimal('0.00'),
        verbose_name=_("الدرجة الصغرى للبند"),
    )
    subject_status = models.DecimalField(
        max_digits=3,
        decimal_places=1,
        choices=StudentSubjectStatusChoice.choices,
        default=StudentSubjectStatusChoice.REGULAR,
        db_index=True,
        verbose_name=_("حالة المادة الامتحانية"),
    )
    is_pass = models.BooleanField(default=False, db_index=True, verbose_name=_("ناجح في البند"))
    lifecycle_status = models.CharField(
        max_length=20,
        choices=LifecycleStatus.choices,
        default=LifecycleStatus.POSTED,
        db_index=True,
        verbose_name=_("حالة الاعتماد والترحيل"),
    )
    is_locked = models.BooleanField(default=False, db_index=True, verbose_name=_("مقفل ضد التعديل"))
    posted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='posted_student_grades', verbose_name=_("المسؤول عن الرصد"),
    )
    posted_at = models.DateTimeField(null=True, blank=True, verbose_name=_("تاريخ الرصد"))
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='approved_student_grades', verbose_name=_("معتمد الدرجة"),
    )
    approved_at = models.DateTimeField(null=True, blank=True, verbose_name=_("تاريخ الاعتماد"))
    dispatch_batch = models.ForeignKey(
        'submissions.GradeDispatchBatch',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='student_grades',
        verbose_name=_("دفعة الترحيل للكنترول"),
    )
    integrity_hash = models.CharField(max_length=64, blank=True, verbose_name=_("بصمة السلامة SHA-256"))
    notes = models.TextField(blank=True, verbose_name=_("ملاحظات"))

    class Meta:
        db_table = 'results_student_exam_grade'
        ordering = ['exam_id', 'seat_number', 'id']
        verbose_name = _("درجة طالب رسمية")
        verbose_name_plural = _("دفتر درجات الطلاب الرسمية")
        constraints = [
            models.UniqueConstraint(
                fields=['exam', 'registration'],
                condition=Q(is_deleted=False),
                name='unique_active_student_exam_grade_per_reg',
            ),
        ]
        indexes = [
            models.Index(fields=['exam', 'lifecycle_status']),
            models.Index(fields=['academic_year', 'seat_number']),
            models.Index(fields=['class_subject', 'lifecycle_status']),
        ]

    def compute_integrity_hash(self) -> str:
        raw = (
            f"{self.exam_id}|{self.registration_id}|{self.seat_number}|"
            f"{self.distribution_plan_id}|{self.final_grade}|{self.subject_status}|{self.lifecycle_status}"
        )
        return hashlib.sha256(raw.encode('utf-8')).hexdigest()

    def refresh_pass_and_hash(self):
        norm_status = StudentSubjectStatusChoice.normalize(self.subject_status)
        self.subject_status = norm_status
        is_special = norm_status in StudentSubjectStatusChoice.SPECIAL_CODES
        if is_special:
            self.is_pass = False
        else:
            self.is_pass = Decimal(str(self.final_grade or 0)) >= Decimal(str(self.component_fail_grade or 0))
        self.integrity_hash = self.compute_integrity_hash()

    def save(self, *args, **kwargs):
        self.refresh_pass_and_hash()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Seat {self.seat_number} — {self.final_grade}/{self.component_max_grade} [{self.lifecycle_status}]"
