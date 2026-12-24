from rest_framework import serializers
from OpenSoftCoreV41.utils.classes.serializers import DynamicFieldsModelSerializer
from exams.models.ExamQuestionOrder import ExamQuestionOrder

class ExamQuestionOrderSerializer(DynamicFieldsModelSerializer):
    class Meta:
        model = ExamQuestionOrder
        fields = '__all__'
        read_only_fields = ['id', 'created_at', 'updated_at', 'deleted_at', 'is_deleted']
