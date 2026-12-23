from decimal import Decimal
from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _
from academic.choices.school_choices import StudentSubjectStatusChoice
from academic.models.common.BaseSyncModel import BaseSyncModel


class StudentSubjectEnrollment(BaseSyncModel):
    """
    ربط الطالب بمواد مسار الصف وحالته الامتحانية (الدور الأول والدور الثاني/المكملين)
    (مقابل control.MinisterialStudentSubject و control.RetakeStudentSubject).
    """

    class SourceModel(models.TextChoices):
        STUDENT_SUBJECT = 'student_subject', _("مواد الطالب (الدور الأول)")
        RETAKE_STUDENT_SUBJECT = 'retake_student_subject', _("مواد المكملين (الدور الثاني)")

    enrollment = models.ForeignKey(
        'academic.StudentEnrollment',
        related_name='subject_enrollments',
        on_delete=models.CASCADE,
        verbose_name=_("قيد الطالب السنوي"),
    )
    student = models.ForeignKey(
        'academic.Student',
        related_name='subject_enrollments',
        on_delete=models.CASCADE,
        verbose_name=_("الطالب"),
    )
    class_subject = models.ForeignKey(
        'academic.SchoolClassSubject',
        related_name='student_subject_enrollments',
        on_delete=models.PROTECT,
        verbose_name=_("مادة مسار الصف"),
    )
    academic_year = models.ForeignKey(
        'academic.AcademicYear',
        related_name='student_subject_enrollments',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        verbose_name=_("السنة الدراسية"),
    )
    estimate = models.ForeignKey(
        'academic.Estimate',
        related_name='student_subject_enrollments',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name=_("تقدير المادة"),
    )
    status = models.DecimalField(
        max_digits=3,
        decimal_places=1,
        choices=StudentSubjectStatusChoice.choices,
        default=StudentSubjectStatusChoice.REGULAR,
        db_index=True,
        verbose_name=_("حالة المادة الامتحانية"),
    )
    is_retake = models.BooleanField(default=False, db_index=True, verbose_name=_("مادة دور ثاني / استكمال"))
    is_pass = models.BooleanField(null=True, blank=True, verbose_name=_("ناجح في المادة"))
    notes = models.TextField(null=True, blank=True, verbose_name=_("ملاحظات"))
    control_source_model = models.CharField(
        max_length=32,
        choices=SourceModel.choices,
        default=SourceModel.STUDENT_SUBJECT,
        verbose_name=_("مصدر السجل في الكنترول"),
    )
    control_id = models.BigIntegerField(null=True, blank=True, db_index=True, verbose_name=_("معرف الكنترول"))

    class Meta:
        db_table = 'schools_student_subject_enrollment'
        ordering = ['enrollment_id', 'class_subject_id', 'is_retake']
        verbose_name = _("مادة طالب امتحانية")
        verbose_name_plural = _("مواد الطلاب الامتحانية")
        constraints = [
            models.UniqueConstraint(
                fields=['control_source_model', 'control_id'],
                condition=Q(is_deleted=False, control_id__isnull=False),
                name='unique_student_subject_control_source_no_deleted',
            ),
            models.UniqueConstraint(
                fields=['enrollment', 'class_subject', 'is_retake'],
                condition=Q(is_deleted=False),
                name='unique_student_subject_enrollment_no_deleted',
            ),
        ]

    @property
    def is_exam_barred(self) -> bool:
        try:
            normalized = Decimal(str(self.status)).quantize(Decimal('0.1'))
            return normalized in StudentSubjectStatusChoice.BARRED_CODES
        except Exception:
            return False

    def save(self, *args, **kwargs):
        if self.enrollment_id:
            if not self.student_id:
                self.student_id = self.enrollment.student_id
            if not self.academic_year_id:
                self.academic_year_id = self.enrollment.academic_year_id
        self.status = StudentSubjectStatusChoice.normalize(self.status)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.student} - {self.class_subject} ({self.status})"
