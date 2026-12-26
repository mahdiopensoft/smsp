from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS
from rest_framework.decorators import action

from exams.models.Exam import Exam
from exams.models.StudentExamRegistration import StudentExamRegistration
from exams.serializers.Exam import ExamSerializer
from omr.services.exam_linking_filters import apply_hierarchy_filters, apply_subject_filter
from submissions.models.Submission import Submission
from utils.report_filters import parse_int_param
from utils.report_pagination import paginate_records, paginated_report_response


def _resolve_reg_gov(reg):
    center = getattr(reg, 'exam_center', None)
    if center and getattr(center, 'governorate', None):
        g = center.governorate
        return g.id, (g.name_ar or g.name_en or str(g))
    sp = getattr(reg, 'student_profile', None)
    if sp:
        if getattr(sp, 'directorate', None) and getattr(sp.directorate, 'fk_governorate', None):
            g = sp.directorate.fk_governorate
            return g.id, (g.name_ar or g.name_en or str(g))
        if getattr(sp, 'governorate', None):
            g = sp.governorate
            return g.id, (g.name_ar or g.name_en or str(g))
    exam = getattr(getattr(reg, 'examVersion', None), 'exam', None)
    if exam and getattr(exam, 'governorate', None):
        g = exam.governorate
        return g.id, (g.name_ar or g.name_en or str(g))
    return None, 'غير محدد'


