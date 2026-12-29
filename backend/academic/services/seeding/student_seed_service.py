"""Shared national-scale, streaming, idempotent seeding coordinator for Grade 9 & Grade 12 students.

Designed to seed 250,000 Grade 9 + 250,000 Grade 12 (= 500,000+ students, ~6M DB rows)
across ALL 22 Yemeni governorates & 349 directorates using chunked PostgreSQL `COPY FROM STDIN`:
  - Disjoint academic numbers, seat numbers, secret numbers, PSN codes, phones, guardian IDs, and names
  - Bounded RAM (< 120 MB) & resumable chunk-by-chunk commits with live progress/ETA
  - 100% idempotent & backwards-compatible with existing seeded records
"""
from __future__ import annotations

import os
import shutil
import time
from collections import Counter
from contextlib import nullcontext
from datetime import date

from django.conf import settings
from django.core.management import CommandError
from django.core.management.color import no_style
from django.db import connection, transaction
from django.utils import timezone

from OpenSoftCoreV41.common.models.Branch import Organization
from OpenSoftCoreV41.common.models.Country import Country
from academic.choices.school_choices import ClassPhaseChoice
from academic.models import (
    AcademicYear, ExamCenter, ExamCommittee, Guardian, SchoolClassSubject,
    SchoolClassTrack, Student, StudentEnrollment, StudentSeatAssignment,
    StudentSubjectEnrollment,
)
from academic.services.seeding.grade9_seed_constants import (
    BOYS_SCHOOL_PKS, GIRLS_SCHOOL_PKS, PHOTO_REL_PATH, SCHOOL_TO_CENTER_CODE,
)
from academic.services.seeding.student_bulk_copy_engine import (
    can_use_pg_copy, process_student_chunk,
)

GRADE_CONFIGS = {
    "g9": {
        "label": "Grade 9", "stage": ClassPhaseChoice.PREPARATORY, "level_order": 9,
        "fallback_track_id": 9, "student_prefix": "G9", "psn_prefix": "PSN",
        "guardian_prefix": "9901", "acad_offset": 0, "acad_multiplier": 10000,
        "seat_base": 900000, "secret_base": 500000, "secret_overflow_base": 2500000,
        "phone_base": 3000000, "home_base": 500000, "birth_years": (2010, 2011),
        "name_offset": 0,
    },
    "g12": {
        "label": "Grade 12 Scientific", "stage": ClassPhaseChoice.SECONDARY, "level_order": 12,
        "fallback_track_id": 13, "preferred_track_id": 13, "student_prefix": "G12",
        "psn_prefix": "PSN12", "guardian_prefix": "9912", "acad_offset": 120000,
        "acad_multiplier": 100000, "seat_base": 1200000, "secret_base": 700000,
        "secret_overflow_base": 4500000, "phone_base": 6000000, "home_base": 800000,
        "birth_years": (2007, 2008), "name_offset": 300000,
    },
}


def compute_seat_number(grade_code: str, idx: int) -> str:
    """Disjoint seat numbers up to 1,000,000+ per grade (preserving 900001+ & 1200001+ compat)."""
    if grade_code == "g9" and idx >= 299999:
        return str(3000000 + (idx - 299999) + 1)
    return str(GRADE_CONFIGS[grade_code]["seat_base"] + idx + 1)


def compute_secret_number(grade_code: str, idx: int) -> str:
    """Disjoint secret numbers up to 1,000,000+ per grade (zero overlap at 200k boundary)."""
    cfg = GRADE_CONFIGS[grade_code]
    if idx < 200000:
        return str(cfg["secret_base"] + idx + 1)
    return str(cfg["secret_overflow_base"] + (idx - 200000) + 1)


def _ensure_student_photo():
    photo_abs = os.path.join(settings.MEDIA_ROOT, PHOTO_REL_PATH)
    if os.path.isfile(photo_abs):
        return
    fixture_photo = os.path.join(settings.BASE_DIR, "scripts", "fixtures", "hierarchy", "assets", "student_default.png")
    if os.path.isfile(fixture_photo):
        os.makedirs(os.path.dirname(photo_abs), exist_ok=True)
        shutil.copy2(fixture_photo, photo_abs)
        return
    raise CommandError(f"Default student photo missing at {photo_abs} and {fixture_photo}")


def _resolve_track(cfg):
    preferred_id = cfg.get("preferred_track_id")
    if preferred_id:
        t = SchoolClassTrack.objects.select_related("level", "track").filter(id=preferred_id, is_deleted=False).first()
        if t:
            return t
    t = (
        SchoolClassTrack.objects.select_related("level", "track").filter(level__order=cfg["level_order"], is_deleted=False).first()
        or SchoolClassTrack.objects.select_related("level", "track").filter(id=cfg["fallback_track_id"], is_deleted=False).first()
    )
    if not t:
        raise CommandError(f"{cfg['label']} SchoolClassTrack not found.")
    return t


