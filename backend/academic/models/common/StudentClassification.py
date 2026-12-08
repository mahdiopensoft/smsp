from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _
from academic.models.common.BaseSyncModel import BaseSyncModel
from academic.utils.sync_validators import validate_unique_sync_field


class StudentClassification(BaseSyncModel):
    """
    تصنيفات الطلاب (مقابل school.StudentClassification في نظام الكنترول).
    """
    name = models.CharField(max_length=150, verbose_name=_("اسم التصنيف"))
    description = models.TextField(null=True, blank=True, verbose_name=_("الوصف"))
    color = models.CharField(max_length=20, default='#1976D2', verbose_name=_("اللون"))
    is_active = models.BooleanField(default=True, verbose_name=_("مفعل"))
    control_id = models.BigIntegerField(null=True, blank=True, db_index=True, verbose_name=_("معرف الكنترول"))

    class Meta:
        db_table = 'academic_student_classification'
        ordering = ['id']
        verbose_name = _("تصنيف طالب")
        verbose_name_plural = _("تصنيفات الطلاب")
        constraints = [
            models.UniqueConstraint(
                fields=['control_id'],
                condition=Q(is_deleted=False, control_id__isnull=False),
                name='unique_student_classification_control_id_no_deleted',
            ),
            models.UniqueConstraint(
                fields=['name'],
                condition=Q(is_deleted=False),
                name='unique_student_classification_name_no_deleted',
            ),
        ]

    def clean(self):
        super().clean()
        validate_unique_sync_field(self, 'control_id', _("معرف الكنترول مسجل مسبقاً لتصنيف آخر."))
        validate_unique_sync_field(self, 'name', _("اسم التصنيف مسجل مسبقاً."))

    def __str__(self):
        return self.name
