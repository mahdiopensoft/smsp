from rest_framework import serializers
from django.utils.translation import gettext_lazy as _
from academic.models.schools.StudentSpecialCaseRecord import StudentSpecialCaseRecord
from academic.utils.sync_validators import strip_sync_unique_validators, validate_drf_unique_sync_field
from config.imports.viewmodel_core import DynamicFieldsModelSerializer


class StudentSpecialCaseRecordSerializer(DynamicFieldsModelSerializer):
    student_name = serializers.CharField(source='student.name_ar', read_only=True)
    case_type_name = serializers.CharField(source='case_type.name', read_only=True)
    class_subject_name = serializers.CharField(source='class_subject.__str__', read_only=True)
    academic_year_name = serializers.CharField(source='academic_year.__str__', read_only=True)

    class Meta:
        model = StudentSpecialCaseRecord
        fields = '__all__'
        read_only_fields = ['id', 'created_at', 'updated_at', 'deleted_at', 'is_deleted']

    def get_validators(self):
        return strip_sync_unique_validators(
            super().get_validators(),
            excluded_fields=('control_id', 'enrollment', 'case_type', 'class_subject'),
        )

    def validate(self, attrs):
        attrs = super().validate(attrs)
        validate_drf_unique_sync_field(StudentSpecialCaseRecord, self.instance, attrs, 'control_id', _("معرف الكنترول مسجل مسبقاً لحالة خاصة أخرى."))
        enrollment = attrs.get('enrollment') or getattr(self.instance, 'enrollment', None)
        if enrollment:
            attrs.setdefault('student', enrollment.student)
            attrs.setdefault('academic_year', enrollment.academic_year)
        return attrs
