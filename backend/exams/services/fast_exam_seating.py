"""High-throughput, low-RAM deterministic exam seating for national scale (250k+ students).

Preserves the exact seating sort order and cyclic model-distribution contract of
`register_students_for_exam`:
    Governorate -> Directorate -> ExamCenter (or School) -> Committee -> SeatNumber -> StudentID

Key optimizations vs ORM object loading:
1. Queries plain lightweight tuples via `.values_list(...)` instead of materializing
   millions of Django ORM model instances.
2. Loads `StudentSeatAssignment` tuples without passing 250k IDs in a SQL `IN (...)`.
3. Streams `StudentExamRegistration` creation in bounded chunks (`5,000` rows/chunk)
   so peak memory stays low even at 250,000–1,000,000 students.
4. Does NOT fabricate dummy `usermanager_user` rows for students without login accounts
   (`StudentExamRegistration.student_id` is nullable; `student_profile_id` is authoritative).
"""

from __future__ import annotations

import logging
import time
import uuid
from typing import Any

from django.db import connection
from django.utils import timezone

from academic.models.schools.StudentSeatAssignment import StudentSeatAssignment
from exams.models.StudentExamRegistration import StudentExamRegistration

logger = logging.getLogger("exams.fast_exam_seating")

SEATING_CHUNK_SIZE = 5000


def _load_seat_assignment_tuples(student_ids: list[int], academic_year_id: int | None) -> dict[int, tuple]:
    """Load best active StudentSeatAssignment tuple per student without giant SQL IN clauses."""
    fields = (
        "student_id",
        "seat_number",
        "secret_number",
        "exam_center_id",
        "exam_center__code",
        "exam_center__name_ar",
        "exam_center__governorate_id",
        "exam_center__directorate_id",
        "committee_id",
        "committee__name",
        "academic_year_id",
    )
    base_qs = StudentSeatAssignment.objects.filter(is_deleted=False)
    # For small sets, filter tightly; for national sets, scan active rows once in Python.
    if len(student_ids) <= 5000:
        base_qs = base_qs.filter(student_id__in=student_ids)
        wanted = None
    else:
        wanted = set(student_ids)

    seat_map: dict[int, tuple] = {}
    if academic_year_id:
        year_rows = base_qs.filter(academic_year_id=academic_year_id).order_by(
            "is_retake", "exam_round", "-id"
        ).values_list(*fields).iterator(chunk_size=10000)
        for row in year_rows:
            sid = row[0]
            if wanted is not None and sid not in wanted:
                continue
            if sid not in seat_map:
                seat_map[sid] = row

    if wanted is None:
        missing = [sid for sid in student_ids if sid not in seat_map]
        if missing:
            fb_rows = StudentSeatAssignment.objects.filter(
                is_deleted=False, student_id__in=missing
            ).order_by("-academic_year_id", "is_retake", "exam_round", "-id").values_list(*fields)
            for row in fb_rows:
                seat_map.setdefault(row[0], row)
    elif len(seat_map) < len(wanted):
        fb_rows = base_qs.exclude(academic_year_id=academic_year_id).order_by(
            "-academic_year_id", "is_retake", "exam_round", "-id"
        ).values_list(*fields).iterator(chunk_size=10000)
        for row in fb_rows:
            sid = row[0]
            if sid in wanted and sid not in seat_map:
                seat_map[sid] = row
    return seat_map


def _match_region_group(
    s_org_id: int | None,
    s_dir_id: int | None,
    s_gov_id: int | None,
    region_rules: list[tuple[Any, Any, Any, int]],
) -> int | None:
    if not region_rules:
        return None
    for org_id, dir_id, gov_id, g_idx in region_rules:
        if org_id and s_org_id and int(org_id) == int(s_org_id):
            return g_idx
        if dir_id and s_dir_id and int(dir_id) == int(s_dir_id):
            return g_idx
        if gov_id and s_gov_id and int(gov_id) == int(s_gov_id):
            return g_idx
    return None


