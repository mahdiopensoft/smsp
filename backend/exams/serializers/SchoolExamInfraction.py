from rest_framework import serializers
from django.utils.translation import gettext_lazy as _
from exams.models.SchoolExamInfraction import SchoolExamInfraction
from academic.utils.sync_validators import strip_sync_unique_validators, validate_drf_unique_sync_field


class SchoolExamInfractionSerializer(serializers.ModelSerializer):
    student_name = serializers.CharField(source='student.name_ar', read_only=True)
    academic_year_name = serializers.CharField(source='academic_year.__str__', read_only=True)
    type_display = serializers.CharField(source='get_type_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    sanction_type_display = serializers.CharField(source='get_sanction_type_display', read_only=True)

    class Meta:
        model = SchoolExamInfraction
        fields = '__all__'
        read_only_fields = ['id', 'created_at', 'deleted_at', 'is_deleted']

    def get_validators(self):
        return strip_sync_unique_validators(super().get_validators(), excluded_fields=('control_id',))

    def validate(self, attrs):
        attrs = super().validate(attrs)
        validate_drf_unique_sync_field(
            SchoolExamInfraction, self.instance, attrs, 'control_id', _("معرف الكنترول مسجل مسبقاً لمخالفة أخرى.")
        )
        sse = attrs.get('student_subject_enrollment') or getattr(self.instance, 'student_subject_enrollment', None)
        if sse:
            attrs.setdefault('student', sse.student)
            attrs.setdefault('academic_year', sse.academic_year)
        return attrs
