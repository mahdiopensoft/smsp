from rest_framework import serializers
from OpenSoftCoreV41.utils.classes.serializers import DynamicFieldsModelSerializer
from templates_engine.models.ExamTemplate import ExamTemplate

class ExamTemplateSerializer(DynamicFieldsModelSerializer):
    class Meta:
        model = ExamTemplate
        fields = '__all__'
        read_only_fields = ['id', 'created_at', 'updated_at', 'deleted_at', 'is_deleted']
