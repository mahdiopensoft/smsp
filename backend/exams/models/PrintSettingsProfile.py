from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _
from OpenSoftCoreV41.utils.abstract_models.soft_delete_model import SoftDeleteModel


class PrintSettingsProfile(SoftDeleteModel):
    """
    ملف الإعدادات الديناميكية للطباعة وتوزيع المظاريف.
    يدعم:
    - ملفات إعدادات عامة قابلة لإعادة الاستخدام (أحدها افتراضي للنظام).
    - تخصيص اختياري مرتبط باختبار محدد (exam OneToOne).
    """

    class ScopeMode(models.TextChoices):
        ALL = 'all', _('عام (للمسارين معاً)')
        BANK_GENERATED = 'bank_generated', _('الاختبارات المولّدة من بنك الأسئلة')
        IMPORTED_MODELS = 'imported_models', _('النماذج الجاهزة المرفوعة (Excel)')

    class PackingStrategy(models.TextChoices):
        FIXED_CAPACITY = 'fixed_capacity', _('سعة ثابتة للمظروف (مثلاً 110 ورقة)')
        BY_COMMITTEE = 'by_committee', _('مظروف مستقل لكل لجنة')
        HYBRID = 'hybrid', _('حسب اللجنة (مع التقسيم عند تجاوز السعة)')

    class EnvelopeCoverTiming(models.TextChoices):
        AFTER_EACH_ENVELOPE = 'after_each_envelope', _('بعد نهاية كل مظروف')
        BEFORE_EACH_ENVELOPE = 'before_each_envelope', _('قبل بداية كل مظروف')
        SEPARATE_FILE = 'separate_file', _('في ملف ملصقات مستقل')
        BOTH = 'both', _('غلاف داخل التدفق + ملف ملصقات مستقل')

    class CenterBoundaryMode(models.TextChoices):
        PAUSE_AT_EACH_CENTER = 'pause_at_each_center', _('إيقاف الطباعة عند نهاية كل مركز امتحاني')
        PAUSE_AT_EACH_ENVELOPE = 'pause_at_each_envelope', _('إيقاف الطباعة عند نهاية كل مظروف')
        PAUSE_AT_EACH_DIRECTORATE = 'pause_at_each_directorate', _('إيقاف الطباعة عند نهاية كل مديرية')
        CONTINUOUS_WITH_SEPARATOR = 'continuous_with_separator', _('طباعة متتالية مع ورقة فاصلة بين المراكز')

    class RemainderPolicy(models.TextChoices):
        SEPARATE_ENVELOPE = 'separate_envelope', _('مظروف مستقل للباقي')
        MERGE_IF_SMALL = 'merge_if_small', _('دمج الباقي الصغير مع المظروف السابق')
        BALANCED_SPLIT = 'balanced_split', _('تقسيم متوازن بين مظاريف المركز')

    class ReserveMode(models.TextChoices):
        NONE = 'none', _('بدون أوراق احتياط')
        FIXED_PER_ENVELOPE = 'fixed_per_envelope', _('عدد ثابت لكل مظروف')
        PERCENT_PER_ENVELOPE = 'percent_per_envelope', _('نسبة مئوية لكل مظروف')
        FIXED_PER_CENTER = 'fixed_per_center', _('عدد ثابت لكل مركز امتحاني')

    class EnvelopeNumberingMode(models.TextChoices):
        PER_CENTER = 'per_center', _('يبدأ من 1 داخل كل مركز امتحاني')
        PER_GOVERNORATE = 'per_governorate', _('تسلسلي على مستوى المحافظة')
        GLOBAL = 'global', _('تسلسلي عام على مستوى الجمهورية')

    class SheetOrder(models.TextChoices):
        ASCENDING = 'ascending', _('تصاعدي (من 1 إلى نهاية المظروف)')
        DESCENDING = 'descending', _('عكسي (من الأخير إلى 1 — للمطابع السريعة)')

    class QuestionPaperLayout(models.TextChoices):
        A3_TWO_COL = 'a3', _('A3 عريض (عمودين — معيار الوزارة)')
        A4_TWO_COL = 'a4_two_col', _('A4 عمودين')
        A4_ONE_COL = 'a4', _('A4 عمود واحد قياسي')

    class DocumentBundlingMode(models.TextChoices):
        SEPARATE_STREAMS = 'separate_streams', _('مظاريف الأسئلة مستقلة عن مظاريف التظليل (OMR)')
        INTERLEAVED_PER_ENVELOPE = 'interleaved_per_envelope', _('الأسئلة + التظليل معاً لكل مظروف')

    # ── الهوية والنطاق ──────────────────────────────────────────
    name = models.CharField(max_length=160, verbose_name=_("اسم ملف الإعدادات"))
    description = models.TextField(blank=True, default='', verbose_name=_("وصف مختصر"))
    scope_mode = models.CharField(
        max_length=30,
        choices=ScopeMode.choices,
        default=ScopeMode.ALL,
        db_index=True,
        verbose_name=_("نطاق التطبيق"),
    )
    is_default = models.BooleanField(default=False, db_index=True, verbose_name=_("الإعداد الافتراضي"))
    exam = models.OneToOneField(
        'exams.Exam',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='print_settings_override',
        verbose_name=_("تخصيص لاختبار محدد"),
    )
    source_profile = models.ForeignKey(
        'self',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='derived_exam_overrides',
        verbose_name=_("ملف الإعداد الأساسي المنسوخ منه"),
    )

    # ── 1. سياسة المظاريف والتقسيم والتوقف ───────────────────────
    packing_strategy = models.CharField(
        max_length=30,
        choices=PackingStrategy.choices,
        default=PackingStrategy.FIXED_CAPACITY,
        verbose_name=_("معيار تقسيم المظاريف"),
    )
    envelope_capacity = models.PositiveIntegerField(
        default=110,
        verbose_name=_("سعة المظروف (عدد الأوراق/الطلاب)"),
    )
    envelope_cover_timing = models.CharField(
        max_length=30,
        choices=EnvelopeCoverTiming.choices,
        default=EnvelopeCoverTiming.AFTER_EACH_ENVELOPE,
        verbose_name=_("توقيت طباعة غلاف/ملصق المظروف"),
    )
    center_boundary_mode = models.CharField(
        max_length=35,
        choices=CenterBoundaryMode.choices,
        default=CenterBoundaryMode.PAUSE_AT_EACH_CENTER,
        verbose_name=_("سلوك الطباعة بين المراكز والمظاريف"),
    )
    remainder_policy = models.CharField(
        max_length=30,
        choices=RemainderPolicy.choices,
        default=RemainderPolicy.SEPARATE_ENVELOPE,
        verbose_name=_("سياسة بقايا المظروف الأخير"),
    )
    remainder_merge_threshold = models.PositiveIntegerField(
        default=10,
        verbose_name=_("الحد الأقصى لدمج الباقي الصغير"),
    )
    reserve_mode = models.CharField(
        max_length=30,
        choices=ReserveMode.choices,
        default=ReserveMode.FIXED_PER_ENVELOPE,
        verbose_name=_("سياسة أوراق الاحتياط"),
    )
    reserve_value = models.PositiveIntegerField(
        default=2,
        verbose_name=_("قيمة الاحتياط (عدد أو نسبة %)"),
    )
    reserve_counted_inside_capacity = models.BooleanField(
        default=False,
        verbose_name=_("احتساب الاحتياط ضمن سعة المظروف"),
    )
    envelope_numbering_mode = models.CharField(
        max_length=30,
        choices=EnvelopeNumberingMode.choices,
        default=EnvelopeNumberingMode.PER_CENTER,
        verbose_name=_("ترقيم المظاريف"),
    )
    sheet_order = models.CharField(
        max_length=20,
        choices=SheetOrder.choices,
        default=SheetOrder.ASCENDING,
        verbose_name=_("ترتيب خروج الأوراق"),
    )

    # ── 2. إعدادات ورقة الأسئلة ──────────────────────────────────
    question_paper_layout = models.CharField(
        max_length=20,
        choices=QuestionPaperLayout.choices,
        default=QuestionPaperLayout.A3_TWO_COL,
        verbose_name=_("مقاس ورقة الأسئلة"),
    )
    export_dpi = models.PositiveIntegerField(default=600, verbose_name=_("دقة التصدير (DPI)"))
    personalize_question_paper = models.BooleanField(
        default=True,
        verbose_name=_("تخصيص ورقة الأسئلة باسم ورقم جلوس كل طالب"),
    )
    question_language_mode = models.CharField(
        max_length=10,
        default='auto',
        verbose_name=_("لغة ورقة الأسئلة (auto/ar/en)"),
    )
    show_watermark = models.BooleanField(default=True, verbose_name=_("إظهار العلامة المائية"))
    watermark_text = models.CharField(
        max_length=120,
        blank=True,
        default='سري للغاية — وزارة التربية والتعليم والبحث العلمي',
        verbose_name=_("نص العلامة المائية"),
    )
    watermark_opacity = models.FloatField(default=0.21, verbose_name=_("شفافية العلامة المائية"))
    show_question_qr = models.BooleanField(default=True, verbose_name=_("إظهار QR التتبع على ورقة الأسئلة"))

    # ── 3. إعدادات ورقة الإجابة والتظليل (OMR) ────────────────────
    omr_sheet_size = models.CharField(max_length=10, default='A5', verbose_name=_("مقاس ورقة الإجابة (A5/A4)"))
    omr_template_mode = models.CharField(
        max_length=20,
        default='auto',
        verbose_name=_("اختيار قالب OMR (auto/manual)"),
    )
    omr_template_id = models.IntegerField(null=True, blank=True, verbose_name=_("معرّف قالب OMR اليدوي"))
    show_student_photo = models.BooleanField(default=True, verbose_name=_("إظهار صورة الطالب على ورقة OMR"))
    show_attendance_bubbles = models.BooleanField(default=True, verbose_name=_("إظهار دوائر الغياب والغش"))
    omr_qr_pattern = models.CharField(
        max_length=100,
        default='{subject}P.{model}N{serial}',
        verbose_name=_("صيغة QR ورقة الإجابة"),
    )

    # ── 4. المخرجات والملصقات والفواصل ───────────────────────────
    document_bundling_mode = models.CharField(
        max_length=35,
        choices=DocumentBundlingMode.choices,
        default=DocumentBundlingMode.SEPARATE_STREAMS,
        verbose_name=_("تجميع أوراق الأسئلة مع التظليل"),
    )
    include_envelope_label = models.BooleanField(default=True, verbose_name=_("توليد ملصق غلاف المظروف"))
    envelope_label_size = models.CharField(max_length=10, default='A5', verbose_name=_("مقاس ملصق المظروف (A5/A4)"))
    include_separator_sheet = models.BooleanField(default=True, verbose_name=_("إدراج ورقة فاصلة بين المراكز والمظاريف"))
    include_center_manifest = models.BooleanField(default=True, verbose_name=_("توليد كشف تسليم واستلام المركز"))

    # ── 5. الحوكمة والأمان وإعادة الطباعة والترويسة ────────────────
    require_reprint_reason = models.BooleanField(default=True, verbose_name=_("إلزامية ذكر سبب إعادة الطباعة"))
    mark_reprinted_sheets = models.BooleanField(default=True, verbose_name=_("وسم الأوراق المعاد طباعتها (نسخة بديلة)"))
    batch_chunk_size = models.PositiveIntegerField(default=150, verbose_name=_("الحد الأقصى للدفعة التقنية"))
    header_line_1 = models.CharField(max_length=160, default='الجمهورية اليمنية', verbose_name=_("سطر الترويسة 1"))
    header_line_2 = models.CharField(
        max_length=180,
        default='وزارة التربية والتعليم والبحث العلمي',
        verbose_name=_("سطر الترويسة 2"),
    )
    header_line_3 = models.CharField(
        max_length=180,
        default='اللجنة العليا للاختبارات — لجنة المطبعة السرية المركزية',
        verbose_name=_("سطر الترويسة 3"),
    )
    extra_config = models.JSONField(default=dict, blank=True, verbose_name=_("إعدادات إضافية"))
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='created_print_profiles',
        verbose_name=_("أنشئ بواسطة"),
    )

    class Meta:
        db_table = 'exams_print_settings_profile'
        ordering = ['-is_default', '-id']
        verbose_name = _('ملف إعدادات الطباعة والمظاريف')
        verbose_name_plural = _('ملفات إعدادات الطباعة والمظاريف')

    def __str__(self):
        tag = f" [اختبار #{self.exam_id}]" if self.exam_id else (" [افتراضي]" if self.is_default else "")
        return f"{self.name}{tag} ({self.envelope_capacity}/مظروف)"
