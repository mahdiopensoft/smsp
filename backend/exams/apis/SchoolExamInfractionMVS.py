from django.db.models import Q
from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS
from exams.models.SchoolExamInfraction import SchoolExamInfraction
from exams.serializers.SchoolExamInfraction import SchoolExamInfractionSerializer


class SchoolExamInfractionMVS(AllMVS):
    queryset = SchoolExamInfraction.objects.select_related(
        'student_subject_enrollment', 'student', 'academic_year',
    ).all()
    serializer_class = SchoolExamInfractionSerializer
    enable_actions = [
        'all', 'select', 'list', 'second_list', 'filter', 'filter_paginate',
        'create', 'update', 'destroy', 'retrieve', 'partial_update',
        'sync-import', 'sync-export', 'sync-push', 'sync-pull',
    ]
    filterset_fields = {
        'student_subject_enrollment': ['exact'],
        'student': ['exact'],
        'academic_year': ['exact'],
        'type': ['exact'],
        'status': ['exact'],
        'sanction_type': ['exact'],
        'is_enforced': ['exact'],
        'control_id': ['exact'],
    }

    def get_queryset(self):
        qs = super().get_queryset()
        search = self.request.query_params.get('search')
        if search:
            qs = qs.filter(
                Q(student__name_ar__icontains=search)
                | Q(decision_number__icontains=search)
                | Q(description__icontains=search)
            )
        return qs.order_by('-decision_date', '-id')
