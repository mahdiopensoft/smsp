from django.db.models import Q
from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS

from exams.models.Exam import Exam
from exams.serializers.Exam import ExamSerializer
from omr.services.exam_linking_filters import apply_hierarchy_filters, apply_subject_filter
from utils.report_filters import (
    apply_safe_sort,
    exam_subject_display,
    parse_bool_param,
    parse_date_param,
    parse_int_param,
)
from utils.report_pagination import paginate_records, paginated_report_response

_SORT_MAP = {
    'title': 'title',
    'uniqueCode': 'uniqueCode',
    'subject': 'school_subject__name_ar',
    'classTrack': 'class_track__level__name_ar',
    'year': 'year__name_ar',
    'totalMarks': 'total_marks',
    'isApproved': 'is_approved',
    'approvedBy': 'approved_by__first_name',
    'createdAt': 'created_at',
}


def _empty(size=20):
    return paginated_report_response([], {'count': 0, 'total': 0, 'num_pages': 1, 'current_page': 1, 'page_size': size})


class ExamsGeneratedReportMVS(AllMVS):
    """
    تقرير الاختبارات المولدة
    Endpoint: /api/exams/exams-generated-report/
    Used by: ExamsGeneratedReportView.vue
    """
    queryset = Exam.objects.filter(is_deleted=False).select_related(
        'subject', 'school_subject', 'class_subject__school_subject', 'class_track',
        'year', 'governorate', 'directorate', 'approved_by',
    ).prefetch_related('versions', 'versions__question_orders').order_by('-created_at')
    serializer_class = ExamSerializer

    def list(self, request, *args, **kwargs):
        # Bypass Core AllMVS.get_queryset() so DTO sort_by/search work accurately
        qs = self.queryset.all()
        qp = request.query_params

        inst_type = (qp.get('institution_type') or '').strip().lower()
        if inst_type and inst_type != 'all':
            qs = qs.filter(institution_type=inst_type)

        for raw_val, lookup in (
            (qp.get('year'), 'year_id'),
            (qp.get('governorate'), 'governorate_id'),
            (qp.get('directorate'), 'directorate_id'),
        ):
            parsed, ok = parse_int_param(raw_val)
            if not ok:
                return _empty()
            if parsed is not None:
                qs = qs.filter(**{lookup: parsed})

        norm_qp = {
            'stage': qp.get('stage') or qp.get('stageId'),
            'class_track': qp.get('class_track') or qp.get('classTrackId'),
            'college': qp.get('college') or qp.get('fk_college'),
            'department': qp.get('department') or qp.get('fk_department'),
            'semester_subject': qp.get('semester_subject') or qp.get('fk_semester_subject'),
        }
        if inst_type == 'institute':
            norm_qp.update({
                'institute_field': qp.get('institute_field') or qp.get('field'),
                'institute_education_system': qp.get('institute_education_system') or qp.get('education_system'),
                'institute_specialization': qp.get('institute_specialization') or qp.get('specialization'),
                'institute_subject': qp.get('institute_subject') or qp.get('subject'),
            })
        else:
            norm_qp['specialization'] = qp.get('specialization') or qp.get('fk_specialization')

        if any(v not in (None, '', 'all') for v in norm_qp.values()):
            qs = apply_hierarchy_filters(qs, norm_qp)
        subject_id = qp.get('subject') or qp.get('subjectId')
        if inst_type != 'institute' and subject_id and str(subject_id).strip() not in ('', 'all', 'null'):
            qs = apply_subject_filter(qs, subject_id, inst_type or None)

        is_approved = parse_bool_param(qp.get('is_approved'))
        if is_approved is not None:
            qs = qs.filter(is_approved=is_approved)

        date_from, ok = parse_date_param(qp.get('date_from'))
        if not ok:
            return _empty()
        if date_from is not None:
            qs = qs.filter(created_at__date__gte=date_from)
        date_to, ok = parse_date_param(qp.get('date_to'))
        if not ok:
            return _empty()
        if date_to is not None:
            qs = qs.filter(created_at__date__lte=date_to)

        search = (qp.get('search') or '').strip()
        if search:
            qs = qs.filter(
                Q(title__icontains=search)
                | Q(uniqueCode__icontains=search)
                | Q(school_subject__name_ar__icontains=search)
                | Q(subject__name_ar__icontains=search)
            )

        qs = apply_safe_sort(qs.distinct(), request, _SORT_MAP)
        paginated_qs, pagination_meta = paginate_records(qs, request, default_size=20)

        results = []
        for exam in paginated_qs:
            versions = list(exam.versions.all()) if hasattr(exam, 'versions') else []
            versions_count = len(versions)
            subject_name = exam_subject_display(exam) or getattr(exam, 'resolved_subject_name', '') or ''
            class_track_name = (
                getattr(exam.class_track, 'full_name', '')
                or getattr(exam.class_track, 'name_ar', '')
                or str(exam.class_track)
            ) if exam.class_track else ''
            year_name = (
                getattr(exam.year, 'name', '')
                or getattr(exam.year, 'name_ar', '')
                or str(exam.year)
            ) if exam.year else ''
            approved_by_name = (
                f"{exam.approved_by.first_name or ''} {exam.approved_by.last_name or ''}".strip()
                or exam.approved_by.username or ''
            ) if exam.approved_by else ''
            total_questions = len(list(versions[0].question_orders.all())) if versions else 0

            results.append({
                'id': exam.id,
                'title': exam.title or '',
                'uniqueCode': exam.uniqueCode or '',
                'subject': subject_name,
                'classTrack': class_track_name,
                'year': year_name,
                'versionsCount': versions_count,
                'totalQuestions': total_questions,
                'totalMarks': exam.total_marks or 0,
                'isApproved': exam.is_approved,
                'approvedBy': approved_by_name,
                'approvedAt': exam.approved_at.strftime('%Y-%m-%d') if exam.approved_at else '',
                'institutionType': exam.institution_type or '',
                'createdAt': exam.created_at.strftime('%Y-%m-%d') if exam.created_at else '',
            })

        return paginated_report_response(results, pagination_meta)
