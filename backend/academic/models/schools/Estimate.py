from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _
from academic.models.common.BaseSyncModel import BaseSyncModel
from academic.utils.sync_validators import validate_unique_sync_field


class Estimate(BaseSyncModel):
    """
    مرجع التقديرات الدراسية (مقابل system_management.Estimate في نظام الكنترول).
    """
    name_ar = models.CharField(max_length=100, verbose_name=_("التقدير (عربي)"))
    name_en = models.CharField(max_length=100, null=True, blank=True, verbose_name=_("التقدير (إنجليزي)"))
    degree_min = models.IntegerField(default=0, verbose_name=_("الدرجة الدنيا"))
    degree_max = models.IntegerField(default=100, verbose_name=_("الدرجة العليا"))
    note = models.TextField(max_length=250, null=True, blank=True, verbose_name=_("ملاحظات"))
    is_active = models.BooleanField(default=True, db_index=True, verbose_name=_("نشط"))
    control_id = models.BigIntegerField(null=True, blank=True, db_index=True, verbose_name=_("معرف الكنترول"))

    class Meta:
        db_table = 'schools_estimate'
        ordering = ['-degree_max', 'id']
        verbose_name = _("تقدير")
        verbose_name_plural = _("التقديرات")
        constraints = [
            models.UniqueConstraint(
                fields=['control_id'],
                condition=Q(is_deleted=False, control_id__isnull=False),
                name='unique_estimate_control_id_no_deleted',
            ),
        ]

    def clean(self):
        super().clean()
        validate_unique_sync_field(self, 'control_id', _("معرف الكنترول مسجل مسبقاً لتقدير آخر."))

    def __str__(self):
        return f"{self.name_ar} ({self.degree_min}-{self.degree_max})"
