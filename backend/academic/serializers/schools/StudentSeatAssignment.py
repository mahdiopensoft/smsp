from django.utils.translation import gettext_lazy as _
from rest_framework import serializers
from academic.models.schools.StudentSeatAssignment import StudentSeatAssignment
from academic.utils.sync_validators import strip_sync_unique_validators
from config.imports.viewmodel_core import DynamicFieldsModelSerializer


class StudentSeatAssignmentSerializer(DynamicFieldsModelSerializer):
    student_name = serializers.CharField(source='student.name_ar', read_only=True)
    academic_number = serializers.IntegerField(source='student.academic_number', read_only=True)
    exam_center_name = serializers.CharField(source='exam_center.name_ar', read_only=True)
    exam_center_code = serializers.CharField(source='exam_center.code', read_only=True)
    committee_name = serializers.CharField(source='committee.name', read_only=True)
    year_name = serializers.CharField(source='academic_year.name', read_only=True)
    exam_round_display = serializers.CharField(source='get_exam_round_display', read_only=True)

    class Meta:
        model = StudentSeatAssignment
        fields = '__all__'
        read_only_fields = ['id', 'created_at', 'updated_at', 'deleted_at', 'is_deleted']
        extra_kwargs = {
            'student': {'required': False},
        }

    def get_validators(self):
        return strip_sync_unique_validators(
            super().get_validators(),
            ('enrollment', 'exam_round', 'is_retake', 'seat_number', 'secret_number', 'academic_year', 'control_source_model', 'control_id'),
        )

    def validate(self, attrs):
        attrs = super().validate(attrs)
        enrollment = attrs.get('enrollment') if 'enrollment' in attrs else getattr(self.instance, 'enrollment', None)
        if enrollment and 'student' not in attrs:
            attrs['student'] = enrollment.student
        if enrollment and not attrs.get('academic_year') and not getattr(self.instance, 'academic_year_id', None):
            attrs['academic_year'] = enrollment.academic_year

        ctrl_id = attrs.get('control_id') if 'control_id' in attrs else getattr(self.instance, 'control_id', None)
        src_model = attrs.get('control_source_model') if 'control_source_model' in attrs else getattr(self.instance, 'control_source_model', StudentSeatAssignment.SourceModel.SEAT)
        if ctrl_id is not None:
            qs = StudentSeatAssignment.objects.filter(control_source_model=src_model, control_id=ctrl_id, is_deleted=False)
            if self.instance and self.instance.pk:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise serializers.ValidationError({'control_id': _("معرف الكنترول مسجل مسبقاً لتعيين رقم جلوس آخر.")})
        return attrs
