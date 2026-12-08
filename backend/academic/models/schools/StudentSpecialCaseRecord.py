from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _
from academic.models.common.BaseSyncModel import BaseSyncModel
from academic.utils.sync_validators import validate_unique_sync_field


class StudentSpecialCaseRecord(BaseSyncModel):
    """
    سجلات الحالات الخاصة للطلاب (مقابل control.StudentSpecialCase).
    """
    enrollment = models.ForeignKey(
        'academic.StudentEnrollment',
        related_name='special_cases',
        on_delete=models.CASCADE,
        verbose_name=_("قيد الطالب السنوي"),
    )
    student = models.ForeignKey(
        'academic.Student',
        related_name='special_cases',
        on_delete=models.CASCADE,
        verbose_name=_("الطالب"),
    )
    academic_year = models.ForeignKey(
        'academic.AcademicYear',
        related_name='student_special_cases',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        verbose_name=_("السنة الدراسية"),
    )
    class_subject = models.ForeignKey(
        'academic.SchoolClassSubject',
        related_name='student_special_cases',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name=_("مادة محددة (اختياري)"),
    )
    case_type = models.ForeignKey(
        'academic.SpecialCaseType',
        related_name='student_cases',
        on_delete=models.PROTECT,
        verbose_name=_("نوع الحالة الخاصة"),
    )
    case_date = models.DateField(null=True, blank=True, verbose_name=_("تاريخ الحالة"))
    approved_by = models.CharField(max_length=150, null=True, blank=True, verbose_name=_("معتمد من"))
    action_status = models.DecimalField(
        max_digits=3,
        decimal_places=1,
        null=True,
        blank=True,
        verbose_name=_("الأثر على الحالة الامتحانية"),
    )
    notes = models.TextField(null=True, blank=True, verbose_name=_("ملاحظات"))
    control_id = models.BigIntegerField(null=True, blank=True, db_index=True, verbose_name=_("معرف الكنترول"))

    class Meta:
        db_table = 'schools_student_special_case'
        ordering = ['-case_date', '-id']
        verbose_name = _("حالة خاصة لطالب")
        verbose_name_plural = _("الحالات الخاصة للطلاب")
        constraints = [
            models.UniqueConstraint(
                fields=['control_id'],
                condition=Q(is_deleted=False, control_id__isnull=False),
                name='unique_student_special_case_control_id_no_deleted',
            ),
            models.UniqueConstraint(
                fields=['enrollment', 'case_type', 'class_subject'],
                condition=Q(is_deleted=False, class_subject__isnull=False),
                name='unique_student_special_case_subject_no_deleted',
            ),
            models.UniqueConstraint(
                fields=['enrollment', 'case_type'],
                condition=Q(is_deleted=False, class_subject__isnull=True),
                name='unique_student_special_case_global_no_deleted',
            ),
        ]

    def save(self, *args, **kwargs):
        if self.enrollment_id:
            if not self.student_id:
                self.student_id = self.enrollment.student_id
            if not self.academic_year_id:
                self.academic_year_id = self.enrollment.academic_year_id
        super().save(*args, **kwargs)

    def clean(self):
        super().clean()
        validate_unique_sync_field(self, 'control_id', _("معرف الكنترول مسجل مسبقاً لحالة خاصة أخرى."))

    def __str__(self):
        return f"{self.student} - {self.case_type}"
