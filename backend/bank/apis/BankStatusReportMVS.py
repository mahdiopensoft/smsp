from django.db.models import Count
from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS
from rest_framework.decorators import action

from academic.models.institutes.InstituteLesson import InstituteLesson
from academic.models.institutes.InstituteSubject import InstituteSubject
from academic.models.institutes.InstituteUnit import InstituteUnit
from academic.models.schools.SchoolClassSubject import SchoolClassSubject
from academic.models.schools.SchoolClassTrack import SchoolClassTrack
from academic.models.schools.SchoolLesson import SchoolLesson
from academic.models.schools.SchoolSubject import SchoolSubject
from academic.models.schools.SchoolUnit import SchoolUnit
from academic.choices.school_choices import normalize_stage_value
from academic.models.universities.UniversityLesson import UniversityLesson as UnitLesson
from academic.models.universities.UniversitySemesterSubject import UniversitySemesterSubject as SemesterSubject
from academic.models.universities.UniversityUnit import UniversityUnit as Unit
from bank.models.Question import Question
from bank.serializers.Question import QuestionSerializer
from bank.services.question_report_filters import apply_question_hierarchy_filters
from bank.utils.bloom import BLOOM_DEFINITIONS, normalize_bloom_level
from utils.report_filters import parse_int_param
from utils.report_pagination import paginate_records, paginated_report_response


