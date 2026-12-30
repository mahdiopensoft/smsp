from django.db import models
from django.db.models import Q
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.utils.translation import gettext_lazy as _
from academic.models.common.BaseSyncModel import BaseSyncModel
from academic.choices.school_choices import GradeCategoryChoice
from academic.utils.sync_validators import validate_unique_sync_field
from academic.validators import validate_django_numeric_order


class SchoolTypeOfGrade(BaseSyncModel):
    name_ar = models.CharField(max_length=100, verbose_name=_("اسم البند (عربي)"))
    name_en = models.CharField(max_length=100, null=True, blank=True, verbose_name=_("اسم البند (إنجليزي)"))
    code = models.CharField(max_length=20, null=True, blank=True, verbose_name=_("رمز البند"))
    order = models.CharField(
        max_length=10,
        null=True,
        blank=True,
        validators=[validate_django_numeric_order],
        verbose_name=_("ترتيب البند"),
    )
    description = models.TextField(max_length=250, null=True, blank=True, verbose_name=_("الوصف"))
    category = models.PositiveSmallIntegerField(
        choices=GradeCategoryChoice.choices,
        default=GradeCategoryChoice.FINAL_EXAM,
        verbose_name=_("تصنيف البند"),
    )
    is_active = models.BooleanField(default=True, db_index=True, verbose_name=_("نشط"))
    control_id = models.BigIntegerField(
        null=True,
        blank=True,
        db_index=True,
        validators=[MinValueValidator(1)],
        verbose_name=_("معرف الكنترول"),
    )

    class Meta:
        db_table = 'schools_type_of_grade'
        verbose_name = _("نوع الدرجة المدرسي")
        verbose_name_plural = _("أنواع الدرجات المدرسية")
        ordering = ['order', 'id']
        constraints = [
            models.UniqueConstraint(
                fields=['name_ar'],
                condition=Q(is_deleted=False),
                name='unique_school_type_of_grade_name_ar_active',
            ),
            models.UniqueConstraint(
                fields=['name_en'],
                condition=Q(is_deleted=False) & Q(name_en__isnull=False) & ~Q(name_en=''),
                name='unique_school_type_of_grade_name_en_active',
            ),
            models.UniqueConstraint(
                fields=['code'],
                condition=Q(is_deleted=False) & Q(code__isnull=False) & ~Q(code=''),
                name='unique_school_type_of_grade_code_active',
            ),
            models.UniqueConstraint(
                fields=['control_id'],
                condition=Q(is_deleted=False, control_id__isnull=False),
                name='unique_school_type_of_grade_control_id_active',
            ),
        ]

    def clean(self):
        super().clean()
        if isinstance(self.name_ar, str):
            self.name_ar = self.name_ar.strip()
        if isinstance(self.name_en, str):
            self.name_en = self.name_en.strip() or None
        if isinstance(self.code, str):
            self.code = self.code.strip() or None
        if isinstance(self.order, str):
            self.order = self.order.strip() or None
        if isinstance(self.description, str):
            self.description = self.description.strip() or None

        if not self.name_ar:
            raise ValidationError({'name_ar': _("اسم نوع الدرجة بالعربي مطلوب.")})
        if self.order is not None:
            validate_django_numeric_order(self.order)
        if self.description and len(self.description) > 250:
            raise ValidationError({'description': _("الوصف يجب ألا يتجاوز 250 حرفاً.")})
        if self.control_id is not None and self.control_id < 1:
            raise ValidationError({'control_id': _("معرف الكنترول يجب أن يكون رقماً موجباً أكبر من الصفر.")})

        qs_ar = SchoolTypeOfGrade.objects.filter(name_ar__iexact=self.name_ar, is_deleted=False)
        if self.pk:
            qs_ar = qs_ar.exclude(pk=self.pk)
        if qs_ar.exists():
            raise ValidationError({'name_ar': _("اسم نوع الدرجة مسجل مسبقاً.")})

        if self.name_en:
            qs_en = SchoolTypeOfGrade.objects.filter(name_en__iexact=self.name_en, is_deleted=False)
            if self.pk:
                qs_en = qs_en.exclude(pk=self.pk)
            if qs_en.exists():
                raise ValidationError({'name_en': _("الاسم الإنجليزي مسجل مسبقاً لنوع درجة آخر.")})

        if self.code:
            qs_code = SchoolTypeOfGrade.objects.filter(code__iexact=self.code, is_deleted=False)
            if self.pk:
                qs_code = qs_code.exclude(pk=self.pk)
            if qs_code.exists():
                raise ValidationError({'code': _("رمز البند مسجل مسبقاً لنوع درجة آخر.")})

        validate_unique_sync_field(self, 'control_id', _("معرف الكنترول مسجل مسبقاً لنوع درجة آخر."))

    def __str__(self):
        return self.name_ar
