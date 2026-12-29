"""Persistent background grading job model (mirrors DirectPrintJob for national-scale OMR grading)."""

from django.conf import settings
from django.db import models, transaction
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from OpenSoftCoreV41.utils.abstract_models.soft_delete_model import SoftDeleteModel


class OMRGradingJob(SoftDeleteModel):
    class JobScope(models.TextChoices):
        SINGLE_ENVELOPE = "single_envelope", _("مظروف واحد")
        SELECTED_ENVELOPES = "selected_envelopes", _("مظاريف محددة")
        EXAM_CENTER = "exam_center", _("مركز امتحاني كامل")
        MULTI_CENTER = "multi_center", _("عدة مراكز")
        DIRECTORATE = "directorate", _("مديرية كاملة")
        GOVERNORATE = "governorate", _("محافظة كاملة")

    class PausePolicy(models.TextChoices):
        NONE = "none", _("تصحيح متواصل بدون توقف")
        EACH_ENVELOPE = "each_envelope", _("إيقاف مؤقت بعد كل مظروف")

    class Status(models.TextChoices):
        QUEUED = "queued", _("في طابور الانتظار")
        RUNNING = "running", _("جاري التصحيح الآلي")
        PAUSED = "paused", _("متوقف مؤقتاً")
        COMPLETED = "completed", _("مكتمل")
        PARTIALLY_FAILED = "partially_failed", _("مكتمل جزئياً مع تعثّر بعض المظاريف")
        FAILED = "failed", _("فشلت المهمة")
        CANCELLED = "cancelled", _("ملغاة")

    reference_code = models.CharField(max_length=40, unique=True, db_index=True, verbose_name=_("الرمز المرجعي"))
    exam = models.ForeignKey("exams.Exam", on_delete=models.CASCADE, related_name="grading_jobs", verbose_name=_("الاختبار"))
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="created_grading_jobs"
    )
    job_scope = models.CharField(max_length=25, choices=JobScope.choices, default=JobScope.SELECTED_ENVELOPES)
    engine_mode = models.CharField(max_length=20, default="dual")
    dpi = models.PositiveSmallIntegerField(default=220)
    force_regrade = models.BooleanField(default=False)
    pause_policy = models.CharField(max_length=20, choices=PausePolicy.choices, default=PausePolicy.NONE)
    parallel_workers = models.PositiveSmallIntegerField(default=1)
    worker_mode = models.CharField(max_length=25, default="celery")
    celery_task_id = models.CharField(max_length=120, blank=True, default="")

    status = models.CharField(max_length=25, choices=Status.choices, default=Status.QUEUED, db_index=True)
    stage_label = models.CharField(max_length=180, blank=True, default="في طابور الانتظار...")
    current_envelope_code = models.CharField(max_length=80, blank=True, default="")

    total_centers = models.PositiveIntegerField(default=0)
    completed_centers = models.PositiveIntegerField(default=0)
    total_envelopes = models.PositiveIntegerField(default=0)
    completed_envelopes = models.PositiveIntegerField(default=0)
    failed_envelopes = models.PositiveIntegerField(default=0)
    total_sheets = models.PositiveIntegerField(default=0)
    processed_sheets = models.PositiveIntegerField(default=0)
    completed_sheets = models.PositiveIntegerField(default=0)
    needs_review_sheets = models.PositiveIntegerField(default=0)
    failed_sheets = models.PositiveIntegerField(default=0)
    elapsed_ms = models.BigIntegerField(default=0)

    error_message = models.TextField(blank=True, default="")
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "omr_grading_job"
        ordering = ["-id"]
        indexes = [models.Index(fields=["exam", "status"], name="omr_gj_exam_status_idx")]
        verbose_name = _("مهمة تصحيح آلي")
        verbose_name_plural = _("مهام التصحيح الآلي")

    @classmethod
    def generate_reference_code(cls) -> str:
        prefix = f"GRD-{timezone.now().strftime('%Y%m%d')}-"
        with transaction.atomic():
            last = (
                cls._base_manager.select_for_update()
                .filter(reference_code__startswith=prefix)
                .order_by("-reference_code")
                .values_list("reference_code", flat=True)
                .first()
            )
            next_num = int(last.rsplit("-", 1)[-1]) + 1 if last else 1
            return f"{prefix}{next_num:04d}"

    def __str__(self) -> str:
        return f"{self.reference_code} ({self.get_status_display()})"
