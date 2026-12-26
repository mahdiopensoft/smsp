from django.db.models import Count, Q
from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS
from rest_framework.decorators import action

from academic.choices.school_choices import normalize_stage_value
from academic.models.common.LearningOutcome import LearningOutcome
from academic.models.schools.SchoolLearningOutcome import SchoolLearningOutcome
from academic.models.universities.UniversitySemesterSubject import UniversitySemesterSubject as SemesterSubject
from academic.models.universities.UniversitySubject import UniversitySubject as Subject
from bank.models.Question import Question
from utils.report_filters import parse_int_param
from utils.report_pagination import paginate_records, paginated_report_response

_BLOOM_KEY = {'تذكر': 'remember', 'فهم': 'understand', 'تطبيق': 'apply', 'تحليل': 'analyze', 'تقييم': 'evaluate', 'ابتكار': 'create'}
_DIFF_KEY = {1: 'easy', 2: 'medium', 3: 'hard'}


def _empty_matrix():
    return paginated_report_response([], {'count': 0, 'total': 0, 'num_pages': 1, 'current_page': 1, 'page_size': 20}, extra={
        'subject_id': None, 'subject_name': '', 'total_clos': 0, 'uncovered_clos': 0,
        'coverage_rate_percentage': 0, 'total_approved_questions': 0, 'clos': [],
    })


def _status_meta(q_count):
    if q_count == 0:
        return 'فجوة - لا توجد أسئلة', 'error'
    if q_count < 3:
        return 'تغطية منخفضة', 'warning'
    return 'تغطية كافية', 'success'