class RegionalReportMVS(AllMVS):
    """
    Real DB-backed Regional & Geographic Academic Performance Report.
    Endpoint: /api/exams/regional-report/overview/
    Used by: RegionalReportView.vue
    """
    queryset = Exam.objects.filter(is_deleted=False)
    serializer_class = ExamSerializer

    def list(self, request, *args, **kwargs):
        return self.overview(request)

    @action(detail=False, methods=['get'])
    def overview(self, request):
        qp = request.query_params
        inst_type = (qp.get('institution_type') or '').strip().lower()
        search = (qp.get('search') or '').strip()
        comparison_type = (qp.get('comparison_type') or 'all').strip().lower()

        exam_qs = Exam.objects.filter(is_deleted=False)
        if inst_type and inst_type != 'all':
            exam_qs = exam_qs.filter(institution_type=inst_type)

        exam_id, ok = parse_int_param(qp.get('exam_id') or qp.get('exam'))
        if not ok:
            return paginated_report_response([], {'count': 0, 'total': 0, 'num_pages': 1, 'current_page': 1, 'page_size': 20})
        if exam_id is not None:
            exam_qs = exam_qs.filter(id=exam_id)

        norm_qp = {
            'stage': qp.get('stage_id') or qp.get('stage'),
            'level': qp.get('level_id') or qp.get('level'),
            'class_track': qp.get('class_track_id') or qp.get('class_track'),
            'college': qp.get('college'),
            'department': qp.get('department'),
            'semester_subject': qp.get('semester_subject') or qp.get('semester_subject_id'),
        }
        if inst_type == 'institute':
            norm_qp.update({
                'institute_field': qp.get('institute_field') or qp.get('field'),
                'institute_education_system': qp.get('institute_education_system') or qp.get('education_system'),
                'institute_specialization': qp.get('institute_specialization') or qp.get('specialization'),
                'institute_subject': qp.get('institute_subject') or qp.get('subject'),
            })
        else:
            norm_qp['specialization'] = qp.get('specialization')

        if any(v not in (None, '', 'all') for v in norm_qp.values()):
            exam_qs = apply_hierarchy_filters(exam_qs, norm_qp)
        subject_id = qp.get('subject_id') or qp.get('subject')
        if inst_type != 'institute' and subject_id and str(subject_id).strip() not in ('', 'all', 'null'):
            exam_qs = apply_subject_filter(exam_qs, subject_id, inst_type or None)

        exam_ids = list(exam_qs.values_list('id', flat=True).distinct())
        regs = StudentExamRegistration.objects.filter(
            is_deleted=False, examVersion__exam_id__in=exam_ids
        ).select_related(
            'exam_center__governorate',
            'student_profile__directorate__fk_governorate',
            'student_profile__governorate',
            'examVersion__exam__governorate',
        ).only(
            'id', 'student_id', 'student_profile_id', 'examVersion__exam_id', 'examVersion__exam__total_marks',
            'exam_center__governorate__id', 'exam_center__governorate__name_ar', 'exam_center__governorate__name_en',
            'student_profile__directorate__fk_governorate__id', 'student_profile__directorate__fk_governorate__name_ar', 'student_profile__directorate__fk_governorate__name_en',
            'student_profile__governorate__id', 'student_profile__governorate__name_ar', 'student_profile__governorate__name_en',
            'examVersion__exam__governorate__id', 'examVersion__exam__governorate__name_ar', 'examVersion__exam__governorate__name_en',
        )

        # Map completed submissions to percentages per registration_id
        sub_scores = {}
        subs = Submission.objects.filter(exam_id__in=exam_ids, status='completed').select_related('exam').only(
            'id', 'registration_id', 'total_score', 'exam__total_marks'
        )
        for sub in subs:
            if sub.registration_id and sub.total_score is not None:
                max_m = float(getattr(sub.exam, 'total_marks', None) or 100) or 100.0
                pct = max(0.0, min(100.0, (float(sub.total_score) / max_m) * 100.0))
                sub_scores.setdefault(sub.registration_id, []).append(pct)

        buckets = {}
        for reg in regs:
            gov_id, gov_name = _resolve_reg_gov(reg)
            key = gov_id if gov_id is not None else gov_name
            b = buckets.setdefault(key, {'id': gov_id or 0, 'name': gov_name, 'type': 'محافظة', 'isRemote': False, 'students': set(), 'scores': []})
            b['students'].add(reg.student_profile_id or reg.student_id or reg.id)
            if reg.id in sub_scores:
                b['scores'].extend(sub_scores[reg.id])

        rows = []
        for b in buckets.values():
            scores = b['scores']
            avg_val = round(sum(scores) / len(scores), 1) if scores else None
            pass_val = round((sum(1 for s in scores if s >= 50.0) / len(scores)) * 100.0, 1) if scores else None
            rows.append({
                'id': b['id'],
                'name': b['name'],
                'type': b['type'],
                'isRemote': b['isRemote'],
                'students': len(b['students']),
                'gradedSheets': len(scores),
                'average': avg_val,
                'passRate': pass_val,
                'modifier': None,
                'trend': None,
            })

        if comparison_type == 'cities_only':
            rows = [r for r in rows if not r['isRemote']]
        elif comparison_type == 'remote_only':
            rows = [r for r in rows if r['isRemote']]
        if search:
            q_low = search.lower()
            rows = [r for r in rows if q_low in str(r['name']).lower() or q_low in str(r['type']).lower()]

        sort_by = (qp.get('sort_by') or '').strip()
        if sort_by:
            desc = sort_by.startswith('-')
            key = sort_by.lstrip('-')
            if key in ('name', 'type', 'students', 'average', 'passRate', 'modifier', 'trend'):
                rows.sort(key=lambda r: (r.get(key) is None, r.get(key) if r.get(key) is not None else ''), reverse=desc)
        else:
            rows.sort(key=lambda r: r['students'], reverse=True)

        all_scores = [s for b in buckets.values() for s in b['scores']]
        paginated_govs, pagination_meta = paginate_records(rows, request, default_size=20)
        return paginated_report_response(paginated_govs, pagination_meta, extra={
            'institution_type': inst_type or 'all',
            'summary': {
                'totalGovernorates': len(rows),
                'totalStudents': sum(r['students'] for r in rows),
                'dbSubmissionsCount': len(all_scores),
                'dbOverallAverage': round(sum(all_scores) / len(all_scores), 1) if all_scores else None,
            },
            'governorates': paginated_govs,
        })
