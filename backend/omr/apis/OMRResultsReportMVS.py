from django.db.models import Q
from OpenSoftCoreV41.utils.helpers.exceptions import ValidationException
from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS

from omr.models.OMRSheetResult import OMRSheetResult
from omr.serializers.OMRSheetResult import OMRSheetResultSerializer
from utils.report_filters import apply_safe_sort, parse_int_param
from utils.report_pagination import paginate_records, paginated_report_response

_SORT_MAP = {
    'studentName': 'submission__registration__student_profile__name_ar',
    'examTitle': 'submission__exam__title',
    'versionCode': 'submission__exam_version__versionCode',
    'totalQuestions': 'total_questions',
    'correctAnswers': 'correct_answers',
    'wrongAnswers': 'wrong_answers',
    'mcqScore': 'mcq_score',
    'confidence': 'confidence',
    'status': 'status',
}


class OMRResultsReportMVS(AllMVS):
    """
    تقرير نتائج التصحيح الآلي (OMR)
    Endpoint: /api/omr/omr-results-report/
    Used by: OMRResultsReportView.vue
    """
    queryset = OMRSheetResult.objects.filter(is_deleted=False).select_related(
        'submission',
        'submission__exam',
        'submission__exam_version',
        'submission__registration',
        'submission__registration__student_profile',
        'submission__registration__student',
    ).order_by('-created_at')
    serializer_class = OMRSheetResultSerializer
    enable_actions = ['all', 'select', 'list', 'second_list', 'retrieve', 'filter', 'filter_paginate']

    def list(self, request, *args, **kwargs):
        # Bypass Core AllMVS.get_queryset() so DTO sort_by/search work accurately
        qs = self.queryset.all()
        qp = request.query_params

        inst_type = (qp.get('institution_type') or '').strip().lower()
        if inst_type and inst_type != 'all':
            qs = qs.filter(submission__exam__institution_type=inst_type)

        exam_id, ok = parse_int_param(qp.get('exam'))
        if not ok:
            return paginated_report_response([], {'count': 0, 'total': 0, 'num_pages': 1, 'current_page': 1, 'page_size': 20})
        if exam_id is not None:
            qs = qs.filter(submission__exam_id=exam_id)

        version_id, ok = parse_int_param(qp.get('version'))
        if not ok:
            return paginated_report_response([], {'count': 0, 'total': 0, 'num_pages': 1, 'current_page': 1, 'page_size': 20})
        if version_id is not None:
            qs = qs.filter(submission__exam_version_id=version_id)

        status_filter = (qp.get('status') or '').strip()
        if status_filter and status_filter not in ('all', 'null'):
            qs = qs.filter(status=status_filter)

        confidence_min = qp.get('confidence_min')
        if confidence_min not in (None, '', 'null'):
            try:
                qs = qs.filter(confidence__gte=float(confidence_min))
            except (ValueError, TypeError):
                raise ValidationException(message="قيمة الحد الأدنى للثقة (confidence_min) يجب أن تكون رقماً.")

        confidence_max = qp.get('confidence_max')
        if confidence_max not in (None, '', 'null'):
            try:
                qs = qs.filter(confidence__lt=float(confidence_max))
            except (ValueError, TypeError):
                raise ValidationException(message="قيمة الحد الأقصى للثقة (confidence_max) يجب أن تكون رقماً.")

        search = (qp.get('search') or '').strip()
        if search:
            qs = qs.filter(
                Q(submission__registration__student_profile__name_ar__icontains=search)
                | Q(submission__registration__student_profile__name_en__icontains=search)
                | Q(submission__registration__student__first_name__icontains=search)
                | Q(submission__registration__student__last_name__icontains=search)
                | Q(submission__registration__student__username__icontains=search)
                | Q(submission__exam__title__icontains=search)
            )

        qs = apply_safe_sort(qs, request, _SORT_MAP)
        paginated_qs, pagination_meta = paginate_records(qs, request, default_size=20)

        results = []
        for r in paginated_qs:
            student_name = ''
            exam_title = ''
            version_code = ''
            if r.submission:
                if r.submission.exam:
                    exam_title = r.submission.exam.title or ''
                if r.submission.exam_version:
                    version_code = r.submission.exam_version.versionCode or ''
                if r.submission.registration:
                    reg = r.submission.registration
                    if reg.student_profile:
                        student_name = reg.student_profile.name_ar or reg.student_profile.name_en or ''
                    elif reg.student:
                        student_name = f"{reg.student.first_name or ''} {reg.student.last_name or ''}".strip() or reg.student.username or ''

            results.append({
                'id': r.id,
                'studentName': student_name,
                'examTitle': exam_title,
                'versionCode': version_code,
                'totalQuestions': r.total_questions or 0,
                'answeredQuestions': r.answered_questions or 0,
                'correctAnswers': r.correct_answers or 0,
                'wrongAnswers': r.wrong_answers or 0,
                'unanswered': r.unanswered or 0,
                'ambiguousCount': r.ambiguous_count or 0,
                'mcqScore': float(r.mcq_score) if r.mcq_score else 0,
                'mcqMaxScore': float(r.mcq_max_score) if r.mcq_max_score else 0,
                'confidence': round(float(r.confidence) * 100, 1) if r.confidence else 0,
                'status': r.status or '',
            })

        return paginated_report_response(results, pagination_meta)
