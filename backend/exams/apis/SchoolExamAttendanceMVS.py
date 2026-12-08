from django.db.models import Q
from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS
from exams.models.SchoolExamAttendance import SchoolExamAttendance
from exams.serializers.SchoolExamAttendance import SchoolExamAttendanceSerializer


class SchoolExamAttendanceMVS(AllMVS):
    queryset = SchoolExamAttendance.objects.select_related(
        'seat_assignment', 'exam_schedule', 'student', 'academic_year',
    ).all()
    serializer_class = SchoolExamAttendanceSerializer
    enable_actions = [
        'all', 'select', 'list', 'second_list', 'filter', 'filter_paginate',
        'create', 'update', 'destroy', 'retrieve', 'partial_update', 'sync-import', 'sync-export', 'sync-push', 'sync-pull',
    ]
    filterset_fields = {
        'seat_assignment': ['exact'],
        'exam_schedule': ['exact'],
        'student': ['exact'],
        'academic_year': ['exact'],
        'is_attendance': ['exact'],
        'control_id': ['exact'],
    }

    def get_queryset(self):
        qs = super().get_queryset()
        search = self.request.query_params.get('search')
        if search:
            qs = qs.filter(
                Q(student__name_ar__icontains=search) |
                Q(seat_assignment__seat_number__icontains=search) |
                Q(exam_schedule__name__icontains=search)
            )
        return qs.order_by('exam_schedule_id', 'seat_assignment_id', 'id')
