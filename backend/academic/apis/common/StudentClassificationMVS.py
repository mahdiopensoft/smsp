from django.db.models import Q
from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS
from academic.models.common.StudentClassification import StudentClassification
from academic.serializers.common.StudentClassification import StudentClassificationSerializer


class StudentClassificationMVS(AllMVS):
    queryset = StudentClassification.objects.all()
    serializer_class = StudentClassificationSerializer
    select_serializer_fields = ['id', 'name', 'color']
    enable_actions = [
        'all', 'select', 'list', 'second_list', 'filter', 'filter_paginate',
        'create', 'update', 'destroy', 'retrieve', 'partial_update', 'sync-import', 'sync-export', 'sync-push', 'sync-pull',
    ]
    filterset_fields = {
        'is_active': ['exact'],
        'control_id': ['exact'],
    }

    def get_queryset(self):
        qs = super().get_queryset()
        search = self.request.query_params.get('search')
        if search:
            qs = qs.filter(Q(name__icontains=search) | Q(description__icontains=search))
        return qs.order_by('id')
