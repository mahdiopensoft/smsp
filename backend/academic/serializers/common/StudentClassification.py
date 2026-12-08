from rest_framework import serializers
from django.utils.translation import gettext_lazy as _
from academic.models.common.StudentClassification import StudentClassification
from academic.utils.sync_validators import strip_sync_unique_validators, validate_drf_unique_sync_field
from config.imports.viewmodel_core import DynamicFieldsModelSerializer


class StudentClassificationSerializer(DynamicFieldsModelSerializer):
    class Meta:
        model = StudentClassification
        fields = '__all__'
        read_only_fields = ['id', 'created_at', 'updated_at', 'deleted_at', 'is_deleted']

    def get_validators(self):
        return strip_sync_unique_validators(super().get_validators(), excluded_fields=('control_id', 'name'))

    def validate(self, attrs):
        attrs = super().validate(attrs)
        validate_drf_unique_sync_field(StudentClassification, self.instance, attrs, 'control_id', _("معرف الكنترول مسجل مسبقاً لتصنيف آخر."))
        validate_drf_unique_sync_field(StudentClassification, self.instance, attrs, 'name', _("اسم التصنيف مسجل مسبقاً."))
        return attrs
