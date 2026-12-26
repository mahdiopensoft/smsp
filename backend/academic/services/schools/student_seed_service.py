"""Shared fast, idempotent seeding engine for Grade 9 and Grade 12 students.

Guarantees strictly unique 4-part student names and 3-part guardian names across both grades
via mixed-radix indexing (`build_unique_family_identity`), with disjoint academic numbers,
seat numbers, secret numbers, PSN codes, phones, and guardian IDs.
"""
from __future__ import annotations

import os
import shutil
from collections import Counter
from datetime import date

from django.conf import settings
from django.core.management import CommandError
from django.core.management.color import no_style
from django.db import connection, transaction
from django.utils import timezone

from OpenSoftCoreV41.common.models.Branch import Organization
from OpenSoftCoreV41.common.models.Country import Country
from academic.choices.common_choices import IdentifyTypeChoice
from academic.choices.school_choices import ClassPhaseChoice, StudentSubjectStatusChoice
from academic.models import (
    AcademicYear,
    ExamCenter,
    ExamCommittee,
    Guardian,
    SchoolClassSubject,
    SchoolClassTrack,
    Student,
    StudentEnrollment,
    StudentSeatAssignment,
    StudentSubjectEnrollment,
)
from academic.services.schools.grade9_seed_constants import (
    BOYS_SCHOOL_PKS,
    GIRLS_SCHOOL_PKS,
    GUARDIAN_JOBS,
    PHOTO_REL_PATH,
    SCHOOL_PKS,
    SCHOOL_TO_CENTER_CODE,
    build_unique_family_identity,
)

GRADE_CONFIGS = {
    "g9": {
        "label": "Grade 9",
        "stage": ClassPhaseChoice.PREPARATORY,
        "level_order": 9,
        "fallback_track_id": 9,
        "student_prefix": "G9",
        "psn_prefix": "PSN",
        "guardian_prefix": "9901",
        "acad_offset": 0,
        "acad_multiplier": 10000,
        "seat_base": 900000,
        "secret_base": 500000,
        "phone_base": 3000000,
        "home_base": 500000,
        "birth_years": (2010, 2011),
        "name_offset": 0,
    },
    "g12": {
        "label": "Grade 12 Scientific",
        "stage": ClassPhaseChoice.SECONDARY,
        "level_order": 12,
        "fallback_track_id": 13,
        "preferred_track_id": 13,
        "student_prefix": "G12",
        "psn_prefix": "PSN12",
        "guardian_prefix": "9912",
        "acad_offset": 120000,
        "acad_multiplier": 100000,
        "seat_base": 1200000,
        "secret_base": 700000,
        "phone_base": 6000000,
        "home_base": 800000,
        "birth_years": (2007, 2008),
        "name_offset": 10000,
    },
}


def _ensure_student_photo():
    photo_abs = os.path.join(settings.MEDIA_ROOT, PHOTO_REL_PATH)
    if os.path.isfile(photo_abs):
        return
    fixture_photo = os.path.join(settings.BASE_DIR, "scripts", "fixtures", "hierarchy", "assets", "student_default.png")
    if os.path.isfile(fixture_photo):
        os.makedirs(os.path.dirname(photo_abs), exist_ok=True)
        shutil.copy2(fixture_photo, photo_abs)
        return
    raise CommandError(f"Default student photo missing at {photo_abs} and {fixture_photo}")


def _resolve_track(cfg):
    preferred_id = cfg.get("preferred_track_id")
    if preferred_id:
        track = SchoolClassTrack.objects.select_related("level", "track").filter(
            id=preferred_id, is_deleted=False
        ).first()
        if track:
            return track
    track = SchoolClassTrack.objects.select_related("level", "track").filter(
        level__order=cfg["level_order"], is_deleted=False
    ).first()
    if not track:
        track = SchoolClassTrack.objects.select_related("level", "track").filter(
            id=cfg["fallback_track_id"], is_deleted=False
        ).first()
    if not track:
        raise CommandError(f"{cfg['label']} SchoolClassTrack not found.")
    return track


def _resolve_is_male(org_id: int, idx: int) -> bool:
    if org_id in GIRLS_SCHOOL_PKS:
        return False
    if org_id in BOYS_SCHOOL_PKS:
        return True
    return idx % 2 == 0


