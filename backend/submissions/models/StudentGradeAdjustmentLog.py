from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _
from OpenSoftCoreV41.utils.abstract_models.soft_delete_model import SoftDeleteModel


class StudentGradeAdjustmentLog(SoftDeleteModel):
    """Immutable audit record for every grievance, re-grading, essay update, or status change."""

    class AdjustmentType(models.TextChoices):
        GRIEVANCE = 'GRIEVANCE', _("تظلم وإعادة فحص")
        REMARK = 'REMARK', _("إعادة تصحيح (تعديل مفتاح / مراجعة)")
        STATUS_CHANGE = 'STATUS_CHANGE', _("تعديل حالة امتحانية (غياب / مخالفة / حضور)")
        MANUAL_ESSAY = 'MANUAL_ESSAY', _("إدخال / تعديل درجة مقالي")

    student_grade = models.ForeignKey(
        'submissions.StudentExamGrade',
        on_delete=models.CASCADE,
        related_name='adjustments',
        verbose_name=_("سجل درجة الطالب"),
    )
    adjustment_type = models.CharField(
        max_length=24,
        choices=AdjustmentType.choices,
        default=AdjustmentType.GRIEVANCE,
        db_index=True,
        verbose_name=_("نوع التعديل"),
    )
    old_grade = models.DecimalField(max_digits=6, decimal_places=2, verbose_name=_("الدرجة السابقة"))
    new_grade = models.DecimalField(max_digits=6, decimal_places=2, verbose_name=_("الدرجة الجديدة"))
    old_status = models.DecimalField(max_digits=3, decimal_places=1, verbose_name=_("الحالة السابقة"))
    new_status = models.DecimalField(max_digits=3, decimal_places=1, verbose_name=_("الحالة الجديدة"))
    decree_reference = models.CharField(max_length=120, verbose_name=_("رقم المحضر / قرار اللجنة"))
    reason = models.TextField(verbose_name=_("سبب التعديل والمبرر الرسمي"))
    needs_redispatch = models.BooleanField(default=False, verbose_name=_("يتطلب إعادة ترحيل للكنترول"))
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='grade_adjustments_made',
        verbose_name=_("المعدّل"),
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='grade_adjustments_approved',
        verbose_name=_("المعتمد"),
    )

    class Meta:
        db_table = 'results_student_grade_adjustment_log'
        ordering = ['-created_at', '-id']
        verbose_name = _("سجل تظلم وتعديل درجة")
        verbose_name_plural = _("سجلات التظلمات وتعديلات الدرجات")

    def __str__(self):
        return f"Adj #{self.id}: {self.old_grade} -> {self.new_grade} ({self.decree_reference})"
