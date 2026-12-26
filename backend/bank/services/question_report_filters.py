"""Shared pre-resolved hierarchy filter and label helpers for bank report ViewSets."""

from django.db.models import Q
from django.utils.html import strip_tags

from academic.choices.school_choices import normalize_stage_value
from utils.report_filters import parse_date_param, parse_int_param

QUESTION_REPORT_SELECT_RELATED = (
    'createdBy',
    'reviewer',
    'lesson',
    'lesson__subject',
    'lesson__unit',
    'lesson__unit__semester_subject',
    'lesson__unit__semester_subject__fk_subject',
    'lesson__unit__semester_subject__course',
    'lesson__unit__semester_subject__fk_specialization',
    'lesson__unit__semester_subject__fk_specialization__fk_college',
    'school_lesson',
    'school_lesson__school_subject',
    'school_lesson__unit',
    'school_lesson__unit__school_subject',
    'school_lesson__unit__class_subject__school_subject',
    'school_lesson__unit__class_subject__class_track__level',
    'school_lesson__unit__class_subject__class_track__track',
    'institute_lesson',
    'institute_lesson__subject',
    'institute_lesson__unit',
    'institute_lesson__unit__subject__field',
    'institute_lesson__unit__curriculum__specialization',
)


def strip_html_preview(html, limit=120):
    text = ' '.join(strip_tags(str(html or '')).split())
    return text[:limit]


def _resolve_school_lesson_filter(stage, class_track, subject_id, unit_id):
    from academic.models.schools.SchoolClassSubject import SchoolClassSubject
    from academic.models.schools.SchoolLesson import SchoolLesson
    from academic.models.universities.UniversityLesson import UniversityLesson

    sl_qs = SchoolLesson.objects.filter(is_deleted=False)
    ul_qs = UniversityLesson.objects.filter(is_deleted=False)
    has_school_filter = False

    stage_val = normalize_stage_value(stage)
    if stage_val is not None or class_track is not None:
        has_school_filter = True
        scs_qs = SchoolClassSubject.objects.filter(is_deleted=False)
        if stage_val is not None:
            scs_qs = scs_qs.filter(class_track__level__stage=stage_val)
        if class_track is not None:
            scs_qs = scs_qs.filter(class_track_id=class_track)
        rows = list(scs_qs.values_list('id', 'school_subject_id'))
        if not rows:
            return Q(pk__in=[])
        cs_ids = [r[0] for r in rows]
        ss_ids = list({r[1] for r in rows if r[1]})
        sl_q = Q(unit__class_subject_id__in=cs_ids)
        ul_q = Q(unit__class_subject_id__in=cs_ids)
        if ss_ids:
            sl_q |= Q(unit__school_subject_id__in=ss_ids) | Q(school_subject_id__in=ss_ids)
            ul_q |= Q(unit__school_subject_id__in=ss_ids)
        sl_qs = sl_qs.filter(sl_q)
        ul_qs = ul_qs.filter(ul_q)

    if subject_id is not None:
        has_school_filter = True
        sl_qs = sl_qs.filter(Q(school_subject_id=subject_id) | Q(unit__school_subject_id=subject_id) | Q(unit__class_subject__school_subject_id=subject_id))
        ul_qs = ul_qs.filter(Q(unit__school_subject_id=subject_id) | Q(unit__class_subject__school_subject_id=subject_id))
    if unit_id is not None:
        has_school_filter = True
        sl_qs = sl_qs.filter(unit_id=unit_id)
        ul_qs = ul_qs.filter(unit_id=unit_id)

    if not has_school_filter:
        return None
    sl_ids = list(sl_qs.values_list('id', flat=True))
    ul_ids = list(ul_qs.values_list('id', flat=True))
    if not sl_ids and not ul_ids:
        return Q(pk__in=[])
    q = Q()
    if sl_ids:
        q |= Q(school_lesson_id__in=sl_ids)
    if ul_ids:
        q |= Q(lesson_id__in=ul_ids)
    return q


