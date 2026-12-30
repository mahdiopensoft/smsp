from rest_framework import serializers
from django.utils.translation import gettext_lazy as _
from academic.models.schools.SchoolTrack import SchoolTrack
from academic.utils.sync_validators import strip_sync_unique_validators, validate_drf_unique_sync_field
from academic.validators import (
    validate_arabic_text,
    validate_code_format,
    validate_english_text,
    validate_note_length,
    validate_strict_int,
)
from config.imports.viewmodel_core import DynamicFieldsModelSerializer

class SchoolTrackSerializer(DynamicFieldsModelSerializer):
    def to_internal_value(self, data):
        if hasattr(data, 'copy'):
            data = data.copy()
        elif isinstance(data, dict):
            data = dict(data)
        if isinstance(data, dict):
            for opt_field in ('name_en', 'note'):
                if opt_field in data and isinstance(data[opt_field], str):
                    cleaned = data[opt_field].strip()
                    data[opt_field] = cleaned if cleaned else None
            for req_field in ('name_ar', 'code'):
                if req_field in data and isinstance(data[req_field], str):
                    data[req_field] = data[req_field].strip()
        return super().to_internal_value(data)

    class Meta:
        model = SchoolTrack
        fields = '__all__'
        read_only_fields = ['id', 'created_at', 'updated_at', 'deleted_at', 'is_deleted']

    def to_representation(self, instance):
        ret = super().to_representation(instance)
        name_en = (ret.get('name_en') or '').strip()
        if name_en.lower() == 'nan' or name_en.lower().startswith('nan ('):
            ret['name_en'] = None
        return ret

    def get_validators(self):
        return strip_sync_unique_validators(super().get_validators(), ('control_id',))

    def validate(self, attrs):
        instance_id = self.instance.id if self.instance else None

        # 1. التحقق من إلزامية وصحة وتفرد الاسم باللغة العربية (name_ar)
        raw_name_ar = attrs.get('name_ar') if 'name_ar' in attrs else (self.instance.name_ar if self.instance else None)
        try:
            name_ar_clean = validate_arabic_text(raw_name_ar, label=_("اسم المسار باللغة العربية"), required=True)
        except serializers.ValidationError as exc:
            raise serializers.ValidationError({"name_ar": exc.detail})
        attrs['name_ar'] = name_ar_clean
        qs_ar = SchoolTrack.objects.filter(
            name_ar__iexact=name_ar_clean,
            is_deleted=False
        )
        if instance_id:
            qs_ar = qs_ar.exclude(id=instance_id)
        if qs_ar.exists():
            raise serializers.ValidationError({
                "name_ar": _("اسم المسار باللغة العربية مسجل مسبقاً، يرجى إدخال اسم فريد.")
            })

        # 2. التحقق من صيغة وتفرد الاسم باللغة الإنجليزية (name_en)
        raw_name_en = attrs.get('name_en') if 'name_en' in attrs else (self.instance.name_en if self.instance else None)
        try:
            name_en_clean = validate_english_text(raw_name_en, label=_("اسم المسار باللغة الإنجليزية"), required=False)
        except serializers.ValidationError as exc:
            raise serializers.ValidationError({"name_en": exc.detail})
        if 'name_en' in attrs:
            attrs['name_en'] = name_en_clean
        if name_en_clean:
            qs_en = SchoolTrack.objects.filter(
                name_en__iexact=name_en_clean,
                is_deleted=False
            )
            if instance_id:
                qs_en = qs_en.exclude(id=instance_id)
            if qs_en.exists():
                raise serializers.ValidationError({
                    "name_en": _("اسم المسار باللغة الإنجليزية مسجل مسبقاً، يرجى إدخال اسم فريد.")
                })

        # 3. التحقق من صيغة وتفرد الكود (code)
        raw_code = attrs.get('code') if 'code' in attrs else (self.instance.code if self.instance else None)
        try:
            code_clean = validate_code_format(raw_code, label=_("كود المسار"), required=True, max_length=20)
        except serializers.ValidationError as exc:
            raise serializers.ValidationError({"code": exc.detail})
        attrs['code'] = code_clean
        qs_code = SchoolTrack.objects.filter(
            code__iexact=code_clean,
            is_deleted=False
        )
        if instance_id:
            qs_code = qs_code.exclude(id=instance_id)
        if qs_code.exists():
            raise serializers.ValidationError({
                "code": _("كود المسار مسجل لمسار آخر مسبقاً، يرجى اختيار كود فريد.")
            })

        # 4. الملاحظات ومعرف الكنترول
        if 'note' in attrs:
            try:
                attrs['note'] = validate_note_length(attrs.get('note'), label=_("الملاحظة"), max_length=250)
            except serializers.ValidationError as exc:
                raise serializers.ValidationError({"note": exc.detail})

        if 'control_id' in attrs and attrs['control_id'] is not None:
            try:
                attrs['control_id'] = validate_strict_int(attrs['control_id'], label=_("معرف الكنترول"), min_value=1)
            except serializers.ValidationError as exc:
                raise serializers.ValidationError({"control_id": exc.detail})

        validate_drf_unique_sync_field(SchoolTrack, self.instance, attrs, 'control_id', _("معرف الكنترول مسجل مسبقاً لمسار آخر."))
        return attrs

TrackSerializer = SchoolTrackSerializer

