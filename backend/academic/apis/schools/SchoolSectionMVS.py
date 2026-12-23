from django.db.models import Q
from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS
from academic.models.schools.SchoolSection import SchoolSection
from academic.serializers.schools.SchoolSection import SchoolSectionSerializer


class SchoolSectionMVS(AllMVS):
    queryset = SchoolSection.objects.select_related('organization').all()
    serializer_class = SchoolSectionSerializer
    fields_4_search = ['name_ar', 'name_en', 'code']
    select_serializer_fields = ['id', 'name_ar', 'code', 'order', 'organization']
    enable_actions = [
        'all', 'select', 'list', 'second_list', 'filter', 'filter_paginate',
        'create', 'update', 'destroy', 'retrieve', 'partial_update',
        'sync-import', 'sync-export', 'sync-push', 'sync-pull',
    ]
    filterset_fields = {
        'organization': ['exact'],
        'is_active': ['exact'],
        'control_id': ['exact'],
    }

    def get_queryset(self):
        qs = super().get_queryset()
        search = self.request.query_params.get('search')
        if search:
            qs = qs.filter(
                Q(name_ar__icontains=search) | Q(name_en__icontains=search) | Q(code__icontains=search)
            )
        return qs.order_by('order', 'organization_id', 'name_ar', 'id')
