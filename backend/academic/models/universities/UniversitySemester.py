from django.db import models, transaction
from django.db.models import Q
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, MaxValueValidator
from django.utils.translation import gettext_lazy as _
from academic.models.common.BaseSyncModel import BaseSyncModel


class UniversitySemester(BaseSyncModel):
    name_ar = models.CharField(max_length=50, verbose_name=_("اسم الفصل الدراسي (عربي)"))
    name_en = models.CharField(max_length=50, null=True, blank=True, verbose_name=_("اسم الفصل الدراسي (إنجليزي)"))
    is_current = models.BooleanField(default=False, db_index=True, verbose_name=_("الفصل الحالي"))
    order = models.PositiveSmallIntegerField(
        default=1,
        validators=[MinValueValidator(1), MaxValueValidator(1000)],
        verbose_name=_("ترتيب الفصل"),
    )
    note = models.TextField(max_length=250, null=True, blank=True, verbose_name=_("الملاحظة"))
    is_active = models.BooleanField(default=True, verbose_name=_("نشط"))

    class Meta:
        db_table = 'universities_semester'
        verbose_name = _("فصل دراسي جامعي")
        verbose_name_plural = _("الفصول الدراسية الجامعية")
        ordering = ['order']
        constraints = [
            models.UniqueConstraint(
                fields=['name_ar'],
                condition=Q(is_deleted=False),
                name='unique_active_university_semester_name_ar',
            ),
            models.UniqueConstraint(
                fields=['name_en'],
                condition=Q(is_deleted=False, name_en__isnull=False) & ~Q(name_en=''),
                name='unique_active_university_semester_name_en',
            ),
            models.UniqueConstraint(
                fields=['order'],
                condition=Q(is_deleted=False),
                name='unique_active_university_semester_order',
            ),
            models.UniqueConstraint(
                fields=['is_current'],
                condition=Q(is_deleted=False, is_current=True),
                name='unique_active_university_semester_current',
            ),
        ]

    def clean(self):
        super().clean()
        if isinstance(self.name_ar, str):
            self.name_ar = self.name_ar.strip()
        if isinstance(self.name_en, str):
            self.name_en = self.name_en.strip() or None
        if isinstance(self.note, str):
            self.note = self.note.strip() or None

        if not self.name_ar:
            raise ValidationError({'name_ar': _("اسم الفصل الدراسي (عربي) مطلوب.")})
        if self.note and len(self.note) > 250:
            raise ValidationError({'note': _("الملاحظة يجب ألا تتجاوز 250 حرفاً.")})
        if self.is_current and not self.is_active:
            raise ValidationError({'is_current': _("لا يمكن تعيين فصل دراسي غير نشط كفصل حالي.")})
        if self.order is not None and (self.order < 1 or self.order > 1000):
            raise ValidationError({'order': _("ترتيب الفصل الدراسي يجب أن يكون بين 1 و 1000.")})

        qs_ar = UniversitySemester.objects.filter(name_ar__iexact=self.name_ar, is_deleted=False)
        if self.pk:
            qs_ar = qs_ar.exclude(pk=self.pk)
        if qs_ar.exists():
            raise ValidationError({'name_ar': _("اسم الفصل الدراسي مسجل مسبقاً، يرجى إدخال اسم فريد.")})

        if self.name_en:
            qs_en = UniversitySemester.objects.filter(name_en__iexact=self.name_en, is_deleted=False)
            if self.pk:
                qs_en = qs_en.exclude(pk=self.pk)
            if qs_en.exists():
                raise ValidationError({'name_en': _("اسم الفصل الدراسي (إنجليزي) مسجل مسبقاً.")})

    def save(self, *args, **kwargs):
        with transaction.atomic():
            if self.is_current and not getattr(self, 'is_deleted', False):
                UniversitySemester.objects.filter(is_current=True, is_deleted=False).exclude(pk=self.pk).update(is_current=False)
            return super().save(*args, **kwargs)

    def __str__(self):
        return self.name_ar or self.name_en or str(self.id)


Semester = UniversitySemester
