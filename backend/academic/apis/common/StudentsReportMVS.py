from django.db.models import Q
from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS

from academic.choices.school_choices import normalize_stage_value
from academic.models.common.Student import Student
from academic.serializers.common.Student import StudentSerializer
from utils.report_filters import apply_safe_sort, parse_int_param
from utils.report_pagination import paginate_records, paginated_report_response

_SORT_MAP = {
    'name': 'name_ar',
    'academicNumber': 'academic_number',
    'gender': 'gender',
    'institution': 'organization__name_ar',
    'levelStage': 'class_track__level__name_ar',
    'governorate': 'directorate__fk_governorate__name_ar',
    'directorate': 'directorate__name_ar',
    'createdAt': 'created_at',
}


class StudentsReportMVS(AllMVS):
    """
    تقرير الطلاب
    Endpoint: /api/academic/students-report/
    Used by: StudentsReportView.vue
    """
    queryset = Student.objects.filter(is_deleted=False).select_related(
        'organization', 'governorate', 'directorate', 'directorate__fk_governorate',
        'class_track', 'class_track__level',
        'university_college',
        'institute_field', 'institute_level',
    ).order_by('name_ar')
    serializer_class = StudentSerializer

    def list(self, request, *args, **kwargs):
        # Bypass Core AllMVS.get_queryset() so DTO sort_by/search work accurately
        qs = self.queryset.all()
        qp = request.query_params

        inst_type = (qp.get('institution_type') or '').strip().lower()
        if inst_type == 'university':
            qs = qs.filter(university_college__isnull=False)
        elif inst_type == 'institute':
            qs = qs.filter(
                Q(institute_field__isnull=False)
                | Q(institute_education_system__isnull=False)
                | Q(institute_specialization__isnull=False)
                | Q(institute_level__isnull=False)
            )
        elif inst_type == 'school':
            qs = qs.filter(class_track__isnull=False)

        for raw_val, lookup in (
            (qp.get('governorate'), None),
            (qp.get('directorate'), 'directorate_id'),
            (qp.get('organization') or qp.get('school'), 'organization_id'),
            (qp.get('college'), 'university_college_id'),
            (qp.get('field'), 'institute_field_id'),
        ):
            parsed, ok = parse_int_param(raw_val)
            if not ok:
                return paginated_report_response([], {'count': 0, 'total': 0, 'num_pages': 1, 'current_page': 1, 'page_size': 20})
            if parsed is not None:
                if lookup is None:
                    qs = qs.filter(Q(directorate__fk_governorate_id=parsed) | Q(governorate_id=parsed))
                else:
                    qs = qs.filter(**{lookup: parsed})

        stage_val = normalize_stage_value(qp.get('stage'))
        if stage_val is not None:
            qs = qs.filter(class_track__level__stage=stage_val)

        search = (qp.get('search') or '').strip()
        if search:
            qs = qs.filter(
                Q(name_ar__icontains=search)
                | Q(name_en__icontains=search)
                | Q(academic_number__icontains=search)
            )

        qs = apply_safe_sort(qs, request, _SORT_MAP)
        paginated_qs, pagination_meta = paginate_records(qs, request, default_size=20)

        results = []
        for s in paginated_qs:
            gov_name = ''
            dir_name = ''
            if s.directorate:
                dir_name = s.directorate.name_ar or s.directorate.name_en or ''
                if s.directorate.fk_governorate:
                    gov_name = s.directorate.fk_governorate.name_ar or s.directorate.fk_governorate.name_en or ''
            if not gov_name and s.governorate:
                gov_name = s.governorate.name_ar or s.governorate.name_en or ''

            org_name = ''
            if s.organization:
                org_name = s.organization.name_ar or s.organization.name_en or ''
            elif s.university_college:
                org_name = s.university_college.name_ar or s.university_college.name_en or ''
            elif s.institute_field:
                org_name = s.institute_field.name_ar or s.institute_field.name_en or ''

            stage_or_level = ''
            if s.class_track and s.class_track.level:
                stage_or_level = s.class_track.level.name_ar or s.class_track.level.name_en or ''
            elif s.institute_level:
                stage_or_level = s.institute_level.name_ar or s.institute_level.name_en or 'معاهد'
            elif s.university_college:
                stage_or_level = 'جامعي'

            results.append({
                'id': s.id,
                'name': s.name_ar or s.name_en or '',
                'academicNumber': s.academic_number or '',
                'gender': 'ذكر' if s.gender == 1 else 'أنثى',
                'institution': org_name,
                'levelStage': stage_or_level,
                'governorate': gov_name,
                'directorate': dir_name,
                'createdAt': s.created_at.strftime('%Y-%m-%d') if s.created_at else '',
            })

        return paginated_report_response(results, pagination_meta)