def _resolve_is_male(org: Organization, idx: int) -> bool:
    if org.id in GIRLS_SCHOOL_PKS:
        return False
    if org.id in BOYS_SCHOOL_PKS:
        return True
    if org.student_type == 2 or ("بنات" in (org.name_ar or "")):
        return False
    if org.student_type == 1 and ("بنين" in (org.name_ar or "")):
        return True
    return idx % 2 == 0


def _build_acad_base(cfg, year_tag: str) -> int:
    yr = int(year_tag) if year_tag.isdigit() else 1447
    if cfg["acad_offset"]:
        return yr * 1000000 + cfg["acad_offset"]
    base = yr * cfg["acad_multiplier"]
    return base if base >= 10000000 else 14470000


def _resolve_school_center_pairs(year: AcademicYear) -> list[tuple[Organization, ExamCenter]]:
    """Dynamically pair ALL active schools across ALL 22 governorates with their directorate's ExamCenter."""
    centers = list(ExamCenter.objects.filter(is_deleted=False, academic_year=year).order_by("governorate_id", "directorate_id", "id"))
    if not centers:
        centers = list(ExamCenter.objects.filter(is_deleted=False).order_by("governorate_id", "directorate_id", "id"))
    if not centers:
        raise CommandError("No ExamCenter records found. Run seed_hierarchy_from_json / seed_yemen_national_centers first.")

    by_code = {str(c.code): c for c in centers}
    by_org = {c.organization_id: c for c in centers if c.organization_id}
    by_dir: dict[int, list[ExamCenter]] = {}
    by_gov: dict[int, list[ExamCenter]] = {}
    for c in centers:
        if c.directorate_id:
            by_dir.setdefault(c.directorate_id, []).append(c)
        if c.governorate_id:
            by_gov.setdefault(c.governorate_id, []).append(c)

    schools = list(
        Organization.objects.select_related("fk_governorate", "fk_directorate")
        .filter(company_level=50, is_deleted=False)
        .order_by("fk_governorate_id", "fk_directorate_id", "id")
    )
    if not schools:
        raise CommandError("No schools found. Run seed_hierarchy_from_json / seed_yemen_national_centers first.")

    pairs: list[tuple[Organization, ExamCenter]] = []
    dir_pick_cursor: Counter = Counter()
    for s in schools:
        legacy_code = SCHOOL_TO_CENTER_CODE.get(s.id)
        if legacy_code and legacy_code in by_code:
            pairs.append((s, by_code[legacy_code]))
            continue
        if s.id in by_org:
            pairs.append((s, by_org[s.id]))
            continue
        d_centers = by_dir.get(s.fk_directorate_id)
        if d_centers:
            pos = dir_pick_cursor[s.fk_directorate_id]
            dir_pick_cursor[s.fk_directorate_id] = pos + 1
            pairs.append((s, d_centers[pos % len(d_centers)]))
            continue
        g_centers = by_gov.get(s.fk_governorate_id)
        if g_centers:
            pairs.append((s, g_centers[s.id % len(g_centers)]))
    return pairs or [(s, centers[i % len(centers)]) for i, s in enumerate(schools)]


