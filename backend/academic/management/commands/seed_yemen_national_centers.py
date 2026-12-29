"""Management command to seed nationwide Yemen offices, schools & exam centers across all 22 governorates."""
from django.core.management import BaseCommand

from academic.services.seeding.national_centers_seed_service import seed_yemen_national_centers


class Command(BaseCommand):
    help = "Seed Governorate offices (22), Directorate offices (349), Schools, and Exam Centers across all of Yemen."

    def add_arguments(self, parser):
        parser.add_argument(
            "--centers-per-directorate",
            type=int,
            default=2,
            help="Base number of exam centers per directorate across all 349 directorates (default: 2 -> ~800 centers).",
        )
        parser.add_argument(
            "--schools-per-center",
            type=int,
            default=2,
            help="Number of feeder schools per exam center (default: 2 -> ~1,600 schools).",
        )
        parser.add_argument(
            "--urban-bonus",
            type=int,
            default=1,
            help="Extra centers per directorate in high-density urban governorates (Amanat Al Asimah, Aden, Taiz, Hodeidah, Ibb).",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Simulate inside a rolled-back transaction without committing changes.",
        )

    def handle(self, *args, **options):
        seed_yemen_national_centers(
            centers_per_directorate=int(options["centers_per_directorate"]),
            schools_per_center=int(options["schools_per_center"]),
            urban_bonus=int(options["urban_bonus"]),
            dry_run=bool(options["dry_run"]),
            stdout=self.stdout,
            style=self.style,
        )
