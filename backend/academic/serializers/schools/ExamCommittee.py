from django.utils.translation import gettext_lazy as _
from rest_framework import serializers
from academic.models.schools.ExamCommittee import ExamCommittee
from academic.utils.sync_validators import strip_sync_unique_validators, validate_drf_unique_sync_field
from academic.validators import normalize_required_str, validate_strict_int
from config.imports.viewmodel_core import DynamicFieldsModelSerializer


class ExamCommitteeSerializer(DynamicFieldsModelSerializer):
    exam_center_name = serializers.CharField(source='exam_center.name_ar', read_only=True)
    exam_center_code = serializers.CharField(source='exam_center.code', read_only=True)
    year_name = serializers.CharField(source='academic_year.name', read_only=True)

    class Meta:
        model = ExamCommittee
        fields = '__all__'
        read_only_fields = ['id', 'created_at', 'updated_at', 'deleted_at', 'is_deleted']

    def get_validators(self):
        return strip_sync_unique_validators(super().get_validators(), ('control_id', 'exam_center', 'name'))

    def to_internal_value(self, data):
        mutable = data.copy() if hasattr(data, 'copy') else dict(data)
        if 'name' in mutable and isinstance(mutable.get('name'), str):
            mutable['name'] = mutable['name'].strip()
        for key in ('academic_year', 'control_id'):
            if key in mutable and mutable.get(key) == '':
                mutable[key] = None
        if 'num_students' in mutable and mutable.get('num_students') in ('', None):
            mutable['num_students'] = 0
        return super().to_internal_value(mutable)

    def validate(self, attrs):
        attrs = super().validate(attrs)
        errors = {}

        if 'control_id' in attrs and attrs['control_id'] is not None:
            try:
                attrs['control_id'] = validate_strict_int(attrs['control_id'], label=_("معرف الكنترول"), min_value=1)
            except serializers.ValidationError as exc:
                errors['control_id'] = exc.detail
        validate_drf_unique_sync_field(ExamCommittee, self.instance, attrs, 'control_id', _("معرف الكنترول مسجل مسبقاً للجنة أخرى."))

        raw_name = attrs.get('name') if 'name' in attrs else getattr(self.instance, 'name', None)
        clean_name = None
        try:
            clean_name = normalize_required_str(raw_name, label=_("اسم اللجنة"))
        except serializers.ValidationError as exc:
            errors['name'] = exc.detail
        if clean_name is not None:
            attrs['name'] = clean_name

        raw_num = attrs.get('num_students') if 'num_students' in attrs else getattr(self.instance, 'num_students', 0)
        try:
            attrs['num_students'] = validate_strict_int(
                raw_num if raw_num is not None else 0,
                label=_("عدد طلاب اللجنة"),
                min_value=0,
                max_value=5000,
                allow_null=False,
            )
        except serializers.ValidationError as exc:
            errors['num_students'] = exc.detail

        center = attrs.get('exam_center') if 'exam_center' in attrs else getattr(self.instance, 'exam_center', None)
        center_id = center.id if hasattr(center, 'id') else center
        year = attrs.get('academic_year') if 'academic_year' in attrs else getattr(self.instance, 'academic_year', None)
        year_id = year.id if hasattr(year, 'id') else year
        if center is not None and year_id and getattr(center, 'academic_year_id', None) and year_id != center.academic_year_id:
            errors['academic_year'] = _("السنة الدراسية للجنة يجب أن تطابق السنة الدراسية للمركز الامتحاني.")

        if center_id and clean_name:
            qs = ExamCommittee.objects.filter(exam_center_id=center_id, name__iexact=clean_name, is_deleted=False)
            if self.instance and self.instance.pk:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                errors['name'] = _("اسم اللجنة مسجل مسبقاً في نفس المركز الامتحاني.")

        if errors:
            raise serializers.ValidationError(errors)
        return attrs
