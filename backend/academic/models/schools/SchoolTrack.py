from django.db import models
from django.utils.translation import gettext_lazy as _
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from academic.models.common.BaseSyncModel import BaseSyncModel
from academic.utils.sync_validators import validate_unique_sync_field

class SchoolTrack(BaseSyncModel):
    name_ar = models.CharField(max_length=100, verbose_name=_("الاسم بالعربية"))
    name_en = models.CharField(max_length=100, null=True, blank=True, verbose_name=_("الاسم بالإنجليزية"))
    code = models.CharField(max_length=20, verbose_name=_("الكود"))
    is_active = models.BooleanField(default=True, db_index=True, verbose_name=_("نشط"))
    note = models.TextField(max_length=250, null=True, blank=True, verbose_name=_("الملاحظة"))
    control_id = models.BigIntegerField(
        null=True,
        blank=True,
        db_index=True,
        validators=[MinValueValidator(1)],
        verbose_name=_("معرف الكنترول"),
    )

    class Meta:
        db_table = 'schools_track'
        verbose_name = _("مسار تعليمي مدرسي")
        verbose_name_plural = _("المسارات التعليمية المدرسية")
        ordering = ['name_ar']
        constraints = [
            models.UniqueConstraint(
                fields=['name_ar'],
                condition=models.Q(is_deleted=False),
                name='unique_active_school_track_name_ar'
            ),
            models.UniqueConstraint(
                fields=['name_en'],
                condition=models.Q(is_deleted=False) & ~models.Q(name_en__isnull=True) & ~models.Q(name_en=''),
                name='unique_active_school_track_name_en'
            ),
            models.UniqueConstraint(
                fields=['code'],
                condition=models.Q(is_deleted=False),
                name='unique_active_school_track_code'
            ),
            models.UniqueConstraint(
                fields=['control_id'],
                condition=models.Q(is_deleted=False, control_id__isnull=False),
                name='unique_school_track_control_id_no_deleted',
            ),
        ]

    def clean(self):
        super().clean()
        if isinstance(self.name_ar, str):
            self.name_ar = self.name_ar.strip()
        if isinstance(self.name_en, str):
            self.name_en = self.name_en.strip() or None
        if isinstance(self.code, str):
            self.code = self.code.strip()
        if isinstance(self.note, str):
            self.note = self.note.strip() or None

        if not self.name_ar:
            raise ValidationError({'name_ar': _("اسم المسار باللغة العربية مطلوب.")})
        if not self.code:
            raise ValidationError({'code': _("كود المسار مطلوب.")})
        if self.note and len(self.note) > 250:
            raise ValidationError({'note': _("الملاحظة يجب ألا تتجاوز 250 حرفاً.")})
        if self.control_id is not None and self.control_id < 1:
            raise ValidationError({'control_id': _("معرف الكنترول يجب أن يكون رقماً موجباً أكبر من الصفر.")})

        validate_unique_sync_field(self, 'control_id', _("معرف الكنترول مسجل مسبقاً لمسار آخر."))
        qs_ar = SchoolTrack.objects.filter(name_ar__iexact=self.name_ar, is_deleted=False)
        if self.pk:
            qs_ar = qs_ar.exclude(pk=self.pk)
        if qs_ar.exists():
            raise ValidationError({'name_ar': _("اسم المسار باللغة العربية مسجل مسبقاً، يرجى إدخال اسم فريد.")})

        if self.name_en:
            qs_en = SchoolTrack.objects.filter(name_en__iexact=self.name_en, is_deleted=False)
            if self.pk:
                qs_en = qs_en.exclude(pk=self.pk)
            if qs_en.exists():
                raise ValidationError({'name_en': _("اسم المسار باللغة الإنجليزية مسجل مسبقاً، يرجى إدخال اسم فريد.")})

        qs_code = SchoolTrack.objects.filter(code__iexact=self.code, is_deleted=False)
        if self.pk:
            qs_code = qs_code.exclude(pk=self.pk)
        if qs_code.exists():
            raise ValidationError({'code': _("كود المسار مسجل لمسار آخر مسبقاً، يرجى اختيار كود فريد.")})

    def __str__(self):
        return self.name_ar or self.code

