from django.db.models import Q
from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS
from academic.models.schools.StudentSpecialCaseRecord import StudentSpecialCaseRecord
from academic.serializers.schools.StudentSpecialCaseRecord import StudentSpecialCaseRecordSerializer


class StudentSpecialCaseRecordMVS(AllMVS):
    queryset = StudentSpecialCaseRecord.objects.select_related(
        'enrollment', 'student', 'academic_year', 'class_subject', 'class_subject__school_subject', 'case_type',
    ).all()
    serializer_class = StudentSpecialCaseRecordSerializer
    enable_actions = [
        'all', 'select', 'list', 'second_list', 'filter', 'filter_paginate',
        'create', 'update', 'destroy', 'retrieve', 'partial_update', 'sync-import', 'sync-export', 'sync-push', 'sync-pull',
    ]
    filterset_fields = {
        'enrollment': ['exact'],
        'student': ['exact'],
        'academic_year': ['exact'],
        'class_subject': ['exact'],
        'case_type': ['exact'],
        'control_id': ['exact'],
    }

    def get_queryset(self):
        qs = super().get_queryset()
        search = self.request.query_params.get('search')
        if search:
            qs = qs.filter(
                Q(student__name_ar__icontains=search) |
                Q(case_type__name__icontains=search) |
                Q(notes__icontains=search)
            )
        return qs.order_by('-case_date', '-id')
