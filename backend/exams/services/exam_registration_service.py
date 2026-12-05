import uuid
from django.db.models import Q
from exams.models.StudentExamRegistration import StudentExamRegistration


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
    ).select_related('exam_center', 'committee')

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


def resolve_registration_seat_and_center(student, assignment=None, fallback_seat='', fallback_secret=''):
    """
    Resolve official (seat_number, secret_number, exam_center_id, committee_id)
    from synced Control seat assignments first, falling back gracefully.
    """
    seat_number = (
        str(assignment.seat_number).strip()
        if assignment and assignment.seat_number
        else (str(student.academic_number) if student.academic_number else fallback_seat)
    )
    secret_number = (
        str(assignment.secret_number).strip()
        if assignment and assignment.secret_number
        else fallback_secret
    )
    exam_center_id = (
        assignment.exam_center_id
        if assignment and assignment.exam_center_id
        else getattr(student, 'exam_center_id', None)
    )
    committee_id = assignment.committee_id if assignment and assignment.committee_id else None
    return seat_number, secret_number, exam_center_id, committee_id

def get_eligible_students_queryset(exam):
    """
    Returns the queryset of active students eligible to be seated for the given exam,
    filtered by class track / university specialization and geographic scope.
    """
    from academic.models.common.Student import Student
    from academic.utils.organization_helpers import resolve_gov_and_dir_ids, resolve_core_org_geo_ids
    from django.db.models import Q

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
                Q(seat_assignments__exam_center_id__in=center_ids, seat_assignments__is_deleted=False)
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

    return student_qs


def register_students_for_exam(exam, user=None):
    """
    Registers and distributes students for an officially approved exam across its versions,
    respecting class track / specialization, geographic scope, and model-region assignments.
    Also cryptographically freezes answer keys for the exam models.
    Returns the count of registered students.
    """
    from academic.utils.organization_helpers import resolve_core_org_geo_ids

    created_versions = list(exam.versions.filter(is_deleted=False).order_by('sequence_order', 'versionCode', 'id'))
    if not created_versions:
        return 0

    existing_count = StudentExamRegistration.objects.filter(examVersion__exam=exam, is_deleted=False).count()
    if existing_count > 0:
        # Already registered! Freeze keys if needed and return existing count
        for v in created_versions:
            try:
                if v.key_status != v.KeyStatus.FROZEN:
                    v.freeze_key(user=user)
            except Exception:
                pass
        return existing_count

    student_qs = get_eligible_students_queryset(exam)
    students = list(
        student_qs.select_related(
            'directorate',
            'organization',
            'organization__fk_parent_organization',
            'organization__fk_parent_organization__fk_parent_organization',
        ).order_by('academic_number')
    )
    if not students:
        for v in created_versions:
            try:
                if v.key_status != v.KeyStatus.FROZEN:
                    v.freeze_key(user=user)
            except Exception:
                pass
        return 0

    # Build group index -> versions mapping
    group_versions_map = {}
    for v in created_versions:
        g_idx = getattr(v, 'model_group_index', 0)
        group_versions_map.setdefault(g_idx, []).append(v)

    group_counters = {g_idx: 0 for g_idx in group_versions_map}
    global_counter = 0
    num_versions = len(created_versions)

    model_region_assignments = list(exam.model_region_assignments.filter(is_deleted=False))
    seat_map = resolve_student_seat_assignment_map([s.id for s in students], getattr(exam, 'year_id', None))

    registrations_to_create = []

    for idx, student in enumerate(students):
        assigned_group_idx = None
        if model_region_assignments:
            s_org_id = student.organization_id
            s_gov_id, s_dir_id = resolve_core_org_geo_ids(student.organization)
            if student.directorate:
                s_dir_id = student.directorate_id
                s_gov_id = getattr(student.directorate, 'fk_governorate_id', None) or s_gov_id
            else:
                s_dir_id = student.directorate_id or s_dir_id

            for assign in model_region_assignments:
                g_idx = assign.model_group_index
                a_org = assign.organization_id
                a_dir = assign.directorate_id
                a_gov = assign.governorate_id

                try:
                    if a_org and s_org_id and int(a_org) == int(s_org_id):
                        assigned_group_idx = g_idx
                        break
                    elif a_dir and s_dir_id and int(a_dir) == int(s_dir_id):
                        assigned_group_idx = g_idx
                        break
                    elif a_gov and s_gov_id and int(a_gov) == int(s_gov_id):
                        assigned_group_idx = g_idx
                        break
                except (ValueError, TypeError):
                    pass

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
            assignment=seat_map.get(student.id),
            fallback_seat=fallback_seat,
            fallback_secret=fallback_secret,
        )

        user_id = student.user_id
        if not user_id:
            try:
                from django.contrib.auth import get_user_model
                from OpenSoftCoreV41.usermanager.models.UserType import UserType
                User = get_user_model()
                ut = UserType.objects.filter(name_en__iexact="student").first() or UserType.objects.first()
                username = f"std_{student.academic_number or student.id}"
                u_defaults = {
                    'first_name': (student.name_ar or 'طالب')[:30],
                    'is_active': True
                }
                if ut:
                    u_defaults['fk_user_type_id'] = ut.id
                u, _ = User.objects.get_or_create(username=username, defaults=u_defaults)
                student.user = u
                student.save(update_fields=['user'])
                user_id = u.id
            except Exception:
                pass

        registrations_to_create.append(StudentExamRegistration(
            student_id=user_id,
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
            ignore_conflicts=True
        )

    # Freeze keys for all versions upon official approval
    for v in created_versions:
        try:
            if v.key_status != v.KeyStatus.FROZEN:
                v.freeze_key(user=user)
        except Exception:
            pass

    return len(registrations_to_create)

