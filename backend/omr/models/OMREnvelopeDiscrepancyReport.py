from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _
from OpenSoftCoreV41.utils.abstract_models.soft_delete_model import SoftDeleteModel


class OMREnvelopeDiscrepancyReport(SoftDeleteModel):
    """
    محضر رسمي موثق في قاعدة البيانات لحالات العجز أو الفائض عند مطابقة أوراق المظروف.
    يُنشأ من شاشة المسح الضوئي (OMRScanningView) برقم مرجعي فريد (DIS-YYYYMMDD-XXXX).
    """

    class DiscrepancyType(models.TextChoices):
        DEFICIT = "DEFICIT", _("عجز (أوراق مفقودة)")
        SURPLUS = "SURPLUS", _("فائض (أوراق زائدة)")
        BALANCED = "BALANCED", _("مطابق (للتوثيق)")

    class Status(models.TextChoices):
        OPEN = "open", _("قيد الفحص والمتابعة")
        RESOLVED = "resolved", _("تمت المعالجة والاعتماد")
        ESCALATED = "escalated", _("مُحال للكنترول المركزي")

    reference_code = models.CharField(
        max_length=40,
        unique=True,
        db_index=True,
        verbose_name=_("الرقم المرجعي للمحضر"),
    )
    exam = models.ForeignKey(
        "exams.Exam",
        on_delete=models.CASCADE,
        related_name="discrepancy_reports",
        verbose_name=_("الاختبار"),
    )
    envelope = models.ForeignKey(
        "exams.ExamPrintEnvelope",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="discrepancy_reports",
        verbose_name=_("المظروف الرسمي"),
    )
    envelope_code = models.CharField(max_length=80, blank=True, default="", db_index=True, verbose_name=_("رمز المظروف"))
    exam_center = models.CharField(max_length=255, blank=True, default="", verbose_name=_("المركز الامتحاني"))
    hall_number = models.CharField(max_length=100, blank=True, default="", verbose_name=_("رقم القاعة / اللجنة"))
    governorate = models.CharField(max_length=120, blank=True, default="", verbose_name=_("المحافظة"))

    expected_count = models.PositiveIntegerField(default=0, verbose_name=_("المقيدون بالحافظة"))
    scanned_count = models.PositiveIntegerField(default=0, verbose_name=_("الأوراق الممسوحة فعلياً"))
    absent_count = models.PositiveIntegerField(default=0, verbose_name=_("الغياب المسجل"))
    discrepancy_amount = models.IntegerField(default=0, verbose_name=_("الفارق (موجب=عجز، سالب=فائض)"))
    discrepancy_type = models.CharField(
        max_length=16,
        choices=DiscrepancyType.choices,
        default=DiscrepancyType.DEFICIT,
        verbose_name=_("نوع الفارق"),
    )
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.OPEN,
        db_index=True,
        verbose_name=_("حالة المحضر"),
    )
    notes = models.TextField(blank=True, default="", verbose_name=_("ملاحظات ومبررات المحضر"))
    reported_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="omr_discrepancy_reports",
        verbose_name=_("مُحرر المحضر"),
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name=_("تاريخ التحرير"))

    class Meta:
        db_table = "omr_envelope_discrepancy_reports"
        verbose_name = _("محضر عجز/فائض مظروف")
        verbose_name_plural = _("محاضر عجز وفائض المظاريف")
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.reference_code} ({self.envelope_code or self.exam_id}) [{self.discrepancy_amount}]"
