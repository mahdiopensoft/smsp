from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _
from academic.models.common.BaseSyncModel import BaseSyncModel
from academic.utils.organization_helpers import resolve_core_org_geo_ids
from academic.utils.sync_validators import validate_unique_sync_field


class ExamCenter(BaseSyncModel):
    """المركز الامتحاني المعتمد لسنة دراسية (مقابل control.ExamCenter في الكنترول)."""

    name_ar = models.CharField(max_length=150, blank=True, verbose_name=_("اسم المركز الامتحاني"))
    code = models.CharField(max_length=50, db_index=True, verbose_name=_("رمز المركز"))
    organization = models.ForeignKey(
        'common.Organization',
        related_name='hosted_exam_centers',
        on_delete=models.CASCADE,
        verbose_name=_("المدرسة المستضيفة / مقر المركز"),
    )
    academic_year = models.ForeignKey(
        'academic.AcademicYear',
        related_name='exam_centers',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        verbose_name=_("السنة الدراسية"),
    )
    governorate = models.ForeignKey(
        'common.Governorate',
        related_name='exam_centers',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name=_("المحافظة"),
    )
    directorate = models.ForeignKey(
        'common.Directorate',
        related_name='exam_centers',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name=_("المديرية"),
    )
    manager_name = models.CharField(max_length=150, null=True, blank=True, verbose_name=_("اسم مدير المركز"))
    manager_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        related_name='managed_exam_centers',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name=_("حساب مدير المركز"),
    )
    students_capacity = models.IntegerField(null=True, blank=True, default=0, verbose_name=_("سعة المركز"))
    reserve_capacity = models.IntegerField(null=True, blank=True, default=0, verbose_name=_("السعة الاحتياطية"))
    committees_num = models.IntegerField(null=True, blank=True, default=0, verbose_name=_("عدد اللجان"))
    teacher_committee_capacity = models.IntegerField(null=True, blank=True, default=0, verbose_name=_("عدد المراقبين"))
    is_active = models.BooleanField(default=True, db_index=True, verbose_name=_("مفعل"))
    is_backup = models.BooleanField(default=False, verbose_name=_("احتياطي"))
    use_reserve_capacity = models.BooleanField(default=False, verbose_name=_("استخدم السعة الاحتياطية"))
    control_id = models.BigIntegerField(null=True, blank=True, db_index=True, verbose_name=_("معرف الكنترول"))

    class Meta:
        db_table = 'schools_exam_center'
        ordering = ['code', 'name_ar']
        verbose_name = _("مركز امتحاني")
        verbose_name_plural = _("المراكز الامتحانية")
        constraints = [
            models.UniqueConstraint(
                fields=['code', 'academic_year'],
                condition=Q(is_deleted=False),
                name='unique_exam_center_code_year_no_deleted',
            ),
            models.UniqueConstraint(
                fields=['name_ar', 'academic_year'],
                condition=Q(is_deleted=False) & ~Q(name_ar=''),
                name='unique_exam_center_name_year_no_deleted',
            ),
            models.UniqueConstraint(
                fields=['control_id'],
                condition=Q(is_deleted=False, control_id__isnull=False),
                name='unique_exam_center_control_id_no_deleted',
            ),
        ]

    def clean(self):
        super().clean()
        validate_unique_sync_field(self, 'control_id', _("معرف الكنترول مسجل مسبقاً لمركز امتحاني آخر."))

    def save(self, *args, **kwargs):
        if not self.name_ar and self.organization_id:
            org_name = getattr(self.organization, 'name_ar', None)
            if org_name:
                self.name_ar = f"مركز {org_name}"
        if self.is_backup:
            self.is_active = False
        if self.organization_id and (not self.governorate_id or not self.directorate_id):
            gov_id, dir_id = resolve_core_org_geo_ids(self.organization)
            if not self.governorate_id and gov_id:
                self.governorate_id = gov_id
            if not self.directorate_id and dir_id:
                self.directorate_id = dir_id
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.name_ar or self.code} ({self.code})"
