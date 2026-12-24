from rest_framework import serializers
from OpenSoftCoreV41.utils.classes.serializers import DynamicFieldsModelSerializer
from bank.models.ImportSession import ImportSession

class ImportSessionSerializer(DynamicFieldsModelSerializer):
    class Meta:
        model = ImportSession
        fields = '__all__'
        read_only_fields = ['id', 'created_at', 'updated_at', 'deleted_at', 'is_deleted']
