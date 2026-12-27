from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework import status
from django.db import transaction
import random
import uuid
import math

from exams.models.Exam import Exam
from exams.models.ExamGenerationSetting import ExamGenerationSetting
from exams.models.ExamVersion import ExamVersion
from exams.models.ExamQuestionOrder import ExamQuestionOrder
from exams.models.StudentExamRegistration import StudentExamRegistration
from exams.models.ExamTargetScope import ExamTargetScope
from exams.models.ExamModelRegionAssignment import ExamModelRegionAssignment
from exams.serializers.Exam import ExamSerializer
from bank.models.Question import Question
from bank.models.Answer import Answer
from bank.utils.bloom import (
    normalize_bloom_level,
    get_bloom_percentage_from_blueprint,
    build_default_bloom_distribution,
)
from django.db.models import Q
from academic.models.universities.UniversityLesson import UniversityLesson as Lesson
from academic.models.universities.UniversityUnit import UniversityUnit as Unit
from academic.models.schools.SchoolLesson import SchoolLesson
from academic.models.schools.SchoolUnit import SchoolUnit
from academic.models.institutes.InstituteLesson import InstituteLesson

class ExamCreateMVS(AllMVS):
    """
    Dedicated ModelViewSet for Exam Creation Wizard.
    Endpoint: /api/exams/exam-create/
    Used by: ExamCreateView.vue
    """
    queryset = Exam.objects.select_related('subject', 'year', 'examSchedule').prefetch_related('versions')
    serializer_class = ExamSerializer

    @staticmethod
    def _build_unit_q(unit_ids, inst_type=None):
        """Match questions belonging to unit_ids across school/institute/university lesson FKs."""
        if inst_type == 'school':
            return Q(school_lesson__unit_id__in=unit_ids) | Q(lesson__unit_id__in=unit_ids)
        if inst_type == 'institute':
            return Q(institute_lesson__unit_id__in=unit_ids) | Q(lesson__unit_id__in=unit_ids)
        if inst_type == 'university':
            return Q(lesson__unit_id__in=unit_ids)
        return (
            Q(school_lesson__unit_id__in=unit_ids) |
            Q(institute_lesson__unit_id__in=unit_ids) |
            Q(lesson__unit_id__in=unit_ids)
        )

    @staticmethod
    def _build_subject_q(subject_id, inst_type=None, class_track_id=None):
        """Match questions for a subject across school, university, and institute hierarchies."""
        if inst_type == 'school':
            if class_track_id:
                return (
                    Q(school_lesson__unit__class_subject__class_track_id=class_track_id) & (
                        Q(school_lesson__unit__class_subject__subject_id=subject_id) |
                        Q(school_lesson__unit__class_subject__school_subject_id=subject_id)
                    )
                ) | (
                    Q(lesson__unit__class_subject__class_track_id=class_track_id) & (
                        Q(lesson__unit__class_subject__subject_id=subject_id) |
                        Q(lesson__unit__class_subject__school_subject_id=subject_id)
                    )
                )
            return (
                Q(school_lesson__unit__class_subject__subject_id=subject_id) |
                Q(school_lesson__unit__class_subject__school_subject_id=subject_id) |
                Q(school_lesson__unit__school_subject_id=subject_id) |
                Q(school_lesson__school_subject_id=subject_id) |
                Q(lesson__unit__class_subject__subject_id=subject_id) |
                Q(lesson__unit__class_subject__school_subject_id=subject_id) |
                Q(lesson__unit__school_subject_id=subject_id) |
                Q(lesson__subject_id=subject_id)
            )
        if inst_type == 'university':
            return (
                Q(lesson__unit__semester_subject__fk_subject_id=subject_id) |
                Q(lesson__subject_id=subject_id)
            )
        if inst_type == 'institute':
            return (
                Q(institute_lesson__unit__subject_id=subject_id) |
                Q(institute_lesson__subject_id=subject_id) |
                Q(lesson__subject_id=subject_id)
            )
        return (
            Q(school_lesson__unit__class_subject__subject_id=subject_id) |
            Q(school_lesson__unit__class_subject__school_subject_id=subject_id) |
            Q(school_lesson__unit__school_subject_id=subject_id) |
            Q(school_lesson__school_subject_id=subject_id) |
            Q(lesson__unit__class_subject__subject_id=subject_id) |
            Q(lesson__unit__class_subject__school_subject_id=subject_id) |
            Q(lesson__unit__school_subject_id=subject_id) |
            Q(lesson__unit__semester_subject__fk_subject_id=subject_id) |
            Q(institute_lesson__subject_id=subject_id) |
            Q(lesson__subject_id=subject_id)
        )

    @staticmethod
    def _get_question_lesson_and_unit(q):
        """Resolve (lesson, unit) respecting school_lesson / institute_lesson / lesson."""
        lesson_obj = (
            getattr(q, 'target_lesson', None)
            or getattr(q, 'school_lesson', None)
            or getattr(q, 'institute_lesson', None)
            or getattr(q, 'lesson', None)
        )
        unit_obj = getattr(lesson_obj, 'unit', None) if lesson_obj else None
        return lesson_obj, unit_obj

    # ═══════════════════════════════════════════════════════════
    # Helper: Build base candidate queryset with exclusions
    # ═══════════════════════════════════════════════════════════
    def _build_candidate_qs(self, data, blueprint):
        """Build the base candidate questions queryset with all filters applied."""
        subject_id = data.get('subject') or data.get('subjectId')
        inst_type = data.get('institution_type')
        semester_subject_id = data.get('semesterSubject') or data.get('semesterSubjectId')
        institute_subject_id = data.get('instituteSubject') or data.get('instituteSubjectId')
        class_track_id = data.get('classTrack') or data.get('classTrackId')
        active_unit_ids = [u.get('id') for u in blueprint.get('units', []) if u.get('percentage', 0) > 0]

        candidate_qs = Question.objects.filter(
            status__in=['معتمد', 'approved'],
            source_origin=Question.SourceOriginChoices.BANK,
            is_deleted=False
        )

        if inst_type and inst_type != 'all':
            candidate_qs = candidate_qs.filter(institution_type=inst_type)

        if active_unit_ids:
            candidate_qs = candidate_qs.filter(self._build_unit_q(active_unit_ids, inst_type))
        elif semester_subject_id:
            candidate_qs = candidate_qs.filter(lesson__unit__semester_subject_id=semester_subject_id)
        elif institute_subject_id:
            candidate_qs = candidate_qs.filter(
                Q(institute_lesson__subject_id=institute_subject_id) |
                Q(institute_lesson__unit__subject_id=institute_subject_id) |
                Q(lesson__subject_id=institute_subject_id)
            )
        elif subject_id:
            candidate_qs = candidate_qs.filter(
                self._build_subject_q(subject_id, inst_type=inst_type, class_track_id=class_track_id)
            )

        # Exclude questions from omitted/dropped curriculum units and lessons
        year_id = data.get('year') or data.get('yearId')
        if not year_id:
            from academic.models.common.AcademicYear import AcademicYear
            curr_year = AcademicYear.objects.filter(is_current=True, is_deleted=False).first() or AcademicYear.objects.filter(is_active=True, is_deleted=False).first()
            if curr_year:
                year_id = curr_year.id

        if year_id:
            from exams.models.CurriculumExclusion import CurriculumExclusion
            excl_qs = CurriculumExclusion.objects.filter(
                academic_year_id=year_id,
                is_active=True,
                is_deleted=False
            )
            if inst_type and inst_type != 'all':
                excl_qs = excl_qs.filter(institution_type=inst_type)
            
            # Exclude university, school, and institute omitted units/lessons
            ex_univ_units = list(excl_qs.filter(exclusion_type='unit', unit__isnull=False).values_list('unit_id', flat=True))
            ex_univ_lessons = list(excl_qs.filter(exclusion_type='lesson', lesson__isnull=False).values_list('lesson_id', flat=True))
            if ex_univ_units:
                ex_univ_lessons.extend(list(Lesson.objects.filter(unit_id__in=ex_univ_units).values_list('id', flat=True)))
                candidate_qs = candidate_qs.exclude(lesson__unit_id__in=ex_univ_units)
            if ex_univ_lessons:
                candidate_qs = candidate_qs.exclude(lesson_id__in=ex_univ_lessons)

            ex_school_units = list(excl_qs.filter(exclusion_type='unit', school_unit__isnull=False).values_list('school_unit_id', flat=True))
            ex_school_lessons = list(excl_qs.filter(exclusion_type='lesson', school_lesson__isnull=False).values_list('school_lesson_id', flat=True))
            if ex_school_units:
                from academic.models.schools.SchoolLesson import SchoolLesson
                ex_school_lessons.extend(list(SchoolLesson.objects.filter(unit_id__in=ex_school_units).values_list('id', flat=True)))
                candidate_qs = candidate_qs.exclude(school_lesson__unit_id__in=ex_school_units)
            if ex_school_lessons:
                candidate_qs = candidate_qs.exclude(school_lesson_id__in=ex_school_lessons)

            ex_inst_units = list(excl_qs.filter(exclusion_type='unit', institute_unit__isnull=False).values_list('institute_unit_id', flat=True))
            ex_inst_lessons = list(excl_qs.filter(exclusion_type='lesson', institute_lesson__isnull=False).values_list('institute_lesson_id', flat=True))
            if ex_inst_units:
                from academic.models.institutes.InstituteLesson import InstituteLesson
                ex_inst_lessons.extend(list(InstituteLesson.objects.filter(unit_id__in=ex_inst_units).values_list('id', flat=True)))
                candidate_qs = candidate_qs.exclude(institute_lesson__unit_id__in=ex_inst_units)
            if ex_inst_lessons:
                candidate_qs = candidate_qs.exclude(institute_lesson_id__in=ex_inst_lessons)

        # REQ-11: Filter for Deaf & Mute student group or specific Unit/Lesson objectives
        target_student_group = (data.get('target_student_group') or '').strip().lower()
        if target_student_group == 'deaf_mute':
            candidate_qs = candidate_qs.filter(
                Q(is_suitable_for_deaf_mute=True)
                | Q(school_objectives__is_suitable_for_deaf_mute=True)
            ).distinct()

        objective_ids = data.get('objective_ids') or data.get('school_objective_ids') or []
        if isinstance(objective_ids, (list, tuple)) and objective_ids:
            clean_obj_ids = [int(x) for x in objective_ids if str(x).isdigit()]
            if clean_obj_ids:
                candidate_qs = candidate_qs.filter(school_objectives__id__in=clean_obj_ids).distinct()

        # Exclude previously used questions if requested
        exclude_previously_used = data.get('exclude_previously_used', False)
        if exclude_previously_used and subject_id and year_id:
            used_question_ids = list(
                ExamQuestionOrder.objects.filter(
                    Q(examVersion__exam__school_subject_id=subject_id) | Q(examVersion__exam__subject_id=subject_id),
                    examVersion__exam__year_id=year_id,
                    is_deleted=False
                ).values_list('question_id', flat=True).distinct()
            )
            if used_question_ids:
                candidate_qs = candidate_qs.exclude(id__in=used_question_ids)

        return candidate_qs, year_id

    # ═══════════════════════════════════════════════════════════
    # Helper: Resolve subject_id from various sources
    # ═══════════════════════════════════════════════════════════
    def _resolve_subject_id(self, data, blueprint):
        """Resolve the actual subject_id from the request data."""
        subject_id = data.get('subject') or data.get('subjectId')
        inst_type = data.get('institution_type') or 'school'
        semester_subject_id = data.get('semesterSubject') or data.get('semesterSubjectId')
        institute_subject_id = data.get('instituteSubject') or data.get('instituteSubjectId')
        schedule_id = data.get('examSchedule') or data.get('examScheduleId')

        # Resolve from institute subject
        if inst_type == 'institute' and institute_subject_id:
            from academic.models.institutes.InstituteSubject import InstituteSubject
            from academic.models.universities.UniversitySubject import UniversitySubject as Subject
            try:
                inst_sub = InstituteSubject.objects.get(id=institute_subject_id)
                sub_match = Subject.objects.filter(name_ar=inst_sub.name_ar).first()
                if not sub_match:
                    sub_match = Subject.objects.create(
                        name_ar=inst_sub.name_ar,
                        name_en=inst_sub.name_en or inst_sub.name_ar,
                        subject_code=inst_sub.subject_code or f"INST_{inst_sub.id}"
                    )
                subject_id = sub_match.id
            except Exception:
                pass

        # Resolve from semester subject
        if not subject_id and semester_subject_id:
            from academic.models.universities.UniversitySemesterSubject import UniversitySemesterSubject as SemesterSubject
            try:
                ss = SemesterSubject.objects.get(id=semester_subject_id)
                subject_id = ss.fk_subject_id
            except Exception:
                pass

        # Resolve from schedule
        if schedule_id:
            from exams.models.ExamSchedule import ExamSchedule
            try:
                esch = ExamSchedule.objects.get(id=schedule_id)
                resolved_sub_id = getattr(esch, 'school_subject_id', None) or getattr(esch, 'subject_id', None)
                if not subject_id and resolved_sub_id:
                    subject_id = resolved_sub_id
            except Exception:
                pass

        # Resolve from active units in blueprint
        active_unit_ids = [u.get('id') for u in blueprint.get('units', []) if u.get('percentage', 0) > 0]
        if not subject_id and active_unit_ids:
            inst_type = data.get('institution_type')
            if inst_type == 'school':
                su = SchoolUnit.objects.filter(id__in=active_unit_ids).select_related('class_subject').first()
                if su:
                    if su.class_subject_id and su.class_subject:
                        subject_id = su.class_subject.subject_id or su.class_subject.school_subject_id
                    elif getattr(su, 'school_subject_id', None):
                        subject_id = su.school_subject_id
            if not subject_id:
                u = Unit.objects.filter(id__in=active_unit_ids).select_related('class_subject', 'semester_subject').first()
                if u:
                    if u.class_subject_id and u.class_subject:
                        subject_id = u.class_subject.subject_id
                    elif u.semester_subject_id and u.semester_subject:
                        subject_id = u.semester_subject.fk_subject_id
                    elif getattr(u, 'subject_id', None):
                        subject_id = u.subject_id

        return subject_id

    # ═══════════════════════════════════════════════════════════
    # Helper: Resolve year_id
    # ═══════════════════════════════════════════════════════════
    def _resolve_year_id(self, data):
        """Resolve the academic year_id."""
        year_id = data.get('year') or data.get('yearId')
        schedule_id = data.get('examSchedule') or data.get('examScheduleId')

        if schedule_id and not year_id:
            from exams.models.ExamSchedule import ExamSchedule
            try:
                esch = ExamSchedule.objects.get(id=schedule_id)
                resolved_year_id = getattr(esch, 'academic_year_id', None) or getattr(esch, 'year_id', None)
                if resolved_year_id:
                    year_id = resolved_year_id
            except Exception:
                pass

        if not year_id:
            from academic.models.common.AcademicYear import AcademicYear
            curr_year = (
                AcademicYear.objects.filter(is_current=True, is_deleted=False).first() or
                AcademicYear.objects.filter(is_active=True, is_deleted=False).first() or
                AcademicYear.objects.filter(is_deleted=False).first()
            )
            if not curr_year:
                curr_year, _ = AcademicYear.objects.get_or_create(
                    gregorian_year="2025-2026",
                    defaults={"hijri_year": "1447", "is_active": True, "is_current": True}
                )
            if curr_year:
                year_id = curr_year.id

        return year_id

    # ═══════════════════════════════════════════════════════════
    # Helper: Normalize scope & region assignment entries
    # ═══════════════════════════════════════════════════════════
    def _normalize_scope_entry(self, entry, default_level):
        scope_level = entry.get('scope_level', default_level)
        gov_id = entry.get('governorate_id') or entry.get('governorate')
        dir_id = entry.get('directorate_id') or entry.get('directorate')
        org_id = entry.get('organization_id') or entry.get('organization')
        center_id = entry.get('exam_center_id') or entry.get('exam_center')
        country_id = entry.get('country_id') or entry.get('country')
        region_id = entry.get('region_id') or entry.get('region')

        try:
            from OpenSoftCoreV41.common.models.Branch import Organization
            from OpenSoftCoreV41.common.models.Directorate import Directorate
            from OpenSoftCoreV41.common.models.Governorate import Governorate

            if scope_level == 'directorate' and dir_id:
                if not Directorate.objects.filter(id=dir_id).exists():
                    org = Organization.objects.filter(id=dir_id).first()
                    if org:
                        org_id = org.id
                        dir_id = org.fk_directorate_id
                        if not gov_id:
                            gov_id = org.fk_governorate_id
            elif scope_level == 'governorate' and gov_id:
                if not Governorate.objects.filter(id=gov_id).exists():
                    org = Organization.objects.filter(id=gov_id).first()
                    if org:
                        org_id = org.id
                        gov_id = org.fk_governorate_id
        except Exception:
            pass

        return {
            'scope_level': scope_level,
            'country_id': country_id,
            'governorate_id': gov_id,
            'directorate_id': dir_id,
            'region_id': region_id,
            'organization_id': org_id,
            'exam_center_id': center_id,
        }


    # ═══════════════════════════════════════════════════════════
    # Helper: Select questions by difficulty distribution
    # ═══════════════════════════════════════════════════════════
    def _select_questions_by_difficulty(self, candidate_questions, questions_count, difficulty_dist):
        """
        Select questions matching a specific difficulty distribution.
        difficulty_dist: {'easy': 60, 'medium': 30, 'hard': 10}
        """
        easy_pct = difficulty_dist.get('easy', 0)
        medium_pct = difficulty_dist.get('medium', 0)
        hard_pct = difficulty_dist.get('hard', 0)

        easy_req = round(questions_count * easy_pct / 100)
        medium_req = round(questions_count * medium_pct / 100)
        hard_req = round(questions_count * hard_pct / 100)

        # Adjust rounding
        total_req = easy_req + medium_req + hard_req
        if total_req < questions_count:
            medium_req += (questions_count - total_req)
        elif total_req > questions_count:
            medium_req -= (total_req - questions_count)

        easy_pool = [q for q in candidate_questions if q.difficulty == 1]
        medium_pool = [q for q in candidate_questions if q.difficulty == 2]
        hard_pool = [q for q in candidate_questions if q.difficulty == 3]

        random.shuffle(easy_pool)
        random.shuffle(medium_pool)
        random.shuffle(hard_pool)

        selected = []
        selected.extend(easy_pool[:easy_req])
        selected.extend(medium_pool[:medium_req])
        selected.extend(hard_pool[:hard_req])

        # Fill shortage from any pool
        if len(selected) < questions_count:
            remaining_pool = [q for q in candidate_questions if q not in selected]
            random.shuffle(remaining_pool)
            selected.extend(remaining_pool[:questions_count - len(selected)])

        return selected

    def _select_questions_by_units_and_difficulty(self, candidate_questions, questions_count, difficulty_dist, group_units=None, group_types=None):
        """
        Select questions matching group's specific question types, unit distribution, and difficulty profile.
        """
        # If question types are specified with percentages > 0, partition by types first
        active_types = [t for t in (group_types or []) if t.get('percentage', 0) > 0]
        if active_types and len(active_types) > 0:
            type_allocations = []
            total_type_cnt = 0
            for t in active_types:
                pct = t.get('percentage', 0)
                cnt = round(questions_count * pct / 100)
                t_val = t.get('value') or t.get('id')
                type_allocations.append({'type_val': t_val, 'count': cnt})
                total_type_cnt += cnt

            # Adjust rounding
            if total_type_cnt < questions_count and type_allocations:
                type_allocations[0]['count'] += (questions_count - total_type_cnt)
            elif total_type_cnt > questions_count and type_allocations:
                diff = total_type_cnt - questions_count
                for a in type_allocations:
                    if a['count'] >= diff:
                        a['count'] -= diff
                        break

            selected = []
            selected_ids = set()

            for a in type_allocations:
                t_val = a['type_val']
                needed = a['count']
                if needed <= 0:
                    continue
                type_pool = [q for q in candidate_questions if self._match_question_type(q, t_val) and q.id not in selected_ids]
                # Apply unit and difficulty selection on this type pool
                chosen = self._select_questions_by_units_and_difficulty(
                    type_pool, needed, difficulty_dist, group_units=group_units, group_types=None
                )
                for q in chosen:
                    if q.id not in selected_ids:
                        selected.append(q)
                        selected_ids.add(q.id)

            # Fill any remaining shortage from overall pool
            if len(selected) < questions_count:
                remaining = [q for q in candidate_questions if q.id not in selected_ids]
                needed = questions_count - len(selected)
                filler = self._select_questions_by_difficulty(remaining, needed, difficulty_dist)
                for q in filler:
                    if len(selected) >= questions_count:
                        break
                    if q.id not in selected_ids:
                        selected.append(q)
                        selected_ids.add(q.id)

            return selected

        if not group_units:
            return self._select_questions_by_difficulty(candidate_questions, questions_count, difficulty_dist)

        active_units = [u for u in group_units if u.get('percentage', 0) > 0 and not u.get('isExcluded', False)]
        if not active_units:
            return self._select_questions_by_difficulty(candidate_questions, questions_count, difficulty_dist)

        allocated = []
        total_allocated = 0
        for u in active_units:
            pct = u.get('percentage', 0)
            cnt = round(questions_count * pct / 100)
            allocated.append({'unit_id': u.get('id'), 'count': cnt})
            total_allocated += cnt

        # Adjust rounding difference
        if total_allocated < questions_count and allocated:
            allocated[0]['count'] += (questions_count - total_allocated)
        elif total_allocated > questions_count and allocated:
            diff = total_allocated - questions_count
            for a in allocated:
                if a['count'] >= diff:
                    a['count'] -= diff
                    break

        unit_questions_map = {}
        for q in candidate_questions:
            _, u_obj = self._get_question_lesson_and_unit(q)
            uid = getattr(u_obj, 'id', None)
            if uid:
                unit_questions_map.setdefault(uid, []).append(q)

        selected = []
        selected_ids = set()

        for a in allocated:
            u_pool = unit_questions_map.get(a['unit_id'], [])
            if not u_pool or a['count'] <= 0:
                continue
            u_selected = self._select_questions_by_difficulty(u_pool, a['count'], difficulty_dist)
            for q in u_selected:
                if q.id not in selected_ids:
                    selected.append(q)
                    selected_ids.add(q.id)

        # Fill any remaining shortage from overall candidate pool
        if len(selected) < questions_count:
            remaining = [q for q in candidate_questions if q.id not in selected_ids]
            needed = questions_count - len(selected)
            filler = self._select_questions_by_difficulty(remaining, needed, difficulty_dist)
            for q in filler:
                if len(selected) >= questions_count:
                    break
                if q.id not in selected_ids:
                    selected.append(q)
                    selected_ids.add(q.id)

        return selected

    def _match_question_type(self, q, type_val):
        """Matches a question to a blueprint question type identifier."""
        t = str(getattr(q, 'questionType', '') or '').lower()
        type_val = str(type_val or '').lower()
        if type_val in ['single_choice', 'mcq', 'single choice']:
            return 'single' in t or ('mcq' in t and 'multiple' not in t) or 'فردي' in t or (not t and hasattr(q, 'options') and q.options.count() > 1)
        elif type_val in ['true_false', 'tf', 'true/false']:
            return 'true' in t or 'false' in t or 'صواب' in t or 'صح' in t or 'خطأ' in t
        elif type_val in ['multiple_choice', 'multiple choice']:
            return 'multiple' in t or 'متعدد' in t
        elif type_val in ['essay']:
            return 'essay' in t or 'مقالي' in t or 'إنشائي' in t
        elif type_val in ['fill_blanks', 'fill in the blanks']:
            return 'blank' in t or 'فراغ' in t or 'إكمال' in t
        elif type_val in ['matching']:
            return 'match' in t or 'توصيل' in t or 'مطابقة' in t or 'مزاوجة' in t
        elif type_val in ['ordering']:
            return 'order' in t or 'ترتيب' in t
        return type_val in t

    def _is_tf(self, q):
        return self._match_question_type(q, 'true_false')

    def _is_mcq(self, q):
        return self._match_question_type(q, 'single_choice') or self._match_question_type(q, 'multiple_choice')

    def _is_essay(self, q):
        return self._match_question_type(q, 'essay')

    def _resolve_question_mark(self, q, types_list):
        if types_list:
            for t in types_list:
                t_val = t.get('value') or t.get('id')
                if self._match_question_type(q, t_val):
                    m = t.get('mark')
                    if m is not None:
                        try:
                            return float(m)
                        except (ValueError, TypeError):
                            pass
        return float(getattr(q, 'defaultMark', None) or 1.0)

    def _assign_exact_question_marks(self, ordered_questions, types_list, total_marks):
        """Returns exact per-question marks (integer hundredths) summing to allocatedMarks/total_marks."""
        marks = [self._resolve_question_mark(q, types_list) for q in ordered_questions]
        if not ordered_questions or not types_list:
            return marks
        # Apply per-type exact allocatedMarks distribution (max 0.01 spread across questions)
        matched_indices = set()
        for t in types_list:
            alloc = t.get('allocatedMarks')
            if alloc is None:
                continue
            try:
                type_cents = int(round(float(alloc) * 100))
            except (ValueError, TypeError):
                continue
            t_val = t.get('value') or t.get('id')
            idxs = [i for i, q in enumerate(ordered_questions) if i not in matched_indices and self._match_question_type(q, t_val)]
            if not idxs:
                continue
            base_c = type_cents // len(idxs)
            rem_c = type_cents - base_c * len(idxs)
            for pos, i in enumerate(idxs):
                marks[i] = (base_c + (1 if pos < rem_c else 0)) / 100.0
                matched_indices.add(i)
        # Safety pass: if caller requested total_marks and rounding drifted by cents, absorb fairly
        try:
            target_cents = int(round(float(total_marks) * 100))
        except (ValueError, TypeError):
            return marks
        cur_cents = sum(int(round(m * 100)) for m in marks)
        diff = target_cents - cur_cents
        if 0 < abs(diff) <= len(marks) and not matched_indices:
            step = 1 if diff > 0 else -1
            for k in range(abs(diff)):
                idx = k % len(marks)
                if marks[idx] * 100 + step >= 1:
                    marks[idx] = round((round(marks[idx] * 100) + step) / 100.0, 2)
        return marks

    def _order_questions_by_section(self, questions):
        """
        Groups questions by ministerial academic sections:
        Part 1: True / False (صح وخطأ)
        Part 2: Multiple Choice / Single Choice (اختيار من متعدد)
        Part 3: Other Objective Questions (Matching, Ordering, Fill in Blanks)
        Part 4: Essay Questions (الأسئلة المقالية)
        Shuffles questions within each section independently to maintain 100% synchronization
        with OMR bubble sheet layouts and academic best practices.
        """
        tf_list = [q for q in questions if self._is_tf(q)]
        mcq_list = [q for q in questions if not self._is_tf(q) and self._is_mcq(q)]
        essay_list = [q for q in questions if not self._is_tf(q) and not self._is_mcq(q) and self._is_essay(q)]
        other_list = [q for q in questions if q not in tf_list and q not in mcq_list and q not in essay_list]

        random.shuffle(tf_list)
        random.shuffle(mcq_list)
        random.shuffle(other_list)
        random.shuffle(essay_list)

        return tf_list + mcq_list + other_list + essay_list

    # ═══════════════════════════════════════════════════════════
    # Helper: Serialize Question for Interactive Staging
    # ═══════════════════════════════════════════════════════════
    def _serialize_question_for_staging(self, q, order_index=1, mark=1.0, shuffle_options=False):
        """Serialize a Question model instance into a rich dictionary for interactive staging."""
        options_data = []
        try:
            raw_options = [opt for opt in q.options.all() if not getattr(opt, 'is_deleted', False)]
            if shuffle_options and len(raw_options) > 1:
                q_type = (q.questionType or '').lower()
                # Do not shuffle True/False options so standard ordering is preserved
                if 'true' not in q_type and 'صح' not in q_type:
                    raw_options = list(raw_options)
                    random.shuffle(raw_options)
                else:
                    raw_options.sort(key=lambda o: getattr(o, 'order_index', 0) if getattr(o, 'order_index', None) is not None else 0)
            else:
                raw_options.sort(key=lambda o: getattr(o, 'order_index', 0) if getattr(o, 'order_index', None) is not None else 0)

            for idx, opt in enumerate(raw_options):
                opt_img = None
                try:
                    if opt.image:
                        opt_img = opt.image.url
                except Exception:
                    opt_img = None

                options_data.append({
                    "id": opt.id,
                    "text": opt.text or '',
                    "isTrue": bool(opt.isTrue),
                    "image": opt_img,
                    "latex": getattr(opt, 'latex', None),
                    "order_index": idx
                })
        except Exception:
            options_data = []

        lesson_obj, unit_obj = self._get_question_lesson_and_unit(q)
        unit_name = getattr(unit_obj, 'name_ar', str(unit_obj)) if unit_obj else 'عام'
        unit_id = getattr(unit_obj, 'id', None)
        lesson_name = getattr(lesson_obj, 'name_ar', str(lesson_obj)) if lesson_obj else 'عام'
        lesson_id = getattr(lesson_obj, 'id', None)

        q_img = None
        try:
            if q.image:
                q_img = q.image.url
        except Exception:
            q_img = None

        return {
            "id": q.id,
            "orderIndex": order_index,
            "content": q.content or '',
            "image": q_img,
            "questionType": q.questionType or 'Single Choice',
            "difficulty": q.difficulty if q.difficulty is not None else 2,
            "bloomLevel": q.bloomLevel or 'تطبيق',
            "assignedMark": round(float(mark), 2),
            "unitId": unit_id,
            "unitName": unit_name,
            "lessonId": lesson_id,
            "lessonName": lesson_name,
            "options": options_data,
            "isTrue": bool(getattr(q, 'isTrue', False)),
            "answerText": getattr(q, 'answerText', None),
        }

    # (Legacy duplicated _auto_register_students removed — all exam seating delegates
    #  to exams.services.exam_registration_service.register_students_for_exam)

    # ═══════════════════════════════════════════════════════════
    # CHECK SHORTAGE
    # ═══════════════════════════════════════════════════════════
    @action(detail=False, methods=['post'], url_path='bank-availability')
    def bank_availability(self, request):
        """Return exact approved question counts per unit, difficulty, type, and Bloom level."""
        from exams.services.bank_availability_service import compute_bank_availability

        data = request.data or {}
        # Always build subject-wide queryset first (ignore units in blueprint so unit totals stay accurate).
        subject_data = dict(data)
        base_bp = dict(data.get('blueprint') or {})
        base_bp['units'] = []
        candidate_qs, _ = self._build_candidate_qs(subject_data, base_bp)
        candidate_qs = candidate_qs.select_related('school_lesson', 'institute_lesson', 'lesson').only(
            'id', 'questionType', 'difficulty', 'bloomLevel',
            'school_lesson__unit_id', 'institute_lesson__unit_id', 'lesson__unit_id',
        )
        if 'selected_unit_ids' in data and data.get('selected_unit_ids') is not None:
            selected_unit_ids = list(data.get('selected_unit_ids'))
        else:
            bp_units = (data.get('blueprint') or {}).get('units') or []
            if bp_units:
                selected_unit_ids = [
                    u.get('id') for u in bp_units
                    if (u.get('count') or 0) > 0 or (u.get('percentage') or 0) > 0
                ]
            else:
                selected_unit_ids = None
        availability = compute_bank_availability(
            candidate_qs,
            selected_unit_ids=selected_unit_ids,
            institution_type=data.get('institution_type'),
        )
        return Response({'success': True, **availability})

    @action(detail=False, methods=['post'], url_path='check-shortage')
    def check_shortage(self, request):
        """
        Check if there are enough approved questions in the database
        matching the blueprint constraints.
        """
        data = request.data
        questions_count = int(data.get('questionsCount', 40))
        blueprint = data.get('blueprint', {})

        candidate_qs, year_id = self._build_candidate_qs(data, blueprint)
        candidate_questions = list(candidate_qs)
        total_avail = len(candidate_questions)

        # Requirements for all Question Types
        types_bp = blueprint.get('types', [])
        types_breakdown = {}
        for t in types_bp:
            t_key = t.get('value') or t.get('id')
            t_pct = t.get('percentage', 0)
            req = round(questions_count * t_pct / 100)
            avail = sum(1 for q in candidate_questions if self._match_question_type(q, t_key))
            types_breakdown[t_key] = {
                'required': req,
                'available': avail,
                'missing': max(0, req - avail),
                'name': t.get('name', t_key)
            }

        mcq_req = types_breakdown.get('single_choice', {}).get('required', 0) or types_breakdown.get('mcq', {}).get('required', 0)
        tf_req = types_breakdown.get('true_false', {}).get('required', 0) or types_breakdown.get('tf', {}).get('required', 0)
        mcq_avail = types_breakdown.get('single_choice', {}).get('available', 0) or types_breakdown.get('mcq', {}).get('available', 0)
        tf_avail = types_breakdown.get('true_false', {}).get('available', 0) or types_breakdown.get('tf', {}).get('available', 0)

        diff_bp = blueprint.get('difficulty', [])
        easy_pct = next((d.get('percentage', 0) for d in diff_bp if d.get('name') == 'سهل'), 0)
        med_pct = next((d.get('percentage', 0) for d in diff_bp if d.get('name') == 'متوسط'), 0)
        hard_pct = next((d.get('percentage', 0) for d in diff_bp if d.get('name') == 'صعب'), 0)

        easy_req = round(questions_count * easy_pct / 100)
        med_req = round(questions_count * med_pct / 100)
        hard_req = round(questions_count * hard_pct / 100)

        easy_avail = sum(1 for q in candidate_questions if q.difficulty == 1)
        med_avail = sum(1 for q in candidate_questions if q.difficulty == 2)
        hard_avail = sum(1 for q in candidate_questions if q.difficulty == 3)

        # Check model groups availability for advanced mode
        models_mode = data.get('models_mode', 'uniform')
        model_groups = data.get('model_groups', [])
        groups_shortage = []

        if models_mode == 'advanced' and model_groups:
            for idx, group in enumerate(model_groups):
                g_dist = group.get('difficulty_distribution', {})
                g_easy_req = round(questions_count * g_dist.get('easy', 0) / 100)
                g_med_req = round(questions_count * g_dist.get('medium', 0) / 100)
                g_hard_req = round(questions_count * g_dist.get('hard', 0) / 100)
                
                g_shortage = {
                    'group_index': idx,
                    'difficulty_profile': group.get('difficulty_profile', 'mixed'),
                    'easy': {'required': g_easy_req, 'available': easy_avail, 'missing': max(0, g_easy_req - easy_avail)},
                    'medium': {'required': g_med_req, 'available': med_avail, 'missing': max(0, g_med_req - med_avail)},
                    'hard': {'required': g_hard_req, 'available': hard_avail, 'missing': max(0, g_hard_req - hard_avail)},
                }
                groups_shortage.append(g_shortage)

        from exams.services.bank_availability_service import compute_honest_shortage_totals
        from exams.services.feasibility_validator import check_blueprint_feasibility

        overall_missing, estimate_missing, effective_coverage = compute_honest_shortage_totals(
            questions_count=questions_count,
            total_avail=total_avail,
            types_breakdown=types_breakdown,
            diff_entries=[
                {"missing": max(0, easy_req - easy_avail)},
                {"missing": max(0, med_req - med_avail)},
                {"missing": max(0, hard_req - hard_avail)},
            ],
            groups_shortage=groups_shortage,
        )

        feasibility = check_blueprint_feasibility(
            questions=candidate_questions,
            questions_count=questions_count,
            blueprint=blueprint,
            bloom_enabled=bool(data.get('bloom_enabled', False)),
            institution_type=data.get('institution_type'),
            relax_difficulty=bool(data.get('relax_difficulty', False)),
        )
        if not feasibility['feasible'] and feasibility['shortfall'] > estimate_missing:
            estimate_missing = feasibility['shortfall']
            if questions_count > 0:
                effective_coverage = max(0, min(100, round(((questions_count - estimate_missing) / questions_count) * 100)))

        report = {
            "mcq": {"required": mcq_req, "available": mcq_avail, "missing": max(0, mcq_req - mcq_avail)},
            "tf": {"required": tf_req, "available": tf_avail, "missing": max(0, tf_req - tf_avail)},
            "typesBreakdown": types_breakdown,
            "easy": {"required": easy_req, "available": easy_avail, "missing": max(0, easy_req - easy_avail)},
            "medium": {"required": med_req, "available": med_avail, "missing": max(0, med_req - med_avail)},
            "hard": {"required": hard_req, "available": hard_avail, "missing": max(0, hard_req - hard_avail)},
            "overallMissing": overall_missing,
            "constraintShortageEstimate": estimate_missing,
            "totalMissing": estimate_missing,
            "coveragePercent": effective_coverage,
            "totalAvailable": total_avail,
            "totalRequired": questions_count,
            "groupsShortage": groups_shortage,
            "feasibility": feasibility,
        }

        any_type_missing = any(t.get('missing', 0) > 0 for t in types_breakdown.values())
        diff_missing = (report["easy"]["missing"] > 0 or report["medium"]["missing"] > 0 or report["hard"]["missing"] > 0)
        group_missing = any((g.get('easy', {}).get('missing', 0) > 0 or g.get('medium', {}).get('missing', 0) > 0 or g.get('hard', {}).get('missing', 0) > 0) for g in groups_shortage)

        has_shortage = bool(
            overall_missing > 0
            or any_type_missing
            or (diff_missing and not (feasibility.get('difficultyRelaxed') and feasibility.get('feasible')))
            or group_missing
            or not feasibility['feasible']
        )

        return Response({
            "success": True,
            "hasShortage": has_shortage,
            "report": report
        })

    @action(detail=False, methods=['post'], url_path='auto-adjust-blueprint')
    def auto_adjust_blueprint_action(self, request):
        from exams.services.feasibility_auto_adjust import auto_adjust_blueprint
        data = request.data
        blueprint = data.get('blueprint', {})
        questions_count = int(data.get('questionsCount', 0))
        candidate_qs, _ = self._build_candidate_qs(data, blueprint)
        result = auto_adjust_blueprint(
            questions=list(candidate_qs),
            questions_count=questions_count,
            blueprint=blueprint,
            bloom_enabled=bool(data.get('bloom_enabled', False)),
            institution_type=data.get('institution_type'),
        )
        return Response({"success": True, **result})

    # ═══════════════════════════════════════════════════════════
    # INTERACTIVE STAGING: Preview & Draft Selection (Step 4)
    # ═══════════════════════════════════════════════════════════
    @action(detail=False, methods=['post'], url_path='preview-staging')
    def preview_staging(self, request):
        """
        Generates an in-memory draft staging of all exam models and question selections
        WITHOUT persisting any Exam, ExamVersion, or ExamQuestionOrder records to the database.
        Allows interactive inspection, question swapping, reordering, and on-the-fly authoring.
        """
        data = request.data
        title = data.get('title') or 'اختبار جديد'
        inst_type = data.get('institution_type') or 'school'
        questions_count = int(data.get('questionsCount', 40))
        models_count = int(data.get('modelsCount', 4))
        blueprint = data.get('blueprint', {})
        bloom_enabled = bool(data.get('bloom_enabled', False))
        models_mode = data.get('models_mode', 'uniform')
        model_groups = data.get('model_groups', [])
        total_marks = float(data.get('total_marks') or data.get('totalMarks') or blueprint.get('total_marks') or 100.0)

        subject_id = self._resolve_subject_id(data, blueprint)
        year_id = self._resolve_year_id(data)

        if not subject_id or not year_id:
            missing_items = []
            if not subject_id:
                missing_items.append("المادة الدراسية / المقرر")
            if not year_id:
                missing_items.append("السنة الأكاديمية")
            return Response({
                "success": False,
                "message": f"يجب تحديد {' و '.join(missing_items)} للاختبار"
            }, status=status.HTTP_400_BAD_REQUEST)

        candidate_qs, _ = self._build_candidate_qs(data, blueprint)
        candidate_qs = candidate_qs.select_related('lesson__unit', 'school_lesson__unit', 'institute_lesson__unit').prefetch_related('options')
        candidate_questions = list(candidate_qs)

        if not candidate_questions:
            return Response({
                "success": False,
                "message": "لا يوجد أسئلة معتمدة مطابقة للمحددات المختارة في بنك الأسئلة"
            }, status=status.HTTP_400_BAD_REQUEST)

        if len(candidate_questions) < questions_count:
            return Response({
                "success": False,
                "hasShortage": True,
                "message": f"عجز في رصيد الأسئلة: رصيد الأسئلة المعتمدة المتاحة ({len(candidate_questions)} سؤالاً) أقل من العدد الإجمالي المطلوب للاختبار ({questions_count} سؤالاً). لا يمكن توليد اختبار بأسئلة ناقصة."
            }, status=status.HTTP_400_BAD_REQUEST)

        staged_versions = []

        if models_mode == 'advanced' and model_groups:
            version_letter_idx = 0
            for group_idx, group in enumerate(model_groups):
                group_count = int(group.get('count', 1))
                difficulty_profile = group.get('difficulty_profile', 'mixed')
                difficulty_dist = group.get('difficulty_distribution', {'easy': 30, 'medium': 50, 'hard': 20})
                group_name = group.get('name') or f"المجموعة {group_idx + 1}"
                group_variation = group.get('questions_variation', 'same_scrambled')

                effective_types = group.get('types') or blueprint.get('types')

                if group_variation == 'different_questions':
                    # Select independent question sets for each model in this group
                    used_in_group_ids = set()
                    for m in range(group_count):
                        version_code = chr(65 + version_letter_idx)
                        version_letter_idx += 1

                        available_pool = [q for q in candidate_questions if q.id not in used_in_group_ids]
                        if len(available_pool) >= questions_count:
                            model_questions = self._select_questions_by_units_and_difficulty(
                                available_pool, questions_count, difficulty_dist,
                                group_units=group.get('units'),
                                group_types=effective_types
                            )
                        else:
                            model_questions = self._select_questions_by_units_and_difficulty(
                                available_pool, len(available_pool), difficulty_dist,
                                group_units=group.get('units'),
                                group_types=effective_types
                            )
                            shortage = questions_count - len(model_questions)
                            if shortage > 0:
                                fallback_pool = [q for q in candidate_questions if q.id not in [x.id for x in model_questions]]
                                fallback_selected = self._select_questions_by_difficulty(fallback_pool, shortage, difficulty_dist)
                                model_questions.extend(fallback_selected)

                        used_in_group_ids.update(q.id for q in model_questions)

                        shuffled_questions = self._order_questions_by_section(model_questions)
                        serialized_questions = []

                        for idx, q in enumerate(shuffled_questions):
                            q_mark = self._resolve_question_mark(q, effective_types)
                            serialized_questions.append(
                                self._serialize_question_for_staging(q, order_index=idx + 1, mark=q_mark, shuffle_options=False)
                            )

                        staged_versions.append({
                            "versionCode": version_code,
                            "model_group_index": group_idx,
                            "group_name": group_name,
                            "difficulty_profile": difficulty_profile,
                            "difficulty_distribution": difficulty_dist,
                            "questions_variation": group_variation,
                            "questions": serialized_questions
                        })
                else:
                    # same_scrambled: All models share same question pool, shuffled questions + scrambled options
                    group_questions = self._select_questions_by_units_and_difficulty(
                        candidate_questions, questions_count, difficulty_dist,
                        group_units=group.get('units'),
                        group_types=effective_types
                    )

                    for m in range(group_count):
                        version_code = chr(65 + version_letter_idx)
                        version_letter_idx += 1

                        shuffled_questions = self._order_questions_by_section(group_questions)
                        serialized_questions = []

                        should_shuffle_options = (m > 0 or group_count > 1)
                        for idx, q in enumerate(shuffled_questions):
                            q_mark = self._resolve_question_mark(q, effective_types)
                            serialized_questions.append(
                                self._serialize_question_for_staging(
                                    q, order_index=idx + 1, mark=q_mark, shuffle_options=should_shuffle_options
                                )
                            )

                        staged_versions.append({
                            "versionCode": version_code,
                            "model_group_index": group_idx,
                            "group_name": group_name,
                            "difficulty_profile": difficulty_profile,
                            "difficulty_distribution": difficulty_dist,
                            "questions_variation": group_variation,
                            "questions": serialized_questions
                        })
        else:
            diff_dist = {
                'easy': next((d.get('percentage', 0) for d in blueprint.get('difficulty', []) if d.get('name') == 'سهل'), 30),
                'medium': next((d.get('percentage', 0) for d in blueprint.get('difficulty', []) if d.get('name') == 'متوسط'), 50),
                'hard': next((d.get('percentage', 0) for d in blueprint.get('difficulty', []) if d.get('name') == 'صعب'), 20),
            }
            effective_types = blueprint.get('types')
            uniform_variation = data.get('questions_variation', 'same_scrambled')

            if uniform_variation == 'different_questions':
                used_ids = set()
                for m in range(models_count):
                    version_code = chr(65 + m)
                    available_pool = [q for q in candidate_questions if q.id not in used_ids]
                    if len(available_pool) >= questions_count:
                        model_questions = self._select_questions_by_units_and_difficulty(
                            available_pool, questions_count, diff_dist,
                            group_units=blueprint.get('units'),
                            group_types=effective_types
                        )
                    else:
                        model_questions = self._select_questions_by_units_and_difficulty(
                            available_pool, len(available_pool), diff_dist,
                            group_units=blueprint.get('units'),
                            group_types=effective_types
                        )
                        shortage = questions_count - len(model_questions)
                        if shortage > 0:
                            fallback_pool = [q for q in candidate_questions if q.id not in [x.id for x in model_questions]]
                            fallback_selected = self._select_questions_by_difficulty(fallback_pool, shortage, diff_dist)
                            model_questions.extend(fallback_selected)

                    used_ids.update(q.id for q in model_questions)

                    shuffled_questions = self._order_questions_by_section(model_questions)
                    serialized_questions = []

                    for idx, q in enumerate(shuffled_questions):
                        q_mark = self._resolve_question_mark(q, effective_types)
                        serialized_questions.append(
                            self._serialize_question_for_staging(q, order_index=idx + 1, mark=q_mark, shuffle_options=False)
                        )

                    staged_versions.append({
                        "versionCode": version_code,
                        "model_group_index": 0,
                        "group_name": "المجموعة 1",
                        "difficulty_profile": 'mixed',
                        "difficulty_distribution": diff_dist,
                        "questions_variation": uniform_variation,
                        "questions": serialized_questions
                    })
            else:
                selected_questions = self._select_questions_by_units_and_difficulty(
                    candidate_questions, questions_count, diff_dist,
                    group_units=blueprint.get('units'),
                    group_types=effective_types
                )

                for m in range(models_count):
                    version_code = chr(65 + m)
                    shuffled_questions = self._order_questions_by_section(selected_questions)
                    serialized_questions = []

                    should_shuffle_options = (m > 0 or models_count > 1)
                    for idx, q in enumerate(shuffled_questions):
                        q_mark = self._resolve_question_mark(q, effective_types)
                        serialized_questions.append(
                            self._serialize_question_for_staging(q, order_index=idx + 1, mark=q_mark, shuffle_options=should_shuffle_options)
                        )

                    staged_versions.append({
                        "versionCode": version_code,
                        "model_group_index": 0,
                        "group_name": "المجموعة 1",
                        "difficulty_profile": 'mixed',
                        "difficulty_distribution": diff_dist,
                        "questions_variation": uniform_variation,
                        "questions": serialized_questions
                    })

        return Response({
            "success": True,
            "message": "تم إعداد المسودة التفاعلية للنماذج بنجاح",
            "title": title,
            "total_marks": total_marks,
            "models_mode": models_mode,
            "models": staged_versions,
            "versions": staged_versions
        })

    # ═══════════════════════════════════════════════════════════
    # FIND REPLACEMENT QUESTION FROM BANK
    # ═══════════════════════════════════════════════════════════
    @action(detail=False, methods=['post'], url_path='find-replacement')
    def find_replacement(self, request):
        """
        Finds approved candidate replacement questions from the bank
        matching the specific unit, difficulty, bloom level, and question type,
        excluding question IDs already in use in the current staging.
        """
        data = request.data
        subject_id = data.get('subjectId') or data.get('subject')
        semester_subject_id = data.get('semesterSubjectId') or data.get('semesterSubject')
        institute_subject_id = data.get('instituteSubjectId') or data.get('instituteSubject')
        inst_type = data.get('institution_type') or 'school'
        unit_id = data.get('unitId')
        lesson_id = data.get('lessonId')
        scope = data.get('scope', 'lesson')  # 'lesson', 'unit', 'all'
        difficulty = data.get('difficulty')
        bloom_level = normalize_bloom_level(data.get('bloomLevel'))
        q_type = data.get('questionType')
        exclude_ids = data.get('excludeIds', [])
        search_query = data.get('searchQuery', '').strip()
        limit = int(data.get('limit', 15))

        qs = Question.objects.filter(
            status__in=['معتمد', 'approved'],
            source_origin=Question.SourceOriginChoices.BANK,
            is_deleted=False,
        ).select_related('lesson__unit', 'school_lesson__unit', 'institute_lesson__unit').prefetch_related('options')

        if inst_type and inst_type != 'all':
            qs = qs.filter(institution_type=inst_type)

        if scope == 'lesson' and lesson_id:
            if inst_type == 'school':
                qs = qs.filter(Q(school_lesson_id=lesson_id) | Q(lesson_id=lesson_id))
            elif inst_type == 'institute':
                qs = qs.filter(Q(institute_lesson_id=lesson_id) | Q(lesson_id=lesson_id))
            else:
                qs = qs.filter(lesson_id=lesson_id)
        elif ((scope == 'unit' or not scope) and unit_id) or (unit_id and scope != 'all'):
            qs = qs.filter(self._build_unit_q([unit_id], inst_type))
        elif semester_subject_id:
            qs = qs.filter(lesson__unit__semester_subject_id=semester_subject_id)
        elif institute_subject_id:
            qs = qs.filter(
                Q(institute_lesson__subject_id=institute_subject_id) |
                Q(institute_lesson__unit__subject_id=institute_subject_id) |
                Q(lesson__subject_id=institute_subject_id)
            )
        elif subject_id:
            qs = qs.filter(self._build_subject_q(subject_id, inst_type=inst_type))

        if exclude_ids:
            qs = qs.exclude(id__in=exclude_ids)

        if search_query:
            qs = qs.filter(content__icontains=search_query)

        if q_type:
            q_type_str = str(q_type).lower().strip()
            if any(k in q_type_str for k in ['single', 'mcq', 'متعدد', 'اختيار']):
                qs = qs.filter(questionType__in=['Single Choice', 'اختيار من متعدد', 'mcq', 'single_choice', 'single'])
            elif any(k in q_type_str for k in ['true', 'false', 'tf', 'صح', 'خطأ', 'صواب']):
                qs = qs.filter(questionType__in=['True/False', 'صح وخطأ', 'صح/خطأ', 'true_false', 'tf', 'صواب أو خطأ'])
            elif 'multiple' in q_type_str:
                qs = qs.filter(questionType__in=['Multiple Choice', 'اختيارات متعددة', 'multiple_choice'])
            elif any(k in q_type_str for k in ['essay', 'مقال', 'انشائ']):
                qs = qs.filter(questionType__in=['Essay', 'مقالي', 'essay'])
            elif any(k in q_type_str for k in ['blank', 'فراغ', 'اكمال']):
                qs = qs.filter(questionType__in=['Fill in the Blanks', 'إكمال الفراغ', 'إكمال الفراغات', 'fill_blanks'])
            elif any(k in q_type_str for k in ['match', 'توصيل', 'طابق']):
                qs = qs.filter(questionType__in=['Matching', 'مطابقة', 'توصيل', 'matching'])
            elif any(k in q_type_str for k in ['order', 'ترتيب']):
                qs = qs.filter(questionType__in=['Ordering', 'ترتيب', 'ordering'])

        strict_qs = qs
        if difficulty is not None:
            try:
                strict_qs = strict_qs.filter(difficulty=int(difficulty))
            except (ValueError, TypeError):
                pass

        if bloom_level:
            strict_qs = strict_qs.filter(bloomLevel=bloom_level)

        matched_questions = list(strict_qs[:limit])
        is_relaxed = False

        if not matched_questions and difficulty is not None:
            is_relaxed = True
            matched_questions = list(qs[:limit])

        if not matched_questions and scope == 'lesson' and unit_id:
            # Fallback to the rest of the unit if the lesson has no unused candidates
            is_relaxed = True
            unit_qs = Question.objects.filter(
                status__in=['معتمد', 'approved'],
                source_origin=Question.SourceOriginChoices.BANK,
                is_deleted=False,
            ).filter(self._build_unit_q([unit_id], inst_type)).select_related(
                'lesson__unit', 'school_lesson__unit', 'institute_lesson__unit'
            ).prefetch_related('options')
            if inst_type and inst_type != 'all':
                unit_qs = unit_qs.filter(institution_type=inst_type)
            if exclude_ids:
                unit_qs = unit_qs.exclude(id__in=exclude_ids)
            if search_query:
                unit_qs = unit_qs.filter(content__icontains=search_query)
            if q_type:
                q_type_str = str(q_type).lower().strip()
                if any(k in q_type_str for k in ['single', 'mcq', 'متعدد', 'اختيار']):
                    unit_qs = unit_qs.filter(questionType__in=['Single Choice', 'اختيار من متعدد', 'mcq', 'single_choice', 'single'])
                elif any(k in q_type_str for k in ['true', 'false', 'tf', 'صح', 'خطأ', 'صواب']):
                    unit_qs = unit_qs.filter(questionType__in=['True/False', 'صح وخطأ', 'صح/خطأ', 'true_false', 'tf', 'صواب أو خطأ'])
            matched_questions = list(unit_qs[:limit])

        if not matched_questions and unit_id:
            # Fallback across the whole subject if the specific unit has no unused candidates
            is_relaxed = True
            fallback_qs = Question.objects.filter(
                status__in=['معتمد', 'approved'],
                source_origin=Question.SourceOriginChoices.BANK,
                is_deleted=False,
            ).select_related('lesson__unit', 'school_lesson__unit', 'institute_lesson__unit').prefetch_related('options')
            if inst_type and inst_type != 'all':
                fallback_qs = fallback_qs.filter(institution_type=inst_type)
            if subject_id:
                fallback_qs = fallback_qs.filter(self._build_subject_q(subject_id, inst_type=inst_type))
            if exclude_ids:
                fallback_qs = fallback_qs.exclude(id__in=exclude_ids)
            if search_query:
                fallback_qs = fallback_qs.filter(content__icontains=search_query)
            if q_type:
                q_type_str = str(q_type).lower().strip()
                if any(k in q_type_str for k in ['single', 'mcq', 'متعدد', 'اختيار']):
                    fallback_qs = fallback_qs.filter(questionType__in=['Single Choice', 'اختيار من متعدد', 'mcq', 'single_choice', 'single'])
                elif any(k in q_type_str for k in ['true', 'false', 'tf', 'صح', 'خطأ', 'صواب']):
                    fallback_qs = fallback_qs.filter(questionType__in=['True/False', 'صح وخطأ', 'صح/خطأ', 'true_false', 'tf', 'صواب أو خطأ'])
            matched_questions = list(fallback_qs[:limit])

        serialized = [self._serialize_question_for_staging(q) for q in matched_questions]

        return Response({
            "success": True,
            "questions": serialized,
            "total": len(serialized),
            "is_relaxed": is_relaxed
        })

    # ═══════════════════════════════════════════════════════════
    # QUICK CREATE QUESTION (ON-THE-FLY)
    # ═══════════════════════════════════════════════════════════
    @action(detail=False, methods=['post'], url_path='quick-create-question')
    def quick_create_question(self, request):
        """
        Creates a new question with options on-the-fly and adds it to the question bank,
        returning it serialized for immediate inclusion into the staged exam model.
        """
        data = request.data
        content = data.get('content', '').strip()
        q_type = data.get('questionType') or 'Single Choice'
        difficulty = int(data.get('difficulty', 2))
        bloom_level = normalize_bloom_level(data.get('bloomLevel'), default='تطبيق')
        default_mark = float(data.get('defaultMark', 1.0))
        unit_id = data.get('unitId')
        lesson_id = data.get('lessonId')
        inst_type = data.get('institution_type') or 'school'
        options_data = data.get('options', [])

        if not content:
            return Response({"success": False, "message": "يجب كتابة نص السؤال"}, status=status.HTTP_400_BAD_REQUEST)

        school_lesson_id = None
        institute_lesson_id = None
        univ_lesson_id = None

        if inst_type == 'school':
            if lesson_id:
                school_lesson_id = lesson_id
            elif unit_id:
                sl = SchoolLesson.objects.filter(unit_id=unit_id, is_deleted=False).first()
                if not sl:
                    su = SchoolUnit.objects.filter(id=unit_id).first()
                    sl = SchoolLesson.objects.create(
                        unit_id=unit_id,
                        school_subject_id=getattr(su, 'school_subject_id', None),
                        name_ar='موضوع عام',
                    )
                school_lesson_id = sl.id
            if not school_lesson_id:
                fallback_sl = SchoolLesson.objects.filter(is_deleted=False).first()
                school_lesson_id = fallback_sl.id if fallback_sl else None
        elif inst_type == 'institute':
            if lesson_id:
                institute_lesson_id = lesson_id
            elif unit_id:
                il = InstituteLesson.objects.filter(unit_id=unit_id, is_deleted=False).first()
                if not il:
                    il = InstituteLesson.objects.create(unit_id=unit_id, name_ar='موضوع عام')
                institute_lesson_id = il.id
            if not institute_lesson_id:
                fallback_il = InstituteLesson.objects.filter(is_deleted=False).first()
                institute_lesson_id = fallback_il.id if fallback_il else None
        else:
            if not lesson_id and unit_id:
                lesson = Lesson.objects.filter(unit_id=unit_id, is_deleted=False).first()
                if not lesson:
                    lesson = Lesson.objects.create(unit_id=unit_id, name_ar='موضوع عام')
                lesson_id = lesson.id
            if not lesson_id:
                fallback_l = Lesson.objects.filter(is_deleted=False).first()
                lesson_id = fallback_l.id if fallback_l else None
            univ_lesson_id = lesson_id

        if not (school_lesson_id or institute_lesson_id or univ_lesson_id):
            return Response({"success": False, "message": "تعذر ربط السؤال بوحدة أو موضوع دراسي"}, status=status.HTTP_400_BAD_REQUEST)

        if q_type == 'single_choice':
            q_type = 'Single Choice'
        elif q_type == 'true_false':
            q_type = 'True/False'
        elif q_type == 'multiple_choice':
            q_type = 'Multiple Choice'
        elif q_type == 'essay':
            q_type = 'Essay'
        elif q_type == 'fill_blanks':
            q_type = 'Fill in the Blanks'
        elif q_type == 'matching':
            q_type = 'Matching'
        elif q_type == 'ordering':
            q_type = 'Ordering'

        created_by = request.user if request.user and request.user.is_authenticated else None

        try:
            with transaction.atomic():
                question = Question.objects.create(
                    content=content,
                    questionType=q_type,
                    difficulty=difficulty,
                    bloomLevel=bloom_level,
                    defaultMark=default_mark,
                    status='معتمد',
                    institution_type=inst_type,
                    lesson_id=univ_lesson_id,
                    school_lesson_id=school_lesson_id,
                    institute_lesson_id=institute_lesson_id,
                    createdBy=created_by
                )

                answers_to_create = []
                for idx, opt in enumerate(options_data):
                    opt_text = opt.get('text', '').strip()
                    is_true = bool(opt.get('isTrue', False))
                    answers_to_create.append(Answer(
                        question=question,
                        text=opt_text,
                        isTrue=is_true,
                        order_index=idx
                    ))

                if answers_to_create:
                    Answer.objects.bulk_create(answers_to_create)

                fresh_q = Question.objects.select_related('lesson__unit', 'school_lesson__unit', 'institute_lesson__unit').prefetch_related('options').get(id=question.id)
                serialized = self._serialize_question_for_staging(fresh_q, mark=default_mark)

                return Response({
                    "success": True,
                    "message": "تم إنشاء السؤال بنجاح وإدراجه في الاختبار",
                    "question": serialized
                }, status=status.HTTP_201_CREATED)

        except Exception as e:
            return Response({
                "success": False,
                "message": f"حدث خطأ أثناء إنشاء السؤال: {str(e)}"
            }, status=status.HTTP_400_BAD_REQUEST)

    # ═══════════════════════════════════════════════════════════
    # GENERATE EXAM (Supports Final Staged Versions Commit)
    # ═══════════════════════════════════════════════════════════
    # ═══════════════════════════════════════════════════════════
    # LOAD EXAM CONFIGURATION FOR EDITING (Unapproved Exams Only)
    # ═══════════════════════════════════════════════════════════
    @action(detail=True, methods=['get'], url_path='load-for-edit')
    def load_for_edit(self, request, pk=None):
        """
        Loads the complete configuration payload of an unapproved exam
        so the Exam Generator Wizard (ExamCreateView.vue) can preload
        and let the user edit and re-generate the draft exam.
        """
        try:
            exam = Exam.objects.select_related(
                'subject',
                'year',
                'examSchedule',
                'class_track',
                'class_track__level',
                'examGenerationSetting',
                'country',
                'governorate',
                'directorate',
                'region'
            ).prefetch_related(
                'versions__question_orders__question__lesson__unit',
                'versions__question_orders__question__school_lesson__unit',
                'versions__question_orders__question__institute_lesson__unit',
                'target_scopes__country',
                'target_scopes__governorate',
                'target_scopes__directorate',
                'target_scopes__region',
                'target_scopes__organization',
                'model_region_assignments'
            ).get(pk=pk, is_deleted=False)
        except Exam.DoesNotExist:
            return Response({"success": False, "message": "الاختبار غير موجود"}, status=status.HTTP_404_NOT_FOUND)

        if exam.is_approved:
            return Response({
                "success": False,
                "message": "لا يمكن تعديل اختبار معتمد بالفعل. يرجى إلغاء اعتماده أولاً من شاشة الأرشيف."
            }, status=status.HTTP_400_BAD_REQUEST)

        # Versions info
        versions = list(exam.versions.filter(is_deleted=False).order_by('versionCode'))
        models_count = len(versions) if versions else 2
        first_version = versions[0] if versions else None
        questions_count = first_version.question_orders.filter(is_deleted=False).count() if first_version else 20

        # Academic IDs (School)
        class_track_id = exam.class_track_id
        level_id = exam.class_track.level_id if exam.class_track else None
        stage_id = exam.class_track.level.stage if (exam.class_track and exam.class_track.level) else None

        # Academic IDs (University / Higher Education)
        semester_subject_id = None
        specialization_id = None
        department_id = None
        college_id = None

        if exam.institution_type == 'university':
            if first_version:
                first_qo = first_version.question_orders.filter(is_deleted=False).select_related(
                    'question__lesson__unit'
                ).first()
                if first_qo and first_qo.question and first_qo.question.lesson and first_qo.question.lesson.unit:
                    u = first_qo.question.lesson.unit
                    if hasattr(u, 'semester_subject_id') and u.semester_subject_id:
                        semester_subject_id = u.semester_subject_id

            if not semester_subject_id and exam.subject_id:
                try:
                    from academic.models.universities.UniversitySemesterSubject import UniversitySemesterSubject
                    sem = UniversitySemesterSubject.objects.filter(
                        fk_subject_id=exam.subject_id,
                        is_deleted=False
                    ).first()
                    if sem:
                        semester_subject_id = sem.id
                except Exception:
                    pass

            if semester_subject_id:
                try:
                    from academic.models.universities.UniversitySemesterSubject import UniversitySemesterSubject
                    sem = UniversitySemesterSubject.objects.filter(
                        id=semester_subject_id,
                        is_deleted=False
                    ).select_related('fk_specialization').first()
                    if sem and sem.fk_specialization:
                        specialization_id = sem.fk_specialization_id
                        department_id = getattr(sem.fk_specialization, 'fk_section_id', None)
                        college_id = getattr(sem.fk_specialization, 'fk_college_id', None)
                except Exception:
                    pass

        # Setting & Distributions
        difficulty_distribution = [
            {"name": "سهل", "percentage": 30, "color": "success"},
            {"name": "متوسط", "percentage": 50, "color": "warning"},
            {"name": "صعب", "percentage": 20, "color": "error"}
        ]
        bloom_distribution = build_default_bloom_distribution(exam.examGenerationSetting)

        if exam.examGenerationSetting:
            s = exam.examGenerationSetting
            difficulty_distribution = [
                {"name": "سهل", "percentage": s.easyPercentage, "color": "success"},
                {"name": "متوسط", "percentage": s.mediumPercentage, "color": "warning"},
                {"name": "صعب", "percentage": s.hardPercentage, "color": "error"}
            ]

        # Extract units distribution and types from existing question appearances
        units_dict = {}
        types_count = {}
        total_questions_in_v = 0

        if first_version:
            orders = first_version.question_orders.filter(is_deleted=False).select_related(
                'question__lesson__unit', 'question__school_lesson__unit', 'question__institute_lesson__unit'
            )
            total_questions_in_v = orders.count()
            for o in orders:
                q = o.question
                q_type = str(getattr(q, 'questionType', '') or 'single_choice').lower()
                if 'true' in q_type or 'صح' in q_type or 'صواب' in q_type:
                    resolved_type = 'true_false'
                elif 'multiple' in q_type or 'متعدد' in q_type:
                    resolved_type = 'multiple_choice'
                elif 'essay' in q_type or 'مقالي' in q_type:
                    resolved_type = 'essay'
                else:
                    resolved_type = 'single_choice'
                types_count[resolved_type] = types_count.get(resolved_type, 0) + 1

                _, u = self._get_question_lesson_and_unit(q)
                if u:
                    u_name = getattr(u, 'name_ar', None) or getattr(u, 'name_en', None) or getattr(u, 'name', str(u))
                    u_term = getattr(u, 'term', None) or getattr(u, 'semester', 3)
                    if u.id not in units_dict:
                        units_dict[u.id] = {
                            "id": u.id,
                            "name": u_name,
                            "term": u_term,
                            "count": 0
                        }
                    units_dict[u.id]["count"] += 1

        units_list = []
        if units_dict and total_questions_in_v > 0:
            for uid, udata in units_dict.items():
                pct = round((udata["count"] / total_questions_in_v) * 100)
                units_list.append({
                    "id": uid,
                    "name": udata["name"],
                    "term": udata["term"],
                    "percentage": pct
                })
            diff = 100 - sum(u["percentage"] for u in units_list)
            if diff != 0 and units_list:
                units_list[0]["percentage"] += diff

        mcq_pct = round((types_count.get('single_choice', 0) / total_questions_in_v) * 100) if total_questions_in_v else 50
        tf_pct = round((types_count.get('true_false', 0) / total_questions_in_v) * 100) if total_questions_in_v else 50
        mult_pct = round((types_count.get('multiple_choice', 0) / total_questions_in_v) * 100) if total_questions_in_v else 0

        types_list = [
            {
                "id": "single_choice",
                "value": "single_choice",
                "name": "اختيار من متعدد (إجابة واحدة)",
                "shortName": "MCQ مفرد",
                "subtitle": "سؤال تقليدي له إجابة صحيحة واحدة فقط",
                "percentage": mcq_pct,
                "mark": 2.0,
                "color": "primary",
                "icon": "mdi-radiobox-marked"
            },
            {
                "id": "true_false",
                "value": "true_false",
                "name": "صح / خطأ",
                "shortName": "ص/خ",
                "subtitle": "سؤال مباشر يحتمل فقط إما صح أو خطأ دون تعقيدات",
                "percentage": tf_pct,
                "mark": 1.0,
                "color": "success",
                "icon": "mdi-check-circle-outline"
            },
            {
                "id": "multiple_choice",
                "value": "multiple_choice",
                "name": "متعدد الاختيارات (عدة إجابات)",
                "shortName": "MCQ متعدد",
                "subtitle": "سؤال متقدم يقبل أكثر من إجابة صحيحة في نفس الوقت",
                "percentage": mult_pct,
                "mark": 3.0,
                "color": "deep-purple",
                "icon": "mdi-checkbox-multiple-marked-outline"
            }
        ]

        # Target scopes & IDs
        selected_target_ids = []
        target_scopes = []
        for ts in exam.target_scopes.filter(is_deleted=False):
            tid = ts.organization_id or ts.region_id or ts.directorate_id or ts.governorate_id or ts.country_id
            if tid and tid not in selected_target_ids:
                selected_target_ids.append(tid)
            target_scopes.append({
                "id": ts.id,
                "scope_level": ts.scope_level,
                "country_id": ts.country_id,
                "governorate_id": ts.governorate_id,
                "directorate_id": ts.directorate_id,
                "region_id": ts.region_id,
                "organization_id": ts.organization_id,
            })

        # Model groups
        model_groups = exam.model_groups_config or []

        # Staged versions from existing question orders
        staged_versions = []
        for v in versions:
            v_orders = list(v.question_orders.filter(is_deleted=False).select_related(
                'question__lesson__unit', 'question__school_lesson__unit', 'question__institute_lesson__unit'
            ).prefetch_related('question__options').order_by('orderIndex'))
            v_questions = []
            for o in v_orders:
                q = o.question
                q_mark = float(o.assigned_mark if o.assigned_mark is not None else (q.defaultMark or 1.0))
                v_questions.append(
                    self._serialize_question_for_staging(q, order_index=o.orderIndex, mark=q_mark, shuffle_options=False)
                )
            staged_versions.append({
                "versionCode": v.versionCode,
                "groupIndex": 0,
                "questions": v_questions
            })

        return Response({
            "success": True,
            "data": {
                "id": exam.id,
                "title": exam.title,
                "uniqueCode": exam.uniqueCode,
                "institution_type": exam.institution_type,
                "yearId": exam.year_id,
                "subjectId": exam.school_subject_id or exam.subject_id if exam.institution_type == 'school' else exam.subject_id,
                "schoolSubjectId": exam.school_subject_id,
                "classSubjectId": exam.class_subject_id,
                "examScheduleId": exam.examSchedule_id,
                "examPeriodId": getattr(exam.examSchedule, 'school_exam_period_id', None) if exam.examSchedule else None,
                "stageId": stage_id,
                "levelId": level_id,
                "classTrackId": class_track_id,
                "collegeId": college_id,
                "departmentId": department_id,
                "specializationId": specialization_id,
                "semesterSubjectId": semester_subject_id,
                "countryId": exam.country_id,
                "governorateId": exam.governorate_id,
                "directorateId": exam.directorate_id,
                "regionId": exam.region_id,
                "questionsCount": questions_count,
                "modelsCount": models_count,
                "totalMarks": exam.total_marks,
                "modelsMode": exam.models_mode,
                "bloomEnabled": exam.bloom_enabled,
                "exclude_previously_used": exam.exclude_previously_used,
                "target_scope_level": exam.target_scope_level,
                "selectedTargetIds": selected_target_ids,
                "target_scopes": target_scopes,
                "model_groups": model_groups,
                "models": staged_versions,
                "versions": staged_versions,
                "blueprint": {
                    "units": units_list,
                    "difficulty": difficulty_distribution,
                    "bloom": bloom_distribution,
                    "types": types_list,
                    "total_marks": exam.total_marks,
                }
            }
        })

    @action(detail=False, methods=['post'], url_path='generate')
    def generate(self, request):
        """
        Full Atomic Exam Generation Sequence.
        Supports both uniform mode (same questions, different order) and
        advanced mode (different difficulty distributions per model group).
        """
        data = request.data
        title = data.get('title') or 'اختبار جديد'
        inst_type = data.get('institution_type') or 'school'
        schedule_id = data.get('examSchedule') or data.get('examScheduleId')
        country_id = data.get('country') or data.get('countryId')
        governorate_id = data.get('governorate') or data.get('governorateId')
        directorate_id = data.get('directorate') or data.get('directorateId')
        region_id = data.get('region') or data.get('regionId')
        class_track_id = data.get('classTrack') or data.get('classTrackId')

        questions_count = int(data.get('questionsCount', 40))
        models_count = int(data.get('modelsCount', 4))
        blueprint = data.get('blueprint', {})

        # Advanced options
        bloom_enabled = bool(data.get('bloom_enabled', False))
        models_mode = data.get('models_mode', 'uniform')
        model_groups = data.get('model_groups', [])
        target_scopes_data = data.get('target_scopes', [])
        target_scope_level = data.get('target_scope_level', 'all')
        model_region_assignments = data.get('model_region_assignments', [])
        exclude_previously_used = data.get('exclude_previously_used', False)

        # Resolve IDs
        subject_id = self._resolve_subject_id(data, blueprint)
        year_id = self._resolve_year_id(data)

        if not subject_id or not year_id:
            missing_items = []
            if not subject_id:
                missing_items.append("المادة الدراسية / المقرر")
            if not year_id:
                missing_items.append("السنة الأكاديمية")
            return Response({
                "success": False,
                "message": f"يجب تحديد {' و '.join(missing_items)} للاختبار"
            }, status=status.HTTP_400_BAD_REQUEST)

        # Build candidate questions
        candidate_qs, _ = self._build_candidate_qs(data, blueprint)
        candidate_qs = candidate_qs.select_related('lesson__unit', 'school_lesson__unit', 'institute_lesson__unit').prefetch_related('options')
        candidate_questions = list(candidate_qs)

        if not candidate_questions:
            return Response({
                "success": False,
                "message": "لا يوجد أسئلة معتمدة مطابقة للمحددات المختارة في بنك الأسئلة"
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            with transaction.atomic():
                # 1. Create Generation Setting
                diff_bp = blueprint.get('difficulty', [])
                bloom_bp = blueprint.get('bloom', [])

                setting = ExamGenerationSetting.objects.create(
                    name=f"{title} - إعدادات",
                    easyPercentage=next((d.get('percentage', 0) for d in diff_bp if d.get('name') == 'سهل'), 30),
                    mediumPercentage=next((d.get('percentage', 0) for d in diff_bp if d.get('name') == 'متوسط'), 50),
                    hardPercentage=next((d.get('percentage', 0) for d in diff_bp if d.get('name') == 'صعب'), 20),
                    rememberPercentage=get_bloom_percentage_from_blueprint(bloom_bp, 'تذكر', 0) if bloom_enabled else 0,
                    understandPercentage=get_bloom_percentage_from_blueprint(bloom_bp, 'فهم', 0) if bloom_enabled else 0,
                    applyPercentage=get_bloom_percentage_from_blueprint(bloom_bp, 'تطبيق', 0) if bloom_enabled else 0,
                    analyzePercentage=get_bloom_percentage_from_blueprint(bloom_bp, 'تحليل', 0) if bloom_enabled else 0,
                    evaluatePercentage=get_bloom_percentage_from_blueprint(bloom_bp, 'تقييم', 0) if bloom_enabled else 0,
                    createPercentage=get_bloom_percentage_from_blueprint(bloom_bp, 'ابتكار', 0) if bloom_enabled else 0,
                )

                # 2. Create Main Exam
                exam_geo = self._normalize_scope_entry({
                    'country_id': country_id,
                    'governorate_id': governorate_id,
                    'directorate_id': directorate_id,
                    'region_id': region_id,
                }, target_scope_level)

                total_marks = float(data.get('total_marks') or data.get('totalMarks') or blueprint.get('total_marks') or 100.0)
                school_subject_id = None
                class_subject_id = None
                exam_subject_id = subject_id
                if inst_type == 'school' and subject_id:
                    from academic.models.schools.SchoolSubject import SchoolSubject
                    from academic.models.schools.SchoolClassSubject import SchoolClassSubject
                    from academic.models.universities.UniversitySubject import UniversitySubject as Subject
                    ssub = SchoolSubject.objects.filter(id=subject_id, is_deleted=False).first()
                    if ssub:
                        school_subject_id = ssub.id
                        if class_track_id:
                            cs = SchoolClassSubject.objects.filter(
                                class_track_id=class_track_id,
                                school_subject_id=ssub.id,
                                is_deleted=False,
                            ).first()
                            if cs:
                                class_subject_id = cs.id
                        legacy_sub = (
                            Subject.objects.filter(name_ar=ssub.name_ar, is_deleted=False).first()
                            or (Subject.objects.filter(subject_code=ssub.subject_code, is_deleted=False).first() if ssub.subject_code else None)
                        )
                        exam_subject_id = legacy_sub.id if legacy_sub else None

                exam_id = data.get('exam_id') or data.get('id')
                exam = None
                if exam_id:
                    exam = Exam.objects.filter(pk=exam_id, is_deleted=False).first()
                    if exam:
                        if exam.is_approved:
                            return Response({
                                "success": False,
                                "message": "لا يمكن تعديل اختبار معتمد بالفعل. يرجى إلغاء اعتماده أولاً من شاشة الأرشيف."
                            }, status=status.HTTP_400_BAD_REQUEST)

                        exam.title = title
                        exam.institution_type = inst_type
                        exam.total_marks = total_marks
                        exam.examGenerationSetting = setting
                        exam.year_id = year_id
                        exam.subject_id = exam_subject_id
                        exam.school_subject_id = school_subject_id
                        exam.class_subject_id = class_subject_id
                        exam.examSchedule_id = schedule_id
                        exam.country_id = exam_geo.get('country_id')
                        exam.governorate_id = exam_geo.get('governorate_id')
                        exam.directorate_id = exam_geo.get('directorate_id')
                        exam.region_id = exam_geo.get('region_id')
                        exam.class_track_id = class_track_id
                        exam.bloom_enabled = bloom_enabled
                        exam.models_mode = models_mode
                        exam.model_groups_config = model_groups if models_mode == 'advanced' else None
                        exam.target_scope_level = target_scope_level
                        exam.exclude_previously_used = exclude_previously_used
                        exam.is_approved = False
                        exam.save()

                        # Clear old versions, orders, scopes, and assignments cleanly via cursor
                        from django.db import connection
                        with connection.cursor() as cursor:
                            cursor.execute('''
                                DELETE FROM exams_examquestionorder 
                                WHERE "examVersion_id" IN (SELECT id FROM exams_examversion WHERE exam_id = %s)
                            ''', [exam.id])
                            cursor.execute("DELETE FROM exams_examversion WHERE exam_id = %s", [exam.id])
                            cursor.execute("DELETE FROM exams_examtargetscope WHERE exam_id = %s", [exam.id])
                            cursor.execute("DELETE FROM exams_exammodelregionassignment WHERE exam_id = %s", [exam.id])

                if not exam:
                    unique_code = f"EXAM-{uuid.uuid4().hex[:8].upper()}"
                    exam = Exam.objects.create(
                        title=title,
                        institution_type=inst_type,
                        uniqueCode=unique_code,
                        total_marks=total_marks,
                        examGenerationSetting=setting,
                        year_id=year_id,
                        subject_id=exam_subject_id,
                        school_subject_id=school_subject_id,
                        class_subject_id=class_subject_id,
                        examSchedule_id=schedule_id,
                        country_id=exam_geo.get('country_id'),
                        governorate_id=exam_geo.get('governorate_id'),
                        directorate_id=exam_geo.get('directorate_id'),
                        region_id=exam_geo.get('region_id'),
                        class_track_id=class_track_id,
                        bloom_enabled=bloom_enabled,
                        models_mode=models_mode,
                        model_groups_config=model_groups if models_mode == 'advanced' else None,
                        target_scope_level=target_scope_level,
                        exclude_previously_used=exclude_previously_used,
                        is_approved=False,
                    )

                # 3. Save Target Scopes
                if target_scopes_data:
                    scopes_to_create = []
                    for scope in target_scopes_data:
                        effective_scope_lvl = scope.get('scope_level') or target_scope_level
                        norm = self._normalize_scope_entry(scope, effective_scope_lvl)
                        scopes_to_create.append(ExamTargetScope(
                            exam=exam,
                            scope_level=norm.get('scope_level', effective_scope_lvl),
                            country_id=norm.get('country_id'),
                            governorate_id=norm.get('governorate_id'),
                            directorate_id=norm.get('directorate_id'),
                            region_id=norm.get('region_id'),
                            organization_id=norm.get('organization_id'),
                            exam_center_id=norm.get('exam_center_id'),
                        ))
                    if scopes_to_create:
                        ExamTargetScope.objects.bulk_create(scopes_to_create)

                # 4. Create Models (Versions) & Question Orders
                all_orders_to_create = []
                created_versions = []
                final_versions = data.get('final_versions')

                if final_versions and isinstance(final_versions, list) and len(final_versions) > 0:
                    # ═══ COMMITTING FINAL STAGED VERSIONS FROM STEP 4 ═══
                    for v_idx, v_data in enumerate(final_versions):
                        v_code = v_data.get('versionCode') or chr(65 + v_idx)
                        g_idx = int(v_data.get('model_group_index', 0))
                        diff_profile = v_data.get('difficulty_profile', 'mixed')
                        diff_dist = v_data.get('difficulty_distribution')

                        version = ExamVersion.objects.create(
                            exam=exam,
                            versionCode=v_code,
                            model_group_index=g_idx,
                            difficulty_profile=diff_profile,
                            difficulty_distribution=diff_dist
                        )
                        created_versions.append(version)

                        for q_idx, q_item in enumerate(v_data.get('questions', [])):
                            q_id = q_item.get('id')
                            assigned_mark = float(q_item.get('assignedMark', 1.0))
                            order_index = int(q_item.get('orderIndex', q_idx + 1))

                            all_orders_to_create.append(ExamQuestionOrder(
                                examVersion=version,
                                question_id=q_id,
                                orderIndex=order_index,
                                assigned_mark=assigned_mark
                            ))
                elif models_mode == 'advanced' and model_groups:
                    # ═══ ADVANCED MODE: Different difficulty per group ═══
                    version_letter_idx = 0
                    for group_idx, group in enumerate(model_groups):
                        group_count = int(group.get('count', 1))
                        difficulty_profile = group.get('difficulty_profile', 'mixed')
                        difficulty_dist = group.get('difficulty_distribution', {'easy': 30, 'medium': 50, 'hard': 20})
                        group_variation = group.get('questions_variation', 'same_scrambled')
                        effective_types = group.get('types') or blueprint.get('types')

                        if group_variation == 'different_questions':
                            used_in_group_ids = set()
                            for m in range(group_count):
                                version_code = chr(65 + version_letter_idx)
                                version_letter_idx += 1

                                version = ExamVersion.objects.create(
                                    exam=exam,
                                    versionCode=version_code,
                                    model_group_index=group_idx,
                                    difficulty_profile=difficulty_profile,
                                    difficulty_distribution=difficulty_dist,
                                )
                                created_versions.append(version)

                                available_pool = [q for q in candidate_questions if q.id not in used_in_group_ids]
                                if len(available_pool) >= questions_count:
                                    model_questions = self._select_questions_by_units_and_difficulty(
                                        available_pool, questions_count, difficulty_dist,
                                        group_units=group.get('units'),
                                        group_types=effective_types
                                    )
                                else:
                                    model_questions = self._select_questions_by_units_and_difficulty(
                                        available_pool, len(available_pool), difficulty_dist,
                                        group_units=group.get('units'),
                                        group_types=effective_types
                                    )
                                    shortage = questions_count - len(model_questions)
                                    if shortage > 0:
                                        fallback_pool = [q for q in candidate_questions if q.id not in [x.id for x in model_questions]]
                                        fallback_selected = self._select_questions_by_difficulty(fallback_pool, shortage, difficulty_dist)
                                        model_questions.extend(fallback_selected)

                                used_in_group_ids.update(q.id for q in model_questions)
                                shuffled_questions = self._order_questions_by_section(model_questions)

                                q_marks = self._assign_exact_question_marks(shuffled_questions, effective_types, total_marks)
                                for idx, q in enumerate(shuffled_questions):
                                    all_orders_to_create.append(ExamQuestionOrder(
                                        examVersion=version,
                                        question=q,
                                        orderIndex=idx + 1,
                                        assigned_mark=q_marks[idx]
                                    ))
                        else:
                            group_questions = self._select_questions_by_units_and_difficulty(
                                candidate_questions, questions_count, difficulty_dist,
                                group_units=group.get('units'),
                                group_types=effective_types
                            )

                            for m in range(group_count):
                                version_code = chr(65 + version_letter_idx)  # A, B, C...
                                version_letter_idx += 1

                                version = ExamVersion.objects.create(
                                    exam=exam,
                                    versionCode=version_code,
                                    model_group_index=group_idx,
                                    difficulty_profile=difficulty_profile,
                                    difficulty_distribution=difficulty_dist,
                                )
                                created_versions.append(version)

                                shuffled_questions = self._order_questions_by_section(group_questions)

                                q_marks = self._assign_exact_question_marks(shuffled_questions, effective_types, total_marks)
                                for idx, q in enumerate(shuffled_questions):
                                    all_orders_to_create.append(ExamQuestionOrder(
                                        examVersion=version,
                                        question=q,
                                        orderIndex=idx + 1,
                                        assigned_mark=q_marks[idx]
                                    ))
                else:
                    # ═══ UNIFORM MODE: Same questions, different order ═══
                    diff_dist = {
                        'easy': next((d.get('percentage', 0) for d in blueprint.get('difficulty', []) if d.get('name') == 'سهل'), 30),
                        'medium': next((d.get('percentage', 0) for d in blueprint.get('difficulty', []) if d.get('name') == 'متوسط'), 50),
                        'hard': next((d.get('percentage', 0) for d in blueprint.get('difficulty', []) if d.get('name') == 'صعب'), 20),
                    }
                    selected_questions = self._select_questions_by_units_and_difficulty(
                        candidate_questions, questions_count, diff_dist,
                        group_units=blueprint.get('units'),
                        group_types=blueprint.get('types')
                    )

                    for m in range(models_count):
                        version_code = chr(65 + m)  # A, B, C, D...
                        version = ExamVersion.objects.create(
                            exam=exam,
                            versionCode=version_code,
                            model_group_index=0,
                            difficulty_profile='mixed',
                        )
                        created_versions.append(version)

                        # Order questions by section (True/False 1..N, MCQ N+1..total) with intra-section shuffle
                        shuffled_questions = self._order_questions_by_section(selected_questions)

                        q_marks = self._assign_exact_question_marks(shuffled_questions, blueprint.get('types'), total_marks)
                        for idx, q in enumerate(shuffled_questions):
                            all_orders_to_create.append(ExamQuestionOrder(
                                examVersion=version,
                                question=q,
                                orderIndex=idx + 1,
                                assigned_mark=q_marks[idx]
                            ))

                if all_orders_to_create:
                    ExamQuestionOrder.objects.bulk_create(all_orders_to_create)

                # 5. Save Model-Region Assignments
                if model_region_assignments:
                    assignments_to_create = []
                    for assignment in model_region_assignments:
                        assign_scope_lvl = assignment.get('scope_level') or target_scope_level or 'governorate'
                        norm = self._normalize_scope_entry(assignment, assign_scope_lvl)
                        assignments_to_create.append(ExamModelRegionAssignment(
                            exam=exam,
                            model_group_index=assignment.get('model_group_index', 0),
                            difficulty_profile=assignment.get('difficulty_profile', 'mixed'),
                            scope_level=norm.get('scope_level', assign_scope_lvl),
                            governorate_id=norm.get('governorate_id'),
                            directorate_id=norm.get('directorate_id'),
                            region_id=norm.get('region_id'),
                            organization_id=norm.get('organization_id'),
                            exam_center_id=norm.get('exam_center_id'),
                        ))
                    if assignments_to_create:
                        ExamModelRegionAssignment.objects.bulk_create(assignments_to_create)

                # ═══════════════════════════════════════════════════════════
                # 6. Exam Created as Draft (Students are linked upon Approval in Archive)
                # ═══════════════════════════════════════════════════════════
                registered_students_count = 0

                # Calculate total models and questions
                total_models = len(created_versions)
                total_questions = len(set(q.id for q in candidate_questions[:questions_count])) if models_mode == 'uniform' else questions_count

                # Serialize full result
                serializer = ExamSerializer(exam)
                return Response({
                    "success": True,
                    "message": f"تم توليد وتثبيت الاختبار بنجاح مع {total_models} نماذج و {total_questions} سؤالاً. الاختبار محفوظ كمسودة بانتظار الاعتماد وتسكين الطلاب من شاشة الأرشيف.",
                    "data": serializer.data,
                    "examId": exam.id,
                    "registeredStudentsCount": registered_students_count
                }, status=status.HTTP_201_CREATED)

        except Exception as e:
            return Response({
                "success": False,
                "message": f"حدث خطأ أثناء توليد الاختبار: {str(e)}"
            }, status=status.HTTP_400_BAD_REQUEST)
