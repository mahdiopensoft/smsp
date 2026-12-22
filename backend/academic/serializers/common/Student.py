from rest_framework import serializers
from django.utils.translation import gettext_lazy as _
from academic.choices.school_choices import get_stage_name
from academic.models.common.Student import Student
from academic.utils.sync_validators import strip_sync_unique_validators, validate_drf_unique_sync_field

class StudentSerializer(serializers.ModelSerializer):
    country_name = serializers.CharField(source='country.name_ar', read_only=True)
    nationality_name = serializers.CharField(source='nationality.name_ar', read_only=True)
    registration_year_name = serializers.SerializerMethodField(read_only=True)
    governorate_id = serializers.SerializerMethodField(read_only=True)
    governorate_name = serializers.SerializerMethodField(read_only=True)
    directorate_name = serializers.CharField(source='directorate.name_ar', read_only=True)
    organization_name = serializers.CharField(source='organization.name_ar', read_only=True)
    exam_center_name = serializers.CharField(source='exam_center.name_ar', read_only=True)
    exam_center_code = serializers.CharField(source='exam_center.code', read_only=True)
    current_seat_number = serializers.SerializerMethodField(read_only=True)
    current_committee_name = serializers.SerializerMethodField(read_only=True)
    institution_type = serializers.CharField(read_only=True)
    gender_display = serializers.CharField(source='get_gender_display', read_only=True)
    academic_info = serializers.SerializerMethodField(read_only=True)
    religion_name = serializers.SerializerMethodField(read_only=True)
    guardian_details = serializers.SerializerMethodField(read_only=True)
    classification_details = serializers.SerializerMethodField(read_only=True)

    # تفاصيل المدارس
    stage_id = serializers.SerializerMethodField(read_only=True)
    stage_name = serializers.SerializerMethodField(read_only=True)
    class_track_name = serializers.CharField(source='class_track.full_name', read_only=True)
    section_id = serializers.IntegerField(source='fk_section_id', read_only=True)
    section_name = serializers.CharField(source='fk_section.name_ar', read_only=True)

    # تفاصيل الجامعات
    university_college_name = serializers.CharField(source='university_college.name_ar', read_only=True)
    university_department_name = serializers.CharField(source='university_department.name_ar', read_only=True)
    university_specialization_name = serializers.CharField(source='university_specialization.name_ar', read_only=True)
    university_level_name = serializers.CharField(source='university_level.name_ar', read_only=True)

    # تفاصيل المعاهد
    institute_field_name = serializers.CharField(source='institute_field.name_ar', read_only=True)
    institute_education_system_name = serializers.CharField(source='institute_education_system.name_ar', read_only=True)
    institute_specialization_name = serializers.CharField(source='institute_specialization.name_ar', read_only=True)
    institute_level_name = serializers.CharField(source='institute_level.name_ar', read_only=True)

    class Meta:
        model = Student
        fields = '__all__'
        read_only_fields = ['id', 'created_at', 'updated_at', 'deleted_at', 'is_deleted']

    def get_stage_id(self, obj):
        if obj.class_track and getattr(obj.class_track, 'level', None):
            return getattr(obj.class_track.level, 'stage', None)
        return None

    def get_stage_name(self, obj):
        if obj.class_track and getattr(obj.class_track, 'level', None):
            return get_stage_name(getattr(obj.class_track.level, 'stage', None))
        return None

    def get_governorate_id(self, obj):
        if obj.governorate_id:
            return obj.governorate_id
        if obj.directorate and getattr(obj.directorate, 'fk_governorate_id', None):
            return obj.directorate.fk_governorate_id
        if obj.organization:
            from academic.utils.organization_helpers import resolve_core_org_geo_ids
            gov_id, _ = resolve_core_org_geo_ids(obj.organization)
            if gov_id:
                return gov_id
        return None

    def get_governorate_name(self, obj):
        if obj.governorate:
            return obj.governorate.name_ar
        if obj.directorate and getattr(obj.directorate, 'fk_governorate', None):
            return obj.directorate.fk_governorate.name_ar
        gov_id = self.get_governorate_id(obj)
        if gov_id:
            from OpenSoftCoreV41.common.models.Governorate import Governorate
            g = Governorate.objects.filter(id=gov_id).first()
            if g:
                return g.name_ar
        return None

    def validate(self, attrs):
        attrs = super().validate(attrs)
        validate_drf_unique_sync_field(Student, self.instance, attrs, 'academic_number', _("الرقم الأكاديمي مسجل مسبقاً لطالب آخر."))
        validate_drf_unique_sync_field(Student, self.instance, attrs, 'control_id', _("معرف الكنترول مسجل مسبقاً لطالب آخر."))
        validate_drf_unique_sync_field(Student, self.instance, attrs, 'ex_id', _("المعرف الخارجي (UUID) مسجل مسبقاً لطالب آخر."))
        return attrs

    def get_validators(self):
        return strip_sync_unique_validators(super().get_validators())

    def to_representation(self, instance):
        ret = super().to_representation(instance)
        if not ret.get('governorate') and ret.get('governorate_id'):
            ret['governorate'] = ret['governorate_id']
        # استنتاج المديرية إذا كانت غير مسجلة ولكن المؤسسة محددة
        if not ret.get('directorate') and instance.organization:
            from academic.utils.organization_helpers import resolve_core_org_geo_ids
            _, dir_id = resolve_core_org_geo_ids(instance.organization)
            if dir_id:
                ret['directorate'] = dir_id
                if not ret.get('directorate_name'):
                    if getattr(instance.organization, 'fk_directorate', None):
                        ret['directorate_name'] = instance.organization.fk_directorate.name_ar
                    else:
                        from OpenSoftCoreV41.common.models.Directorate import Directorate
                        d = Directorate.objects.filter(id=dir_id).first()
                        if d:
                            ret['directorate_name'] = d.name_ar
        return ret

    def to_internal_value(self, data):
        payload = data.copy() if hasattr(data, 'copy') else dict(data)
        self._raw_sync_payload = payload.copy() if hasattr(payload, 'copy') else dict(payload)
        for nullable_key in ('academic_number', 'birthdate'):
            if nullable_key in payload and payload.get(nullable_key) == '':
                payload[nullable_key] = None
        if 'classifications' in payload and payload.get('classifications') is None:
            payload['classifications'] = []
        return super().to_internal_value(payload)

    @staticmethod
    def _sync_flat_compatibility_fields(instance):
        updated_fields = []
        if instance.religion_fk_id and instance.religion_fk:
            rel_name = (instance.religion_fk.name_ar or '')[:50]
            if rel_name and instance.religion != rel_name:
                instance.religion = rel_name
                updated_fields.append('religion')
        if instance.guardian_id and instance.guardian and not instance.parent_name:
            instance.parent_name = (instance.guardian.name or '')[:150]
            updated_fields.append('parent_name')
        if updated_fields:
            instance.save(update_fields=updated_fields)

    def create(self, validated_data):
        classifications = validated_data.pop('classifications', None)
        instance = super().create(validated_data)
        if classifications is not None:
            instance.classifications.set(classifications)
        self._sync_flat_compatibility_fields(instance)
        return instance

    def update(self, instance, validated_data):
        classifications = validated_data.pop('classifications', None)
        instance = super().update(instance, validated_data)
        if classifications is not None:
            instance.classifications.set(classifications)
        self._sync_flat_compatibility_fields(instance)
        return instance

    def get_religion_name(self, obj):
        if obj.religion_fk_id and obj.religion_fk:
            return obj.religion_fk.name_ar
        return obj.religion

    def get_guardian_details(self, obj):
        if not obj.guardian_id or not obj.guardian:
            return None
        g = obj.guardian
        return {
            'id': g.id,
            'name': g.name,
            'identity_type': g.identity_type,
            'identity_type_display': g.get_identity_type_display() if g.identity_type else None,
            'identity_number': g.identity_number,
            'phone_number': g.phone_number,
            'home_number': g.home_number,
            'job': g.job,
            'address': g.address,
            'control_id': g.control_id,
        }

    def get_classification_details(self, obj):
        items = getattr(obj, 'prefetched_classifications', None)
        if items is None:
            items = obj.classifications.filter(is_deleted=False)
        return [
            {
                'id': item.id,
                'name': item.name,
                'color': item.color,
            }
            for item in items
            if not getattr(item, 'is_deleted', False)
        ]

    def get_registration_year_name(self, obj):
        if obj.registration_date:
            return str(obj.registration_date)
        return None

    def _get_latest_seat_assignment(self, obj):
        cached = getattr(obj, '_cached_latest_seat', False)
        if cached is not False:
            return cached
        seats = getattr(obj, 'prefetched_seat_assignments', None)
        if seats is not None:
            res = seats[0] if seats else None
        else:
            res = obj.seat_assignments.filter(is_deleted=False).select_related('committee').order_by('-academic_year_id', 'is_retake', '-exam_round', '-id').first()
        obj._cached_latest_seat = res
        return res

    def get_current_seat_number(self, obj):
        seat = self._get_latest_seat_assignment(obj)
        return seat.seat_number if seat else None

    def get_current_committee_name(self, obj):
        seat = self._get_latest_seat_assignment(obj)
        return seat.committee.name if (seat and seat.committee) else None

    def get_academic_info(self, obj):
        inst_type = getattr(obj, 'institution_type', 'school')
        if inst_type == "university":
            parts = [
                obj.university_college.name_ar if obj.university_college else "",
                obj.university_specialization.name_ar if obj.university_specialization else "",
                obj.university_level.name_ar if obj.university_level else ""
            ]
            return " - ".join([p for p in parts if p]) or "تعليم جامعي"
        elif inst_type == "institute":
            parts = [
                obj.institute_field.name_ar if obj.institute_field else "",
                obj.institute_specialization.name_ar if obj.institute_specialization else "",
                obj.institute_level.name_ar if obj.institute_level else ""
            ]
            return " - ".join([p for p in parts if p]) or "تعليم وتدريب مهني"
        else:
            if obj.class_track:
                return obj.class_track.full_name
            return "تعليم مدرسي"

