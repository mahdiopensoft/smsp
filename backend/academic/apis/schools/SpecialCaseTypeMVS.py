from django.db.models import Q
from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS
from academic.models.schools.SpecialCaseType import SpecialCaseType
from academic.serializers.schools.SpecialCaseType import SpecialCaseTypeSerializer


class SpecialCaseTypeMVS(AllMVS):
    queryset = SpecialCaseType.objects.all()
    serializer_class = SpecialCaseTypeSerializer
    select_serializer_fields = ['id', 'name', 'order']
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
            qs = qs.filter(Q(name__icontains=search))
        return qs.order_by('order', 'id')
