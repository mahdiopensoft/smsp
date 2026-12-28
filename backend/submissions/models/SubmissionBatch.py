from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _
from OpenSoftCoreV41.utils.abstract_models.soft_delete_model import SoftDeleteModel

class SubmissionBatch(SoftDeleteModel):
    class Status(models.TextChoices):
        PENDING = "pending", _("قيد الانتظار")
        PROCESSING = "processing", _("جاري المعالجة")
        COMPLETED = "completed", _("مكتمل")
        PARTIALLY_COMPLETED = "partially_completed", _("مكتمل جزئياً")
        FAILED = "failed", _("فشل")

    class IntakeMode(models.TextChoices):
        BY_ENVELOPE = "by_envelope", _("سحب بالمظروف المحدد")
        AUTO_QR_SORT = "auto_qr_sort", _("فرز آلي جماعي بالـ QR")
        HOTFOLDER = "hotfolder", _("مجلد السحب المشترك (Hot-Folder)")

    class Stage(models.TextChoices):
        SCAN_ONLY = "scan_only", _("سحب وأرشفة فقط")
        QUEUED_FOR_GRADING = "queued_for_grading", _("جاهز ومُرسل للتصحيح")
        GRADED = "graded", _("مصحح")

    name = models.CharField(max_length=255, verbose_name=_("اسم الدفعة"))
    exam = models.ForeignKey(
        "exams.Exam", 
        on_delete=models.CASCADE, 
        related_name="batches",
        verbose_name=_("الاختبار")
    )
    exam_center = models.ForeignKey(
        "academic.ExamCenter",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="submission_batches",
        verbose_name=_("المركز الامتحاني"),
    )
    envelope = models.ForeignKey(
        "exams.ExamPrintEnvelope",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="submission_batches",
        verbose_name=_("المظروف الامتحاني"),
    )
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, 
        on_delete=models.SET_NULL,
        null=True, 
        related_name="uploaded_batches",
        verbose_name=_("تم الرفع بواسطة")
    )
    total_papers = models.PositiveIntegerField(default=0, verbose_name=_("إجمالي الأوراق"))
    processed_papers = models.PositiveIntegerField(default=0, verbose_name=_("الأوراق المعالجة"))
    failed_papers = models.PositiveIntegerField(default=0, verbose_name=_("الأوراق الفاشلة"))
    quarantined_papers = models.PositiveIntegerField(default=0, verbose_name=_("الأوراق المعزولة"))
    blank_papers = models.PositiveIntegerField(default=0, verbose_name=_("الصفحات الفارغة"))

    intake_mode = models.CharField(
        max_length=30,
        choices=IntakeMode.choices,
        default=IntakeMode.AUTO_QR_SORT,
        verbose_name=_("نمط السحب"),
    )
    stage = models.CharField(
        max_length=30,
        choices=Stage.choices,
        default=Stage.GRADED,
        db_index=True,
        verbose_name=_("مرحلة الدفعة"),
    )
    archive_root_path = models.CharField(max_length=500, blank=True, default="", verbose_name=_("مسار مجلد الأرشيف"))

    status = models.CharField(max_length=30, choices=Status.choices, default=Status.PENDING, verbose_name=_("الحالة"))
    notes = models.TextField(blank=True, verbose_name=_("ملاحظات"))

    class Meta:
        db_table = "submission_batches"
        verbose_name = _("دفعة أوراق")
        verbose_name_plural = _("دفعات الأوراق")

    def __str__(self):
        return f"Batch: {self.name} ({self.total_papers} papers)"
