from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _
from academic.models.common.BaseSyncModel import BaseSyncModel


class SchoolSection(BaseSyncModel):
    """الشعبة الدراسية / الفصل الفرعي (أ، ب، ج...) — مقابل Sections في الكنترول."""
    code = models.CharField(max_length=30, null=True, blank=True, db_index=True, verbose_name=_("رمز الشعبة"))
    name_ar = models.CharField(max_length=100, verbose_name=_("اسم الشعبة (عربي)"))
    name_en = models.CharField(max_length=100, null=True, blank=True, verbose_name=_("اسم الشعبة (إنجليزي)"))
    order = models.PositiveSmallIntegerField(default=1, verbose_name=_("الترتيب"))
    is_active = models.BooleanField(default=True, verbose_name=_("مفعل"))
    control_id = models.BigIntegerField(null=True, blank=True, db_index=True, verbose_name=_("معرف الكنترول"))

    class Meta:
        db_table = 'schools_section'
        ordering = ['order', 'id']
        verbose_name = _("شعبة دراسية")
        verbose_name_plural = _("الشعب الدراسية")
        constraints = [
            models.UniqueConstraint(
                fields=['name_ar'],
                condition=Q(is_deleted=False),
                name='unique_school_section_name_ar_no_deleted',
            ),
            models.UniqueConstraint(
                fields=['control_id'],
                condition=Q(is_deleted=False, control_id__isnull=False),
                name='unique_school_section_control_id_no_deleted',
            ),
        ]

    def __str__(self):
        return self.name_ar
