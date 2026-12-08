from django.db.models import Q
from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS
from academic.models.schools.StudentInfractionRecord import StudentInfractionRecord
from academic.serializers.schools.StudentInfractionRecord import StudentInfractionRecordSerializer


class StudentInfractionRecordMVS(AllMVS):
    queryset = StudentInfractionRecord.objects.select_related(
        'enrollment', 'student', 'academic_year', 'student_subject', 'class_subject', 'class_subject__school_subject',
    ).all()
    serializer_class = StudentInfractionRecordSerializer
    enable_actions = [
        'all', 'select', 'list', 'second_list', 'filter', 'filter_paginate',
        'create', 'update', 'destroy', 'retrieve', 'partial_update', 'sync-import', 'sync-export', 'sync-push', 'sync-pull',
    ]
    filterset_fields = {
        'enrollment': ['exact'],
        'student': ['exact'],
        'academic_year': ['exact'],
        'class_subject': ['exact'],
        'infraction_type': ['exact'],
        'sanction_type': ['exact'],
        'status': ['exact'],
        'is_enforced': ['exact'],
        'control_id': ['exact'],
    }

    def get_queryset(self):
        qs = super().get_queryset()
        search = self.request.query_params.get('search')
        if search:
            qs = qs.filter(
                Q(student__name_ar__icontains=search) |
                Q(decision_number__icontains=search) |
                Q(description__icontains=search)
            )
        return qs.order_by('-id')
