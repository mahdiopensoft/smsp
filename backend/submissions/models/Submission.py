from django.db import models
from django.utils.translation import gettext_lazy as _
from OpenSoftCoreV41.utils.abstract_models.soft_delete_model import SoftDeleteModel

class Submission(SoftDeleteModel):
    class Status(models.TextChoices):
        PENDING = "pending", _("قيد الانتظار")
        ARCHIVED = "archived", _("مؤرشف (بانتظار التصحيح)")
        ALIGNING = "aligning", _("جاري المحاذاة")
        OMR_PROCESSING = "omr_processing", _("جاري قراءة الدوائر")
        HTR_PROCESSING = "htr_processing", _("جاري استخراج النص")
        JUDGING = "judging", _("جاري التقييم")
        NEEDS_REVIEW = "needs_review", _("يحتاج مراجعة")
        REVIEWED = "reviewed", _("تمت المراجعة")
        COMPLETED = "completed", _("مكتمل")
        FAILED = "failed", _("فشل")

    batch = models.ForeignKey(
        'submissions.SubmissionBatch', 
        on_delete=models.CASCADE, 
        related_name="submissions", 
        null=True, 
        blank=True,
        verbose_name=_("الدفعة")
    )
    exam = models.ForeignKey(
        "exams.Exam", 
        on_delete=models.CASCADE, 
        related_name="submissions",
        verbose_name=_("الاختبار")
    )
    exam_version = models.ForeignKey(
        "exams.ExamVersion", 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True, 
        related_name="submissions", 
        verbose_name=_("نموذج الاختبار")
    )
    registration = models.OneToOneField(
        "exams.StudentExamRegistration", 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True, 
        related_name="submission", 
        verbose_name=_("تسجيل الطالب")
    )
    envelope = models.ForeignKey(
        "exams.ExamPrintEnvelope",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="archived_submissions",
        verbose_name=_("المظروف الامتحاني"),
    )

    original_image = models.ImageField(upload_to="uploads/original/%Y/%m/", verbose_name=_("الصورة الأصلية"))
    aligned_image = models.ImageField(upload_to="uploads/aligned/%Y/%m/", blank=True, verbose_name=_("الصورة المحاذاة"))
    archive_path = models.CharField(max_length=500, blank=True, default="", verbose_name=_("مسار الأرشيف المنظم"))
    source_filename = models.CharField(max_length=255, blank=True, default="", verbose_name=_("اسم الملف الأصلي"))
    source_page_number = models.PositiveIntegerField(default=1, verbose_name=_("رقم الصفحة بالملف الأصلي"))
    file_sha256 = models.CharField(max_length=64, blank=True, default="", db_index=True, verbose_name=_("بصمة الملف SHA-256"))

    status = models.CharField(max_length=30, choices=Status.choices, default=Status.PENDING, db_index=True, verbose_name=_("الحالة"))
    current_engine = models.CharField(max_length=50, blank=True, verbose_name=_("المحرك الحالي"))
    expected_pages = models.PositiveSmallIntegerField(default=1, verbose_name=_("عدد الصفحات المتوقع"))

    alignment_result = models.JSONField(null=True, blank=True)
    layout_result = models.JSONField(null=True, blank=True)
    omr_result = models.JSONField(null=True, blank=True)
    htr_result = models.JSONField(null=True, blank=True)
    verification_result = models.JSONField(null=True, blank=True)
    judge_result = models.JSONField(null=True, blank=True)
    confidence_result = models.JSONField(null=True, blank=True)

    mcq_score = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True, verbose_name=_("درجة الخيارات"))
    essay_score = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True, verbose_name=_("درجة المقالي"))
    total_score = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True, verbose_name=_("الدرجة الكلية"))
    overall_confidence = models.FloatField(null=True, blank=True, verbose_name=_("نسبة الثقة الكلية"))

    processing_started_at = models.DateTimeField(null=True, blank=True)
    processing_completed_at = models.DateTimeField(null=True, blank=True)
    processing_time_ms = models.FloatField(null=True, blank=True)
    error_message = models.TextField(blank=True, verbose_name=_("رسالة الخطأ"))

    class Meta:
        db_table = "submissions"
        verbose_name = _("ورقة اختبار")
        verbose_name_plural = _("أوراق الاختبارات")
        indexes = [
            models.Index(fields=["exam", "status"]),
            models.Index(fields=["registration", "exam"]),
        ]

    def __str__(self):
        student_name = "Unknown"
        try:
            if self.registration:
                if self.registration.student_profile and self.registration.student_profile.name_ar:
                    student_name = self.registration.student_profile.name_ar
                elif self.registration.student:
                    student_name = getattr(self.registration.student, 'first_name', None) or getattr(self.registration.student, 'username', 'Unknown')
            elif self.layout_result and self.layout_result.get("student_name"):
                student_name = self.layout_result.get("student_name")
        except Exception:
            pass
        exam_title = getattr(self.exam, 'title', '') if self.exam else ''
        return f"Submission: {student_name} — {exam_title} [{self.status}]"
