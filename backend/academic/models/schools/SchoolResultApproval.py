from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _
from academic.choices.school_choices import ApprovalStatusChoice
from academic.models.common.BaseSyncModel import BaseSyncModel
from academic.utils.sync_validators import validate_unique_sync_field


class SchoolResultApproval(BaseSyncModel):
    """
    حالة اعتماد النتائج المدرسية والوزارية عبر المستويات الإدارية
    (مقابل control.ResultApproval).
    """
    organization = models.ForeignKey(
        'common.Organization',
        related_name='result_approvals',
        on_delete=models.CASCADE,
        verbose_name=_("المدرسة"),
    )
    academic_year = models.ForeignKey(
        'academic.AcademicYear',
        related_name='school_result_approvals',
        on_delete=models.PROTECT,
        verbose_name=_("السنة الدراسية"),
    )
    school_status = models.CharField(
        max_length=20,
        choices=ApprovalStatusChoice.choices,
        default=ApprovalStatusChoice.PENDING,
        verbose_name=_("اعتماد المدرسة"),
    )
    directorate_status = models.CharField(
        max_length=20,
        choices=ApprovalStatusChoice.choices,
        default=ApprovalStatusChoice.PENDING,
        verbose_name=_("اعتماد المديرية"),
    )
    governorate_status = models.CharField(
        max_length=20,
        choices=ApprovalStatusChoice.choices,
        default=ApprovalStatusChoice.PENDING,
        verbose_name=_("اعتماد المحافظة"),
    )
    ministry_status = models.CharField(
        max_length=20,
        choices=ApprovalStatusChoice.choices,
        default=ApprovalStatusChoice.PENDING,
        verbose_name=_("اعتماد الوزارة"),
    )
    rejection_reason = models.TextField(null=True, blank=True, verbose_name=_("سبب الرفض"))
    is_final_approved = models.BooleanField(default=False, db_index=True, verbose_name=_("معتمد نهائياً"))
    control_id = models.BigIntegerField(null=True, blank=True, db_index=True, verbose_name=_("معرف الكنترول"))

    class Meta:
        db_table = 'schools_result_approval'
        ordering = ['-academic_year_id', 'organization_id']
        verbose_name = _("اعتماد نتيجة مدرسية")
        verbose_name_plural = _("اعتمادات النتائج المدرسية")
        constraints = [
            models.UniqueConstraint(
                fields=['control_id'],
                condition=Q(is_deleted=False, control_id__isnull=False),
                name='unique_school_result_approval_control_id_no_deleted',
            ),
            models.UniqueConstraint(
                fields=['organization', 'academic_year'],
                condition=Q(is_deleted=False),
                name='unique_school_result_approval_org_year_no_deleted',
            ),
        ]

    def save(self, *args, **kwargs):
        if (
            self.school_status == ApprovalStatusChoice.APPROVED
            and self.directorate_status == ApprovalStatusChoice.APPROVED
            and self.governorate_status == ApprovalStatusChoice.APPROVED
            and self.ministry_status == ApprovalStatusChoice.APPROVED
        ):
            self.is_final_approved = True
        super().save(*args, **kwargs)

    def clean(self):
        super().clean()
        validate_unique_sync_field(self, 'control_id', _("معرف الكنترول مسجل مسبقاً لسجل اعتماد آخر."))

    def __str__(self):
        return f"{self.organization} - {self.academic_year}"
