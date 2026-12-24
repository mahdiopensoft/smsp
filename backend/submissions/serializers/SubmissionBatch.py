from rest_framework import serializers
from OpenSoftCoreV41.utils.classes.serializers import DynamicFieldsModelSerializer
from submissions.models.SubmissionBatch import SubmissionBatch

class SubmissionBatchSerializer(DynamicFieldsModelSerializer):
    class Meta:
        model = SubmissionBatch
        fields = '__all__'
        read_only_fields = ['id', 'created_at', 'updated_at', 'deleted_at', 'is_deleted']
