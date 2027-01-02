"""Fast SQL GROUP BY aggregations by Governorate Office (L30) and Directorate (L40).

Eliminates the catastrophic N+1 per-office/per-directorate loops that previously
scanned 250k+ StudentExamRegistration rows dozens of times per HTTP request.
"""

from __future__ import annotations

from typing import Any

from django.db.models import Count, Exists, OuterRef, Q
from django.db.models.functions import Coalesce

from exams.models.StudentExamRegistration import StudentExamRegistration
from omr.services.review_approval_service import gradebook_submission_q
from submissions.models.Submission import Submission


def _apply_subject_filter(qs, subj_filter: str | None, resolve_subject_fn=None):
    if not subj_filter or subj_filter == "all":
        return qs
    if resolve_subject_fn:
        s_ids, s_names = resolve_subject_fn(subj_filter)
        if s_ids or s_names:
            s_q = Q(examVersion__exam__subject_id__in=s_ids)
            for sn in s_names:
                s_q |= (
                    Q(examVersion__exam__subject__name_ar__icontains=sn)
                    | Q(examVersion__exam__subject__name_en__icontains=sn)
                )
            return qs.filter(s_q)
        return qs
    if str(subj_filter).isdigit():
        return qs.filter(examVersion__exam__subject_id=int(subj_filter))
    return qs.filter(
        Q(examVersion__exam__subject__name_ar__icontains=subj_filter)
        | Q(examVersion__exam__subject__name_en__icontains=subj_filter)
    )


def _format_subject_label(subjects: list[str]) -> str:
    if not subjects:
        return "—"
    if len(subjects) == 1:
        return subjects[0]
    return ", ".join(subjects[:2]) + ("..." if len(subjects) > 2 else "")


def _build_org_counts(CoreOrg):
    """Single-query counts of child directorates & schools per office/directorate."""
    dir_rows = list(
        CoreOrg.objects.filter(company_level=40, is_deleted=False)
        .values("id", "fk_parent_organization_id", "fk_directorate_id")
    )
    dir_ids = [d["id"] for d in dir_rows]
    schools_per_dir = dict(
        CoreOrg.objects.filter(company_level=50, is_deleted=False, fk_parent_organization_id__in=dir_ids)
        .values("fk_parent_organization_id")
        .annotate(cnt=Count("id"))
        .values_list("fk_parent_organization_id", "cnt")
    )
    dirs_per_office: dict[int, int] = {}
    schools_per_office: dict[int, int] = {}
    for d in dir_rows:
        pid = d["fk_parent_organization_id"]
        if pid:
            dirs_per_office[pid] = dirs_per_office.get(pid, 0) + 1
            schools_per_office[pid] = schools_per_office.get(pid, 0) + int(schools_per_dir.get(d["id"], 0))
    return dirs_per_office, schools_per_office, schools_per_dir


