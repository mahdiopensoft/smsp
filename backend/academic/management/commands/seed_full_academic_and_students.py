"""Idempotent management command to seed complete school configurations and students."""
from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.core.management.color import no_style
from django.db import connection, transaction

from academic.models import (
    AcademicYear,
    Estimate,
    ExamCenter,
    ExamCommittee,
    Guardian,
    Religion,
    SchoolClassSubject,
    SchoolClassTrack,
    SchoolDistribution,
    SchoolExamPeriod,
    SchoolLearningOutcome,
    SchoolLesson,
    SchoolLevel,
    SchoolMarksDistributionPlan,
    SchoolMarksSystem,
    SchoolResultApproval,
    SchoolSubject,
    SchoolTrack,
    SchoolTypeOfGrade,
    SchoolUnit,
    SpecialCaseType,
    Student,
    StudentClassification,
    StudentDocument,
    StudentEnrollment,
    StudentSeatAssignment,
    StudentSpecialCaseRecord,
    StudentSubjectEnrollment,
    UniversitySemester,
)
from academic.services.schools.full_seed_service import seed_academic_setup
from academic.services.schools.student_seed_service import seed_students_and_related
from exams.models.ExamSchedule import ExamSchedule
from exams.models.SchoolExamAttendance import SchoolExamAttendance
from exams.models.SchoolExamInfraction import SchoolExamInfraction


class Command(BaseCommand):
    help = "Seed full school academic configurations, curriculum, exam centers/committees, and students."

    def add_arguments(self, parser):
        parser.add_argument("--students", type=int, default=60, help="Number of students to seed (default: 60).")
        parser.add_argument(
            "--with-hierarchy",
            action="store_true",
            help="Also run seed_hierarchy_from_json first before seeding configurations and students.",
        )

    def handle(self, *args, **options):
        if options.get("with_hierarchy") or not AcademicYear.objects.filter(is_deleted=False).exists():
            call_command("seed_hierarchy_from_json")

        with transaction.atomic():
            ctx = seed_academic_setup()
            st_counts = seed_students_and_related(ctx, total_students=max(1, int(options["students"])))

        touched_models = [
            AcademicYear, Religion, Estimate, StudentClassification, SpecialCaseType,
            UniversitySemester, SchoolTypeOfGrade, SchoolMarksSystem, SchoolMarksDistributionPlan,
            SchoolLevel, SchoolTrack, SchoolClassTrack, SchoolSubject, SchoolClassSubject,
            SchoolUnit, SchoolLesson, SchoolLearningOutcome, SchoolExamPeriod, ExamCenter,
            ExamCommittee, SchoolDistribution, SchoolResultApproval, ExamSchedule,
            Guardian, Student, StudentDocument, StudentEnrollment, StudentSeatAssignment,
            StudentSubjectEnrollment, SchoolExamAttendance, StudentSpecialCaseRecord, SchoolExamInfraction,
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
            + ", ".join(f"{k}={v}" for k, v in st_counts.items())
        ))
