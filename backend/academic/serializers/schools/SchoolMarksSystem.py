from rest_framework import serializers
from django.utils.translation import gettext_lazy as _
from academic.models.schools.SchoolMarksSystem import SchoolMarksSystem
from academic.utils.sync_validators import strip_sync_unique_validators, validate_drf_unique_sync_field
from academic.validators import normalize_required_str, validate_strict_int
from config.imports.viewmodel_core import DynamicFieldsModelSerializer


class SchoolMarksSystemSerializer(DynamicFieldsModelSerializer):
    name_ar = serializers.CharField(source='name', read_only=True)
    display_name = serializers.CharField(read_only=True)
    plans_count = serializers.SerializerMethodField()
    plans_grade_sum = serializers.SerializerMethodField()
    is_distribution_complete = serializers.SerializerMethodField()
    distribution_warning = serializers.SerializerMethodField()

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

    def get_distribution_warning(self, obj):
        plans_count = self.get_plans_count(obj)
        if plans_count <= 0:
            return None
        if not self.get_is_distribution_complete(obj):
            return (
                f"تنبيه: خطة توزيع الدرجات الحالية ({plans_count} بنود بمجموع {self.get_plans_grade_sum(obj)}) "
                f"لا تطابق إعدادات النظام ({obj.num_number} بنود / نهاية عظمى {obj.max_grade})؛ يرجى تحديث التوزيع."
            )
        return None

    def get_validators(self):
        return strip_sync_unique_validators(super().get_validators(), ('control_id', 'name'))

    def validate(self, attrs):
        instance_id = self.instance.id if self.instance else None
        raw_name = attrs.get('name') if 'name' in attrs else getattr(self.instance, 'name', '')
        try:
            name = normalize_required_str(raw_name, label=_("اسم نظام الدرجات"))
        except serializers.ValidationError as exc:
            raise serializers.ValidationError({'name': exc.detail})
        if len(name) < 2:
            raise serializers.ValidationError({'name': _("اسم نظام الدرجات يجب أن يتكون من حرفين على الأقل.")})
        attrs['name'] = name

        qs = SchoolMarksSystem.objects.filter(name__iexact=name, is_deleted=False)
        if instance_id:
            qs = qs.exclude(id=instance_id)
        if qs.exists():
            raise serializers.ValidationError({'name': _("اسم نظام الدرجات مسجل مسبقاً.")})

        raw_max = attrs.get('max_grade') if 'max_grade' in attrs else getattr(self.instance, 'max_grade', 100)
        raw_min = attrs.get('min_grade') if 'min_grade' in attrs else getattr(self.instance, 'min_grade', 49)
        raw_num = attrs.get('num_number') if 'num_number' in attrs else getattr(self.instance, 'num_number', 1)

        try:
            max_grade = validate_strict_int(raw_max, label=_("النهاية العظمى"), min_value=1, max_value=500, allow_null=False)
        except serializers.ValidationError as exc:
            raise serializers.ValidationError({'max_grade': exc.detail})
        try:
            min_grade = validate_strict_int(raw_min, label=_("النهاية الصغرى"), min_value=0, max_value=499, allow_null=False)
        except serializers.ValidationError as exc:
            raise serializers.ValidationError({'min_grade': exc.detail})
        try:
            num_number = validate_strict_int(raw_num, label=_("عدد بنود التوزيع"), min_value=1, max_value=20, allow_null=False)
        except serializers.ValidationError as exc:
            raise serializers.ValidationError({'num_number': exc.detail})

        if 'max_grade' in attrs:
            attrs['max_grade'] = max_grade
        if 'min_grade' in attrs:
            attrs['min_grade'] = min_grade
        if 'num_number' in attrs:
            attrs['num_number'] = num_number

        if min_grade >= max_grade:
            raise serializers.ValidationError({'min_grade': _("النهاية الصغرى يجب أن تكون أقل من النهاية العظمى.")})

        if 'control_id' in attrs and attrs['control_id'] is not None:
            try:
                attrs['control_id'] = validate_strict_int(attrs['control_id'], label=_("معرف الكنترول"), min_value=1)
            except serializers.ValidationError as exc:
                raise serializers.ValidationError({'control_id': exc.detail})

        validate_drf_unique_sync_field(
            SchoolMarksSystem, self.instance, attrs, 'control_id', _("معرف الكنترول مسجل مسبقاً لنظام درجات آخر.")
        )
        return attrs
