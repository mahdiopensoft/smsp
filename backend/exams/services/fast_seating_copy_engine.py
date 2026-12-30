"""
High-throughput, low-RAM student seating engine for national-scale exams
(250,000–500,000+ students).

Preserves the exact deterministic Ministry distribution invariant:
    Governorate -> Directorate -> Exam Center (or School fallback)
    -> Committee -> Official Seat Number -> Student ID
so every K adjacent seats inside any Exam Center / Committee receive K strictly
distinct models while streaming inserts into PostgreSQL via `COPY FROM STDIN`
in bounded chunks with live progress callbacks.
"""
from __future__ import annotations

import hashlib
import io
import time
from typing import Callable, Iterable, Sequence

from django.db import connection
from django.utils import timezone

from exams.models.StudentExamRegistration import StudentExamRegistration
from exams.services.exam_registration_service import (
    _natural_sort_key,
    get_eligible_students_queryset,
)

REGISTRATION_COPY_COLS = (
    "is_deleted",
    "created_at",
    "student_id",
    "student_profile_id",
    "examVersion_id",
    "exam_center_id",
    "committee_id",
    "seatNumber",
    "secretNumber",
    "isPresent",
    "is_printed",
)

DEFAULT_CHUNK_SIZE = 10000


def _pg_escape(val) -> str:
    if val is None:
        return r"\N"
    if isinstance(val, bool):
        return "t" if val else "f"
    s = str(val)
    if "\\" in s or "\t" in s or "\n" in s or "\r" in s:
        s = s.replace("\\", "\\\\").replace("\t", "\\t").replace("\n", "\\n").replace("\r", "\\r")
    return s


def _can_use_pg_copy() -> bool:
    if connection.vendor != "postgresql":
        return False
    with connection.cursor() as cur:
        return hasattr(cur.cursor, "copy_expert")


def _copy_registration_chunk(rows: Sequence[tuple]) -> int:
    buf = io.StringIO()
    for row in rows:
        buf.write("\t".join(_pg_escape(v) for v in row))
        buf.write("\n")
    buf.seek(0)
    cols_sql = ", ".join(f'"{c}"' for c in REGISTRATION_COPY_COLS)
    table = StudentExamRegistration._meta.db_table
    sql = f'COPY "{table}" ({cols_sql}) FROM STDIN WITH (FORMAT text, NULL \'\\N\')'
    with connection.cursor() as cur:
        cur.copy_expert(sql, buf)
    return len(rows)


def _fast_seat_sort_key(value: str):
    """Fast path for pure-digit seat numbers (common for 500k records), fallback to natural sort."""
    s = str(value or "").strip()
    if not s:
        return ((1, ""),)
    if s.isdigit():
        return ((0, int(s)),)
    return _natural_sort_key(s)


def _load_geo_and_hall_lookups() -> dict:
    """Load compact lookup dicts (~1-3 MB total) to avoid 8-table ORM select_related joins."""
    from OpenSoftCoreV41.common.models.Branch import Organization
    from OpenSoftCoreV41.common.models.Directorate import Directorate
    from academic.models.schools.ExamCenter import ExamCenter
    from academic.models.schools.ExamCommittee import ExamCommittee

    centers = {}
    for cid, code, name_ar, gov_id, dir_id in ExamCenter.objects.filter(
        is_deleted=False
    ).values_list("id", "code", "name_ar", "governorate_id", "directorate_id"):
        centers[cid] = (gov_id, dir_id, (0, _natural_sort_key(code or name_ar), cid))

    committees = {}
    for comm_id, name in ExamCommittee.objects.filter(
        is_deleted=False
    ).values_list("id", "name"):
        committees[comm_id] = (0, _natural_sort_key(name), comm_id)

    dir_to_gov = dict(
        Directorate.objects.values_list("id", "fk_governorate_id")
    )

    # Resolve Organization -> (name_sort_key, gov_id, dir_id) including parent chain
    raw_orgs = {}
    for oid, name_ar, gov_id, dir_id, parent_id in Organization.objects.values_list(
        "id", "name_ar", "fk_governorate_id", "fk_directorate_id", "fk_parent_organization_id"
    ):
        raw_orgs[oid] = (name_ar or "", gov_id, dir_id, parent_id)

    orgs = {}
    for oid, (name_ar, gov_id, dir_id, parent_id) in raw_orgs.items():
        cur_gov, cur_dir, cur_parent = gov_id, dir_id, parent_id
        depth = 0
        while (not cur_gov or not cur_dir) and cur_parent and depth < 4:
            p = raw_orgs.get(cur_parent)
            if not p:
                break
            cur_gov = cur_gov or p[1]
            cur_dir = cur_dir or p[2]
            cur_parent = p[3]
            depth += 1
        if not cur_gov and cur_dir:
            cur_gov = dir_to_gov.get(cur_dir)
        orgs[oid] = (cur_gov, cur_dir, (1, _natural_sort_key(name_ar), oid))

    return {
        "centers": centers,
        "committees": committees,
        "dir_to_gov": dir_to_gov,
        "orgs": orgs,
    }


