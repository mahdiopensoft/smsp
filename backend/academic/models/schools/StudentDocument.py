from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _
from academic.models.common.BaseSyncModel import BaseSyncModel


class StudentDocument(BaseSyncModel):
    """سجل استلام/إرفاق وثيقة صفية لطالب محدد."""
    student = models.ForeignKey(
        'academic.Student',
        related_name='student_documents',
        on_delete=models.CASCADE,
        verbose_name=_("الطالب"),
    )
    class_document = models.ForeignKey(
        'academic.SchoolClassDocument',
        related_name='student_records',
        on_delete=models.CASCADE,
        verbose_name=_("الوثيقة الصفية"),
    )
    acquired = models.BooleanField(default=False, verbose_name=_("تم التسليم؟"))
    issuer = models.CharField(max_length=150, null=True, blank=True, verbose_name=_("جهة الإصدار"))
    released_date = models.DateField(null=True, blank=True, verbose_name=_("تاريخ الإصدار"))
    document_image = models.FileField(
        upload_to='students/documents/',
        null=True,
        blank=True,
        max_length=255,
        verbose_name=_("ملف/صورة الوثيقة"),
    )

    class Meta:
        db_table = 'schools_student_document'
        ordering = ['class_document__order', 'id']
        verbose_name = _("وثيقة طالب")
        verbose_name_plural = _("وثائق الطلاب")
        constraints = [
            models.UniqueConstraint(
                fields=['student', 'class_document'],
                condition=Q(is_deleted=False),
                name='unique_student_class_document_no_deleted',
            ),
        ]

    def __str__(self):
        return f"{self.student} — {self.class_document}"
