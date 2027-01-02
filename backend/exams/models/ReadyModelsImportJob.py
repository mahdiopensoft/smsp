from django.conf import settings
from django.db import models, transaction
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from OpenSoftCoreV41.utils.abstract_models.soft_delete_model import SoftDeleteModel


class ReadyModelsImportJob(SoftDeleteModel):
    """
    مهمة خلفية (Celery) لاستيراد وحفظ نماذج الاختبار الجاهزة (Excel / ZIP)
    مع تتبع حي ودائم للتقدم لكل نموذج في PostgreSQL (يتحمل تحديث المتصفح F5).
    """

    class OperationMode(models.TextChoices):
        COMMIT = 'commit', _('إنشاء اختبار جديد بالنماذج الجاهزة')
        APPEND = 'append', _('إلحاق نماذج جديدة باختبار قائم')

    class Status(models.TextChoices):
        QUEUED = 'queued', _('في طابور المعالجة')
        VALIDATING = 'validating', _('جاري التحقق من النماذج والبيانات')
        PERSISTING_MODELS = 'persisting_models', _('جاري حفظ النماذج والأسئلة والوسائط')
        FINALIZING = 'finalizing', _('جاري التوثيق النهائي وتفعيل السجل')
        COMPLETED = 'completed', _('اكتمل استيراد وحفظ النماذج بنجاح')
        FAILED = 'failed', _('تعذّر إكمال استيراد النماذج')

    ACTIVE_STATUSES = (
        Status.QUEUED,
        Status.VALIDATING,
        Status.PERSISTING_MODELS,
        Status.FINALIZING,
    )

    reference_code = models.CharField(
        max_length=40,
        unique=True,
        db_index=True,
        verbose_name=_("الرمز المرجعي لمهمة الاستيراد"),
    )
    operation_mode = models.CharField(
        max_length=20,
        choices=OperationMode.choices,
        default=OperationMode.COMMIT,
        verbose_name=_("نوع العملية"),
    )
    target_exam = models.ForeignKey(
        'exams.Exam',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='ready_model_import_jobs',
        verbose_name=_("الاختبار المستهدف"),
    )
    exam_title = models.CharField(max_length=255, blank=True, default='', verbose_name=_("عنوان الاختبار"))
    initiated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='initiated_ready_model_import_jobs',
        verbose_name=_("طُلبت بواسطة"),
    )

    status = models.CharField(
        max_length=25,
        choices=Status.choices,
        default=Status.QUEUED,
        db_index=True,
        verbose_name=_("حالة المهمة"),
    )
    stage_label = models.CharField(max_length=255, blank=True, default='', verbose_name=_("وصف المرحلة الحالية"))
    current_model_code = models.CharField(max_length=80, blank=True, default='', verbose_name=_("النموذج الجاري حفظه"))

    total_models = models.PositiveIntegerField(default=0, verbose_name=_("إجمالي النماذج"))
    processed_models = models.PositiveIntegerField(default=0, verbose_name=_("النماذج المحفوظة"))
    total_questions = models.PositiveIntegerField(default=0, verbose_name=_("إجمالي الأسئلة"))
    processed_questions = models.PositiveIntegerField(default=0, verbose_name=_("الأسئلة المحفوظة"))
    progress_percent = models.PositiveSmallIntegerField(default=0, verbose_name=_("نسبة التقدم"))

    payload_rel_path = models.CharField(max_length=350, blank=True, default='', verbose_name=_("مسار حزمة البيانات المؤقتة"))
    result_payload = models.JSONField(default=dict, blank=True, verbose_name=_("نتيجة الاستيراد النهائية"))

    celery_task_id = models.CharField(max_length=100, blank=True, default='', db_index=True, verbose_name=_("معرّف مهمة Celery"))
    error_code = models.CharField(max_length=60, blank=True, default='', verbose_name=_("رمز الخطأ"))
    error_message = models.TextField(blank=True, default='', verbose_name=_("تفاصيل الخطأ"))

    started_at = models.DateTimeField(null=True, blank=True, verbose_name=_("وقت البدء"))
    finished_at = models.DateTimeField(null=True, blank=True, verbose_name=_("وقت الانتهاء"))

    class Meta:
        db_table = 'exams_ready_models_import_job'
        ordering = ['-id']
        verbose_name = _('مهمة استيراد نماذج جاهزة')
        verbose_name_plural = _('مهام استيراد النماذج الجاهزة')

    @classmethod
    def generate_reference_code(cls) -> str:
        """Generate official PostgreSQL-backed reference code IMPJ-YYYYMMDD-XXXX."""
        today_str = timezone.localdate().strftime('%Y%m%d')
        prefix = f"IMPJ-{today_str}-"
        with transaction.atomic():
            last = (
                cls._base_manager.select_for_update()
                .filter(reference_code__startswith=prefix)
                .order_by('-reference_code')
                .values_list('reference_code', flat=True)
                .first()
            )
            seq = 1
            if last:
                try:
                    seq = int(str(last).rsplit('-', 1)[-1]) + 1
                except (ValueError, IndexError):
                    seq = 1
            return f"{prefix}{seq:04d}"

    def __str__(self) -> str:
        return f"{self.reference_code} ({self.operation_mode} - {self.status})"
