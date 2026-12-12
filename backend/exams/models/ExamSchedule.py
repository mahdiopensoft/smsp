from datetime import datetime
from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _
from OpenSoftCoreV41.utils.abstract_models.ex_id_model import ExIdModel
from OpenSoftCoreV41.utils.abstract_models.soft_delete_model import SoftDeleteModel
from academic.utils.sync_validators import validate_unique_sync_field


class ExamSchedule(ExIdModel, SoftDeleteModel):
    """
    جدول الاختبارات الامتحانية (متوافق مع control.MinisterialExamSchedule).
    """
    name = models.CharField(max_length=255, blank=True, default='', verbose_name=_("اسم الجدول"))
    date = models.DateField(null=True, blank=True, verbose_name=_("تاريخ الاختبار"))
    exam_date_label = models.CharField(max_length=30, null=True, blank=True, verbose_name=_("نص تاريخ الاختبار"))
    duration = models.IntegerField(null=True, blank=True, verbose_name=_("مدة الاختبار (بالدقائق)"))
    isActive = models.BooleanField(default=True, verbose_name=_("مفعل"))

    academic_year = models.ForeignKey(
        'academic.AcademicYear',
        related_name='exam_schedules',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        verbose_name=_("السنة الدراسية"),
    )
    school_exam_period = models.ForeignKey(
        'academic.SchoolExamPeriod',
        related_name='exam_schedules',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        verbose_name=_("الفترة الامتحانية المدرسية"),
    )
    class_subject = models.ForeignKey(
        'academic.SchoolClassSubject',
        related_name='exam_schedules',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        verbose_name=_("مادة مسار الصف"),
    )
    school_subject = models.ForeignKey(
        'academic.SchoolSubject',
        related_name='exam_schedules',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name=_("المادة الدراسية المدرسية"),
    )
    control_id = models.BigIntegerField(null=True, blank=True, db_index=True, verbose_name=_("معرف الكنترول"))

    class Meta:
        verbose_name = _('جدول اختبار')
        verbose_name_plural = _('جداول الاختبارات')
        constraints = [
            models.UniqueConstraint(
                fields=['control_id'],
                condition=Q(is_deleted=False, control_id__isnull=False),
                name='unique_exam_schedule_control_id_no_deleted',
            ),
            models.UniqueConstraint(
                fields=['class_subject', 'academic_year'],
                condition=Q(is_deleted=False, class_subject__isnull=False, academic_year__isnull=False),
                name='unique_exam_schedule_class_subject_year_no_deleted',
            ),
        ]

    @property
    def exam_period_id(self):
        return self.school_exam_period_id

    @property
    def year_id(self):
        return self.academic_year_id

    @property
    def subject_id(self):
        return self.school_subject_id

    def save(self, *args, **kwargs):
        if self.class_subject_id and not self.school_subject_id:
            self.school_subject_id = self.class_subject.school_subject_id
        if not self.duration and self.school_exam_period_id:
            start_at = getattr(self.school_exam_period, 'start_at', None)
            end_at = getattr(self.school_exam_period, 'end_at', None)
            if start_at and end_at:
                dt_start = datetime.combine(datetime.today().date(), start_at)
                dt_end = datetime.combine(datetime.today().date(), end_at)
                diff = int((dt_end - dt_start).total_seconds() // 60)
                if diff > 0:
                    self.duration = diff
        if not self.duration:
            self.duration = 120
        if self.date and not self.exam_date_label:
            self.exam_date_label = self.date.isoformat()
        if not (self.name and self.name.strip()):
            parts = []
            if self.class_subject_id:
                parts.append(str(self.class_subject))
            elif self.school_subject_id:
                parts.append(str(self.school_subject))
            if self.exam_date_label:
                parts.append(self.exam_date_label)
            self.name = ' - '.join(parts) if parts else f"جدول اختبار"
        super().save(*args, **kwargs)

    def clean(self):
        super().clean()
        validate_unique_sync_field(self, 'control_id', _("معرف الكنترول مسجل مسبقاً لجدول اختبار آخر."))

    def __str__(self):
        return f"{self.name or self.id} - {self.date or self.exam_date_label or ''}"
