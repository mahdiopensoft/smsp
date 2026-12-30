from django.db import models
from django.utils.translation import gettext_lazy as _
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, MaxValueValidator
from academic.choices.school_choices import ClassPhaseChoice, ClassTypeChoice
from academic.models.common.BaseSyncModel import BaseSyncModel
from academic.utils.sync_validators import validate_unique_sync_field


class SchoolLevel(BaseSyncModel):
    code = models.CharField(max_length=20, null=True, blank=True, db_index=True, verbose_name=_("رمز الصف"))
    name_ar = models.CharField(max_length=255, verbose_name=_("الاسم (عربي)"), null=True, blank=True)
    name_en = models.CharField(max_length=255, verbose_name=_("الاسم (إنجليزي)"), null=True, blank=True)
    stage = models.PositiveSmallIntegerField(
        choices=ClassPhaseChoice.choices,
        default=ClassPhaseChoice.PRIMARY,
        db_index=True,
        verbose_name=_("المرحلة الدراسية"),
    )
    level_type = models.PositiveSmallIntegerField(
        choices=ClassTypeChoice.choices,
        default=ClassTypeChoice.REGULAR,
        db_index=True,
        verbose_name=_("نوع الصف"),
    )
    ministerial = models.BooleanField(default=False, db_index=True, verbose_name=_("صف وزاري"))
    order = models.IntegerField(
        default=1,
        validators=[MinValueValidator(1), MaxValueValidator(1000)],
        verbose_name=_("الترتيب"),
    )
    note = models.TextField(max_length=250, null=True, blank=True, verbose_name=_("ملاحظات"))
    is_active = models.BooleanField(default=True, verbose_name=_("مفعل"))
    control_id = models.BigIntegerField(
        null=True,
        blank=True,
        db_index=True,
        validators=[MinValueValidator(1)],
        verbose_name=_("معرف الكنترول"),
    )

    class Meta:
        db_table = 'schools_level'
        ordering = ['order', 'id']
        verbose_name = _('مستوى / صف دراسي مدرسي')
        verbose_name_plural = _('المستويات / الصفوف الدراسية المدرسية')
        constraints = [
            models.UniqueConstraint(
                fields=['code'],
                condition=models.Q(is_deleted=False) & ~models.Q(code__isnull=True) & ~models.Q(code=''),
                name='unique_active_school_level_code',
            ),
            models.UniqueConstraint(
                fields=['name_ar'],
                condition=models.Q(is_deleted=False),
                name='unique_active_school_level_name_ar'
            ),
            models.UniqueConstraint(
                fields=['name_en'],
                condition=models.Q(is_deleted=False) & ~models.Q(name_en__isnull=True) & ~models.Q(name_en=''),
                name='unique_active_school_level_name_en'
            ),
            models.UniqueConstraint(
                fields=['order'],
                condition=models.Q(is_deleted=False),
                name='unique_active_school_level_order'
            ),
            models.UniqueConstraint(
                fields=['control_id'],
                condition=models.Q(is_deleted=False, control_id__isnull=False),
                name='unique_school_level_control_id_no_deleted',
            ),
        ]

    def clean(self):
        super().clean()
        if isinstance(self.code, str):
            self.code = self.code.strip() or None
        if isinstance(self.name_ar, str):
            self.name_ar = self.name_ar.strip()
        if isinstance(self.name_en, str):
            self.name_en = self.name_en.strip() or None
        if isinstance(self.note, str):
            self.note = self.note.strip() or None

        if not self.name_ar:
            raise ValidationError({'name_ar': _("اسم الصف الدراسي باللغة العربية مطلوب.")})
        if self.note and len(self.note) > 250:
            raise ValidationError({'note': _("الملاحظات يجب ألا تتجاوز 250 حرفاً.")})
        if self.control_id is not None and self.control_id < 1:
            raise ValidationError({'control_id': _("معرف الكنترول يجب أن يكون رقماً موجباً أكبر من الصفر.")})

        validate_unique_sync_field(self, 'control_id', _("معرف الكنترول مسجل مسبقاً لصف آخر."))

        if self.code:
            qs_code = SchoolLevel.objects.filter(code__iexact=self.code, is_deleted=False)
            if self.pk:
                qs_code = qs_code.exclude(pk=self.pk)
            if qs_code.exists():
                raise ValidationError({'code': _("رمز الصف الدراسي مسجل مسبقاً، يرجى إدخال رمز فريد.")})

        qs_ar = SchoolLevel.objects.filter(name_ar__iexact=self.name_ar, is_deleted=False)
        if self.pk:
            qs_ar = qs_ar.exclude(pk=self.pk)
        if qs_ar.exists():
            raise ValidationError({'name_ar': _("اسم الصف الدراسي باللغة العربية مسجل مسبقاً، يرجى إدخال اسم فريد.")})

        if self.name_en:
            qs_en = SchoolLevel.objects.filter(name_en__iexact=self.name_en, is_deleted=False)
            if self.pk:
                qs_en = qs_en.exclude(pk=self.pk)
            if qs_en.exists():
                raise ValidationError({'name_en': _("اسم الصف الدراسي باللغة الإنجليزية مسجل مسبقاً، يرجى إدخال اسم فريد.")})

        if self.order is not None:
            if self.order < 1 or self.order > 1000:
                raise ValidationError({'order': _("ترتيب الصف يجب أن يكون بين 1 و 1000.")})
            qs_order = SchoolLevel.objects.filter(order=self.order, is_deleted=False)
            if self.pk:
                qs_order = qs_order.exclude(pk=self.pk)
            if qs_order.exists():
                raise ValidationError({'order': _("رقم الترتيب مسجل لصف دراسي آخر مسبقاً، يرجى اختيار رقم ترتيب فريد.")})

    @property
    def phase(self):
        return self.stage

    @property
    def stage_name(self):
        return self.get_stage_display() if self.stage else None

    @property
    def class_order(self):
        return self.order

    @property
    def type(self):
        return self.level_type

    @property
    def level_type_name(self):
        return self.get_level_type_display() if self.level_type else None

    def __str__(self):
        return self.name_ar or self.name_en or str(self.id)

