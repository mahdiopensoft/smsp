"""Quarantine record for scanned sheets requiring human review before grading."""

from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _
from OpenSoftCoreV41.utils.abstract_models.soft_delete_model import SoftDeleteModel


class OMRQuarantineItem(SoftDeleteModel):
    class Reason(models.TextChoices):
        BLANK_PAGE = "blank_page", _("صفحة فارغة")
        UNREADABLE_QR = "unreadable_qr", _("QR / باركود غير مقروء")
        WRONG_EXAM = "wrong_exam", _("ورقة اختبار / مادة أخرى")
        WRONG_ENVELOPE = "wrong_envelope", _("ورقة من مظروف / مركز آخر")
        DUPLICATE_FILE = "duplicate_file", _("ملف مكرر (SHA-256)")
        DUPLICATE_SEAT = "duplicate_seat", _("رقم جلوس مكرر")
        UNKNOWN_SEAT = "unknown_seat", _("رقم جلوس غير مسجل بالاختبار")
        CORRUPT_FILE = "corrupt_file", _("ملف تالف / غير قابل للقراءة")

    class Status(models.TextChoices):
        PENDING = "pending", _("بانتظار المعالجة")
        RESOLVED = "resolved", _("تم الربط والفرز")
        DISCARDED = "discarded", _("تم الاستبعاد الموثق")

    exam = models.ForeignKey(
        "exams.Exam",
        on_delete=models.CASCADE,
        related_name="quarantine_items",
        verbose_name=_("الاختبار"),
    )
    batch = models.ForeignKey(
        "submissions.SubmissionBatch",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="quarantine_items",
        verbose_name=_("دفعة السحب"),
    )
    expected_envelope = models.ForeignKey(
        "exams.ExamPrintEnvelope",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="quarantine_items",
        verbose_name=_("المظروف المتوقع"),
    )
    resolved_registration = models.ForeignKey(
        "exams.StudentExamRegistration",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="resolved_quarantine_items",
        verbose_name=_("تسجيل الطالب بعد المعالجة"),
    )

    reason = models.CharField(
        max_length=32,
        choices=Reason.choices,
        db_index=True,
        verbose_name=_("سبب العزل"),
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
        verbose_name=_("حالة المعالجة"),
    )

    detected_qr = models.CharField(max_length=255, blank=True, default="", verbose_name=_("قيمة QR المقروءة"))
    detected_seat = models.CharField(max_length=80, blank=True, default="", db_index=True, verbose_name=_("رقم الجلوس المكتشف"))
    detected_subject_code = models.CharField(max_length=40, blank=True, default="", verbose_name=_("رمز المادة المكتشف"))
    detected_model_code = models.CharField(max_length=40, blank=True, default="", verbose_name=_("رمز النموذج المكتشف"))

    source_filename = models.CharField(max_length=255, blank=True, default="", verbose_name=_("اسم الملف الأصلي"))
    source_page_number = models.PositiveIntegerField(default=1, verbose_name=_("رقم الصفحة بالملف الأصلي"))
    file_sha256 = models.CharField(max_length=64, blank=True, default="", db_index=True, verbose_name=_("بصمة الملف SHA-256"))
    stored_path = models.CharField(max_length=500, blank=True, default="", verbose_name=_("مسار الحفظ في العزل"))
    details = models.TextField(blank=True, default="", verbose_name=_("تفاصيل الفحص"))

    resolution_notes = models.TextField(blank=True, default="", verbose_name=_("ملاحظات المعالجة"))
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="resolved_omr_quarantine_items",
        verbose_name=_("تمت المعالجة بواسطة"),
    )
    resolved_at = models.DateTimeField(null=True, blank=True, verbose_name=_("تاريخ المعالجة"))

    class Meta:
        db_table = "omr_quarantine_items"
        verbose_name = _("ورقة معزولة (OMR)")
        verbose_name_plural = _("الأوراق المعزولة (OMR)")
        indexes = [
            models.Index(fields=["exam", "status"]),
            models.Index(fields=["reason", "status"]),
            models.Index(fields=["file_sha256"]),
        ]

    def __str__(self):
        return f"Quarantine [{self.reason}] {self.source_filename}#p{self.source_page_number}"
