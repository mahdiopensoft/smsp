from django.db.models import Q
from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS
from academic.models.schools.SchoolCenterDistribution import SchoolCenterDistribution
from academic.serializers.schools.SchoolCenterDistribution import SchoolCenterDistributionSerializer


class SchoolCenterDistributionMVS(AllMVS):
    queryset = SchoolCenterDistribution.objects.select_related('academic_year', 'exam_center', 'organization').all()
    serializer_class = SchoolCenterDistributionSerializer
    enable_actions = [
        'all', 'select', 'list', 'second_list', 'filter', 'filter_paginate',
        'create', 'update', 'destroy', 'retrieve', 'partial_update', 'sync-import', 'sync-export', 'sync-push', 'sync-pull',
    ]
    filterset_fields = {
        'academic_year': ['exact'],
        'exam_center': ['exact'],
        'organization': ['exact'],
        'control_id': ['exact'],
    }

    def get_queryset(self):
        qs = super().get_queryset()
        year_id = self.request.query_params.get('academic_year') or self.request.query_params.get('year')
        if year_id:
            qs = qs.filter(academic_year_id=year_id)
        center_id = self.request.query_params.get('exam_center') or self.request.query_params.get('exam_center_id')
        if center_id:
            qs = qs.filter(exam_center_id=center_id)
        org_id = self.request.query_params.get('organization') or self.request.query_params.get('organization_id')
        if org_id:
            qs = qs.filter(organization_id=org_id)
        search = self.request.query_params.get('search')
        if search:
            qs = qs.filter(
                Q(exam_center__name_ar__icontains=search) |
                Q(exam_center__code__icontains=search) |
                Q(organization__name_ar__icontains=search)
            )
        return qs.order_by('-academic_year', 'exam_center', 'organization', 'id')
