from django.conf import settings
from django.db import models, transaction
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from OpenSoftCoreV41.utils.abstract_models.soft_delete_model import SoftDeleteModel


class ExamApprovalJob(SoftDeleteModel):
    """
    مهمة خلفية (Celery) لاعتماد الاختبار وتجميد مفاتيح الإجابة (SHA-256)
    وتسكين مئات الآلاف من الطلاب عبر بث PostgreSQL COPY عالي السرعة مع
    تتبع حي ودائم للتقدم في قاعدة البيانات (يتحمل تحديث المتصفح F5).
    """

    class Status(models.TextChoices):
        QUEUED = 'queued', _('في طابور الانتظار')
        PREPARING = 'preparing', _('جاري التحقق وحصر الطلاب المؤهلين')
        FREEZING_KEYS = 'freezing_keys', _('جاري تجميد مفاتيح الإجابة (SHA-256) وقفل الأسئلة')
        SEATING_STUDENTS = 'seating_students', _('جاري تسكين الطلاب وتوزيع النماذج')
        FINALIZING = 'finalizing', _('جاري الاعتماد النهائي وتوثيق السجل')
        COMPLETED = 'completed', _('اكتمل الاعتماد والتسكين بنجاح')
        FAILED = 'failed', _('تعذّر إكمال الاعتماد والتسكين')

    ACTIVE_STATUSES = (
        Status.QUEUED,
        Status.PREPARING,
        Status.FREEZING_KEYS,
        Status.SEATING_STUDENTS,
        Status.FINALIZING,
    )

    reference_code = models.CharField(
        max_length=40,
        unique=True,
        db_index=True,
        verbose_name=_("الرمز المرجعي لمهمة الاعتماد"),
    )
    exam = models.ForeignKey(
        'exams.Exam',
        on_delete=models.CASCADE,
        related_name='approval_jobs',
        verbose_name=_("الاختبار"),
    )
    initiated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='initiated_exam_approval_jobs',
        verbose_name=_("طُلبت بواسطة"),
    )
    status = models.CharField(
        max_length=25,
        choices=Status.choices,
        default=Status.QUEUED,
        db_index=True,
        verbose_name=_("حالة المهمة"),
    )
    stage_label = models.CharField(
        max_length=255,
        blank=True,
        default='',
        verbose_name=_("وصف المرحلة الحالية"),
    )

    total_students = models.PositiveIntegerField(default=0, verbose_name=_("إجمالي الطلاب المؤهلين"))
    processed_students = models.PositiveIntegerField(default=0, verbose_name=_("الطلاب المسكّنون حتى الآن"))
    total_models = models.PositiveIntegerField(default=0, verbose_name=_("إجمالي النماذج النشطة"))
    frozen_models = models.PositiveIntegerField(default=0, verbose_name=_("النماذج المجمّدة"))
    progress_percent = models.PositiveSmallIntegerField(default=0, verbose_name=_("نسبة التقدم"))
    throughput_per_sec = models.FloatField(default=0.0, verbose_name=_("سرعة التسكين (طالب/ثانية)"))
    eta_seconds = models.PositiveIntegerField(null=True, blank=True, verbose_name=_("الوقت المتبقي المتوقع بالثواني"))

    celery_task_id = models.CharField(
        max_length=100,
        blank=True,
        default='',
        db_index=True,
        verbose_name=_("معرّف مهمة Celery"),
    )
    error_code = models.CharField(max_length=60, blank=True, default='', verbose_name=_("رمز الخطأ"))
    error_message = models.TextField(blank=True, default='', verbose_name=_("تفاصيل الخطأ"))

    started_at = models.DateTimeField(null=True, blank=True, verbose_name=_("وقت البدء"))
    finished_at = models.DateTimeField(null=True, blank=True, verbose_name=_("وقت الانتهاء"))

    class Meta:
        db_table = 'exams_exam_approval_job'
        ordering = ['-id']
        verbose_name = _('مهمة اعتماد وتسكين اختبار')
        verbose_name_plural = _('مهام اعتماد وتسكين الاختبارات')

    @classmethod
    def generate_reference_code(cls) -> str:
        """Generate official PostgreSQL-backed reference code APR-YYYYMMDD-XXXX using _base_manager."""
        today_str = timezone.localdate().strftime('%Y%m%d')
        prefix = f"APR-{today_str}-"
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
        return f"{self.reference_code} (Exam #{self.exam_id} - {self.status})"
