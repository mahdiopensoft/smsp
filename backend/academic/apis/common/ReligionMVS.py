from django.db.models import Q
from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS
from academic.models.common.Religion import Religion
from academic.serializers.common.Religion import ReligionSerializer


class ReligionMVS(AllMVS):
    queryset = Religion.objects.all()
    serializer_class = ReligionSerializer
    select_serializer_fields = ['id', 'name_ar', 'code']
    enable_actions = [
        'all', 'select', 'list', 'second_list', 'filter', 'filter_paginate',
        'create', 'update', 'destroy', 'retrieve', 'partial_update', 'sync-import', 'sync-export', 'sync-push', 'sync-pull',
    ]
    filterset_fields = {
        'is_active': ['exact'],
        'code': ['exact', 'icontains'],
        'ex_id': ['exact'],
        'control_id': ['exact'],
    }

    def get_queryset(self):
        qs = super().get_queryset()
        search = self.request.query_params.get('search')
        if search:
            qs = qs.filter(
                Q(name_ar__icontains=search) |
                Q(name_en__icontains=search) |
                Q(code__icontains=search)
            )
        return qs.order_by('id')
