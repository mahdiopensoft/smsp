from django.db import models
from django.db.models import Q
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, MaxValueValidator
from django.utils.translation import gettext_lazy as _
from academic.models.common.BaseSyncModel import BaseSyncModel


class SchoolLesson(BaseSyncModel):
    unit = models.ForeignKey(
        'academic.SchoolUnit',
        on_delete=models.CASCADE,
        related_name='school_lessons',
        verbose_name=_("الوحدة الدراسية المدرسية")
    )
    school_subject = models.ForeignKey(
        'academic.SchoolSubject',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='school_lessons',
        verbose_name=_("المادة المدرسية")
    )
    name_ar = models.CharField(max_length=255, verbose_name=_("اسم الدرس (عربي)"))
    name_en = models.CharField(max_length=255, null=True, blank=True, verbose_name=_("اسم الدرس (إنجليزي)"))
    order = models.IntegerField(
        default=1,
        validators=[MinValueValidator(1), MaxValueValidator(1000)],
        verbose_name=_("الترتيب"),
    )
    is_active = models.BooleanField(default=True, verbose_name=_("مفعل"))

    class Meta:
        db_table = 'schools_lesson'
        ordering = ['unit_id', 'order', 'id']
        verbose_name = _('درس مدرسي')
        verbose_name_plural = _('الدروس المدرسية')
        constraints = [
            models.UniqueConstraint(
                fields=['unit', 'order'],
                condition=Q(is_deleted=False),
                name='unique_active_school_lesson_unit_order',
            ),
            models.UniqueConstraint(
                fields=['unit', 'name_ar'],
                condition=Q(is_deleted=False),
                name='unique_active_school_lesson_unit_name_ar',
            ),
        ]

    def _resolve_unit_subject_id(self):
        if not self.unit_id or not self.unit:
            return None
        if self.unit.school_subject_id:
            return self.unit.school_subject_id
        if self.unit.class_subject_id and self.unit.class_subject:
            return self.unit.class_subject.school_subject_id
        return None

    def clean(self):
        super().clean()
        if isinstance(self.name_ar, str):
            self.name_ar = self.name_ar.strip()
        if isinstance(self.name_en, str):
            self.name_en = self.name_en.strip() or None

        if not self.name_ar:
            raise ValidationError({'name_ar': _("اسم الدرس (عربي) مطلوب.")})
        if self.order is not None and (self.order < 1 or self.order > 1000):
            raise ValidationError({'order': _("ترتيب الدرس يجب أن يكون بين 1 و 1000.")})

        unit_subj_id = self._resolve_unit_subject_id()
        if unit_subj_id and self.school_subject_id and self.school_subject_id != unit_subj_id:
            raise ValidationError({'school_subject': _("المادة الدراسية لا تطابق مادة الوحدة المختارة.")})

        if self.unit_id:
            qs_ar = SchoolLesson.objects.filter(unit_id=self.unit_id, name_ar__iexact=self.name_ar, is_deleted=False)
            if self.pk:
                qs_ar = qs_ar.exclude(pk=self.pk)
            if qs_ar.exists():
                raise ValidationError({'name_ar': _("هذا الدرس مسجل مسبقاً في نفس الوحدة الدراسية.")})
            if self.name_en:
                qs_en = SchoolLesson.objects.filter(unit_id=self.unit_id, name_en__iexact=self.name_en, is_deleted=False)
                if self.pk:
                    qs_en = qs_en.exclude(pk=self.pk)
                if qs_en.exists():
                    raise ValidationError({'name_en': _("الاسم الإنجليزي للدرس مسجل مسبقاً في نفس الوحدة.")})

    def save(self, *args, **kwargs):
        if self.unit_id and not self.school_subject_id:
            unit_subj_id = self._resolve_unit_subject_id()
            if unit_subj_id:
                self.school_subject_id = unit_subj_id
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.unit.name_ar} - {self.name_ar}"
