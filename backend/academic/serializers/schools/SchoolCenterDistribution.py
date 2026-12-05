from django.utils.translation import gettext_lazy as _
from rest_framework import serializers
from academic.models.schools.SchoolCenterDistribution import SchoolCenterDistribution
from academic.utils.sync_validators import strip_sync_unique_validators, validate_drf_unique_sync_field
from config.imports.viewmodel_core import DynamicFieldsModelSerializer


class SchoolCenterDistributionSerializer(DynamicFieldsModelSerializer):
    exam_center_name = serializers.CharField(source='exam_center.name_ar', read_only=True)
    exam_center_code = serializers.CharField(source='exam_center.code', read_only=True)
    organization_name = serializers.CharField(source='organization.name_ar', read_only=True)
    year_name = serializers.CharField(source='academic_year.name', read_only=True)

    class Meta:
        model = SchoolCenterDistribution
        fields = '__all__'
        read_only_fields = ['id', 'created_at', 'updated_at', 'deleted_at', 'is_deleted']

    def get_validators(self):
        return strip_sync_unique_validators(super().get_validators(), ('control_id', 'academic_year', 'organization', 'exam_center'))

    def validate(self, attrs):
        attrs = super().validate(attrs)
        validate_drf_unique_sync_field(SchoolCenterDistribution, self.instance, attrs, 'control_id', _("معرف الكنترول مسجل مسبقاً لتوزيع آخر."))
        year = attrs.get('academic_year') if 'academic_year' in attrs else getattr(self.instance, 'academic_year', None)
        org = attrs.get('organization') if 'organization' in attrs else getattr(self.instance, 'organization', None)
        center = attrs.get('exam_center') if 'exam_center' in attrs else getattr(self.instance, 'exam_center', None)
        y_id = year.id if hasattr(year, 'id') else year
        o_id = org.id if hasattr(org, 'id') else org
        c_id = center.id if hasattr(center, 'id') else center
        if y_id and o_id and c_id:
            qs = SchoolCenterDistribution.objects.filter(
                academic_year_id=y_id,
                organization_id=o_id,
                exam_center_id=c_id,
                is_deleted=False,
            )
            if self.instance and self.instance.pk:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise serializers.ValidationError(_("تم تسجيل توزيع هذه المدرسة على نفس المركز في هذه السنة مسبقاً."))
        return attrs
