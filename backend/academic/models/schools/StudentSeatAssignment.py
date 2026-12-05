from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _
from academic.models.common.BaseSyncModel import BaseSyncModel
from academic.utils.student_center_sync import sync_student_current_context


class StudentSeatAssignment(BaseSyncModel):
    """
    ربط الطالب برقم الجلوس والرقم السري والمركز الامتحاني واللجنة لكل سنة ودور
    (مقابل control.MinisterialSeatNumbers و control.MinisterialRetakeSeatNumbers).
    """

    class ExamRound(models.IntegerChoices):
        FIRST_ROUND = 1, _("الدور الأول")
        SECOND_ROUND = 2, _("الدور الثاني / تكميلي")

    class SourceModel(models.TextChoices):
        SEAT = 'seat', _("أرقام الجلوس (الدور الأول/العام)")
        RETAKE_SEAT = 'retake_seat', _("أرقام جلوس المكملين (الدور الثاني)")

    enrollment = models.ForeignKey(
        'academic.StudentEnrollment',
        related_name='seat_assignments',
        on_delete=models.CASCADE,
        verbose_name=_("قيد الطالب السنوي"),
    )
    student = models.ForeignKey(
        'academic.Student',
        related_name='seat_assignments',
        on_delete=models.CASCADE,
        verbose_name=_("الطالب"),
    )
    academic_year = models.ForeignKey(
        'academic.AcademicYear',
        related_name='seat_assignments',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        verbose_name=_("السنة الدراسية"),
    )
    exam_center = models.ForeignKey(
        'academic.ExamCenter',
        related_name='seat_assignments',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        verbose_name=_("المركز الامتحاني"),
    )
    committee = models.ForeignKey(
        'academic.ExamCommittee',
        related_name='seat_assignments',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        verbose_name=_("اللجنة"),
    )
    exam_round = models.PositiveSmallIntegerField(
        choices=ExamRound.choices,
        default=ExamRound.FIRST_ROUND,
        db_index=True,
        verbose_name=_("دور الامتحان"),
    )
    is_retake = models.BooleanField(default=False, db_index=True, verbose_name=_("مكملين"))
    seat_number = models.CharField(max_length=20, null=True, blank=True, db_index=True, verbose_name=_("رقم الجلوس"))
    secret_number = models.CharField(max_length=30, null=True, blank=True, db_index=True, verbose_name=_("الرقم السري"))
    psn = models.CharField(max_length=30, null=True, blank=True, verbose_name=_("PSN"))
    issue_date = models.DateField(null=True, blank=True, verbose_name=_("تاريخ الإصدار"))
    previous_seat_number = models.CharField(max_length=20, null=True, blank=True, verbose_name=_("رقم الجلوس السابق"))
    is_approved = models.BooleanField(default=True, verbose_name=_("معتمد"))
    is_withheld = models.BooleanField(default=False, verbose_name=_("محجوبة"))
    withhold_reason = models.CharField(max_length=500, null=True, blank=True, verbose_name=_("سبب الحجب"))
    control_source_model = models.CharField(
        max_length=20,
        choices=SourceModel.choices,
        default=SourceModel.SEAT,
        verbose_name=_("نموذج المصدر في الكنترول"),
    )
    control_id = models.BigIntegerField(null=True, blank=True, db_index=True, verbose_name=_("معرف الكنترول"))

    class Meta:
        db_table = 'schools_student_seat_assignment'
        ordering = ['-academic_year', 'exam_round', 'seat_number']
        verbose_name = _("تعيين رقم جلوس ومركز امتحاني")
        verbose_name_plural = _("تعيينات أرقام الجلوس والمراكز الامتحانية")
        constraints = [
            models.UniqueConstraint(
                fields=['enrollment', 'exam_round', 'is_retake'],
                condition=Q(is_deleted=False),
                name='unique_seat_assignment_enrollment_round_no_deleted',
            ),
            models.UniqueConstraint(
                fields=['seat_number', 'academic_year', 'is_retake'],
                condition=Q(is_deleted=False, seat_number__isnull=False) & ~Q(seat_number=''),
                name='unique_seat_assignment_number_year_no_deleted',
            ),
            models.UniqueConstraint(
                fields=['secret_number', 'academic_year', 'is_retake'],
                condition=Q(is_deleted=False, secret_number__isnull=False) & ~Q(secret_number=''),
                name='unique_seat_assignment_secret_year_no_deleted',
            ),
            models.UniqueConstraint(
                fields=['control_source_model', 'control_id'],
                condition=Q(is_deleted=False, control_id__isnull=False),
                name='unique_seat_assignment_control_ref_no_deleted',
            ),
        ]

    def clean(self):
        super().clean()
        if self.control_id is not None:
            qs = StudentSeatAssignment.objects.filter(
                control_source_model=self.control_source_model,
                control_id=self.control_id,
                is_deleted=False,
            )
            if self.pk:
                qs = qs.exclude(pk=self.pk)
            if qs.exists():
                raise ValidationError({'control_id': _("معرف الكنترول مسجل مسبقاً لتعيين رقم جلوس آخر.")})

    def save(self, *args, **kwargs):
        if self.enrollment_id:
            if not self.student_id:
                self.student_id = self.enrollment.student_id
            if not self.academic_year_id:
                self.academic_year_id = self.enrollment.academic_year_id
        if not self.academic_year_id and self.exam_center_id:
            self.academic_year_id = self.exam_center.academic_year_id
        super().save(*args, **kwargs)
        if self.student_id:
            sync_student_current_context(self.student_id)

    def delete(self, *args, **kwargs):
        student_id = self.student_id
        res = super().delete(*args, **kwargs)
        if student_id:
            sync_student_current_context(student_id)
        return res

    def __str__(self):
        return f"{self.student} - {self.seat_number or '—'} ({self.get_exam_round_display()})"
