import re
import uuid
from django.db.models import Q
from exams.models.StudentExamRegistration import StudentExamRegistration

_NATURAL_CHUNK_RE = re.compile(r'(\d+)')


def _natural_sort_key(value):
    """
    Produces a deterministic natural sort key so numeric strings like
    '2', '10', '300001', 'لجنة 2', 'لجنة 10' sort in true numerical order.
    """
    text = str(value or '').strip()
    if not text:
        return ((1, ''),)
    parts = _NATURAL_CHUNK_RE.split(text)
    key = []
    for part in parts:
        if not part:
            continue
        if part.isdigit():
            key.append((0, int(part)))
        else:
            key.append((1, part))
    return tuple(key)


def resolve_student_seat_assignment_map(student_ids, academic_year_id=None):
    """
    Bulk-load active StudentSeatAssignment per student (preferring the exam's
    academic year and regular round before retake/other years) in one query.
    """
    if not student_ids:
        return {}
    from academic.models.schools.StudentSeatAssignment import StudentSeatAssignment

    qs = StudentSeatAssignment.objects.filter(
        student_id__in=student_ids,
        is_deleted=False,
    ).select_related(
        'exam_center',
        'exam_center__governorate',
        'exam_center__directorate',
        'committee',
    )

    if academic_year_id:
        year_rows = list(qs.filter(academic_year_id=academic_year_id).order_by('is_retake', 'exam_round', '-id'))
    else:
        year_rows = []

    seat_map = {}
    for row in year_rows:
        seat_map.setdefault(row.student_id, row)

    missing_ids = [sid for sid in student_ids if sid not in seat_map]
    if missing_ids:
        for row in qs.filter(student_id__in=missing_ids).order_by('-academic_year_id', 'is_retake', 'exam_round', '-id'):
            seat_map.setdefault(row.student_id, row)
    return seat_map


def resolve_school_center_map(organization_ids, academic_year_id=None):
    """
    Bulk-load SchoolCenterDistribution mapping (school organization_id -> ExamCenter)
    so multiple schools assigned to the same ExamCenter are automatically grouped
    into one unified center during exam model distribution, even before individual
    StudentSeatAssignment records exist.
    """
    org_ids = [oid for oid in set(organization_ids) if oid]
    if not org_ids:
        return {}
    from academic.models.schools.SchoolCenterDistribution import SchoolCenterDistribution

    qs = SchoolCenterDistribution.objects.filter(
        organization_id__in=org_ids,
        is_deleted=False,
        exam_center__is_deleted=False,
    ).select_related(
        'exam_center',
        'exam_center__governorate',
        'exam_center__directorate',
    )

    center_map = {}
    if academic_year_id:
        for row in qs.filter(academic_year_id=academic_year_id).order_by('-id'):
            center_map.setdefault(row.organization_id, row.exam_center)

    missing_orgs = [oid for oid in org_ids if oid not in center_map]
    if missing_orgs:
        for row in qs.filter(organization_id__in=missing_orgs).order_by('-academic_year_id', '-id'):
            center_map.setdefault(row.organization_id, row.exam_center)
    return center_map


def resolve_registration_seat_and_center(
    student,
    assignment=None,
    school_center=None,
    fallback_seat='',
    fallback_secret='',
):
    """
    Resolve official (seat_number, secret_number, exam_center_id, committee_id)
    from synced Control seat assignments first, then Student.exam_center, then
    SchoolCenterDistribution, falling back gracefully.
    """
    seat_number = (
        str(assignment.seat_number).strip()
        if assignment and assignment.seat_number
        else (str(student.academic_number).strip() if student.academic_number else fallback_seat)
    )
    secret_number = (
        str(assignment.secret_number).strip()
        if assignment and assignment.secret_number
        else fallback_secret
    )
    exam_center_id = (
        assignment.exam_center_id
        if assignment and assignment.exam_center_id
        else (
            getattr(student, 'exam_center_id', None)
            or (school_center.id if school_center else None)
        )
    )
    committee_id = assignment.committee_id if assignment and assignment.committee_id else None
    return seat_number, secret_number, exam_center_id, committee_id


