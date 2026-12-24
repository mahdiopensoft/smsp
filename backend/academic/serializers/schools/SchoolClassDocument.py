from rest_framework import serializers
from OpenSoftCoreV41.utils.classes.serializers import DynamicFieldsModelSerializer
from academic.models.schools.SchoolClassDocument import SchoolClassDocument


class SchoolClassDocumentSerializer(DynamicFieldsModelSerializer):
    class_track_name = serializers.CharField(source='class_track.full_name', read_only=True)

    class Meta:
        model = SchoolClassDocument
        fields = '__all__'
        read_only_fields = ['id', 'created_at', 'updated_at', 'deleted_at', 'is_deleted']
