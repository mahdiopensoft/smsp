from django.db.models import Q
from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS

from academic.choices.school_choices import get_stage_name, normalize_stage_value
from exams.models.CurriculumExclusion import CurriculumExclusion
from exams.serializers.CurriculumExclusion import CurriculumExclusionSerializer
from utils.report_filters import apply_safe_sort, parse_bool_param, parse_int_param
from utils.report_pagination import paginate_records, paginated_report_response

_SORT_MAP = {
    'subject': 'school_subject__name_ar',
    'stageTrack': 'stage',
    'exclusionType': 'exclusion_type',
    'excludedItem': 'school_unit__name_ar',
    'academicYear': 'academic_year__name_ar',
    'isActive': 'is_active',
    'createdAt': 'created_at',
}


def _empty():
    return paginated_report_response([], {'count': 0, 'total': 0, 'num_pages': 1, 'current_page': 1, 'page_size': 20})


class CurriculumExclusionsReportMVS(AllMVS):
    """
    تقرير المحذوفات من المنهج
    Endpoint: /api/exams/curriculum-exclusions-report/
    Used by: CurriculumExclusionsReportView.vue
    """
    queryset = CurriculumExclusion.objects.filter(is_deleted=False).select_related(
        'class_track', 'subject', 'school_subject', 'class_subject__school_subject',
        'institute_subject', 'unit', 'lesson', 'school_unit', 'school_lesson',
        'institute_unit', 'institute_lesson', 'academic_year',
    ).order_by('-created_at')
    serializer_class = CurriculumExclusionSerializer

    def list(self, request, *args, **kwargs):
        # Bypass Core AllMVS.get_queryset() so DTO sort_by/search work accurately
        qs = self.queryset.all()
        qp = request.query_params

        inst_type = (qp.get('institution_type') or '').strip().lower()
        if inst_type and inst_type != 'all':
            qs = qs.filter(institution_type=inst_type)

        academic_year_id, ok = parse_int_param(qp.get('academic_year'))
        if not ok:
            return _empty()
        if academic_year_id is not None:
            qs = qs.filter(academic_year_id=academic_year_id)

        stage_val = normalize_stage_value(qp.get('stage'))
        if stage_val is not None:
            qs = qs.filter(stage=stage_val)

        field_mappings = [
            (qp.get('class_track'), 'class_track_id'),
            (qp.get('college'), 'college_id'),
            (qp.get('department'), 'department_id'),
            (qp.get('semester_subject'), 'semester_subject_id'),
        ]
        if inst_type == 'institute':
            field_mappings.extend([
                (qp.get('institute_field') or qp.get('field'), 'institute_field_id'),
                (qp.get('institute_education_system') or qp.get('education_system'), 'institute_education_system_id'),
                (qp.get('institute_specialization') or qp.get('specialization'), 'institute_specialization_id'),
                (qp.get('institute_subject') or qp.get('subject'), 'institute_subject_id'),
            ])
        else:
            field_mappings.append((qp.get('specialization'), 'specialization_id'))

        for raw_val, lookup in field_mappings:
            parsed, ok = parse_int_param(raw_val)
            if not ok:
                return _empty()
            if parsed is not None:
                qs = qs.filter(**{lookup: parsed})

        if inst_type != 'institute':
            subj_id, ok = parse_int_param(qp.get('subject'))
            if not ok:
                return _empty()
            if subj_id is not None:
                if inst_type == 'school':
                    qs = qs.filter(Q(school_subject_id=subj_id) | Q(class_subject__school_subject_id=subj_id))
                elif inst_type == 'university':
                    qs = qs.filter(subject_id=subj_id)
                else:
                    qs = qs.filter(Q(school_subject_id=subj_id) | Q(class_subject__school_subject_id=subj_id) | Q(subject_id=subj_id))

        exclusion_type = (qp.get('exclusion_type') or '').strip()
        if exclusion_type and exclusion_type not in ('all', 'null'):
            qs = qs.filter(exclusion_type=exclusion_type)

        is_active = parse_bool_param(qp.get('is_active'))
        if is_active is not None:
            qs = qs.filter(is_active=is_active)

        search = (qp.get('search') or '').strip()
        if search:
            qs = qs.filter(
                Q(reason__icontains=search)
                | Q(school_subject__name_ar__icontains=search)
                | Q(class_subject__school_subject__name_ar__icontains=search)
                | Q(institute_subject__name_ar__icontains=search)
                | Q(subject__name_ar__icontains=search)
                | Q(unit__name_ar__icontains=search)
                | Q(lesson__name_ar__icontains=search)
                | Q(school_unit__name_ar__icontains=search)
                | Q(school_lesson__name_ar__icontains=search)
                | Q(institute_unit__name_ar__icontains=search)
                | Q(institute_lesson__name_ar__icontains=search)
            )

        qs = apply_safe_sort(qs, request, _SORT_MAP)
        paginated_qs, pagination_meta = paginate_records(qs, request, default_size=20)

        results = []
        for ex in paginated_qs:
            year_name = (
                getattr(ex.academic_year, 'name', '')
                or getattr(ex.academic_year, 'name_ar', '')
                or str(ex.academic_year)
            ) if ex.academic_year else ''
            stage_name = get_stage_name(ex.stage) or ''
            track_name = (
                getattr(ex.class_track, 'full_name', '')
                or getattr(ex.class_track, 'name_ar', '')
                or str(ex.class_track)
            ) if ex.class_track else ''
            stage_track = ' — '.join(x for x in (stage_name, track_name) if x)
            if getattr(ex, 'school_subject', None):
                subject_name = ex.school_subject.name_ar or ex.school_subject.name_en or ''
            elif getattr(ex, 'class_subject', None) and getattr(ex.class_subject, 'school_subject', None):
                ss = ex.class_subject.school_subject
                subject_name = ss.name_ar or ss.name_en or ''
            elif getattr(ex, 'institute_subject', None):
                subject_name = ex.institute_subject.name_ar or ex.institute_subject.name_en or ''
            elif ex.subject:
                subject_name = ex.subject.name_ar or ex.subject.name_en or ''
            else:
                subject_name = ''
            resolved_u = ex.school_unit or ex.institute_unit or ex.unit
            resolved_l = ex.school_lesson or ex.institute_lesson or ex.lesson
            unit_name = (resolved_u.name_ar or resolved_u.name_en) if resolved_u else ''
            lesson_name = (resolved_l.name_ar or resolved_l.name_en) if resolved_l else ''
            excluded_item = lesson_name or unit_name

            results.append({
                'id': ex.id,
                'academicYear': year_name,
                'institutionType': ex.institution_type or '',
                'stage': stage_name,
                'stageTrack': stage_track,
                'subject': subject_name,
                'exclusionType': ex.exclusion_type or '',
                'unit': unit_name,
                'lesson': lesson_name,
                'excludedItem': excluded_item,
                'reason': ex.reason or '',
                'isActive': ex.is_active,
                'createdAt': ex.created_at.strftime('%Y-%m-%d') if ex.created_at else '',
            })

        return paginated_report_response(results, pagination_meta)