def get_eligible_students_queryset(exam, respect_control_exclusions=True):
    """
    Returns the queryset of active students eligible to be seated for the given exam,
    filtered by class track / university specialization, geographic scope, and optional
    Control subject deprivation / infraction exclusions.
    """
    from academic.models.common.Student import Student
    from academic.utils.organization_helpers import resolve_gov_and_dir_ids

    student_qs = Student.objects.filter(is_active=True, is_deleted=False)

    # Filter by class_track (Schools)
    if exam.class_track_id:
        student_qs = student_qs.filter(class_track_id=exam.class_track_id)
    elif exam.institution_type == 'university':
        try:
            sem_sub = getattr(exam.subject, 'semester_subjects', None)
            if sem_sub:
                first_ss = sem_sub.first()
                if first_ss and getattr(first_ss, 'fk_specialization_id', None):
                    student_qs = student_qs.filter(university_specialization_id=first_ss.fk_specialization_id)
        except Exception:
            pass

    # Apply Geographic Scope filtering
    target_scope_level = exam.target_scope_level or 'all'
    target_scopes = list(exam.target_scopes.filter(is_deleted=False))

    if target_scope_level == 'school' and target_scopes:
        raw_org_ids = [int(s.organization_id) for s in target_scopes if s.organization_id]
        if raw_org_ids:
            student_qs = student_qs.filter(organization_id__in=raw_org_ids)

    elif target_scope_level == 'exam_center' and target_scopes:
        center_ids = [int(s.exam_center_id) for s in target_scopes if getattr(s, 'exam_center_id', None)]
        if center_ids:
            student_qs = student_qs.filter(
                Q(exam_center_id__in=center_ids) |
                Q(seat_assignments__exam_center_id__in=center_ids, seat_assignments__is_deleted=False) |
                Q(organization__exam_center_distributions__exam_center_id__in=center_ids,
                  organization__exam_center_distributions__is_deleted=False)
            ).distinct()

    elif target_scope_level == 'directorate' and target_scopes:
        raw_dir_ids = [s.directorate_id for s in target_scopes if s.directorate_id]
        if raw_dir_ids:
            resolved = resolve_gov_and_dir_ids(dir_ids=raw_dir_ids)
            d_orgs, d_geos = resolved['dir_org_ids'], resolved['dir_geo_ids']
            student_qs = student_qs.filter(
                Q(directorate_id__in=d_geos) |
                Q(organization__fk_directorate_id__in=d_geos) |
                Q(organization__fk_parent_organization_id__in=d_orgs)
            )

    elif target_scope_level == 'governorate' and target_scopes:
        raw_gov_ids = [s.governorate_id for s in target_scopes if s.governorate_id]
        if raw_gov_ids:
            resolved = resolve_gov_and_dir_ids(gov_ids=raw_gov_ids)
            g_orgs, g_geos = resolved['gov_org_ids'], resolved['gov_geo_ids']
            student_qs = student_qs.filter(
                Q(directorate__fk_governorate_id__in=g_geos) |
                Q(organization__fk_governorate_id__in=g_geos) |
                Q(organization__fk_parent_organization__fk_parent_organization_id__in=g_orgs)
            )
    else:
        # Fallback: exam-level fields
        if exam.directorate_id:
            student_qs = student_qs.filter(
                Q(directorate_id=exam.directorate_id) |
                Q(organization__fk_directorate_id=exam.directorate_id)
            )
        elif exam.governorate_id:
            student_qs = student_qs.filter(
                Q(directorate__fk_governorate_id=exam.governorate_id) |
                Q(organization__fk_governorate_id=exam.governorate_id)
            )

    if respect_control_exclusions and getattr(exam, 'institution_type', 'school') == 'school':
        student_qs = _exclude_control_barred_students(student_qs, exam)

    return student_qs


def _exclude_control_barred_students(student_qs, exam):
    """
    Exclude students barred from this subject/exam in synced Control records
    (status 0.3 cheating / 0.4 deprived / 0.5 exempt, or enforced barring sanctions).
    If no subject enrollment records exist yet for this (year, class_subject),
    only enforced global/subject sanctions are checked so non-Control exams stay unaffected.
    """
    from academic.choices.school_choices import InfractionSanctionTypeChoice, StudentSubjectStatusChoice
    from academic.models.schools.StudentInfractionRecord import StudentInfractionRecord
    from academic.models.schools.StudentSubjectEnrollment import StudentSubjectEnrollment

    excluded_ids = set()
    year_id = getattr(exam, 'year_id', None)
    class_subject_id = getattr(exam, 'class_subject_id', None)

    if class_subject_id:
        subj_qs = StudentSubjectEnrollment.objects.filter(
            class_subject_id=class_subject_id,
            is_deleted=False,
        )
        if year_id:
            subj_qs = subj_qs.filter(academic_year_id=year_id)
        if subj_qs.exists():
            barred_statuses = list(StudentSubjectStatusChoice.BARRED_CODES)
            excluded_ids.update(
                subj_qs.filter(status__in=barred_statuses).values_list('student_id', flat=True)
            )

    global_sanctions = [
        InfractionSanctionTypeChoice.DEPRIVATION_ROUND,
        InfractionSanctionTypeChoice.TWO_YEARS_BAN,
    ]
    inf_qs = StudentInfractionRecord.objects.filter(
        is_deleted=False,
        is_enforced=True,
    )
    if year_id:
        inf_qs = inf_qs.filter(academic_year_id=year_id)
    if class_subject_id:
        inf_qs = inf_qs.filter(
            (Q(class_subject_id=class_subject_id) & Q(sanction_type__in=list(StudentInfractionRecord.BARRING_SANCTIONS)))
            | Q(sanction_type__in=global_sanctions)
        )
    else:
        inf_qs = inf_qs.filter(sanction_type__in=global_sanctions)

    excluded_ids.update(inf_qs.values_list('student_id', flat=True))
    if excluded_ids:
        student_qs = student_qs.exclude(id__in=excluded_ids)
    return student_qs