class AlignmentMatrixReportMVS(AllMVS):
    """
    Course/School Learning Outcomes (CLO) Alignment Matrix Report.
    Endpoint: /api/academic/alignment-matrix-report/matrix/
    Used by: AlignmentMatrixReportView.vue
    """
    queryset = LearningOutcome.objects.select_related('unit').all()

    @action(detail=False, methods=['get'])
    def matrix(self, request):
        qp = request.query_params
        inst_type = (qp.get('institution_type') or 'all').strip().lower()
        search = (qp.get('search') or '').strip()

        parsed = {}
        for key, raw in (
            ('college', qp.get('college')), ('department', qp.get('department')),
            ('specialization', qp.get('specialization')),
            ('semester_subject', qp.get('semester_subject') or qp.get('semester_subject_id')),
            ('class_track', qp.get('class_track') or qp.get('class_track_id')),
            ('subject', qp.get('subject_id') or qp.get('subject')),
            ('unit', qp.get('unit_id') or qp.get('unit')),
        ):
            val, ok = parse_int_param(raw)
            if not ok:
                return _empty_matrix()
            parsed[key] = val

        if inst_type == 'institute':
            return _empty_matrix()

        subject_name = 'جميع المقررات / المواد'
        clo_data = []

        if inst_type in ('school', 'all'):
            sl_qs = SchoolLearningOutcome.objects.filter(is_deleted=False).select_related(
                'unit', 'lesson', 'school_subject', 'unit__class_subject__class_track__level',
            )
            stage_val = normalize_stage_value(qp.get('stage') or qp.get('stage_id'))
            if stage_val is not None:
                sl_qs = sl_qs.filter(Q(unit__class_subject__class_track__level__stage=stage_val) | Q(lesson__unit__class_subject__class_track__level__stage=stage_val))
            if parsed['class_track'] is not None:
                sl_qs = sl_qs.filter(Q(unit__class_subject__class_track_id=parsed['class_track']) | Q(lesson__unit__class_subject__class_track_id=parsed['class_track']))
            if parsed['subject'] is not None and inst_type == 'school':
                sid = parsed['subject']
                sl_qs = sl_qs.filter(Q(school_subject_id=sid) | Q(unit__school_subject_id=sid) | Q(unit__class_subject__school_subject_id=sid) | Q(lesson__school_subject_id=sid))
            if parsed['unit'] is not None and inst_type == 'school':
                sl_qs = sl_qs.filter(unit_id=parsed['unit'])
            if search:
                sl_qs = sl_qs.filter(Q(code__icontains=search) | Q(description__icontains=search))

            sl_list = list(sl_qs)
            sl_ids = [o.id for o in sl_list]
            s_agg = {}
            if sl_ids:
                for r in Question.objects.filter(is_deleted=False, status=Question.StatusChoices.APPROVED, school_objectives__id__in=sl_ids).values('school_objectives__id', 'bloomLevel', 'difficulty').annotate(cnt=Count('id')):
                    b = s_agg.setdefault(r['school_objectives__id'], {'total': 0, 'bloom': {}, 'diff': {}})
                    b['total'] += r['cnt']
                    bk = _BLOOM_KEY.get(r['bloomLevel'])
                    dk = _DIFF_KEY.get(r['difficulty'])
                    if bk:
                        b['bloom'][bk] = b['bloom'].get(bk, 0) + r['cnt']
                    if dk:
                        b['diff'][dk] = b['diff'].get(dk, 0) + r['cnt']
            for lo in sl_list:
                a = s_agg.get(lo.id, {'total': 0, 'bloom': {}, 'diff': {}})
                st_label, st_color = _status_meta(a['total'])
                clo_data.append({
                    'id': f's_{lo.id}', 'code': lo.code or f'SLO-{lo.id}', 'name_ar': lo.description or '',
                    'unit_id': lo.unit_id, 'unit_name': getattr(lo.unit, 'name_ar', '') if lo.unit else '',
                    'institutionType': 'school', 'questions_count': a['total'],
                    'coverage_status': st_label, 'coverage_color': st_color,
                    'bloom_breakdown': {k: a['bloom'].get(k, 0) for k in _BLOOM_KEY.values()},
                    'difficulty_breakdown': {k: a['diff'].get(k, 0) for k in _DIFF_KEY.values()},
                })

        if inst_type in ('university', 'all'):
            lo_qs = LearningOutcome.objects.all().select_related('unit', 'unit__semester_subject__fk_subject', 'unit__semester_subject__course', 'subject')
            if parsed['semester_subject'] is not None:
                lo_qs = lo_qs.filter(unit__semester_subject_id=parsed['semester_subject'])
                ss = SemesterSubject.objects.select_related('course', 'fk_subject').filter(id=parsed['semester_subject']).first()
                if ss:
                    subject_name = (ss.course.name_ar if ss.course else (ss.fk_subject.name_ar if ss.fk_subject else f'مقرر #{ss.id}'))
            if parsed['specialization'] is not None:
                lo_qs = lo_qs.filter(unit__semester_subject__fk_specialization_id=parsed['specialization'])
            if parsed['department'] is not None:
                lo_qs = lo_qs.filter(unit__semester_subject__fk_specialization__fk_section_id=parsed['department'])
            if parsed['college'] is not None:
                lo_qs = lo_qs.filter(unit__semester_subject__fk_specialization__fk_college_id=parsed['college'])
            if parsed['subject'] is not None and inst_type == 'university':
                sid = parsed['subject']
                lo_qs = lo_qs.filter(Q(subject_id=sid) | Q(unit__semester_subject__fk_subject_id=sid))
                subj = Subject.objects.filter(id=sid).first()
                if subj:
                    subject_name = subj.name_ar or subj.name_en or subject_name
            if parsed['unit'] is not None and inst_type == 'university':
                lo_qs = lo_qs.filter(unit_id=parsed['unit'])
            if search:
                lo_qs = lo_qs.filter(Q(code__icontains=search) | Q(description__icontains=search))

            u_list = list(lo_qs)
            u_ids = [o.id for o in u_list]
            u_agg = {}
            if u_ids:
                for r in Question.objects.filter(is_deleted=False, status=Question.StatusChoices.APPROVED, learningOutcome_id__in=u_ids).values('learningOutcome_id', 'bloomLevel', 'difficulty').annotate(cnt=Count('id')):
                    b = u_agg.setdefault(r['learningOutcome_id'], {'total': 0, 'bloom': {}, 'diff': {}})
                    b['total'] += r['cnt']
                    bk = _BLOOM_KEY.get(r['bloomLevel'])
                    dk = _DIFF_KEY.get(r['difficulty'])
                    if bk:
                        b['bloom'][bk] = b['bloom'].get(bk, 0) + r['cnt']
                    if dk:
                        b['diff'][dk] = b['diff'].get(dk, 0) + r['cnt']
            for lo in u_list:
                a = u_agg.get(lo.id, {'total': 0, 'bloom': {}, 'diff': {}})
                st_label, st_color = _status_meta(a['total'])
                clo_data.append({
                    'id': f'u_{lo.id}', 'code': getattr(lo, 'code', None) or f'CLO-{lo.id}',
                    'name_ar': getattr(lo, 'description', None) or str(lo),
                    'unit_id': lo.unit_id, 'unit_name': getattr(lo.unit, 'name_ar', '') if lo.unit else '',
                    'institutionType': 'university', 'questions_count': a['total'],
                    'coverage_status': st_label, 'coverage_color': st_color,
                    'bloom_breakdown': {k: a['bloom'].get(k, 0) for k in _BLOOM_KEY.values()},
                    'difficulty_breakdown': {k: a['diff'].get(k, 0) for k in _DIFF_KEY.values()},
                })

        sort_by = (qp.get('sort_by') or '').strip()
        if sort_by:
            desc = sort_by.startswith('-')
            key = sort_by.lstrip('-')
            if key in ('institutionType', 'code', 'name_ar', 'unit_name', 'questions_count', 'coverage_status'):
                clo_data.sort(key=lambda r: r.get(key) if r.get(key) is not None else '', reverse=desc)

        total_clos = len(clo_data)
        uncovered_clos = sum(1 for r in clo_data if r['questions_count'] == 0)
        total_questions = sum(r['questions_count'] for r in clo_data)
        coverage_rate = round(((total_clos - uncovered_clos) / total_clos * 100), 1) if total_clos > 0 else 0
        paginated_clos, pagination_meta = paginate_records(clo_data, request, default_size=20)
        return paginated_report_response(paginated_clos, pagination_meta, extra={
            'subject_id': parsed['semester_subject'] or parsed['subject'],
            'subject_name': subject_name,
            'total_clos': total_clos,
            'uncovered_clos': uncovered_clos,
            'coverage_rate_percentage': coverage_rate,
            'total_approved_questions': total_questions,
            'clos': paginated_clos,
        })
