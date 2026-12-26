from datetime import datetime
from rest_framework import serializers
from OpenSoftCoreV41.utils.classes.serializers import DynamicFieldsModelSerializer
from django.utils.translation import gettext_lazy as _
from exams.models.ExamSchedule import ExamSchedule
from academic.utils.sync_validators import strip_sync_unique_validators, validate_drf_unique_sync_field


class ExamScheduleSerializer(DynamicFieldsModelSerializer):
    academic_year_name = serializers.CharField(source='academic_year.__str__', read_only=True)
    school_exam_period_name = serializers.CharField(source='school_exam_period.period_display', read_only=True)
    class_subject_name = serializers.CharField(source='class_subject.__str__', read_only=True)
    school_subject_name = serializers.CharField(source='school_subject.name_ar', read_only=True)
    exam_period_id = serializers.IntegerField(source='school_exam_period_id', read_only=True)

    class Meta:
        model = ExamSchedule
        fields = '__all__'
        read_only_fields = ['id', 'created_at', 'updated_at', 'deleted_at', 'is_deleted']

    def to_internal_value(self, data):
        mutable = data.copy() if hasattr(data, 'copy') else dict(data)
        if 'fk_year' in mutable and 'academic_year' not in mutable:
            mutable['academic_year'] = mutable.get('fk_year')
        if 'fk_exam_period' in mutable and 'school_exam_period' not in mutable:
            mutable['school_exam_period'] = mutable.get('fk_exam_period')
        if 'fk_class_subject' in mutable and 'class_subject' not in mutable:
            mutable['class_subject'] = mutable.get('fk_class_subject')
        if 'exam_date' in mutable and 'date' not in mutable:
            raw_date = str(mutable.get('exam_date') or '').strip()
            mutable.setdefault('exam_date_label', raw_date[:30])
            for fmt in ('%Y-%m-%d', '%Y/%m/%d', '%d-%m-%Y', '%d/%m/%Y'):
                try:
                    mutable['date'] = datetime.strptime(raw_date[:10], fmt).date().isoformat()
                    break
                except ValueError:
                    continue
        if 'is_active' in mutable and 'isActive' not in mutable:
            mutable['isActive'] = mutable.get('is_active')
        return super().to_internal_value(mutable)

    def get_validators(self):
        return strip_sync_unique_validators(
            super().get_validators(),
            excluded_fields=('control_id', 'class_subject', 'academic_year'),
        )

    def validate(self, attrs):
        attrs = super().validate(attrs)
        validate_drf_unique_sync_field(
            ExamSchedule,
            self.instance,
            attrs,
            'control_id',
            _("معرف الكنترول مسجل مسبقاً لجدول اختبار آخر."),
        )
        return attrs
