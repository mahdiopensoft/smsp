from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _
from academic.models.common.BaseSyncModel import BaseSyncModel
from academic.utils.sync_validators import validate_unique_sync_field


class ExamCommittee(BaseSyncModel):
    """لجنة امتحانية داخل المركز الامتحاني (مقابل control.MinisterialCommittees)."""

    name = models.CharField(max_length=100, verbose_name=_("اسم اللجنة"))
    num_students = models.IntegerField(default=0, verbose_name=_("عدد الطلاب"))
    exam_center = models.ForeignKey(
        'academic.ExamCenter',
        related_name='committees',
        on_delete=models.CASCADE,
        verbose_name=_("المركز الامتحاني"),
    )
    academic_year = models.ForeignKey(
        'academic.AcademicYear',
        related_name='exam_committees',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        verbose_name=_("السنة الدراسية"),
    )
    control_id = models.BigIntegerField(null=True, blank=True, db_index=True, verbose_name=_("معرف الكنترول"))

    class Meta:
        db_table = 'schools_exam_committee'
        ordering = ['exam_center', 'name']
        verbose_name = _("لجنة امتحانية")
        verbose_name_plural = _("اللجان الامتحانية")
        constraints = [
            models.UniqueConstraint(
                fields=['exam_center', 'name'],
                condition=Q(is_deleted=False),
                name='unique_exam_committee_center_name_no_deleted',
            ),
            models.UniqueConstraint(
                fields=['control_id'],
                condition=Q(is_deleted=False, control_id__isnull=False),
                name='unique_exam_committee_control_id_no_deleted',
            ),
        ]

    def clean(self):
        super().clean()
        validate_unique_sync_field(self, 'control_id', _("معرف الكنترول مسجل مسبقاً للجنة أخرى."))

    def save(self, *args, **kwargs):
        if not self.academic_year_id and self.exam_center_id:
            self.academic_year_id = self.exam_center.academic_year_id
        super().save(*args, **kwargs)

    @property
    def name_ar(self):
        return self.name

    def __str__(self):
        return f"{self.exam_center} - {self.name}"
