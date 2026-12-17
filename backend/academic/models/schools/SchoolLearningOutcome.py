from django.db import models
from django.utils.translation import gettext_lazy as _
from academic.models.common.BaseSyncModel import BaseSyncModel

class SchoolLearningOutcome(BaseSyncModel):
    class ScopeTypeChoices(models.TextChoices):
        UNIT = 'unit', _('هدف وحدة')
        LESSON = 'lesson', _('هدف درس')

    class TargetGroupChoices(models.TextChoices):
        BOTH = 'both', _('مشترك (عام + الصم والبكم)')
        GENERAL = 'general', _('التعليم العام فقط')
        DEAF_MUTE = 'deaf_mute', _('مخصص لفئة الصم والبكم')
        SPECIAL_NEEDS = 'special_needs', _('ذوي الاحتياجات الخاصة')

    unit = models.ForeignKey(
        'academic.SchoolUnit', 
        on_delete=models.CASCADE, 
        related_name='school_learning_outcomes', 
        verbose_name=_("الوحدة الدراسية المدرسية")
    )
    lesson = models.ForeignKey(
        'academic.SchoolLesson',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='school_learning_outcomes',
        verbose_name=_("الدرس المدرسي")
    )
    school_subject = models.ForeignKey(
        'academic.SchoolSubject',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='school_learning_outcomes',
        verbose_name=_("المادة المدرسية")
    )
    scope_type = models.CharField(
        max_length=20,
        choices=ScopeTypeChoices.choices,
        default=ScopeTypeChoices.UNIT,
        db_index=True,
        verbose_name=_("نطاق الهدف (وحدة / درس)"),
    )
    target_group = models.CharField(
        max_length=30,
        choices=TargetGroupChoices.choices,
        default=TargetGroupChoices.BOTH,
        db_index=True,
        verbose_name=_("الفئة المستهدفة"),
    )
    is_suitable_for_deaf_mute = models.BooleanField(
        default=True,
        db_index=True,
        verbose_name=_("معتمد ومناسب لفئة الصم والبكم؟"),
    )
    code = models.CharField(max_length=50, blank=True, default='', verbose_name=_("رمز الهدف التربوي"))
    description = models.TextField(verbose_name=_("نص الهدف (هدف الوحدة أو الدرس)"))
    order = models.IntegerField(default=1, verbose_name=_("الترتيب"))
    is_active = models.BooleanField(default=True, verbose_name=_("مفعل"))

    class Meta:
        db_table = 'schools_learning_outcome'
        ordering = ['order', 'id']
        verbose_name = _('هدف وحدة / درس مدرسي')
        verbose_name_plural = _('أهداف الوحدات والدروس للمدارس')

    def save(self, *args, **kwargs):
        # Auto-resolve scope_type from lesson presence
        self.scope_type = self.ScopeTypeChoices.LESSON if self.lesson_id else self.ScopeTypeChoices.UNIT

        # Auto-resolve parent unit if only lesson provided
        if self.lesson_id and not self.unit_id and getattr(self.lesson, 'unit_id', None):
            self.unit_id = self.lesson.unit_id

        # Auto-resolve school_subject from unit
        if self.unit_id and not self.school_subject_id:
            if getattr(self.unit, 'school_subject_id', None):
                self.school_subject_id = self.unit.school_subject_id
            elif getattr(self.unit, 'class_subject', None) and getattr(self.unit.class_subject, 'school_subject_id', None):
                self.school_subject_id = self.unit.class_subject.school_subject_id

        # Sync is_suitable_for_deaf_mute with target_group
        if self.target_group in (self.TargetGroupChoices.DEAF_MUTE, self.TargetGroupChoices.BOTH):
            self.is_suitable_for_deaf_mute = True
        elif self.target_group == self.TargetGroupChoices.GENERAL:
            self.is_suitable_for_deaf_mute = False

        # Generate default code if empty
        if not (self.code or '').strip():
            prefix = 'L-OBJ' if self.lesson_id else 'U-OBJ'
            self.code = f"{prefix}-{self.unit_id or 0}-{self.order or 1}"

        super().save(*args, **kwargs)

    def __str__(self):
        unit_title = self.unit.name_ar if self.unit_id else ''
        return f"{unit_title} - {self.code}: {self.description[:40]}"
