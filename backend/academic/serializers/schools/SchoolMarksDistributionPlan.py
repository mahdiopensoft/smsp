from rest_framework import serializers
from academic.models.schools.SchoolMarksDistributionPlan import SchoolMarksDistributionPlan
from config.imports.viewmodel_core import DynamicFieldsModelSerializer


class SchoolMarksDistributionPlanSerializer(DynamicFieldsModelSerializer):
    fk_marks_system__name = serializers.ReadOnlyField(source='fk_marks_system.name')
    fk_type_of_grade__name_ar = serializers.ReadOnlyField(source='fk_type_of_grade.name_ar')
    fk_type_of_grade__category_display = serializers.ReadOnlyField(source='fk_type_of_grade.get_category_display')

    class Meta:
        model = SchoolMarksDistributionPlan
        fields = '__all__'
        read_only_fields = ['id', 'created_at', 'updated_at', 'deleted_at', 'is_deleted']
