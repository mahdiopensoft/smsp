from django.db.models import Q
from django.http import HttpResponse
from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS
from rest_framework import status
from rest_framework.decorators import action
from rest_framework.response import Response

from submissions.models.GradeDispatchBatch import GradeDispatchBatch
from submissions.models.StudentExamGrade import StudentExamGrade
from submissions.serializers.StudentExamGrade import GradeDispatchBatchSerializer
from submissions.services.grade_adjustment_service import export_grades_to_csv_bytes
from submissions.services.grade_posting_service import GradeLedgerError, rollback_dispatch_batch
from utils.report_filters import apply_safe_sort, parse_int_param

_SORT_MAP = {
    'receipt_code': 'receipt_code',
    'exam_title': 'exam__title',
    'status': 'status',
    'students_count': 'students_count',
    'dispatched_at': 'dispatched_at',
}


class GradeDispatchBatchMVS(AllMVS):
    """Persisted Control dispatch batches with official receipt codes, CSV export, and audited rollback."""

    queryset = GradeDispatchBatch.objects.select_related(
        'exam', 'distribution_plan__fk_type_of_grade', 'dispatched_by', 'rolled_back_by',
    ).filter(is_deleted=False).order_by('-dispatched_at', '-id')
    serializer_class = GradeDispatchBatchSerializer
    enable_actions = ['all', 'select', 'list', 'second_list', 'retrieve', 'filter', 'filter_paginate']
    filterset_fields = {'exam': ['exact'], 'status': ['exact']}

    def _apply_filters(self, qs):
        params = self.request.query_params
        exam_id, ok = parse_int_param(params.get('exam') or params.get('exam_id'))
        if not ok:
            return qs.none()
        if exam_id is not None:
            qs = qs.filter(exam_id=exam_id)
        st = (params.get('status') or '').strip()
        if st and st not in ('all', 'null'):
            qs = qs.filter(status=st)
        search = (params.get('search') or params.get('txt_search') or '').strip()
        if search:
            qs = qs.filter(Q(receipt_code__icontains=search) | Q(exam__title__icontains=search))
        return qs

    def get_queryset(self):
        return self._apply_filters(super().get_queryset())

    def list(self, request, *args, **kwargs):
        # Bypass Core AllMVS.get_queryset() so sort_by=exam_title maps cleanly to exam__title
        qs = apply_safe_sort(self._apply_filters(self.queryset.all()), request, _SORT_MAP, tie_breaker='-id')
        page = self.paginate_queryset(qs)
        if page is not None:
            return self.get_paginated_response(self.get_serializer(page, many=True).data)
        return Response(self.get_serializer(qs, many=True).data)

    @action(detail=True, methods=['post'], url_path='rollback')
    def rollback(self, request, pk=None):
        batch = self.get_object()
        try:
            result = rollback_dispatch_batch(batch, reason=request.data.get('reason', ''), user=request.user)
            batch.refresh_from_db()
            return Response({
                'message': f"تم إلغاء الترحيل للدفعة {batch.receipt_code} وإعادة فتح ({result['reopened_count']}) درجة.",
                'batch': GradeDispatchBatchSerializer(batch).data,
                **result,
            })
        except GradeLedgerError as exc:
            return Response(
                {'detail': exc.message, 'message': exc.message, 'code': exc.code},
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(detail=True, methods=['get'], url_path='export-csv')
    def export_csv(self, request, pk=None):
        batch = self.get_object()
        grades = StudentExamGrade.objects.select_related(
            'exam', 'student', 'distribution_plan__fk_type_of_grade', 'dispatch_batch',
        ).filter(dispatch_batch=batch, is_deleted=False).order_by('seat_number', 'id')
        content = export_grades_to_csv_bytes(grades)
        resp = HttpResponse(content, content_type='text/csv; charset=utf-8')
        resp['Content-Disposition'] = f'attachment; filename="{batch.receipt_code}.csv"'
        return resp
