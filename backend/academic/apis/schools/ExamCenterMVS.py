from django.db.models import Q
from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS
from academic.models.schools.ExamCenter import ExamCenter
from academic.serializers.schools.ExamCenter import ExamCenterSerializer
from academic.utils.organization_helpers import filter_core_orgs_by_geo


class ExamCenterMVS(AllMVS):
    queryset = ExamCenter.objects.select_related(
        'organization',
        'organization__fk_parent_organization',
        'academic_year',
        'governorate',
        'directorate',
    ).all()
    serializer_class = ExamCenterSerializer
    fields_4_search = ['name_ar', 'code', 'manager_name', 'organization__name_ar', 'governorate__name_ar', 'directorate__name_ar']
    enable_actions = [
        'all', 'select', 'list', 'second_list', 'filter', 'filter_paginate',
        'create', 'update', 'destroy', 'retrieve', 'partial_update', 'sync-import', 'sync-export', 'sync-push', 'sync-pull', 'disactive', 'restore'
    ]
    filterset_fields = {
        'is_active': ['exact'],
        'is_backup': ['exact'],
        'organization': ['exact'],
        'academic_year': ['exact'],
        'governorate': ['exact'],
        'directorate': ['exact'],
        'control_id': ['exact'],
        'code': ['exact', 'icontains'],
    }

    def get_queryset(self):
        qs = super().get_queryset()
        org_id = self.request.query_params.get('organization') or self.request.query_params.get('organization_id')
        dir_id = self.request.query_params.get('directorate') or self.request.query_params.get('directorate_id')
        gov_id = self.request.query_params.get('governorate') or self.request.query_params.get('governorate_id')

        if org_id:
            qs = qs.filter(organization_id=org_id)
        elif dir_id:
            qs = filter_core_orgs_by_geo(qs, dir_ids=[dir_id], field_prefix='organization__') | qs.filter(directorate_id=dir_id)
        elif gov_id:
            qs = filter_core_orgs_by_geo(qs, gov_ids=[gov_id], field_prefix='organization__') | qs.filter(governorate_id=gov_id)

        year_id = self.request.query_params.get('academic_year') or self.request.query_params.get('year')
        if year_id:
            qs = qs.filter(academic_year_id=year_id)

        search = self.request.query_params.get('search')
        if search:
            qs = qs.filter(
                Q(name_ar__icontains=search) |
                Q(code__icontains=search) |
                Q(manager_name__icontains=search) |
                Q(organization__name_ar__icontains=search)
            )
        return qs.order_by('code', 'name_ar', 'id').distinct()
