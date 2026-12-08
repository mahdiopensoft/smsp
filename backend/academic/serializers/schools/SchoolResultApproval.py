from rest_framework import serializers
from django.utils.translation import gettext_lazy as _
from academic.models.schools.SchoolResultApproval import SchoolResultApproval
from academic.utils.sync_validators import strip_sync_unique_validators, validate_drf_unique_sync_field
from config.imports.viewmodel_core import DynamicFieldsModelSerializer


class SchoolResultApprovalSerializer(DynamicFieldsModelSerializer):
    organization_name = serializers.CharField(source='organization.name_ar', read_only=True)
    academic_year_name = serializers.CharField(source='academic_year.__str__', read_only=True)
    school_status_display = serializers.CharField(source='get_school_status_display', read_only=True)
    directorate_status_display = serializers.CharField(source='get_directorate_status_display', read_only=True)
    governorate_status_display = serializers.CharField(source='get_governorate_status_display', read_only=True)
    ministry_status_display = serializers.CharField(source='get_ministry_status_display', read_only=True)

    class Meta:
        model = SchoolResultApproval
        fields = '__all__'
        read_only_fields = ['id', 'created_at', 'updated_at', 'deleted_at', 'is_deleted']

    def get_validators(self):
        return strip_sync_unique_validators(super().get_validators(), excluded_fields=('control_id', 'organization', 'academic_year'))

    def validate(self, attrs):
        attrs = super().validate(attrs)
        validate_drf_unique_sync_field(SchoolResultApproval, self.instance, attrs, 'control_id', _("معرف الكنترول مسجل مسبقاً لسجل اعتماد آخر."))
        return attrs
