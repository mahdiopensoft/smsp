from django.db.models import Q
from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS
from academic.models.schools.StudentEnrollment import StudentEnrollment
from academic.serializers.schools.StudentEnrollment import StudentEnrollmentSerializer


class StudentEnrollmentMVS(AllMVS):
    queryset = StudentEnrollment.objects.select_related(
        'student',
        'organization',
        'class_track',
        'class_track__level',
        'class_track__track',
        'section',
        'academic_year',
    ).all()
    serializer_class = StudentEnrollmentSerializer
    enable_actions = [
        'all', 'select', 'list', 'second_list', 'filter', 'filter_paginate',
        'create', 'update', 'destroy', 'retrieve', 'partial_update', 'sync-import', 'sync-export', 'sync-push', 'sync-pull',
    ]
    filterset_fields = {
        'student': ['exact'],
        'organization': ['exact'],
        'class_track': ['exact'],
        'section': ['exact'],
        'academic_year': ['exact'],
        'status': ['exact'],
        'study_mode': ['exact'],
        'eligibility_status': ['exact'],
        'progress_status': ['exact'],
        'control_id': ['exact'],
    }

    def get_queryset(self):
        qs = super().get_queryset()
        student_id = self.request.query_params.get('student') or self.request.query_params.get('student_id')
        if student_id:
            qs = qs.filter(student_id=student_id)
        org_id = self.request.query_params.get('organization') or self.request.query_params.get('organization_id')
        if org_id:
            qs = qs.filter(organization_id=org_id)
        year_id = self.request.query_params.get('academic_year') or self.request.query_params.get('year')
        if year_id:
            qs = qs.filter(academic_year_id=year_id)
        class_track_id = self.request.query_params.get('class_track') or self.request.query_params.get('class_track_id')
        if class_track_id:
            qs = qs.filter(class_track_id=class_track_id)
        search = self.request.query_params.get('search')
        if search:
            qs = qs.filter(
                Q(student__name_ar__icontains=search) |
                Q(student__academic_number__icontains=search) |
                Q(organization__name_ar__icontains=search)
            )
        return qs.order_by('-academic_year', 'student', 'id')
