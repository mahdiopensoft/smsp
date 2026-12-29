from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _
from OpenSoftCoreV41.utils.abstract_models.soft_delete_model import SoftDeleteModel


class ExamPrintEnvelope(SoftDeleteModel):
    """
    المظروف الامتحاني الرسمي الناتج عن محرك توزيع المظاريف.
    يمثل وحدة الطباعة والتغليف والتسليم والتتبع بالـ QR للمطبعة السرية.
    """

    class Status(models.TextChoices):
        PLANNED = 'planned', _('مُخطّط وجاهز للطباعة')
        PRINTING = 'printing', _('قيد الطباعة')
        PRINTED = 'printed', _('تمت الطباعة')
        VERIFIED_SEALED = 'verified_sealed', _('مُراجع ومُغلّف ومختوم')
        DISPATCHED = 'dispatched', _('تم التسليم للمركز')
        RECEIVED_FOR_GRADING = 'received_for_grading', _('تم الاستلام للتصحيح')
        SCANNING = 'scanning', _('قيد المسح الآلي')
        SCANNED = 'scanned', _('مكتمل المسح')
        GRADING = 'grading', _('قيد التصحيح الآلي')
        GRADED = 'graded', _('تم التصحيح')
        GRADING_APPROVED = 'grading_approved', _('معتمد للتدقيق')
        REVIEW_APPROVED = 'review_approved', _('تم اعتماد التدقيق')

    class DocumentStream(models.TextChoices):
        QUESTIONS = 'questions', _('أوراق الأسئلة')
        OMR_SHEETS = 'omr_sheets', _('أوراق الإجابة (OMR)')
        COMBINED = 'combined', _('حزمة مدمجة (أسئلة + تظليل)')

    exam = models.ForeignKey(
        'exams.Exam',
        on_delete=models.CASCADE,
        related_name='print_envelopes',
        verbose_name=_("الاختبار"),
    )
    print_order = models.ForeignKey(
        'omr.OMRPrintOrder',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='envelopes',
        verbose_name=_("أمر الطباعة"),
    )
    settings_profile = models.ForeignKey(
        'exams.PrintSettingsProfile',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='generated_envelopes',
        verbose_name=_("ملف الإعدادات المستخدم"),
    )
    governorate = models.ForeignKey(
        'common.Governorate',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='exam_print_envelopes',
        verbose_name=_("المحافظة"),
    )
    directorate = models.ForeignKey(
        'common.Directorate',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='exam_print_envelopes',
        verbose_name=_("المديرية"),
    )
    exam_center = models.ForeignKey(
        'academic.ExamCenter',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='exam_print_envelopes',
        verbose_name=_("المركز الامتحاني"),
    )
    committee = models.ForeignKey(
        'academic.ExamCommittee',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='exam_print_envelopes',
        verbose_name=_("اللجنة"),
    )
    organization = models.ForeignKey(
        'common.Organization',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='exam_print_envelopes',
        verbose_name=_("المدرسة (في حال عدم وجود مركز)"),
    )

    envelope_number = models.PositiveIntegerField(verbose_name=_("رقم المظروف"))
    total_envelopes_in_center = models.PositiveIntegerField(default=1, verbose_name=_("إجمالي مظاريف المركز"))
    global_sequence = models.PositiveIntegerField(default=1, db_index=True, verbose_name=_("الترتيب العام للطباعة"))
    envelope_code = models.CharField(max_length=80, db_index=True, verbose_name=_("رمز المظروف (QR)"))
    document_stream = models.CharField(
        max_length=20,
        choices=DocumentStream.choices,
        default=DocumentStream.COMBINED,
        verbose_name=_("نوع محتوى المظروف"),
    )

    seat_from = models.CharField(max_length=50, blank=True, default='', verbose_name=_("من رقم جلوس"))
    seat_to = models.CharField(max_length=50, blank=True, default='', verbose_name=_("إلى رقم جلوس"))
    serial_from = models.PositiveIntegerField(default=1, verbose_name=_("من تسلسلي عام"))
    serial_to = models.PositiveIntegerField(default=1, verbose_name=_("إلى تسلسلي عام"))
    students_count = models.PositiveIntegerField(default=0, verbose_name=_("عدد الأوراق الأساسية"))
    reserve_count = models.PositiveIntegerField(default=0, verbose_name=_("عدد أوراق الاحتياط"))
    total_sheets = models.PositiveIntegerField(default=0, verbose_name=_("إجمالي أوراق المظروف"))

    models_summary = models.JSONField(default=dict, blank=True, verbose_name=_("توزيع النماذج داخل المظروف"))
    committees_summary = models.JSONField(default=list, blank=True, verbose_name=_("اللجان المشمولة"))
    schools_summary = models.JSONField(default=list, blank=True, verbose_name=_("المدارس المشمولة"))

    pause_after_print = models.BooleanField(
        default=False,
        verbose_name=_("إيقاف الطباعة بعد هذا المظروف؟"),
    )
    pause_reason = models.CharField(
        max_length=120,
        blank=True,
        default='',
        verbose_name=_("سبب نقطة التوقف (نهاية مركز / نهاية مظروف / نهاية مديرية)"),
    )
    status = models.CharField(
        max_length=25,
        choices=Status.choices,
        default=Status.PLANNED,
        db_index=True,
        verbose_name=_("حالة المظروف"),
    )

    print_count = models.PositiveIntegerField(default=0, verbose_name=_("عدد مرات الطباعة"))
    questions_printed = models.BooleanField(default=False, verbose_name=_("طُبعت أوراق الأسئلة"))
    omr_printed = models.BooleanField(default=False, verbose_name=_("طُبعت أوراق التظليل (OMR)"))
    label_printed = models.BooleanField(default=False, verbose_name=_("طُبع ملصق المظروف"))
    printed_at = models.DateTimeField(null=True, blank=True, verbose_name=_("وقت الطباعة"))
    printed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='printed_exam_envelopes',
        verbose_name=_("طُبع بواسطة"),
    )
    sealed_at = models.DateTimeField(null=True, blank=True, verbose_name=_("وقت التغليف والختم"))
    sealed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='sealed_exam_envelopes',
        verbose_name=_("غُلّف بواسطة"),
    )

    # ── تتبّع عودة المظروف للاستلام والتصحيح ──
    received_at = models.DateTimeField(null=True, blank=True, verbose_name=_("وقت الاستلام للتصحيح"))
    received_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='received_exam_envelopes',
        verbose_name=_("استُلم للتصحيح بواسطة"),
    )
    received_sheets_count = models.PositiveIntegerField(
        null=True,
        blank=True,
        verbose_name=_("عدد الأوراق المستلمة فعلياً"),
    )
    absent_count = models.PositiveIntegerField(default=0, verbose_name=_("عدد الغائبين المسجل"))
    damaged_count = models.PositiveIntegerField(default=0, verbose_name=_("عدد الأوراق التالفة/غير المستخدمة"))
    receipt_notes = models.TextField(blank=True, default='', verbose_name=_("ملاحظات الاستلام"))

    # ── بوابة اعتماد التصحيح قبل الإحالة إلى المراجعة والتدقيق ──
    grading_approved_at = models.DateTimeField(null=True, blank=True, verbose_name=_("وقت اعتماد التصحيح"))
    grading_approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='grading_approved_envelopes',
        verbose_name=_("اعتُمد التصحيح بواسطة"),
    )
    grading_approval_notes = models.TextField(blank=True, default='', verbose_name=_("ملاحظات اعتماد التصحيح"))

    # ── بوابة اعتماد المراجعة والتدقيق قبل الإحالة إلى كشف الدرجات والرصد ──
    review_approved_at = models.DateTimeField(null=True, blank=True, verbose_name=_("وقت اعتماد تدقيق المظروف"))
    review_approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='review_approved_envelopes',
        verbose_name=_("اعتمد تدقيق المظروف بواسطة"),
    )
    review_approval_notes = models.TextField(blank=True, default='', verbose_name=_("ملاحظات اعتماد التدقيق"))
    center_review_approved_at = models.DateTimeField(null=True, blank=True, verbose_name=_("وقت اعتماد المركز للرصد"))
    center_review_approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='center_review_approved_envelopes',
        verbose_name=_("اعتمد المركز للرصد بواسطة"),
    )

    class Meta:
        db_table = 'exams_print_envelope'
        ordering = ['exam_id', 'global_sequence', 'envelope_number']
        verbose_name = _('مظروف طباعة امتحاني')
        verbose_name_plural = _('مظاريف الطباعة الامتحانية')

    def __str__(self):
        center_lbl = self.exam_center.code if self.exam_center_id and self.exam_center else (self.organization_id or 'عام')
        return f"{self.envelope_code} (مركز {center_lbl} — مظروف {self.envelope_number}/{self.total_envelopes_in_center})"
