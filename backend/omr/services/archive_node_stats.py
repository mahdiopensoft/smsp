"""Fast scoped branch statistics for OMR Scan Archive hierarchy nodes."""

from __future__ import annotations

from typing import Any

from django.db.models import Count

from academic.models.schools.ExamCenter import ExamCenter
from exams.models.Exam import Exam
from exams.models.ExamPrintEnvelope import ExamPrintEnvelope
from omr.models.OMRQuarantineItem import OMRQuarantineItem
from omr.services.envelope_lookup_service import resolve_envelope_centers
from omr.services.envelope_receipt_service import RECEIVED_ENVELOPE_STATUSES
from submissions.models.Submission import Submission

LEVEL_META = {
    "gov": ("محافظة", "mdi-map-marker-outline"),
    "dir": ("مديرية", "mdi-city-variant-outline"),
    "center": ("مركز امتحاني", "mdi-office-building-marker-outline"),
    "env": ("مظروف", "mdi-email-outline"),
}


def compute_archive_node_stats(exam: Exam, level: str, node_id: int) -> dict[str, Any]:
    """Compute live aggregate stats & breakdown for a gov/dir/center/env node in one pass."""
    level = (level or "").strip().lower()
    if level not in LEVEL_META:
        return {"success": False, "message": "مستوى العقدة غير مدعوم."}

    envelopes = list(
        ExamPrintEnvelope.objects.filter(
            exam=exam,
            is_deleted=False,
            status__in=RECEIVED_ENVELOPE_STATUSES,
        )
        .select_related(
            "governorate",
            "directorate",
            "exam_center",
            "exam_center__governorate",
            "exam_center__directorate",
            "organization",
        )
        .order_by("global_sequence", "envelope_number", "id")
    )
    resolved_centers = resolve_envelope_centers([e.id for e in envelopes if not e.exam_center_id])
    center_ids = {rc[0] for rc in resolved_centers.values() if rc and rc[0]}
    center_objs = {
        c.id: c
        for c in ExamCenter.objects.filter(id__in=center_ids).select_related("governorate", "directorate")
    }

    scoped: list[tuple[ExamPrintEnvelope, Any]] = []
    node_name = ""
    node_code = ""
    for env in envelopes:
        rc = resolved_centers.get(env.id)
        ctr = env.exam_center or (center_objs.get(rc[0]) if rc else None)
        g_obj = (ctr.governorate if (ctr and ctr.governorate) else None) or env.governorate or exam.governorate
        d_obj = (ctr.directorate if (ctr and ctr.directorate) else None) or env.directorate or exam.directorate
        g_id = getattr(g_obj, "id", 0) or 0
        d_id = getattr(d_obj, "id", 0) or 0
        c_id = getattr(ctr, "id", 0) or 0

        if level == "gov" and g_id == node_id:
            scoped.append((env, ctr))
            node_name = node_name or getattr(g_obj, "name_ar", "غير محددة")
        elif level == "dir" and d_id == node_id:
            scoped.append((env, ctr))
            node_name = node_name or getattr(d_obj, "name_ar", "غير محددة")
        elif level == "center" and c_id == node_id:
            scoped.append((env, ctr))
            node_name = node_name or getattr(ctr, "name_ar", "مركز غير محدد")
            node_code = node_code or getattr(ctr, "code", "") or ""
        elif level == "env" and env.id == node_id:
            scoped.append((env, ctr))
            node_name = env.envelope_code
            node_code = getattr(ctr, "name_ar", "") or ""

    if not scoped:
        return {
            "success": True,
            "node": {"level": level, "level_label": LEVEL_META[level][0], "icon": LEVEL_META[level][1], "id": node_id, "name": node_name or "غير معروف", "code": node_code},
            "total_expected": 0,
            "total_archived": 0,
            "total_quarantine": 0,
            "completion_pct": 0,
            "items": [],
            "breakdown": [],
        }

    env_ids = [e.id for e, _ in scoped]
    archived_map = dict(
        Submission.objects.filter(envelope_id__in=env_ids, is_deleted=False)
        .values("envelope_id")
        .annotate(c=Count("id"))
        .values_list("envelope_id", "c")
    )
    quarantine_map = dict(
        OMRQuarantineItem.objects.filter(
            expected_envelope_id__in=env_ids,
            status=OMRQuarantineItem.Status.PENDING,
            is_deleted=False,
        )
        .values("expected_envelope_id")
        .annotate(c=Count("id"))
        .values_list("expected_envelope_id", "c")
    )

    total_expected = 0
    total_archived = 0
    total_quarantine = 0
    scanned_envs = 0
    dirs_seen: set[int] = set()
    ctrs_seen: set[int] = set()
    breakdown_map: dict[str, dict[str, Any]] = {}

    for env, ctr in scoped:
        exp = int(env.received_sheets_count) if env.received_sheets_count is not None else int(env.students_count or 0)
        arc = int(archived_map.get(env.id, 0))
        qrn = int(quarantine_map.get(env.id, 0))
        total_expected += exp
        total_archived += arc
        total_quarantine += qrn
        if env.status == "scanned":
            scanned_envs += 1

        d_id = (ctr.directorate_id if ctr else None) or env.directorate_id or 0
        c_id = ctr.id if ctr else 0
        if d_id:
            dirs_seen.add(d_id)
        if c_id:
            ctrs_seen.add(c_id)

        if level == "gov":
            row_key = f"d_{d_id}"
            row_label = (ctr.directorate.name_ar if (ctr and ctr.directorate) else None) or (env.directorate.name_ar if env.directorate else "غير محددة")
            row_sub = "مديرية"
        elif level == "dir":
            row_key = f"c_{c_id}"
            row_label = ctr.name_ar if ctr else "مركز غير محدد"
            row_sub = (ctr.code if ctr else "") or "مركز"
        else:
            row_key = f"e_{env.id}"
            row_label = env.envelope_code
            row_sub = env.organization.name_ar if env.organization else env.get_status_display()

        row = breakdown_map.setdefault(
            row_key,
            {"label": row_label, "subtitle": row_sub, "expected": 0, "archived": 0, "quarantine": 0, "envelopes": 0},
        )
        row["expected"] += exp
        row["archived"] += arc
        row["quarantine"] += qrn
        row["envelopes"] += 1

    pct = round((total_archived / total_expected) * 100) if total_expected > 0 else 0
    items: list[dict[str, Any]] = []
    if level == "gov" and dirs_seen:
        items.append({"key": "directorates", "label_ar": "المديريات", "count": len(dirs_seen), "icon": "mdi-city-variant-outline", "color": "#0288D1"})
    if level in ("gov", "dir") and ctrs_seen:
        items.append({"key": "centers", "label_ar": "المراكز المعتمدة", "count": len(ctrs_seen), "icon": "mdi-office-building-marker-outline", "color": "#7C3AED"})
    if level != "env":
        items.append({"key": "envelopes", "label_ar": "المظاريف المعتمدة", "count": len(scoped), "icon": "mdi-package-variant-closed", "color": "#1976D2"})
        items.append({"key": "scanned_envs", "label_ar": "المظاريف المغلقة", "count": scanned_envs, "icon": "mdi-check-decagram-outline", "color": "#2E7D32"})
    items.append({"key": "expected", "label_ar": "الأوراق المستلمة", "count": total_expected, "icon": "mdi-file-document-multiple-outline", "color": "#0F766E"})
    items.append({"key": "quarantine", "label_ar": "العزل المعلّق", "count": total_quarantine, "icon": "mdi-alert-circle-outline", "color": "#ED6C02" if total_quarantine > 0 else "#64748B"})

    return {
        "success": True,
        "node": {
            "level": level,
            "level_label": LEVEL_META[level][0],
            "icon": LEVEL_META[level][1],
            "id": node_id,
            "name": node_name,
            "code": node_code,
        },
        "total_expected": total_expected,
        "total_archived": total_archived,
        "total_quarantine": total_quarantine,
        "completion_pct": min(pct, 100),
        "items": items,
        "breakdown": list(breakdown_map.values()),
    }
