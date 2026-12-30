from django.db import models
from django.db.models import F, Q
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.utils.translation import gettext_lazy as _
from academic.choices.school_choices import ExamPeriodChoice
from academic.models.common.BaseSyncModel import BaseSyncModel
from academic.utils.sync_validators import validate_unique_sync_field


def _time_to_minutes(t) -> int:
    return int(t.hour) * 60 + int(t.minute)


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
    control_id = models.BigIntegerField(
        null=True,
        blank=True,
        db_index=True,
        validators=[MinValueValidator(1)],
        verbose_name=_("معرف الكنترول"),
    )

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
            models.CheckConstraint(
                condition=Q(start_at__lt=F('end_at')),
                name='check_school_exam_period_start_lt_end',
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
        if self.control_id is not None and self.control_id < 1:
            raise ValidationError({'control_id': _("معرف الكنترول يجب أن يكون رقماً موجباً أكبر من الصفر.")})
        validate_unique_sync_field(self, 'control_id', _("معرف الكنترول مسجل مسبقاً لفترة امتحانية أخرى."))

        if self.start_at and self.end_at:
            if self.start_at >= self.end_at:
                raise ValidationError({'end_at': _("يجب أن يكون وقت النهاية بعد وقت البداية.")})
            duration_min = _time_to_minutes(self.end_at) - _time_to_minutes(self.start_at)
            if duration_min < 15:
                raise ValidationError({'end_at': _("مدة الفترة الامتحانية يجب أن لا تقل عن 15 دقيقة.")})

            base_qs = SchoolExamPeriod.objects.filter(is_deleted=False, academic_year_id=self.academic_year_id)
            if self.pk:
                base_qs = base_qs.exclude(pk=self.pk)

            overlap = base_qs.filter(start_at__lt=self.end_at, end_at__gt=self.start_at).first()
            if overlap:
                raise ValidationError({
                    'start_at': _("يوجد تداخل زمني مع فترة امتحانية أخرى (%s: %s - %s).") % (
                        overlap.period_display,
                        overlap.start_at.strftime('%H:%M'),
                        overlap.end_at.strftime('%H:%M'),
                    )
                })
            if self.period:
                earlier_after = base_qs.filter(period__lt=self.period, end_at__gt=self.start_at).first()
                if earlier_after:
                    raise ValidationError({
                        'start_at': _("وقت بداية هذه الفترة يجب أن يكون بعد أو عند انتهاء الفترة السابقة (%s: %s).") % (
                            earlier_after.period_display,
                            earlier_after.end_at.strftime('%H:%M'),
                        )
                    })
                later_before = base_qs.filter(period__gt=self.period, start_at__lt=self.end_at).first()
                if later_before:
                    raise ValidationError({
                        'end_at': _("وقت نهاية هذه الفترة يجب أن يكون قبل أو عند بداية الفترة اللاحقة (%s: %s).") % (
                            later_before.period_display,
                            later_before.start_at.strftime('%H:%M'),
                        )
                    })

    def __str__(self):
        base = self.get_period_display() or str(self.period or '')
        if self.academic_year_id:
            return f"{base} ({self.academic_year})"
        return base