def _aggregate_by_geo_key(
    *,
    is_office: bool,
    subj_filter: str | None,
    resolve_subject_fn,
    include_verification: bool,
):
    """Run constant-number SQL GROUP BY queries returning dicts keyed by geo FK ID."""
    if is_office:
        key_expr = Coalesce(
            "exam_center__governorate_id",
            "student_profile__exam_center__governorate_id",
            "student_profile__directorate__fk_governorate_id",
        )
        sub_key_expr = Coalesce(
            "registration__exam_center__governorate_id",
            "registration__student_profile__exam_center__governorate_id",
            "registration__student_profile__directorate__fk_governorate_id",
        )
    else:
        key_expr = Coalesce(
            "exam_center__directorate_id",
            "student_profile__exam_center__directorate_id",
            "student_profile__directorate_id",
        )
        sub_key_expr = Coalesce(
            "registration__exam_center__directorate_id",
            "registration__student_profile__exam_center__directorate_id",
            "registration__student_profile__directorate_id",
        )
    base_regs = _apply_subject_filter(
        StudentExamRegistration.objects.filter(is_deleted=False, examVersion__exam__is_deleted=False),
        subj_filter,
        resolve_subject_fn,
    ).annotate(geo_id=key_expr).exclude(geo_id__isnull=True)

    reg_stats = {
        int(r["geo_id"]): r
        for r in base_regs.values("geo_id").annotate(
            total_students=Count("id"),
            printed_count=Count("id", filter=Q(is_printed=True)),
            exams_count=Count("examVersion__exam_id", distinct=True),
        )
    }

    subj_map: dict[int, list[str]] = {}
    for gid, sname in (
        base_regs.exclude(examVersion__exam__subject__name_ar__isnull=True)
        .exclude(examVersion__exam__subject__name_ar="")
        .values_list("geo_id", "examVersion__exam__subject__name_ar")
        .distinct()
    ):
        subj_map.setdefault(int(gid), []).append(sname)
    base_subs = Submission.objects.filter(is_deleted=False, registration__examVersion__exam__is_deleted=False)
    if subj_filter and subj_filter != "all":
        if resolve_subject_fn:
            s_ids, s_names = resolve_subject_fn(subj_filter)
            if s_ids or s_names:
                s_q = Q(exam__subject_id__in=s_ids)
                for sn in s_names:
                    s_q |= Q(exam__subject__name_ar__icontains=sn) | Q(exam__subject__name_en__icontains=sn)
                base_subs = base_subs.filter(s_q)
        elif str(subj_filter).isdigit():
            base_subs = base_subs.filter(exam__subject_id=int(subj_filter))
        else:
            base_subs = base_subs.filter(
                Q(exam__subject__name_ar__icontains=subj_filter)
                | Q(exam__subject__name_en__icontains=subj_filter)
            )
    base_subs = base_subs.annotate(geo_id=sub_key_expr).exclude(geo_id__isnull=True)

    sub_stats = {
        int(r["geo_id"]): r
        for r in base_subs.values("geo_id").annotate(
            completed_count=Count("registration_id", distinct=True, filter=gradebook_submission_q()),
            scanned_count=Count("registration_id", distinct=True),
            needs_review_count=Count("registration_id", distinct=True, filter=Q(status=Submission.Status.NEEDS_REVIEW)),
            failed_scan_count=Count("registration_id", distinct=True, filter=Q(status=Submission.Status.FAILED)),
        )
    }

    missing_map: dict[int, int] = {}
    if include_verification:
        has_sub = Submission.objects.filter(registration_id=OuterRef("pk"), is_deleted=False)
        missing_map = {
            int(gid): int(cnt)
            for gid, cnt in base_regs.filter(is_printed=True)
            .annotate(_has_sub=Exists(has_sub))
            .filter(_has_sub=False)
            .values("geo_id")
            .annotate(cnt=Count("id"))
            .values_list("geo_id", "cnt")
        }

    return reg_stats, subj_map, sub_stats, missing_map


def aggregate_by_office(
    *,
    CoreOrg,
    search: str = "",
    off_ids: list[int] | None = None,
    subj_filter: str | None = None,
    resolve_subject_fn=None,
    include_verification: bool = False,
) -> list[dict[str, Any]]:
    offices = CoreOrg.objects.filter(company_level=30, is_deleted=False).order_by("branch_no", "id")
    if off_ids:
        offices = offices.filter(Q(id__in=off_ids) | Q(fk_governorate_id__in=off_ids))
    if search:
        offices = offices.filter(name_ar__icontains=search)
    office_list = list(offices)
    if not office_list:
        return []

    dirs_per_office, schools_per_office, _ = _build_org_counts(CoreOrg)
    reg_stats, subj_map, sub_stats, missing_map = _aggregate_by_geo_key(
        is_office=True,
        subj_filter=subj_filter,
        resolve_subject_fn=resolve_subject_fn,
        include_verification=include_verification,
    )

    results: list[dict[str, Any]] = []
    for off in office_list:
        gid = int(off.fk_governorate_id or 0)
        rs = reg_stats.get(gid, {})
        ss = sub_stats.get(gid, {})
        tot = int(rs.get("total_students", 0))
        printed = int(rs.get("printed_count", 0))
        exams_cnt = int(rs.get("exams_count", 0))
        comp = int(ss.get("completed_count", 0))
        scanned = int(ss.get("scanned_count", 0))
        subjs = sorted(subj_map.get(gid, []))
        row: dict[str, Any] = {
            "id": off.id,
            "core_org_id": off.id,
            "office_id": off.id,
            "governorate_id": off.fk_governorate_id or off.id,
            "fk_governorate_id": off.fk_governorate_id,
            "office_name": off.name_ar,
            "governorate_name": off.name_ar.replace("مكتب التربية والتعليم - ", ""),
            "directorates_count": int(dirs_per_office.get(off.id, 0)),
            "schools_count": int(schools_per_office.get(off.id, 0)),
            "exams_count": exams_cnt,
            "subjects": subjs,
            "subject_name": _format_subject_label(subjs),
            "total_students": tot,
            "completed_count": comp,
            "printed_count": printed,
            "printed_rate": round((printed / max(1, tot)) * 100, 1) if tot > 0 else 0.0,
            "print_status": "printed" if (printed > 0 and printed == tot) else ("partial" if printed > 0 else "none"),
        }
        if include_verification:
            row.update({
                "scanned_count": scanned,
                "missing_count": int(missing_map.get(gid, 0)),
                "needs_review_count": int(ss.get("needs_review_count", 0)),
                "failed_scan_count": int(ss.get("failed_scan_count", 0)),
                "absent_count": max(0, tot - scanned),
                "completion_rate": round((scanned / max(1, tot)) * 100, 1) if tot > 0 else 0.0,
            })
        else:
            row.update({
                "absent_count": max(0, tot - comp),
                "completion_rate": round((comp / max(1, tot)) * 100, 1) if tot > 0 else 0.0,
            })
        results.append(row)
    return results


