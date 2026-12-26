from django.db.models import Q
from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS

from bank.models.Question import Question
from bank.serializers.Question import QuestionSerializer
from bank.services.question_report_filters import (
    QUESTION_REPORT_SELECT_RELATED,
    apply_question_hierarchy_filters,
    resolve_question_curriculum_labels,
    strip_html_preview,
)
from utils.report_filters import apply_safe_sort, parse_int_param
from utils.report_pagination import paginate_records, paginated_report_response

_SORT_MAP = {
    'questionType': 'questionType',
    'difficultyLabel': 'difficulty',
    'bloomLevel': 'bloomLevel',
    'status': 'status',
    'subject': 'school_lesson__school_subject__name_ar',
    'unit': 'school_lesson__unit__name_ar',
    'lesson': 'school_lesson__name_ar',
    'author': 'createdBy__first_name',
    'createdAt': 'created_at',
    'approvedAt': 'approved_at',
}


class QuestionsDetailReportMVS(AllMVS):
    """
    تقرير الأسئلة التفصيلي
    Endpoint: /api/bank/questions-detail-report/
    Used by: QuestionsDetailReportView.vue
    """
    queryset = Question.objects.filter(
        is_deleted=False, source_origin=Question.SourceOriginChoices.BANK
    ).select_related(*QUESTION_REPORT_SELECT_RELATED).order_by('-created_at')
    serializer_class = QuestionSerializer

    def list(self, request, *args, **kwargs):
        # Bypass Core AllMVS.get_queryset() so DTO sort_by/search work accurately
        qp = request.query_params
        qs, valid = apply_question_hierarchy_filters(self.queryset.all(), qp)
        if not valid:
            return paginated_report_response([], {'count': 0, 'total': 0, 'num_pages': 1, 'current_page': 1, 'page_size': 20})

        question_type = (qp.get('question_type') or '').strip()
        if question_type and question_type not in ('all', 'null'):
            qs = qs.filter(questionType=question_type)
        diff_val, ok = parse_int_param(qp.get('difficulty'))
        if ok and diff_val is not None:
            qs = qs.filter(difficulty=diff_val)
        elif not ok:
            return paginated_report_response([], {'count': 0, 'total': 0, 'num_pages': 1, 'current_page': 1, 'page_size': 20})
        bloom_level = (qp.get('bloom_level') or '').strip()
        if bloom_level and bloom_level not in ('all', 'null'):
            qs = qs.filter(bloomLevel=bloom_level)
        status_filter = (qp.get('status') or '').strip()
        if status_filter and status_filter not in ('all', 'null'):
            qs = qs.filter(status=status_filter)

        search = (qp.get('search') or '').strip()
        if search:
            qs = qs.filter(Q(content__icontains=search) | Q(description__icontains=search))

        qs = apply_safe_sort(qs, request, _SORT_MAP)
        paginated_qs, pagination_meta = paginate_records(qs, request, default_size=20)

        results = []
        for q in paginated_qs:
            subject_name, unit_name, lesson_name, _, _ = resolve_question_curriculum_labels(q)
            author_name = (f"{q.createdBy.first_name or ''} {q.createdBy.last_name or ''}".strip() or q.createdBy.username or '') if q.createdBy else ''
            reviewer_name = (f"{q.reviewer.first_name or ''} {q.reviewer.last_name or ''}".strip() or q.reviewer.username or '') if q.reviewer else ''
            results.append({
                'id': q.id,
                'contentPreview': strip_html_preview(q.content),
                'questionType': q.questionType or '',
                'difficulty': q.difficulty,
                'difficultyLabel': {1: 'سهل', 2: 'متوسط', 3: 'صعب'}.get(q.difficulty, ''),
                'bloomLevel': q.bloomLevel or '',
                'status': q.status or '',
                'institutionType': q.institution_type or '',
                'subject': subject_name,
                'unit': unit_name,
                'lesson': lesson_name,
                'author': author_name,
                'reviewer': reviewer_name,
                'defaultMark': q.defaultMark,
                'expectedTime': q.expected_time_minutes,
                'createdAt': q.created_at.strftime('%Y-%m-%d') if q.created_at else '',
                'approvedAt': q.approved_at.strftime('%Y-%m-%d') if q.approved_at else '',
            })

        return paginated_report_response(results, pagination_meta)
