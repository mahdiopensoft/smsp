from rest_framework import serializers
from django.utils.translation import gettext_lazy as _
from academic.models.schools.SchoolTypeOfGrade import SchoolTypeOfGrade
from academic.utils.sync_validators import strip_sync_unique_validators, validate_drf_unique_sync_field
from academic.validators import (
    validate_arabic_text,
    validate_code_format,
    validate_english_text,
    validate_note_length,
    validate_numeric_order_str,
    validate_strict_int,
)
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
        raw_name_ar = attrs.get('name_ar') if 'name_ar' in attrs else getattr(self.instance, 'name_ar', '')
        try:
            name_ar = validate_arabic_text(raw_name_ar, label=_("اسم نوع الدرجة بالعربي"), required=True)
        except serializers.ValidationError as exc:
            raise serializers.ValidationError({'name_ar': exc.detail})
        attrs['name_ar'] = name_ar

        qs = SchoolTypeOfGrade.objects.filter(name_ar__iexact=name_ar, is_deleted=False)
        if instance_id:
            qs = qs.exclude(id=instance_id)
        if qs.exists():
            raise serializers.ValidationError({'name_ar': _("اسم نوع الدرجة مسجل مسبقاً.")})

        raw_code = attrs.get('code') if 'code' in attrs else getattr(self.instance, 'code', None)
        try:
            code = validate_code_format(raw_code, label=_("رمز البند"), required=False, max_length=20)
        except serializers.ValidationError as exc:
            raise serializers.ValidationError({'code': exc.detail})
        if 'code' in attrs:
            attrs['code'] = code
        if code:
            cqs = SchoolTypeOfGrade.objects.filter(code__iexact=code, is_deleted=False)
            if instance_id:
                cqs = cqs.exclude(id=instance_id)
            if cqs.exists():
                raise serializers.ValidationError({'code': _("رمز البند مسجل مسبقاً لنوع درجة آخر.")})

        raw_name_en = attrs.get('name_en') if 'name_en' in attrs else getattr(self.instance, 'name_en', None)
        try:
            name_en = validate_english_text(raw_name_en, label=_("الاسم الإنجليزي"), required=False)
        except serializers.ValidationError as exc:
            raise serializers.ValidationError({'name_en': exc.detail})
        if 'name_en' in attrs:
            attrs['name_en'] = name_en
        if name_en:
            eqs = SchoolTypeOfGrade.objects.filter(name_en__iexact=name_en, is_deleted=False)
            if instance_id:
                eqs = eqs.exclude(id=instance_id)
            if eqs.exists():
                raise serializers.ValidationError({'name_en': _("الاسم الإنجليزي مسجل مسبقاً لنوع درجة آخر.")})

        if 'order' in attrs:
            try:
                attrs['order'] = validate_numeric_order_str(attrs.get('order'), label=_("ترتيب البند"), min_value=0, max_value=9999)
            except serializers.ValidationError as exc:
                raise serializers.ValidationError({'order': exc.detail})

        if 'description' in attrs:
            try:
                attrs['description'] = validate_note_length(attrs.get('description'), label=_("الوصف"), max_length=250)
            except serializers.ValidationError as exc:
                raise serializers.ValidationError({'description': exc.detail})

        if 'control_id' in attrs and attrs['control_id'] is not None:
            try:
                attrs['control_id'] = validate_strict_int(attrs['control_id'], label=_("معرف الكنترول"), min_value=1)
            except serializers.ValidationError as exc:
                raise serializers.ValidationError({'control_id': exc.detail})

        validate_drf_unique_sync_field(
            SchoolTypeOfGrade, self.instance, attrs, 'control_id', _("معرف الكنترول مسجل مسبقاً لنوع درجة آخر.")
        )
        return attrs
