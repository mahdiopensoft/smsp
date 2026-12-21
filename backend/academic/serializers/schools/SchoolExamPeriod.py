from django.db import transaction
from rest_framework import serializers
from rest_framework.validators import UniqueValidator
from django.utils.translation import gettext_lazy as _
from academic.choices.school_choices import ExamPeriodChoice, normalize_exam_period_code
from academic.models.schools.SchoolExamPeriod import SchoolExamPeriod
from academic.utils.ordering import get_next_order, move_to_order, shift_for_insert
from academic.utils.sync_validators import strip_sync_unique_validators, validate_drf_unique_sync_field
from config.imports.viewmodel_core import DynamicFieldsModelSerializer


def get_exam_period_scope(academic_year_id=None):
    return {'academic_year_id': academic_year_id}


def get_next_exam_period_order(academic_year_id=None):
    return get_next_order(SchoolExamPeriod, 'order', scope=get_exam_period_scope(academic_year_id))


class SchoolExamPeriodSerializer(DynamicFieldsModelSerializer):
    academic_year_name = serializers.SerializerMethodField(read_only=True)
    period = serializers.IntegerField(read_only=True)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        order_field = self.fields.get('order')
        if order_field is not None:
            order_field.validators = [
                v for v in order_field.validators
                if not isinstance(v, UniqueValidator)
            ]

    class Meta:
        model = SchoolExamPeriod
        fields = '__all__'
        read_only_fields = ['id', 'created_at', 'updated_at', 'deleted_at', 'is_deleted']
        extra_kwargs = {
            'order': {'required': False, 'allow_null': True},
        }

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
        for empty_key in ('academic_year', 'start_at', 'end_at', 'name_en'):
            if mutable.get(empty_key) == '':
                mutable[empty_key] = None
            elif empty_key == 'name_en' and isinstance(mutable.get('name_en'), str):
                cleaned_en = mutable['name_en'].strip()
                mutable['name_en'] = cleaned_en if cleaned_en else None
        if mutable.get('is_active') is None and self.instance is None:
            mutable['is_active'] = True
        if 'order' in mutable and mutable.get('order') in (None, ''):
            mutable['order'] = None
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

        if 'order' in attrs:
            order = attrs.get('order')
        elif self.instance:
            order = self.instance.order
        else:
            order = None

        if order is None:
            if not self.instance:
                attrs['order'] = get_next_exam_period_order(year_id)
            else:
                raise serializers.ValidationError({'order': _("ترتيب الفترة الامتحانية مطلوب عند التعديل.")})
        elif order < 1 or order > 1000:
            raise serializers.ValidationError({'order': _("ترتيب الفترة الامتحانية يجب أن يكون بين 1 و 1000.")})

        clean_code = str(code).strip()
        clean_name_ar = str(name_ar).strip()
        name_en = attrs.get('name_en') if 'name_en' in attrs else getattr(self.instance, 'name_en', None)
        clean_name_en = str(name_en).strip() if name_en and str(name_en).strip() else None
        if 'name_en' in attrs:
            attrs['name_en'] = clean_name_en

        dup_errors = {}
        base_qs = SchoolExamPeriod.objects.filter(is_deleted=False, academic_year_id=year_id)
        if self.instance and self.instance.pk:
            base_qs = base_qs.exclude(pk=self.instance.pk)

        if base_qs.filter(code__iexact=clean_code).exists():
            dup_errors['code'] = _("كود الفترة الامتحانية مسجل مسبقاً في نفس السنة الدراسية.")

        if base_qs.filter(name_ar__iexact=clean_name_ar).exists():
            dup_errors['name_ar'] = _("اسم الفترة الامتحانية (عربي) مسجل مسبقاً في نفس السنة الدراسية.")

        if clean_name_en and base_qs.filter(name_en__iexact=clean_name_en).exists():
            dup_errors['name_en'] = _("اسم الفترة الامتحانية (إنجليزي) مسجل مسبقاً في نفس السنة الدراسية.")

        if start_at and end_at and base_qs.filter(start_at=start_at, end_at=end_at).exists():
            dup_errors['start_at'] = _("توجد فترة امتحانية أخرى بنفس وقت البداية والنهاية في نفس السنة الدراسية.")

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

    def create(self, validated_data):
        with transaction.atomic():
            yr = validated_data.get('academic_year')
            scope = get_exam_period_scope(yr.id if yr else None)
            target_order = validated_data.get('order')
            if target_order is None:
                target_order = get_next_order(SchoolExamPeriod, 'order', scope=scope)
                validated_data['order'] = target_order
            else:
                shift_for_insert(SchoolExamPeriod, 'order', target_order, scope=scope)
            return super().create(validated_data)

    def update(self, instance, validated_data):
        with transaction.atomic():
            old_scope = get_exam_period_scope(instance.academic_year_id)
            new_yr = validated_data.get('academic_year', instance.academic_year)
            new_scope = get_exam_period_scope(new_yr.id if new_yr else None)
            new_order = validated_data.pop('order', None)
            if new_scope != old_scope:
                target_order = new_order if new_order is not None else get_next_order(SchoolExamPeriod, 'order', scope=new_scope)
                shift_for_insert(SchoolExamPeriod, 'order', target_order, scope=new_scope)
                validated_data['order'] = target_order
            elif new_order is not None and new_order != instance.order:
                move_to_order(SchoolExamPeriod, 'order', instance, new_order, scope=old_scope)
            return super().update(instance, validated_data)
