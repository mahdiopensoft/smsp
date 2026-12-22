from django.db import models
from django.db.models import F, Q
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, MaxValueValidator
from django.utils.translation import gettext_lazy as _
from academic.models.common.BaseSyncModel import BaseSyncModel


class SchoolMarksDistributionPlan(BaseSyncModel):
    fk_marks_system = models.ForeignKey(
        'academic.SchoolMarksSystem',
        on_delete=models.CASCADE,
        related_name='plans',
        verbose_name=_("نظام الدرجات"),
    )
    fk_type_of_grade = models.ForeignKey(
        'academic.SchoolTypeOfGrade',
        on_delete=models.CASCADE,
        related_name='distribution_plans',
        verbose_name=_("نوع الدرجة"),
    )
    grade = models.PositiveIntegerField(
        default=20,
        validators=[MinValueValidator(1), MaxValueValidator(500)],
        verbose_name=_("الدرجة الكبرى للبند"),
    )
    fail_grade = models.PositiveIntegerField(
        default=0,
        validators=[MinValueValidator(0), MaxValueValidator(500)],
        verbose_name=_("الدرجة الصغرى للبند"),
    )
    code = models.CharField(max_length=20, null=True, blank=True, verbose_name=_("الرمز"))
    order = models.CharField(max_length=10, null=True, blank=True, verbose_name=_("الترتيب"))
    control_id = models.BigIntegerField(null=True, blank=True, db_index=True, verbose_name=_("معرف الكنترول"))

    class Meta:
        db_table = 'schools_marks_distribution_plan'
        verbose_name = _("خطة توزيع درجات مدرسية")
        verbose_name_plural = _("خطط توزيع الدرجات المدرسية")
        ordering = ['order', 'id']
        constraints = [
            models.UniqueConstraint(
                fields=['fk_marks_system', 'fk_type_of_grade'],
                condition=Q(is_deleted=False),
                name='unique_school_plan_type_per_system_active',
            ),
            models.UniqueConstraint(
                fields=['fk_marks_system', 'code'],
                condition=Q(is_deleted=False) & Q(code__isnull=False) & ~Q(code=''),
                name='unique_school_plan_code_per_system_active',
            ),
            models.CheckConstraint(
                condition=Q(fail_grade__lte=F('grade')),
                name='check_school_plan_fail_lte_grade',
            ),
        ]

    def clean(self):
        super().clean()
        if isinstance(self.code, str):
            self.code = self.code.strip() or None
        if isinstance(self.order, str):
            self.order = self.order.strip() or None
        if self.fail_grade is not None and self.grade is not None and self.fail_grade > self.grade:
            raise ValidationError({'fail_grade': _("الدرجة الصغرى للبند لا يمكن أن تتجاوز الدرجة الكبرى.")})

    def __str__(self):
        sys_name = self.fk_marks_system.name if self.fk_marks_system_id else ''
        type_name = self.fk_type_of_grade.name_ar if self.fk_type_of_grade_id else ''
        return f"{sys_name} - {type_name} ({self.grade})"
