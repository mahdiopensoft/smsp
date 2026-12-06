from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _
from OpenSoftCoreV41.utils.abstract_models.soft_delete_model import SoftDeleteModel


class PrintReprintLog(SoftDeleteModel):
    """
    سجل التدقيق الأمني لإعادة طباعة الأوراق التالفة أو المظاريف في المطبعة السرية.
    """

    class DocumentType(models.TextChoices):
        QUESTION_PAPER = 'question_paper', _('ورقة أسئلة')
        OMR_SHEET = 'omr_sheet', _('ورقة إجابة (OMR)')
        ENVELOPE_LABEL = 'envelope_label', _('ملصق مظروف')
        FULL_ENVELOPE = 'full_envelope', _('مظروف كامل')

    class Reason(models.TextChoices):
        PAPER_JAM = 'paper_jam', _('انحشار ورق في الطابعة')
        INK_SMUDGE = 'ink_smudge', _('تلطخ حبر أو ضعف جودة')
        DAMAGED = 'damaged', _('تلف أو تمزق أثناء التغليف')
        MISSING = 'missing', _('نقص ورقة عند الجرد')
        DATA_CORRECTION = 'data_correction', _('تحديث بيانات طالب أو مركز')
        OTHER = 'other', _('سبب آخر')

    exam = models.ForeignKey(
        'exams.Exam',
        on_delete=models.CASCADE,
        related_name='print_reprint_logs',
        verbose_name=_("الاختبار"),
    )
    envelope = models.ForeignKey(
        'exams.ExamPrintEnvelope',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='reprint_logs',
        verbose_name=_("المظروف"),
    )
    registration = models.ForeignKey(
        'exams.StudentExamRegistration',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='reprint_logs',
        verbose_name=_("تسجيل الطالب (لورقة فردية)"),
    )
    document_type = models.CharField(
        max_length=25,
        choices=DocumentType.choices,
        default=DocumentType.OMR_SHEET,
        verbose_name=_("نوع الوثيقة"),
    )
    reason = models.CharField(
        max_length=25,
        choices=Reason.choices,
        default=Reason.DAMAGED,
        verbose_name=_("سبب إعادة الطباعة"),
    )
    notes = models.TextField(blank=True, default='', verbose_name=_("ملاحظات إضافية"))
    copies_count = models.PositiveIntegerField(default=1, verbose_name=_("عدد النسخ المعاد طباعتها"))
    reprinted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='exam_reprint_logs',
        verbose_name=_("أعيدت طباعتها بواسطة"),
    )

    class Meta:
        db_table = 'exams_print_reprint_log'
        ordering = ['-created_at', '-id']
        verbose_name = _('سجل إعادة طباعة')
        verbose_name_plural = _('سجلات إعادة الطباعة للتالف')

    def __str__(self):
        return f"Reprint #{self.id} — Exam {self.exam_id} ({self.get_document_type_display()})"
