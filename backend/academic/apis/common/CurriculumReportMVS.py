from django.db.models import Count, Q
from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS
from rest_framework.decorators import action
from rest_framework.response import Response

from academic.choices.school_choices import normalize_stage_value
from academic.models.institutes.InstituteLesson import InstituteLesson
from academic.models.schools.SchoolLesson import SchoolLesson
from academic.models.universities.UniversityLesson import UniversityLesson as UniLesson
from academic.serializers.universities.UniversityLesson import UniversityLessonSerializer as LessonSerializer
from bank.models.Question import Question
from utils.report_filters import parse_int_param
from utils.report_pagination import paginate_records, paginated_report_response


def _empty():
    return paginated_report_response([], {'count': 0, 'total': 0, 'num_pages': 1, 'current_page': 1, 'page_size': 20})


def _q_counts(field_name):
    return {
        r[field_name]: r['cnt']
        for r in Question.objects.filter(is_deleted=False, **{f'{field_name}__isnull': False})
        .values(field_name)
        .annotate(cnt=Count('id'))
    }


def _coverage_status(q_count):
    return 'مكتمل' if q_count >= 15 else ('جزئي' if q_count > 0 else 'غير مغطى')


class CurriculumReportMVS(AllMVS):
    """
    Dedicated ModelViewSet for Curriculum Coverage Report Screen.
    Endpoint: /api/academic/curriculum-report/
    Used by: CurriculumReportView.vue
    Supports School, University, and Institute lessons.
    """
    queryset = UniLesson.objects.filter(is_deleted=False)
    serializer_class = LessonSerializer

    def list(self, request, *args, **kwargs):
        qp = request.query_params
        inst_type = (qp.get('institution_type') or 'all').strip().lower()
        status_filter = (qp.get('status') or 'all').strip().lower()
        search = (qp.get('search') or '').strip()

        parsed = {}
        for key, raw in (
            ('class_track', qp.get('class_track') or qp.get('class_track_id')),
            ('subject', qp.get('subject') or qp.get('subject_id')),
            ('college', qp.get('college') or qp.get('fk_college')),
            ('department', qp.get('department') or qp.get('fk_department')),
            ('specialization', qp.get('specialization') or qp.get('fk_specialization')),
            ('semester_subject', qp.get('semester_subject') or qp.get('semester_subject_id')),
            ('inst_field', qp.get('institute_field') or qp.get('field')),
            ('inst_edu', qp.get('institute_education_system') or qp.get('education_system')),
            ('inst_spec', qp.get('institute_specialization')),
            ('inst_subject', qp.get('institute_subject')),
        ):
            val, ok = parse_int_param(raw)
            if not ok:
                return _empty()
            parsed[key] = val

        lessons_data = []

        if inst_type in ('university', 'all'):
            uni_qs = UniLesson.objects.filter(is_deleted=False, unit__semester_subject__isnull=False).select_related(
                'unit', 'unit__semester_subject', 'unit__semester_subject__fk_subject',
                'unit__semester_subject__course', 'unit__semester_subject__fk_specialization',
            ).order_by('unit__order', 'order')
            if parsed['semester_subject'] is not None:
                uni_qs = uni_qs.filter(unit__semester_subject_id=parsed['semester_subject'])
            if parsed['specialization'] is not None and inst_type != 'institute':
                uni_qs = uni_qs.filter(unit__semester_subject__fk_specialization_id=parsed['specialization'])
            if parsed['department'] is not None:
                uni_qs = uni_qs.filter(unit__semester_subject__fk_specialization__fk_section_id=parsed['department'])
            if parsed['college'] is not None:
                uni_qs = uni_qs.filter(unit__semester_subject__fk_specialization__fk_college_id=parsed['college'])
            if parsed['subject'] is not None and inst_type == 'university':
                uni_qs = uni_qs.filter(Q(unit__semester_subject__fk_subject_id=parsed['subject']) | Q(unit__semester_subject__course_id=parsed['subject']))
            if status_filter == 'active':
                uni_qs = uni_qs.filter(is_active=True)
            elif status_filter == 'inactive':
                uni_qs = uni_qs.filter(is_active=False)
            if search:
                uni_qs = uni_qs.filter(Q(name_ar__icontains=search) | Q(name_en__icontains=search) | Q(unit__name_ar__icontains=search) | Q(unit__name_en__icontains=search))
            uni_counts = _q_counts('lesson_id')
            for lesson in uni_qs:
                ss = lesson.unit.semester_subject if lesson.unit else None
                subj = (getattr(ss, 'course', None) or getattr(ss, 'fk_subject', None)) if ss else None
                spec = getattr(ss, 'fk_specialization', None) if ss else None
                qc = uni_counts.get(lesson.id, 0)
                lessons_data.append({
                    'id': f'u_{lesson.id}', 'name': lesson.name_ar or lesson.name_en or f'درس #{lesson.id}',
                    'unit': (lesson.unit.name_ar or lesson.unit.name_en) if lesson.unit else 'الوحدة',
                    'subject': (subj.name_ar or subj.name_en) if subj else 'مقرر جامعي',
                    'subjectId': subj.id if subj else None,
                    'levelName': f'المستوى {ss.level}' if (ss and ss.level) else 'مستوى جامعي',
                    'branchName': (spec.name_ar or spec.name_en) if spec else 'تخصص جامعي',
                    'institutionType': 'university', 'order': lesson.order, 'isActive': lesson.is_active,
                    'questionsCount': qc, 'coverageStatus': _coverage_status(qc),
                })

        if inst_type in ('school', 'all'):
            sch_qs = SchoolLesson.objects.filter(is_deleted=False).select_related(
                'unit', 'school_subject', 'unit__class_subject', 'unit__class_subject__school_subject',
                'unit__class_subject__class_track__level', 'unit__class_subject__class_track__track',
            ).order_by('unit__order', 'order')
            stage_val = normalize_stage_value(qp.get('stage') or qp.get('stage_id'))
            if stage_val is not None:
                sch_qs = sch_qs.filter(unit__class_subject__class_track__level__stage=stage_val)
            if parsed['class_track'] is not None:
                sch_qs = sch_qs.filter(unit__class_subject__class_track_id=parsed['class_track'])
            if parsed['subject'] is not None:
                sid = parsed['subject']
                sch_qs = sch_qs.filter(Q(school_subject_id=sid) | Q(unit__school_subject_id=sid) | Q(unit__class_subject__school_subject_id=sid))
            if status_filter == 'active':
                sch_qs = sch_qs.filter(is_active=True)
            elif status_filter == 'inactive':
                sch_qs = sch_qs.filter(is_active=False)
            if search:
                sch_qs = sch_qs.filter(Q(name_ar__icontains=search) | Q(name_en__icontains=search) | Q(unit__name_ar__icontains=search) | Q(unit__name_en__icontains=search))
            sch_counts = _q_counts('school_lesson_id')
            for lesson in sch_qs:
                cs = lesson.unit.class_subject if lesson.unit else None
                subj = lesson.school_subject or (getattr(cs, 'school_subject', None) if cs else None)
                ct = getattr(cs, 'class_track', None) if cs else None
                lvl = getattr(ct, 'level', None) if ct else None
                trk = getattr(ct, 'track', None) if ct else None
                qc = sch_counts.get(lesson.id, 0)
                lessons_data.append({
                    'id': f's_{lesson.id}', 'name': lesson.name_ar or lesson.name_en or f'درس #{lesson.id}',
                    'unit': (lesson.unit.name_ar or lesson.unit.name_en) if lesson.unit else 'الوحدة',
                    'subject': (subj.name_ar or subj.name_en) if subj else 'مادة عامة',
                    'subjectId': subj.id if subj else None,
                    'levelName': (lvl.name_ar or lvl.name_en) if lvl else 'الصف الدراسي',
                    'branchName': (trk.name_ar or trk.name_en) if trk else 'المسار',
                    'institutionType': 'school', 'order': lesson.order, 'isActive': lesson.is_active,
                    'questionsCount': qc, 'coverageStatus': _coverage_status(qc),
                })

        if inst_type in ('institute', 'all'):
            il_qs = InstituteLesson.objects.filter(is_deleted=False).select_related(
                'unit', 'subject', 'unit__subject', 'unit__curriculum__specialization',
            ).order_by('unit__order', 'order')
            if parsed['inst_field'] is not None:
                fid = parsed['inst_field']
                il_qs = il_qs.filter(Q(subject__field_id=fid) | Q(unit__subject__field_id=fid) | Q(unit__curriculum__specialization__field_id=fid))
            if parsed['inst_edu'] is not None:
                il_qs = il_qs.filter(unit__curriculum__specialization__education_system_id=parsed['inst_edu'])
            spec_val = parsed['inst_spec'] if parsed['inst_spec'] is not None else (parsed['specialization'] if inst_type == 'institute' else None)
            if spec_val is not None:
                il_qs = il_qs.filter(unit__curriculum__specialization_id=spec_val)
            if parsed['inst_subject'] is not None:
                il_qs = il_qs.filter(Q(subject_id=parsed['inst_subject']) | Q(unit__subject_id=parsed['inst_subject']))
            if status_filter == 'active':
                il_qs = il_qs.filter(is_active=True)
            elif status_filter == 'inactive':
                il_qs = il_qs.filter(is_active=False)
            if search:
                il_qs = il_qs.filter(Q(name_ar__icontains=search) | Q(name_en__icontains=search) | Q(unit__name_ar__icontains=search) | Q(unit__name_en__icontains=search))
            il_counts = _q_counts('institute_lesson_id')
            for lesson in il_qs:
                subj = lesson.subject or (getattr(lesson.unit, 'subject', None) if lesson.unit else None)
                spec = getattr(getattr(lesson.unit, 'curriculum', None), 'specialization', None) if lesson.unit else None
                qc = il_counts.get(lesson.id, 0)
                lessons_data.append({
                    'id': f'i_{lesson.id}', 'name': lesson.name_ar or lesson.name_en or f'درس #{lesson.id}',
                    'unit': (lesson.unit.name_ar or lesson.unit.name_en) if lesson.unit else 'الوحدة',
                    'subject': (subj.name_ar or subj.name_en) if subj else 'مادة مهنية',
                    'subjectId': subj.id if subj else None,
                    'levelName': 'معاهد', 'branchName': (spec.name_ar or spec.name_en) if spec else '—',
                    'institutionType': 'institute', 'order': lesson.order, 'isActive': lesson.is_active,
                    'questionsCount': qc, 'coverageStatus': _coverage_status(qc),
                })

        sort_by = (qp.get('sort_by') or '').strip()
        if sort_by:
            desc = sort_by.startswith('-')
            key = sort_by.lstrip('-')
            if key in ('institutionType', 'subject', 'unit', 'name', 'questionsCount', 'coverageStatus', 'branchName', 'isActive'):
                lessons_data.sort(key=lambda r: r.get(key) if r.get(key) is not None else '', reverse=desc)

        paginated_lessons, pagination_meta = paginate_records(lessons_data, request, default_size=20)
        return paginated_report_response(paginated_lessons, pagination_meta)

    @action(detail=False, methods=['get'])
    def stats(self, request):
        inst_type = (request.query_params.get('institution_type') or 'all').strip().lower()
        total = active = covered = 0
        if inst_type in ('university', 'all'):
            u_qs = UniLesson.objects.filter(is_deleted=False, unit__semester_subject__isnull=False)
            u_cnt = _q_counts('lesson_id')
            ids = list(u_qs.values_list('id', flat=True))
            total += len(ids)
            active += u_qs.filter(is_active=True).count()
            covered += sum(1 for i in ids if u_cnt.get(i, 0) > 0)
        if inst_type in ('school', 'all'):
            s_qs = SchoolLesson.objects.filter(is_deleted=False)
            s_cnt = _q_counts('school_lesson_id')
            ids = list(s_qs.values_list('id', flat=True))
            total += len(ids)
            active += s_qs.filter(is_active=True).count()
            covered += sum(1 for i in ids if s_cnt.get(i, 0) > 0)
        if inst_type in ('institute', 'all'):
            i_qs = InstituteLesson.objects.filter(is_deleted=False)
            i_cnt = _q_counts('institute_lesson_id')
            ids = list(i_qs.values_list('id', flat=True))
            total += len(ids)
            active += i_qs.filter(is_active=True).count()
            covered += sum(1 for i in ids if i_cnt.get(i, 0) > 0)
        pct = round((covered / total) * 100, 1) if total > 0 else 0.0
        return Response({'totalLessons': total, 'activeLessons': active, 'coveredLessons': covered, 'coveragePercentage': pct})
