from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS
from academic.choices.school_choices import (
    normalize_class_type_value,
    normalize_stage_value,
    search_matching_class_type_values,
    search_matching_stage_values,
)
from academic.models.schools.SchoolLevel import SchoolLevel
from academic.serializers.schools.SchoolLevel import SchoolLevelSerializer
from django.db.models import Q


def _parse_bool_param(val):
    if val in (True, 'true', 'True', 1, '1'):
        return True
    if val in (False, 'false', 'False', 0, '0'):
        return False
    return None


class SchoolLevelMVS(AllMVS):
    queryset = SchoolLevel.objects.all().distinct()
    serializer_class = SchoolLevelSerializer
    select_serializer_fields = ['id', 'name_ar', 'code']
    fields_4_search = ['name_ar', 'name_en', 'code', 'stage', 'level_type']
    enable_actions = [
        'all', 'select', 'list', 'second_list', 'filter', 'filter_paginate',
        'create', 'update', 'destroy', 'retrieve', 'partial_update', 'sync-import', 'sync-export', 'sync-push', 'sync-pull', 'disactive', 'restore'
    ]
    filterset_fields = {
        'is_active': ['exact'],
        'stage': ['exact'],
        'order': ['exact'],
        'code': ['exact'],
        'ministerial': ['exact'],
        'level_type': ['exact'],
        'control_id': ['exact'],
        'class_tracks__track': ['exact'],
    }

    def get_queryset(self):
        qs = super().get_queryset()

        # Stage / phase filter
        stage_val = normalize_stage_value(
            self.request.query_params.get('stage')
            or self.request.query_params.get('stage_id')
            or self.request.query_params.get('phase')
        )
        if stage_val is not None:
            qs = qs.filter(stage=stage_val)

        # Level type filter (level_type / type)
        level_type_val = normalize_class_type_value(
            self.request.query_params.get('level_type') or self.request.query_params.get('type')
        )
        if level_type_val is not None:
            qs = qs.filter(level_type=level_type_val)

        # Code filter
        code_param = self.request.query_params.get('code')
        if code_param is not None and str(code_param).strip():
            qs = qs.filter(code__iexact=str(code_param).strip())

        # Ministerial filter
        ministerial_val = _parse_bool_param(self.request.query_params.get('ministerial'))
        if ministerial_val is not None:
            qs = qs.filter(ministerial=ministerial_val)

        # Order / class_order filter
        order_param = self.request.query_params.get('order') or self.request.query_params.get('class_order')
        if order_param is not None and str(order_param).strip().isdigit():
            qs = qs.filter(order=int(str(order_param).strip()))

        # Track filter
        track_id = self.request.query_params.get('track') or self.request.query_params.get('track_id')
        if track_id:
            qs = qs.filter(class_tracks__track_id=track_id)

        # Active filter
        is_active_val = _parse_bool_param(self.request.query_params.get('is_active'))
        if is_active_val is not None:
            qs = qs.filter(is_active=is_active_val)

        # Search Query
        search = self.request.query_params.get('search')
        if search:
            matched_stages = search_matching_stage_values(search)
            matched_types = search_matching_class_type_values(search)
            q_search = (
                Q(name_ar__icontains=search)
                | Q(name_en__icontains=search)
                | Q(code__icontains=search)
                | Q(note__icontains=search)
            )
            if matched_stages:
                q_search |= Q(stage__in=matched_stages)
            if matched_types:
                q_search |= Q(level_type__in=matched_types)
            qs = qs.filter(q_search)

        return qs.order_by('order', 'id').distinct()

LevelMVS = SchoolLevelMVS
