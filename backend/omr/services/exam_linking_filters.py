"""Filter helpers for /api/omr/exam-linking/ (ExamLinkingMVS).

Fixes QA-009 root causes without touching Core packages:
1. Separates common.Governorate/Directorate IDs from CoreOrg IDs to avoid collisions.
2. Prevents school stage/class_track filters from leaking exams bound to another class_track.
3. Resolves subject IDs by institution_type (checking school_subject_id) with no ID collisions.
4. Returns empty queryset for institute hierarchy filters (no HTTP 500 FieldError) because
   Exam has no FK to InstituteField/EducationSystem/Specialization/InstituteSubject yet.
"""

from django.db.models import Q

from academic.choices.school_choices import normalize_stage_value
from exams.models.StudentExamRegistration import StudentExamRegistration
from omr.utils.center_helpers import build_registration_center_q, parse_center_filters
from OpenSoftCoreV41.common.models.Branch import Organization as CoreOrg
from OpenSoftCoreV41.common.models.Directorate import Directorate
from OpenSoftCoreV41.common.models.Governorate import Governorate

_DIR_PREFIXES = ('إدارة التربية والتعليم - مديرية ', 'إدارة التربية والتعليم - ')
_GOV_PREFIX = 'مكتب التربية والتعليم - '


def parse_int_list(raw):
    if raw is None:
        return []
    return [int(x.strip()) for x in str(raw).split(',') if x.strip().isdigit()]


def clean_directorate_name(name):
    text = str(name or '')
    for prefix in _DIR_PREFIXES:
        text = text.replace(prefix, '')
    return text.strip()


def clean_governorate_name(name):
    return str(name or '').replace(_GOV_PREFIX, '').strip()


def _resolve_school_subject(sid, SchoolSubject, UniversitySubject):
    ss = SchoolSubject.objects.filter(id=sid, is_deleted=False).first()
    if not ss:
        return None
    univ_ids = set()
    exact_names = set()
    if ss.name_ar:
        name = ss.name_ar.strip()
        exact_names.add(name)
        univ_ids.update(
            UniversitySubject.objects.filter(name_ar__iexact=name, is_deleted=False).values_list('id', flat=True)
        )
    return univ_ids, {sid}, exact_names


def resolve_subject_filter(subj_val, institution_type=None):
    """Return (university_ids, school_ids, exact_names, text_names)."""
    if not subj_val or str(subj_val).strip() == 'all':
        return [], [], [], []
    raw = str(subj_val).strip()
    inst = (institution_type or '').strip().lower()
    from academic.models.schools.SchoolSubject import SchoolSubject
    from academic.models.universities.UniversitySubject import UniversitySubject

    univ_ids, school_ids, exact_names, text_names = set(), set(), set(), set()
    if raw.isdigit():
        sid = int(raw)
        if inst == 'university':
            us = UniversitySubject.objects.filter(id=sid, is_deleted=False).first()
            univ_ids.add(sid)
            if us and us.name_ar:
                exact_names.add(us.name_ar.strip())
        elif inst == 'school':
            school_ids.add(sid)
            resolved = _resolve_school_subject(sid, SchoolSubject, UniversitySubject)
            if resolved:
                univ_ids, school_ids, exact_names = resolved
        else:
            # 'all' mode uses auto-list name="Subject" (SchoolSubject IDs).
            resolved = _resolve_school_subject(sid, SchoolSubject, UniversitySubject)
            if resolved:
                univ_ids, school_ids, exact_names = resolved
            else:
                us = UniversitySubject.objects.filter(id=sid, is_deleted=False).first()
                univ_ids.add(sid)
                if us and us.name_ar:
                    exact_names.add(us.name_ar.strip())
    else:
        text_names.add(raw)
        school_ids.update(SchoolSubject.objects.filter(name_ar__icontains=raw, is_deleted=False).values_list('id', flat=True))
        univ_ids.update(
            UniversitySubject.objects.filter(Q(name_ar__icontains=raw) | Q(name_en__icontains=raw), is_deleted=False).values_list('id', flat=True)
        )
    return list(univ_ids), list(school_ids), list(exact_names), list(text_names)


