from django.db import models
from django.conf import settings
from django.utils.translation import gettext_lazy as _
from OpenSoftCoreV41.utils.abstract_models.soft_delete_model import SoftDeleteModel


class AcademicMediaAsset(SoftDeleteModel):
    """
    Academic Image & Scientific Diagram Archive linked to Subject / Unit / Lesson (REQ-17).
    Also stores editable metadata (`source_metadata`) for Physics 2D diagrams (REQ-14),
    Chemistry structures (REQ-15), Biology annotations (REQ-16), and 3D 300-DPI print snapshots (REQ-18).
    """

    class InstitutionChoices(models.TextChoices):
        SCHOOL = 'school', _('مدرسة')
        UNIVERSITY = 'university', _('جامعة')
        INSTITUTE = 'institute', _('معهد / تدريب مهني')

    class AssetTypeChoices(models.TextChoices):
        IMAGE = 'image', _('صورة تعليمية')
        PHYSICS_DIAGRAM = 'physics_diagram', _('مخطط فيزيائي 2D')
        CHEM_STRUCTURE = 'chem_structure', _('صيغة كيميائية 2D')
        ANNOTATED_BIO = 'annotated_bio', _('رسم أحياء مؤشّر')
        SNAPSHOT_3D = '3d_snapshot', _('لقطة ثلاثية الأبعاد 3D')
        SVG_DIAGRAM = 'svg_diagram', _('رسم متجهي SVG')

    title = models.CharField(max_length=255, verbose_name=_("عنوان الصورة / الشكل"))
    description = models.TextField(blank=True, default='', verbose_name=_("الوصف"))
    tags = models.CharField(max_length=500, blank=True, default='', verbose_name=_("وسوم البحث"))
    asset_type = models.CharField(
        max_length=30,
        choices=AssetTypeChoices.choices,
        default=AssetTypeChoices.IMAGE,
        db_index=True,
        verbose_name=_("نوع الوسيط"),
    )

    institution_type = models.CharField(
        max_length=20,
        choices=InstitutionChoices.choices,
        default=InstitutionChoices.SCHOOL,
        db_index=True,
        verbose_name=_("القطاع التعليمي"),
    )

    # School hierarchy links
    school_subject = models.ForeignKey(
        'academic.SchoolSubject',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='media_assets',
        verbose_name=_("المادة المدرسية"),
    )
    school_unit = models.ForeignKey(
        'academic.SchoolUnit',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='media_assets',
        verbose_name=_("الوحدة المدرسية"),
    )
    school_lesson = models.ForeignKey(
        'academic.SchoolLesson',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='media_assets',
        verbose_name=_("الدرس المدرسي"),
    )

    # University hierarchy links
    university_subject = models.ForeignKey(
        'academic.UniversitySubject',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='media_assets',
        verbose_name=_("المادة الجامعية"),
    )
    university_semester_subject = models.ForeignKey(
        'academic.UniversitySemesterSubject',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='media_assets',
        verbose_name=_("المقرر الفصلي الجامعي"),
    )
    university_unit = models.ForeignKey(
        'academic.UniversityUnit',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='media_assets',
        verbose_name=_("الوحدة الجامعية"),
    )
    university_lesson = models.ForeignKey(
        'academic.UniversityLesson',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='media_assets',
        verbose_name=_("الدرس الجامعي"),
    )

    # Institute hierarchy links
    institute_subject = models.ForeignKey(
        'academic.InstituteSubject',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='media_assets',
        verbose_name=_("مادة المعهد"),
    )
    institute_unit = models.ForeignKey(
        'academic.InstituteUnit',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='media_assets',
        verbose_name=_("وحدة المعهد"),
    )
    institute_lesson = models.ForeignKey(
        'academic.InstituteLesson',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='media_assets',
        verbose_name=_("درس المعهد"),
    )

    # File storage & integrity
    file = models.FileField(
        upload_to='academic_media_archive/%Y/%m/',
        max_length=500,
        verbose_name=_("ملف الصورة / الرسم"),
    )
    content_hash = models.CharField(
        max_length=64,
        blank=True,
        default='',
        db_index=True,
        verbose_name=_("بصمة الملف SHA-256"),
    )
    file_size = models.PositiveIntegerField(default=0, verbose_name=_("حجم الملف (بايت)"))
    mime_type = models.CharField(max_length=100, blank=True, default='', verbose_name=_("نوع MIME"))
    source_metadata = models.JSONField(
        default=dict,
        blank=True,
        verbose_name=_("بيانات التحرير المصدرية (SVG/SMILES/Konva/3D)"),
    )

    # Safe versioning for approved-exam immutability
    version = models.PositiveIntegerField(default=1, verbose_name=_("رقم الإصدار"))
    previous_version = models.ForeignKey(
        'self',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='next_versions',
        verbose_name=_("الإصدار السابق"),
    )
    is_archived_version = models.BooleanField(
        default=False,
        db_index=True,
        verbose_name=_("إصدار تاريخي مؤرشف"),
    )

    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='uploaded_media_assets',
        verbose_name=_("رُفع بواسطة"),
    )

    class Meta:
        ordering = ['-created_at']
        verbose_name = _('وسيط / صورة أكاديمية')
        verbose_name_plural = _('أرشيف الصور والوسائط الأكاديمية')

    def __str__(self):
        return f"{self.title} (v{self.version})"
