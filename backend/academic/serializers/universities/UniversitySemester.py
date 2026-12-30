from django.db import transaction
from django.utils.translation import gettext_lazy as _
from rest_framework import serializers
from rest_framework.validators import UniqueValidator
from academic.models.universities.UniversitySemester import UniversitySemester
from academic.utils.ordering import get_next_order, move_to_order, shift_for_insert
from academic.utils.sync_validators import strip_sync_unique_validators
from academic.validators import (
    validate_arabic_text,
    validate_english_text,
    validate_note_length,
    validate_strict_int,
)
from config.imports.viewmodel_core import DynamicFieldsModelSerializer


def get_next_semester_order():
    return get_next_order(UniversitySemester, 'order')


class UniversitySemesterSerializer(DynamicFieldsModelSerializer):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        order_field = self.fields.get('order')
        if order_field is not None:
            order_field.validators = [
                v for v in order_field.validators
                if not isinstance(v, UniqueValidator)
            ]

    def get_validators(self):
        return strip_sync_unique_validators(
            super().get_validators(),
            ('name_ar', 'name_en', 'order', 'is_current'),
        )

    def to_internal_value(self, data):
        if hasattr(data, 'copy'):
            data = data.copy()
        elif isinstance(data, dict):
            data = dict(data)
        if isinstance(data, dict):
            if (not self.instance and 'order' not in data) or ('order' in data and data.get('order') in ('', None)):
                data['order'] = None
            for opt_field in ('name_en', 'note'):
                if opt_field in data and isinstance(data[opt_field], str):
                    cleaned = data[opt_field].strip()
                    data[opt_field] = cleaned if cleaned else None
        return super().to_internal_value(data)

    class Meta:
        model = UniversitySemester
        fields = '__all__'
        read_only_fields = ['id', 'created_at', 'updated_at', 'deleted_at', 'is_deleted']
        extra_kwargs = {
            'order': {'required': False, 'allow_null': True},
        }

    def validate(self, attrs):
        attrs = super().validate(attrs)
        instance_id = self.instance.id if self.instance else None

        raw_name_ar = attrs.get('name_ar') if 'name_ar' in attrs else getattr(self.instance, 'name_ar', None)
        try:
            clean_name = validate_arabic_text(raw_name_ar, label=_("اسم الفصل الدراسي (عربي)"), required=True)
        except serializers.ValidationError as exc:
            raise serializers.ValidationError({'name_ar': exc.detail})
        attrs['name_ar'] = clean_name

        qs_name = UniversitySemester.objects.filter(name_ar__iexact=clean_name, is_deleted=False)
        if instance_id:
            qs_name = qs_name.exclude(id=instance_id)
        if qs_name.exists():
            raise serializers.ValidationError({'name_ar': _("اسم الفصل الدراسي مسجل مسبقاً، يرجى إدخال اسم فريد.")})

        raw_name_en = attrs.get('name_en') if 'name_en' in attrs else getattr(self.instance, 'name_en', None)
        try:
            clean_name_en = validate_english_text(raw_name_en, label=_("اسم الفصل الدراسي (إنجليزي)"), required=False)
        except serializers.ValidationError as exc:
            raise serializers.ValidationError({'name_en': exc.detail})
        if 'name_en' in attrs:
            attrs['name_en'] = clean_name_en
        if clean_name_en:
            qs_en = UniversitySemester.objects.filter(name_en__iexact=clean_name_en, is_deleted=False)
            if instance_id:
                qs_en = qs_en.exclude(id=instance_id)
            if qs_en.exists():
                raise serializers.ValidationError({'name_en': _("اسم الفصل الدراسي (إنجليزي) مسجل مسبقاً.")})

        if 'note' in attrs:
            try:
                attrs['note'] = validate_note_length(attrs.get('note'), label=_("الملاحظة"), max_length=250)
            except serializers.ValidationError as exc:
                raise serializers.ValidationError({'note': exc.detail})

        is_current = attrs.get('is_current', getattr(self.instance, 'is_current', False))
        is_active = attrs.get('is_active', getattr(self.instance, 'is_active', True))
        if is_current and not is_active:
            raise serializers.ValidationError({'is_current': _("لا يمكن تعيين فصل دراسي غير نشط كفصل حالي.")})

        if 'order' in attrs:
            order = attrs.get('order')
        elif self.instance:
            order = self.instance.order
        else:
            order = None

        if order is None:
            if not self.instance:
                attrs['order'] = get_next_semester_order()
            else:
                raise serializers.ValidationError({'order': _("ترتيب الفصل الدراسي مطلوب عند التعديل.")})
        else:
            try:
                order = validate_strict_int(order, label=_("ترتيب الفصل الدراسي"), min_value=1, max_value=1000, allow_null=False)
            except serializers.ValidationError as exc:
                raise serializers.ValidationError({'order': exc.detail})
            attrs['order'] = order

        return attrs

    def create(self, validated_data):
        with transaction.atomic():
            target_order = validated_data.get('order')
            if target_order is None:
                target_order = get_next_semester_order()
                validated_data['order'] = target_order
            else:
                shift_for_insert(UniversitySemester, 'order', target_order)
            if validated_data.get('is_current'):
                UniversitySemester.objects.filter(is_current=True, is_deleted=False).update(is_current=False)
            return super().create(validated_data)

    def update(self, instance, validated_data):
        with transaction.atomic():
            new_order = validated_data.pop('order', None)
            if new_order is not None and new_order != instance.order:
                move_to_order(UniversitySemester, 'order', instance, new_order)
            if validated_data.get('is_current'):
                UniversitySemester.objects.filter(is_current=True, is_deleted=False).exclude(pk=instance.pk).update(is_current=False)
            return super().update(instance, validated_data)


SemesterSerializer = UniversitySemesterSerializer
