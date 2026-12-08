from rest_framework import serializers
from django.utils.translation import gettext_lazy as _
from academic.models.common.Guardian import Guardian
from academic.utils.sync_validators import strip_sync_unique_validators, validate_drf_unique_sync_field
from config.imports.viewmodel_core import DynamicFieldsModelSerializer


class GuardianSerializer(DynamicFieldsModelSerializer):
    identity_type_display = serializers.CharField(source='get_identity_type_display', read_only=True)

    class Meta:
        model = Guardian
        fields = '__all__'
        read_only_fields = ['id', 'created_at', 'updated_at', 'deleted_at', 'is_deleted']

    def get_validators(self):
        return strip_sync_unique_validators(
            super().get_validators(),
            excluded_fields=('control_id', 'ex_id', 'identity_number', 'phone_number'),
        )

    def validate(self, attrs):
        attrs = super().validate(attrs)
        validate_drf_unique_sync_field(Guardian, self.instance, attrs, 'control_id', _("معرف الكنترول مسجل مسبقاً لولي أمر آخر."))
        validate_drf_unique_sync_field(Guardian, self.instance, attrs, 'ex_id', _("المعرف الخارجي مسجل مسبقاً لولي أمر آخر."))
        validate_drf_unique_sync_field(Guardian, self.instance, attrs, 'identity_number', _("رقم الهوية مسجل مسبقاً لولي أمر آخر."))
        validate_drf_unique_sync_field(Guardian, self.instance, attrs, 'phone_number', _("رقم الهاتف مسجل مسبقاً لولي أمر آخر."))
        return attrs
