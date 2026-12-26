"""Unified dependency-ordered CLI runner for SMSP backend utility scripts.

Run from inside `backend/`:
    python scripts/manage_scripts.py list
    python scripts/manage_scripts.py bootstrap
    python scripts/manage_scripts.py seed-extra
    python scripts/manage_scripts.py demo-exam
    python scripts/manage_scripts.py maintain reset-seq
    python scripts/manage_scripts.py verify
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
BACKEND_DIR = SCRIPTS_DIR.parent


def _run_step(title: str, cmd: list[str], *, dry_run: bool = False) -> None:
    joined = " ".join(cmd)
    print(f"\n==> [{title}] {joined}")
    if dry_run:
        return
    env = os.environ.copy()
    existing_pp = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = f"{BACKEND_DIR}{os.pathsep}{existing_pp}" if existing_pp else str(BACKEND_DIR)
    result = subprocess.run(cmd, cwd=str(BACKEND_DIR), env=env)
    if result.returncode != 0:
        raise SystemExit(f"Step failed ({result.returncode}): {title}")


def _py(*args: str) -> list[str]:
    return [sys.executable, *args]


def cmd_bootstrap(args: argparse.Namespace) -> None:
    """Stage 1: Migrate -> Sync Screens -> Hierarchy -> Full School Setup -> Reset Sequences."""
    steps: list[tuple[str, list[str]]] = [
        ("1/5 Apply migrations", _py("manage.py", "migrate")),
        ("2/5 Sync all screens & Gate Sync", _py("manage.py", "sync_all_screens")),
        ("3/5 Load JSON geo & org hierarchy", _py("manage.py", "seed_hierarchy_from_json")),
        (
            "4/5 Seed full school academic setup & students",
            _py("manage.py", "seed_full_academic_and_students", "--students", str(args.students)),
        ),
        ("5/5 Reset PostgreSQL sequences", _py("scripts/maintenance/reset_db_sequences.py")),
    ]
    for title, cmd in steps:
        _run_step(title, cmd, dry_run=args.dry_run)


def cmd_seed_extra(args: argparse.Namespace) -> None:
    """Stage 2: Seed complementary sectors in dependency order (Study Systems -> Universities -> Institutes -> Chemistry)."""
    steps: list[tuple[str, list[str]]] = [
        ("1/4 Seed study systems", _py("scripts/seeds/seed_study_systems.py")),
        ("2/4 Seed higher-education organizations", _py("scripts/seeds/seed_higher_education_orgs.py")),
        ("3/4 Seed institutes data", _py("scripts/seeds/seed_institutes_data.py")),
        ("4/4 Seed chemistry question bank", _py("scripts/seeds/seed_chemistry_bank_questions.py")),
    ]
    for title, cmd in steps:
        _run_step(title, cmd, dry_run=args.dry_run)


def cmd_demo_exam(args: argparse.Namespace) -> None:
    """Stage 3: Create demo Grade 9 History exam and seed student submissions (depends on exam creation)."""
    steps: list[tuple[str, list[str]]] = [
        ("1/2 Create Grade 9 Sanaa History exam", _py("scripts/seeds/create_grade9_sanaa_history_exam.py")),
        ("2/2 Seed History student submissions", _py("scripts/seeds/seed_history_submissions.py")),
    ]
    for title, cmd in steps:
        _run_step(title, cmd, dry_run=args.dry_run)


def cmd_maintain(args: argparse.Namespace) -> None:
    """Maintenance tools: backup, restore (uses backup_data.py), or reset-seq."""
    mapping = {
        "backup": ("Backup database fixtures", _py("scripts/maintenance/backup_data.py", *args.extra)),
        "restore": ("Restore default database fixtures", _py("scripts/maintenance/restore_default_db.py", *args.extra)),
        "reset-seq": ("Reset PostgreSQL sequences", _py("scripts/maintenance/reset_db_sequences.py")),
    }
    title, cmd = mapping[args.action]
    _run_step(title, cmd, dry_run=args.dry_run)


def cmd_verify(args: argparse.Namespace) -> None:
    """Stage 4: Run OMR & exam dispatch verification scripts."""
    steps: list[tuple[str, list[str]]] = [
        ("1/3 Verify OMR grading", _py("scripts/verification/test_omr_grading.py")),
        ("2/3 Verify multipage & control", _py("scripts/verification/test_multipage_and_control.py")),
        ("3/3 Verify exam dispatch pipeline", _py("scripts/verification/verify_exam_dispatch_pipeline.py")),
    ]
    for title, cmd in steps:
        _run_step(title, cmd, dry_run=args.dry_run)


def cmd_list(_args: argparse.Namespace) -> None:
    """Display the organized script folders and dependency pipeline."""
    print(
        "SMSP Unified Scripts Pipeline (run from backend/):\n"
        "  1. bootstrap               : migrate -> sync_all_screens -> seed_hierarchy -> seed_full_academic -> reset_db_sequences\n"
        "  2. seed-extra              : seed_study_systems -> seed_higher_education_orgs -> seed_institutes_data -> seed_chemistry_bank_questions\n"
        "  3. demo-exam               : create_grade9_sanaa_history_exam -> seed_history_submissions\n"
        "  4. maintain <action>       : backup | restore | reset-seq\n"
        "  5. verify                  : test_omr_grading -> test_multipage_and_control -> verify_exam_dispatch_pipeline\n"
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="manage_scripts.py",
        description="Unified dependency-ordered runner for SMSP backend scripts.",
    )
    parser.add_argument("--dry-run", action="store_true", help="Print commands without executing them.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_boot = sub.add_parser("bootstrap", help="Run full official setup pipeline in order.")
    p_boot.add_argument("--students", type=int, default=60, help="Initial students count (default: 60).")
    p_boot.set_defaults(func=cmd_bootstrap)

    p_extra = sub.add_parser("seed-extra", help="Run complementary sector seeders in dependency order.")
    p_extra.set_defaults(func=cmd_seed_extra)

    p_demo = sub.add_parser("demo-exam", help="Create demo History exam then seed submissions.")
    p_demo.set_defaults(func=cmd_demo_exam)

    p_maint = sub.add_parser("maintain", help="Run maintenance utility (backup, restore, reset-seq).")
    p_maint.add_argument("action", choices=["backup", "restore", "reset-seq"])
    p_maint.add_argument("extra", nargs=argparse.REMAINDER, help="Extra arguments forwarded to the script.")
    p_maint.set_defaults(func=cmd_maintain)

    p_ver = sub.add_parser("verify", help="Run verification scripts (OMR, multipage, exam dispatch).")
    p_ver.set_defaults(func=cmd_verify)

    p_list = sub.add_parser("list", help="Show stages and dependency order.")
    p_list.set_defaults(func=cmd_list)
    return parser


def main(argv: list[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