def _resolve_student_geo_and_center(student, assignment, school_center):
    """
    Computes the authoritative (gov_id, dir_id, exam_center, committee) context
    for one student without issuing extra DB queries.
    """
    from academic.utils.organization_helpers import resolve_core_org_geo_ids

    exam_center = (
        assignment.exam_center
        if assignment and assignment.exam_center_id
        else (
            getattr(student, 'exam_center', None)
            if getattr(student, 'exam_center_id', None)
            else school_center
        )
    )
    committee = assignment.committee if assignment and assignment.committee_id else None

    org_gov_id, org_dir_id = resolve_core_org_geo_ids(student.organization)
    dir_id = (
        (exam_center.directorate_id if exam_center and exam_center.directorate_id else None)
        or student.directorate_id
        or org_dir_id
    )
    gov_id = (
        (exam_center.governorate_id if exam_center and exam_center.governorate_id else None)
        or (getattr(student.directorate, 'fk_governorate_id', None) if student.directorate else None)
        or org_gov_id
    )
    return gov_id, dir_id, exam_center, committee


def _build_distribution_sort_key(entry):
    """
    Ministry-grade deterministic seating sort order:
        Governorate -> Directorate -> Exam Center (or School fallback)
        -> Committee -> Official Seat Number -> Student ID

    Guarantees that any K consecutive seated students inside an Exam Center /
    Committee (even when multiple schools are merged into the same center)
    receive K strictly distinct models (zero adjacent duplicates).
    """
    gov_id = entry['gov_id'] or 0
    dir_id = entry['dir_id'] or 0
    exam_center = entry['exam_center']
    committee = entry['committee']
    student = entry['student']

    if exam_center is not None:
        # Group ALL merged schools strictly under their shared ExamCenter
        hall_key = (0, _natural_sort_key(exam_center.code or exam_center.name_ar), exam_center.id)
    else:
        # Clean fallback when no ExamCenter is configured yet: group by school
        org_name = getattr(student.organization, 'name_ar', '') if student.organization else ''
        hall_key = (1, _natural_sort_key(org_name), student.organization_id or 0)

    if committee is not None:
        committee_key = (0, _natural_sort_key(committee.name), committee.id)
    else:
        committee_key = (1, ((1, ''),), 0)

    seat_key = _natural_sort_key(entry['seat_sort_value'])
    return (gov_id, dir_id, hall_key, committee_key, seat_key, student.id)


def _match_model_region_group(entry, model_region_assignments):
    """Returns matching model_group_index if regional model groups are configured, else None."""
    if not model_region_assignments:
        return None
    s_org_id = entry['student'].organization_id
    s_dir_id = entry['dir_id']
    s_gov_id = entry['gov_id']

    for assign in model_region_assignments:
        g_idx = assign.model_group_index
        try:
            if assign.organization_id and s_org_id and int(assign.organization_id) == int(s_org_id):
                return g_idx
            if assign.directorate_id and s_dir_id and int(assign.directorate_id) == int(s_dir_id):
                return g_idx
            if assign.governorate_id and s_gov_id and int(assign.governorate_id) == int(s_gov_id):
                return g_idx
        except (ValueError, TypeError):
            continue
    return None


def _ensure_student_user_ids(students):
    """Ensure every student has a linked auth User (creating missing accounts only when needed)."""
    missing = [s for s in students if not s.user_id]
    if not missing:
        return

    from django.contrib.auth import get_user_model
    from OpenSoftCoreV41.usermanager.models.UserType import UserType

    User = get_user_model()
    ut = UserType.objects.filter(name_en__iexact="student").first() or UserType.objects.first()

    for student in missing:
        try:
            username = f"std_{student.academic_number or student.id}"
            u_defaults = {
                'first_name': (student.name_ar or 'طالب')[:30],
                'is_active': True,
            }
            if ut:
                u_defaults['fk_user_type_id'] = ut.id
            u, _ = User.objects.get_or_create(username=username, defaults=u_defaults)
            student.user = u
            student.save(update_fields=['user'])
        except Exception:
            pass


