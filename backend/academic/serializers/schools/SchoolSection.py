from rest_framework import serializers
from django.utils.translation import gettext_lazy as _
from academic.models.schools.SchoolSection import SchoolSection
from academic.utils.sync_validators import strip_sync_unique_validators, validate_drf_unique_sync_field
from config.imports.viewmodel_core import DynamicFieldsModelSerializer

class SchoolSectionSerializer(DynamicFieldsModelSerializer):
    organization_name = serializers.CharField(source='organization.name_ar', read_only=True)
    class_track_name = serializers.CharField(source='class_track.full_name', read_only=True)
    year_name = serializers.CharField(source='academic_year.name', read_only=True)
    gender_display = serializers.CharField(source='get_gender_display', read_only=True)
    governorate_id = serializers.SerializerMethodField(read_only=True)
    directorate_id = serializers.SerializerMethodField(read_only=True)
    governorate = serializers.SerializerMethodField(read_only=True)
    directorate = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = SchoolSection
        fields = '__all__'
        read_only_fields = ['id', 'created_at', 'updated_at', 'deleted_at', 'is_deleted']

    def get_directorate_id(self, obj):
        if not obj.organization:
            return None
        from academic.utils.organization_helpers import resolve_core_org_geo_ids
        _, dir_id = resolve_core_org_geo_ids(obj.organization)
        return dir_id

    def get_governorate_id(self, obj):
        if not obj.organization:
            return None
        from academic.utils.organization_helpers import resolve_core_org_geo_ids
        gov_id, _ = resolve_core_org_geo_ids(obj.organization)
        return gov_id

    def get_directorate(self, obj):
        return self.get_directorate_id(obj)

    def get_governorate(self, obj):
        return self.get_governorate_id(obj)

    def get_validators(self):
        return strip_sync_unique_validators(super().get_validators(), ('control_id',))

    def validate(self, attrs):
        validate_drf_unique_sync_field(SchoolSection, self.instance, attrs, 'control_id', _("معرف الكنترول مسجل مسبقاً لشعبة أخرى."))
        return super().validate(attrs)

    def create(self, validated_data):
        validated_data.pop('governorate', None)
        validated_data.pop('directorate', None)
        return super().create(validated_data)

    def update(self, instance, validated_data):
        validated_data.pop('governorate', None)
        validated_data.pop('directorate', None)
        return super().update(instance, validated_data)
