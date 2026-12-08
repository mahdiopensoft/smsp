from rest_framework import serializers
from django.utils.translation import gettext_lazy as _
from academic.models.common.Religion import Religion
from academic.utils.sync_validators import strip_sync_unique_validators, validate_drf_unique_sync_field
from config.imports.viewmodel_core import DynamicFieldsModelSerializer


class ReligionSerializer(DynamicFieldsModelSerializer):
    class Meta:
        model = Religion
        fields = '__all__'
        read_only_fields = ['id', 'created_at', 'updated_at', 'deleted_at', 'is_deleted']

    def get_validators(self):
        return strip_sync_unique_validators(super().get_validators(), excluded_fields=('control_id', 'ex_id', 'code', 'name_ar'))

    def validate(self, attrs):
        attrs = super().validate(attrs)
        validate_drf_unique_sync_field(Religion, self.instance, attrs, 'control_id', _("معرف الكنترول مسجل مسبقاً لديانة أخرى."))
        validate_drf_unique_sync_field(Religion, self.instance, attrs, 'ex_id', _("المعرف الخارجي مسجل مسبقاً لديانة أخرى."))
        validate_drf_unique_sync_field(Religion, self.instance, attrs, 'code', _("كود الديانة مسجل مسبقاً."))
        validate_drf_unique_sync_field(Religion, self.instance, attrs, 'name_ar', _("اسم الديانة مسجل مسبقاً."))
        return attrs
