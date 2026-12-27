from django.db.models import Count, Q, Sum
from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS

from academic.models.schools.SchoolMarksSystem import SchoolMarksSystem
from academic.serializers.schools.SchoolMarksSystem import SchoolMarksSystemSerializer


class SchoolMarksSystemMVS(AllMVS):
    queryset = SchoolMarksSystem.objects.all()
    serializer_class = SchoolMarksSystemSerializer
    select_serializer_fields = [
        'id', 'name', 'name_ar', 'display_name', 'max_grade', 'min_grade',
        'num_number', 'requires_double_entry', 'is_active',
    ]
    fields_4_search = ['name']
    enable_actions = [
        'all', 'select', 'list', 'second_list', 'filter', 'filter_paginate',
        'create', 'update', 'destroy', 'retrieve', 'partial_update',
        'sync-import', 'sync-export', 'sync-push', 'sync-pull', 'disactive', 'restore'
    ]
    filterset_fields = {
        'is_active': ['exact'],
        'requires_double_entry': ['exact'],
        'max_grade': ['exact'],
        'min_grade': ['exact'],
    }

    def get_queryset(self):
        qs = super().get_queryset().annotate(
            _plans_count=Count('plans', filter=Q(plans__is_deleted=False), distinct=True),
            _plans_grade_sum=Sum('plans__grade', filter=Q(plans__is_deleted=False)),
        )
        is_active = self.request.query_params.get('is_active')
        if is_active in (True, 'true', 'True', 1, '1'):
            qs = qs.filter(is_active=True)
        elif is_active in (False, 'false', 'False', 0, '0'):
            qs = qs.filter(is_active=False)

        search = self.request.query_params.get('search')
        if search:
            qs = qs.filter(Q(name__icontains=search))
        return qs.order_by('name', 'id')
