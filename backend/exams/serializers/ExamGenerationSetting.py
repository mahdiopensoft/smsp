from rest_framework import serializers
from OpenSoftCoreV41.utils.classes.serializers import DynamicFieldsModelSerializer
from exams.models.ExamGenerationSetting import ExamGenerationSetting

class ExamGenerationSettingSerializer(DynamicFieldsModelSerializer):
    class Meta:
        model = ExamGenerationSetting
        fields = '__all__'
        read_only_fields = ['id', 'created_at', 'updated_at', 'deleted_at', 'is_deleted']
