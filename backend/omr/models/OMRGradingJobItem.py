"""Normalized per-envelope tracking row for `OMRGradingJob` (fast SQL grouping & server pagination)."""

from django.db import models
from django.utils.translation import gettext_lazy as _
from OpenSoftCoreV41.utils.abstract_models.soft_delete_model import SoftDeleteModel


class OMRGradingJobItem(SoftDeleteModel):
    class Status(models.TextChoices):
        PENDING = "pending", _("بالانتظار")
        PROCESSING = "processing", _("جاري التصحيح")
        PAUSED = "paused", _("متوقف مؤقتاً")
        COMPLETED = "completed", _("مكتمل")
        FAILED = "failed", _("تعثّر")
        CANCELLED = "cancelled", _("ملغى")

    job = models.ForeignKey("omr.OMRGradingJob", on_delete=models.CASCADE, related_name="items")
    envelope = models.ForeignKey("exams.ExamPrintEnvelope", on_delete=models.CASCADE, related_name="grading_job_items")
    sequence = models.PositiveIntegerField(default=0, db_index=True)

    governorate_id_val = models.IntegerField(null=True, blank=True, db_index=True)
    governorate_name = models.CharField(max_length=150, blank=True, default="")
    directorate_id_val = models.IntegerField(null=True, blank=True, db_index=True)
    directorate_name = models.CharField(max_length=150, blank=True, default="")
    site_key = models.CharField(max_length=80, db_index=True)
    center_code = models.CharField(max_length=60, blank=True, default="")
    center_name = models.CharField(max_length=220, blank=True, default="")
    envelope_code = models.CharField(max_length=80, db_index=True)
    seat_from = models.CharField(max_length=40, blank=True, default="")
    seat_to = models.CharField(max_length=40, blank=True, default="")

    total_sheets = models.PositiveIntegerField(default=0)
    processed_sheets = models.PositiveIntegerField(default=0)
    completed_sheets = models.PositiveIntegerField(default=0)
    needs_review_sheets = models.PositiveIntegerField(default=0)
    failed_sheets = models.PositiveIntegerField(default=0)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING, db_index=True)
    elapsed_ms = models.PositiveIntegerField(default=0)
    error_message = models.TextField(blank=True, default="")

    class Meta:
        db_table = "omr_grading_job_item"
        ordering = ["sequence", "id"]
        indexes = [
            models.Index(fields=["job", "site_key", "sequence"], name="omr_gji_job_site_seq_idx"),
            models.Index(fields=["job", "status"], name="omr_gji_job_status_idx"),
            models.Index(fields=["job", "governorate_id_val", "directorate_id_val"], name="omr_gji_job_geo_idx"),
        ]
        constraints = [
            models.UniqueConstraint(fields=["job", "envelope"], name="omr_gji_unique_job_env"),
        ]
        verbose_name = _("عنصر مظروف في مهمة تصحيح")
        verbose_name_plural = _("عناصر المظاريف في مهام التصحيح")

    def __str__(self) -> str:
        return f"{self.envelope_code} ({self.get_status_display()})"
