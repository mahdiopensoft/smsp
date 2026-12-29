"""Management command to seed unique Grade 12 (الثالث الثانوي - علمي) students."""
from django.core.management import BaseCommand

from academic.services.seeding.student_seed_service import seed_grade_students


class Command(BaseCommand):
    help = "Seed Grade 12 Scientific students with guaranteed-unique names, linked schools, centers, committees & subjects."

    def add_arguments(self, parser):
        parser.add_argument("--count", type=int, default=3200, help="Total Grade 12 students to seed (supports up to 1,000,000+; e.g. 250000).")
        parser.add_argument("--chunk-size", type=int, default=10000, help="Streaming chunk size per transaction (default: 10000).")
        parser.add_argument("--skip-subjects", action="store_true", help="Skip creating per-student subject enrollments (faster when only seats/students needed).")
        parser.add_argument("--refresh-names", action="store_true", help="Update existing seeded G12 student/guardian names to unique names.")
        parser.add_argument("--dry-run", action="store_true", help="Run inside a rolled-back transaction to validate.")

    def handle(self, *args, **options):
        seed_grade_students(
            grade_code="g12",
            total=int(options["count"]),
            refresh_names=bool(options["refresh_names"]),
            dry_run=bool(options["dry_run"]),
            chunk_size=int(options["chunk_size"]),
            skip_subjects=bool(options["skip_subjects"]),
            stdout=self.stdout,
            style=self.style,
        )
