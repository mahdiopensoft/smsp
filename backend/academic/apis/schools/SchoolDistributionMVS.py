from django.db.models import Q
from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS
from academic.models.schools.SchoolDistribution import SchoolDistribution
from academic.serializers.schools.SchoolDistribution import SchoolDistributionSerializer


class SchoolDistributionMVS(AllMVS):
    queryset = SchoolDistribution.objects.select_related('academic_year', 'exam_center', 'organization').all()
    serializer_class = SchoolDistributionSerializer
    select_serializer_fields = ['id', 'academic_year', 'exam_center', 'organization', 'students_count']
    enable_actions = [
        'all', 'select', 'list', 'second_list', 'filter', 'filter_paginate',
        'create', 'update', 'destroy', 'retrieve', 'partial_update',
        'sync-import', 'sync-export', 'sync-push', 'sync-pull',
    ]
    filterset_fields = {
        'academic_year': ['exact'],
        'exam_center': ['exact'],
        'organization': ['exact'],
        'control_id': ['exact'],
    }

    def get_queryset(self):
        qs = super().get_queryset()
        search = self.request.query_params.get('search')
        if search:
            qs = qs.filter(
                Q(organization__name_ar__icontains=search) | Q(exam_center__name_ar__icontains=search)
            )
        return qs.order_by('-academic_year_id', 'exam_center_id', 'id')