def _add_names(target, raw_name, cleaner):
    if raw_name:
        target.add(raw_name.strip())
    clean = cleaner(raw_name)
    if clean:
        target.add(clean)
    return clean


def resolve_directorate_scope(raw_value, *, is_org_id=False):
    """Return (dir_names, child_school_names, fk_dir_ids, display_name)."""
    if not raw_value or str(raw_value).strip() == 'all':
        return [], [], [], None
    dir_names, fk_dir_ids, child_school_names, display_name = set(), set(), [], None
    ids = parse_int_list(raw_value)
    if not ids:
        raw_str = str(raw_value).strip()
        clean = _add_names(dir_names, raw_str, clean_directorate_name)
        return list(dir_names), [], [], clean or raw_str

    if is_org_id:
        core_dirs = list(CoreOrg.objects.filter(id__in=ids, company_level=40))
    else:
        fk_dir_ids.update(ids)
        core_dirs = list(CoreOrg.objects.filter(fk_directorate_id__in=ids, company_level=40))
        for d in Directorate.objects.filter(id__in=ids):
            clean = _add_names(dir_names, d.name_ar, clean_directorate_name)
            display_name = display_name or clean

    core_dir_ids = [cd.id for cd in core_dirs]
    for cd in core_dirs:
        clean = _add_names(dir_names, cd.name_ar, clean_directorate_name)
        display_name = display_name or clean
        if cd.fk_directorate_id:
            fk_dir_ids.add(cd.fk_directorate_id)

    if core_dir_ids:
        child_school_names = list(
            CoreOrg.objects.filter(company_level=50, fk_parent_organization__in=core_dir_ids, is_deleted=False).values_list('name_ar', flat=True)
        )
    return list(dir_names), child_school_names, list(fk_dir_ids), display_name


def resolve_governorate_scope(raw_value, *, is_org_id=False):
    """Return (gov_names, child_school_names, gov_ids)."""
    if not raw_value or str(raw_value).strip() == 'all':
        return [], [], []
    gov_names, gov_ids, child_school_names = set(), set(), []
    ids = parse_int_list(raw_value)
    if not ids:
        _add_names(gov_names, str(raw_value).strip(), clean_governorate_name)
        return list(gov_names), [], []

    if is_org_id:
        core_offs = list(CoreOrg.objects.filter(id__in=ids, company_level=30))
    else:
        gov_ids.update(ids)
        core_offs = list(CoreOrg.objects.filter(fk_governorate_id__in=ids, company_level=30))
        for g in Governorate.objects.filter(id__in=ids):
            _add_names(gov_names, g.name_ar, clean_governorate_name)

    core_off_ids = [co.id for co in core_offs]
    for co in core_offs:
        _add_names(gov_names, co.name_ar, clean_governorate_name)
        if co.fk_governorate_id:
            gov_ids.add(co.fk_governorate_id)

    if core_off_ids:
        child_dir_ids = list(
            CoreOrg.objects.filter(company_level=40, fk_parent_organization__in=core_off_ids, is_deleted=False).values_list('id', flat=True)
        )
        if child_dir_ids:
            child_school_names = list(
                CoreOrg.objects.filter(company_level=50, fk_parent_organization__in=child_dir_ids, is_deleted=False).values_list('name_ar', flat=True)
            )
    return list(gov_names), child_school_names, list(gov_ids)


def build_registration_directorate_q(dir_names, child_school_names, fk_dir_ids):
    q = Q()
    if dir_names:
        q |= Q(student_profile__directorate__name_ar__in=dir_names)
    if child_school_names:
        q |= Q(student_profile__organization__name_ar__in=child_school_names)
    if fk_dir_ids:
        q |= Q(student_profile__directorate_id__in=fk_dir_ids) | Q(student_profile__organization__fk_directorate_id__in=fk_dir_ids)
    return q if q.children else Q(pk__in=[])


