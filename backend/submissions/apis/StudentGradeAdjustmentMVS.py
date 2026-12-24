from django.db.models import Q
from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS

from submissions.models.StudentGradeAdjustmentLog import StudentGradeAdjustmentLog
from submissions.serializers.StudentExamGrade import StudentGradeAdjustmentLogSerializer


class StudentGradeAdjustmentMVS(AllMVS):
    """Read-only immutable audit log of all student grade grievances and adjustments."""

    queryset = StudentGradeAdjustmentLog.objects.select_related(
        'student_grade__student', 'student_grade__exam', 'changed_by', 'approved_by',
    ).filter(is_deleted=False).order_by('-created_at', '-id')
    serializer_class = StudentGradeAdjustmentLogSerializer
    enable_actions = ['all', 'select', 'list', 'second_list', 'retrieve', 'filter', 'filter_paginate']
    filterset_fields = {
        'student_grade': ['exact'],
        'adjustment_type': ['exact'],
        'needs_redispatch': ['exact'],
    }

    def get_queryset(self):
        qs = super().get_queryset()
        params = self.request.query_params
        exam_id = params.get('exam') or params.get('exam_id')
        if exam_id and str(exam_id).isdigit():
            qs = qs.filter(student_grade__exam_id=int(exam_id))
        adj_type = params.get('adjustment_type')
        if adj_type and adj_type != 'all':
            qs = qs.filter(adjustment_type=adj_type)
        needs_re = params.get('needs_redispatch')
        if needs_re in ('true', 'false', '1', '0'):
            qs = qs.filter(needs_redispatch=needs_re in ('true', '1'))
        search = (params.get('search') or params.get('txt_search') or '').strip()
        if search:
            qs = qs.filter(
                Q(decree_reference__icontains=search)
                | Q(reason__icontains=search)
                | Q(student_grade__seat_number__icontains=search)
                | Q(student_grade__student__name_ar__icontains=search)
                | Q(student_grade__exam__title__icontains=search)
            )
        return qs
