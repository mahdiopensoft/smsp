from django.db import models
from django.db.models import F, Q
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, MaxValueValidator
from django.utils.translation import gettext_lazy as _
from academic.models.common.BaseSyncModel import BaseSyncModel
from academic.utils.sync_validators import validate_unique_sync_field


class SchoolClassSubject(BaseSyncModel):
    class_track = models.ForeignKey(
        'academic.SchoolClassTrack',
        related_name='class_subjects',
        on_delete=models.CASCADE,
        verbose_name=_("مسار الصف المدرسي")
    )
    subject = models.ForeignKey(
        'academic.UniversitySubject',
        related_name='class_subjects',
        on_delete=models.CASCADE,
        verbose_name=_("المادة (تاريخي)"),
        null=True,
        blank=True
    )
    school_subject = models.ForeignKey(
        'academic.SchoolSubject',
        related_name='class_subjects',
        on_delete=models.CASCADE,
        verbose_name=_("المادة الدراسية المدرسية"),
        null=True,
        blank=True
    )
    min_score = models.PositiveIntegerField(
        null=True,
        blank=True,
        validators=[MinValueValidator(0), MaxValueValidator(500)],
        verbose_name=_("درجة الصغرى (الرسوب)")
    )
    max_score = models.PositiveIntegerField(
        null=True,
        blank=True,
        validators=[MinValueValidator(1), MaxValueValidator(500)],
        verbose_name=_("الدرجة الكبرى")
    )
    added_to_total = models.BooleanField(default=True, verbose_name=_("مضاف إلى المجموع"))
    optional = models.BooleanField(default=False, verbose_name=_("اختياري"))
    is_core_subject = models.BooleanField(
        default=False,
        db_index=True,
        verbose_name=_("مادة رسوب كلي"),
        help_text=_("إذا رسب الطالب في هذه المادة، يعيد السنة ولا يُسمح له بالتكميلي.")
    )
    priority_weight = models.PositiveSmallIntegerField(
        default=1,
        validators=[MinValueValidator(1), MaxValueValidator(100)],
        verbose_name=_("وزن الأولوية للرأفة"),
        help_text=_("يُستخدم للمفاضلة بين المواد عند توزيع درجات الرأفة (الأعلى وزناً يوزع له أولاً).")
    )
    marks_system = models.ForeignKey(
        'academic.SchoolMarksSystem',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='class_subjects',
        verbose_name=_("نظام الدرجات المدرسي"),
    )
    grading_system = models.ForeignKey(
        'academic.UniversityGradingSystem',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='school_class_subjects',
        verbose_name=_("نظام الدرجات (تاريخي)")
    )
    marks_system_control_id = models.BigIntegerField(
        null=True,
        blank=True,
        db_index=True,
        verbose_name=_("معرف نظام الدرجات بالكنترول")
    )
    requires_double_entry = models.BooleanField(
        null=True,
        blank=True,
        default=None,
        verbose_name=_("يتطلب إدخال مزدوج"),
        help_text=_("إذا تُرك فارغاً، يتم وراثة القيمة تلقائياً من نظام الدرجات المرتبط.")
    )
    is_active = models.BooleanField(default=True, db_index=True, verbose_name=_("نشط"))
    note = models.TextField(max_length=250, null=True, blank=True, verbose_name=_("الملاحظة"))
    control_id = models.BigIntegerField(
        null=True,
        blank=True,
        db_index=True,
        validators=[MinValueValidator(1)],
        verbose_name=_("معرف الكنترول"),
    )

    class Meta:
        db_table = 'schools_class_subject'
        verbose_name = _("مادة مسار الصف المدرسي")
        verbose_name_plural = _("مواد مسارات الصفوف المدرسية")
        ordering = ['class_track', 'school_subject', 'id']
        constraints = [
            models.UniqueConstraint(
                fields=['class_track', 'subject'],
                condition=models.Q(is_deleted=False, subject__isnull=False),
                name='unique_school_class_track_subject_integrity',
            ),
            models.UniqueConstraint(
                fields=['class_track', 'school_subject'],
                condition=models.Q(is_deleted=False, school_subject__isnull=False),
                name='unique_active_school_class_track_school_subject',
            ),
            models.UniqueConstraint(
                fields=['control_id'],
                condition=models.Q(is_deleted=False, control_id__isnull=False),
                name='unique_school_class_subject_control_id_no_deleted',
            ),
            models.CheckConstraint(
                condition=Q(min_score__isnull=True) | Q(max_score__isnull=True) | Q(min_score__lt=F('max_score')),
                name='check_school_class_subject_min_lt_max',
            ),
        ]

    def clean(self):
        super().clean()
        if isinstance(self.note, str):
            self.note = self.note.strip() or None
        if self.note and len(self.note) > 250:
            raise ValidationError({'note': _("الملاحظة يجب ألا تتجاوز 250 حرفاً.")})
        if self.control_id is not None and self.control_id < 1:
            raise ValidationError({'control_id': _("معرف الكنترول يجب أن يكون رقماً موجباً أكبر من الصفر.")})
        if self.priority_weight is not None and (self.priority_weight < 1 or self.priority_weight > 100):
            raise ValidationError({'priority_weight': _("وزن الأولوية يجب أن يكون بين 1 و 100.")})

        validate_unique_sync_field(self, 'control_id', _("معرف الكنترول مسجل مسبقاً لمادة مسار صف أخرى."))

        if not self.school_subject_id and not self.subject_id:
            raise ValidationError({'school_subject': _("يجب تحديد المادة الدراسية لمسار الصف.")})

        if self.class_track_id and self.school_subject_id:
            qs = SchoolClassSubject.objects.filter(
                class_track_id=self.class_track_id,
                school_subject_id=self.school_subject_id,
                is_deleted=False,
            )
            if self.pk:
                qs = qs.exclude(pk=self.pk)
            if qs.exists():
                raise ValidationError({'school_subject': _("هذه المادة مضافة مسبقاً لمسار هذا الصف.")})

        if self.class_track_id and self.subject_id:
            qs_legacy = SchoolClassSubject.objects.filter(
                class_track_id=self.class_track_id,
                subject_id=self.subject_id,
                is_deleted=False,
            )
            if self.pk:
                qs_legacy = qs_legacy.exclude(pk=self.pk)
            if qs_legacy.exists():
                raise ValidationError({'subject': _("هذه المادة مضافة مسبقاً لمسار هذا الصف.")})

        if self.min_score is not None and self.max_score is not None and self.min_score >= self.max_score:
            raise ValidationError({'min_score': _("الدرجة الصغرى يجب أن تكون أقل من الدرجة الكبرى.")})

    @property
    def active(self):
        return self.is_active

    @property
    def fk_class_track_id(self):
        return self.class_track_id

    @property
    def fk_subject_id(self):
        return self.school_subject_id or self.subject_id

    @property
    def fk_marks_system(self):
        return self.marks_system or self.grading_system

    @property
    def is_double_entry_required(self) -> bool:
        if self.requires_double_entry is not None:
            return bool(self.requires_double_entry)
        if self.marks_system_id and self.marks_system:
            return bool(self.marks_system.requires_double_entry)
        return True

    @property
    def full_name(self):
        subj_name = self.school_subject.name_ar if self.school_subject else (self.subject.name_ar if self.subject else "")
        class_track_name = getattr(self.class_track, 'full_name', '') if self.class_track else ''
        if class_track_name and subj_name:
            return f"{subj_name} - {class_track_name}"
        return subj_name or class_track_name

    @property
    def sync_key(self):
        ct_key = getattr(self.class_track, 'sync_key', None) if self.class_track else None
        subj_code = getattr(self.school_subject, 'subject_code', None) if self.school_subject else None
        if ct_key and subj_code:
            return f"{ct_key}__{subj_code}"
        return None

    def __str__(self):
        subj_name = self.school_subject.name_ar if self.school_subject else (self.subject.name_ar if self.subject else "")
        return f"{self.class_track} - {subj_name}"
