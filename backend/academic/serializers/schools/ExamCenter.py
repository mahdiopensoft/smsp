from django.utils.translation import gettext_lazy as _
from rest_framework import serializers
from academic.models.schools.ExamCenter import ExamCenter
from academic.utils.sync_validators import strip_sync_unique_validators, validate_drf_unique_sync_field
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
        validate_drf_unique_sync_field(ExamCenter, self.instance, attrs, 'control_id', _("معرف الكنترول مسجل مسبقاً لمركز امتحاني آخر."))
        code = attrs.get('code') if 'code' in attrs else getattr(self.instance, 'code', None)
        if not code or not str(code).strip():
            raise serializers.ValidationError({'code': _("رمز المركز الامتحاني مطلوب.")})
        clean_code = str(code).strip()
        if 'code' in attrs:
            attrs['code'] = clean_code

        year = attrs.get('academic_year') if 'academic_year' in attrs else getattr(self.instance, 'academic_year', None)
        year_id = year.id if hasattr(year, 'id') else year

        name_ar = attrs.get('name_ar') if 'name_ar' in attrs else getattr(self.instance, 'name_ar', None)
        clean_name = str(name_ar).strip() if name_ar and str(name_ar).strip() else ''
        org = attrs.get('organization') if 'organization' in attrs else getattr(self.instance, 'organization', None)
        effective_name = clean_name
        if not effective_name and org and getattr(org, 'name_ar', None):
            effective_name = f"مركز {org.name_ar}"
        if 'name_ar' in attrs:
            attrs['name_ar'] = clean_name

        base_qs = ExamCenter.objects.filter(academic_year_id=year_id, is_deleted=False)
        if self.instance and self.instance.pk:
            base_qs = base_qs.exclude(pk=self.instance.pk)

        errors = {}
        if base_qs.filter(code__iexact=clean_code).exists():
            errors['code'] = _("رمز المركز الامتحاني مسجل مسبقاً في نفس السنة الدراسية.")
        if effective_name and base_qs.filter(name_ar__iexact=effective_name).exists():
            errors['name_ar'] = _("اسم المركز الامتحاني مسجل مسبقاً في نفس السنة الدراسية.")
        if errors:
            raise serializers.ValidationError(errors)
        return attrs
