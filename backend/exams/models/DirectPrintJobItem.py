from django.db import models
from django.utils.translation import gettext_lazy as _
from OpenSoftCoreV41.utils.abstract_models.soft_delete_model import SoftDeleteModel


class DirectPrintJobItem(SoftDeleteModel):
    """
    Normalized per-envelope progress & artifact tracking row for a `DirectPrintJob`.
    Replaces giant JSON blobs so national-scale jobs (thousands of centers / 10,000+ envelopes)
    support fast indexed SQL grouping, server-side pagination, per-center downloads, and atomic updates.
    """

    class Status(models.TextChoices):
        PENDING = 'pending', _('بالانتظار')
        PROCESSING = 'processing', _('جاري التجهيز')
        SENT_TO_PRINTER = 'sent_to_printer', _('أُرسل للطابعة (قيد الطباعة)')
        PDF_READY = 'pdf_ready', _('جاهز في الحزمة')
        CONFIRMED = 'confirmed', _('تم التأكيد')
        FAILED = 'failed', _('تعثّر')

    job = models.ForeignKey(
        'exams.DirectPrintJob',
        on_delete=models.CASCADE,
        related_name='items',
        verbose_name=_("مهمة الطباعة"),
    )
    envelope = models.ForeignKey(
        'exams.ExamPrintEnvelope',
        on_delete=models.CASCADE,
        related_name='direct_print_items',
        verbose_name=_("المظروف"),
    )
    sequence = models.PositiveIntegerField(default=0, db_index=True, verbose_name=_("الترتيب العام"))

    governorate_id_val = models.IntegerField(null=True, blank=True, db_index=True, verbose_name=_("معرّف المحافظة"))
    governorate_name = models.CharField(max_length=150, blank=True, default='', verbose_name=_("المحافظة"))
    directorate_id_val = models.IntegerField(null=True, blank=True, db_index=True, verbose_name=_("معرّف المديرية"))
    directorate_name = models.CharField(max_length=150, blank=True, default='', verbose_name=_("المديرية"))

    site_key = models.CharField(max_length=80, db_index=True, verbose_name=_("مفتاح المركز/الجهة"))
    center_code = models.CharField(max_length=60, blank=True, default='', verbose_name=_("رمز المركز"))
    center_name = models.CharField(max_length=220, blank=True, default='', verbose_name=_("اسم المركز الامتحاني"))

    envelope_code = models.CharField(max_length=80, db_index=True, verbose_name=_("رمز المظروف"))
    envelope_number = models.PositiveIntegerField(default=1, verbose_name=_("رقم المظروف داخل المركز"))
    seat_from = models.CharField(max_length=40, blank=True, default='', verbose_name=_("من رقم جلوس"))
    seat_to = models.CharField(max_length=40, blank=True, default='', verbose_name=_("إلى رقم جلوس"))
    sheets = models.PositiveIntegerField(default=0, verbose_name=_("عدد الأوراق"))

    status = models.CharField(
        max_length=25,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
        verbose_name=_("الحالة"),
    )
    elapsed_ms = models.PositiveIntegerField(default=0, verbose_name=_("زمن المعالجة (مللي ثانية)"))
    size_bytes = models.BigIntegerField(default=0, verbose_name=_("حجم الملف (بايت)"))
    artifact_rel_path = models.CharField(max_length=350, blank=True, default='', verbose_name=_("مسار ملف PDF للمظروف"))
    sha256_hex = models.CharField(max_length=64, blank=True, default='', verbose_name=_("بصمة التحقق SHA-256"))
    error_code = models.CharField(max_length=60, blank=True, default='', verbose_name=_("رمز الخطأ"))
    error_message = models.TextField(blank=True, default='', verbose_name=_("رسالة الخطأ"))

    class Meta:
        db_table = 'exams_direct_print_job_item'
        ordering = ['sequence', 'id']
        indexes = [
            models.Index(fields=['job', 'site_key', 'sequence'], name='dpji_job_site_seq_idx'),
            models.Index(fields=['job', 'status'], name='dpji_job_status_idx'),
            models.Index(fields=['job', 'governorate_id_val', 'directorate_id_val'], name='dpji_job_geo_idx'),
        ]
        constraints = [
            models.UniqueConstraint(fields=['job', 'envelope'], name='dpji_unique_job_envelope'),
        ]
        verbose_name = _('عنصر مظروف في مهمة طباعة')
        verbose_name_plural = _('عناصر المظاريف في مهام الطباعة')

    def __str__(self):
        return f"{self.envelope_code} ({self.get_status_display()})"
