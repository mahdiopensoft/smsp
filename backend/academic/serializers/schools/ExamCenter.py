from django.utils.translation import gettext_lazy as _
from rest_framework import serializers
from academic.models.common.AcademicYear import AcademicYear
from academic.models.schools.ExamCenter import ExamCenter
from academic.utils.organization_helpers import resolve_core_org_geo_ids
from academic.utils.sync_validators import strip_sync_unique_validators, validate_drf_unique_sync_field
from academic.validators import (
    validate_arabic_person_name,
    validate_arabic_text,
    validate_code_format,
    validate_strict_int,
)
from config.imports.viewmodel_core import DynamicFieldsModelSerializer


class ExamCenterSerializer(DynamicFieldsModelSerializer):
    organization_name = serializers.SerializerMethodField(read_only=True)
    year_name = serializers.SerializerMethodField(read_only=True)
    governorate_name = serializers.SerializerMethodField(read_only=True)
    directorate_name = serializers.SerializerMethodField(read_only=True)
    name = serializers.CharField(source='name_ar', read_only=True)

    class Meta:
        model = ExamCenter
        fields = '__all__'
        read_only_fields = ['id', 'created_at', 'updated_at', 'deleted_at', 'is_deleted']

    def get_organization_name(self, obj):
        return obj.organization.name_ar if obj.organization_id and obj.organization else None

    def get_governorate_name(self, obj):
        return obj.governorate.name_ar if obj.governorate_id and obj.governorate else None

    def get_directorate_name(self, obj):
        return obj.directorate.name_ar if obj.directorate_id and obj.directorate else None

    def get_year_name(self, obj):
        if obj.academic_year_id and obj.academic_year:
            return str(obj.academic_year)
        return ""

    def to_representation(self, instance):
        ret = super().to_representation(instance)
        if instance.organization and (not ret.get('governorate') or not ret.get('directorate')):
            from academic.utils.organization_helpers import resolve_core_org_geo_ids
            gov_id, dir_id = resolve_core_org_geo_ids(instance.organization)
            if not ret.get('governorate') and gov_id:
                ret['governorate'] = gov_id
                if not ret.get('governorate_name'):
                    if getattr(instance.organization, 'fk_governorate', None):
                        ret['governorate_name'] = instance.organization.fk_governorate.name_ar
                    else:
                        from OpenSoftCoreV41.common.models.Governorate import Governorate
                        gov = Governorate.objects.filter(id=gov_id).first()
                        ret['governorate_name'] = gov.name_ar if gov else None
            if not ret.get('directorate') and dir_id:
                ret['directorate'] = dir_id
                if not ret.get('directorate_name'):
                    if getattr(instance.organization, 'fk_directorate', None):
                        ret['directorate_name'] = instance.organization.fk_directorate.name_ar
                    else:
                        from OpenSoftCoreV41.common.models.Directorate import Directorate
                        d = Directorate.objects.filter(id=dir_id).first()
                        ret['directorate_name'] = d.name_ar if d else None
        return ret

    def to_internal_value(self, data):
        mutable = data.copy() if hasattr(data, 'copy') else dict(data)
        for empty_key in (
            'academic_year', 'governorate', 'directorate', 'organization',
            'manager_user', 'control_id', 'students_capacity', 'reserve_capacity',
            'committees_num', 'teacher_committee_capacity',
        ):
            if empty_key in mutable and mutable.get(empty_key) == '':
                mutable[empty_key] = None
        for num_key in ('students_capacity', 'reserve_capacity', 'committees_num', 'teacher_committee_capacity'):
            if mutable.get(num_key) is None and self.instance is None:
                mutable[num_key] = 0
        for txt_key in ('name_ar', 'code', 'manager_name'):
            if txt_key in mutable and isinstance(mutable.get(txt_key), str):
                mutable[txt_key] = mutable[txt_key].strip()
        if mutable.get('is_active') is None:
            mutable['is_active'] = getattr(self.instance, 'is_active', True) if self.instance else True
        if mutable.get('is_backup') is None:
            mutable['is_backup'] = getattr(self.instance, 'is_backup', False) if self.instance else False
        if mutable.get('use_reserve_capacity') is None:
            mutable['use_reserve_capacity'] = getattr(self.instance, 'use_reserve_capacity', False) if self.instance else False
        return super().to_internal_value(mutable)

    def get_validators(self):
        return strip_sync_unique_validators(super().get_validators(), ('control_id', 'code', 'name_ar', 'academic_year'))

    def validate(self, attrs):
        attrs = super().validate(attrs)
        errors = {}

        if 'control_id' in attrs and attrs['control_id'] is not None:
            try:
                attrs['control_id'] = validate_strict_int(attrs['control_id'], label=_("معرف الكنترول"), min_value=1)
            except serializers.ValidationError as exc:
                errors['control_id'] = exc.detail
        validate_drf_unique_sync_field(ExamCenter, self.instance, attrs, 'control_id', _("معرف الكنترول مسجل مسبقاً لمركز امتحاني آخر."))

        raw_code = attrs.get('code') if 'code' in attrs else getattr(self.instance, 'code', None)
        clean_code = None
        try:
            clean_code = validate_code_format(raw_code, label=_("رمز المركز الامتحاني"), required=True, max_length=20)
        except serializers.ValidationError as exc:
            errors['code'] = exc.detail
        if clean_code and 'code' in attrs:
            attrs['code'] = clean_code

        year = attrs.get('academic_year') if 'academic_year' in attrs else getattr(self.instance, 'academic_year', None)
        if year is None:
            if self.instance is None:
                current_year = AcademicYear.objects.filter(is_current=True, is_deleted=False).first()
                if current_year is None:
                    errors['academic_year'] = _("العام الدراسي مطلوب للمركز الامتحاني.")
                else:
                    year = current_year
                    attrs['academic_year'] = current_year
            elif self.instance.academic_year_id:
                errors['academic_year'] = _("لا يمكن إلغاء ربط المركز الامتحاني بالعام الدراسي.")
        year_id = year.id if hasattr(year, 'id') else year

        raw_name_ar = attrs.get('name_ar') if 'name_ar' in attrs else getattr(self.instance, 'name_ar', None)
        clean_name = ''
        if raw_name_ar and str(raw_name_ar).strip():
            try:
                clean_name = validate_arabic_text(raw_name_ar, label=_("اسم المركز الامتحاني"), required=False) or ''
            except serializers.ValidationError as exc:
                errors['name_ar'] = exc.detail
        if 'name_ar' in attrs:
            attrs['name_ar'] = clean_name

        if 'manager_name' in attrs:
            try:
                attrs['manager_name'] = validate_arabic_person_name(
                    attrs.get('manager_name'),
                    label=_("اسم مدير المركز"),
                    required=False,
                    min_words=1,
                )
            except serializers.ValidationError as exc:
                errors['manager_name'] = exc.detail

        for field_name, max_v, label in (
            ('students_capacity', 50000, _("سعة المركز")),
            ('reserve_capacity', 10000, _("السعة الاحتياطية")),
            ('committees_num', 2000, _("عدد اللجان")),
            ('teacher_committee_capacity', 10000, _("عدد المراقبين")),
        ):
            if field_name in attrs and attrs[field_name] is not None:
                try:
                    attrs[field_name] = validate_strict_int(
                        attrs[field_name], label=label, min_value=0, max_value=max_v, allow_null=True
                    )
                except serializers.ValidationError as exc:
                    errors[field_name] = exc.detail

        use_reserve = attrs.get('use_reserve_capacity', getattr(self.instance, 'use_reserve_capacity', False))
        reserve_cap = attrs.get('reserve_capacity', getattr(self.instance, 'reserve_capacity', 0))
        if use_reserve and (reserve_cap is None or int(reserve_cap) <= 0):
            errors['reserve_capacity'] = _("عند تفعيل السعة الاحتياطية يجب إدخال سعة احتياطية أكبر من الصفر.")

        gov = attrs.get('governorate', getattr(self.instance, 'governorate', None))
        direc = attrs.get('directorate', getattr(self.instance, 'directorate', None))
        org = attrs.get('organization', getattr(self.instance, 'organization', None))
        gov_id = gov.id if hasattr(gov, 'id') else gov
        dir_id = direc.id if hasattr(direc, 'id') else direc

        if direc is not None and gov_id:
            dir_gov_id = getattr(direc, 'fk_governorate_id', None) or getattr(direc, 'governorate_id', None)
            if dir_gov_id and dir_gov_id != gov_id:
                errors['directorate'] = _("المديرية المختارة لا تنتمي إلى المحافظة المحددة.")

        if org is not None:
            org_gov_id, org_dir_id = resolve_core_org_geo_ids(org)
            if gov_id and org_gov_id and gov_id != org_gov_id:
                errors['organization'] = _("المدرسة المستضيفة لا تنتمي إلى المحافظة المختارة.")
            if dir_id and org_dir_id and dir_id != org_dir_id:
                errors['organization'] = _("المدرسة المستضيفة لا تنتمي إلى المديرية المختارة.")

        effective_name = clean_name
        if not effective_name and org and getattr(org, 'name_ar', None):
            effective_name = f"مركز {org.name_ar}"[:150]

        if clean_code:
            base_qs = ExamCenter.objects.filter(academic_year_id=year_id, is_deleted=False)
            if self.instance and self.instance.pk:
                base_qs = base_qs.exclude(pk=self.instance.pk)
            if base_qs.filter(code__iexact=clean_code).exists():
                errors['code'] = _("رمز المركز الامتحاني مسجل مسبقاً في نفس السنة الدراسية.")
            if effective_name and base_qs.filter(name_ar__iexact=effective_name).exists():
                errors['name_ar'] = _("اسم المركز الامتحاني مسجل مسبقاً في نفس السنة الدراسية.")

        if errors:
            raise serializers.ValidationError(errors)
        return attrs
