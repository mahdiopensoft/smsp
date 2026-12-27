from django.db.models import Q
from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS
from academic.models.schools.StudentSubjectEnrollment import StudentSubjectEnrollment
from academic.serializers.schools.StudentSubjectEnrollment import StudentSubjectEnrollmentSerializer


class StudentSubjectEnrollmentMVS(AllMVS):
    queryset = StudentSubjectEnrollment.objects.select_related(
        'enrollment', 'student', 'class_subject', 'class_subject__school_subject', 'academic_year',
    ).all()
    serializer_class = StudentSubjectEnrollmentSerializer
    enable_actions = [
        'all', 'select', 'list', 'second_list', 'filter', 'filter_paginate',
        'create', 'update', 'destroy', 'retrieve', 'partial_update', 'sync-import', 'sync-export', 'sync-push', 'sync-pull', 'disactive', 'restore'
    ]
    filterset_fields = {
        'enrollment': ['exact'],
        'student': ['exact'],
        'class_subject': ['exact'],
        'academic_year': ['exact'],
        'status': ['exact'],
        'is_retake': ['exact'],
        'is_pass': ['exact'],
        'control_id': ['exact'],
    }

    def get_queryset(self):
        qs = super().get_queryset()
        search = self.request.query_params.get('search')
        if search:
            qs = qs.filter(
                Q(student__name_ar__icontains=search) |
                Q(student__academic_number__icontains=search) |
                Q(class_subject__school_subject__name_ar__icontains=search)
            )
        return qs.order_by('enrollment_id', 'class_subject_id', 'is_retake', 'id')
