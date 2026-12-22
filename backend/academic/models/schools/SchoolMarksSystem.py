from django.db import models
from django.db.models import F, Q
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, MaxValueValidator
from django.utils.translation import gettext_lazy as _
from academic.models.common.BaseSyncModel import BaseSyncModel
from academic.utils.sync_validators import validate_unique_sync_field


class SchoolMarksSystem(BaseSyncModel):
    name = models.CharField(max_length=250, verbose_name=_("اسم نظام الدرجات"))
    num_number = models.PositiveSmallIntegerField(
        default=1,
        validators=[MinValueValidator(1), MaxValueValidator(20)],
        verbose_name=_("عدد بنود التوزيع"),
        help_text=_("عدد بنود الدرجات المسموح بتوزيعها داخل هذا النظام."),
    )
    max_grade = models.PositiveIntegerField(
        default=100,
        validators=[MinValueValidator(1), MaxValueValidator(500)],
        verbose_name=_("النهاية العظمى للمادة"),
    )
    min_grade = models.PositiveIntegerField(
        default=49,
        validators=[MinValueValidator(0), MaxValueValidator(500)],
        verbose_name=_("النهاية الصغرى للمادة"),
    )
    requires_double_entry = models.BooleanField(
        default=True,
        verbose_name=_("يتطلب إدخال مزدوج"),
        help_text=_("تحديد ما إذا كانت المواد المرتبطة بهذا النظام تتطلب إدخال درجات مزدوج ومطابقة."),
    )
    is_active = models.BooleanField(default=True, db_index=True, verbose_name=_("نشط"))
    control_id = models.BigIntegerField(null=True, blank=True, db_index=True, verbose_name=_("معرف الكنترول"))

    class Meta:
        db_table = 'schools_marks_system'
        verbose_name = _("نظام توزيع الدرجات المدرسي")
        verbose_name_plural = _("أنظمة توزيع الدرجات المدرسية")
        ordering = ['name', 'id']
        constraints = [
            models.UniqueConstraint(
                fields=['name'],
                condition=Q(is_deleted=False),
                name='unique_school_marks_system_name_active',
            ),
            models.UniqueConstraint(
                fields=['control_id'],
                condition=Q(is_deleted=False, control_id__isnull=False),
                name='unique_school_marks_system_control_id_active',
            ),
            models.CheckConstraint(
                condition=Q(min_grade__lt=F('max_grade')),
                name='check_school_marks_sys_min_lt_max',
            ),
        ]

    def clean(self):
        super().clean()
        if isinstance(self.name, str):
            self.name = self.name.strip()
        if self.min_grade is not None and self.max_grade is not None and self.min_grade >= self.max_grade:
            raise ValidationError({'min_grade': _("النهاية الصغرى يجب أن تكون أقل من النهاية العظمى.")})
        validate_unique_sync_field(self, 'control_id', _("معرف الكنترول مسجل مسبقاً لنظام درجات آخر."))

    @property
    def name_ar(self):
        return self.name

    @property
    def display_name(self):
        return f"{self.name} ({self.min_grade}/{self.max_grade})"

    def delete(self, *args, **kwargs):
        if not self.class_subjects.filter(is_deleted=False).exists():
            self.plans.filter(is_deleted=False).update(is_deleted=True)
        return super().delete(*args, **kwargs)

    def __str__(self):
        return self.name
