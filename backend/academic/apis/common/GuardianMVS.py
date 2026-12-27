from django.db.models import Q
from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS
from academic.models.common.Guardian import Guardian
from academic.serializers.common.Guardian import GuardianSerializer


class GuardianMVS(AllMVS):
    queryset = Guardian.objects.all()
    serializer_class = GuardianSerializer
    select_serializer_fields = ['id', 'name', 'phone_number', 'identity_number']
    enable_actions = [
        'all', 'select', 'list', 'second_list', 'filter', 'filter_paginate',
        'create', 'update', 'destroy', 'retrieve', 'partial_update', 'sync-import', 'sync-export', 'sync-push', 'sync-pull', 'disactive', 'restore'
    ]
    filterset_fields = {
        'identity_type': ['exact'],
        'identity_number': ['exact', 'icontains'],
        'phone_number': ['exact', 'icontains'],
        'ex_id': ['exact'],
        'control_id': ['exact'],
    }

    def get_queryset(self):
        qs = super().get_queryset()
        search = self.request.query_params.get('search')
        if search:
            qs = qs.filter(
                Q(name__icontains=search) |
                Q(identity_number__icontains=search) |
                Q(phone_number__icontains=search) |
                Q(home_number__icontains=search)
            )
        return qs.order_by('id')
