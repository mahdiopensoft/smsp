from rest_framework import serializers
from django.utils.translation import gettext_lazy as _
from academic.models.schools.SchoolSection import SchoolSection
from academic.utils.sync_validators import strip_sync_unique_validators, validate_drf_unique_sync_field
from config.imports.viewmodel_core import DynamicFieldsModelSerializer


class SchoolSectionSerializer(DynamicFieldsModelSerializer):
    organization_name = serializers.CharField(source='organization.name_ar', read_only=True)

    class Meta:
        model = SchoolSection
        fields = '__all__'
        read_only_fields = ['id', 'created_at', 'deleted_at', 'is_deleted']

    def get_validators(self):
        return strip_sync_unique_validators(super().get_validators(), excluded_fields=('control_id',))

    def validate(self, attrs):
        attrs = super().validate(attrs)
        validate_drf_unique_sync_field(
            SchoolSection, self.instance, attrs, 'control_id', _("معرف الكنترول مسجل مسبقاً لشعبة أخرى.")
        )
        return attrs
