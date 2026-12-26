from django.db.models import Q
from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS

from exams.models.ExamDistribution import ExamDistribution
from exams.serializers.ExamDistribution import ExamDistributionSerializer
from utils.report_filters import apply_safe_sort, exam_subject_display, parse_date_param, parse_int_param
from utils.report_pagination import paginate_records, paginated_report_response

_SORT_MAP = {
    'title': 'title',
    'examTitle': 'exam__title',
    'subject': 'exam__school_subject__name_ar',
    'targetLevel': 'target_level',
    'deliveryMode': 'delivery_mode',
    'status': 'status',
    'dispatchAt': 'dispatch_at',
    'examStartAt': 'exam_start_at',
    'examEndAt': 'exam_end_at',
}


def _empty():
    return paginated_report_response([], {'count': 0, 'total': 0, 'num_pages': 1, 'current_page': 1, 'page_size': 20})


class ExamDistributionReportMVS(AllMVS):
    """
    تقرير توزيع وإرسال الاختبارات
    Endpoint: /api/exams/exam-distribution-report/
    Used by: ExamDistributionReportView.vue
    """
    queryset = ExamDistribution.objects.filter(is_deleted=False).select_related(
        'exam', 'exam__subject', 'exam__school_subject', 'exam__class_track',
    ).order_by('-created_at')
    serializer_class = ExamDistributionSerializer

    def list(self, request, *args, **kwargs):
        # Bypass Core AllMVS.get_queryset() so DTO sort_by/search work accurately
        qs = self.queryset.all()
        qp = request.query_params

        inst_type = (qp.get('institution_type') or '').strip().lower()
        if inst_type and inst_type != 'all':
            qs = qs.filter(exam__institution_type=inst_type)

        exam_id, ok = parse_int_param(qp.get('exam'))
        if not ok:
            return _empty()
        if exam_id is not None:
            qs = qs.filter(exam_id=exam_id)

        status_filter = (qp.get('status') or '').strip()
        if status_filter and status_filter not in ('all', 'null'):
            qs = qs.filter(status=status_filter)

        delivery_mode = (qp.get('delivery_mode') or '').strip()
        if delivery_mode and delivery_mode not in ('all', 'null'):
            qs = qs.filter(delivery_mode=delivery_mode)

        date_from, ok = parse_date_param(qp.get('date_from'))
        if not ok:
            return _empty()
        if date_from is not None:
            qs = qs.filter(dispatch_at__date__gte=date_from)

        date_to, ok = parse_date_param(qp.get('date_to'))
        if not ok:
            return _empty()
        if date_to is not None:
            qs = qs.filter(dispatch_at__date__lte=date_to)

        search = (qp.get('search') or '').strip()
        if search:
            qs = qs.filter(Q(title__icontains=search) | Q(exam__title__icontains=search))

        qs = apply_safe_sort(qs, request, _SORT_MAP)
        paginated_qs, pagination_meta = paginate_records(qs, request, default_size=20)

        results = []
        for d in paginated_qs:
            results.append({
                'id': d.id,
                'examTitle': d.exam.title if d.exam else '',
                'subject': exam_subject_display(d.exam),
                'title': d.title or '',
                'targetLevel': d.target_level or '',
                'deliveryMode': d.delivery_mode or '',
                'status': d.status or '',
                'dispatchAt': d.dispatch_at.strftime('%Y-%m-%d %H:%M') if d.dispatch_at else '',
                'accessibleFrom': d.accessible_from.strftime('%Y-%m-%d %H:%M') if d.accessible_from else '',
                'examStartAt': d.exam_start_at.strftime('%Y-%m-%d %H:%M') if d.exam_start_at else '',
                'examEndAt': d.exam_end_at.strftime('%Y-%m-%d %H:%M') if d.exam_end_at else '',
            })

        return paginated_report_response(results, pagination_meta)
