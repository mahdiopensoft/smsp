from rest_framework import serializers
from OpenSoftCoreV41.utils.classes.serializers import DynamicFieldsModelSerializer
from bank.models.Answer import Answer
from bank.serializers.Base64ImageField import Base64ImageField

class AnswerSerializer(DynamicFieldsModelSerializer):
    image = Base64ImageField(required=False, allow_null=True)

    class Meta:
        model = Answer
        fields = '__all__'
        read_only_fields = ['id', 'created_at', 'updated_at', 'deleted_at', 'is_deleted']
