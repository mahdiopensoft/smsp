from django.db.models import Q
from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS
from academic.models.schools.StudentSeatAssignment import StudentSeatAssignment
from academic.serializers.schools.StudentSeatAssignment import StudentSeatAssignmentSerializer


class StudentSeatAssignmentMVS(AllMVS):
    queryset = StudentSeatAssignment.objects.select_related(
        'enrollment',
        'enrollment__organization',
        'enrollment__class_track',
        'student',
        'academic_year',
        'exam_center',
        'committee',
    ).all()
    serializer_class = StudentSeatAssignmentSerializer
    enable_actions = [
        'all', 'select', 'list', 'second_list', 'filter', 'filter_paginate',
        'create', 'update', 'destroy', 'retrieve', 'partial_update', 'sync-import', 'sync-export', 'sync-push', 'sync-pull', 'disactive', 'restore'
    ]
    filterset_fields = {
        'enrollment': ['exact'],
        'student': ['exact'],
        'academic_year': ['exact'],
        'exam_center': ['exact'],
        'committee': ['exact'],
        'exam_round': ['exact'],
        'is_retake': ['exact'],
        'is_approved': ['exact'],
        'is_withheld': ['exact'],
        'control_id': ['exact'],
        'seat_number': ['exact', 'icontains'],
    }

    def get_queryset(self):
        qs = super().get_queryset()
        center_id = self.request.query_params.get('exam_center') or self.request.query_params.get('exam_center_id')
        if center_id:
            qs = qs.filter(exam_center_id=center_id)
        committee_id = self.request.query_params.get('committee') or self.request.query_params.get('committee_id')
        if committee_id:
            qs = qs.filter(committee_id=committee_id)
        year_id = self.request.query_params.get('academic_year') or self.request.query_params.get('year')
        if year_id:
            qs = qs.filter(academic_year_id=year_id)
        student_id = self.request.query_params.get('student') or self.request.query_params.get('student_id')
        if student_id:
            qs = qs.filter(student_id=student_id)
        search = self.request.query_params.get('search')
        if search:
            qs = qs.filter(
                Q(seat_number__icontains=search) |
                Q(secret_number__icontains=search) |
                Q(student__name_ar__icontains=search) |
                Q(student__academic_number__icontains=search) |
                Q(exam_center__name_ar__icontains=search)
            )
        return qs.order_by('-academic_year', 'exam_round', 'seat_number', 'id')
