from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _
from academic.models.common.BaseSyncModel import BaseSyncModel
from academic.utils.sync_validators import validate_unique_sync_field


class SchoolDistribution(BaseSyncModel):
    """
    توزيع المدارس على المراكز الامتحانية (مقابل control.SchoolDistribution).
    """
    academic_year = models.ForeignKey(
        'academic.AcademicYear',
        related_name='school_distributions',
        on_delete=models.PROTECT,
        verbose_name=_("السنة الدراسية"),
    )
    exam_center = models.ForeignKey(
        'academic.ExamCenter',
        related_name='school_distributions',
        on_delete=models.CASCADE,
        verbose_name=_("المركز الامتحاني"),
    )
    organization = models.ForeignKey(
        'common.Organization',
        related_name='school_distributions',
        on_delete=models.CASCADE,
        verbose_name=_("المدرسة"),
    )
    students_count = models.PositiveIntegerField(default=0, verbose_name=_("عدد الطلاب"))
    control_id = models.BigIntegerField(null=True, blank=True, db_index=True, verbose_name=_("معرف الكنترول"))

    class Meta:
        db_table = 'schools_distribution'
        ordering = ['-academic_year_id', 'exam_center_id', 'organization_id']
        verbose_name = _("توزيع مدرسة على مركز امتحاني")
        verbose_name_plural = _("توزيعات المدارس على المراكز الامتحانية")
        constraints = [
            models.UniqueConstraint(
                fields=['control_id'],
                condition=Q(is_deleted=False, control_id__isnull=False),
                name='unique_school_distribution_control_id_no_deleted',
            ),
        ]

    def clean(self):
        super().clean()
        validate_unique_sync_field(self, 'control_id', _("معرف الكنترول مسجل مسبقاً لتوزيع آخر."))

    def __str__(self):
        return f"{self.organization} -> {self.exam_center} ({self.students_count})"
