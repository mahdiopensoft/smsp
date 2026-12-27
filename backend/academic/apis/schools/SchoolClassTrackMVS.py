from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS
from academic.choices.school_choices import normalize_stage_value, search_matching_stage_values
from academic.models.schools.SchoolClassTrack import SchoolClassTrack
from academic.serializers.schools.SchoolClassTrack import SchoolClassTrackSerializer
from django.db.models import Q


def _parse_bool_param(val):
    if val in (True, 'true', 'True', 1, '1'):
        return True
    if val in (False, 'false', 'False', 0, '0'):
        return False
    return None


class SchoolClassTrackMVS(AllMVS):
    queryset = SchoolClassTrack.objects.select_related('level', 'track').all()
    serializer_class = SchoolClassTrackSerializer
    select_serializer_fields = ['id', 'full_name', 'name_ar']
    fields_4_search = ['level__name_ar', 'level__code', 'track__name_ar', 'track__code', 'level__stage']
    enable_actions = [
        'all', 'select', 'list', 'second_list', 'filter', 'filter_paginate',
        'create', 'update', 'destroy', 'retrieve', 'partial_update', 'sync-import', 'sync-export', 'sync-push', 'sync-pull', 'disactive', 'restore'
    ]
    filterset_fields = {
        'is_active': ['exact'],
        'is_default': ['exact'],
        'level': ['exact'],
        'track': ['exact'],
        'control_id': ['exact'],
        'level__stage': ['exact'],
        'level__ministerial': ['exact'],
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
            qs = qs.filter(level__stage=stage_val)

        # Level filter (level / level_id / fk_class)
        level_id = (
            self.request.query_params.get('level')
            or self.request.query_params.get('level_id')
            or self.request.query_params.get('fk_class')
        )
        if level_id and str(level_id).strip().isdigit():
            qs = qs.filter(level_id=int(str(level_id).strip()))

        # Ministerial level filter
        ministerial_val = _parse_bool_param(
            self.request.query_params.get('level__ministerial') or self.request.query_params.get('ministerial')
        )
        if ministerial_val is not None:
            qs = qs.filter(level__ministerial=ministerial_val)

        # Track filter (track / track_id / fk_track)
        track_id = (
            self.request.query_params.get('track')
            or self.request.query_params.get('track_id')
            or self.request.query_params.get('fk_track')
        )
        if track_id and str(track_id).strip().isdigit():
            qs = qs.filter(track_id=int(str(track_id).strip()))

        # Control ID filter
        control_id = self.request.query_params.get('control_id')
        if control_id and str(control_id).strip().isdigit():
            qs = qs.filter(control_id=int(str(control_id).strip()))

        # Default track filter
        is_default_val = _parse_bool_param(self.request.query_params.get('is_default'))
        if is_default_val is not None:
            qs = qs.filter(is_default=is_default_val)

        # Active filter
        is_active_val = _parse_bool_param(self.request.query_params.get('is_active'))
        if is_active_val is not None:
            qs = qs.filter(is_active=is_active_val)

        # Search Query
        search = self.request.query_params.get('search')
        if search:
            matched_stages = search_matching_stage_values(search)
            q_search = (
                Q(level__name_ar__icontains=search)
                | Q(level__code__icontains=search)
                | Q(track__name_ar__icontains=search)
                | Q(track__code__icontains=search)
                | Q(note__icontains=search)
            )
            if matched_stages:
                q_search |= Q(level__stage__in=matched_stages)
            qs = qs.filter(q_search)

        return qs.order_by('level__order', 'id')

ClassTrackMVS = SchoolClassTrackMVS
