import hashlib
from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _
from OpenSoftCoreV41.utils.abstract_models.soft_delete_model import SoftDeleteModel


class GradeDispatchBatch(SoftDeleteModel):
    """Official persisted Control dispatch batch with receipt code and checksum."""

    class Status(models.TextChoices):
        PENDING = 'PENDING', _("قيد التجهيز")
        DISPATCHED = 'DISPATCHED', _("مُرحّل للكنترول")
        ACKNOWLEDGED = 'ACKNOWLEDGED', _("مُستلم من الكنترول")
        ROLLED_BACK = 'ROLLED_BACK', _("مُلغى الترحيل")

    class TargetSystem(models.TextChoices):
        CONTROL = 'CONTROL', _("نظام الكنترول المركزي")
        EXCEL_EXPORT = 'EXCEL_EXPORT', _("تصدير ملف معتمد للكنترول")

    receipt_code = models.CharField(
        max_length=64,
        db_index=True,
        verbose_name=_("رقم إيصال الترحيل الرسمي"),
    )
    exam = models.ForeignKey(
        'exams.Exam',
        on_delete=models.PROTECT,
        related_name='grade_dispatch_batches',
        verbose_name=_("الاختبار"),
    )
    distribution_plan = models.ForeignKey(
        'academic.SchoolMarksDistributionPlan',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='dispatch_batches',
        verbose_name=_("بند التوزيع المعتمد"),
    )
    target_system = models.CharField(
        max_length=30,
        choices=TargetSystem.choices,
        default=TargetSystem.CONTROL,
        verbose_name=_("الجهة المستلمة"),
    )
    status = models.CharField(
        max_length=24,
        choices=Status.choices,
        default=Status.DISPATCHED,
        db_index=True,
        verbose_name=_("حالة الدفعة"),
    )
    students_count = models.PositiveIntegerField(default=0, verbose_name=_("عدد الطلاب المرحّلين"))
    present_count = models.PositiveIntegerField(default=0, verbose_name=_("عدد الحاضرين"))
    absent_count = models.PositiveIntegerField(default=0, verbose_name=_("عدد الغائبين / الحالات الخاصة"))
    batch_checksum = models.CharField(max_length=64, blank=True, verbose_name=_("بصمة الدفعة SHA-256"))
    dispatched_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='dispatched_grade_batches',
        verbose_name=_("المُرحّل"),
    )
    dispatched_at = models.DateTimeField(null=True, blank=True, verbose_name=_("تاريخ ووقت الترحيل"))
    rolled_back_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='rolled_back_grade_batches',
        verbose_name=_("ملغي الترحيل"),
    )
    rolled_back_at = models.DateTimeField(null=True, blank=True, verbose_name=_("تاريخ إلغاء الترحيل"))
    rollback_reason = models.TextField(blank=True, verbose_name=_("مبرر إلغاء الترحيل"))
    notes = models.TextField(blank=True, verbose_name=_("ملاحظات"))

    class Meta:
        db_table = 'results_grade_dispatch_batch'
        ordering = ['-dispatched_at', '-id']
        verbose_name = _("دفعة ترحيل درجات للكنترول")
        verbose_name_plural = _("دفعات ترحيل الدرجات للكنترول")
        constraints = [
            models.UniqueConstraint(
                fields=['receipt_code'],
                condition=Q(is_deleted=False),
                name='unique_active_grade_dispatch_receipt_code',
            ),
        ]

    @staticmethod
    def compute_checksum(receipt_code: str, hashes: list[str]) -> str:
        payload = f"{receipt_code}|" + "|".join(sorted(hashes))
        return hashlib.sha256(payload.encode('utf-8')).hexdigest()

    def __str__(self):
        return f"{self.receipt_code} ({self.students_count} طالب)"
