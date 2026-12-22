from django.db import models
from django.conf import settings
from django.utils.translation import gettext_lazy as _
from OpenSoftCoreV41.utils.abstract_models.soft_delete_model import SoftDeleteModel

class Question(SoftDeleteModel):
    class DifficultyChoices(models.IntegerChoices):
        EASY = 1, _('سهل')
        MEDIUM = 2, _('متوسط')
        HARD = 3, _('صعب')

    class BloomChoices(models.TextChoices):
        REMEMBER = 'تذكر', _('تذكر')
        UNDERSTAND = 'فهم', _('فهم')
        APPLY = 'تطبيق', _('تطبيق')
        ANALYZE = 'تحليل', _('تحليل')
        EVALUATE = 'تقييم', _('تقييم')
        CREATE = 'ابتكار', _('ابتكار')

    class TypeChoices(models.TextChoices):
        SINGLE_CHOICE = 'Single Choice', _('اختيار واحد')
        MULTIPLE_CHOICE = 'Multiple Choice', _('اختيار من متعدد')
        TRUE_FALSE = 'True/False', _('صح وخطأ')
        ESSAY = 'Essay', _('مقالي')
        FILL_BLANK = 'Fill in the Blanks', _('إكمال الفراغ')
        MATCHING = 'Matching', _('مطابقة')
        ORDERING = 'Ordering', _('ترتيب')
        CASE_STUDY = 'Case Study', _('دراسة حالة')

    class SourceOriginChoices(models.TextChoices):
        BANK = 'bank', _('بنك الأسئلة')
        IMPORTED_MODEL = 'imported_model', _('نموذج اختبار جاهز')

    class StatusChoices(models.TextChoices):
        IMPORTED = 'مستورد', _('مستورد')
        READY_MODEL = 'نموذج جاهز', _('نموذج جاهز')
        DRAFT = 'مسودة', _('مسودة')
        PENDING = 'قيد المراجعة', _('قيد المراجعة')
        DEPT_HEAD_REVIEW = 'قيد مراجعة رئيس القسم', _('قيد مراجعة رئيس القسم')
        APPROVED = 'معتمد', _('معتمد')
        REJECTED = 'مرفوض', _('مرفوض')
        ARCHIVED = 'مؤرشف', _('مؤرشف')
        DISABLED = 'معطل', _('معطل')

    content = models.TextField(verbose_name=_("نص السؤال (HTML)"))
    description = models.CharField(max_length=255, null=True, blank=True, verbose_name=_("وصف/فكرة السؤال"))
    lesson = models.ForeignKey(
        'academic.UniversityLesson', 
        on_delete=models.CASCADE, 
        related_name='questions', 
        verbose_name=_("الدرس الجامعي"), 
        null=True, 
        blank=True
    )
    school_lesson = models.ForeignKey(
        'academic.SchoolLesson',
        on_delete=models.CASCADE,
        related_name='questions',
        verbose_name=_("الدرس المدرسي"),
        null=True,
        blank=True
    )
    institute_lesson = models.ForeignKey(
        'academic.InstituteLesson',
        on_delete=models.CASCADE,
        related_name='questions',
        verbose_name=_("درس / تدريب المعهد"),
        null=True,
        blank=True
    )
    semester = models.ForeignKey(
        'academic.UniversitySemester',
        on_delete=models.SET_NULL,
        related_name='questions',
        verbose_name=_("الفصل الدراسي"),
        null=True,
        blank=True
    )
    import_session = models.ForeignKey(
        'bank.ImportSession', 
        on_delete=models.CASCADE, 
        related_name='questions', 
        verbose_name=_("جلسة الاستيراد"), 
        null=True, 
        blank=True
    )
    learningOutcome = models.ForeignKey(
        'academic.LearningOutcome', 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True, 
        related_name='questions', 
        verbose_name=_("مخرج التعلم")
    )
    school_objectives = models.ManyToManyField(
        'academic.SchoolLearningOutcome',
        blank=True,
        related_name='questions',
        verbose_name=_("أهداف الوحدة والدرس المدرسية (REQ-11)"),
    )
    is_suitable_for_deaf_mute = models.BooleanField(
        default=False,
        db_index=True,
        verbose_name=_("مناسب لفئة الصم والبكم؟"),
    )
    
    difficulty = models.IntegerField(choices=DifficultyChoices.choices, default=DifficultyChoices.EASY, verbose_name=_("مستوى الصعوبة"))
    bloomLevel = models.CharField(max_length=50, choices=BloomChoices.choices, default=BloomChoices.REMEMBER, verbose_name=_("مستوى بلوم"))
    questionType = models.CharField(max_length=50, choices=TypeChoices.choices, default=TypeChoices.SINGLE_CHOICE, verbose_name=_("نوع السؤال"))
    
    isTrue = models.BooleanField(null=True, blank=True, verbose_name=_("حالة سؤال الصح والخطأ"))
    answerText = models.TextField(null=True, blank=True, verbose_name=_("النص المرجعي للإجابة"))
    
    status = models.CharField(max_length=50, choices=StatusChoices.choices, default=StatusChoices.DRAFT, verbose_name=_("حالة السؤال"))
    source_origin = models.CharField(
        max_length=30,
        choices=SourceOriginChoices.choices,
        default=SourceOriginChoices.BANK,
        db_index=True,
        verbose_name=_("مصدر السؤال"),
        help_text=_("يميز بين أسئلة بنك الأسئلة والأسئلة المعزولة التابعة لنماذج الاختبارات الجاهزة")
    )
    is_locked = models.BooleanField(
        default=False,
        verbose_name=_("مقفل ضد التعديل؟"),
        help_text=_("يُفعَّل لحماية أسئلة النماذج الجاهزة والمعتمدة من التعديل العرضي")
    )
    section_header = models.TextField(
        null=True,
        blank=True,
        verbose_name=_("رأس السؤال / المقطع المشترك"),
        help_text=_("مثل: اقرأ الآيات التالية ثم أجب عن الأسئلة...")
    )
    promoted_to_bank_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name=_("تاريخ الترقية لبنك الأسئلة")
    )
    rejectionReason = models.TextField(null=True, blank=True, verbose_name=_("سبب الرفض"))
    defaultMark = models.FloatField(default=1.0, verbose_name=_("الدرجة الافتراضية"))
    expected_time_minutes = models.IntegerField(default=1, verbose_name=_("الزمن المتوقع للحل (بالدقائق)"))
    image = models.ImageField(upload_to='questions_images/', null=True, blank=True, verbose_name=_("صورة توضيحية"))
    media_asset = models.ForeignKey(
        'bank.AcademicMediaAsset',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='questions',
        verbose_name=_("الصورة من أرشيف الوسائط الأكاديمي"),
    )
    
    version_number = models.PositiveIntegerField(default=1, verbose_name=_("رقم الإصدار"))
    parent_version = models.ForeignKey(
        'self', 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True, 
        related_name='versions', 
        verbose_name=_("الإصدار الأب")
    )
    approved_at = models.DateTimeField(null=True, blank=True, verbose_name=_("تاريخ الاعتماد"))
    institution_type = models.CharField(
        max_length=20, 
        choices=[
            ('school', 'مدرسة'),
            ('university', 'جامعة'),
            ('institute', 'معهد / تدريب مهني')
        ], 
        default='school', 
        verbose_name=_("نوع المؤسسة (مدرسي / جامعي / معهد)")
    )
    assessment_type = models.CharField(max_length=50, null=True, blank=True, verbose_name=_("نوع التقييم (جامعات)"))

    createdBy = models.ForeignKey(
        settings.AUTH_USER_MODEL, 
        on_delete=models.SET_NULL, 
        null=True, 
        related_name='created_questions', 
        verbose_name=_("منشئ السؤال")
    )
    reviewer = models.ForeignKey(
        settings.AUTH_USER_MODEL, 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True, 
        related_name='reviewed_questions', 
        verbose_name=_("المراجع")
    )

    # Dynamic Multi-Stage Approval Workflow Tracking
    approval_workflow = models.ForeignKey(
        'bank.QuestionApprovalWorkflow',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='questions',
        db_index=True,
        verbose_name=_("مسار الاعتماد"),
    )
    current_approval_stage = models.ForeignKey(
        'bank.QuestionApprovalStage',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='current_questions',
        db_index=True,
        verbose_name=_("مرحلة التحكيم الحالية"),
    )
    current_stage_order = models.PositiveIntegerField(
        default=0,
        db_index=True,
        verbose_name=_("رقم المرحلة الحالية"),
    )
    current_reviewer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='pending_review_questions',
        db_index=True,
        verbose_name=_("المحكّم الحالي"),
    )
    returned_reason = models.TextField(
        null=True,
        blank=True,
        verbose_name=_("ملاحظة / سبب الإرجاع"),
    )
    returned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='+',
        verbose_name=_("أُعيد بواسطة"),
    )
    returned_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name=_("تاريخ الإرجاع"),
    )

    class Meta:
        ordering = ['-created_at']
        verbose_name = _('سؤال')
        verbose_name_plural = _('الأسئلة')

    @property
    def target_lesson(self):
        if self.institution_type == 'school':
            return self.school_lesson or self.lesson
        elif self.institution_type == 'institute':
            return self.institute_lesson or self.lesson
        return self.lesson or self.school_lesson or self.institute_lesson

    def __str__(self):
        import re
        clean_text = re.sub('<[^<]+?>', '', self.content) if self.content else ''
        return clean_text[:50] + ('...' if len(clean_text) > 50 else '')
