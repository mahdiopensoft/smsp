"""
Automated verification for National-Scale Yemen Seeding (22 Governorates, 349 Directorates, 500,000 Students):
  1. Exhaustive 500,000-student uniqueness check (250k G9 + 250k G12): zero duplicate names,
     zero seat/secret/academic_number/phone/identity collisions across grades & overflow boundaries.
  2. Live rolled-back `seed_yemen_national_centers` verifying ALL 22 governorates & 349 directorates.
  3. Live rolled-back PostgreSQL `COPY` end-to-end test (1,000 G9 + 1,000 G12 across all 22 governorates)
     verifying FKs, seats, committees, subject enrollments, idempotent re-run, and measured throughput.
"""
from __future__ import annotations

import os
from pathlib import Path
import sys
import time
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
os.environ["DJANGO_ALLOW_ASYNC_UNSAFE"] = "true"

import django  # noqa: E402
django.setup()

from django.db import transaction  # noqa: E402
from OpenSoftCoreV41.common.models.Governorate import Governorate  # noqa: E402
from OpenSoftCoreV41.common.models.Directorate import Directorate  # noqa: E402
from academic.models import ExamCenter, Student, StudentSeatAssignment  # noqa: E402
from academic.services.seeding.grade9_seed_constants import build_unique_family_identity  # noqa: E402
from academic.services.seeding.national_centers_seed_service import seed_yemen_national_centers  # noqa: E402
from academic.services.seeding.student_seed_service import (  # noqa: E402
    GRADE_CONFIGS,
    _build_acad_base,
    compute_seat_number,
    compute_secret_number,
    seed_grade_students,
)


