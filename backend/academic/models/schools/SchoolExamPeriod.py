from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _
from academic.choices.school_choices import ExamPeriodChoice
from academic.models.common.BaseSyncModel import BaseSyncModel
from academic.utils.sync_validators import validate_unique_sync_field


class SchoolExamPeriod(BaseSyncModel):
    """
    الفترة الامتحانية المدرسية (مطابقة 1:1 مع control.MinisterialExamsPeriod).
    الحقول التشغيلية الثلاثة: الفترة (1..8)، وقت البداية، وقت النهاية، ضمن السنة الدراسية.
    """
    academic_year = models.ForeignKey(
        'academic.AcademicYear',
        related_name='school_exam_periods',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        verbose_name=_("السنة الدراسية"),
    )
    period = models.PositiveSmallIntegerField(
        choices=ExamPeriodChoice.choices,
        verbose_name=_("الفترة"),
    )
    start_at = models.TimeField(verbose_name=_("وقت البداية"))
    end_at = models.TimeField(verbose_name=_("وقت النهاية"))
    control_id = models.BigIntegerField(null=True, blank=True, db_index=True, verbose_name=_("معرف الكنترول"))

    class Meta:
        db_table = 'schools_examperiod'
        ordering = ['period', 'id']
        verbose_name = _('فترة امتحانية مدرسية')
        verbose_name_plural = _('الفترات الامتحانية المدرسية')
        constraints = [
            models.UniqueConstraint(
                fields=['control_id'],
                condition=Q(is_deleted=False, control_id__isnull=False),
                name='unique_school_exam_period_control_id_no_deleted',
            ),
            models.UniqueConstraint(
                fields=['academic_year', 'period'],
                condition=Q(is_deleted=False, academic_year__isnull=False),
                name='unique_school_exam_period_year_period_no_deleted',
            ),
            models.UniqueConstraint(
                fields=['period'],
                condition=Q(is_deleted=False, academic_year__isnull=True),
                name='unique_school_exam_period_global_period_no_deleted',
            ),
        ]

    @property
    def period_display(self):
        return self.get_period_display()

    @property
    def name_ar(self):
        return self.get_period_display()

    def clean(self):
        super().clean()
        validate_unique_sync_field(self, 'control_id', _("معرف الكنترول مسجل مسبقاً لفترة امتحانية أخرى."))

    def __str__(self):
        base = self.get_period_display() or str(self.period or '')
        if self.academic_year_id:
            return f"{base} ({self.academic_year})"
        return base
