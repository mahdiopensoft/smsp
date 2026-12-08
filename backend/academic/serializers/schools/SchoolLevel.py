from rest_framework import serializers
from django.utils.translation import gettext_lazy as _
from academic.choices.school_choices import normalize_class_type_value, normalize_stage_value
from academic.models.schools.SchoolLevel import SchoolLevel
from academic.utils.sync_validators import strip_sync_unique_validators, validate_drf_unique_sync_field
from config.imports.viewmodel_core import DynamicFieldsModelSerializer

class SchoolLevelSerializer(DynamicFieldsModelSerializer):
    stage_name = serializers.CharField(source='get_stage_display', read_only=True)
    phase = serializers.IntegerField(source='stage', read_only=True)
    phase__display = serializers.CharField(source='get_stage_display', read_only=True)
    class_order = serializers.IntegerField(source='order', read_only=True)
    type = serializers.IntegerField(source='level_type', read_only=True)
    type__display = serializers.CharField(source='get_level_type_display', read_only=True)
    level_type_name = serializers.CharField(source='get_level_type_display', read_only=True)

    def to_internal_value(self, data):
        if hasattr(data, 'copy'):
            data = data.copy()
        elif isinstance(data, dict):
            data = dict(data)
        if isinstance(data, dict):
            if 'phase' in data and ('stage' not in data or data.get('stage') in (None, '')):
                data['stage'] = data['phase']
            if 'stage' in data and data.get('stage') not in (None, ''):
                normalized_stage = normalize_stage_value(data['stage'])
                if normalized_stage is not None:
                    data['stage'] = normalized_stage

            if 'class_order' in data and ('order' not in data or data.get('order') in (None, '')):
                data['order'] = data['class_order']

            if 'type' in data and ('level_type' not in data or data.get('level_type') in (None, '')):
                data['level_type'] = data['type']
            if 'level_type' in data and data.get('level_type') not in (None, ''):
                normalized_type = normalize_class_type_value(data['level_type'])
                if normalized_type is not None:
                    data['level_type'] = normalized_type

            for opt_field in ('code', 'name_en', 'note'):
                if opt_field in data and isinstance(data[opt_field], str):
                    cleaned = data[opt_field].strip()
                    data[opt_field] = cleaned if cleaned else None

        return super().to_internal_value(data)

    class Meta:
        model = SchoolLevel
        fields = '__all__'
        read_only_fields = ['id', 'created_at', 'updated_at', 'deleted_at', 'is_deleted']

    def get_validators(self):
        return strip_sync_unique_validators(super().get_validators(), ('control_id', 'code'))

    def validate(self, attrs):
        instance_id = self.instance.id if self.instance else None

        # 1. التحقق من إلزامية وتفرد الاسم باللغة العربية (name_ar)
        if 'name_ar' in attrs:
            name_ar = attrs.get('name_ar')
            if not name_ar or not str(name_ar).strip():
                raise serializers.ValidationError({
                    "name_ar": _("اسم الصف الدراسي باللغة العربية مطلوب.")
                })
        elif not self.instance or not (self.instance.name_ar and str(self.instance.name_ar).strip()):
            raise serializers.ValidationError({
                "name_ar": _("اسم الصف الدراسي باللغة العربية مطلوب.")
            })
        else:
            name_ar = self.instance.name_ar

        name_ar_clean = str(name_ar).strip()
        attrs['name_ar'] = name_ar_clean
        qs_ar = SchoolLevel.objects.filter(
            name_ar__iexact=name_ar_clean,
            is_deleted=False
        )
        if instance_id:
            qs_ar = qs_ar.exclude(id=instance_id)
        if qs_ar.exists():
            raise serializers.ValidationError({
                "name_ar": _("اسم الصف الدراسي باللغة العربية مسجل مسبقاً، يرجى إدخال اسم فريد.")
            })

        # 2. التحقق من تفرد رمز الصف (code) عند وجوده
        code = attrs.get('code') if 'code' in attrs else (self.instance.code if self.instance else None)
        if code is not None and str(code).strip():
            code_clean = str(code).strip()
            attrs['code'] = code_clean
            qs_code = SchoolLevel.objects.filter(
                code__iexact=code_clean,
                is_deleted=False
            )
            if instance_id:
                qs_code = qs_code.exclude(id=instance_id)
            if qs_code.exists():
                raise serializers.ValidationError({
                    "code": _("رمز الصف الدراسي مسجل مسبقاً، يرجى إدخال رمز فريد.")
                })

        # 3. التحقق من تفرد الاسم باللغة الإنجليزية (name_en)
        name_en = attrs.get('name_en') if 'name_en' in attrs else (self.instance.name_en if self.instance else None)
        if name_en is not None and str(name_en).strip():
            name_en_clean = str(name_en).strip()
            qs_en = SchoolLevel.objects.filter(
                name_en__iexact=name_en_clean,
                is_deleted=False
            )
            if instance_id:
                qs_en = qs_en.exclude(id=instance_id)
            if qs_en.exists():
                raise serializers.ValidationError({
                    "name_en": _("اسم الصف الدراسي باللغة الإنجليزية مسجل مسبقاً، يرجى إدخال اسم فريد.")
                })

        # 4. التحقق من تفرد وحدود الترتيب (order)
        order = attrs.get('order') if 'order' in attrs else (self.instance.order if self.instance else None)
        if order is not None:
            if order < 1 or order > 1000:
                raise serializers.ValidationError({
                    "order": _("ترتيب الصف يجب أن يكون بين 1 و 1000.")
                })
            qs_order = SchoolLevel.objects.filter(
                order=order,
                is_deleted=False
            )
            if instance_id:
                qs_order = qs_order.exclude(id=instance_id)
            if qs_order.exists():
                raise serializers.ValidationError({
                    "order": _("رقم الترتيب مسجل لصف دراسي آخر مسبقاً، يرجى اختيار رقم ترتيب فريد.")
                })

        validate_drf_unique_sync_field(SchoolLevel, self.instance, attrs, 'control_id', _("معرف الكنترول مسجل مسبقاً لصف آخر."))
        return attrs

LevelSerializer = SchoolLevelSerializer

