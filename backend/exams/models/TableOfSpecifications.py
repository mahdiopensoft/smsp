from django.db import models
from django.conf import settings
from django.utils.translation import gettext_lazy as _
from OpenSoftCoreV41.utils.abstract_models.soft_delete_model import SoftDeleteModel

class TableOfSpecifications(SoftDeleteModel):
    name = models.CharField(max_length=255, verbose_name=_("عنوان جدول المواصفات"))
    institution_type = models.CharField(
        max_length=20,
        choices=[('school', _('مدرسي')), ('university', _('جامعي')), ('institute', _('معاهد وتدريب مهني'))],
        default='school',
        verbose_name=_("نوع المؤسسة")
    )
    subject = models.ForeignKey(
        'academic.UniversitySubject',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='specification_tables',
        verbose_name=_("المادة الدراسية")
    )
    school_subject = models.ForeignKey(
        'academic.SchoolSubject',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='specification_tables',
        verbose_name=_("المادة الدراسية المدرسية")
    )
    class_subject = models.ForeignKey(
        'academic.SchoolClassSubject',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='specification_tables',
        verbose_name=_("مادة مسار الصف")
    )
    level = models.ForeignKey(
        'academic.SchoolLevel',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='specification_tables',
        verbose_name=_("الصف / المستوى")
    )
    matrix_data = models.JSONField(
        default=list,
        verbose_name=_("مصفوفة الأوزان النسبية (الوحدات مقابل بلوم)")
    )
    total_questions_count = models.PositiveIntegerField(default=30, verbose_name=_("إجمالي عدد الأسئلة المستهدف"))
    total_marks = models.FloatField(default=100.0, verbose_name=_("إجمالي درجات الاختبار"))
    is_active = models.BooleanField(default=True, verbose_name=_("نشط"))
    
    createdBy = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='created_tos_tables',
        verbose_name=_("منشئ الجدول")
    )

    class Meta:
        verbose_name = _('جدول المواصفات')
        verbose_name_plural = _('جداول المواصفات')
        ordering = ['-created_at']

    @property
    def resolved_subject_name(self):
        if self.school_subject:
            return getattr(self.school_subject, 'name_ar', None) or getattr(self.school_subject, 'name_en', None)
        if self.class_subject and getattr(self.class_subject, 'school_subject', None):
            ss = self.class_subject.school_subject
            return getattr(ss, 'name_ar', None) or getattr(ss, 'name_en', None)
        if self.subject:
            return getattr(self.subject, 'name_ar', None) or getattr(self.subject, 'name_en', None)
        return str(self.subject_id or self.school_subject_id or '')

    def __str__(self):
        return f"{self.name} - ({self.resolved_subject_name})"
