from django.db.models import Q
from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS
from rest_framework.response import Response

from submissions.models.StudentGradeAdjustmentLog import StudentGradeAdjustmentLog
from submissions.serializers.StudentExamGrade import StudentGradeAdjustmentLogSerializer
from utils.report_filters import apply_safe_sort, parse_int_param

_ADJ_SORT_MAP = {
    'decree_reference': 'decree_reference',
    'seat_number': 'student_grade__seat_number',
    'created_at': 'created_at',
}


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

    def _apply_filters(self, qs):
        params = self.request.query_params
        exam_id, ok = parse_int_param(params.get('exam') or params.get('exam_id'))
        if not ok:
            return qs.none()
        if exam_id is not None:
            qs = qs.filter(student_grade__exam_id=exam_id)
        adj_type = (params.get('adjustment_type') or '').strip()
        if adj_type and adj_type not in ('all', 'null'):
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

    def get_queryset(self):
        return self._apply_filters(super().get_queryset())

    def list(self, request, *args, **kwargs):
        # Bypass Core AllMVS.get_queryset() so sort_by=seat_number maps cleanly
        qs = apply_safe_sort(self._apply_filters(self.queryset.all()), request, _ADJ_SORT_MAP, tie_breaker='-id')
        page = self.paginate_queryset(qs)
        if page is not None:
            return self.get_paginated_response(self.get_serializer(page, many=True).data)
        return Response(self.get_serializer(qs, many=True).data)
