from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _
from OpenSoftCoreV41.utils.abstract_models.soft_delete_model import SoftDeleteModel


class PrinterDevice(SoftDeleteModel):
    """
    تعريف طابعة شبكية أو محلية معتمدة في مركز الطباعة السرية للإرسال المباشر (Direct Spooling)
    بدون المرور بنافذة طباعة المتصفح.
    """

    class ConnectionType(models.TextChoices):
        RAW_9100 = 'raw_9100', _('اتصال شبكي صناعي مباشر (TCP Raw / JetDirect Port 9100)')
        IPP = 'ipp', _('بروتوكول الطباعة الشبكي القياسي (IPP / Port 631)')
        OS_SPOOLER = 'os_spooler', _('طابور طابعات نظام التشغيل المحلي (Windows / CUPS)')

    class DefaultTrack(models.TextChoices):
        ALL = 'all', _('جميع المسارات (أسئلة + OMR + أغلفة)')
        QUESTIONS = 'questions', _('أوراق الأسئلة (A3 / A4)')
        OMR_SHEETS = 'omr_sheets', _('أوراق التظليل (OMR — A5 / A4)')
        ENVELOPE_COVERS = 'envelope_covers', _('أغلفة المظاريف وكشوف التسليم')

    class DuplexMode(models.TextChoices):
        SIMPLEX = 'simplex', _('وجه واحد (Simplex)')
        DUPLEX_LONG = 'duplex_long', _('وجهان — حافة طويلة (Duplex Long-Edge)')
        DUPLEX_SHORT = 'duplex_short', _('وجهان — حافة قصيرة (Duplex Short-Edge / A3 مطوي)')

    class HealthStatus(models.TextChoices):
        UNKNOWN = 'unknown', _('غير مفحوصة')
        ONLINE = 'online', _('متصلة وجاهزة')
        BUSY = 'busy', _('مشغولة بالطباعة')
        OFFLINE = 'offline', _('غير متصلة / تعذّر الوصول')
        ERROR = 'error', _('تنبيه / عطل في الطابعة')

    name = models.CharField(max_length=150, verbose_name=_("اسم الطابعة"))
    location = models.CharField(max_length=150, blank=True, default='', verbose_name=_("موقع الطابعة / القاعة"))
    connection_type = models.CharField(
        max_length=20,
        choices=ConnectionType.choices,
        default=ConnectionType.RAW_9100,
        db_index=True,
        verbose_name=_("نوع الاتصال"),
    )

    host = models.CharField(max_length=255, blank=True, default='', verbose_name=_("عنوان IP أو اسم المضيف (Host)"))
    port = models.PositiveIntegerField(default=9100, verbose_name=_("رقم المنفذ (Port)"))
    ipp_resource_path = models.CharField(
        max_length=200,
        blank=True,
        default='/ipp/print',
        verbose_name=_("مسار مورد IPP"),
    )
    os_printer_name = models.CharField(
        max_length=255,
        blank=True,
        default='',
        verbose_name=_("اسم الطابعة في نظام التشغيل"),
    )

    supported_paper_sizes = models.JSONField(
        default=list,
        blank=True,
        verbose_name=_("مقاسات الورق المدعومة (A3, A4, A5)"),
    )
    default_track = models.CharField(
        max_length=25,
        choices=DefaultTrack.choices,
        default=DefaultTrack.ALL,
        verbose_name=_("المسار المفضّل للطابعة"),
    )
    duplex_mode = models.CharField(
        max_length=20,
        choices=DuplexMode.choices,
        default=DuplexMode.SIMPLEX,
        verbose_name=_("وضع الطباعة على الوجهين"),
    )
    use_pjl_headers = models.BooleanField(
        default=True,
        verbose_name=_("تضمين أوامر PJL الصناعية (تحديد المقاس والنسخ)"),
    )
    enable_job_offset = models.BooleanField(
        default=True,
        verbose_name=_("إزاحة رزمة كل مظروف تلقائياً في درج الخروج (Job Offset)"),
    )
    timeout_seconds = models.PositiveIntegerField(default=30, verbose_name=_("مهلة الاتصال بالثواني"))

    is_default = models.BooleanField(default=False, db_index=True, verbose_name=_("الطابعة الافتراضية؟"))
    is_active = models.BooleanField(default=True, db_index=True, verbose_name=_("مفعّلة؟"))

    last_status = models.CharField(
        max_length=20,
        choices=HealthStatus.choices,
        default=HealthStatus.UNKNOWN,
        verbose_name=_("آخر حالة فحص"),
    )
    last_status_message = models.CharField(max_length=300, blank=True, default='', verbose_name=_("رسالة آخر فحص"))
    last_checked_at = models.DateTimeField(null=True, blank=True, verbose_name=_("وقت آخر فحص"))
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='created_printer_devices',
        verbose_name=_("أُنشئت بواسطة"),
    )

    class Meta:
        db_table = 'exams_printer_device'
        ordering = ['-is_default', '-is_active', 'name']
        verbose_name = _('طابعة طباعة مباشرة')
        verbose_name_plural = _('طابعات الطباعة المباشرة')
        constraints = [
            models.UniqueConstraint(
                fields=['name'],
                condition=models.Q(is_deleted=False),
                name='unique_active_exams_printer_device_name',
            ),
        ]

    def __str__(self):
        target = self.os_printer_name if self.connection_type == self.ConnectionType.OS_SPOOLER else f"{self.host}:{self.port}"
        return f"{self.name} ({target})"