def _build_acad_base(cfg, year_tag: str) -> int:
    yr = int(year_tag) if year_tag.isdigit() else 1446
    if cfg["acad_offset"]:
        # e.g. 1446120000 (BigIntegerField, cleanly disjoint from G9's 14460001..14469999)
        return yr * 1000000 + cfg["acad_offset"]
    base = yr * cfg["acad_multiplier"]
    return base if base >= 10000000 else 14460000


def seed_grade_students(*, grade_code: str, total: int, refresh_names: bool = False, dry_run: bool = False, stdout=None, style=None):
    if grade_code not in GRADE_CONFIGS:
        raise CommandError(f"Unknown grade_code: {grade_code}")
    if total < 1:
        raise CommandError("--count must be >= 1")
    cfg = GRADE_CONFIGS[grade_code]
    _ensure_student_photo()

    year = (
        AcademicYear.objects.filter(is_current=True, is_deleted=False).order_by("-id").first()
        or AcademicYear.objects.filter(is_deleted=False).order_by("-id").first()
    )
    if not year:
        raise CommandError("No active AcademicYear found.")

    track = _resolve_track(cfg)
    if track.level.stage != cfg["stage"]:
        track.level.stage = cfg["stage"]
        track.level.save(update_fields=["stage"])

    class_subjects = list(SchoolClassSubject.objects.filter(class_track=track, is_deleted=False).order_by("id"))
    if not class_subjects:
        raise CommandError(f"No SchoolClassSubject rows found for class_track={track.id}.")

    yemen = Country.objects.filter(is_deleted=False).order_by("id").first()
    schools = list(
        Organization.objects.select_related("fk_governorate", "fk_directorate")
        .filter(id__in=SCHOOL_PKS, is_deleted=False)
        .order_by("id")
    )
    if not schools:
        raise CommandError("No schools found. Run seed_hierarchy_from_json first.")

    centers_by_code = {c.code: c for c in ExamCenter.objects.filter(is_deleted=False, academic_year=year)}
    if not centers_by_code:
        centers_by_code = {c.code: c for c in ExamCenter.objects.filter(is_deleted=False)}
    if not centers_by_code:
        raise CommandError("No ExamCenter records found. Run seed_hierarchy_from_json first.")

    fallback_center = next(iter(centers_by_code.values()))
    slots = [schools[i % len(schools)] for i in range(total)]
    center_demand = Counter(
        (centers_by_code.get(SCHOOL_TO_CENTER_CODE.get(s.id)) or fallback_center).id for s in slots
    )

    year_tag = str(year.hijri_year or "1446")[:4]
    acad_base = _build_acad_base(cfg, year_tag)
    guardian_prefix = cfg["guardian_prefix"]
    name_offset = cfg["name_offset"]
    now_ts = timezone.now()

    with transaction.atomic():
        # 1. Committees (~30 students/hall)
        existing_comms = {}
        for cm in ExamCommittee.objects.filter(is_deleted=False, exam_center_id__in=center_demand.keys()):
            existing_comms.setdefault(cm.exam_center_id, []).append(cm)

        new_comms = []
        for center_id, needed_students in center_demand.items():
            needed_halls = max(1, (needed_students + 29) // 30)
            have_names = {c.name for c in existing_comms.get(center_id, [])}
            for h_idx in range(1, needed_halls + 1):
                h_name = f"لجنة رقم {h_idx:02d}"
                if h_name not in have_names:
                    new_comms.append(
                        ExamCommittee(exam_center_id=center_id, academic_year=year, name=h_name, num_students=30, is_deleted=False)
                    )
        if new_comms:
            ExamCommittee.objects.bulk_create(new_comms, batch_size=500)

        comms_by_center = {}
        for cm in ExamCommittee.objects.filter(is_deleted=False, exam_center_id__in=center_demand.keys()).order_by("name", "id"):
            comms_by_center.setdefault(cm.exam_center_id, []).append(cm)

        # 2. Existing Guardians & Students
        guardian_keys = [f"{guardian_prefix}{idx + 1:06d}" for idx in range(total)]
        existing_guardians = {g.identity_number: g for g in Guardian.objects.filter(identity_number__in=guardian_keys)}
        existing_students = {
            s.academic_number: s
            for s in Student.objects.filter(academic_number__gte=acad_base + 1, academic_number__lte=acad_base + total)
        }

        guardians_to_create, guardians_to_update = [], []
        for idx, g_id_num in enumerate(guardian_keys):
            org = slots[idx]
            is_male = _resolve_is_male(org.id, idx)
            _, guardian_name = build_unique_family_identity(idx, is_male, offset=name_offset)
            if g_id_num in existing_guardians:
                if refresh_names and existing_guardians[g_id_num].name != guardian_name:
                    g_obj = existing_guardians[g_id_num]
                    g_obj.name = guardian_name
                    guardians_to_update.append(g_obj)
                continue
            gov_name = org.fk_governorate.name_ar if org.fk_governorate else "أمانة العاصمة"
            dir_name = org.fk_directorate.name_ar if org.fk_directorate else "المركز"
            guardians_to_create.append(
                Guardian(
                    identity_number=g_id_num,
                    name=guardian_name,
                    identity_type=IdentifyTypeChoice.ID_CARD,
                    phone_number=f"77{cfg['phone_base'] + idx:07d}",
                    home_number=f"01{cfg['home_base'] + idx:06d}",
                    job=GUARDIAN_JOBS[idx % len(GUARDIAN_JOBS)],
                    address=f"{gov_name} — {dir_name} — حي رقم {(idx % 12) + 1}",
                    is_deleted=False,
                )
            )
        if guardians_to_create:
            Guardian.objects.bulk_create(guardians_to_create, batch_size=500)
        if guardians_to_update:
            Guardian.objects.bulk_update(guardians_to_update, ["name"], batch_size=500)

        guardians_by_id = {g.identity_number: g for g in Guardian.objects.filter(identity_number__in=guardian_keys)}

        # 3. Students
        students_to_create, students_to_update, meta_by_acad = [], [], {}
        for idx in range(total):
            acad_num = acad_base + idx + 1
            org = slots[idx]
            is_male = _resolve_is_male(org.id, idx)
            center = centers_by_code.get(SCHOOL_TO_CENTER_CODE.get(org.id)) or fallback_center
            meta_by_acad[acad_num] = (idx, org, center)
            student_name, guardian_name = build_unique_family_identity(idx, is_male, offset=name_offset)
            if acad_num in existing_students:
                if refresh_names:
                    st_obj = existing_students[acad_num]
                    if st_obj.name_ar != student_name or st_obj.parent_name != guardian_name:
                        st_obj.name_ar = student_name
                        st_obj.parent_name = guardian_name
                        students_to_update.append(st_obj)
                continue
            guardian = guardians_by_id[guardian_keys[idx]]
            gov_name = org.fk_governorate.name_ar if org.fk_governorate else "أمانة العاصمة"
            dir_name = org.fk_directorate.name_ar if org.fk_directorate else "المركز"
            b_years = cfg["birth_years"]
            students_to_create.append(
                Student(
                    academic_number=acad_num,
                    student_id=f"{cfg['student_prefix']}-{year_tag}-{idx + 1:04d}",
                    name_ar=student_name,
                    name_en=f"{cfg['student_prefix']} Student {idx + 1:04d}",
                    gender=Student.GenderChoices.MALE if is_male else Student.GenderChoices.FEMALE,
                    birthdate=date(b_years[idx % len(b_years)], (idx % 12) + 1, (idx % 27) + 1),
                    birth_place=f"{gov_name} — {dir_name}",
                    religion="مسلم",
                    guardian=guardian,
                    parent_name=guardian_name,
                    parent_relation="الأب",
                    address=guardian.address,
                    phone_number=f"73{cfg['phone_base'] + idx:07d}",
                    home_number=guardian.home_number,
                    country=yemen,
                    nationality=yemen,
                    governorate=org.fk_governorate,
                    directorate=org.fk_directorate,
                    organization=org,
                    exam_center=center,
                    registration_date=year,
                    class_track=track,
                    student_image=PHOTO_REL_PATH,
                    is_active=True,
                    is_approved=True,
                    approved_at=now_ts,
                    is_deleted=False,
                )
            )
        if students_to_create:
            Student.objects.bulk_create(students_to_create, batch_size=500)
        if students_to_update:
            Student.objects.bulk_update(students_to_update, ["name_ar", "parent_name"], batch_size=500)

        students_by_acad = {
            s.academic_number: s
            for s in Student.objects.filter(academic_number__gte=acad_base + 1, academic_number__lte=acad_base + total)
        }
        student_ids = [s.id for s in students_by_acad.values()]

        # 4. Enrollments
        existing_enr_sids = set(
            StudentEnrollment.objects.filter(student_id__in=student_ids, academic_year=year, is_deleted=False).values_list("student_id", flat=True)
        )
        enr_to_create = [
            StudentEnrollment(
                student=st, organization=meta_by_acad[acad_num][1], class_track=track,
                academic_year=year, status=True, is_approved=True, is_deleted=False,
            )
            for acad_num, st in students_by_acad.items()
            if st.id not in existing_enr_sids
        ]
        if enr_to_create:
            StudentEnrollment.objects.bulk_create(enr_to_create, batch_size=500)
        enr_by_sid = {e.student_id: e for e in StudentEnrollment.objects.filter(student_id__in=student_ids, academic_year=year, is_deleted=False)}

        # 5. Seat assignments
        existing_seat_eids = set(
            StudentSeatAssignment.objects.filter(enrollment_id__in=[e.id for e in enr_by_sid.values()], is_deleted=False).values_list("enrollment_id", flat=True)
        )
        center_cursor = Counter()
        seats_to_create = []
        for acad_num in sorted(students_by_acad.keys()):
            st = students_by_acad[acad_num]
            enr = enr_by_sid[st.id]
            idx, _org, center = meta_by_acad[acad_num]
            c_pos = center_cursor[center.id]
            center_cursor[center.id] += 1
            if enr.id in existing_seat_eids:
                continue
            halls = comms_by_center[center.id]
            seats_to_create.append(
                StudentSeatAssignment(
                    enrollment=enr, student=st, academic_year=year, exam_center=center,
                    committee=halls[(c_pos // 30) % len(halls)],
                    seat_number=str(cfg["seat_base"] + idx + 1),
                    secret_number=str(cfg["secret_base"] + idx + 1),
                    psn=f"{cfg['psn_prefix']}-{year_tag}-{idx + 1:05d}",
                    issue_date=date.today(), is_approved=True, is_deleted=False,
                )
            )
        if seats_to_create:
            StudentSeatAssignment.objects.bulk_create(seats_to_create, batch_size=500)

        # 6. Subject enrollments
        existing_sse_pairs = set(
            StudentSubjectEnrollment.objects.filter(enrollment_id__in=[e.id for e in enr_by_sid.values()], is_deleted=False).values_list("enrollment_id", "class_subject_id")
        )
        sse_to_create = [
            StudentSubjectEnrollment(
                enrollment=enr_by_sid[st.id], student=st, class_subject=cs,
                academic_year=year, status=StudentSubjectStatusChoice.REGULAR, is_deleted=False,
            )
            for st in students_by_acad.values()
            for cs in class_subjects
            if (enr_by_sid[st.id].id, cs.id) not in existing_sse_pairs
        ]
        if sse_to_create:
            StudentSubjectEnrollment.objects.bulk_create(sse_to_create, batch_size=1000)

        summary = (
            f"{cfg['label']} ({track.level.name_ar}, track={track.id}, stage={track.level.stage}): "
            f"students+={len(students_to_create)}, names_updated={len(students_to_update)}, "
            f"guardians+={len(guardians_to_create)}, guardian_names_updated={len(guardians_to_update)}, "
            f"committees+={len(new_comms)}, enrollments+={len(enr_to_create)}, "
            f"seats+={len(seats_to_create)}, subject_enrollments+={len(sse_to_create)}, "
            f"total_batch={len(students_by_acad)}, subjects={len(class_subjects)}"
        )
        if dry_run:
            transaction.set_rollback(True)
            if stdout:
                stdout.write((style.WARNING if style else str)(f"DRY-RUN OK: {summary}"))
            return

    if connection.vendor == "postgresql":
        models_to_reset = [ExamCommittee, Guardian, Student, StudentEnrollment, StudentSeatAssignment, StudentSubjectEnrollment]
        sql_list = connection.ops.sequence_reset_sql(no_style(), models_to_reset)
        with connection.cursor() as cursor:
            for sql in sql_list:
                cursor.execute(sql)

    if stdout:
        stdout.write((style.SUCCESS if style else str)(f"DONE: {summary}"))