def _ensure_committees_for_demand(center_demand: Counter, year: AcademicYear) -> tuple[dict[int, list[int]], int]:
    """Ensure ~30-student halls exist in every active center across Yemen."""
    existing: dict[int, set[str]] = {}
    for cid, cname in ExamCommittee.objects.filter(is_deleted=False, exam_center_id__in=center_demand.keys()).values_list("exam_center_id", "name"):
        existing.setdefault(cid, set()).add(cname)

    new_comms = []
    for cid, needed_students in center_demand.items():
        needed_halls = max(1, (needed_students + 29) // 30)
        have = existing.get(cid, set())
        for h_idx in range(1, needed_halls + 1):
            h_name = f"لجنة رقم {h_idx:02d}"
            if h_name not in have:
                new_comms.append(ExamCommittee(
                    exam_center_id=cid, academic_year=year, name=h_name, num_students=30, is_deleted=False,
                ))
    if new_comms:
        ExamCommittee.objects.bulk_create(new_comms, batch_size=1000)

    comms_by_center: dict[int, list[int]] = {}
    for cid, cm_id in ExamCommittee.objects.filter(is_deleted=False, exam_center_id__in=center_demand.keys()).order_by("exam_center_id", "name", "id").values_list("exam_center_id", "id"):
        comms_by_center.setdefault(cid, []).append(cm_id)
    return comms_by_center, len(new_comms)


def seed_grade_students(
    *,
    grade_code: str,
    total: int,
    refresh_names: bool = False,
    dry_run: bool = False,
    chunk_size: int = 10000,
    skip_subjects: bool = False,
    stdout=None,
    style=None,
) -> dict[str, int]:
    """Stream-seed `total` students (up to 1,000,000+ per grade) across all Yemeni centers."""
    if grade_code not in GRADE_CONFIGS:
        raise CommandError(f"Unknown grade_code: {grade_code}")
    if total < 1:
        raise CommandError("--count must be >= 1")
    chunk_size = max(100, min(50000, int(chunk_size)))
    cfg = GRADE_CONFIGS[grade_code]
    _ensure_student_photo()

    year = (
        AcademicYear.objects.filter(is_current=True, is_deleted=False).order_by("-id").first()
        or AcademicYear.objects.filter(is_deleted=False).order_by("-id").first()
    )
    if not year:
        raise CommandError("No active AcademicYear found.")
    track = _resolve_track(cfg)
    if track.level.stage != cfg["stage"]:
        track.level.stage = cfg["stage"]
        track.level.save(update_fields=["stage"])

    class_subject_ids = list(SchoolClassSubject.objects.filter(class_track=track, is_deleted=False).order_by("id").values_list("id", flat=True))
    if not class_subject_ids:
        raise CommandError(f"No SchoolClassSubject rows found for class_track={track.id}.")

    yemen = Country.objects.filter(is_deleted=False).order_by("id").first()
    yemen_id = yemen.id if yemen else None
    pairs = _resolve_school_center_pairs(year)
    n_pairs = len(pairs)
    center_ids_used = {c.id for _s, c in pairs}
    govs_used = {s.fk_governorate_id for s, _c in pairs if s.fk_governorate_id}

    q_full, rem = divmod(total, n_pairs)
    center_demand: Counter = Counter()
    for p_idx, (_s, c) in enumerate(pairs):
        cnt = q_full + (1 if p_idx < rem else 0)
        if cnt > 0:
            center_demand[c.id] += cnt

    year_tag = str(year.hijri_year or "1447")[:4]
    acad_base = _build_acad_base(cfg, year_tag)
    now_ts = timezone.now()
    today_date = date.today()
    use_copy = can_use_pg_copy()
    t0 = time.monotonic()

    totals = Counter()
    outer_ctx = transaction.atomic() if dry_run else nullcontext()
    with outer_ctx:
        with transaction.atomic():
            comms_by_center, new_comms_cnt = _ensure_committees_for_demand(center_demand, year)
        totals["committees"] = new_comms_cnt

        center_cursor: Counter = Counter()
        for start in range(0, total, chunk_size):
            end = min(total, start + chunk_size)
            with transaction.atomic():
                res = process_student_chunk(
                    grade_code=grade_code, cfg=cfg, start_idx=start, end_idx=end, pairs=pairs,
                    comms_by_center=comms_by_center, center_cursor=center_cursor,
                    class_subject_ids=class_subject_ids, track=track, year=year, year_tag=year_tag,
                    acad_base=acad_base, yemen_id=yemen_id, refresh_names=refresh_names,
                    skip_subjects=skip_subjects, use_copy=use_copy, now_ts=now_ts, today_date=today_date,
                    resolve_is_male_fn=_resolve_is_male, compute_seat_fn=compute_seat_number,
                    compute_secret_fn=compute_secret_number,
                )
            for k, v in res.items():
                totals[k] += v
            if stdout and total > chunk_size:
                el = max(0.01, time.monotonic() - t0)
                rate = int(end / el)
                eta = int((total - end) / max(1, rate))
                stdout.write(f"  [{cfg['student_prefix']}] {end:,}/{total:,} ({int(end * 100 / total)}%) | {rate:,} ط/ث | المتبقي ~{eta}ث")

        elapsed = max(0.01, time.monotonic() - t0)
        summary = (
            f"{cfg['label']} ({track.level.name_ar}, govs={len(govs_used)}, centers={len(center_ids_used)}, schools={n_pairs}, engine={'PG_COPY' if use_copy else 'ORM'}): "
            f"students+={totals['students']:,}, guardians+={totals['guardians']:,}, committees+={totals['committees']:,}, "
            f"enrollments+={totals['enrollments']:,}, seats+={totals['seats']:,}, subject_enrollments+={totals['subjects']:,} "
            f"| elapsed={elapsed:.1f}s ({int(total / elapsed):,} ط/ث)"
        )
        if dry_run:
            transaction.set_rollback(True)
            if stdout:
                stdout.write((style.WARNING if style else str)(f"DRY-RUN OK: {summary}"))
            return dict(totals)

    if connection.vendor == "postgresql":
        models_to_reset = [ExamCommittee, Guardian, Student, StudentEnrollment, StudentSeatAssignment, StudentSubjectEnrollment]
        sql_list = connection.ops.sequence_reset_sql(no_style(), models_to_reset)
        with connection.cursor() as cursor:
            for sql in sql_list:
                cursor.execute(sql)

    if stdout:
        stdout.write((style.SUCCESS if style else str)(f"DONE: {summary}"))
    return dict(totals)
