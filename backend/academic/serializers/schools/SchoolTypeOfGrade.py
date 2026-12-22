from rest_framework import serializers
from django.utils.translation import gettext_lazy as _
from academic.models.schools.SchoolTypeOfGrade import SchoolTypeOfGrade
from academic.utils.sync_validators import strip_sync_unique_validators, validate_drf_unique_sync_field
from config.imports.viewmodel_core import DynamicFieldsModelSerializer


class SchoolTypeOfGradeSerializer(DynamicFieldsModelSerializer):
    category_display = serializers.CharField(source='get_category_display', read_only=True)
    category__display = serializers.CharField(source='get_category_display', read_only=True)

    class Meta:
        model = SchoolTypeOfGrade
        fields = '__all__'
        read_only_fields = ['id', 'created_at', 'updated_at', 'deleted_at', 'is_deleted']

    def get_validators(self):
        return strip_sync_unique_validators(
            super().get_validators(),
            ('control_id', 'name_ar', 'name_en', 'code'),
        )

    def to_internal_value(self, data):
        if hasattr(data, 'copy'):
            data = data.copy()
        elif isinstance(data, dict):
            data = dict(data)
        if isinstance(data, dict):
            for field in ('name_en', 'code', 'order', 'description'):
                if field in data and isinstance(data[field], str):
                    data[field] = data[field].strip() or None
        return super().to_internal_value(data)

    def validate(self, attrs):
        instance_id = self.instance.id if self.instance else None
        name_ar = (attrs.get('name_ar', getattr(self.instance, 'name_ar', '')) or '').strip()
        if not name_ar:
            raise serializers.ValidationError({'name_ar': _("اسم نوع الدرجة بالعربي مطلوب.")})
        attrs['name_ar'] = name_ar

        qs = SchoolTypeOfGrade.objects.filter(name_ar__iexact=name_ar, is_deleted=False)
        if instance_id:
            qs = qs.exclude(id=instance_id)
        if qs.exists():
            raise serializers.ValidationError({'name_ar': _("اسم نوع الدرجة مسجل مسبقاً.")})

        code = attrs.get('code', getattr(self.instance, 'code', None))
        if code:
            cqs = SchoolTypeOfGrade.objects.filter(code__iexact=code, is_deleted=False)
            if instance_id:
                cqs = cqs.exclude(id=instance_id)
            if cqs.exists():
                raise serializers.ValidationError({'code': _("رمز البند مسجل مسبقاً لنوع درجة آخر.")})

        name_en = attrs.get('name_en', getattr(self.instance, 'name_en', None))
        if name_en:
            eqs = SchoolTypeOfGrade.objects.filter(name_en__iexact=name_en, is_deleted=False)
            if instance_id:
                eqs = eqs.exclude(id=instance_id)
            if eqs.exists():
                raise serializers.ValidationError({'name_en': _("الاسم الإنجليزي مسجل مسبقاً لنوع درجة آخر.")})

        validate_drf_unique_sync_field(
            SchoolTypeOfGrade, self.instance, attrs, 'control_id', _("معرف الكنترول مسجل مسبقاً لنوع درجة آخر.")
        )
        return attrs
