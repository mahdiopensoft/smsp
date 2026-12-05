from django.utils.translation import gettext_lazy as _
from rest_framework import serializers
from academic.models.schools.ExamCenter import ExamCenter
from academic.utils.sync_validators import strip_sync_unique_validators, validate_drf_unique_sync_field
from config.imports.viewmodel_core import DynamicFieldsModelSerializer


class ExamCenterSerializer(DynamicFieldsModelSerializer):
    organization_name = serializers.CharField(source='organization.name_ar', read_only=True)
    year_name = serializers.CharField(source='academic_year.name', read_only=True)
    governorate_name = serializers.CharField(source='governorate.name_ar', read_only=True)
    directorate_name = serializers.CharField(source='directorate.name_ar', read_only=True)
    name = serializers.CharField(source='name_ar', read_only=True)

    class Meta:
        model = ExamCenter
        fields = '__all__'
        read_only_fields = ['id', 'created_at', 'updated_at', 'deleted_at', 'is_deleted']

    def get_validators(self):
        return strip_sync_unique_validators(super().get_validators(), ('control_id', 'code', 'name_ar', 'academic_year'))

    def validate(self, attrs):
        attrs = super().validate(attrs)
        validate_drf_unique_sync_field(ExamCenter, self.instance, attrs, 'control_id', _("معرف الكنترول مسجل مسبقاً لمركز امتحاني آخر."))
        code = attrs.get('code') if 'code' in attrs else getattr(self.instance, 'code', None)
        year = attrs.get('academic_year') if 'academic_year' in attrs else getattr(self.instance, 'academic_year', None)
        year_id = year.id if hasattr(year, 'id') else year
        if code:
            qs = ExamCenter.objects.filter(code=str(code).strip(), academic_year_id=year_id, is_deleted=False)
            if self.instance and self.instance.pk:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise serializers.ValidationError({'code': _("رمز المركز الامتحاني مسجل مسبقاً في نفس السنة الدراسية.")})
        return attrs
