from django.db import models
from django.db.models import Q
from django.conf import settings
from django.core.validators import MinValueValidator
from django.utils.translation import gettext_lazy as _
from .BaseSyncModel import BaseSyncModel
from academic.utils.sync_validators import validate_unique_sync_field

class Student(BaseSyncModel):
    class GenderChoices(models.IntegerChoices):
        MALE = 1, _("ذكر")
        FEMALE = 2, _("أنثى")

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, 
        related_name='student_profile', 
        on_delete=models.CASCADE, 
        verbose_name=_("حساب المستخدم"),
        null=True, 
        blank=True
    )
    academic_number = models.BigIntegerField(
        null=True, blank=True, db_index=True,
        validators=[MinValueValidator(1)],
        verbose_name=_("الرقم الأكاديمي / رقم القيد"),
    )
    student_id = models.CharField(max_length=50, null=True, blank=True, db_index=True, verbose_name=_("معرف الطالب / الرقم الوطني"))
    control_id = models.BigIntegerField(
        null=True, blank=True, db_index=True,
        validators=[MinValueValidator(1)],
        verbose_name=_("معرف الكنترول"),
    )
    name_ar = models.CharField(max_length=150, db_index=True, verbose_name=_("اسم الطالب (عربي)"))
    name_en = models.CharField(max_length=150, null=True, blank=True, verbose_name=_("اسم الطالب (إنجليزي)"))
    gender = models.PositiveSmallIntegerField(choices=GenderChoices.choices, default=GenderChoices.MALE, db_index=True, verbose_name=_("الجنس"))
    birthdate = models.DateField(null=True, blank=True, verbose_name=_("تاريخ الميلاد"))
    birth_place = models.CharField(max_length=100, null=True, blank=True, verbose_name=_("مكان الميلاد"))
    religion = models.CharField(max_length=50, null=True, blank=True, verbose_name=_("الديانة"))
    address = models.CharField(max_length=255, null=True, blank=True, verbose_name=_("العنوان"))
    phone_number = models.CharField(max_length=20, null=True, blank=True, verbose_name=_("رقم الهاتف"))
    home_number = models.CharField(max_length=20, null=True, blank=True, verbose_name=_("رقم المنزل / الهاتف الثابت"))

    # ── بيانات ولي الأمر والتصنيفات ──
    guardian = models.ForeignKey(
        'academic.Guardian',
        related_name='students',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name=_("ولي الأمر (مرجعي)"),
    )
    parent_name = models.CharField(max_length=150, null=True, blank=True, verbose_name=_("ولي الأمر"))
    parent_relation = models.CharField(max_length=100, null=True, blank=True, verbose_name=_("صلة القرابة"))

    # ── الوثائق والصور ──
    student_image = models.ImageField(upload_to='students/photos/', null=True, blank=True, max_length=255, verbose_name=_("صورة الطالب"))
    registration_form = models.FileField(upload_to='students/forms/', null=True, blank=True, max_length=255, verbose_name=_("نموذج التسجيل"))
    plain_password = models.CharField(max_length=50, null=True, blank=True, verbose_name=_("كلمة المرور غير المشفرة"))
    
    country = models.ForeignKey(
        'common.Country', 
        related_name='academic_students', 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True, 
        verbose_name=_("الجنسية / الدولة")
    )
    nationality = models.ForeignKey(
        'common.Country', 
        related_name='student_nationality_set', 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True, 
        verbose_name=_("الجنسية")
    )
    directorate = models.ForeignKey(
        'common.Directorate', 
        related_name='academic_students', 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True, 
        verbose_name=_("المديرية")
    )
    governorate = models.ForeignKey(
        'common.Governorate',
        related_name='academic_students',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name=_("المحافظة")
    )
    organization = models.ForeignKey(
        'common.Organization',
        related_name='academic_students',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name=_("المدرسة / المؤسسة")
    )
    exam_center = models.ForeignKey(
        'academic.ExamCenter',
        related_name='students',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name=_("المركز الامتحاني")
    )
    registration_date = models.ForeignKey(
        'academic.AcademicYear',
        related_name='student_registration_set',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name=_("سنة / تاريخ التسجيل")
    )
    # ── الانتساب للمدارس ──
    class_track = models.ForeignKey(
        'academic.SchoolClassTrack',
        related_name='students',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name=_("الصف والمسار الدراسي (المدارس)")
    )
    is_approved = models.BooleanField(default=False, db_index=True, verbose_name=_("معتمد؟"))
    approved_at = models.DateTimeField(null=True, blank=True, verbose_name=_("تاريخ الاعتماد"))
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        related_name='approved_students',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name=_("اعتمد بواسطة")
    )

    # ── الانتساب للجامعات ──
    university_college = models.ForeignKey(
        'academic.UniversityCollege',
        related_name='students',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name=_("الكلية الجامعية")
    )
    university_department = models.ForeignKey(
        'academic.UniversityDepartment',
        related_name='students',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name=_("القسم الأكاديمي")
    )
    university_specialization = models.ForeignKey(
        'academic.UniversitySpecialization',
        related_name='students',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name=_("التخصص الجامعي")
    )
    university_level = models.ForeignKey(
        'academic.UniversityLevel',
        related_name='students',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name=_("المستوى الجامعي")
    )

    # ── الانتساب للمعاهد ──
    institute_field = models.ForeignKey(
        'academic.InstituteField',
        related_name='students',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name=_("المجال المهني/التقني")
    )
    institute_education_system = models.ForeignKey(
        'academic.InstituteEducationSystem',
        related_name='students',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name=_("نظام التعليم والتدريب")
    )
    institute_specialization = models.ForeignKey(
        'academic.InstituteSpecialization',
        related_name='students',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name=_("التخصص المهني")
    )
    institute_level = models.ForeignKey(
        'academic.InstituteLevel',
        related_name='students',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name=_("المستوى التدريبي للمعهد")
    )

    is_active = models.BooleanField(default=True, verbose_name=_("نشط"))

    class Meta:
        verbose_name = _("طالب")
        verbose_name_plural = _("الطلاب")
        ordering = ['-academic_number']
        constraints = [
            models.UniqueConstraint(
                fields=['academic_number'],
                condition=Q(is_deleted=False, academic_number__isnull=False),
                name='unique_student_academic_number_no_deleted',
            ),
            models.UniqueConstraint(
                fields=['control_id'],
                condition=Q(is_deleted=False, control_id__isnull=False),
                name='unique_student_control_id_no_deleted',
            ),
            models.UniqueConstraint(
                fields=['ex_id'],
                condition=Q(is_deleted=False),
                name='unique_student_ex_id_no_deleted',
            ),
            models.UniqueConstraint(
                fields=['name_ar', 'directorate', 'birthdate'],
                condition=Q(is_deleted=False, directorate__isnull=False, birthdate__isnull=False),
                name='unique_student_identity_integrity_no_deleted',
            ),
        ]

    def save(self, *args, **kwargs):
        if self.guardian_id:
            if not (self.parent_name and self.parent_name.strip()):
                self.parent_name = (self.guardian.name or '')[:150]
            if not (self.home_number and self.home_number.strip()) and self.guardian.home_number:
                self.home_number = self.guardian.home_number[:20]
        super().save(*args, **kwargs)

    def clean(self):
        super().clean()
        if self.name_ar:
            self.name_ar = self.name_ar.strip()
        validate_unique_sync_field(self, 'academic_number', _("الرقم الأكاديمي مسجل مسبقاً لطالب آخر."))
        validate_unique_sync_field(self, 'control_id', _("معرف الكنترول مسجل مسبقاً لطالب آخر."))
        validate_unique_sync_field(self, 'ex_id', _("المعرف الخارجي (UUID) مسجل مسبقاً لطالب آخر."))
        from academic.services.common.student_duplication_service import validate_student_triple_identity
        validate_student_triple_identity(
            Student,
            self.name_ar,
            self.directorate_id,
            self.birthdate,
            exclude_pk=self.pk,
        )

    def __str__(self):
        return f"{self.name_ar} ({self.academic_number or self.student_id or self.id})"

    @property
    def institution_type(self):
        if (
            self.university_specialization_id
            or self.university_college_id
            or self.university_department_id
            or self.university_level_id
        ):
            return "university"
        if (
            self.institute_specialization_id
            or self.institute_field_id
            or self.institute_education_system_id
            or self.institute_level_id
        ):
            return "institute"
        if self.class_track_id:
            return "school"
        if self.organization:
            sys_type = getattr(self.organization, 'type_of_main_system', None)
            if sys_type == 'access-login-role-university-management-system':
                return "university"
            if sys_type == 'access-login-role-institute':
                return "institute"
        return "school"
