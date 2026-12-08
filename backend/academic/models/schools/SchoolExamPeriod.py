from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _
from academic.models.common.BaseSyncModel import BaseSyncModel
from academic.utils.sync_validators import validate_unique_sync_field


class SchoolExamPeriod(BaseSyncModel):
    """
    الفترة الامتحانية المدرسية (مقابل control.MinisterialExamsPeriod).
    تدعم الفترات العامة (academic_year=None) والفترات المرتبطة بسنة دراسية محددة.
    """
    academic_year = models.ForeignKey(
        'academic.AcademicYear',
        related_name='school_exam_periods',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        verbose_name=_("السنة الدراسية"),
    )
    code = models.CharField(
        max_length=50,
        null=True,
        blank=True,
        db_index=True,
        verbose_name=_("كود / رقم الفترة"),
        help_text=_("رقم الفترة في نظام الكنترول (1..8 حسب PeriodChoice)"),
    )
    name_ar = models.CharField(max_length=255, verbose_name=_("الاسم (عربي)"), null=True, blank=True)
    name_en = models.CharField(max_length=255, verbose_name=_("الاسم (إنجليزي)"), null=True, blank=True)
    start_at = models.TimeField(null=True, blank=True, verbose_name=_("وقت البداية"))
    end_at = models.TimeField(null=True, blank=True, verbose_name=_("وقت النهاية"))
    order = models.IntegerField(default=1, verbose_name=_("الترتيب"))
    is_active = models.BooleanField(default=True, verbose_name=_("مفعل"))
    control_id = models.BigIntegerField(null=True, blank=True, db_index=True, verbose_name=_("معرف الكنترول"))

    class Meta:
        db_table = 'schools_examperiod'
        ordering = ['order', 'id']
        verbose_name = _('فترة امتحانية مدرسية')
        verbose_name_plural = _('الفترات الامتحانية المدرسية')
        constraints = [
            models.UniqueConstraint(
                fields=['control_id'],
                condition=Q(is_deleted=False, control_id__isnull=False),
                name='unique_school_exam_period_control_id_no_deleted',
            ),
            models.UniqueConstraint(
                fields=['academic_year', 'code'],
                condition=Q(is_deleted=False, academic_year__isnull=False, code__isnull=False) & ~Q(code=''),
                name='unique_school_exam_period_year_code_no_deleted',
            ),
            models.UniqueConstraint(
                fields=['code'],
                condition=Q(is_deleted=False, academic_year__isnull=True, code__isnull=False) & ~Q(code=''),
                name='unique_school_exam_period_global_code_no_deleted',
            ),
        ]

    @property
    def period(self):
        if self.code and str(self.code).strip().isdigit():
            return int(str(self.code).strip())
        return self.order

    def clean(self):
        super().clean()
        validate_unique_sync_field(self, 'control_id', _("معرف الكنترول مسجل مسبقاً لفترة امتحانية أخرى."))

    def __str__(self):
        base = f"{self.name_ar or self.name_en or self.code or ''}"
        if self.academic_year_id:
            return f"{base} ({self.academic_year})"
        return base