def _load_seat_assignment_tuples(student_qs, academic_year_id: int | None) -> dict[int, tuple]:
    """
    Stream active StudentSeatAssignment tuples using an IN subquery (never passing 500k IDs
    as literal bind params). Returns `{student_id: (seat_number, secret_number, exam_center_id, committee_id)}`.
    """
    from academic.models.schools.StudentSeatAssignment import StudentSeatAssignment

    base_qs = StudentSeatAssignment.objects.filter(
        student_id__in=student_qs.values("id"),
        is_deleted=False,
    )

    seat_map: dict[int, tuple] = {}
    cols = ("student_id", "seat_number", "secret_number", "exam_center_id", "committee_id")

    if academic_year_id:
        year_iter = (
            base_qs.filter(academic_year_id=academic_year_id)
            .order_by("is_retake", "exam_round", "-id")
            .values_list(*cols)
            .iterator(chunk_size=20000)
        )
        for sid, seat_no, secret_no, ec_id, comm_id in year_iter:
            if sid not in seat_map:
                seat_map[sid] = (seat_no, secret_no, ec_id, comm_id)

    fallback_qs = base_qs.exclude(academic_year_id=academic_year_id) if academic_year_id else base_qs
    for sid, seat_no, secret_no, ec_id, comm_id in (
        fallback_qs.order_by("-academic_year_id", "is_retake", "exam_round", "-id")
        .values_list(*cols)
        .iterator(chunk_size=20000)
    ):
        if sid not in seat_map:
            seat_map[sid] = (seat_no, secret_no, ec_id, comm_id)

    return seat_map


def _match_region_group(org_id, dir_id, gov_id, region_rules: list[tuple]) -> int | None:
    if not region_rules:
        return None
    for g_idx, r_org, r_dir, r_gov in region_rules:
        if r_org and org_id and r_org == org_id:
            return g_idx
        if r_dir and dir_id and r_dir == dir_id:
            return g_idx
        if r_gov and gov_id and r_gov == gov_id:
            return g_idx
    return None


def _fast_secret_code(exam_id: int, student_id: int) -> str:
    digest = hashlib.blake2b(f"{exam_id}:{student_id}".encode("ascii"), digest_size=4).hexdigest().upper()
    return f"S{digest[:6]}"


