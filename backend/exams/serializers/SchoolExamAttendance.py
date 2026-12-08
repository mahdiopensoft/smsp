from rest_framework import serializers
from django.utils.translation import gettext_lazy as _
from exams.models.SchoolExamAttendance import SchoolExamAttendance
from academic.utils.sync_validators import strip_sync_unique_validators, validate_drf_unique_sync_field


class SchoolExamAttendanceSerializer(serializers.ModelSerializer):
    student_name = serializers.CharField(source='student.name_ar', read_only=True)
    seat_number = serializers.CharField(source='seat_assignment.seat_number', read_only=True)
    exam_schedule_name = serializers.CharField(source='exam_schedule.name', read_only=True)
    academic_year_name = serializers.CharField(source='academic_year.__str__', read_only=True)

    class Meta:
        model = SchoolExamAttendance
        fields = '__all__'
        read_only_fields = ['id', 'created_at', 'updated_at', 'deleted_at', 'is_deleted']

    def get_validators(self):
        return strip_sync_unique_validators(
            super().get_validators(),
            excluded_fields=('control_id', 'seat_assignment', 'exam_schedule'),
        )

    def validate(self, attrs):
        attrs = super().validate(attrs)
        validate_drf_unique_sync_field(SchoolExamAttendance, self.instance, attrs, 'control_id', _("معرف الكنترول مسجل مسبقاً لسجل حضور آخر."))
        seat = attrs.get('seat_assignment') or getattr(self.instance, 'seat_assignment', None)
        if seat:
            attrs.setdefault('student', seat.student)
            attrs.setdefault('academic_year', seat.academic_year)
        return attrs
