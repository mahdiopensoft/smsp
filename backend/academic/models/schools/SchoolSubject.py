from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _
from academic.models.common.BaseSyncModel import BaseSyncModel
from academic.utils.sync_validators import validate_unique_sync_field


class SchoolSubject(BaseSyncModel):
    name_ar = models.CharField(max_length=150, verbose_name=_("اسم المادة (عربي)"))
    name_en = models.CharField(max_length=150, null=True, blank=True, verbose_name=_("اسم المادة (إنجليزي)"))
    subject_code = models.CharField(max_length=20, null=True, blank=True, verbose_name=_("كود المادة الوزاري/المدرسي"))
    is_ministerial = models.BooleanField(default=True, db_index=True, verbose_name=_("مادة وزارية"))
    is_detailed = models.BooleanField(default=True, db_index=True, verbose_name=_("تفصيلي (تُفصّل درجاته)"))
    subject_order = models.PositiveIntegerField(
        default=1,
        validators=[MinValueValidator(1), MaxValueValidator(1000)],
        verbose_name=_("ترتيب المادة"),
    )
    note = models.TextField(max_length=250, null=True, blank=True, verbose_name=_("الملاحظة"))
    is_active = models.BooleanField(default=True, verbose_name=_("مفعل"))
    control_id = models.BigIntegerField(
        null=True,
        blank=True,
        db_index=True,
        validators=[MinValueValidator(1)],
        verbose_name=_("معرف الكنترول"),
    )

    class Meta:
        db_table = 'schools_subject'
        verbose_name = _('مادة دراسية مدرسية')
        verbose_name_plural = _('المواد الدراسية للمدارس')
        ordering = ['subject_order', 'id']
        constraints = [
            models.UniqueConstraint(
                fields=['name_ar'],
                condition=models.Q(is_deleted=False),
                name='unique_active_school_subject_name_ar'
            ),
            models.UniqueConstraint(
                fields=['name_en'],
                condition=models.Q(is_deleted=False) & ~models.Q(name_en__isnull=True) & ~models.Q(name_en=''),
                name='unique_active_school_subject_name_en'
            ),
            models.UniqueConstraint(
                fields=['subject_code'],
                condition=models.Q(is_deleted=False) & ~models.Q(subject_code__isnull=True) & ~models.Q(subject_code=''),
                name='unique_active_school_subject_code'
            ),
            models.UniqueConstraint(
                fields=['subject_order'],
                condition=models.Q(is_deleted=False),
                name='unique_active_school_subject_order'
            ),
            models.UniqueConstraint(
                fields=['control_id'],
                condition=models.Q(is_deleted=False, control_id__isnull=False),
                name='unique_school_subject_control_id_no_deleted',
            ),
        ]

    def clean(self):
        super().clean()
        if isinstance(self.name_ar, str):
            self.name_ar = self.name_ar.strip()
        if isinstance(self.subject_code, str):
            self.subject_code = self.subject_code.strip() or None
        if isinstance(self.name_en, str):
            self.name_en = self.name_en.strip() or None
        if isinstance(self.note, str):
            self.note = self.note.strip() or None

        if not self.name_ar:
            raise ValidationError({'name_ar': _("اسم المادة باللغة العربية مطلوب.")})
        if self.note and len(self.note) > 250:
            raise ValidationError({'note': _("الملاحظة يجب ألا تتجاوز 250 حرفاً.")})
        if self.control_id is not None and self.control_id < 1:
            raise ValidationError({'control_id': _("معرف الكنترول يجب أن يكون رقماً موجباً أكبر من الصفر.")})

        validate_unique_sync_field(self, 'control_id', _("معرف الكنترول مسجل مسبقاً لمادة أخرى."))

        qs_ar = SchoolSubject.objects.filter(name_ar__iexact=self.name_ar, is_deleted=False)
        if self.pk:
            qs_ar = qs_ar.exclude(pk=self.pk)
        if qs_ar.exists():
            raise ValidationError({'name_ar': _("اسم المادة باللغة العربية مسجل مسبقاً، يرجى إدخال اسم فريد.")})

        if self.name_en:
            qs_en = SchoolSubject.objects.filter(name_en__iexact=self.name_en, is_deleted=False)
            if self.pk:
                qs_en = qs_en.exclude(pk=self.pk)
            if qs_en.exists():
                raise ValidationError({'name_en': _("اسم المادة باللغة الإنجليزية مسجل مسبقاً، يرجى إدخال اسم فريد.")})

        if self.subject_code:
            qs_code = SchoolSubject.objects.filter(subject_code__iexact=self.subject_code, is_deleted=False)
            if self.pk:
                qs_code = qs_code.exclude(pk=self.pk)
            if qs_code.exists():
                raise ValidationError({'subject_code': _("كود المادة مسجل مسبقاً، يرجى اختيار كود فريد.")})

        if self.subject_order is not None:
            if self.subject_order < 1 or self.subject_order > 1000:
                raise ValidationError({'subject_order': _("ترتيب المادة يجب أن يكون بين 1 و 1000.")})
            qs_order = SchoolSubject.objects.filter(subject_order=self.subject_order, is_deleted=False)
            if self.pk:
                qs_order = qs_order.exclude(pk=self.pk)
            if qs_order.exists():
                raise ValidationError({'subject_order': _("ترتيب المادة مسجل مسبقاً، يرجى اختيار ترتيب آخر.")})

    @property
    def code(self):
        return self.subject_code

    def __str__(self):
        return self.name_ar or self.name_en or str(self.id)

