from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _
from academic.models.common.BaseSyncModel import BaseSyncModel
from academic.utils.sync_validators import validate_unique_sync_field


class SchoolSection(BaseSyncModel):
    """
    الأقسام والشُعب الدراسية (أ، ب، ج...) — مقابل school.Section في نظام الكنترول.
    """
    code = models.CharField(max_length=50, null=True, blank=True, db_index=True, verbose_name=_("رمز الشعبة"))
    name_ar = models.CharField(max_length=100, verbose_name=_("اسم الشعبة (عربي)"))
    name_en = models.CharField(max_length=100, null=True, blank=True, verbose_name=_("اسم الشعبة (إنجليزي)"))
    order = models.PositiveSmallIntegerField(default=1, verbose_name=_("الترتيب"))
    organization = models.ForeignKey(
        'common.Organization',
        related_name='school_sections',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name=_("المدرسة / المؤسسة"),
    )
    is_active = models.BooleanField(default=True, db_index=True, verbose_name=_("نشط"))
    control_id = models.BigIntegerField(null=True, blank=True, db_index=True, verbose_name=_("معرف الكنترول"))

    class Meta:
        db_table = 'schools_section'
        ordering = ['order', 'organization_id', 'name_ar', 'id']
        verbose_name = _("شعبة دراسية")
        verbose_name_plural = _("الأقسام والشُعب الدراسية")
        constraints = [
            models.UniqueConstraint(
                fields=['control_id'],
                condition=Q(is_deleted=False, control_id__isnull=False),
                name='unique_school_section_control_id_no_deleted',
            ),
        ]

    def clean(self):
        super().clean()
        validate_unique_sync_field(self, 'control_id', _("معرف الكنترول مسجل مسبقاً لشعبة أخرى."))

    def __str__(self):
        return self.name_ar
