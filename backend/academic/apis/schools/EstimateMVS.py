from django.db.models import Q
from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS
from academic.models.schools.Estimate import Estimate
from academic.serializers.schools.Estimate import EstimateSerializer


class EstimateMVS(AllMVS):
    queryset = Estimate.objects.all()
    serializer_class = EstimateSerializer
    select_serializer_fields = ['id', 'name_ar', 'degree_min', 'degree_max']
    enable_actions = [
        'all', 'select', 'list', 'second_list', 'filter', 'filter_paginate',
        'create', 'update', 'destroy', 'retrieve', 'partial_update',
        'sync-import', 'sync-export', 'sync-push', 'sync-pull',
    ]
    filterset_fields = {
        'is_active': ['exact'],
        'control_id': ['exact'],
    }

    def get_queryset(self):
        qs = super().get_queryset()
        search = self.request.query_params.get('search')
        if search:
            qs = qs.filter(Q(name_ar__icontains=search) | Q(name_en__icontains=search))
        return qs.order_by('-degree_max', 'id')
