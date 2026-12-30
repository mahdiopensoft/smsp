from django.db import models
from django.utils.translation import gettext_lazy as _
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from academic.models.common.BaseSyncModel import BaseSyncModel
from academic.utils.sync_validators import validate_unique_sync_field

class SchoolClassTrack(BaseSyncModel):
    level = models.ForeignKey(
        'academic.SchoolLevel', 
        related_name='class_tracks', 
        on_delete=models.CASCADE, 
        verbose_name=_("الصف الدراسي")
    )
    track = models.ForeignKey(
        'academic.SchoolTrack', 
        related_name='track_classes', 
        on_delete=models.PROTECT, 
        verbose_name=_("المسار")
    )
    is_default = models.BooleanField(default=False, db_index=True, verbose_name=_("مسار افتراضي"))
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
        db_table = 'schools_class_track'
        verbose_name = _("مسار الصف المدرسي")
        verbose_name_plural = _("مسارات الصفوف المدرسية")
        constraints = [
            models.UniqueConstraint(
                fields=['level', 'track'],
                condition=models.Q(is_deleted=False),
                name='unique_active_school_level_track',
            ),
            models.UniqueConstraint(
                fields=['level'],
                condition=models.Q(is_deleted=False, is_default=True),
                name='unique_default_school_class_track_per_level',
            ),
            models.UniqueConstraint(
                fields=['control_id'],
                condition=models.Q(is_deleted=False, control_id__isnull=False),
                name='unique_school_class_track_control_id_no_deleted',
            ),
        ]

    def clean(self):
        super().clean()
        if isinstance(self.note, str):
            self.note = self.note.strip() or None
        if self.note and len(self.note) > 250:
            raise ValidationError({'note': _("الملاحظة يجب ألا تتجاوز 250 حرفاً.")})
        if self.control_id is not None and self.control_id < 1:
            raise ValidationError({'control_id': _("معرف الكنترول يجب أن يكون رقماً موجباً أكبر من الصفر.")})
        if self.is_default and not self.is_active:
            raise ValidationError({'is_default': _("لا يمكن تعيين مسار صف غير نشط كمسار افتراضي.")})

        validate_unique_sync_field(self, 'control_id', _("معرف الكنترول مسجل مسبقاً لمسار صف آخر."))
        if self.level_id and self.track_id:
            qs = SchoolClassTrack.objects.filter(
                level_id=self.level_id,
                track_id=self.track_id,
                is_deleted=False
            )
            if self.pk:
                qs = qs.exclude(pk=self.pk)
            if qs.exists():
                raise ValidationError(_("مسار الصف هذا مسجل مسبقاً (تم ربط هذا الصف الدراسي بهذا المسار التعليمي بالفعل، يرجى اختيار مسار آخر أو صف آخر)."))

        if self.is_default and self.level_id:
            default_qs = SchoolClassTrack.objects.filter(
                level_id=self.level_id,
                is_default=True,
                is_deleted=False,
            )
            if self.pk:
                default_qs = default_qs.exclude(pk=self.pk)
            if default_qs.exists():
                raise ValidationError({'is_default': _("يوجد مسار افتراضي آخر لهذا الصف.")})

    @property
    def fk_class_id(self):
        return self.level_id

    @property
    def fk_track_id(self):
        return self.track_id

    @property
    def sync_key(self):
        level_code = getattr(self.level, 'code', None) if self.level else None
        track_code = getattr(self.track, 'code', None) if self.track else None
        if level_code and track_code:
            return f"{level_code}__{track_code}"
        return None

    @property
    def full_name(self):
        class_name = getattr(self.level, 'name_ar', '') if self.level else ''
        track_name = getattr(self.track, 'name_ar', '') if self.track else ''
        if track_name:
            return f"{class_name} - {track_name}"
        return class_name

    def __str__(self):
        return self.full_name
