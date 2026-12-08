from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _
from academic.models.common.BaseSyncModel import BaseSyncModel
from academic.utils.sync_validators import validate_unique_sync_field


class Religion(BaseSyncModel):
    """
    مرجع الديانات (مقابل system_management.Religion في نظام الكنترول).
    """
    ex_id = models.CharField(max_length=100, null=True, blank=True, db_index=True, verbose_name=_("المعرف الخارجي"))
    code = models.CharField(max_length=50, null=True, blank=True, db_index=True, verbose_name=_("كود الديانة"))
    name_ar = models.CharField(max_length=100, verbose_name=_("الاسم (عربي)"))
    name_en = models.CharField(max_length=100, null=True, blank=True, verbose_name=_("الاسم (إنجليزي)"))
    is_active = models.BooleanField(default=True, verbose_name=_("مفعل"))
    control_id = models.BigIntegerField(null=True, blank=True, db_index=True, verbose_name=_("معرف الكنترول"))

    class Meta:
        db_table = 'academic_religion'
        ordering = ['id']
        verbose_name = _("الديانة")
        verbose_name_plural = _("الديانات")
        constraints = [
            models.UniqueConstraint(
                fields=['control_id'],
                condition=Q(is_deleted=False, control_id__isnull=False),
                name='unique_religion_control_id_no_deleted',
            ),
            models.UniqueConstraint(
                fields=['ex_id'],
                condition=Q(is_deleted=False, ex_id__isnull=False) & ~Q(ex_id=''),
                name='unique_religion_ex_id_no_deleted',
            ),
            models.UniqueConstraint(
                fields=['code'],
                condition=Q(is_deleted=False, code__isnull=False) & ~Q(code=''),
                name='unique_religion_code_no_deleted',
            ),
            models.UniqueConstraint(
                fields=['name_ar'],
                condition=Q(is_deleted=False),
                name='unique_religion_name_ar_no_deleted',
            ),
        ]

    def clean(self):
        super().clean()
        validate_unique_sync_field(self, 'control_id', _("معرف الكنترول مسجل مسبقاً لديانة أخرى."))
        validate_unique_sync_field(self, 'ex_id', _("المعرف الخارجي مسجل مسبقاً لديانة أخرى."))
        validate_unique_sync_field(self, 'code', _("كود الديانة مسجل مسبقاً."))
        validate_unique_sync_field(self, 'name_ar', _("اسم الديانة مسجل مسبقاً."))

    def __str__(self):
        return f"{self.name_ar}"
