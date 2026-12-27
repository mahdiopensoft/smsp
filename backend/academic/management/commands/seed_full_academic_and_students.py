"""Idempotent management command to seed complete school configurations and students."""
from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.core.management.color import no_style
from django.db import connection, transaction

from academic.models import (
    AcademicYear,
    ExamCenter,
    ExamCommittee,
    Guardian,
    SchoolClassSubject,
    SchoolClassTrack,
    SchoolExamPeriod,
    SchoolLearningOutcome,
    SchoolLesson,
    SchoolLevel,
    SchoolMarksDistributionPlan,
    SchoolMarksSystem,
    SchoolSubject,
    SchoolTrack,
    SchoolTypeOfGrade,
    SchoolUnit,
    Student,
    StudentDocument,
    StudentEnrollment,
    StudentSeatAssignment,
    StudentSubjectEnrollment,
    UniversitySemester,
)
from academic.services.seeding.full_seed_service import seed_academic_setup
from academic.services.seeding.student_seed_service import seed_grade_students
from exams.models.ExamSchedule import ExamSchedule


class Command(BaseCommand):
    help = "Seed full school academic configurations, curriculum, exam centers/committees, and students."

    def add_arguments(self, parser):
        parser.add_argument("--students", type=int, default=60, help="Number of students to seed per grade (default: 60 total split across G9 and G12).")
        parser.add_argument(
            "--with-hierarchy",
            action="store_true",
            help="Also run seed_hierarchy_from_json first before seeding configurations and students.",
        )
        parser.add_argument(
            "--academic-only",
            action="store_true",
            help="Seed academic configurations, curriculum, grading systems, committees & schedules without seeding students.",
        )

    def handle(self, *args, **options):
        if options.get("with_hierarchy") or not AcademicYear.objects.filter(is_deleted=False).exists():
            call_command("seed_hierarchy_from_json")

        with transaction.atomic():
            ctx = seed_academic_setup()

        if options.get("academic_only"):
            g9_count = 0
            g12_count = 0
        else:
            total_students = max(2, int(options["students"]))
            g9_count = total_students // 2
            g12_count = total_students - g9_count
            seed_grade_students(grade_code="g9", total=g9_count, stdout=self.stdout, style=self.style)
            seed_grade_students(grade_code="g12", total=g12_count, stdout=self.stdout, style=self.style)

        touched_models = [
            AcademicYear, UniversitySemester, SchoolTypeOfGrade, SchoolMarksSystem,
            SchoolMarksDistributionPlan, SchoolLevel, SchoolTrack, SchoolClassTrack,
            SchoolSubject, SchoolClassSubject, SchoolUnit, SchoolLesson,
            SchoolLearningOutcome, SchoolExamPeriod, ExamCenter, ExamCommittee,
            ExamSchedule, Guardian, Student, StudentDocument, StudentEnrollment,
            StudentSeatAssignment, StudentSubjectEnrollment,
        ]
        if connection.vendor == "postgresql":
            sql_list = connection.ops.sequence_reset_sql(no_style(), touched_models)
            if sql_list:
                with connection.cursor() as cursor:
                    for sql in sql_list:
                        cursor.execute(sql)

        self.stdout.write(self.style.SUCCESS(
            "SEED_FULL_COMPLETE | "
            f"levels={len(ctx['levels'])}, tracks={len(ctx['tracks'])}, class_tracks={len(ctx['class_tracks'])}, "
            f"subjects={len(ctx['subjects'])}, class_subjects={len(ctx['class_subjects'])}, "
            f"units={ctx['units_count']}, lessons={ctx['lessons_count']}, outcomes={ctx['outcomes_count']}, "
            f"marks_systems={len(ctx['marks_systems'])}, plans={ctx['plans_count']}, "
            f"committees={len(ctx['committees'])}, schedules={len(ctx['schedules'])}, "
            f"g9_students={g9_count}, g12_students={g12_count}"
        ))
