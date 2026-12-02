from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _
from OpenSoftCoreV41.utils.abstract_models.soft_delete_model import SoftDeleteModel


class ExamModelImportBatch(SoftDeleteModel):
    """
    Audit & chain-of-custody batch record for ready-made Exam Models imported from Excel.
    Supports separate files (e.g. 30 files), multi-sheet workbooks, or single-sheet model column,
    as well as incremental batch appends and safe pre-approval rollback.
    """
    class ImportModeChoices(models.TextChoices):
        SEPARATE_FILES = 'separate_files', _('ملفات منفصلة (ملف لكل نموذج)')
        MULTI_SHEET = 'multi_sheet', _('ملف واحد متعدد الكشوفات (شيت لكل نموذج)')
        SINGLE_SHEET_COLUMN = 'single_sheet_column', _('شيت واحد بعمود رقم النموذج')
        MINISTRY_PACKAGE = 'ministry_package', _('حزمة الوزارة (مجلد PATs أو ملف ZIP)')

    class StatusChoices(models.TextChoices):
        PREVIEWED = 'previewed', _('تم الفحص والمعاينة')
        COMMITTED = 'committed', _('تم الحفظ والاعتماد')
        ROLLED_BACK = 'rolled_back', _('تم التراجع والحذف')

    exam = models.ForeignKey(
        'exams.Exam',
        on_delete=models.CASCADE,
        related_name='import_batches',
        verbose_name=_("الاختبار")
    )
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='exam_model_import_batches',
        verbose_name=_("الموظف الرافع للدفعة")
    )
    import_mode = models.CharField(
        max_length=30,
        choices=ImportModeChoices.choices,
        default=ImportModeChoices.SEPARATE_FILES,
        verbose_name=_("نمط الاستيراد")
    )
    files_summary = models.JSONField(
        default=list,
        blank=True,
        verbose_name=_("ملخص الملفات والشيتات المرفوعة")
    )
    models_count = models.PositiveIntegerField(
        default=0,
        verbose_name=_("عدد النماذج في الدفعة")
    )
    total_questions_count = models.PositiveIntegerField(
        default=0,
        verbose_name=_("إجمالي الأسئلة في الدفعة")
    )
    validation_report = models.JSONField(
        default=dict,
        blank=True,
        verbose_name=_("تقرير الفحص والتدقيق المسبق")
    )
    status = models.CharField(
        max_length=20,
        choices=StatusChoices.choices,
        default=StatusChoices.COMMITTED,
        db_index=True,
        verbose_name=_("حالة الدفعة")
    )

    class Meta:
        ordering = ['-created_at']
        verbose_name = _('دفعة استيراد نماذج جاهزة')
        verbose_name_plural = _('دفعات استيراد النماذج الجاهزة')

    def __str__(self):
        return f"Batch #{self.id} for Exam #{self.exam_id} ({self.models_count} models, {self.status})"
