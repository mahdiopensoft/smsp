from rest_framework import serializers
from django.utils.translation import gettext_lazy as _
from academic.models.schools.SchoolMarksDistributionPlan import SchoolMarksDistributionPlan
from academic.utils.sync_validators import strip_sync_unique_validators, validate_drf_unique_sync_field
from academic.validators import validate_code_format, validate_numeric_order_str, validate_strict_int
from config.imports.viewmodel_core import DynamicFieldsModelSerializer


class SchoolMarksDistributionPlanSerializer(DynamicFieldsModelSerializer):
    fk_marks_system__name = serializers.ReadOnlyField(source='fk_marks_system.name')
    fk_type_of_grade__name_ar = serializers.ReadOnlyField(source='fk_type_of_grade.name_ar')
    fk_type_of_grade__category_display = serializers.ReadOnlyField(source='fk_type_of_grade.get_category_display')

    class Meta:
        model = SchoolMarksDistributionPlan
        fields = '__all__'
        read_only_fields = ['id', 'created_at', 'updated_at', 'deleted_at', 'is_deleted']

    def get_validators(self):
        return strip_sync_unique_validators(
            super().get_validators(),
            ('control_id', 'fk_marks_system', 'fk_type_of_grade', 'code'),
        )

    def to_internal_value(self, data):
        if hasattr(data, 'copy'):
            data = data.copy()
        elif isinstance(data, dict):
            data = dict(data)
        if isinstance(data, dict):
            for field in ('code', 'order'):
                if field in data and isinstance(data[field], str):
                    data[field] = data[field].strip() or None
        return super().to_internal_value(data)

    def validate(self, attrs):
        instance_id = self.instance.id if self.instance else None
        marks_system = attrs.get('fk_marks_system', getattr(self.instance, 'fk_marks_system', None))
        type_of_grade = attrs.get('fk_type_of_grade', getattr(self.instance, 'fk_type_of_grade', None))
        ms_id = marks_system.id if hasattr(marks_system, 'id') else marks_system
        tg_id = type_of_grade.id if hasattr(type_of_grade, 'id') else type_of_grade

        raw_grade = attrs.get('grade') if 'grade' in attrs else getattr(self.instance, 'grade', 20)
        raw_fail = attrs.get('fail_grade') if 'fail_grade' in attrs else getattr(self.instance, 'fail_grade', 0)
        try:
            grade = validate_strict_int(raw_grade, label=_("الدرجة الكبرى للبند"), min_value=1, max_value=500, allow_null=False)
        except serializers.ValidationError as exc:
            raise serializers.ValidationError({'grade': exc.detail})
        try:
            fail_grade = validate_strict_int(raw_fail, label=_("الدرجة الصغرى للبند"), min_value=0, max_value=500, allow_null=False)
        except serializers.ValidationError as exc:
            raise serializers.ValidationError({'fail_grade': exc.detail})
        if 'grade' in attrs:
            attrs['grade'] = grade
        if 'fail_grade' in attrs:
            attrs['fail_grade'] = fail_grade

        if fail_grade > grade:
            raise serializers.ValidationError({'fail_grade': _("الدرجة الصغرى للبند لا يمكن أن تتجاوز الدرجة الكبرى.")})

        if marks_system is not None and hasattr(marks_system, 'max_grade'):
            if grade > int(marks_system.max_grade):
                raise serializers.ValidationError({
                    'grade': _("الدرجة الكبرى للبند لا يمكن أن تتجاوز النهاية العظمى لنظام الدرجات (%(max)s).") % {'max': marks_system.max_grade}
                })
            if int(marks_system.min_grade or 0) == 0 and fail_grade > 0:
                raise serializers.ValidationError({
                    'fail_grade': _("النهاية الصغرى لنظام الدرجات تساوي 0؛ يجب أن تكون الدرجة الصغرى للبند صفراً.")
                })

        if ms_id and tg_id:
            dup_qs = SchoolMarksDistributionPlan.objects.filter(
                fk_marks_system_id=ms_id,
                fk_type_of_grade_id=tg_id,
                is_deleted=False,
            )
            if instance_id:
                dup_qs = dup_qs.exclude(id=instance_id)
            if dup_qs.exists():
                raise serializers.ValidationError({'fk_type_of_grade': _("نوع الدرجة هذا مضاف مسبقاً لنفس نظام الدرجات.")})

        raw_code = attrs.get('code') if 'code' in attrs else getattr(self.instance, 'code', None)
        try:
            code = validate_code_format(raw_code, label=_("الرمز"), required=False, max_length=20)
        except serializers.ValidationError as exc:
            raise serializers.ValidationError({'code': exc.detail})
        if 'code' in attrs:
            attrs['code'] = code
        if code and ms_id:
            cqs = SchoolMarksDistributionPlan.objects.filter(
                fk_marks_system_id=ms_id,
                code__iexact=code,
                is_deleted=False,
            )
            if instance_id:
                cqs = cqs.exclude(id=instance_id)
            if cqs.exists():
                raise serializers.ValidationError({'code': _("رمز البند مكرر داخل نفس نظام الدرجات.")})

        if 'order' in attrs:
            try:
                attrs['order'] = validate_numeric_order_str(attrs.get('order'), label=_("الترتيب"), min_value=0, max_value=9999)
            except serializers.ValidationError as exc:
                raise serializers.ValidationError({'order': exc.detail})

        if 'control_id' in attrs and attrs['control_id'] is not None:
            try:
                attrs['control_id'] = validate_strict_int(attrs['control_id'], label=_("معرف الكنترول"), min_value=1)
            except serializers.ValidationError as exc:
                raise serializers.ValidationError({'control_id': exc.detail})

        validate_drf_unique_sync_field(
            SchoolMarksDistributionPlan, self.instance, attrs, 'control_id', _("معرف الكنترول مسجل مسبقاً لبند توزيع آخر.")
        )
        return attrs
