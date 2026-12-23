from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _
from academic.models.common.BaseSyncModel import BaseSyncModel
from academic.utils.sync_validators import validate_unique_sync_field


class SchoolExamInfraction(BaseSyncModel):
    """
    المخالفات الامتحانية للطلاب (مقابل control.MinisterialExamInfraction).
    """

    class InfractionType(models.IntegerChoices):
        CHEATING = 1, _("غش")
        DISORDER = 2, _("إخلال بالنظام")
        LATE = 3, _("تأخر")
        EARLY_EXIT = 4, _("خروج مبكر")
        PHONE_USE = 5, _("استخدام الهاتف")
        OTHER = 6, _("أخرى")
        IMPERSONATION = 7, _("انتحال شخصية")
        TEAR_OR_ESCAPE_BOOKLET = 8, _("تمزيق أو الهروب بالدفتر")
        ASSAULT_OR_THREAT = 9, _("اعتداء أو تهديد")
        PHOTO_OR_LEAK = 10, _("تصوير أو تسريب الأسئلة")

    class InfractionStatus(models.IntegerChoices):
        PENDING = 1, _("قيد المراجعة")
        APPROVED = 2, _("تمت الموافقة")
        REJECTED = 3, _("مرفوض")

    class SanctionType(models.IntegerChoices):
        BAR_SUBJECT = 1, _("حرمان من مادة الامتحان (0.4)")
        DEDUCT_MARKS = 2, _("خصم درجات من المادة")
        CANCEL_FIRST_ROUND = 3, _("إلغاء امتحان جميع مواد الدور الأول (0.4)")
        WRITTEN_WARNING = 4, _("إنذار كتابي")
        BAR_TWO_YEARS = 5, _("حرمان لعامين دراسيين")
        CHEAT_SUBJECT = 6, _("غش في مادة الامتحان (0.3)")

    student_subject_enrollment = models.ForeignKey(
        'academic.StudentSubjectEnrollment',
        related_name='exam_infractions',
        on_delete=models.CASCADE,
        verbose_name=_("مادة الطالب الامتحانية"),
    )
    student = models.ForeignKey(
        'academic.Student',
        related_name='exam_infractions',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        verbose_name=_("الطالب"),
    )
    academic_year = models.ForeignKey(
        'academic.AcademicYear',
        related_name='exam_infractions',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        verbose_name=_("السنة الدراسية"),
    )
    type = models.PositiveSmallIntegerField(
        choices=InfractionType.choices,
        default=InfractionType.CHEATING,
        db_index=True,
        verbose_name=_("نوع المخالفة"),
    )
    description = models.TextField(null=True, blank=True, verbose_name=_("وصف المخالفة"))
    status = models.PositiveSmallIntegerField(
        choices=InfractionStatus.choices,
        default=InfractionStatus.PENDING,
        db_index=True,
        verbose_name=_("حالة المخالفة"),
    )
    decision_number = models.CharField(max_length=100, null=True, blank=True, verbose_name=_("رقم القرار"))
    decision_date = models.DateField(null=True, blank=True, verbose_name=_("تاريخ القرار"))
    sanction_type = models.PositiveSmallIntegerField(
        choices=SanctionType.choices,
        null=True,
        blank=True,
        verbose_name=_("العقوبة المقررة"),
    )
    deducted_marks = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name=_("الدرجات المخصومة"),
    )
    is_enforced = models.BooleanField(default=False, db_index=True, verbose_name=_("تم التنفيذ"))
    enforced_at = models.DateTimeField(null=True, blank=True, verbose_name=_("تاريخ التنفيذ"))
    control_id = models.BigIntegerField(null=True, blank=True, db_index=True, verbose_name=_("معرف الكنترول"))

    class Meta:
        db_table = 'exams_school_exam_infraction'
        ordering = ['-decision_date', '-id']
        verbose_name = _("مخالفة امتحانية")
        verbose_name_plural = _("المخالفات الامتحانية")
        constraints = [
            models.UniqueConstraint(
                fields=['control_id'],
                condition=Q(is_deleted=False, control_id__isnull=False),
                name='unique_school_exam_infraction_control_id_no_deleted',
            ),
        ]

    def save(self, *args, **kwargs):
        if self.student_subject_enrollment_id:
            if not self.student_id:
                self.student_id = self.student_subject_enrollment.student_id
            if not self.academic_year_id:
                self.academic_year_id = self.student_subject_enrollment.academic_year_id
        super().save(*args, **kwargs)

    def clean(self):
        super().clean()
        validate_unique_sync_field(self, 'control_id', _("معرف الكنترول مسجل مسبقاً لمخالفة أخرى."))

    def __str__(self):
        return f"{self.student} - {self.get_type_display()}"
