from OpenSoftCoreV41.utils.helpers.exceptions.response_handler import ResponseHandler
from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS
from academic.choices.school_choices import normalize_stage_value
from academic.models.schools.SchoolSubject import SchoolSubject
from academic.serializers.schools.SchoolSubject import SchoolSubjectSerializer, get_next_subject_order
from django.db.models import Q
from rest_framework.decorators import action


def _parse_bool_param(val):
    if val in (True, 'true', 'True', 1, '1'):
        return True
    if val in (False, 'false', 'False', 0, '0'):
        return False
    return None


class SchoolSubjectMVS(AllMVS):
    queryset = SchoolSubject.objects.all()
    serializer_class = SchoolSubjectSerializer
    select_serializer_fields = ['id', 'name_ar', 'name_en', 'subject_code', 'is_detailed', 'is_ministerial']
    fields_4_search = ['name_ar', 'name_en', 'subject_code']
    enable_actions = [
        'all', 'select', 'list', 'second_list', 'filter', 'filter_paginate',
        'create', 'update', 'destroy', 'retrieve', 'partial_update', 'sync-import', 'sync-export', 'sync-push', 'sync-pull', 'disactive', 'restore'
    ]
    filterset_fields = {
        'is_active': ['exact'],
        'is_ministerial': ['exact'],
        'is_detailed': ['exact'],
        'control_id': ['exact'],
        'subject_code': ['exact', 'icontains'],
        'class_subjects__class_track__level': ['exact'],
        'class_subjects__class_track__track': ['exact'],
        'class_subjects__class_track__level__stage': ['exact'],
    }

    def get_queryset(self):
        qs = super().get_queryset()

        cs_filter = {}
        stage_val = normalize_stage_value(
            self.request.query_params.get('stage')
            or self.request.query_params.get('stage_id')
            or self.request.query_params.get('phase')
        )
        if stage_val is not None:
            cs_filter['class_subjects__class_track__level__stage'] = stage_val

        level_id = self.request.query_params.get('level') or self.request.query_params.get('level_id')
        if level_id:
            cs_filter['class_subjects__class_track__level_id'] = level_id

        track_id = self.request.query_params.get('track') or self.request.query_params.get('track_id')
        if track_id:
            cs_filter['class_subjects__class_track__track_id'] = track_id

        class_track_id = self.request.query_params.get('class_track') or self.request.query_params.get('class_track_id')
        if class_track_id:
            cs_filter['class_subjects__class_track_id'] = class_track_id

        if cs_filter:
            include_inactive = _parse_bool_param(self.request.query_params.get('include_inactive'))
            cs_filter['class_subjects__is_deleted'] = False
            if not include_inactive:
                cs_filter['class_subjects__is_active'] = True
            qs = qs.filter(**cs_filter)

        code_val = self.request.query_params.get('subject_code') or self.request.query_params.get('code')
        if code_val is not None and str(code_val).strip():
            qs = qs.filter(subject_code__iexact=str(code_val).strip())

        control_id = self.request.query_params.get('control_id')
        if control_id and str(control_id).strip().isdigit():
            qs = qs.filter(control_id=int(str(control_id).strip()))

        is_ministerial = _parse_bool_param(self.request.query_params.get('is_ministerial'))
        if is_ministerial is not None:
            qs = qs.filter(is_ministerial=is_ministerial)

        is_detailed = _parse_bool_param(self.request.query_params.get('is_detailed'))
        if is_detailed is not None:
            qs = qs.filter(is_detailed=is_detailed)

        is_active = _parse_bool_param(
            self.request.query_params.get('is_active')
            if 'is_active' in self.request.query_params
            else self.request.query_params.get('active')
        )
        if is_active is not None:
            qs = qs.filter(is_active=is_active)

        search = self.request.query_params.get('search')
        if search:
            qs = qs.filter(
                Q(name_ar__icontains=search)
                | Q(name_en__icontains=search)
                | Q(subject_code__icontains=search)
                | Q(note__icontains=search)
            )

        return qs.order_by('subject_order', 'id').distinct()

    @action(detail=False, methods=['get'], url_path='next-order')
    def next_order(self, request):
        """Return the next available subject_order among active school subjects."""
        return ResponseHandler.success(data={"next_order": get_next_subject_order()})
