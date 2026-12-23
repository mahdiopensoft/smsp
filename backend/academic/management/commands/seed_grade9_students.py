"""Fast, idempotent management command to seed 3,000+ Grade 9 (Preparatory / الإعدادي) students
with full linked hierarchy: schools, exam centers, committees, guardians, enrollments,
seat assignments, Grade 9 subjects, and student photo."""
from __future__ import annotations

import os
import shutil
from collections import Counter
from datetime import date

from django.conf import settings
from django.core.management import BaseCommand, CommandError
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
    FAMILY_NAMES,
    FATHER_NAMES,
    FEMALE_FIRST,
    GIRLS_SCHOOL_PKS,
    GUARDIAN_JOBS,
    MALE_FIRST,
    PHOTO_REL_PATH,
    SCHOOL_PKS,
    SCHOOL_TO_CENTER_CODE,
    ensure_grade9_references,
)


class Command(BaseCommand):
    help = "Seed 3,000+ Grade 9 (Preparatory / الإعدادي) students linked to real schools, centers, committees, subjects & photo."

    def add_arguments(self, parser):
        parser.add_argument("--count", type=int, default=3200, help="Total Grade 9 students to seed (default: 3200).")
        parser.add_argument("--dry-run", action="store_true", help="Run inside a rolled-back transaction to validate.")

    def handle(self, *args, **options):
        total = int(options["count"])
        dry_run = bool(options["dry_run"])
        if total < 1:
            raise CommandError("--count must be >= 1")

        photo_abs = os.path.join(settings.MEDIA_ROOT, PHOTO_REL_PATH)
        if not os.path.isfile(photo_abs):
            fixture_photo = os.path.join(settings.BASE_DIR, "scripts", "fixtures", "hierarchy", "assets", "student_default.png")
            if os.path.isfile(fixture_photo):
                os.makedirs(os.path.dirname(photo_abs), exist_ok=True)
                shutil.copy2(fixture_photo, photo_abs)
            else:
                raise CommandError(f"Default student photo missing at {photo_abs} and {fixture_photo}")

        year = (
            AcademicYear.objects.filter(is_current=True, is_deleted=False).order_by("-id").first()
            or AcademicYear.objects.filter(is_deleted=False).order_by("-id").first()
        )
        if not year:
            raise CommandError("No active AcademicYear found.")

        g9_track = SchoolClassTrack.objects.select_related("level", "track").filter(
            level__order=9, is_deleted=False
        ).first() or SchoolClassTrack.objects.select_related("level", "track").filter(
            id=9, is_deleted=False
        ).first()
        if not g9_track:
            raise CommandError("Grade 9 SchoolClassTrack not found.")

        if g9_track.level.stage != ClassPhaseChoice.PREPARATORY:
            g9_track.level.stage = ClassPhaseChoice.PREPARATORY
            g9_track.level.save(update_fields=["stage"])

        class_subjects = list(
            SchoolClassSubject.objects.filter(class_track=g9_track, is_deleted=False).order_by("id")
        )
        if not class_subjects:
            raise CommandError(f"No SchoolClassSubject rows found for class_track={g9_track.id}.")

        yemen = Country.objects.filter(is_deleted=False).order_by("id").first()
        schools = list(
            Organization.objects.select_related("fk_governorate", "fk_directorate")
            .filter(id__in=SCHOOL_PKS, is_deleted=False)
            .order_by("id")
        )
        if not schools:
            raise CommandError("No schools found. Run seed_hierarchy_from_json first.")

        centers_by_code = {
            c.code: c for c in ExamCenter.objects.filter(is_deleted=False, academic_year=year)
        }
        if not centers_by_code:
            centers_by_code = {c.code: c for c in ExamCenter.objects.filter(is_deleted=False)}
        if not centers_by_code:
            raise CommandError("No ExamCenter records found. Run seed_hierarchy_from_json first.")

        fallback_center = next(iter(centers_by_code.values()))
        # Pre-compute school -> student slot assignment (evenly balanced)
        slots = [schools[i % len(schools)] for i in range(total)]
        center_demand = Counter(
            (centers_by_code.get(SCHOOL_TO_CENTER_CODE.get(s.id)) or fallback_center).id for s in slots
        )

        # Idempotent prefix for clean re-runs
        year_tag = str(year.hijri_year or "1446")[:4]
        acad_base = int(year_tag) * 10000 if year_tag.isdigit() else 14460000
        if acad_base < 10000000:
            acad_base = 14460000
        guardian_id_prefix = "9901"
        seat_base = 900000
        secret_base = 500000
        now_ts = timezone.now()

        with transaction.atomic():
            islam, estimates, sections = ensure_grade9_references()

            # 1. Ensure enough ExamCommittee halls per center (~30 students/hall)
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
                            ExamCommittee(
                                exam_center_id=center_id,
                                academic_year=year,
                                name=h_name,
                                num_students=30,
                                is_deleted=False,
                            )
                        )
            if new_comms:
                ExamCommittee.objects.bulk_create(new_comms, batch_size=500)

            comms_by_center = {}
            for cm in ExamCommittee.objects.filter(is_deleted=False, exam_center_id__in=center_demand.keys()).order_by("name", "id"):
                comms_by_center.setdefault(cm.exam_center_id, []).append(cm)

            # 2. Remove only previous runs of this exact seed batch (if re-running cleanly)
            existing_acad = set(
                Student.objects.filter(
                    academic_number__gte=acad_base + 1,
                    academic_number__lte=acad_base + total,
                ).values_list("academic_number", flat=True)
            )

            # 3. Bulk-create Guardians
            existing_g_ids = set(
                Guardian.objects.filter(identity_number__startswith=guardian_id_prefix).values_list("identity_number", flat=True)
            )
            guardians_to_create = []
            guardian_keys = []
            for idx in range(total):
                g_id_num = f"{guardian_id_prefix}{idx + 1:06d}"
                guardian_keys.append(g_id_num)
                if g_id_num in existing_g_ids:
                    continue
                father = FATHER_NAMES[(idx // 3) % len(FATHER_NAMES)]
                grand = FATHER_NAMES[(idx + 7) % len(FATHER_NAMES)]
                family = FAMILY_NAMES[(idx // 2 + idx) % len(FAMILY_NAMES)]
                org = slots[idx]
                gov_name = org.fk_governorate.name_ar if org.fk_governorate else "أمانة العاصمة"
                dir_name = org.fk_directorate.name_ar if org.fk_directorate else "المركز"
                guardians_to_create.append(
                    Guardian(
                        identity_number=g_id_num,
                        name=f"{father} {grand} {family}",
                        identity_type=IdentifyTypeChoice.ID_CARD,
                        phone_number=f"77{3000000 + idx:07d}",
                        home_number=f"01{500000 + idx:06d}",
                        job=GUARDIAN_JOBS[idx % len(GUARDIAN_JOBS)],
                        address=f"{gov_name} — {dir_name} — حي رقم {(idx % 12) + 1}",
                        is_deleted=False,
                    )
                )
            if guardians_to_create:
                Guardian.objects.bulk_create(guardians_to_create, batch_size=500)

            guardians_by_id = {
                g.identity_number: g for g in Guardian.objects.filter(identity_number__in=guardian_keys)
            }

            # 4. Bulk-create Students
            students_to_create = []
            meta_by_acad = {}
            for idx in range(total):
                acad_num = acad_base + idx + 1
                org = slots[idx]
                if org.id in GIRLS_SCHOOL_PKS:
                    is_male = False
                elif org.id in BOYS_SCHOOL_PKS:
                    is_male = True
                else:
                    is_male = (idx % 2 == 0)

                center = centers_by_code.get(SCHOOL_TO_CENTER_CODE.get(org.id)) or fallback_center
                section = sections[idx % len(sections)]
                meta_by_acad[acad_num] = (idx, org, center, section)
                if acad_num in existing_acad:
                    continue

                first = MALE_FIRST[idx % len(MALE_FIRST)] if is_male else FEMALE_FIRST[idx % len(FEMALE_FIRST)]
                father = FATHER_NAMES[(idx // 3) % len(FATHER_NAMES)]
                grand = FATHER_NAMES[(idx + 7) % len(FATHER_NAMES)]
                family = FAMILY_NAMES[(idx // 2 + idx) % len(FAMILY_NAMES)]
                guardian = guardians_by_id[guardian_keys[idx]]
                gov_name = org.fk_governorate.name_ar if org.fk_governorate else "أمانة العاصمة"
                dir_name = org.fk_directorate.name_ar if org.fk_directorate else "المركز"
                students_to_create.append(
                    Student(
                        academic_number=acad_num,
                        student_id=f"G9-{year_tag}-{idx + 1:04d}",
                        name_ar=f"{first} {father} {grand} {family}",
                        name_en=f"G9 Student {idx + 1:04d}",
                        gender=Student.GenderChoices.MALE if is_male else Student.GenderChoices.FEMALE,
                        birthdate=date(2010 if idx % 2 == 0 else 2011, (idx % 12) + 1, (idx % 27) + 1),
                        birth_place=f"{gov_name} — {dir_name}",
                        religion=islam.name_ar,
                        religion_fk=islam,
                        guardian=guardian,
                        parent_name=guardian.name,
                        parent_relation="الأب",
                        address=guardian.address,
                        phone_number=f"73{3000000 + idx:07d}",
                        home_number=guardian.home_number,
                        country=yemen,
                        nationality=yemen,
                        governorate=org.fk_governorate,
                        directorate=org.fk_directorate,
                        organization=org,
                        exam_center=center,
                        registration_date=year,
                        class_track=g9_track,
                        fk_section=section,
                        student_image=PHOTO_REL_PATH,
                        is_active=True,
                        is_approved=True,
                        approved_at=now_ts,
                        is_deleted=False,
                    )
                )
            if students_to_create:
                Student.objects.bulk_create(students_to_create, batch_size=500)

            students_by_acad = {
                s.academic_number: s
                for s in Student.objects.filter(
                    academic_number__gte=acad_base + 1,
                    academic_number__lte=acad_base + total,
                )
            }
            student_ids = [s.id for s in students_by_acad.values()]

            # 5. Bulk-create StudentEnrollment
            existing_enr_sids = set(
                StudentEnrollment.objects.filter(
                    student_id__in=student_ids, academic_year=year, is_deleted=False
                ).values_list("student_id", flat=True)
            )
            enr_to_create = []
            for acad_num, st in students_by_acad.items():
                if st.id in existing_enr_sids:
                    continue
                idx, org, _center, section = meta_by_acad[acad_num]
                enr_to_create.append(
                    StudentEnrollment(
                        student=st,
                        organization=org,
                        class_track=g9_track,
                        academic_year=year,
                        section=section,
                        estimate=estimates[idx % len(estimates)],
                        status=True,
                        is_approved=True,
                        is_deleted=False,
                    )
                )
            if enr_to_create:
                StudentEnrollment.objects.bulk_create(enr_to_create, batch_size=500)

            enr_by_sid = {
                e.student_id: e
                for e in StudentEnrollment.objects.filter(student_id__in=student_ids, academic_year=year, is_deleted=False)
            }

            # 6. Bulk-create StudentSeatAssignment (per-center sequential committee assignment)
            existing_seat_eids = set(
                StudentSeatAssignment.objects.filter(
                    enrollment_id__in=[e.id for e in enr_by_sid.values()], is_deleted=False
                ).values_list("enrollment_id", flat=True)
            )
            center_cursor = Counter()
            seats_to_create = []
            for acad_num in sorted(students_by_acad.keys()):
                st = students_by_acad[acad_num]
                enr = enr_by_sid[st.id]
                idx, _org, center, _section = meta_by_acad[acad_num]
                c_pos = center_cursor[center.id]
                center_cursor[center.id] += 1
                if enr.id in existing_seat_eids:
                    continue
                halls = comms_by_center[center.id]
                committee = halls[(c_pos // 30) % len(halls)]
                seats_to_create.append(
                    StudentSeatAssignment(
                        enrollment=enr,
                        student=st,
                        academic_year=year,
                        exam_center=center,
                        committee=committee,
                        seat_number=str(seat_base + idx + 1),
                        secret_number=str(secret_base + idx + 1),
                        psn=f"PSN-{year_tag}-{idx + 1:05d}",
                        issue_date=date.today(),
                        is_approved=True,
                        is_deleted=False,
                    )
                )
            if seats_to_create:
                StudentSeatAssignment.objects.bulk_create(seats_to_create, batch_size=500)

            # 7. Bulk-create StudentSubjectEnrollment for all Grade 9 subjects
            existing_sse_pairs = set(
                StudentSubjectEnrollment.objects.filter(
                    enrollment_id__in=[e.id for e in enr_by_sid.values()], is_deleted=False
                ).values_list("enrollment_id", "class_subject_id")
            )
            sse_to_create = []
            for acad_num, st in students_by_acad.items():
                enr = enr_by_sid[st.id]
                idx, _org, _center, _section = meta_by_acad[acad_num]
                est = estimates[idx % len(estimates)]
                for cs in class_subjects:
                    if (enr.id, cs.id) in existing_sse_pairs:
                        continue
                    sse_to_create.append(
                        StudentSubjectEnrollment(
                            enrollment=enr,
                            student=st,
                            class_subject=cs,
                            academic_year=year,
                            estimate=est,
                            status=StudentSubjectStatusChoice.REGULAR,
                            is_deleted=False,
                        )
                    )
            if sse_to_create:
                StudentSubjectEnrollment.objects.bulk_create(sse_to_create, batch_size=1000)

            if dry_run:
                transaction.set_rollback(True)
                self.stdout.write(self.style.WARNING(
                    f"DRY-RUN OK: would create students={len(students_to_create)}, guardians={len(guardians_to_create)}, "
                    f"committees={len(new_comms)}, enrollments={len(enr_to_create)}, seats={len(seats_to_create)}, "
                    f"subject_enrollments={len(sse_to_create)}"
                ))
                return

        if connection.vendor == "postgresql":
            models_to_reset = [ExamCommittee, Guardian, Student, StudentEnrollment, StudentSeatAssignment, StudentSubjectEnrollment]
            sql_list = connection.ops.sequence_reset_sql(no_style(), models_to_reset)
            with connection.cursor() as cursor:
                for sql in sql_list:
                    cursor.execute(sql)

        self.stdout.write(self.style.SUCCESS(
            f"DONE Grade 9 ({g9_track.level.name_ar}, stage={g9_track.level.stage} إعدادي): "
            f"students+={len(students_to_create)} (total batch {len(students_by_acad)}), "
            f"guardians+={len(guardians_to_create)}, committees+={len(new_comms)}, "
            f"enrollments+={len(enr_to_create)}, seats+={len(seats_to_create)}, "
            f"subject_enrollments+={len(sse_to_create)}, photo={PHOTO_REL_PATH}"
        ))
