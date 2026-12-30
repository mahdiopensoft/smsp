from rest_framework import serializers
from rest_framework.validators import UniqueValidator
from django.db import transaction
from django.utils.translation import gettext_lazy as _
from academic.models.schools.SchoolSubject import SchoolSubject
from academic.utils.ordering import get_next_order, move_to_order, shift_for_insert
from academic.utils.sync_validators import strip_sync_unique_validators, validate_drf_unique_sync_field
from academic.validators import (
    validate_arabic_text,
    validate_code_format,
    validate_english_text,
    validate_note_length,
    validate_strict_int,
)
from config.imports.viewmodel_core import DynamicFieldsModelSerializer


def get_next_subject_order():
    return get_next_order(SchoolSubject, 'subject_order')


class SchoolSubjectSerializer(DynamicFieldsModelSerializer):
    code = serializers.CharField(source='subject_code', read_only=True)
    active = serializers.BooleanField(source='is_active', read_only=True)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        order_field = self.fields.get('subject_order')
        if order_field is not None:
            order_field.validators = [
                v for v in order_field.validators
                if not isinstance(v, UniqueValidator)
            ]

    def to_internal_value(self, data):
        if hasattr(data, 'copy'):
            data = data.copy()
        elif isinstance(data, dict):
            data = dict(data)
        if isinstance(data, dict):
            if 'code' in data and ('subject_code' not in data or data.get('subject_code') in (None, '')):
                data['subject_code'] = data['code']
            if 'active' in data and 'is_active' not in data:
                data['is_active'] = data['active']
            if (not self.instance and 'subject_order' not in data) or ('subject_order' in data and data.get('subject_order') in ('', None)):
                data['subject_order'] = None
            for opt_field in ('subject_code', 'name_en', 'note'):
                if opt_field in data and isinstance(data[opt_field], str):
                    cleaned = data[opt_field].strip()
                    data[opt_field] = cleaned if cleaned else None
        return super().to_internal_value(data)

    class Meta:
        model = SchoolSubject
        fields = '__all__'
        read_only_fields = ['id', 'created_at', 'updated_at', 'deleted_at', 'is_deleted']
        extra_kwargs = {
            'subject_order': {'required': False, 'allow_null': True},
        }

    def get_validators(self):
        return strip_sync_unique_validators(
            super().get_validators(),
            ('control_id', 'subject_code', 'name_ar', 'name_en', 'subject_order'),
        )

    def validate(self, attrs):
        instance_id = self.instance.id if self.instance else None

        # 1. التحقق من إلزامية وصحة وتفرد اسم المادة بالعربية (name_ar)
        raw_name_ar = attrs.get('name_ar') if 'name_ar' in attrs else (self.instance.name_ar if self.instance else None)
        try:
            name_ar_clean = validate_arabic_text(raw_name_ar, label=_("اسم المادة باللغة العربية"), required=True)
        except serializers.ValidationError as exc:
            raise serializers.ValidationError({"name_ar": exc.detail})
        attrs['name_ar'] = name_ar_clean
        qs_ar = SchoolSubject.objects.filter(
            name_ar__iexact=name_ar_clean,
            is_deleted=False
        )
        if instance_id:
            qs_ar = qs_ar.exclude(id=instance_id)
        if qs_ar.exists():
            raise serializers.ValidationError({
                "name_ar": _("اسم المادة باللغة العربية مسجل مسبقاً، يرجى إدخال اسم فريد.")
            })

        # 2. التحقق من صيغة وتفرد اسم المادة بالإنجليزية (name_en)
        raw_name_en = attrs.get('name_en') if 'name_en' in attrs else (self.instance.name_en if self.instance else None)
        try:
            name_en_clean = validate_english_text(raw_name_en, label=_("اسم المادة باللغة الإنجليزية"), required=False)
        except serializers.ValidationError as exc:
            raise serializers.ValidationError({"name_en": exc.detail})
        if 'name_en' in attrs:
            attrs['name_en'] = name_en_clean
        if name_en_clean:
            qs_en = SchoolSubject.objects.filter(
                name_en__iexact=name_en_clean,
                is_deleted=False
            )
            if instance_id:
                qs_en = qs_en.exclude(id=instance_id)
            if qs_en.exists():
                raise serializers.ValidationError({
                    "name_en": _("اسم المادة باللغة الإنجليزية مسجل مسبقاً، يرجى إدخال اسم فريد.")
                })

        # 3. التحقق من صيغة وتفرد كود المادة (subject_code)
        raw_code = attrs.get('subject_code') if 'subject_code' in attrs else (self.instance.subject_code if self.instance else None)
        try:
            code_clean = validate_code_format(raw_code, label=_("كود المادة"), required=False, max_length=20)
        except serializers.ValidationError as exc:
            raise serializers.ValidationError({"subject_code": exc.detail})
        if 'subject_code' in attrs:
            attrs['subject_code'] = code_clean
        if code_clean:
            qs_code = SchoolSubject.objects.filter(
                subject_code__iexact=code_clean,
                is_deleted=False
            )
            if instance_id:
                qs_code = qs_code.exclude(id=instance_id)
            if qs_code.exists():
                raise serializers.ValidationError({
                    "subject_code": _("كود المادة مسجل مسبقاً، يرجى اختيار كود فريد.")
                })

        # 4. التحقق من الملاحظات ومعرف الكنترول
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

        # 5. التوليد التلقائي والتحقق من حدود ترتيب المادة (الإزاحة الآمنة تتم داخل create/update)
        if 'subject_order' in attrs:
            subject_order = attrs.get('subject_order')
        elif self.instance:
            subject_order = self.instance.subject_order
        else:
            subject_order = None

        if subject_order is None:
            if not self.instance:
                attrs['subject_order'] = get_next_subject_order()
            else:
                raise serializers.ValidationError({
                    "subject_order": _("ترتيب المادة مطلوب عند التعديل.")
                })
        else:
            try:
                subject_order = validate_strict_int(
                    subject_order,
                    label=_("ترتيب المادة"),
                    min_value=1,
                    max_value=1000,
                    allow_null=False,
                )
            except serializers.ValidationError as exc:
                raise serializers.ValidationError({"subject_order": exc.detail})
            attrs['subject_order'] = subject_order

        validate_drf_unique_sync_field(SchoolSubject, self.instance, attrs, 'control_id', _("معرف الكنترول مسجل مسبقاً لمادة أخرى."))
        return attrs

    def create(self, validated_data):
        with transaction.atomic():
            target_order = validated_data.get('subject_order')
            if target_order is None:
                target_order = get_next_subject_order()
                validated_data['subject_order'] = target_order
            else:
                shift_for_insert(SchoolSubject, 'subject_order', target_order)
            return super().create(validated_data)

    def update(self, instance, validated_data):
        with transaction.atomic():
            new_order = validated_data.pop('subject_order', None)
            if new_order is not None and new_order != instance.subject_order:
                move_to_order(SchoolSubject, 'subject_order', instance, new_order)
            return super().update(instance, validated_data)

