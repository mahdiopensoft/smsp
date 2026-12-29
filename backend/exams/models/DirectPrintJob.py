from django.conf import settings
from django.db import models, transaction
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from OpenSoftCoreV41.utils.abstract_models.soft_delete_model import SoftDeleteModel


class DirectPrintJob(SoftDeleteModel):
    """
    مهمة طباعة رسمية عالية الحجم (مظروف واحد أو مركز امتحاني كامل بـ 1000+ ورقة)
    تعمل عبر محرك PDF Form XObject Overlay مع بث متدرّج مباشر للطابعة الشبكية/المحلية
    أو توليد ملف PDF موحّد فائق السرعة، وتبقي المظاريف في حالة «قيد الطباعة» لحين تأكيد المشغّل.
    """

    class ExecutionMode(models.TextChoices):
        DIRECT_PRINTER = 'direct_printer', _('إرسال مباشر للطابعة على الشبكة المحلية')
        MASTER_PDF = 'master_pdf', _('توليد حزمة ملفات PDF منظّمة في مجلدات (ZIP)')

    class PackagingMode(models.TextChoices):
        ZIP_BY_ENVELOPE = 'zip_by_envelope', _('مجلدات (محافظة / مديرية / مركز) ← ملف PDF لكل مظروف')
        ZIP_BY_CENTER = 'zip_by_center', _('مجلدات (محافظة / مديرية) ← ملف PDF لكل مركز')

    class JobScope(models.TextChoices):
        SINGLE_ENVELOPE = 'single_envelope', _('مظروف واحد')
        EXAM_CENTER = 'exam_center', _('مركز امتحاني كامل')
        FILTERED_BATCH = 'filtered_batch', _('مجموعة مظاريف مفلترة')

    class DocumentTrack(models.TextChoices):
        QUESTIONS = 'questions', _('أوراق الأسئلة')
        OMR_SHEETS = 'omr_sheets', _('أوراق التظليل (OMR)')
        ENVELOPE_COVERS = 'envelope_covers', _('أغلفة المظاريف الرسمية')

    class PausePolicy(models.TextChoices):
        NONE = 'none', _('طباعة متتالية مستمرة (بدون توقف بين المظاريف)')
        EACH_ENVELOPE = 'each_envelope', _('توقف تفاعلي بعد نهاية كل مظروف')

    class Status(models.TextChoices):
        QUEUED = 'queued', _('في طابور الانتظار')
        RENDERING = 'rendering', _('جاري تجهيز ملفات PDF السريعة')
        SPOOLING = 'spooling', _('جاري الإرسال المباشر للطابعة')
        PAUSED_CHECKPOINT = 'paused_checkpoint', _('متوقف عند نهاية مظروف بانتظار الاستئناف')
        AWAITING_CONFIRMATION = 'awaiting_confirmation', _('أُرسل للطابعة — بانتظار تأكيد خروج الأوراق سليمة')
        COMPLETED = 'completed', _('مكتمل ومؤكّد')
        PARTIALLY_FAILED = 'partially_failed', _('اكتمل جزئياً مع تعثّر بعض المظاريف')
        FAILED = 'failed', _('فشلت المهمة')
        CANCELLED = 'cancelled', _('ملغاة')

    reference_code = models.CharField(
        max_length=40,
        unique=True,
        db_index=True,
        verbose_name=_("الرمز المرجعي لمهمة الطباعة"),
    )
    exam = models.ForeignKey(
        'exams.Exam',
        on_delete=models.CASCADE,
        related_name='direct_print_jobs',
        verbose_name=_("الاختبار"),
    )
    printer = models.ForeignKey(
        'exams.PrinterDevice',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='print_jobs',
        verbose_name=_("الطابعة المستهدفة"),
    )
    exam_center = models.ForeignKey(
        'academic.ExamCenter',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='direct_print_jobs',
        verbose_name=_("المركز الامتحاني"),
    )

    execution_mode = models.CharField(
        max_length=20,
        choices=ExecutionMode.choices,
        default=ExecutionMode.DIRECT_PRINTER,
        verbose_name=_("وضع التنفيذ"),
    )
    job_scope = models.CharField(
        max_length=25,
        choices=JobScope.choices,
        default=JobScope.EXAM_CENTER,
        verbose_name=_("نطاق المهمة"),
    )
    document_track = models.CharField(
        max_length=25,
        choices=DocumentTrack.choices,
        default=DocumentTrack.QUESTIONS,
        verbose_name=_("المسار المستندي"),
    )
    paper_layout = models.CharField(max_length=20, default='a3', verbose_name=_("مقاس الورقة (a3/a4/compact_a5/full_a4)"))
    packaging_mode = models.CharField(
        max_length=25,
        choices=PackagingMode.choices,
        default=PackagingMode.ZIP_BY_ENVELOPE,
        verbose_name=_("نمط تغليف وتنظيم ملفات PDF"),
    )
    report_placement = models.CharField(max_length=15, default='end', verbose_name=_("موضع تقرير المظروف (end/start/none)"))
    pause_policy = models.CharField(
        max_length=20,
        choices=PausePolicy.choices,
        default=PausePolicy.NONE,
        verbose_name=_("سياسة التوقف بين المظاريف"),
    )

    envelope_ids = models.JSONField(default=list, blank=True, verbose_name=_("معرّفات المظاريف المرتّبة"))
    total_centers = models.PositiveIntegerField(default=0, verbose_name=_("إجمالي المراكز"))
    completed_centers = models.PositiveIntegerField(default=0, verbose_name=_("المراكز المكتملة"))
    total_envelopes = models.PositiveIntegerField(default=0, verbose_name=_("إجمالي المظاريف"))
    completed_envelopes = models.PositiveIntegerField(default=0, verbose_name=_("المظاريف المرسلة / المجهّزة"))
    confirmed_envelopes = models.PositiveIntegerField(default=0, verbose_name=_("المظاريف المؤكّد خروجها سليمة"))
    failed_envelopes = models.PositiveIntegerField(default=0, verbose_name=_("المظاريف المتعثّرة"))
    total_sheets = models.PositiveIntegerField(default=0, verbose_name=_("إجمالي الأوراق"))
    processed_sheets = models.PositiveIntegerField(default=0, verbose_name=_("الأوراق المجهّزة / المرسلة"))

    status = models.CharField(
        max_length=25,
        choices=Status.choices,
        default=Status.QUEUED,
        db_index=True,
        verbose_name=_("حالة المهمة"),
    )
    celery_task_id = models.CharField(max_length=100, blank=True, default='', db_index=True, verbose_name=_("معرّف مهمة Celery"))
    current_envelope_code = models.CharField(max_length=80, blank=True, default='', verbose_name=_("المظروف الجاري معالجته"))
    items_progress = models.JSONField(default=list, blank=True, verbose_name=_("تفاصيل تقدم كل مظروف (توافقي)"))
    artifact_rel_path = models.CharField(max_length=350, blank=True, default='', verbose_name=_("مسار الحزمة النهائية"))
    artifact_filename = models.CharField(max_length=255, blank=True, default='', verbose_name=_("الاسم الرسمي لملف التنزيل"))
    artifact_size_bytes = models.BigIntegerField(default=0, verbose_name=_("حجم الحزمة بالبايت"))
    elapsed_ms = models.PositiveIntegerField(default=0, verbose_name=_("زمن المعالجة بالملي ثانية"))

    error_code = models.CharField(max_length=60, blank=True, default='', verbose_name=_("رمز الخطأ"))
    error_message = models.TextField(blank=True, default='', verbose_name=_("تفاصيل الخطأ"))

    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='requested_direct_print_jobs',
        verbose_name=_("طُلبت بواسطة"),
    )
    started_at = models.DateTimeField(null=True, blank=True, verbose_name=_("وقت البدء"))
    finished_at = models.DateTimeField(null=True, blank=True, verbose_name=_("وقت الانتهاء"))
    confirmed_at = models.DateTimeField(null=True, blank=True, verbose_name=_("وقت تأكيد سلامة الخروج"))

    class Meta:
        db_table = 'exams_direct_print_job'
        ordering = ['-id']
        verbose_name = _('مهمة طباعة مباشرة عالية الحجم')
        verbose_name_plural = _('مهام الطباعة المباشرة عالية الحجم')

    @classmethod
    def generate_reference_code(cls) -> str:
        """Generate official PostgreSQL-backed reference code PRN-YYYYMMDD-XXXX using _base_manager."""
        today_str = timezone.localdate().strftime('%Y%m%d')
        prefix = f"PRN-{today_str}-"
        with transaction.atomic():
            last_obj = (
                cls._base_manager
                .select_for_update()
                .filter(reference_code__startswith=prefix)
                .order_by('-reference_code')
                .first()
            )
            seq = 1
            if last_obj and last_obj.reference_code:
                tail = last_obj.reference_code[len(prefix):]
                if tail.isdigit():
                    seq = int(tail) + 1
            return f"{prefix}{seq:04d}"

    def __str__(self):
        return f"{self.reference_code} ({self.get_document_track_display()} — {self.total_sheets} ورقة)"
