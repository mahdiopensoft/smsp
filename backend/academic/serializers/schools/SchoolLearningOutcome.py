from django.db import transaction
from rest_framework import serializers
from rest_framework.validators import UniqueValidator
from academic.models.schools.SchoolLearningOutcome import SchoolLearningOutcome
from academic.utils.ordering import get_next_order, move_to_order, shift_for_insert
from config.imports.viewmodel_core import DynamicFieldsModelSerializer


def get_outcome_scope(unit_id, lesson_id=None):
    return {'unit_id': unit_id, 'lesson_id': lesson_id}


def get_next_outcome_order(unit_id, lesson_id=None):
    return get_next_order(SchoolLearningOutcome, 'order', scope=get_outcome_scope(unit_id, lesson_id))


class SchoolLearningOutcomeSerializer(DynamicFieldsModelSerializer):
    unit_name = serializers.CharField(source='unit.name_ar', read_only=True)
    lesson_name = serializers.CharField(source='lesson.name_ar', read_only=True)
    subject_name = serializers.SerializerMethodField(read_only=True)
    scope_type_display = serializers.CharField(source='get_scope_type_display', read_only=True)
    target_group_display = serializers.CharField(source='get_target_group_display', read_only=True)
    display_label = serializers.SerializerMethodField(read_only=True)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        order_field = self.fields.get('order')
        if order_field is not None:
            order_field.validators = [
                v for v in order_field.validators
                if not isinstance(v, UniqueValidator)
            ]

    class Meta:
        model = SchoolLearningOutcome
        fields = '__all__'
        read_only_fields = ['id', 'created_at', 'updated_at', 'deleted_at', 'is_deleted']
        extra_kwargs = {
            'order': {'required': False, 'allow_null': True},
        }

    def to_internal_value(self, data):
        data = data.copy() if hasattr(data, 'copy') else dict(data)
        if 'order' in data and data.get('order') in ('', None):
            data['order'] = None
        return super().to_internal_value(data)

    def validate(self, attrs):
        attrs = super().validate(attrs)
        unit = attrs.get('unit') if 'unit' in attrs else getattr(self.instance, 'unit', None)
        lesson = attrs.get('lesson') if 'lesson' in attrs else getattr(self.instance, 'lesson', None)
        unit_id = unit.id if hasattr(unit, 'id') else unit
        lesson_id = lesson.id if hasattr(lesson, 'id') else lesson
        if 'order' in attrs:
            order = attrs.get('order')
        elif self.instance:
            order = self.instance.order
        else:
            order = None
        if order is None:
            if not self.instance and unit_id:
                attrs['order'] = get_next_outcome_order(unit_id, lesson_id)
            elif self.instance:
                raise serializers.ValidationError({'order': 'ترتيب الهدف التربوي مطلوب عند التعديل.'})
        elif order < 1 or order > 1000:
            raise serializers.ValidationError({'order': 'ترتيب الهدف التربوي يجب أن يكون بين 1 و 1000.'})
        return attrs

    def create(self, validated_data):
        with transaction.atomic():
            unit = validated_data.get('unit')
            lesson = validated_data.get('lesson')
            scope = get_outcome_scope(unit.id if unit else None, lesson.id if lesson else None)
            target_order = validated_data.get('order')
            if target_order is None:
                target_order = get_next_order(SchoolLearningOutcome, 'order', scope=scope)
                validated_data['order'] = target_order
            else:
                shift_for_insert(SchoolLearningOutcome, 'order', target_order, scope=scope)
            return super().create(validated_data)

    def update(self, instance, validated_data):
        with transaction.atomic():
            old_scope = get_outcome_scope(instance.unit_id, instance.lesson_id)
            new_unit = validated_data.get('unit', instance.unit)
            new_lesson = validated_data.get('lesson', instance.lesson)
            new_scope = get_outcome_scope(new_unit.id if new_unit else None, new_lesson.id if new_lesson else None)
            new_order = validated_data.pop('order', None)
            if new_scope != old_scope:
                target_order = new_order if new_order is not None else get_next_order(SchoolLearningOutcome, 'order', scope=new_scope)
                shift_for_insert(SchoolLearningOutcome, 'order', target_order, scope=new_scope)
                validated_data['order'] = target_order
            elif new_order is not None and new_order != instance.order:
                move_to_order(SchoolLearningOutcome, 'order', instance, new_order, scope=old_scope)
            return super().update(instance, validated_data)

    def get_subject_name(self, obj):
        if obj.school_subject:
            return obj.school_subject.name_ar
        if obj.unit:
            if getattr(obj.unit, 'school_subject', None):
                return obj.unit.school_subject.name_ar
            if getattr(obj.unit, 'class_subject', None) and getattr(obj.unit.class_subject, 'subject', None):
                return obj.unit.class_subject.subject.name_ar
        return None

    def get_display_label(self, obj):
        scope_prefix = 'هدف درس' if obj.lesson_id else 'هدف وحدة'
        deaf_tag = ' [الصم والبكم]' if obj.is_suitable_for_deaf_mute else ''
        code_part = f"({obj.code}) " if obj.code else ''
        return f"[{scope_prefix}] {code_part}{obj.description}{deaf_tag}"
