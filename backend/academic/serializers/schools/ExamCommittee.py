from django.utils.translation import gettext_lazy as _
from rest_framework import serializers
from academic.models.schools.ExamCommittee import ExamCommittee
from academic.utils.sync_validators import strip_sync_unique_validators, validate_drf_unique_sync_field
from config.imports.viewmodel_core import DynamicFieldsModelSerializer


class ExamCommitteeSerializer(DynamicFieldsModelSerializer):
    exam_center_name = serializers.CharField(source='exam_center.name_ar', read_only=True)
    exam_center_code = serializers.CharField(source='exam_center.code', read_only=True)
    year_name = serializers.CharField(source='academic_year.name', read_only=True)

    class Meta:
        model = ExamCommittee
        fields = '__all__'
        read_only_fields = ['id', 'created_at', 'updated_at', 'deleted_at', 'is_deleted']

    def get_validators(self):
        return strip_sync_unique_validators(super().get_validators(), ('control_id', 'exam_center', 'name'))

    def validate(self, attrs):
        attrs = super().validate(attrs)
        validate_drf_unique_sync_field(ExamCommittee, self.instance, attrs, 'control_id', _("معرف الكنترول مسجل مسبقاً للجنة أخرى."))
        center = attrs.get('exam_center') if 'exam_center' in attrs else getattr(self.instance, 'exam_center', None)
        name = attrs.get('name') if 'name' in attrs else getattr(self.instance, 'name', None)
        center_id = center.id if hasattr(center, 'id') else center
        if center_id and name:
            qs = ExamCommittee.objects.filter(exam_center_id=center_id, name=str(name).strip(), is_deleted=False)
            if self.instance and self.instance.pk:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise serializers.ValidationError({'name': _("اسم اللجنة مسجل مسبقاً في نفس المركز الامتحاني.")})
        return attrs
