from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _
from academic.choices.school_choices import (
    InfractionSanctionTypeChoice,
    InfractionStatusChoice,
    InfractionTypeChoice,
)
from academic.models.common.BaseSyncModel import BaseSyncModel
from academic.utils.sync_validators import validate_unique_sync_field


class StudentInfractionRecord(BaseSyncModel):
    """
    المخالفات الامتحانية والعقوبات المقررة للطلاب
    (مقابل control.MinisterialExamInfraction).
    """
    BARRING_SANCTIONS = {
        InfractionSanctionTypeChoice.DEPRIVATION_SUBJECT,
        InfractionSanctionTypeChoice.DEPRIVATION_ROUND,
        InfractionSanctionTypeChoice.TWO_YEARS_BAN,
        InfractionSanctionTypeChoice.CHEATING_SUBJECT,
    }

    enrollment = models.ForeignKey(
        'academic.StudentEnrollment',
        related_name='infractions',
        on_delete=models.CASCADE,
        verbose_name=_("قيد الطالب السنوي"),
    )
    student = models.ForeignKey(
        'academic.Student',
        related_name='infractions',
        on_delete=models.CASCADE,
        verbose_name=_("الطالب"),
    )
    academic_year = models.ForeignKey(
        'academic.AcademicYear',
        related_name='student_infractions',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        verbose_name=_("السنة الدراسية"),
    )
    student_subject = models.ForeignKey(
        'academic.StudentSubjectEnrollment',
        related_name='infractions',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name=_("مادة الطالب الامتحانية"),
    )
    class_subject = models.ForeignKey(
        'academic.SchoolClassSubject',
        related_name='student_infractions',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name=_("مادة مسار الصف"),
    )
    infraction_type = models.PositiveSmallIntegerField(
        choices=InfractionTypeChoice.choices,
        default=InfractionTypeChoice.OTHER,
        db_index=True,
        verbose_name=_("نوع المخالفة"),
    )
    sanction_type = models.PositiveSmallIntegerField(
        choices=InfractionSanctionTypeChoice.choices,
        null=True,
        blank=True,
        db_index=True,
        verbose_name=_("نوع العقوبة"),
    )
    status = models.PositiveSmallIntegerField(
        choices=InfractionStatusChoice.choices,
        default=InfractionStatusChoice.PENDING,
        db_index=True,
        verbose_name=_("حالة المخالفة"),
    )
    is_enforced = models.BooleanField(default=False, db_index=True, verbose_name=_("تم تنفيذ العقوبة"))
    decision_number = models.CharField(max_length=100, null=True, blank=True, verbose_name=_("رقم القرار"))
    decision_date = models.DateField(null=True, blank=True, verbose_name=_("تاريخ القرار"))
    deducted_marks = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name=_("الدرجات المخصومة"),
    )
    description = models.TextField(null=True, blank=True, verbose_name=_("تفاصيل المخالفة"))
    control_id = models.BigIntegerField(null=True, blank=True, db_index=True, verbose_name=_("معرف الكنترول"))

    class Meta:
        db_table = 'schools_student_infraction'
        ordering = ['-id']
        verbose_name = _("مخالفة امتحانية لطالب")
        verbose_name_plural = _("المخالفات الامتحانية للطلاب")
        constraints = [
            models.UniqueConstraint(
                fields=['control_id'],
                condition=Q(is_deleted=False, control_id__isnull=False),
                name='unique_student_infraction_control_id_no_deleted',
            ),
        ]

    @property
    def bars_from_exam(self) -> bool:
        return bool(self.is_enforced and self.sanction_type in self.BARRING_SANCTIONS)

    def save(self, *args, **kwargs):
        if self.student_subject_id:
            if not self.enrollment_id:
                self.enrollment_id = self.student_subject.enrollment_id
            if not self.class_subject_id:
                self.class_subject_id = self.student_subject.class_subject_id
        if self.enrollment_id:
            if not self.student_id:
                self.student_id = self.enrollment.student_id
            if not self.academic_year_id:
                self.academic_year_id = self.enrollment.academic_year_id
        super().save(*args, **kwargs)

    def clean(self):
        super().clean()
        validate_unique_sync_field(self, 'control_id', _("معرف الكنترول مسجل مسبقاً لمخالفة أخرى."))

    def __str__(self):
        return f"{self.student} - {self.get_infraction_type_display()}"
