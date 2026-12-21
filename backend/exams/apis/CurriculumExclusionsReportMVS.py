from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS
from django.db.models import Q
from academic.choices.school_choices import get_stage_name, normalize_stage_value
from exams.models.CurriculumExclusion import CurriculumExclusion
from exams.serializers.CurriculumExclusion import CurriculumExclusionSerializer
from utils.report_pagination import paginate_records, paginated_report_response


class CurriculumExclusionsReportMVS(AllMVS):
    """
    تقرير المحذوفات من المنهج
    Endpoint: /api/exams/curriculum-exclusions-report/
    Used by: CurriculumExclusionsReportView.vue
    """
    queryset = CurriculumExclusion.objects.filter(is_deleted=False).select_related(
        'class_track', 'subject', 'school_subject', 'class_subject__school_subject',
        'unit', 'lesson', 'school_unit', 'school_lesson', 'institute_unit', 'institute_lesson',
        'academic_year',
    ).order_by('-created_at')
    serializer_class = CurriculumExclusionSerializer

    def list(self, request, *args, **kwargs):
        qs = self.get_queryset()

        inst_type = request.query_params.get('institution_type')
        if inst_type and inst_type != 'all':
            qs = qs.filter(institution_type=inst_type)

        academic_year_id = request.query_params.get('academic_year')
        stage_id = request.query_params.get('stage')
        subject_id = request.query_params.get('subject')
        exclusion_type = request.query_params.get('exclusion_type')
        is_active = request.query_params.get('is_active')
        search = request.query_params.get('search')

        if academic_year_id:
            qs = qs.filter(academic_year_id=academic_year_id)
        stage_val = normalize_stage_value(stage_id)
        if stage_val is not None:
            qs = qs.filter(stage=stage_val)
        if subject_id:
            qs = qs.filter(
                Q(school_subject_id=subject_id)
                | Q(class_subject__school_subject_id=subject_id)
                | Q(subject_id=subject_id)
            )
        if exclusion_type:
            qs = qs.filter(exclusion_type=exclusion_type)
        if is_active is not None and is_active != '':
            qs = qs.filter(is_active=(is_active in ['true', 'True', '1', True]))
        if search:
            qs = qs.filter(
                Q(reason__icontains=search) |
                Q(school_subject__name_ar__icontains=search) |
                Q(class_subject__school_subject__name_ar__icontains=search) |
                Q(subject__name_ar__icontains=search) |
                Q(unit__name_ar__icontains=search) |
                Q(lesson__name_ar__icontains=search) |
                Q(school_unit__name_ar__icontains=search) |
                Q(school_lesson__name_ar__icontains=search) |
                Q(institute_unit__name_ar__icontains=search) |
                Q(institute_lesson__name_ar__icontains=search)
            )

        paginated_qs, pagination_meta = paginate_records(qs, request, default_size=20)

        results = []
        for ex in paginated_qs:
            year_name = ''
            if ex.academic_year:
                year_name = getattr(ex.academic_year, 'name', '') or getattr(ex.academic_year, 'name_ar', '') or str(ex.academic_year)
            stage_name = get_stage_name(ex.stage) or ''
            if getattr(ex, 'school_subject', None):
                subject_name = ex.school_subject.name_ar or ex.school_subject.name_en or ''
            elif getattr(ex, 'class_subject', None) and getattr(ex.class_subject, 'school_subject', None):
                ss = ex.class_subject.school_subject
                subject_name = ss.name_ar or ss.name_en or ''
            elif ex.subject:
                subject_name = ex.subject.name_ar or ex.subject.name_en or ''
            else:
                subject_name = ''
            resolved_u = ex.school_unit or ex.institute_unit or ex.unit
            resolved_l = ex.school_lesson or ex.institute_lesson or ex.lesson
            unit_name = (resolved_u.name_ar or resolved_u.name_en) if resolved_u else ''
            lesson_name = (resolved_l.name_ar or resolved_l.name_en) if resolved_l else ''

            results.append({
                'id': ex.id,
                'academicYear': year_name,
                'institutionType': ex.institution_type or '',
                'stage': stage_name,
                'subject': subject_name,
                'exclusionType': ex.exclusion_type or '',
                'unit': unit_name,
                'lesson': lesson_name,
                'reason': ex.reason or '',
                'isActive': ex.is_active,
                'createdAt': ex.created_at.strftime('%Y-%m-%d') if ex.created_at else '',
            })

        return paginated_report_response(results, pagination_meta)