def build_registration_governorate_q(gov_names, child_school_names, gov_ids):
    q = Q()
    if gov_names:
        q |= Q(student_profile__directorate__fk_governorate__name_ar__in=gov_names)
    if child_school_names:
        q |= Q(student_profile__organization__name_ar__in=child_school_names)
    if gov_ids:
        q |= Q(student_profile__directorate__fk_governorate_id__in=gov_ids) | Q(student_profile__organization__fk_governorate_id__in=gov_ids)
    return q if q.children else Q(pk__in=[])


def get_geo_params(request):
    """Return (school_val, dir_val, dir_is_org, gov_val, gov_is_org)."""
    qp = request.query_params
    school_val = qp.get('school_id') or qp.get('school') or qp.get('organization')
    if qp.get('directorate'):
        dir_val, dir_is_org = qp.get('directorate'), False
    else:
        dir_val = qp.get('directorate_id')
        dir_is_org = bool(dir_val)
    gov_raw = qp.get('governorate') or qp.get('governorate_id') or qp.get('gov_id')
    if gov_raw:
        return school_val, dir_val, dir_is_org, gov_raw, False
    office_raw = qp.get('office_id') or qp.get('office')
    return school_val, dir_val, dir_is_org, office_raw, bool(office_raw)


def apply_subject_filter(qs, subject_id, institution_type=None, *, prefix=''):
    u_ids, s_ids, exact_names, text_names = resolve_subject_filter(subject_id, institution_type)
    subj_q = Q()
    if u_ids:
        subj_q |= Q(**{f'{prefix}subject_id__in': u_ids})
    if s_ids:
        subj_q |= Q(**{f'{prefix}school_subject_id__in': s_ids})
    for sn in exact_names:
        subj_q |= (
            Q(**{f'{prefix}school_subject__name_ar__iexact': sn})
            | Q(**{f'{prefix}subject__name_ar__iexact': sn})
            | Q(**{f'{prefix}subject__name_en__iexact': sn})
        )
    for sn in text_names:
        subj_q |= (
            Q(**{f'{prefix}school_subject__name_ar__icontains': sn})
            | Q(**{f'{prefix}subject__name_ar__icontains': sn})
            | Q(**{f'{prefix}subject__name_en__icontains': sn})
        )
    return qs.filter(subj_q if subj_q.children else Q(pk__in=[]))


def apply_hierarchy_filters(qs, qp, *, prefix=''):
    """Apply school, university, and institute hierarchy filters safely with optional relation prefix."""
    stage_val = normalize_stage_value(qp.get('stage') or qp.get('stage_id'))
    if stage_val is not None:
        qs = qs.filter(
            Q(**{f'{prefix}class_track__level__stage': stage_val})
            | (Q(**{f'{prefix}class_track__isnull': True}) & Q(**{f'{prefix}subject__class_subjects__class_track__level__stage': stage_val}))
        )
    for params, direct_lookup, fallback_lookup in (
        (('class_track', 'class_track_id'), f'{prefix}class_track_id', f'{prefix}subject__class_subjects__class_track_id'),
        (('level', 'level_id'), f'{prefix}class_track__level_id', f'{prefix}subject__class_subjects__class_track__level_id'),
        (('track', 'track_id'), f'{prefix}class_track__track_id', f'{prefix}subject__class_subjects__class_track__track_id'),
    ):
        raw = qp.get(params[0]) or qp.get(params[1])
        if raw and str(raw).strip() != 'all':
            if not str(raw).strip().isdigit():
                return qs.none()
            val = int(str(raw).strip())
            qs = qs.filter(Q(**{direct_lookup: val}) | (Q(**{f'{prefix}class_track__isnull': True}) & Q(**{fallback_lookup: val})))

    for params, lookup in (
        (('college', 'fk_college'), f'{prefix}subject__semester_subjects__fk_specialization__fk_college_id'),
        (('department', 'fk_department', 'section'), f'{prefix}subject__semester_subjects__fk_specialization__fk_section_id'),
        (('specialization', 'fk_specialization'), f'{prefix}subject__semester_subjects__fk_specialization_id'),
        (('semester_subject', 'fk_semester_subject'), f'{prefix}subject__semester_subjects__id'),
    ):
        raw = next((qp.get(p) for p in params if qp.get(p)), None)
        if raw and str(raw).strip() != 'all':
            if not str(raw).strip().isdigit():
                return qs.none()
            qs = qs.filter(**{lookup: int(str(raw).strip())})

    # Exam has no FK to Institute* models yet -> return empty honestly (no HTTP 500)
    if any(qp.get(k) not in (None, '', 'all') for k in ('institute_field', 'institute_education_system', 'institute_specialization', 'institute_subject')):
        return qs.none()
    return qs


