from django.db import transaction
from django.utils.translation import gettext_lazy as _
from rest_framework import serializers
from rest_framework.validators import UniqueValidator
from academic.models.universities.UniversitySemester import UniversitySemester
from academic.utils.ordering import get_next_order, move_to_order, shift_for_insert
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

    def to_internal_value(self, data):
        if hasattr(data, 'copy'):
            data = data.copy()
        elif isinstance(data, dict):
            data = dict(data)
        if isinstance(data, dict):
            if 'order' in data and data.get('order') in ('', None):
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

        name_ar = attrs.get('name_ar') if 'name_ar' in attrs else getattr(self.instance, 'name_ar', None)
        if not name_ar or not str(name_ar).strip():
            raise serializers.ValidationError({'name_ar': _("اسم الفصل الدراسي (عربي) مطلوب.")})
        clean_name = str(name_ar).strip()
        if 'name_ar' in attrs:
            attrs['name_ar'] = clean_name

        qs_name = UniversitySemester.objects.filter(name_ar__iexact=clean_name, is_deleted=False)
        if instance_id:
            qs_name = qs_name.exclude(id=instance_id)
        if qs_name.exists():
            raise serializers.ValidationError({'name_ar': _("اسم الفصل الدراسي مسجل مسبقاً، يرجى إدخال اسم فريد.")})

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
        elif order < 1 or order > 1000:
            raise serializers.ValidationError({'order': _("ترتيب الفصل الدراسي يجب أن يكون بين 1 و 1000.")})

        return attrs

    def create(self, validated_data):
        with transaction.atomic():
            target_order = validated_data.get('order')
            if target_order is None:
                target_order = get_next_semester_order()
                validated_data['order'] = target_order
            else:
                shift_for_insert(UniversitySemester, 'order', target_order)
            return super().create(validated_data)

    def update(self, instance, validated_data):
        with transaction.atomic():
            new_order = validated_data.pop('order', None)
            if new_order is not None and new_order != instance.order:
                move_to_order(UniversitySemester, 'order', instance, new_order)
            return super().update(instance, validated_data)

SemesterSerializer = UniversitySemesterSerializer
