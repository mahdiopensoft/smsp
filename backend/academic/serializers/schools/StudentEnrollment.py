from django.utils.translation import gettext_lazy as _
from rest_framework import serializers
from academic.models.schools.StudentEnrollment import StudentEnrollment
from academic.utils.sync_validators import strip_sync_unique_validators, validate_drf_unique_sync_field
from config.imports.viewmodel_core import DynamicFieldsModelSerializer


class StudentEnrollmentSerializer(DynamicFieldsModelSerializer):
    student_name = serializers.CharField(source='student.name_ar', read_only=True)
    academic_number = serializers.IntegerField(source='student.academic_number', read_only=True)
    organization_name = serializers.CharField(source='organization.name_ar', read_only=True)
    class_track_name = serializers.CharField(source='class_track.full_name', read_only=True)
    section_name = serializers.CharField(source='section.name_ar', read_only=True)
    year_name = serializers.CharField(source='academic_year.name', read_only=True)
    study_mode_display = serializers.CharField(source='get_study_mode_display', read_only=True)
    eligibility_status_display = serializers.CharField(source='get_eligibility_status_display', read_only=True)
    progress_status_display = serializers.CharField(source='get_progress_status_display', read_only=True)

    class Meta:
        model = StudentEnrollment
        fields = '__all__'
        read_only_fields = ['id', 'created_at', 'updated_at', 'deleted_at', 'is_deleted']

    def get_validators(self):
        return strip_sync_unique_validators(super().get_validators(), ('control_id', 'student', 'academic_year'))

    def validate(self, attrs):
        attrs = super().validate(attrs)
        validate_drf_unique_sync_field(StudentEnrollment, self.instance, attrs, 'control_id', _("معرف قيد الكنترول مسجل مسبقاً لقيد آخر."))
        st = attrs.get('student') if 'student' in attrs else getattr(self.instance, 'student', None)
        yr = attrs.get('academic_year') if 'academic_year' in attrs else getattr(self.instance, 'academic_year', None)
        st_id = st.id if hasattr(st, 'id') else st
        yr_id = yr.id if hasattr(yr, 'id') else yr
        if st_id and yr_id:
            qs = StudentEnrollment.objects.filter(student_id=st_id, academic_year_id=yr_id, is_deleted=False)
            if self.instance and self.instance.pk:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise serializers.ValidationError(_("الطالب مقيد بالفعل في هذه السنة الدراسية."))
        return attrs
