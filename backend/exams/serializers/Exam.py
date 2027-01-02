from rest_framework import serializers
from OpenSoftCoreV41.utils.classes.serializers import DynamicFieldsModelSerializer
from exams.models.Exam import Exam


class ExamListSerializer(serializers.ListSerializer):
    def to_representation(self, data):
        iterable = list(data.all() if hasattr(data, 'all') else data)
        if iterable:
            from exams.services.exam_list_prefetch_service import build_exam_list_batch_context
            exam_ids = [getattr(item, 'id', None) for item in iterable if getattr(item, 'id', None) is not None]
            include_print = 'print_status' in getattr(self.child, 'fields', {})
            self.child.context.update(
                build_exam_list_batch_context(exam_ids, include_print_status=include_print)
            )
        return super().to_representation(iterable)


class ExamSerializer(DynamicFieldsModelSerializer):
    name = serializers.SerializerMethodField(read_only=True)
    name_ar = serializers.SerializerMethodField(read_only=True)
    subject_name = serializers.SerializerMethodField(read_only=True)
    school_subject_name = serializers.CharField(source='school_subject.name_ar', read_only=True, default=None)
    school_subject_code = serializers.CharField(source='school_subject.subject_code', read_only=True, default=None)
    year_name = serializers.SerializerMethodField(read_only=True)
    governorate_name = serializers.SerializerMethodField(read_only=True)
    directorate_name = serializers.SerializerMethodField(read_only=True)
    region_name = serializers.CharField(source='region.name_ar', read_only=True, default=None)
    country_name = serializers.CharField(source='country.name_ar', read_only=True, default=None)
    stage_name = serializers.SerializerMethodField(read_only=True)
    class_track_name = serializers.SerializerMethodField(read_only=True)
    schedule_date = serializers.CharField(source='examSchedule.date', read_only=True, default=None)
    schedule_duration = serializers.IntegerField(source='examSchedule.duration', read_only=True, default=None)
    schedule_name = serializers.CharField(source='examSchedule.name', read_only=True, default=None)
    target_scope_level_display = serializers.CharField(source='get_target_scope_level_display', read_only=True)
    models_mode_display = serializers.CharField(source='get_models_mode_display', read_only=True)
    creation_mode_display = serializers.CharField(source='get_creation_mode_display', read_only=True)
    institution_type_display = serializers.CharField(source='get_institution_type_display', read_only=True)
    targeted_scopes_summary = serializers.SerializerMethodField(read_only=True)
    versions_count = serializers.SerializerMethodField(read_only=True)
    questions_count = serializers.SerializerMethodField(read_only=True)
    students_count = serializers.SerializerMethodField(read_only=True)
    versions_list = serializers.SerializerMethodField(read_only=True)
    target_scopes_data = serializers.SerializerMethodField(read_only=True)
    model_region_assignments_data = serializers.SerializerMethodField(read_only=True)
    active_distribution = serializers.SerializerMethodField(read_only=True)
    approved_by_name = serializers.SerializerMethodField(read_only=True)
    print_status = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = Exam
        fields = '__all__'
        read_only_fields = ['id', 'created_at', 'is_deleted']
        list_serializer_class = ExamListSerializer

    def _get_exam_target_scopes(self, obj):
        scopes_map = self.context.get('_target_scopes_map')
        if isinstance(scopes_map, dict) and obj.id in scopes_map:
            return scopes_map[obj.id]
        if hasattr(obj, 'target_scopes'):
            return list(obj.target_scopes.filter(is_deleted=False))
        return []

    def get_target_scopes_data(self, obj):
        from exams.serializers.ExamTargetScope import ExamTargetScopeSerializer
        return ExamTargetScopeSerializer(self._get_exam_target_scopes(obj), many=True).data

    def get_model_region_assignments_data(self, obj):
        from exams.serializers.ExamModelRegionAssignment import ExamModelRegionAssignmentSerializer
        ra_map = self.context.get('_region_assign_map')
        if isinstance(ra_map, dict) and obj.id in ra_map:
            return ExamModelRegionAssignmentSerializer(ra_map[obj.id], many=True).data
        if hasattr(obj, 'model_region_assignments'):
            return ExamModelRegionAssignmentSerializer(obj.model_region_assignments.filter(is_deleted=False), many=True).data
        return []

    def get_year_name(self, obj):
        if not obj.year:
            return '-'
        return str(obj.year)

    def get_subject_name(self, obj):
        return obj.resolved_subject_name or 'عام'

    def get_name(self, obj):
        return str(obj)

    def get_name_ar(self, obj):
        return str(obj)

    def get_versions_count(self, obj):
        v_map = self.context.get('_versions_count_map')
        if isinstance(v_map, dict) and obj.id in v_map:
            return v_map[obj.id]
        if hasattr(obj, 'annotated_versions_count'):
            return obj.annotated_versions_count
        if hasattr(obj, 'prefetched_versions_count'):
            return obj.prefetched_versions_count
        return obj.versions.filter(is_deleted=False).count()

    def get_questions_count(self, obj):
        q_map = self.context.get('_questions_count_map')
        if isinstance(q_map, dict) and obj.id in q_map:
            return q_map[obj.id]
        if hasattr(obj, 'annotated_questions_count'):
            return obj.annotated_questions_count
        first_version = obj.versions.filter(is_deleted=False).first()
        if first_version:
            return first_version.question_orders.filter(is_deleted=False).count()
        return 0

    def get_students_count(self, obj):
        s_map = self.context.get('_students_count_map')
        if isinstance(s_map, dict) and obj.id in s_map:
            return s_map[obj.id]
        if hasattr(obj, 'annotated_students_count'):
            return obj.annotated_students_count
        from exams.models.StudentExamRegistration import StudentExamRegistration
        return StudentExamRegistration.objects.filter(examVersion__exam=obj, is_deleted=False).count()

    def get_versions_list(self, obj):
        vl_map = self.context.get('_versions_list_map')
        if isinstance(vl_map, dict) and obj.id in vl_map:
            return vl_map[obj.id]
        return [
            {
                "id": v.id,
                "versionCode": v.versionCode,
                "sequence_order": getattr(v, 'sequence_order', 1),
                "display_label": getattr(v, 'display_label', None) or v.versionCode,
                "key_status": getattr(v, 'key_status', 'DRAFT'),
            }
            for v in obj.versions.filter(is_deleted=False).order_by('sequence_order', 'versionCode', 'id')
        ]

    def get_approved_by_name(self, obj):
        u = getattr(obj, 'approved_by', None)
        if u:
            full = f"{getattr(u, 'first_name', '') or ''} {getattr(u, 'last_name', '') or ''}".strip()
            return full or getattr(u, 'username', str(u))
        return None

    def get_print_status(self, obj):
        status_map = self.context.get('_print_status_map')
        if isinstance(status_map, dict) and obj.id in status_map:
            return status_map[obj.id]
        from exams.services.printing.print_status_service import build_exam_print_status_map
        return build_exam_print_status_map([obj.id]).get(obj.id)

    def get_active_distribution(self, obj):
        dist_map = self.context.get('_active_dist_map')
        if isinstance(dist_map, dict) and obj.id in dist_map:
            return dist_map[obj.id]
        active_statuses = ['scheduled', 'dispatched', 'accessible', 'in_progress']
        dist = obj.distributions.filter(is_deleted=False, status__in=active_statuses).order_by('-created_at').first()
        if dist:
            return {
                "id": dist.id,
                "title": dist.title,
                "status": dist.status,
                "status_display": dist.get_status_display(),
                "created_at": dist.created_at.isoformat() if dist.created_at else None
            }
        return None

    def get_governorate_name(self, obj):
        if obj.governorate:
            return getattr(obj.governorate, 'name_ar', None) or getattr(obj.governorate, 'name', None) or str(obj.governorate)
        gov_names = []
        for ts in self._get_exam_target_scopes(obj):
            if ts.governorate:
                name = getattr(ts.governorate, 'name_ar', None) or str(ts.governorate)
                if name and name not in gov_names:
                    gov_names.append(name)
        if gov_names:
            return "، ".join(gov_names)
        return "جميع المحافظات" if getattr(obj, 'target_scope_level', 'all') == 'all' else None

    def get_directorate_name(self, obj):
        if obj.directorate:
            return getattr(obj.directorate, 'name_ar', None) or getattr(obj.directorate, 'name', None) or str(obj.directorate)
        dir_names = []
        for ts in self._get_exam_target_scopes(obj):
            if ts.directorate:
                name = getattr(ts.directorate, 'name_ar', None) or str(ts.directorate)
                if name and name not in dir_names:
                    dir_names.append(name)
        if dir_names:
            return "، ".join(dir_names)
        return "كافة المديريات" if getattr(obj, 'target_scope_level', 'all') in ['all', 'governorate'] else None

    def get_stage_name(self, obj):
        if obj.class_track and hasattr(obj.class_track, 'level') and obj.class_track.level:
            from academic.choices.school_choices import get_stage_name as _resolve_stage_name
            stage = getattr(obj.class_track.level, 'stage', None)
            if stage is not None:
                return _resolve_stage_name(stage) or str(stage)
        return None

    def get_class_track_name(self, obj):
        if obj.class_track:
            return getattr(obj.class_track, 'full_name', None) or str(obj.class_track)
        return None

    def get_targeted_scopes_summary(self, obj):
        level = getattr(obj, 'target_scope_level', 'all')
        if level == 'all':
            return {
                "level": "all",
                "level_display": "شامل لكافة المدارس والمديريات",
                "is_all": True,
                "targets": []
            }
        targets = []
        for ts in self._get_exam_target_scopes(obj):
            target_name = None
            if ts.scope_level == 'country' and ts.country:
                target_name = getattr(ts.country, 'name_ar', str(ts.country))
            elif ts.scope_level == 'governorate' and ts.governorate:
                target_name = getattr(ts.governorate, 'name_ar', str(ts.governorate))
            elif ts.scope_level == 'directorate' and ts.directorate:
                target_name = getattr(ts.directorate, 'name_ar', str(ts.directorate))
            elif ts.scope_level == 'region' and ts.region:
                target_name = getattr(ts.region, 'name_ar', str(ts.region))
            elif ts.scope_level == 'school' and ts.organization:
                target_name = getattr(ts.organization, 'name_ar', str(ts.organization))
            targets.append({
                "id": ts.id,
                "scope_level": ts.scope_level,
                "scope_level_display": ts.get_scope_level_display(),
                "name": target_name or '—'
            })
        return {
            "level": level,
            "level_display": obj.get_target_scope_level_display(),
            "is_all": False,
            "targets": targets
        }
