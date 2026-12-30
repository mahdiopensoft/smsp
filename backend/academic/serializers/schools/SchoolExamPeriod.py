from rest_framework import serializers
from django.utils.translation import gettext_lazy as _
from academic.choices.school_choices import ExamPeriodChoice, normalize_exam_period_code
from academic.models.common.AcademicYear import AcademicYear
from academic.models.schools.SchoolExamPeriod import SchoolExamPeriod
from academic.utils.sync_validators import strip_sync_unique_validators, validate_drf_unique_sync_field
from academic.validators import validate_strict_int
from config.imports.viewmodel_core import DynamicFieldsModelSerializer


class SchoolExamPeriodSerializer(DynamicFieldsModelSerializer):
    period_display = serializers.CharField(source='get_period_display', read_only=True)
    name_ar = serializers.CharField(source='get_period_display', read_only=True)
    academic_year_name = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = SchoolExamPeriod
        fields = [
            'id',
            'ex_id',
            'academic_year',
            'academic_year_name',
            'period',
            'period_display',
            'name_ar',
            'start_at',
            'end_at',
            'control_id',
            'source_system',
            'last_synced_at',
            'created_at',
            'is_deleted',
        ]
        read_only_fields = ['id', 'created_at', 'is_deleted']

    def get_academic_year_name(self, obj):
        if obj.academic_year_id and obj.academic_year:
            return str(obj.academic_year)
        return "عام (كل السنوات)"

    def to_internal_value(self, data):
        mutable = data.copy() if hasattr(data, 'copy') else dict(data)
        if 'fk_year' in mutable and 'academic_year' not in mutable:
            mutable['academic_year'] = mutable.get('fk_year')
        if 'period' not in mutable and mutable.get('code') not in (None, ''):
            mutable['period'] = mutable.get('code')
        if 'period' in mutable:
            raw_period = mutable.get('period')
            if raw_period in (None, ''):
                mutable['period'] = None
            else:
                norm = normalize_exam_period_code(raw_period)
                if norm and norm.isdigit():
                    mutable['period'] = int(norm)
        for empty_key in ('academic_year', 'start_at', 'end_at'):
            if mutable.get(empty_key) == '':
                mutable[empty_key] = None
        return super().to_internal_value(mutable)

    def get_validators(self):
        return strip_sync_unique_validators(
            super().get_validators(),
            excluded_fields=('control_id', 'academic_year', 'period'),
        )

    def validate(self, attrs):
        attrs = super().validate(attrs)
        errors = {}

        period = attrs.get('period') if 'period' in attrs else getattr(self.instance, 'period', None)
        if period is None:
            errors['period'] = _("الفترة الامتحانية مطلوبة.")
        elif period not in ExamPeriodChoice.values:
            errors['period'] = _("قيمة الفترة غير صالحة؛ يجب أن تكون من الفترة الأولى حتى الثامنة.")

        start_at = attrs.get('start_at') if 'start_at' in attrs else getattr(self.instance, 'start_at', None)
        end_at = attrs.get('end_at') if 'end_at' in attrs else getattr(self.instance, 'end_at', None)
        if not start_at:
            errors['start_at'] = _("وقت البداية مطلوب.")
        if not end_at:
            errors['end_at'] = _("وقت النهاية مطلوب.")
        if start_at and end_at:
            if start_at >= end_at:
                errors['end_at'] = _("يجب أن يكون وقت النهاية بعد وقت البداية.")
            else:
                duration_min = (int(end_at.hour) * 60 + int(end_at.minute)) - (int(start_at.hour) * 60 + int(start_at.minute))
                if duration_min < 15:
                    errors['end_at'] = _("مدة الفترة الامتحانية يجب أن لا تقل عن 15 دقيقة.")

        academic_year = attrs.get('academic_year') if 'academic_year' in attrs else getattr(self.instance, 'academic_year', None)
        if academic_year is None and self.instance is None:
            current_year = AcademicYear.objects.filter(is_current=True, is_deleted=False).first()
            if current_year is None:
                errors['academic_year'] = _("لا توجد سنة دراسية حالية مفعلة في النظام.")
            else:
                academic_year = current_year
                attrs['academic_year'] = current_year
        elif academic_year is None and self.instance is not None and self.instance.academic_year_id:
            errors['academic_year'] = _("لا يمكن إلغاء ربط الفترة الامتحانية بالسنة الدراسية.")

        if 'control_id' in attrs and attrs['control_id'] is not None:
            try:
                attrs['control_id'] = validate_strict_int(attrs['control_id'], label=_("معرف الكنترول"), min_value=1)
            except serializers.ValidationError as exc:
                errors['control_id'] = exc.detail

        if errors:
            raise serializers.ValidationError(errors)

        year_id = academic_year.id if hasattr(academic_year, 'id') else academic_year

        dup_errors = {}
        base_qs = SchoolExamPeriod.objects.filter(is_deleted=False, academic_year_id=year_id)
        if self.instance and self.instance.pk:
            base_qs = base_qs.exclude(pk=self.instance.pk)

        if base_qs.filter(period=period).exists():
            dup_errors['period'] = _("هذه الفترة مسجلة مسبقاً في نفس السنة الدراسية.")

        overlap_period = base_qs.filter(
            start_at__lt=end_at,
            end_at__gt=start_at,
        ).first()
        if overlap_period:
            dup_errors['start_at'] = _(
                "يوجد تداخل زمني مع فترة امتحانية أخرى (%s: %s - %s) في نفس السنة الدراسية."
            ) % (
                overlap_period.period_display,
                overlap_period.start_at.strftime('%H:%M'),
                overlap_period.end_at.strftime('%H:%M'),
            )
        else:
            earlier_after = base_qs.filter(period__lt=period, end_at__gt=start_at).first()
            if earlier_after:
                dup_errors['start_at'] = _(
                    "وقت بداية هذه الفترة يجب أن يكون بعد أو عند انتهاء الفترة السابقة (%s: %s)."
                ) % (earlier_after.period_display, earlier_after.end_at.strftime('%H:%M'))
            later_before = base_qs.filter(period__gt=period, start_at__lt=end_at).first()
            if later_before:
                dup_errors['end_at'] = _(
                    "وقت نهاية هذه الفترة يجب أن يكون قبل أو عند بداية الفترة اللاحقة (%s: %s)."
                ) % (later_before.period_display, later_before.start_at.strftime('%H:%M'))

        if dup_errors:
            raise serializers.ValidationError(dup_errors)

        validate_drf_unique_sync_field(
            SchoolExamPeriod,
            self.instance,
            attrs,
            'control_id',
            _("معرف الكنترول مسجل مسبقاً لفترة امتحانية أخرى."),
        )
        return attrs