def _freeze_versions_keys(versions, user=None):
    """Idempotently freeze SHA-256 answer keys for all provided exam versions."""
    for v in versions:
        try:
            if v.key_status != v.KeyStatus.FROZEN:
                v.freeze_key(user=user)
        except Exception:
            pass


def register_students_for_exam(exam, user=None):
    """
    Single authoritative engine to seat & distribute students for an officially
    approved exam across its active versions (e.g., 25 or 30 models):

    1. Resolves each student's official seat number, ExamCenter (merging multiple
       schools assigned to the same center), and Committee.
    2. Sorts students deterministically by:
         Governorate -> Directorate -> ExamCenter (or School) -> Committee -> SeatNumber
    3. Distributes active models cyclically (continuous round-robin) so every K
       adjacent seats inside any center/committee receive K strictly distinct models
       while keeping model usage balanced nationwide.
    4. Freezes cryptographic SHA-256 answer keys for all versions.
    """
    created_versions = list(
        exam.versions.filter(is_deleted=False).order_by('sequence_order', 'versionCode', 'id')
    )
    if not created_versions:
        return 0

    existing_count = StudentExamRegistration.objects.filter(
        examVersion__exam=exam, is_deleted=False
    ).count()
    if existing_count > 0:
        _freeze_versions_keys(created_versions, user=user)
        return existing_count

    student_qs = get_eligible_students_queryset(exam)
    students = list(
        student_qs.select_related(
            'directorate',
            'directorate__fk_governorate',
            'organization',
            'organization__fk_parent_organization',
            'organization__fk_parent_organization__fk_parent_organization',
            'exam_center',
            'exam_center__governorate',
            'exam_center__directorate',
        )
    )
    if not students:
        _freeze_versions_keys(created_versions, user=user)
        return 0

    exam_year_id = getattr(exam, 'year_id', None)
    seat_map = resolve_student_seat_assignment_map([s.id for s in students], exam_year_id)
    school_center_map = resolve_school_center_map([s.organization_id for s in students], exam_year_id)

    # Assemble enriched records and sort strictly by Center -> Committee -> SeatNumber
    entries = []
    for student in students:
        assignment = seat_map.get(student.id)
        school_center = school_center_map.get(student.organization_id)
        gov_id, dir_id, exam_center, committee = _resolve_student_geo_and_center(
            student, assignment, school_center
        )
        seat_sort_value = (
            str(assignment.seat_number).strip()
            if assignment and assignment.seat_number
            else str(student.academic_number or student.id)
        )
        entries.append({
            'student': student,
            'assignment': assignment,
            'school_center': school_center,
            'gov_id': gov_id,
            'dir_id': dir_id,
            'exam_center': exam_center,
            'committee': committee,
            'seat_sort_value': seat_sort_value,
        })

    entries.sort(key=_build_distribution_sort_key)

    _ensure_student_user_ids([e['student'] for e in entries])

    # Build group index -> ordered versions mapping
    group_versions_map = {}
    for v in created_versions:
        g_idx = getattr(v, 'model_group_index', 0)
        group_versions_map.setdefault(g_idx, []).append(v)

    group_counters = {g_idx: 0 for g_idx in group_versions_map}
    global_counter = 0
    num_versions = len(created_versions)
    model_region_assignments = list(exam.model_region_assignments.filter(is_deleted=False))

    registrations_to_create = []
    for idx, entry in enumerate(entries):
        student = entry['student']
        assigned_group_idx = _match_model_region_group(entry, model_region_assignments)

        if assigned_group_idx is not None and group_versions_map.get(assigned_group_idx):
            vers = group_versions_map[assigned_group_idx]
            c = group_counters[assigned_group_idx]
            version = vers[c % len(vers)]
            group_counters[assigned_group_idx] += 1
        else:
            version = created_versions[global_counter % num_versions]
            global_counter += 1

        fallback_seat = f"{exam.uniqueCode}-{str(idx + 1).zfill(4)}"
        fallback_secret = f"S{uuid.uuid4().hex[:6].upper()}"
        seat_number, secret_number, exam_center_id, committee_id = resolve_registration_seat_and_center(
            student,
            assignment=entry['assignment'],
            school_center=entry['school_center'],
            fallback_seat=fallback_seat,
            fallback_secret=fallback_secret,
        )

        registrations_to_create.append(StudentExamRegistration(
            student_id=student.user_id,
            student_profile=student,
            examVersion=version,
            exam_center_id=exam_center_id,
            committee_id=committee_id,
            seatNumber=seat_number,
            secretNumber=secret_number,
            isPresent=False,
        ))

    if registrations_to_create:
        StudentExamRegistration.objects.bulk_create(
            registrations_to_create,
            batch_size=1000,
            ignore_conflicts=True,
        )

    _freeze_versions_keys(created_versions, user=user)
    return len(registrations_to_create)