def _resolve_institute_lesson_filter(field_id, edu_id, spec_id, subj_id, unit_id):
    if not any(v is not None for v in (field_id, edu_id, spec_id, subj_id, unit_id)):
        return None
    from academic.models.institutes.InstituteCurriculumSubject import InstituteCurriculumSubject
    from academic.models.institutes.InstituteLesson import InstituteLesson

    il_qs = InstituteLesson.objects.all()
    if field_id is not None:
        il_qs = il_qs.filter(
            Q(unit__subject__field_id=field_id)
            | Q(subject__field_id=field_id)
            | Q(unit__curriculum__specialization__field_id=field_id)
        )
    if edu_id is not None or spec_id is not None:
        ics_qs = InstituteCurriculumSubject.objects.filter(is_deleted=False)
        if edu_id is not None:
            ics_qs = ics_qs.filter(curriculum__specialization__education_system_id=edu_id)
        if spec_id is not None:
            ics_qs = ics_qs.filter(curriculum__specialization_id=spec_id)
        subj_ids = list(ics_qs.values_list('subject_id', flat=True).distinct())
        spec_q = Q()
        if edu_id is not None:
            spec_q &= Q(unit__curriculum__specialization__education_system_id=edu_id)
        if spec_id is not None:
            spec_q &= Q(unit__curriculum__specialization_id=spec_id)
        if subj_ids:
            spec_q = spec_q | Q(unit__subject_id__in=subj_ids) | Q(subject_id__in=subj_ids)
        il_qs = il_qs.filter(spec_q)
    if subj_id is not None:
        il_qs = il_qs.filter(Q(unit__subject_id=subj_id) | Q(subject_id=subj_id))
    if unit_id is not None:
        il_qs = il_qs.filter(unit_id=unit_id)
    il_ids = list(il_qs.values_list('id', flat=True))
    return Q(institute_lesson_id__in=il_ids) if il_ids else Q(pk__in=[])


def apply_question_hierarchy_filters(qs, qp):
    """Apply school/university/institute/date/author filters cleanly. Returns (qs, is_valid)."""
    inst_type = (qp.get('institution_type') or '').strip().lower()
    if inst_type and inst_type != 'all':
        qs = qs.filter(institution_type=inst_type)

    parsed = {}
    keys = (
        ('college', qp.get('college') or qp.get('fk_college')),
        ('department', qp.get('department') or qp.get('fk_department')),
        ('specialization', qp.get('specialization') or qp.get('fk_specialization')),
        ('semester_subject', qp.get('semester_subject') or qp.get('fk_semester_subject')),
        ('class_track', qp.get('class_track') or qp.get('class_track_id')),
        ('subject', qp.get('subject') or qp.get('subject_id')),
        ('unit', qp.get('unit')),
        ('inst_field', qp.get('institute_field') or qp.get('field')),
        ('inst_edu', qp.get('institute_education_system') or qp.get('education_system')),
        ('inst_spec', qp.get('institute_specialization')),
        ('inst_subject', qp.get('institute_subject')),
        ('author', qp.get('author')),
        ('reviewer', qp.get('reviewer')),
    )
    for key, raw in keys:
        val, ok = parse_int_param(raw)
        if not ok:
            return qs.none(), False
        parsed[key] = val

    if parsed['author'] is not None:
        qs = qs.filter(createdBy_id=parsed['author'])
    if parsed['reviewer'] is not None:
        qs = qs.filter(reviewer_id=parsed['reviewer'])

    d_from, ok = parse_date_param(qp.get('date_from'))
    if not ok:
        return qs.none(), False
    if d_from is not None:
        qs = qs.filter(created_at__date__gte=d_from)
    d_to, ok = parse_date_param(qp.get('date_to'))
    if not ok:
        return qs.none(), False
    if d_to is not None:
        qs = qs.filter(created_at__date__lte=d_to)

    if inst_type == 'institute':
        spec_val = parsed['inst_spec'] if parsed['inst_spec'] is not None else parsed['specialization']
        subj_val = parsed['inst_subject'] if parsed['inst_subject'] is not None else parsed['subject']
        il_q = _resolve_institute_lesson_filter(parsed['inst_field'], parsed['inst_edu'], spec_val, subj_val, parsed['unit'])
        if il_q is not None:
            qs = qs.filter(il_q)
    elif inst_type == 'university':
        if parsed['college'] is not None:
            qs = qs.filter(lesson__unit__semester_subject__fk_specialization__fk_college_id=parsed['college'])
        if parsed['department'] is not None:
            qs = qs.filter(lesson__unit__semester_subject__fk_specialization__fk_section_id=parsed['department'])
        if parsed['specialization'] is not None:
            qs = qs.filter(lesson__unit__semester_subject__fk_specialization_id=parsed['specialization'])
        if parsed['semester_subject'] is not None:
            qs = qs.filter(lesson__unit__semester_subject_id=parsed['semester_subject'])
        if parsed['subject'] is not None:
            sid = parsed['subject']
            qs = qs.filter(Q(lesson__unit__semester_subject__fk_subject_id=sid) | Q(lesson__subject_id=sid) | Q(lesson__unit__semester_subject__course_id=sid))
        if parsed['unit'] is not None:
            qs = qs.filter(lesson__unit_id=parsed['unit'])
    else:
        stage_raw = qp.get('stage') or qp.get('stage_id')
        sch_q = _resolve_school_lesson_filter(stage_raw, parsed['class_track'], parsed['subject'], parsed['unit'])
        if sch_q is not None:
            qs = qs.filter(sch_q)
        if parsed['college'] is not None:
            qs = qs.filter(lesson__unit__semester_subject__fk_specialization__fk_college_id=parsed['college'])
        if parsed['department'] is not None:
            qs = qs.filter(lesson__unit__semester_subject__fk_specialization__fk_section_id=parsed['department'])
        if parsed['specialization'] is not None:
            qs = qs.filter(lesson__unit__semester_subject__fk_specialization_id=parsed['specialization'])
        if parsed['semester_subject'] is not None:
            qs = qs.filter(lesson__unit__semester_subject_id=parsed['semester_subject'])
        if any(parsed[k] is not None for k in ('inst_field', 'inst_edu', 'inst_spec', 'inst_subject')):
            il_q = _resolve_institute_lesson_filter(parsed['inst_field'], parsed['inst_edu'], parsed['inst_spec'], parsed['inst_subject'], parsed['unit'])
            if il_q is not None:
                qs = qs.filter(il_q)

    return qs, True