def register_students_for_exam_fast(exam: Any, created_versions: list[Any], user: Any = None) -> int:
    """Fast, low-RAM deterministic seating + cyclic model distribution for any exam scale."""
    from exams.services.exam_registration_service import (
        _freeze_versions_keys,
        _natural_sort_key,
        get_eligible_students_queryset,
    )

    t0 = time.perf_counter()
    student_qs = get_eligible_students_queryset(exam)
    student_fields = (
        "id",
        "user_id",
        "academic_number",
        "directorate_id",
        "directorate__fk_governorate_id",
        "organization_id",
        "organization__name_ar",
        "organization__fk_governorate_id",
        "organization__fk_directorate_id",
        "exam_center_id",
        "exam_center__code",
        "exam_center__name_ar",
        "exam_center__governorate_id",
        "exam_center__directorate_id",
    )
    rows = list(student_qs.values_list(*student_fields))
    if not rows:
        _freeze_versions_keys(created_versions, user=user)
        return 0

    t_students = time.perf_counter()
    student_ids = [r[0] for r in rows]
    seat_map = _load_seat_assignment_tuples(student_ids, getattr(exam, "year_id", None))
    t_seats = time.perf_counter()

    # Pre-build lightweight sortable tuples (no nested dicts or ORM objects!)
    # Each entry: (sort_key, sid, user_id, org_id, dir_id, gov_id, ctr_id, com_id, seat_no, secret_no)
    entries: list[tuple] = []
    # Cache natural sort keys for repeated center/committee/school names
    nat_cache: dict[str, tuple] = {}

    def _nat(val: Any) -> tuple:
        txt = str(val or "").strip()
        cached = nat_cache.get(txt)
        if cached is None:
            cached = _natural_sort_key(txt)
            nat_cache[txt] = cached
        return cached

    empty_nat = ((1, ""),)
    for r in rows:
        (
            sid, s_user_id, acad_no, s_dir_id, s_dir_gov_id,
            s_org_id, s_org_name, s_org_gov_id, s_org_dir_id,
            s_ctr_id, s_ctr_code, s_ctr_name, s_ctr_gov_id, s_ctr_dir_id,
        ) = r
        sa = seat_map.get(sid)
        if sa is not None:
            sa_seat = str(sa[1]).strip() if sa[1] else ""
            sa_secret = str(sa[2]).strip() if sa[2] else ""
            ctr_id = sa[3] or s_ctr_id
            ctr_code = sa[4] if sa[3] else s_ctr_code
            ctr_name = sa[5] if sa[3] else s_ctr_name
            ctr_gov = sa[6] if sa[3] else s_ctr_gov_id
            ctr_dir = sa[7] if sa[3] else s_ctr_dir_id
            com_id = sa[8]
            com_name = sa[9]
        else:
            sa_seat = ""
            sa_secret = ""
            ctr_id = s_ctr_id
            ctr_code = s_ctr_code
            ctr_name = s_ctr_name
            ctr_gov = s_ctr_gov_id
            ctr_dir = s_ctr_dir_id
            com_id = None
            com_name = None

        dir_id = ctr_dir or s_dir_id or s_org_dir_id or 0
        gov_id = ctr_gov or s_dir_gov_id or s_org_gov_id or 0
        seat_sort = sa_seat or str(acad_no or sid)
        hall_key = (0, _nat(ctr_code or ctr_name), ctr_id) if ctr_id else (1, _nat(s_org_name), s_org_id or 0)
        com_key = (0, _nat(com_name), com_id) if com_id else (1, empty_nat, 0)
        sort_key = (gov_id, dir_id, hall_key, com_key, _nat(seat_sort), sid)
        seat_final = sa_seat or (str(acad_no).strip() if acad_no else "")
        entries.append((sort_key, sid, s_user_id, s_org_id, dir_id, gov_id, ctr_id, com_id, seat_final, sa_secret))

    del rows, seat_map, student_ids
    entries.sort(key=lambda e: e[0])
    t_sort = time.perf_counter()

    group_versions_map: dict[int, list[Any]] = {}
    for v in created_versions:
        group_versions_map.setdefault(getattr(v, "model_group_index", 0), []).append(v)
    group_counters = {g_idx: 0 for g_idx in group_versions_map}
    global_counter = 0
    num_versions = len(created_versions)
    region_rules = [
        (a.organization_id, a.directorate_id, a.governorate_id, a.model_group_index)
        for a in exam.model_region_assignments.filter(is_deleted=False)
    ]

    # Insert in bounded chunks via PostgreSQL VALUES / bulk_create (low RAM, high speed)
    exam_code = str(exam.uniqueCode or exam.id)
    now_ts = timezone.now()
    total = len(entries)
    insert_sql = (
        f'INSERT INTO "{StudentExamRegistration._meta.db_table}" '
        '("is_deleted","created_at","student_id","student_profile_id","examVersion_id",'
        '"exam_center_id","committee_id","seatNumber","secretNumber","isPresent","is_printed") VALUES '
    )
    use_raw_pg = connection.vendor == "postgresql"

    chunk: list[Any] = []
    for idx, e in enumerate(entries):
        _, sid, s_user_id, s_org_id, dir_id, gov_id, ctr_id, com_id, seat_final, sa_secret = e
        assigned_g = _match_region_group(s_org_id, dir_id, gov_id, region_rules)
        if assigned_g is not None and group_versions_map.get(assigned_g):
            vers = group_versions_map[assigned_g]
            c_idx = group_counters[assigned_g]
            ver_id = vers[c_idx % len(vers)].id
            group_counters[assigned_g] += 1
        else:
            ver_id = created_versions[global_counter % num_versions].id
            global_counter += 1

        seat_no = seat_final or f"{exam_code}-{str(idx + 1).zfill(4)}"
        secret_no = sa_secret or f"S{uuid.uuid4().hex[:6].upper()}"

        if use_raw_pg:
            chunk.append((False, now_ts, s_user_id, sid, ver_id, ctr_id, com_id, seat_no, secret_no, None, False))
        else:
            chunk.append(
                StudentExamRegistration(
                    student_id=s_user_id, student_profile_id=sid, examVersion_id=ver_id,
                    exam_center_id=ctr_id, committee_id=com_id, seatNumber=seat_no,
                    secretNumber=secret_no, isPresent=None, is_printed=False,
                )
            )
        if len(chunk) >= SEATING_CHUNK_SIZE:
            _flush_chunk(insert_sql, chunk, use_raw_pg)
            chunk.clear()

    if chunk:
        _flush_chunk(insert_sql, chunk, use_raw_pg)
        chunk.clear()

    _freeze_versions_keys(created_versions, user=user)
    logger.info(
        "Fast seating exam=%s count=%d | students=%.2fs seats=%.2fs sort=%.2fs insert=%.2fs total=%.2fs",
        exam.id, total,
        t_students - t0, t_seats - t_students, t_sort - t_seats,
        time.perf_counter() - t_sort, time.perf_counter() - t0,
    )
    return total


def _flush_chunk(insert_sql: str, chunk: list[Any], use_raw_pg: bool) -> None:
    if use_raw_pg:
        from psycopg2.extras import execute_values

        with connection.cursor() as cur:
            execute_values(cur, f"{insert_sql}%s ON CONFLICT DO NOTHING", chunk, page_size=SEATING_CHUNK_SIZE)
    else:
        StudentExamRegistration.objects.bulk_create(chunk, batch_size=1000, ignore_conflicts=True)
