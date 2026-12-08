from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _
from academic.models.common.BaseSyncModel import BaseSyncModel
from academic.utils.sync_validators import validate_unique_sync_field


class SpecialCaseType(BaseSyncModel):
    """
    أنواع الحالات الخاصة الطلابية (مقابل control.SpecialCaseType).
    """
    name = models.CharField(max_length=150, verbose_name=_("اسم الحالة الخاصة"))
    order = models.PositiveIntegerField(default=0, verbose_name=_("الترتيب"))
    is_active = models.BooleanField(default=True, verbose_name=_("مفعل"))
    control_id = models.BigIntegerField(null=True, blank=True, db_index=True, verbose_name=_("معرف الكنترول"))

    class Meta:
        db_table = 'schools_special_case_type'
        ordering = ['order', 'id']
        verbose_name = _("نوع حالة خاصة")
        verbose_name_plural = _("أنواع الحالات الخاصة")
        constraints = [
            models.UniqueConstraint(
                fields=['control_id'],
                condition=Q(is_deleted=False, control_id__isnull=False),
                name='unique_special_case_type_control_id_no_deleted',
            ),
            models.UniqueConstraint(
                fields=['name'],
                condition=Q(is_deleted=False),
                name='unique_special_case_type_name_no_deleted',
            ),
        ]

    def clean(self):
        super().clean()
        validate_unique_sync_field(self, 'control_id', _("معرف الكنترول مسجل مسبقاً لنوع حالة خاصة آخر."))
        validate_unique_sync_field(self, 'name', _("اسم الحالة الخاصة مسجل مسبقاً."))

    def __str__(self):
        return self.name
