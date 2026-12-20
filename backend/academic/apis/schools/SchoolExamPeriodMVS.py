from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS
from academic.models.schools.SchoolExamPeriod import SchoolExamPeriod
from academic.serializers.schools.SchoolExamPeriod import SchoolExamPeriodSerializer
from django.db.models import Q

class SchoolExamPeriodMVS(AllMVS):
    queryset = SchoolExamPeriod.objects.select_related('academic_year').all()
    serializer_class = SchoolExamPeriodSerializer
    select_serializer_fields = ['id', 'name_ar', 'code']
    fields_4_search = ['name_ar', 'name_en', 'code']
    enable_actions = [
        'all', 'select', 'list', 'second_list', 'filter', 'filter_paginate',
        'create', 'update', 'destroy', 'retrieve', 'partial_update', 'sync-import', 'sync-export', 'sync-push', 'sync-pull',
    ]
    filterset_fields = {
        'is_active': ['exact'],
        'order': ['exact'],
        'academic_year': ['exact'],
        'code': ['exact', 'icontains'],
        'control_id': ['exact'],
    }

    def get_queryset(self):
        qs = super().get_queryset()

        academic_year = self.request.query_params.get('academic_year') or self.request.query_params.get('fk_year')
        if academic_year:
            qs = qs.filter(Q(academic_year_id=academic_year) | Q(academic_year__isnull=True))

        is_active = self.request.query_params.get('is_active')
        if is_active is not None and is_active != '':
            if is_active in [True, 'true', 'True', 1, '1']:
                qs = qs.filter(is_active=True)
            elif is_active in [False, 'false', 'False', 0, '0']:
                qs = qs.filter(is_active=False)

        search = self.request.query_params.get('search')
        if search:
            qs = qs.filter(
                Q(name_ar__icontains=search) |
                Q(name_en__icontains=search) |
                Q(code__icontains=search)
            )

        return qs.order_by('order', 'id')
