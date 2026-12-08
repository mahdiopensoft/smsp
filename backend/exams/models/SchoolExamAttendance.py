from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _
from academic.models.common.BaseSyncModel import BaseSyncModel
from academic.utils.sync_validators import validate_unique_sync_field


class SchoolExamAttendance(BaseSyncModel):
    """
    حضور الطالب في جلسات الامتحانات المدرسية
    (مقابل control.ExamStudentAttendance).
    """
    seat_assignment = models.ForeignKey(
        'academic.StudentSeatAssignment',
        related_name='exam_attendances',
        on_delete=models.CASCADE,
        verbose_name=_("رقم الجلوس"),
    )
    exam_schedule = models.ForeignKey(
        'exams.ExamSchedule',
        related_name='student_attendances',
        on_delete=models.CASCADE,
        verbose_name=_("جدول الامتحان"),
    )
    student = models.ForeignKey(
        'academic.Student',
        related_name='exam_attendances',
        on_delete=models.CASCADE,
        verbose_name=_("الطالب"),
    )
    academic_year = models.ForeignKey(
        'academic.AcademicYear',
        related_name='school_exam_attendances',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        verbose_name=_("السنة الدراسية"),
    )
    is_attendance = models.BooleanField(default=False, db_index=True, verbose_name=_("حاضر"))
    notes = models.CharField(max_length=255, null=True, blank=True, verbose_name=_("ملاحظات"))
    control_id = models.BigIntegerField(null=True, blank=True, db_index=True, verbose_name=_("معرف الكنترول"))

    class Meta:
        db_table = 'exams_school_exam_attendance'
        ordering = ['exam_schedule_id', 'seat_assignment_id']
        verbose_name = _("حضور طالب في امتحان")
        verbose_name_plural = _("حضور الطلاب في الامتحانات")
        constraints = [
            models.UniqueConstraint(
                fields=['control_id'],
                condition=Q(is_deleted=False, control_id__isnull=False),
                name='unique_school_exam_attendance_control_id_no_deleted',
            ),
            models.UniqueConstraint(
                fields=['seat_assignment', 'exam_schedule'],
                condition=Q(is_deleted=False),
                name='unique_school_exam_attendance_seat_schedule_no_deleted',
            ),
        ]

    def save(self, *args, **kwargs):
        if self.seat_assignment_id:
            if not self.student_id:
                self.student_id = self.seat_assignment.student_id
            if not self.academic_year_id:
                self.academic_year_id = self.seat_assignment.academic_year_id
        if not self.academic_year_id and self.exam_schedule_id:
            self.academic_year_id = self.exam_schedule.academic_year_id
        super().save(*args, **kwargs)

    def clean(self):
        super().clean()
        validate_unique_sync_field(self, 'control_id', _("معرف الكنترول مسجل مسبقاً لسجل حضور آخر."))

    def __str__(self):
        return f"{self.student} - {self.exam_schedule} ({'حاضر' if self.is_attendance else 'غائب'})"
