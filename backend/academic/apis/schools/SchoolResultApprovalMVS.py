from django.db.models import Q
from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS
from academic.models.schools.SchoolResultApproval import SchoolResultApproval
from academic.serializers.schools.SchoolResultApproval import SchoolResultApprovalSerializer


class SchoolResultApprovalMVS(AllMVS):
    queryset = SchoolResultApproval.objects.select_related('organization', 'academic_year').all()
    serializer_class = SchoolResultApprovalSerializer
    enable_actions = [
        'all', 'select', 'list', 'second_list', 'filter', 'filter_paginate',
        'create', 'update', 'destroy', 'retrieve', 'partial_update', 'sync-import', 'sync-export', 'sync-push', 'sync-pull',
    ]
    filterset_fields = {
        'organization': ['exact'],
        'academic_year': ['exact'],
        'school_status': ['exact'],
        'directorate_status': ['exact'],
        'governorate_status': ['exact'],
        'ministry_status': ['exact'],
        'is_final_approved': ['exact'],
        'control_id': ['exact'],
    }

    def get_queryset(self):
        qs = super().get_queryset()
        search = self.request.query_params.get('search')
        if search:
            qs = qs.filter(
                Q(organization__name_ar__icontains=search) |
                Q(rejection_reason__icontains=search)
            )
        return qs.order_by('-academic_year_id', 'organization_id')