class BankStatusReportMVS(AllMVS):
    """
    Dedicated ModelViewSet for Bank Status, Cognitive Levels and Distributions Report.
    Endpoint: /api/bank/bank-status-report/
    Used by: BankStatusReportView.vue
    """
    queryset = Question.objects.filter(is_deleted=False, source_origin=Question.SourceOriginChoices.BANK)
    serializer_class = QuestionSerializer

    @action(detail=False, methods=['get'])
    def overview(self, request):
        qp = request.query_params
        inst_type = (qp.get('institution_type') or 'all').strip().lower()
        search = (qp.get('search') or '').strip().lower()
        qs, valid = apply_question_hierarchy_filters(self.queryset.all(), qp)
        if not valid:
            return paginated_report_response([], {'count': 0, 'total': 0, 'num_pages': 1, 'current_page': 1, 'page_size': 20})

        total_questions = qs.count()
        approved = qs.filter(status__in=['معتمد', 'approved']).count()
        in_review = qs.filter(status__in=['قيد المراجعة', 'مسودة', 'pending', 'draft', 'مستورد']).count()
        rejected = qs.filter(status__in=['مرفوض', 'rejected']).count()

        diff_map = {item['difficulty']: item['count'] for item in qs.values('difficulty').annotate(count=Count('id')) if item['difficulty'] is not None}
        easy_cnt, med_cnt, hard_cnt = diff_map.get(1, 0), diff_map.get(2, 0), diff_map.get(3, 0)
        diff_total = max(easy_cnt + med_cnt + hard_cnt, 1)
        difficulty_distribution = [
            {'level': 'سهل', 'key': 'easy', 'count': easy_cnt, 'pct': round((easy_cnt / diff_total) * 100, 1) if (easy_cnt + med_cnt + hard_cnt) else 0, 'color': 'emerald'},
            {'level': 'متوسط', 'key': 'medium', 'count': med_cnt, 'pct': round((med_cnt / diff_total) * 100, 1) if (easy_cnt + med_cnt + hard_cnt) else 0, 'color': 'amber'},
            {'level': 'صعب', 'key': 'hard', 'count': hard_cnt, 'pct': round((hard_cnt / diff_total) * 100, 1) if (easy_cnt + med_cnt + hard_cnt) else 0, 'color': 'rose'},
        ]

        bloom_map = {}
        for item in qs.values('bloomLevel').annotate(count=Count('id')):
            if item['bloomLevel']:
                canon = normalize_bloom_level(item['bloomLevel'], item['bloomLevel'])
                bloom_map[canon] = bloom_map.get(canon, 0) + item['count']
        bloom_distribution = [{
            'key': b['key'], 'label': b['label'], 'count': bloom_map.get(b['key'], 0),
            'percentage': round((bloom_map.get(b['key'], 0) / total_questions) * 100, 1) if total_questions else 0,
            'color': b['color'],
        } for b in BLOOM_DEFINITIONS]

        type_distribution = []
        for t in qs.values('questionType').annotate(count=Count('id')):
            q_type = t['questionType'] or 'اختيار من متعدد'
            type_distribution.append({
                'type': q_type, 'count': t['count'],
                'percentage': round((t['count'] / total_questions) * 100, 1) if total_questions else 0,
                'color': 'indigo' if ('متعدد' in q_type or 'Choice' in q_type) else ('emerald' if ('صح' in q_type or 'True' in q_type) else 'amber'),
            })

        target = 100
        subject_progress = []
        subj_id, _ = parse_int_param(qp.get('subject'))
        inst_subj_id, _ = parse_int_param(qp.get('institute_subject'))
        inst_field_id, _ = parse_int_param(qp.get('institute_field') or qp.get('field'))
        college_id, _ = parse_int_param(qp.get('college'))
        dept_id, _ = parse_int_param(qp.get('department'))
        spec_id, _ = parse_int_param(qp.get('specialization'))
        sem_subj_id, _ = parse_int_param(qp.get('semester_subject'))

        if inst_type in ('university', 'all'):
            uni_counts = {r['lesson__unit__semester_subject_id']: r['cnt'] for r in qs.filter(lesson__unit__semester_subject_id__isnull=False).values('lesson__unit__semester_subject_id').annotate(cnt=Count('id'))}
            sem_qs = SemesterSubject.objects.filter(is_deleted=False).select_related('fk_subject', 'course', 'fk_specialization')
            if sem_subj_id is not None:
                sem_qs = sem_qs.filter(id=sem_subj_id)
            if spec_id is not None:
                sem_qs = sem_qs.filter(fk_specialization_id=spec_id)
            if dept_id is not None:
                sem_qs = sem_qs.filter(fk_specialization__fk_section_id=dept_id)
            if college_id is not None:
                sem_qs = sem_qs.filter(fk_specialization__fk_college_id=college_id)
            if subj_id is not None and inst_type == 'university':
                sem_qs = sem_qs.filter(fk_subject_id=subj_id)
            for ss in sem_qs:
                cnt = uni_counts.get(ss.id, 0)
                title = ss.course.name_ar if ss.course else (ss.fk_subject.name_ar if ss.fk_subject else f"مقرر #{ss.id}")
                if ss.fk_specialization:
                    title += f" ({ss.fk_specialization.name_ar or ss.fk_specialization.name_en})"
                subject_progress.append({'id': f'u_{ss.id}', 'subjectName': title, 'classTrackLabel': (ss.fk_specialization.name_ar if ss.fk_specialization else 'جامعي'), 'available': cnt, 'target': target, 'coverage': min(round((cnt / target) * 100, 1), 100.0), 'color': 'primary', 'institutionType': 'university'})

        if inst_type in ('school', 'all'):
            sch_counts = {}
            for r in qs.filter(school_lesson_id__isnull=False).values('school_lesson__school_subject_id', 'school_lesson__unit__school_subject_id', 'school_lesson__unit__class_subject__school_subject_id').annotate(cnt=Count('id')):
                sid = r['school_lesson__school_subject_id'] or r['school_lesson__unit__school_subject_id'] or r['school_lesson__unit__class_subject__school_subject_id']
                if sid:
                    sch_counts[sid] = sch_counts.get(sid, 0) + r['cnt']
            s_qs = SchoolSubject.objects.filter(is_deleted=False)
            class_track_id, _ = parse_int_param(qp.get('class_track'))
            stage_val = normalize_stage_value(qp.get('stage'))
            track_label = 'جميع الصفوف'
            if class_track_id is not None:
                ct = SchoolClassTrack.objects.filter(id=class_track_id).select_related('level', 'track').first()
                if ct:
                    lvl = ct.level.name_ar if ct.level else ''
                    trk = ct.track.name_ar if ct.track else ''
                    track_label = f'{lvl} - {trk}' if (lvl and trk) else (lvl or trk or f'صف #{class_track_id}')
                allowed_sids = list(
                    SchoolClassSubject.objects.filter(class_track_id=class_track_id, is_active=True, is_deleted=False, school_subject_id__isnull=False)
                    .values_list('school_subject_id', flat=True).distinct()
                )
                s_qs = s_qs.filter(id__in=allowed_sids)
            elif stage_val is not None:
                track_label = f'مرحلة #{stage_val}'
                allowed_sids = list(
                    SchoolClassSubject.objects.filter(class_track__level__stage=stage_val, is_active=True, is_deleted=False, school_subject_id__isnull=False)
                    .values_list('school_subject_id', flat=True).distinct()
                )
                s_qs = s_qs.filter(id__in=allowed_sids)
            if subj_id is not None:
                s_qs = s_qs.filter(id=subj_id)
            for s in s_qs:
                cnt = sch_counts.get(s.id, 0)
                subject_progress.append({'id': f's_{s.id}', 'subjectName': s.name_ar or s.name_en or f"مادة #{s.id}", 'classTrackLabel': track_label, 'available': cnt, 'target': target, 'coverage': min(round((cnt / target) * 100, 1), 100.0), 'color': 'secondary', 'institutionType': 'school'})

        if inst_type in ('institute', 'all'):
            inst_counts = {}
            for r in qs.filter(institute_lesson_id__isnull=False).values('institute_lesson__subject_id', 'institute_lesson__unit__subject_id').annotate(cnt=Count('id')):
                sid = r['institute_lesson__subject_id'] or r['institute_lesson__unit__subject_id']
                if sid:
                    inst_counts[sid] = inst_counts.get(sid, 0) + r['cnt']
            i_qs = InstituteSubject.objects.filter(is_deleted=False)
            if inst_field_id is not None:
                i_qs = i_qs.filter(field_id=inst_field_id)
            if inst_subj_id is not None:
                i_qs = i_qs.filter(id=inst_subj_id)
            for s in i_qs:
                cnt = inst_counts.get(s.id, 0)
                subject_progress.append({'id': f'i_{s.id}', 'subjectName': s.name_ar or s.name_en or f"مادة #{s.id}", 'classTrackLabel': (s.field.name_ar if getattr(s, 'field', None) else 'معاهد'), 'available': cnt, 'target': target, 'coverage': min(round((cnt / target) * 100, 1), 100.0), 'color': 'info', 'institutionType': 'institute'})

        if search:
            subject_progress = [r for r in subject_progress if search in r['subjectName'].lower()]
        sort_by = (qp.get('sort_by') or '').strip()
        if sort_by:
            desc = sort_by.startswith('-')
            key = sort_by.lstrip('-')
            sort_key = {'coverageLabel': 'coverage'}.get(key, key)
            if sort_key in ('subjectName', 'institutionType', 'available', 'coverage'):
                subject_progress.sort(key=lambda r: r.get(sort_key, ''), reverse=desc)

        if inst_type == 'school':
            subj_count, unit_count, less_count = len(subject_progress), SchoolUnit.objects.filter(is_deleted=False).count(), SchoolLesson.objects.filter(is_deleted=False).count()
        elif inst_type == 'university':
            subj_count, unit_count, less_count = len(subject_progress), Unit.objects.filter(is_deleted=False, semester_subject__isnull=False).count(), UnitLesson.objects.filter(is_deleted=False, unit__semester_subject__isnull=False).count()
        elif inst_type == 'institute':
            subj_count, unit_count, less_count = len(subject_progress), InstituteUnit.objects.filter(is_deleted=False).count(), InstituteLesson.objects.filter(is_deleted=False).count()
        else:
            subj_count = len(subject_progress)
            unit_count = SchoolUnit.objects.filter(is_deleted=False).count() + Unit.objects.filter(is_deleted=False).count() + InstituteUnit.objects.filter(is_deleted=False).count()
            less_count = SchoolLesson.objects.filter(is_deleted=False).count() + UnitLesson.objects.filter(is_deleted=False).count() + InstituteLesson.objects.filter(is_deleted=False).count()

        paginated_progress, pagination_meta = paginate_records(subject_progress, request, default_size=20)
        return paginated_report_response(paginated_progress, pagination_meta, extra={
            'stats': {'totalQuestions': total_questions, 'approved': approved, 'inReview': in_review, 'rejected': rejected, 'subjects': subj_count, 'units': unit_count, 'lessons': less_count},
            'difficultyDistribution': difficulty_distribution,
            'bloomDistribution': bloom_distribution,
            'typeDistribution': type_distribution,
            'subjectProgress': paginated_progress,
        })
