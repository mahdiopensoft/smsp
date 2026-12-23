"""Idempotent management command to load the clean geographic, organizational, and exam-center JSON hierarchy."""
import json
import os

from django.conf import settings
from django.core import serializers
from django.core.management.base import BaseCommand, CommandError
from django.core.management.color import no_style
from django.db import connection, transaction

FIXTURE_FILES = [
    "00_academic_years.json",
    "01_common_country.json",
    "02_common_governorate.json",
    "03_common_directorate.json",
    "04_common_region.json",
    "05_organizations_hierarchy.json",
    "06_school_exam_centers.json",
    "07_school_sections_and_documents.json",
]


class Command(BaseCommand):
    help = "Load clean JSON hierarchy fixtures (country, governorates, directorates, regions, orgs, exam centers, sections, documents)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--dir",
            default=os.path.join(settings.BASE_DIR, "scripts", "fixtures", "hierarchy"),
            help="Path to directory containing the hierarchy JSON fixture files.",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Validate and deserialize all JSON files without committing changes to the database.",
        )

    def handle(self, *args, **options):
        fixture_dir = os.path.abspath(options["dir"])
        dry_run = bool(options["dry_run"])

        if not os.path.isdir(fixture_dir):
            raise CommandError(f"Fixture directory not found: {fixture_dir}")

        missing = [fn for fn in FIXTURE_FILES if not os.path.isfile(os.path.join(fixture_dir, fn))]
        if missing:
            raise CommandError(f"Missing fixture files in {fixture_dir}: {', '.join(missing)}")

        total_saved = 0
        touched_models = set()

        with transaction.atomic():
            for filename in FIXTURE_FILES:
                file_path = os.path.join(fixture_dir, filename)
                with open(file_path, "r", encoding="utf-8") as fh:
                    raw_text = fh.read()
                json.loads(raw_text)  # fail loudly on invalid JSON
                objects = list(serializers.deserialize("json", raw_text))
                for obj in objects:
                    obj.save()
                    touched_models.add(obj.object.__class__)
                total_saved += len(objects)
                self.stdout.write(f"  OK {filename}: {len(objects)} records")

            if dry_run:
                if connection.vendor == "postgresql":
                    with connection.cursor() as cursor:
                        cursor.execute("SET CONSTRAINTS ALL IMMEDIATE")
                transaction.set_rollback(True)
                self.stdout.write(self.style.WARNING(f"DRY-RUN complete: {total_saved} records verified (rolled back)."))
                return

        if connection.vendor == "postgresql" and touched_models:
            sql_list = connection.ops.sequence_reset_sql(no_style(), sorted(touched_models, key=lambda m: m._meta.db_table))
            if sql_list:
                with connection.cursor() as cursor:
                    for sql in sql_list:
                        cursor.execute(sql)

        self.stdout.write(self.style.SUCCESS(f"DONE: loaded {total_saved} hierarchy records and reset PostgreSQL sequences."))
