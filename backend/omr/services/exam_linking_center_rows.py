"""Expand /api/omr/exam-linking/ results into one row per (exam, exam_center)."""

from __future__ import annotations

from typing import Any

from django.db.models import Count, Q

from academic.models.schools.ExamCenter import ExamCenter
from exams.models.ExamPrintEnvelope import ExamPrintEnvelope
from omr.models.OMREnvelopeDiscrepancyReport import OMREnvelopeDiscrepancyReport
from omr.services.envelope_lookup_service import parse_center_ids, resolve_envelope_centers
from omr.services.envelope_receipt_service import (
    RECEIVED_ENVELOPE_STATUSES,
    SCANNED_OR_BEYOND_STATUSES,
    compute_receipt_status,
)
from omr.services.exam_linking_filters import resolve_directorate_scope, resolve_governorate_scope


def _resolve_geo_center_ids(directorate_param: Any = None, governorate_param: Any = None) -> set[int] | None:
    if directorate_param and str(directorate_param).strip() not in ("", "all"):
        _dir_names, _child_schools, fk_dir_ids, _disp = resolve_directorate_scope(directorate_param)
        if fk_dir_ids:
            return set(ExamCenter.objects.filter(directorate_id__in=fk_dir_ids).values_list("id", flat=True))
        return set()
    if governorate_param and str(governorate_param).strip() not in ("", "all"):
        _gov_names, _child_schools, gov_ids = resolve_governorate_scope(governorate_param)
        if gov_ids:
            return set(
                ExamCenter.objects.filter(
                    Q(governorate_id__in=gov_ids) | Q(directorate__fk_governorate_id__in=gov_ids)
                ).values_list("id", flat=True)
            )
        return set()
    return None


def _build_center_summary(
    envs: list[ExamPrintEnvelope],
    disc_by_env: dict[int, int],
) -> dict[str, Any]:
    total = len(envs)
    received = sum(1 for e in envs if e.status in RECEIVED_ENVELOPE_STATUSES)
    scanning = sum(1 for e in envs if e.status == ExamPrintEnvelope.Status.SCANNING)
    scanned = sum(1 for e in envs if e.status in SCANNED_OR_BEYOND_STATUSES)
    expected_students = sum(int(e.students_count or 0) for e in envs)
    reserve_total = sum(int(e.reserve_count or 0) for e in envs)
    received_sheets = sum(int(e.received_sheets_count or 0) for e in envs)
    absent_total = sum(int(e.absent_count or 0) for e in envs)
    damaged_total = sum(int(e.damaged_count or 0) for e in envs)
    open_disc = sum(disc_by_env.get(e.id, 0) for e in envs)
    status_code, status_label = compute_receipt_status(total, received, scanned, scanning, open_disc)
    return {
        "envelopes_total": total,
        "envelopes_received": received,
        "envelopes_scanning": scanning,
        "envelopes_scanned": scanned,
        "envelopes_expected_students": expected_students,
        "envelopes_reserve_total": reserve_total,
        "envelopes_received_sheets": received_sheets,
        "envelopes_absent_total": absent_total,
        "envelopes_damaged_total": damaged_total,
        "open_discrepancies_count": open_disc,
        "receipt_status": status_code,
        "receipt_status_label": status_label,
        "registered_students_count": expected_students,
    }


def expand_exam_results_by_center(
    results: list[dict[str, Any]],
    center_param: Any = None,
    *,
    directorate_param: Any = None,
    governorate_param: Any = None,
) -> list[dict[str, Any]]:
    """Split each exam row into separate rows per ExamCenter with accurate center-scoped stats."""
    exam_ids = [r["id"] for r in results if r.get("id")]
    if not exam_ids:
        return results

    selected_cids = set(parse_center_ids(center_param))
    geo_cids = None if selected_cids else _resolve_geo_center_ids(directorate_param, governorate_param)

    all_envs = list(
        ExamPrintEnvelope.objects.filter(exam_id__in=exam_ids, is_deleted=False).only(
            "id",
            "exam_id",
            "exam_center_id",
            "status",
            "students_count",
            "reserve_count",
            "received_sheets_count",
            "absent_count",
            "damaged_count",
        )
    )
    missing_center_ids = [e.id for e in all_envs if not e.exam_center_id]
    resolved_map = resolve_envelope_centers(missing_center_ids) if missing_center_ids else {}

    grouped: dict[int, dict[int | None, list[ExamPrintEnvelope]]] = {}
    used_cids: set[int] = set()
    used_env_ids: list[int] = []

    for env in all_envs:
        cid = env.exam_center_id or (resolved_map.get(env.id)[0] if env.id in resolved_map else None)
        if selected_cids:
            if cid not in selected_cids:
                continue
        elif geo_cids is not None and cid is not None and cid not in geo_cids:
            continue
        grouped.setdefault(env.exam_id, {}).setdefault(cid, []).append(env)
        used_env_ids.append(env.id)
        if cid is not None:
            used_cids.add(cid)

    disc_by_env: dict[int, int] = {}
    if used_env_ids:
        disc_by_env = dict(
            OMREnvelopeDiscrepancyReport.objects.filter(
                envelope_id__in=used_env_ids,
                is_deleted=False,
                status=OMREnvelopeDiscrepancyReport.Status.OPEN,
            )
            .values("envelope_id")
            .annotate(c=Count("id"))
            .values_list("envelope_id", "c")
        )

    center_meta = {
        c["id"]: c
        for c in ExamCenter.objects.filter(id__in=used_cids).values(
            "id", "name_ar", "directorate__name_ar", "directorate__fk_governorate__name_ar"
        )
    }

    expanded: list[dict[str, Any]] = []
    for row in results:
        eid = row.get("id")
        by_cid = grouped.get(eid)
        if not by_cid:
            expanded.append({**row, "row_key": f"{eid}-none", "exam_center_id": None})
            continue

        sorted_cids = sorted(
            by_cid.keys(),
            key=lambda c: ((center_meta.get(c, {}).get("name_ar") or "") if c is not None else "", c or 0),
        )
        for cid in sorted_cids:
            envs = by_cid[cid]
            summary = _build_center_summary(envs, disc_by_env)
            meta = center_meta.get(cid) if cid is not None else None
            cname = meta["name_ar"] if meta else (row.get("exam_center_name") or row.get("school_center") or "")
            dname = (meta["directorate__name_ar"] or "") if meta else (row.get("exam_center_directorate") or row.get("directorate") or "")
            gname = (meta["directorate__fk_governorate__name_ar"] or "") if meta else (row.get("exam_center_governorate") or row.get("governorate") or "")
            expanded.append(
                {
                    **row,
                    **summary,
                    "row_key": f"{eid}-{cid if cid is not None else 'none'}",
                    "exam_center_id": cid,
                    "exam_center_name": cname,
                    "exam_center_directorate": dname,
                    "exam_center_governorate": gname,
                    "exam_centers_list": [cname] if cname else [],
                    "exam_centers_count": 1 if cname else 0,
                    "school_center": cname or row.get("school_center") or "",
                }
            )
    return expanded