def aggregate_by_directorate(
    *,
    CoreOrg,
    search: str = "",
    off_ids: list[int] | None = None,
    dir_ids: list[int] | None = None,
    subj_filter: str | None = None,
    resolve_subject_fn=None,
    include_verification: bool = False,
) -> list[dict[str, Any]]:
    dirs_qs = CoreOrg.objects.filter(company_level=40, is_deleted=False).select_related("fk_parent_organization")
    if off_ids:
        core_off_ids = list(
            CoreOrg.objects.filter(Q(id__in=off_ids) | Q(fk_governorate_id__in=off_ids), company_level=30).values_list("id", flat=True)
        )
        dirs_qs = dirs_qs.filter(
            Q(fk_parent_organization_id__in=core_off_ids)
            | Q(fk_parent_organization__fk_governorate_id__in=off_ids)
        )
    if dir_ids:
        dirs_qs = dirs_qs.filter(Q(id__in=dir_ids) | Q(fk_directorate_id__in=dir_ids))
    if search:
        dirs_qs = dirs_qs.filter(name_ar__icontains=search)
    dir_list = list(dirs_qs.order_by("branch_no", "id"))
    if not dir_list:
        return []

    _, _, schools_per_dir = _build_org_counts(CoreOrg)
    reg_stats, subj_map, sub_stats, missing_map = _aggregate_by_geo_key(
        is_office=False,
        subj_filter=subj_filter,
        resolve_subject_fn=resolve_subject_fn,
        include_verification=include_verification,
    )

    results: list[dict[str, Any]] = []
    for d in dir_list:
        did = int(d.fk_directorate_id or 0)
        rs = reg_stats.get(did, {})
        ss = sub_stats.get(did, {})
        tot = int(rs.get("total_students", 0))
        printed = int(rs.get("printed_count", 0))
        exams_cnt = int(rs.get("exams_count", 0))
        comp = int(ss.get("completed_count", 0))
        scanned = int(ss.get("scanned_count", 0))
        subjs = sorted(subj_map.get(did, []))
        clean_dir_name = (
            d.name_ar.replace("إدارة التربية والتعليم - مديرية ", "")
            .replace("إدارة التربية والتعليم - ", "")
            .strip()
        )
        parent_office = d.fk_parent_organization
        gov_id = (
            parent_office.fk_governorate_id
            if (parent_office and parent_office.fk_governorate_id)
            else (d.fk_parent_organization_id or d.id)
        )
        row: dict[str, Any] = {
            "id": d.id,
            "directorate_id": d.id,
            "fk_directorate_id": d.fk_directorate_id or d.id,
            "core_org_id": d.id,
            "name": clean_dir_name if include_verification else d.name_ar,
            "full_name": d.name_ar,
            "office_id": d.fk_parent_organization_id,
            "governorate_id": gov_id,
            "fk_governorate_id": parent_office.fk_governorate_id if parent_office else None,
            "office_name": parent_office.name_ar if parent_office else "—",
            "governorate_name": parent_office.name_ar.replace("مكتب التربية والتعليم - ", "") if parent_office else "—",
            "schools_count": int(schools_per_dir.get(d.id, 0)),
            "exams_count": exams_cnt,
            "subjects": subjs,
            "subject_name": _format_subject_label(subjs),
            "total_students": tot,
            "completed_count": comp,
            "printed_count": printed,
            "printed_rate": round((printed / max(1, tot)) * 100, 1) if tot > 0 else 0.0,
            "print_status": "printed" if (printed > 0 and printed == tot) else ("partial" if printed > 0 else "none"),
        }
        if include_verification:
            row.update({
                "scanned_count": scanned,
                "missing_count": int(missing_map.get(did, 0)),
                "absent_count": max(0, tot - scanned),
                "completion_rate": round((scanned / max(1, tot)) * 100, 1) if tot > 0 else 0.0,
            })
        else:
            row.update({
                "absent_count": max(0, tot - comp),
                "completion_rate": round((comp / max(1, tot)) * 100, 1) if tot > 0 else 0.0,
            })
        results.append(row)
    return results
