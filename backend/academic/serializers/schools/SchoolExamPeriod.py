from rest_framework import serializers
from django.utils.translation import gettext_lazy as _
from academic.choices.school_choices import ExamPeriodChoice, normalize_exam_period_code
from academic.models.schools.SchoolExamPeriod import SchoolExamPeriod
from academic.utils.sync_validators import strip_sync_unique_validators, validate_drf_unique_sync_field
from config.imports.viewmodel_core import DynamicFieldsModelSerializer


class SchoolExamPeriodSerializer(DynamicFieldsModelSerializer):
    academic_year_name = serializers.SerializerMethodField(read_only=True)
    period = serializers.IntegerField(read_only=True)

    class Meta:
        model = SchoolExamPeriod
        fields = '__all__'
        read_only_fields = ['id', 'created_at', 'updated_at', 'deleted_at', 'is_deleted']

    def get_academic_year_name(self, obj):
        if obj.academic_year_id and obj.academic_year:
            return str(obj.academic_year)
        return "عام (كل السنوات)"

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
        for empty_key in ('academic_year', 'start_at', 'end_at'):
            if mutable.get(empty_key) == '':
                mutable[empty_key] = None
        if mutable.get('is_active') is None and self.instance is None:
            mutable['is_active'] = True
        if mutable.get('order') in (None, '') and self.instance is None:
            mutable['order'] = 1
        return super().to_internal_value(mutable)

    def get_validators(self):
        return strip_sync_unique_validators(
            super().get_validators(),
            excluded_fields=('control_id', 'academic_year', 'code'),
        )

    def validate(self, attrs):
        attrs = super().validate(attrs)
        errors = {}

        name_ar = attrs.get('name_ar') if 'name_ar' in attrs else getattr(self.instance, 'name_ar', None)
        if not name_ar or not str(name_ar).strip():
            errors['name_ar'] = _("اسم الفترة الامتحانية (عربي) مطلوب.")
        elif 'name_ar' in attrs:
            attrs['name_ar'] = str(name_ar).strip()

        code = attrs.get('code') if 'code' in attrs else getattr(self.instance, 'code', None)
        if not code or not str(code).strip():
            errors['code'] = _("كود / رقم الفترة مطلوب.")
        elif 'code' in attrs:
            attrs['code'] = str(code).strip()

        start_at = attrs.get('start_at') if 'start_at' in attrs else getattr(self.instance, 'start_at', None)
        end_at = attrs.get('end_at') if 'end_at' in attrs else getattr(self.instance, 'end_at', None)
        if start_at and end_at and start_at >= end_at:
            errors['end_at'] = _("يجب أن يكون وقت النهاية بعد وقت البداية.")

        if errors:
            raise serializers.ValidationError(errors)

        academic_year = attrs.get('academic_year') if 'academic_year' in attrs else getattr(self.instance, 'academic_year', None)
        year_id = academic_year.id if hasattr(academic_year, 'id') else academic_year
        clean_code = str(code).strip()
        dup_qs = SchoolExamPeriod.objects.filter(
            is_deleted=False,
            academic_year_id=year_id,
            code__iexact=clean_code,
        )
        if self.instance and self.instance.pk:
            dup_qs = dup_qs.exclude(pk=self.instance.pk)
        if dup_qs.exists():
            raise serializers.ValidationError({
                'code': _("كود الفترة الامتحانية مسجل مسبقاً في نفس السنة الدراسية.")
            })

        validate_drf_unique_sync_field(
            SchoolExamPeriod,
            self.instance,
            attrs,
            'control_id',
            _("معرف الكنترول مسجل مسبقاً لفترة امتحانية أخرى."),
        )
        return attrs
