from django.db.models import Q
from django.http import HttpResponse
from rest_framework import status
from rest_framework.decorators import action
from rest_framework.response import Response
from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS

from submissions.models.GradeDispatchBatch import GradeDispatchBatch
from submissions.models.StudentExamGrade import StudentExamGrade
from submissions.serializers.StudentExamGrade import GradeDispatchBatchSerializer
from submissions.services.grade_adjustment_service import export_grades_to_csv_bytes
from submissions.services.grade_posting_service import GradeLedgerError, rollback_dispatch_batch


class GradeDispatchBatchMVS(AllMVS):
    """Persisted Control dispatch batches with official receipt codes, CSV export, and audited rollback."""

    queryset = GradeDispatchBatch.objects.select_related(
        'exam', 'distribution_plan__fk_type_of_grade', 'dispatched_by', 'rolled_back_by',
    ).filter(is_deleted=False).order_by('-dispatched_at', '-id')
    serializer_class = GradeDispatchBatchSerializer
    enable_actions = ['all', 'select', 'list', 'second_list', 'retrieve', 'filter', 'filter_paginate']
    filterset_fields = {'exam': ['exact'], 'status': ['exact']}

    def get_queryset(self):
        qs = super().get_queryset()
        params = self.request.query_params
        exam_id = params.get('exam') or params.get('exam_id')
        if exam_id and str(exam_id).isdigit():
            qs = qs.filter(exam_id=int(exam_id))
        st = params.get('status')
        if st and st != 'all':
            qs = qs.filter(status=st)
        search = (params.get('search') or params.get('txt_search') or '').strip()
        if search:
            qs = qs.filter(Q(receipt_code__icontains=search) | Q(exam__title__icontains=search))
        return qs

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
