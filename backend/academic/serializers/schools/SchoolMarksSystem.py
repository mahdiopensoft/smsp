from rest_framework import serializers
from django.utils.translation import gettext_lazy as _
from academic.models.schools.SchoolMarksSystem import SchoolMarksSystem
from academic.utils.sync_validators import strip_sync_unique_validators, validate_drf_unique_sync_field
from config.imports.viewmodel_core import DynamicFieldsModelSerializer


class SchoolMarksSystemSerializer(DynamicFieldsModelSerializer):
    name_ar = serializers.CharField(source='name', read_only=True)
    display_name = serializers.CharField(read_only=True)
    plans_count = serializers.SerializerMethodField()
    plans_grade_sum = serializers.SerializerMethodField()
    is_distribution_complete = serializers.SerializerMethodField()

    class Meta:
        model = SchoolMarksSystem
        fields = '__all__'
        read_only_fields = ['id', 'created_at', 'updated_at', 'deleted_at', 'is_deleted']

    def get_plans_count(self, obj):
        if hasattr(obj, '_plans_count'):
            return obj._plans_count or 0
        return obj.plans.filter(is_deleted=False).count()

    def get_plans_grade_sum(self, obj):
        if hasattr(obj, '_plans_grade_sum'):
            return obj._plans_grade_sum or 0
        return sum(obj.plans.filter(is_deleted=False).values_list('grade', flat=True))

    def get_is_distribution_complete(self, obj):
        return (
            self.get_plans_count(obj) == int(obj.num_number or 0)
            and self.get_plans_grade_sum(obj) == int(obj.max_grade or 0)
        )

    def get_validators(self):
        return strip_sync_unique_validators(super().get_validators(), ('control_id', 'name'))

    def validate(self, attrs):
        instance_id = self.instance.id if self.instance else None
        name = (attrs.get('name', getattr(self.instance, 'name', '')) or '').strip()
        if not name:
            raise serializers.ValidationError({'name': _("اسم نظام الدرجات مطلوب.")})
        attrs['name'] = name

        qs = SchoolMarksSystem.objects.filter(name__iexact=name, is_deleted=False)
        if instance_id:
            qs = qs.exclude(id=instance_id)
        if qs.exists():
            raise serializers.ValidationError({'name': _("اسم نظام الدرجات مسجل مسبقاً.")})

        max_grade = attrs.get('max_grade', getattr(self.instance, 'max_grade', 100))
        min_grade = attrs.get('min_grade', getattr(self.instance, 'min_grade', 49))
        if min_grade is not None and max_grade is not None and min_grade >= max_grade:
            raise serializers.ValidationError({'min_grade': _("النهاية الصغرى يجب أن تكون أقل من النهاية العظمى.")})

        num_number = attrs.get('num_number', getattr(self.instance, 'num_number', 1))
        if num_number is not None and num_number < 1:
            raise serializers.ValidationError({'num_number': _("عدد بنود التوزيع يجب أن يكون 1 على الأقل.")})

        validate_drf_unique_sync_field(
            SchoolMarksSystem, self.instance, attrs, 'control_id', _("معرف الكنترول مسجل مسبقاً لنظام درجات آخر.")
        )
        return attrs
