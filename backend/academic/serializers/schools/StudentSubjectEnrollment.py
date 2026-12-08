from rest_framework import serializers
from academic.choices.school_choices import StudentSubjectStatusChoice
from academic.models.schools.StudentSubjectEnrollment import StudentSubjectEnrollment
from academic.utils.sync_validators import strip_sync_unique_validators
from config.imports.viewmodel_core import DynamicFieldsModelSerializer


class StudentSubjectEnrollmentSerializer(DynamicFieldsModelSerializer):
    student_name = serializers.CharField(source='student.name_ar', read_only=True)
    student_academic_number = serializers.IntegerField(source='student.academic_number', read_only=True)
    class_subject_name = serializers.CharField(source='class_subject.__str__', read_only=True)
    academic_year_name = serializers.CharField(source='academic_year.__str__', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    is_exam_barred = serializers.BooleanField(read_only=True)

    class Meta:
        model = StudentSubjectEnrollment
        fields = '__all__'
        read_only_fields = ['id', 'created_at', 'updated_at', 'deleted_at', 'is_deleted']

    def get_validators(self):
        return strip_sync_unique_validators(
            super().get_validators(),
            excluded_fields=('control_id', 'control_source_model', 'enrollment', 'class_subject', 'is_retake'),
        )

    def validate(self, attrs):
        attrs = super().validate(attrs)
        enrollment = attrs.get('enrollment') or getattr(self.instance, 'enrollment', None)
        if enrollment:
            attrs.setdefault('student', enrollment.student)
            attrs.setdefault('academic_year', enrollment.academic_year)
        if 'status' in attrs:
            attrs['status'] = StudentSubjectStatusChoice.normalize(attrs['status'])
        return attrs
