from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _
from OpenSoftCoreV41.utils.abstract_models.soft_delete_model import SoftDeleteModel

class Exam(SoftDeleteModel):
    examGenerationSetting = models.ForeignKey(
        'exams.ExamGenerationSetting', 
        on_delete=models.SET_NULL, 
        null=True, 
        verbose_name=_("إعدادات التوليد")
    )
    uniqueCode = models.CharField(max_length=100, unique=True, verbose_name=_("رمز الاختبار (كود سري)"))
    title = models.CharField(max_length=255, verbose_name=_("عنوان الاختبار"))
    institution_type = models.CharField(
        max_length=20,
        choices=[('school', _('مدرسي')), ('university', _('جامعي')), ('institute', _('معاهد وتدريب مهني'))],
        default='school',
        verbose_name=_("نوع المؤسسة")
    )
    year = models.ForeignKey(
        'academic.AcademicYear', 
        on_delete=models.CASCADE, 
        verbose_name=_("السنة الدراسية")
    )
    subject = models.ForeignKey(
        'academic.UniversitySubject', 
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name=_("المادة")
    )
    school_subject = models.ForeignKey(
        'academic.SchoolSubject',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='exams',
        verbose_name=_("المادة المدرسية")
    )
    class_subject = models.ForeignKey(
        'academic.SchoolClassSubject',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='exams',
        verbose_name=_("مادة مسار الصف")
    )
    examSchedule = models.ForeignKey(
        'exams.ExamSchedule', 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True, 
        verbose_name=_("جدول الاختبار")
    )
    country = models.ForeignKey(
        'common.Country',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name=_("الدولة")
    )
    governorate = models.ForeignKey(
        'common.Governorate',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name=_("المحافظة")
    )
    directorate = models.ForeignKey(
        'common.Directorate',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name=_("المديرية")
    )
    region = models.ForeignKey(
        'common.Region',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name=_("المنطقة")
    )
    class_track = models.ForeignKey(
        'academic.SchoolClassTrack',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='exams',
        verbose_name=_("الصف والمسار الدراسي")
    )

    # Advanced Generation Options
    bloom_enabled = models.BooleanField(
        default=True,
        verbose_name=_("تفعيل مستويات بلوم"),
        help_text=_("إذا كان معطلاً يتم تجاهل بلوم عند توليد الاختبار")
    )
    models_mode = models.CharField(
        max_length=20,
        choices=[
            ('uniform', _('موحّد - نفس الأسئلة')),
            ('advanced', _('متقدم - مجموعات بصعوبة مختلفة'))
        ],
        default='uniform',
        verbose_name=_("وضع النماذج")
    )
    model_groups_config = models.JSONField(
        null=True,
        blank=True,
        verbose_name=_("إعدادات مجموعات النماذج"),
        help_text=_("يخزن مجموعات النماذج مع توزيع الصعوبة لكل مجموعة")
    )
    target_scope_level = models.CharField(
        max_length=20,
        choices=[
            ('all', _('الكل')),
            ('governorate', _('محافظات محددة')),
            ('directorate', _('مديريات محددة')),
            ('region', _('مناطق محددة')),
            ('school', _('مدارس محددة'))
        ],
        default='all',
        verbose_name=_("مستوى الاستهداف الجغرافي")
    )
    exclude_previously_used = models.BooleanField(
        default=False,
        verbose_name=_("استبعاد الأسئلة المكررة"),
        help_text=_("استبعاد الأسئلة المستخدمة في اختبارات سابقة لنفس المادة والسنة")
    )
    total_marks = models.FloatField(
        default=100.0,
        verbose_name=_("الدرجة النهائية للاختبار"),
        help_text=_("الدرجة الإجمالية القصوى للاختبار (مثلاً 100 أو 60)")
    )

    # ── Hybrid Creation Mode & Student Distribution Tracking ──
    creation_mode = models.CharField(
        max_length=30,
        choices=[
            ('bank_generated', _('مولّد من بنك الأسئلة')),
            ('imported_models', _('نماذج اختبار جاهزة (Excel)')),
        ],
        default='bank_generated',
        db_index=True,
        verbose_name=_("مصدر تكوين الاختبار"),
        help_text=_("يحدد هل الاختبار مولّد من بنك الأسئلة أم مستورد كنماذج جاهزة من Excel")
    )
    distribution_policy = models.CharField(
        max_length=40,
        choices=[
            ('continuous_ordered_by_hall', _('توزيع دوري متواصل مرتّب بالمدرسة والقاعة ورقم الجلوس')),
            ('reset_per_hall', _('توزيع دوري يبدأ من نموذج 1 لكل قاعة')),
            ('global', _('توزيع دوري عام على مستوى الاختبار')),
        ],
        default='continuous_ordered_by_hall',
        verbose_name=_("سياسة توزيع النماذج على الطلاب")
    )
    last_assigned_version_index = models.PositiveIntegerField(
        default=0,
        verbose_name=_("مؤشر آخر نموذج موزّع"),
        help_text=_("يُستخدم لاستكمال التوزيع الدوري Round-Robin عند إضافة طلاب متأخرين دون المساس بالمطبوعين")
    )

    # ── Approval & Accreditation Status ──
    is_approved = models.BooleanField(
        default=False,
        db_index=True,
        verbose_name=_("معتمد؟"),
        help_text=_("هل تم اعتماد الاختبار رسمياً؟")
    )
    approved_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name=_("تاريخ ووقت الاعتماد")
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="approved_exams",
        verbose_name=_("المستخدم الذي اعتمد الاختبار")
    )

    class Meta:
        verbose_name = _('اختبار')
        verbose_name_plural = _('الاختبارات')

    @property
    def resolved_subject_name(self):
        if self.school_subject:
            return getattr(self.school_subject, 'name_ar', None) or getattr(self.school_subject, 'name_en', None)
        if self.class_subject and getattr(self.class_subject, 'school_subject', None):
            ss = self.class_subject.school_subject
            return getattr(ss, 'name_ar', None) or getattr(ss, 'name_en', None)
        if self.subject:
            return getattr(self.subject, 'name_ar', None) or getattr(self.subject, 'name_en', None)
        return None

    def __str__(self):
        return f"{self.title} ({self.uniqueCode})"
