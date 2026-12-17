from rest_framework import serializers
from academic.models.schools.SchoolLearningOutcome import SchoolLearningOutcome
from config.imports.viewmodel_core import DynamicFieldsModelSerializer

class SchoolLearningOutcomeSerializer(DynamicFieldsModelSerializer):
    unit_name = serializers.CharField(source='unit.name_ar', read_only=True)
    lesson_name = serializers.CharField(source='lesson.name_ar', read_only=True)
    subject_name = serializers.SerializerMethodField(read_only=True)
    scope_type_display = serializers.CharField(source='get_scope_type_display', read_only=True)
    target_group_display = serializers.CharField(source='get_target_group_display', read_only=True)
    display_label = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = SchoolLearningOutcome
        fields = '__all__'
        read_only_fields = ['id', 'created_at', 'updated_at', 'deleted_at', 'is_deleted']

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
