"""Unified dependency-ordered bootstrap command for SMSP.

Runs the official setup and seeding pipeline in strict dependency order:
    1. sync_all_screens (+ setup_control_gate_sync)
    2. seed_hierarchy_from_json (academic years, geo hierarchy, schools, exam centers)
    3. seed_full_academic_and_students --academic-only (levels, tracks, subjects, grading, committees, schedules)
    4. seed_official_grade9_curriculum (optional via --with-official-curriculum)
    5. seed_grade9_students (when --g9-count > 0)
    6. seed_grade12_students (when --g12-count > 0)
"""
from __future__ import annotations

from django.core.management import call_command
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Run the complete SMSP screens sync, hierarchy, academic setup, and student seeding pipeline in order."

    def add_arguments(self, parser):
        parser.add_argument(
            "--skip-screens",
            action="store_true",
            help="Skip sync_all_screens (and setup_control_gate_sync).",
        )
        parser.add_argument(
            "--skip-hierarchy",
            action="store_true",
            help="Skip seed_hierarchy_from_json.",
        )
        parser.add_argument(
            "--with-national-centers",
            action="store_true",
            help="Seed nationwide offices, schools & exam centers across ALL 22 Yemen governorates & 349 directorates (auto-enabled when g9/g12 count >= 10000).",
        )
        parser.add_argument(
            "--skip-national-centers",
            action="store_true",
            help="Skip nationwide centers expansion even for large student counts.",
        )
        parser.add_argument(
            "--centers-per-directorate",
            type=int,
            default=2,
            help="Exam centers per directorate across all 349 directorates when seeding national centers (default: 2 -> ~800 centers).",
        )
        parser.add_argument(
            "--chunk-size",
            type=int,
            default=10000,
            help="Streaming chunk size per transaction for student seeding (default: 10000).",
        )
        parser.add_argument(
            "--with-official-curriculum",
            action="store_true",
            help="Also run seed_official_grade9_curriculum (official Grade 9 units, lessons & questions).",
        )
        parser.add_argument(
            "--g9-count",
            type=int,
            default=30,
            help="Number of Grade 9 students to seed (default: 30; supports 250000+; pass 0 to skip).",
        )
        parser.add_argument(
            "--g12-count",
            type=int,
            default=30,
            help="Number of Grade 12 Scientific students to seed (default: 30; supports 250000+; pass 0 to skip).",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Print the ordered execution plan without modifying the database.",
        )

    def handle(self, *args, **options):
        dry_run = bool(options["dry_run"])
        g9_count = max(0, int(options["g9_count"]))
        g12_count = max(0, int(options["g12_count"]))
        chunk_size = int(options["chunk_size"])
        use_national_centers = (
            bool(options["with_national_centers"]) or g9_count >= 10000 or g12_count >= 10000
        ) and not bool(options["skip_national_centers"])

        steps: list[tuple[str, str, dict]] = []
        if not options["skip_screens"]:
            steps.append(("Sync all screens & Gate Sync factories", "sync_all_screens", {}))
        if not options["skip_hierarchy"]:
            steps.append(("Load JSON geo hierarchy, organizations & exam centers", "seed_hierarchy_from_json", {}))
        if use_national_centers:
            steps.append((
                f"Expand Yemen nationwide offices, schools & exam centers (all 22 govs / 349 dirs, {options['centers_per_directorate']}/dir)",
                "seed_yemen_national_centers",
                {"centers_per_directorate": int(options["centers_per_directorate"])},
            ))
        steps.append((
            "Seed full school academic setup (levels, tracks, subjects, grading, committees, schedules)",
            "seed_full_academic_and_students",
            {"academic_only": True},
        ))
        if options["with_official_curriculum"]:
            steps.append(("Seed official Grade 9 curriculum & Question Bank", "seed_official_grade9_curriculum", {}))
        if g9_count > 0:
            steps.append((f"Seed Grade 9 students (count={g9_count:,})", "seed_grade9_students", {"count": g9_count, "chunk_size": chunk_size}))
        if g12_count > 0:
            steps.append((f"Seed Grade 12 Scientific students (count={g12_count:,})", "seed_grade12_students", {"count": g12_count, "chunk_size": chunk_size}))

        total = len(steps)
        if dry_run:
            self.stdout.write(self.style.WARNING("BOOTSTRAP_SMSP [DRY-RUN] — Planned dependency order:"))
            for idx, (label, cmd_name, kwargs) in enumerate(steps, start=1):
                arg_str = " ".join(
                    f"--{k.replace('_', '-')}" if v is True else f"--{k.replace('_', '-')} {v}"
                    for k, v in kwargs.items()
                    if v is not False
                )
                suffix = f" {arg_str}" if arg_str else ""
                self.stdout.write(f"  [{idx}/{total}] {label} -> python manage.py {cmd_name}{suffix}")
            return

        for idx, (label, cmd_name, kwargs) in enumerate(steps, start=1):
            self.stdout.write(self.style.MIGRATE_HEADING(f"\n[{idx}/{total}] {label}..."))
            call_command(cmd_name, **kwargs, stdout=self.stdout, stderr=self.stderr)

        self.stdout.write(self.style.SUCCESS(
            f"\nBOOTSTRAP_SMSP_COMPLETE | steps={total}, g9_count={g9_count}, g12_count={g12_count}, "
            f"official_curriculum={bool(options['with_official_curriculum'])}"
        ))