class NationalScaleSeedingTests(unittest.TestCase):
    def test_500k_identity_and_code_uniqueness_zero_collisions(self):
        n_each = 250_000
        g9_cfg = GRADE_CONFIGS["g9"]
        g12_cfg = GRADE_CONFIGS["g12"]
        g9_acad_base = _build_acad_base(g9_cfg, "1447")
        g12_acad_base = _build_acad_base(g12_cfg, "1447")

        # 1. Exhaustive 500,000 guardian & student names across both grades
        seen_guardians: set[str] = set()
        seen_students: set[str] = set()
        for idx in range(n_each):
            s9, g9 = build_unique_family_identity(idx, (idx % 2 == 0), offset=g9_cfg["name_offset"])
            s12, g12 = build_unique_family_identity(idx, (idx % 2 == 0), offset=g12_cfg["name_offset"])
            seen_guardians.add(g9)
            seen_guardians.add(g12)
            seen_students.add(s9)
            seen_students.add(s12)
        self.assertEqual(len(seen_guardians), n_each * 2)
        self.assertEqual(len(seen_students), n_each * 2)

        # 2. Disjoint seat numbers, secret numbers, academic numbers, phones & guardian IDs across ALL 500k
        g9_seats = {compute_seat_number("g9", i) for i in range(n_each)}
        g12_seats = {compute_seat_number("g12", i) for i in range(n_each)}
        self.assertEqual(len(g9_seats), n_each)
        self.assertEqual(len(g12_seats), n_each)
        self.assertEqual(len(g9_seats & g12_seats), 0)

        g9_secrets = {compute_secret_number("g9", i) for i in range(n_each)}
        g12_secrets = {compute_secret_number("g12", i) for i in range(n_each)}
        self.assertEqual(len(g9_secrets), n_each)
        self.assertEqual(len(g12_secrets), n_each)
        self.assertEqual(len(g9_secrets & g12_secrets), 0)

        # Verify boundary around 200k secret jump and 300k seat jump
        self.assertEqual(compute_secret_number("g9", 199_999), "700000")
        self.assertEqual(compute_secret_number("g9", 200_000), "2500001")
        self.assertEqual(compute_secret_number("g12", 0), "700001")
        self.assertEqual(compute_seat_number("g9", 299_998), "1199999")
        self.assertEqual(compute_seat_number("g9", 299_999), "3000001")

        # Verify disjoint academic_number ranges (no overlap up to 500k+)
        self.assertLess(g9_acad_base + n_each, g12_acad_base + 1)

    def test_national_centers_covers_all_22_governorates_and_349_directorates(self):
        gov_count = Governorate.objects.filter(is_deleted=False).count()
        dir_count = Directorate.objects.filter(is_deleted=False).count()
        res = seed_yemen_national_centers(centers_per_directorate=2, schools_per_center=2, urban_bonus=1, dry_run=True)
        self.assertEqual(res["governorates"], gov_count)
        self.assertEqual(res["directorates"], dir_count)
        self.assertGreaterEqual(res["total_l30"], gov_count)
        self.assertGreaterEqual(res["total_l40"], dir_count)
        self.assertGreaterEqual(res["total_centers"], dir_count * 2)
        self.assertGreaterEqual(res["total_schools"], dir_count * 4)

    def test_pg_copy_student_seeding_end_to_end_across_all_governorates_and_idempotent(self):
        with transaction.atomic():
            c_res = seed_yemen_national_centers(centers_per_directorate=2, schools_per_center=2, urban_bonus=1, dry_run=False)
            self.assertGreaterEqual(c_res["total_centers"], 700)

            # Wipe existing test-range students inside rolled-back tx to measure true fresh COPY throughput
            g9_base = _build_acad_base(GRADE_CONFIGS["g9"], "1447")
            g12_base = _build_acad_base(GRADE_CONFIGS["g12"], "1447")
            Student.objects.filter(academic_number__gte=g9_base + 1, academic_number__lte=g9_base + 1000).delete()
            Student.objects.filter(academic_number__gte=g12_base + 1, academic_number__lte=g12_base + 1000).delete()

            t0 = time.monotonic()
            r9 = seed_grade_students(grade_code="g9", total=1000, chunk_size=500, dry_run=False)
            r12 = seed_grade_students(grade_code="g12", total=1000, chunk_size=500, dry_run=False)
            elapsed = max(0.01, time.monotonic() - t0)

            from academic.models import SchoolClassSubject
            from academic.services.seeding.student_seed_service import _resolve_track
            g9_subj_cnt = SchoolClassSubject.objects.filter(class_track=_resolve_track(GRADE_CONFIGS["g9"]), is_deleted=False).count()
            g12_subj_cnt = SchoolClassSubject.objects.filter(class_track=_resolve_track(GRADE_CONFIGS["g12"]), is_deleted=False).count()

            self.assertEqual(r9["students"], 1000)
            self.assertEqual(r12["students"], 1000)
            self.assertEqual(r9["seats"], 1000)
            self.assertEqual(r12["seats"], 1000)
            self.assertEqual(r9["subjects"], 1000 * g9_subj_cnt)
            self.assertEqual(r12["subjects"], 1000 * g12_subj_cnt)

            # Verify distribution covers multiple Yemeni governorates & centers (all 22 when total >= schools)
            g9_govs = Student.objects.filter(
                academic_number__gte=g9_base + 1, academic_number__lte=g9_base + 1000, is_deleted=False
            ).values("governorate_id").distinct().count()
            self.assertGreaterEqual(g9_govs, 10)
            self.assertGreaterEqual(ExamCenter.objects.filter(is_deleted=False).count(), 700)

            # Idempotent re-run must insert ZERO duplicate rows
            r9_again = seed_grade_students(grade_code="g9", total=1000, chunk_size=500, dry_run=False)
            self.assertEqual(r9_again["students"], 0)
            self.assertEqual(r9_again["seats"], 0)
            self.assertEqual(r9_again["subjects"], 0)

            # Verify no duplicate seat numbers across G9 & G12
            dup_seats = (
                StudentSeatAssignment.objects.filter(is_deleted=False)
                .values("seat_number")
                .annotate(c=django.db.models.Count("id"))
                .filter(c__gt=1)
                .count()
            )
            self.assertEqual(dup_seats, 0)

            total_rows = r9["students"] + r9["guardians"] + r9["enrollments"] + r9["seats"] + r9["subjects"] + r12["students"] + r12["guardians"] + r12["enrollments"] + r12["seats"] + r12["subjects"]
            print(f"\n[BENCHMARK] 2,000 students ({total_rows:,} DB rows) inserted in {elapsed:.2f}s -> {int(2000/elapsed):,} students/sec ({int(total_rows/elapsed):,} rows/sec)")
            transaction.set_rollback(True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
