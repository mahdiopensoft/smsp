"""Seeding services package for the academic app.

Keeps all idempotent curriculum, reference-table, and student seed engines
separated from production business services in `academic/services/schools/`.
"""
from academic.services.seeding.curriculum_seed_service import seed_school_curriculum
from academic.services.seeding.full_seed_service import seed_academic_setup
from academic.services.seeding.student_seed_service import seed_grade_students

__all__ = [
    "seed_academic_setup",
    "seed_grade_students",
    "seed_school_curriculum",
]
