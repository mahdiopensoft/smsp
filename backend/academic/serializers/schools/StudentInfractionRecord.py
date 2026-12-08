from rest_framework import serializers
from django.utils.translation import gettext_lazy as _
from academic.models.schools.StudentInfractionRecord import StudentInfractionRecord
from academic.utils.sync_validators import strip_sync_unique_validators, validate_drf_unique_sync_field
from config.imports.viewmodel_core import DynamicFieldsModelSerializer


class StudentInfractionRecordSerializer(DynamicFieldsModelSerializer):
    student_name = serializers.CharField(source='student.name_ar', read_only=True)
    class_subject_name = serializers.CharField(source='class_subject.__str__', read_only=True)
    academic_year_name = serializers.CharField(source='academic_year.__str__', read_only=True)
    infraction_type_display = serializers.CharField(source='get_infraction_type_display', read_only=True)
    sanction_type_display = serializers.CharField(source='get_sanction_type_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    bars_from_exam = serializers.BooleanField(read_only=True)

    class Meta:
        model = StudentInfractionRecord
        fields = '__all__'
        read_only_fields = ['id', 'created_at', 'updated_at', 'deleted_at', 'is_deleted']

    def get_validators(self):
        return strip_sync_unique_validators(super().get_validators(), excluded_fields=('control_id',))

    def validate(self, attrs):
        attrs = super().validate(attrs)
        validate_drf_unique_sync_field(StudentInfractionRecord, self.instance, attrs, 'control_id', _("معرف الكنترول مسجل مسبقاً لمخالفة أخرى."))
        student_subject = attrs.get('student_subject') or getattr(self.instance, 'student_subject', None)
        if student_subject:
            attrs.setdefault('enrollment', student_subject.enrollment)
            attrs.setdefault('class_subject', student_subject.class_subject)
        enrollment = attrs.get('enrollment') or getattr(self.instance, 'enrollment', None)
        if enrollment:
            attrs.setdefault('student', enrollment.student)
            attrs.setdefault('academic_year', enrollment.academic_year)
        return attrs
