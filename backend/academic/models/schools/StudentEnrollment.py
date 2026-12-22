from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _
from academic.models.common.BaseSyncModel import BaseSyncModel
from academic.utils.student_center_sync import sync_student_current_context
from academic.utils.sync_validators import validate_unique_sync_field


class StudentEnrollment(BaseSyncModel):
    """القيد السنوي للطالب في مدرسة وصف معين (مقابل school.StudentClass في الكنترول)."""

    class StudyMode(models.IntegerChoices):
        CONTINUOUS = 1, _("مستمر")
        WITHDRAWN = 2, _("منسحب")
        GRADUATED = 3, _("متخرج")

    class EligibilityStatus(models.IntegerChoices):
        PENDING = 1, _("قيد الانتظار")
        PASS = 2, _("ناجح (دور أول)")
        RETAKE_ELIGIBLE = 3, _("مكمل (دور ثاني)")
        FULL_FAIL = 4, _("راسب (يعيد السنة)")
        REPEATER = 5, _("باقٍ للإعادة")
        PASS_RETAKE = 6, _("ناجح (دور ثانٍ / تكميلي)")

    class ProgressStatus(models.IntegerChoices):
        REGULAR = 1, _("منتظم")
        COMPLETION = 2, _("إكمال")

    student = models.ForeignKey(
        'academic.Student',
        related_name='enrollments',
        on_delete=models.CASCADE,
        verbose_name=_("الطالب"),
    )
    organization = models.ForeignKey(
        'common.Organization',
        related_name='student_enrollments',
        on_delete=models.CASCADE,
        verbose_name=_("المدرسة"),
    )
    class_track = models.ForeignKey(
        'academic.SchoolClassTrack',
        related_name='student_enrollments',
        on_delete=models.CASCADE,
        verbose_name=_("الصف والمسار"),
    )
    academic_year = models.ForeignKey(
        'academic.AcademicYear',
        related_name='student_enrollments',
        on_delete=models.CASCADE,
        verbose_name=_("السنة الدراسية"),
    )
    section = models.ForeignKey(
        'academic.SchoolSection',
        related_name='student_enrollments',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name=_("الشعبة / القسم"),
    )
    estimate = models.ForeignKey(
        'academic.Estimate',
        related_name='student_enrollments',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name=_("التقدير العام"),
    )
    status = models.BooleanField(default=True, verbose_name=_("الحالة"))
    is_approved = models.BooleanField(default=True, db_index=True, verbose_name=_("معتمد لدخول الامتحان"))
    study_mode = models.PositiveSmallIntegerField(
        choices=StudyMode.choices,
        default=StudyMode.CONTINUOUS,
        verbose_name=_("وضع الدراسة"),
    )
    eligibility_status = models.PositiveSmallIntegerField(
        choices=EligibilityStatus.choices,
        default=EligibilityStatus.PENDING,
        verbose_name=_("حالة الأهلية للعام"),
    )
    progress_status = models.PositiveSmallIntegerField(
        choices=ProgressStatus.choices,
        default=ProgressStatus.REGULAR,
        verbose_name=_("حالة التقدم"),
    )
    withdrawal_date = models.DateField(null=True, blank=True, verbose_name=_("تاريخ الانسحاب"))
    withdrawal_reason = models.TextField(null=True, blank=True, verbose_name=_("سبب الانسحاب"))
    control_id = models.BigIntegerField(null=True, blank=True, db_index=True, verbose_name=_("معرف قيد الكنترول"))

    class Meta:
        db_table = 'schools_student_enrollment'
        ordering = ['-academic_year', 'student']
        verbose_name = _("قيد طالب سنوي")
        verbose_name_plural = _("قيود الطلاب السنوية")
        constraints = [
            models.UniqueConstraint(
                fields=['student', 'academic_year'],
                condition=Q(is_deleted=False),
                name='unique_student_enrollment_year_no_deleted',
            ),
            models.UniqueConstraint(
                fields=['control_id'],
                condition=Q(is_deleted=False, control_id__isnull=False),
                name='unique_student_enrollment_control_id_no_deleted',
            ),
        ]

    def clean(self):
        super().clean()
        validate_unique_sync_field(self, 'control_id', _("معرف قيد الكنترول مسجل مسبقاً لقيد آخر."))

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if not self.is_deleted and self.student_id:
            sync_student_current_context(self.student_id)

    def __str__(self):
        return f"{self.student} - {self.class_track} ({self.academic_year})"