def apply_exam_linking_filters(qs, request):
    """Apply all filters to ExamLinkingMVS.list(); returns (qs, filtered_dir_name, filtered_sch_name)."""
    qp = request.query_params
    search = (qp.get('search') or '').strip()
    institution_type = (qp.get('institution_type') or '').strip()
    subject_id = qp.get('subject')

    if search:
        qs = qs.filter(Q(title__icontains=search) | Q(uniqueCode__icontains=search))
    if institution_type and institution_type != 'all':
        qs = qs.filter(institution_type=institution_type)
    if subject_id and str(subject_id).strip() != 'all':
        qs = apply_subject_filter(qs, subject_id, institution_type)

    filtered_dir_name = None
    filtered_sch_name = None

    center_ids, center_tokens = parse_center_filters(request)
    if center_ids or center_tokens:
        center_eids = StudentExamRegistration.objects.filter(is_deleted=False).filter(
            build_registration_center_q(center_ids, center_tokens)
        ).values_list('examVersion__exam_id', flat=True).distinct()
        qs = qs.filter(id__in=center_eids)

    school_val, dir_val, dir_is_org, gov_val, gov_is_org = get_geo_params(request)
    if school_val and school_val != 'all':
        sch_ids = parse_int_list(school_val)
        matched_names = (
            list(CoreOrg.objects.filter(id__in=sch_ids, is_deleted=False).values_list('name_ar', flat=True))
            if sch_ids
            else [str(school_val).strip()]
        )
        filtered_sch_name = matched_names[0] if matched_names else None
        reg_q = (Q(student_profile__organization_id__in=sch_ids) if sch_ids else Q()) | (
            Q(student_profile__organization__name_ar__in=matched_names) if matched_names else Q()
        )
        sch_eids = StudentExamRegistration.objects.filter(is_deleted=False).filter(
            reg_q if reg_q.children else Q(pk__in=[])
        ).values_list('examVersion__exam_id', flat=True).distinct()
        qs = qs.filter(Q(id__in=sch_eids) | (Q(target_scopes__organization_id__in=sch_ids) if sch_ids else Q()))
    elif dir_val and dir_val != 'all':
        dir_names, child_schools, fk_dir_ids, filtered_dir_name = resolve_directorate_scope(dir_val, is_org_id=dir_is_org)
        dir_eids = StudentExamRegistration.objects.filter(is_deleted=False).filter(
            build_registration_directorate_q(dir_names, child_schools, fk_dir_ids)
        ).values_list('examVersion__exam_id', flat=True).distinct()
        dir_q = Q(id__in=dir_eids) | (Q(directorate_id__in=fk_dir_ids) if fk_dir_ids else Q())
        for d_name in dir_names:
            dir_q |= Q(directorate__name_ar__icontains=d_name)
        qs = qs.filter(dir_q)
    elif gov_val and gov_val != 'all':
        gov_names, child_schools, gov_ids = resolve_governorate_scope(gov_val, is_org_id=gov_is_org)
        gov_eids = StudentExamRegistration.objects.filter(is_deleted=False).filter(
            build_registration_governorate_q(gov_names, child_schools, gov_ids)
        ).values_list('examVersion__exam_id', flat=True).distinct()
        off_q = Q(id__in=gov_eids) | (Q(governorate_id__in=gov_ids) if gov_ids else Q())
        for g_name in gov_names:
            off_q |= Q(governorate__name_ar__icontains=g_name)
        qs = qs.filter(off_q)

    qs = apply_hierarchy_filters(qs, qp)
    return qs.distinct(), filtered_dir_name, filtered_sch_name