def stream_seat_students_for_exam(
    exam,
    versions: list,
    *,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    on_progress: Callable[[int, int, float, int | None], None] | None = None,
) -> int:
    """
    Deterministically sort and stream-insert `StudentExamRegistration` rows for all
    eligible students of `exam` across `versions`, invoking `on_progress(processed, total, rate, eta)`
    after each committed chunk.
    """
    if not versions:
        return 0

    student_qs = get_eligible_students_queryset(exam)
    lookups = _load_geo_and_hall_lookups()
    centers = lookups["centers"]
    committees = lookups["committees"]
    dir_to_gov = lookups["dir_to_gov"]
    orgs = lookups["orgs"]

    exam_year_id = getattr(exam, "year_id", None)
    seat_map = _load_seat_assignment_tuples(student_qs, exam_year_id)

    no_hall_key = (1, ((1, ""),), 0)
    no_comm_key = (1, ((1, ""),), 0)

    # Compact tuple per student (~110 bytes -> ~55 MB for 500k students):
    # (sort_key, student_id, user_id, org_id, gov_id, dir_id, exam_center_id, committee_id, seat_val, secret_val)
    entries = []
    student_iter = (
        student_qs.values_list(
            "id", "user_id", "academic_number", "organization_id", "directorate_id", "exam_center_id"
        ).iterator(chunk_size=20000)
    )
    for sid, user_id, acad_no, org_id, s_dir_id, s_ec_id in student_iter:
        assign = seat_map.get(sid)
        if assign:
            a_seat, a_secret, a_ec_id, comm_id = assign
        else:
            a_seat, a_secret, a_ec_id, comm_id = None, None, None, None

        ec_id = a_ec_id or s_ec_id
        ec_info = centers.get(ec_id) if ec_id else None
        org_info = orgs.get(org_id) if org_id else None

        dir_id = (ec_info[1] if ec_info else None) or s_dir_id or (org_info[1] if org_info else None)
        gov_id = (
            (ec_info[0] if ec_info else None)
            or (dir_to_gov.get(s_dir_id) if s_dir_id else None)
            or (org_info[0] if org_info else None)
            or (dir_to_gov.get(dir_id) if dir_id else None)
        )

        hall_key = ec_info[2] if ec_info else (org_info[2] if org_info else no_hall_key)
        comm_key = committees.get(comm_id, no_comm_key) if comm_id else no_comm_key

        seat_val = str(a_seat).strip() if a_seat else (str(acad_no).strip() if acad_no else "")
        secret_val = str(a_secret).strip() if a_secret else ""

        sort_key = (gov_id or 0, dir_id or 0, hall_key, comm_key, _fast_seat_sort_key(seat_val or str(sid)), sid)
        entries.append((sort_key, sid, user_id, org_id, gov_id, dir_id, ec_id, comm_id, seat_val, secret_val))

    total = len(entries)
    if total == 0:
        return 0

    # Release seat_map before sorting to keep peak RAM minimal
    seat_map.clear()
    entries.sort(key=lambda item: item[0])

    # Version round-robin & optional regional group rules
    version_ids = [v.id for v in versions]
    num_versions = len(version_ids)
    group_version_ids: dict[int, list[int]] = {}
    for v in versions:
        g_idx = getattr(v, "model_group_index", 0)
        group_version_ids.setdefault(g_idx, []).append(v.id)
    group_counters = {g_idx: 0 for g_idx in group_version_ids}
    global_counter = 0

    region_rules = []
    for assign in exam.model_region_assignments.filter(is_deleted=False):
        try:
            region_rules.append((
                assign.model_group_index,
                int(assign.organization_id) if assign.organization_id else None,
                int(assign.directorate_id) if assign.directorate_id else None,
                int(assign.governorate_id) if assign.governorate_id else None,
            ))
        except (ValueError, TypeError):
            continue

    use_copy = _can_use_pg_copy()
    now_ts = timezone.now()
    now_iso = now_ts.isoformat()
    exam_code = exam.uniqueCode or f"EX{exam.id}"
    started_mono = time.monotonic()
    processed = 0

    if on_progress:
        on_progress(0, total, 0.0, None)

    for start in range(0, total, chunk_size):
        batch = entries[start:start + chunk_size]
        if use_copy:
            copy_rows = []
            for offset, item in enumerate(batch):
                _, sid, user_id, org_id, gov_id, dir_id, ec_id, comm_id, seat_val, secret_val = item
                g_idx = _match_region_group(org_id, dir_id, gov_id, region_rules)
                if g_idx is not None and group_version_ids.get(g_idx):
                    vids = group_version_ids[g_idx]
                    c = group_counters[g_idx]
                    vid = vids[c % len(vids)]
                    group_counters[g_idx] = c + 1
                else:
                    vid = version_ids[global_counter % num_versions]
                    global_counter += 1

                final_seat = seat_val or f"{exam_code}-{str(start + offset + 1).zfill(4)}"
                final_secret = secret_val or _fast_secret_code(exam.id, sid)
                copy_rows.append((
                    False,
                    now_iso,
                    user_id,
                    sid,
                    vid,
                    ec_id,
                    comm_id,
                    final_seat,
                    final_secret,
                    None,
                    False,
                ))
            _copy_registration_chunk(copy_rows)
        else:
            objs = []
            for offset, item in enumerate(batch):
                _, sid, user_id, org_id, gov_id, dir_id, ec_id, comm_id, seat_val, secret_val = item
                g_idx = _match_region_group(org_id, dir_id, gov_id, region_rules)
                if g_idx is not None and group_version_ids.get(g_idx):
                    vids = group_version_ids[g_idx]
                    c = group_counters[g_idx]
                    vid = vids[c % len(vids)]
                    group_counters[g_idx] = c + 1
                else:
                    vid = version_ids[global_counter % num_versions]
                    global_counter += 1

                final_seat = seat_val or f"{exam_code}-{str(start + offset + 1).zfill(4)}"
                final_secret = secret_val or _fast_secret_code(exam.id, sid)
                objs.append(
                    StudentExamRegistration(
                        student_id=user_id,
                        student_profile_id=sid,
                        examVersion_id=vid,
                        exam_center_id=ec_id,
                        committee_id=comm_id,
                        seatNumber=final_seat,
                        secretNumber=final_secret,
                        isPresent=None,
                    )
                )
            StudentExamRegistration.objects.bulk_create(objs, batch_size=1000, ignore_conflicts=True)

        processed += len(batch)
        elapsed = max(time.monotonic() - started_mono, 0.001)
        rate = round(processed / elapsed, 1)
        remaining = max(total - processed, 0)
        eta = int(round(remaining / rate)) if rate > 0 else None
        if on_progress:
            on_progress(processed, total, rate, eta)

    return processed
