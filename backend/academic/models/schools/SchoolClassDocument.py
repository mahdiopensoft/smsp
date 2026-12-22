from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _
from academic.models.common.BaseSyncModel import BaseSyncModel


class SchoolClassDocument(BaseSyncModel):
    """تعريف الوثائق الصفية المطلوبة أو الاختيارية لتسجيل/اعتماد الطالب."""
    document_name = models.CharField(max_length=150, verbose_name=_("اسم الوثيقة"))
    class_track = models.ForeignKey(
        'academic.SchoolClassTrack',
        related_name='class_documents',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name=_("الصف والمسار (اتركه فارغاً للتعميم على جميع الصفوف)"),
    )
    is_required = models.BooleanField(default=False, verbose_name=_("إلزامية للاعتماد؟"))
    order = models.PositiveSmallIntegerField(default=1, verbose_name=_("الترتيب"))
    is_active = models.BooleanField(default=True, verbose_name=_("مفعل"))
    control_id = models.BigIntegerField(null=True, blank=True, db_index=True, verbose_name=_("معرف الكنترول"))

    class Meta:
        db_table = 'schools_class_document'
        ordering = ['order', 'id']
        verbose_name = _("وثيقة صفية")
        verbose_name_plural = _("الوثائق الصفية")
        constraints = [
            models.UniqueConstraint(
                fields=['control_id'],
                condition=Q(is_deleted=False, control_id__isnull=False),
                name='unique_class_document_control_id_no_deleted',
            ),
        ]

    def __str__(self):
        return self.document_name
