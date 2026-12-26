from django.db.models import Case, IntegerField, Q, Value, When
from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS

from omr.models.OMRQuestionResult import OMRQuestionResult
from omr.serializers.OMRQuestionResult import OMRQuestionResultSerializer
from utils.report_filters import apply_safe_sort, parse_bool_param, parse_int_param
from utils.report_pagination import paginate_records, paginated_report_response

_SORT_MAP = {
    'studentName': 'sheet_result__submission__registration__student_profile__name_ar',
    'examTitle': 'sheet_result__submission__exam__title',
    'questionNumber': 'question_number',
    'markedChoice': 'marked_choice',
    'correctChoice': 'correct_choice',
    'isCorrect': 'is_correct',
    'bubbleState': 'bubble_state',
    'needsReview': 'needs_review',
    'reviewPriority': '_priority_rank',
    'isManuallyOverridden': 'is_manually_overridden',
}

_PRIORITY_ORDER = Case(
    When(review_priority='CRITICAL', then=Value(4)),
    When(review_priority='HIGH', then=Value(3)),
    When(review_priority='MEDIUM', then=Value(2)),
    default=Value(1),
    output_field=IntegerField(),
)


class OMRReviewQuestionsReportMVS(AllMVS):
    """
    تقرير الأسئلة التي تحتاج مراجعة (OMR)
    Endpoint: /api/omr/omr-review-questions-report/
    Used by: OMRReviewQuestionsReportView.vue
    """
    queryset = OMRQuestionResult.objects.filter(
        is_deleted=False
    ).filter(
        Q(needs_review=True) | Q(is_manually_overridden=True) | Q(bubble_state__in=['ambiguous', 'multiple', 'empty'])
    ).select_related(
        'sheet_result',
        'sheet_result__submission',
        'sheet_result__submission__exam',
        'sheet_result__submission__exam_version',
        'sheet_result__submission__registration',
        'sheet_result__submission__registration__student_profile',
        'sheet_result__submission__registration__student',
    ).annotate(_priority_rank=_PRIORITY_ORDER).order_by('-_priority_rank', '-id')
    serializer_class = OMRQuestionResultSerializer
    enable_actions = ['all', 'select', 'list', 'second_list', 'retrieve', 'filter', 'filter_paginate']

    def list(self, request, *args, **kwargs):
        # Bypass Core AllMVS.get_queryset() so DTO sort_by/search work accurately
        qs = self.queryset.all()
        qp = request.query_params

        inst_type = (qp.get('institution_type') or '').strip().lower()
        if inst_type and inst_type != 'all':
            qs = qs.filter(sheet_result__submission__exam__institution_type=inst_type)

        exam_id, ok = parse_int_param(qp.get('exam'))
        if not ok:
            return paginated_report_response([], {'count': 0, 'total': 0, 'num_pages': 1, 'current_page': 1, 'page_size': 20})
        if exam_id is not None:
            qs = qs.filter(sheet_result__submission__exam_id=exam_id)

        version_id, ok = parse_int_param(qp.get('version'))
        if not ok:
            return paginated_report_response([], {'count': 0, 'total': 0, 'num_pages': 1, 'current_page': 1, 'page_size': 20})
        if version_id is not None:
            qs = qs.filter(sheet_result__submission__exam_version_id=version_id)

        review_priority = (qp.get('review_priority') or '').strip()
        if review_priority and review_priority not in ('all', 'null'):
            qs = qs.filter(review_priority=review_priority)

        overridden = parse_bool_param(qp.get('is_manually_overridden'))
        if overridden is not None:
            qs = qs.filter(is_manually_overridden=overridden)

        bubble_state = (qp.get('bubble_state') or '').strip()
        if bubble_state and bubble_state not in ('all', 'null'):
            qs = qs.filter(bubble_state=bubble_state)

        search = (qp.get('search') or '').strip()
        if search:
            qs = qs.filter(
                Q(sheet_result__submission__registration__student_profile__name_ar__icontains=search)
                | Q(sheet_result__submission__registration__student_profile__name_en__icontains=search)
                | Q(sheet_result__submission__registration__student__first_name__icontains=search)
                | Q(sheet_result__submission__registration__student__last_name__icontains=search)
                | Q(sheet_result__submission__registration__student__username__icontains=search)
                | Q(sheet_result__submission__exam__title__icontains=search)
            )

        qs = apply_safe_sort(qs, request, _SORT_MAP)
        paginated_qs, pagination_meta = paginate_records(qs, request, default_size=20)

        results = []
        for r in paginated_qs:
            student_name = ''
            exam_title = ''
            if r.sheet_result and r.sheet_result.submission:
                sub = r.sheet_result.submission
                if sub.exam:
                    exam_title = sub.exam.title or ''
                reg = sub.registration
                if reg and reg.student_profile:
                    student_name = reg.student_profile.name_ar or reg.student_profile.name_en or ''
                elif reg and reg.student:
                    student_name = f"{reg.student.first_name or ''} {reg.student.last_name or ''}".strip() or reg.student.username or ''

            results.append({
                'id': r.id,
                'studentName': student_name,
                'examTitle': exam_title,
                'questionNumber': r.question_number or 0,
                'markedChoice': r.marked_choice or '',
                'correctChoice': r.correct_choice or '',
                'isCorrect': r.is_correct,
                'bubbleState': r.bubble_state or '',
                'needsReview': r.needs_review,
                'reviewPriority': r.review_priority or 'NONE',
                'isManuallyOverridden': r.is_manually_overridden,
            })

        return paginated_report_response(results, pagination_meta)
