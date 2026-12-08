from rest_framework import serializers
from django.utils.translation import gettext_lazy as _
from academic.choices.school_choices import ExamPeriodChoice, normalize_exam_period_code
from academic.models.schools.SchoolExamPeriod import SchoolExamPeriod
from academic.utils.sync_validators import strip_sync_unique_validators, validate_drf_unique_sync_field
from config.imports.viewmodel_core import DynamicFieldsModelSerializer


class SchoolExamPeriodSerializer(DynamicFieldsModelSerializer):
    academic_year_name = serializers.CharField(source='academic_year.__str__', read_only=True)
    period = serializers.IntegerField(read_only=True)

    class Meta:
        model = SchoolExamPeriod
        fields = '__all__'
        read_only_fields = ['id', 'created_at', 'updated_at', 'deleted_at', 'is_deleted']

    def to_internal_value(self, data):
        mutable = data.copy() if hasattr(data, 'copy') else dict(data)
        if 'fk_year' in mutable and 'academic_year' not in mutable:
            mutable['academic_year'] = mutable.get('fk_year')
        if 'period' in mutable and not mutable.get('code'):
            norm_code = normalize_exam_period_code(mutable.get('period'))
            if norm_code:
                mutable['code'] = norm_code
                if 'order' not in mutable and norm_code.isdigit():
                    mutable['order'] = int(norm_code)
                    if not mutable.get('name_ar') and int(norm_code) in ExamPeriodChoice.values:
                        mutable['name_ar'] = str(ExamPeriodChoice(int(norm_code)).label)
        if 'active' in mutable and 'is_active' not in mutable:
            mutable['is_active'] = mutable.get('active')
        return super().to_internal_value(mutable)

    def get_validators(self):
        return strip_sync_unique_validators(
            super().get_validators(),
            excluded_fields=('control_id', 'academic_year', 'code'),
        )

    def validate(self, attrs):
        attrs = super().validate(attrs)
        validate_drf_unique_sync_field(
            SchoolExamPeriod,
            self.instance,
            attrs,
            'control_id',
            _("معرف الكنترول مسجل مسبقاً لفترة امتحانية أخرى."),
        )
        return attrs