def resolve_question_curriculum_labels(q):
    """Return (subject_name, unit_name, lesson_name, level_name, track_name) for any institution_type."""
    sl = getattr(q, 'school_lesson', None)
    il = getattr(q, 'institute_lesson', None)
    ul = getattr(q, 'lesson', None)
    if sl:
        unit = getattr(sl, 'unit', None)
        cs = getattr(unit, 'class_subject', None) if unit else None
        subj = getattr(sl, 'school_subject', None) or (getattr(unit, 'school_subject', None) if unit else None) or (getattr(cs, 'school_subject', None) if cs else None)
        ct = getattr(cs, 'class_track', None) if cs else None
        return (
            (subj.name_ar or subj.name_en) if subj else '',
            (unit.name_ar or unit.name_en) if unit else '',
            sl.name_ar or sl.name_en or f'درس #{sl.id}',
            (ct.level.name_ar or ct.level.name_en) if (ct and getattr(ct, 'level', None)) else '',
            (ct.track.name_ar or ct.track.name_en) if (ct and getattr(ct, 'track', None)) else '',
        )
    if il:
        unit = getattr(il, 'unit', None)
        subj = getattr(il, 'subject', None) or (getattr(unit, 'subject', None) if unit else None)
        spec = getattr(getattr(unit, 'curriculum', None), 'specialization', None) if unit else None
        return (
            (subj.name_ar or subj.name_en) if subj else '',
            (unit.name_ar or unit.name_en) if unit else '',
            il.name_ar or il.name_en or f'درس #{il.id}',
            'معاهد',
            (spec.name_ar or spec.name_en) if spec else '',
        )
    if ul:
        unit = getattr(ul, 'unit', None)
        ss = getattr(unit, 'semester_subject', None) if unit else None
        subj = (getattr(ss, 'course', None) or getattr(ss, 'fk_subject', None)) if ss else None
        if not subj:
            subj = getattr(ul, 'subject', None)
        spec = getattr(ss, 'fk_specialization', None) if ss else None
        return (
            (subj.name_ar or subj.name_en) if subj else '',
            (unit.name_ar or unit.name_en) if unit else '',
            ul.name_ar or ul.name_en or f'درس #{ul.id}',
            f'المستوى {ss.level}' if (ss and getattr(ss, 'level', None)) else '',
            (spec.name_ar or spec.name_en) if spec else '',
        )
    return '', '', '', '', ''
