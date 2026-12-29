"""Tree browser, ZIP exporter, and quarantine resolution for OMR scan archive."""

from __future__ import annotations

import io
import os
import shutil
import zipfile
from pathlib import Path
from typing import Any

from django.conf import settings
from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone

from exams.models.Exam import Exam
from exams.models.ExamPrintEnvelope import ExamPrintEnvelope
from exams.models.StudentExamRegistration import StudentExamRegistration
from omr.models.OMRQuarantineItem import OMRQuarantineItem
from omr.services.archive_path_service import (
    get_archive_root,
    resolve_envelope_archive_dir,
    resolve_sheet_archive_dir,
    to_relative_archive_path,
)
from omr.services.envelope_lookup_service import env_ids_for_center, parse_center_id, resolve_envelope_centers
from omr.services.envelope_receipt_service import RECEIVED_ENVELOPE_STATUSES
from omr.services.scan_archive_service import sync_envelope_scan_status
from academic.models.schools.ExamCenter import ExamCenter
from submissions.models.Submission import Submission


def resolve_stored_file_path(rel_path: str) -> Path | None:
    """Safely resolve a stored relative archive/media path preventing traversal."""
    if not rel_path:
        return None
    candidate_roots = [
        Path(getattr(settings, "MEDIA_ROOT", ".") or ".").resolve(),
        get_archive_root().resolve(),
    ]
    for root in candidate_roots:
        resolved = (root / rel_path).resolve()
        try:
            resolved.relative_to(root)
        except ValueError:
            continue
        if resolved.is_file():
            return resolved
    return None


def build_archive_tree(exam: Exam, center_id: Any = None) -> dict[str, Any]:
    """Return nested Governorate -> Directorate -> ExamCenter -> Envelope tree (ONLY approved/received envelopes)."""
    env_qs = (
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
    cid = parse_center_id(center_id)
    if cid is not None:
        reg_ids = env_ids_for_center(cid, exam_ids=[exam.id])
        env_qs = env_qs.filter(Q(exam_center_id=cid) | Q(exam_center_id__isnull=True, id__in=reg_ids))

    envelopes = list(env_qs)
    env_ids = [e.id for e in envelopes]
    resolved_centers = resolve_envelope_centers([e.id for e in envelopes if not e.exam_center_id])
    resolved_center_ids = {rc[0] for rc in resolved_centers.values() if rc and rc[0]}
    center_objs = {
        c.id: c
        for c in ExamCenter.objects.filter(id__in=resolved_center_ids).select_related("governorate", "directorate")
    }

    archived_counts = dict(
        Submission.objects.filter(envelope_id__in=env_ids, is_deleted=False)
        .values("envelope_id")
        .annotate(c=Count("id"))
        .values_list("envelope_id", "c")
    )
    quarantine_counts = dict(
        OMRQuarantineItem.objects.filter(
            expected_envelope_id__in=env_ids,
            status=OMRQuarantineItem.Status.PENDING,
            is_deleted=False,
        )
        .values("expected_envelope_id")
        .annotate(c=Count("id"))
        .values_list("expected_envelope_id", "c")
    )

    total_quarantine_pending = OMRQuarantineItem.objects.filter(
        exam=exam,
        status=OMRQuarantineItem.Status.PENDING,
        is_deleted=False,
    ).count()

    tree: dict[str, dict[str, Any]] = {}
    total_archived = 0
    total_expected = 0
    dir_keys_seen: set[tuple[int, str]] = set()
    ctr_keys_seen: set[int] = set()
    for env in envelopes:
        rc = resolved_centers.get(env.id)
        center_obj = env.exam_center or (center_objs.get(rc[0]) if rc else None)
        ctr_id = getattr(center_obj, "id", None) or 0
        ctr_name = getattr(center_obj, "name_ar", None) or "مركز غير محدد"
        ctr_code = getattr(center_obj, "code", None) or ""
        gov_obj = (center_obj.governorate if (center_obj and center_obj.governorate) else None) or env.governorate or exam.governorate
        dir_obj = (center_obj.directorate if (center_obj and center_obj.directorate) else None) or env.directorate or exam.directorate
        gov_id = getattr(gov_obj, "id", None) or 0
        gov_name = getattr(gov_obj, "name_ar", None) or "غير محددة"
        dir_id = getattr(dir_obj, "id", None) or 0
        dir_name = getattr(dir_obj, "name_ar", None) or "غير محددة"

        dir_keys_seen.add((gov_id, dir_name))
        ctr_keys_seen.add(ctr_id)

        arch_cnt = int(archived_counts.get(env.id, 0))
        q_cnt = int(quarantine_counts.get(env.id, 0))
        expected = int(env.received_sheets_count) if env.received_sheets_count is not None else int(env.students_count or 0)
        total_archived += arch_cnt
        total_expected += expected

        g_node = tree.setdefault(
            gov_name,
            {"id": gov_id, "name": gov_name, "archived_count": 0, "expected_count": 0, "quarantine_pending": 0, "envelope_count": 0, "directorates": {}},
        )
        g_node["archived_count"] += arch_cnt
        g_node["expected_count"] += expected
        g_node["quarantine_pending"] += q_cnt
        g_node["envelope_count"] += 1

        d_node = g_node["directorates"].setdefault(
            dir_name,
            {"id": dir_id, "name": dir_name, "archived_count": 0, "expected_count": 0, "quarantine_pending": 0, "envelope_count": 0, "centers": {}},
        )
        d_node["archived_count"] += arch_cnt
        d_node["expected_count"] += expected
        d_node["quarantine_pending"] += q_cnt
        d_node["envelope_count"] += 1

        c_node = d_node["centers"].setdefault(
            str(ctr_id),
            {"id": ctr_id, "name": ctr_name, "code": ctr_code, "archived_count": 0, "expected_count": 0, "quarantine_pending": 0, "envelopes": []},
        )
        c_node["archived_count"] += arch_cnt
        c_node["expected_count"] += expected
        c_node["quarantine_pending"] += q_cnt
        c_node["envelopes"].append(
            {
                "id": env.id, "envelope_code": env.envelope_code,
                "envelope_number": env.envelope_number,
                "total_envelopes_in_center": env.total_envelopes_in_center,
                "seat_from": env.seat_from, "seat_to": env.seat_to,
                "school_name": env.organization.name_ar if env.organization else "",
                "status": env.status, "status_label": env.get_status_display(),
                "expected_sheets": expected, "students_count": int(env.students_count or 0),
                "received_sheets_count": env.received_sheets_count,
                "archived_count": arch_cnt, "quarantine_pending": q_cnt,
                "archive_dir": to_relative_archive_path(
                    resolve_envelope_archive_dir(exam, envelope=env, center_obj=center_obj)
                ),
            }
        )

    gov_list = []
    for g in tree.values():
        dirs = []
        for d in g["directorates"].values():
            dirs.append(
                {
                    "id": d["id"],
                    "name": d["name"],
                    "archived_count": d["archived_count"],
                    "expected_count": d["expected_count"],
                    "quarantine_pending": d["quarantine_pending"],
                    "envelope_count": d["envelope_count"],
                    "centers": list(d["centers"].values()),
                }
            )
        gov_list.append(
            {
                "id": g["id"],
                "name": g["name"],
                "archived_count": g["archived_count"],
                "expected_count": g["expected_count"],
                "quarantine_pending": g["quarantine_pending"],
                "envelope_count": g["envelope_count"],
                "directorates": dirs,
            }
        )

    return {
        "success": True,
        "exam_id": exam.id,
        "exam_title": exam.title,
        "summary": {
            "total_governorates": len(gov_list),
            "total_directorates": len(dir_keys_seen),
            "total_centers": len(ctr_keys_seen),
            "total_envelopes": len(envelopes),
            "total_expected_sheets": total_expected,
            "total_archived_sheets": total_archived,
            "total_quarantine_pending": total_quarantine_pending,
        },
        "governorates": gov_list,
    }


def list_envelope_archived_files(envelope: ExamPrintEnvelope) -> dict[str, Any]:
    rows = (
        Submission.objects.filter(envelope=envelope, is_deleted=False)
        .select_related("registration", "exam_version", "batch")
        .order_by("registration__seatNumber", "id")
    )
    items = [
        {
            "id": s.id,
            "seat_number": getattr(s.registration, "seatNumber", "") if s.registration else "",
            "model_code": getattr(s.exam_version, "versionCode", "") if s.exam_version else "",
            "archive_path": s.archive_path,
            "source_filename": s.source_filename,
            "source_page_number": s.source_page_number,
            "sha256": s.file_sha256,
            "status": s.status,
            "batch_id": s.batch_id,
            "created_at": s.created_at.isoformat() if s.created_at else None,
        }
        for s in rows
    ]
    return {
        "success": True,
        "envelope_id": envelope.id,
        "envelope_code": envelope.envelope_code,
        "count": len(items),
        "results": items,
    }


def build_archive_zip_bytes(
    exam: Exam,
    *,
    envelope: ExamPrintEnvelope | None = None,
    center_id: Any = None,
) -> tuple[str, bytes]:
    """Package archived sheets (+ manifest.json) preserving exact folder hierarchy."""
    env_qs = ExamPrintEnvelope.objects.filter(exam=exam, is_deleted=False)
    if envelope is not None:
        env_qs = env_qs.filter(id=envelope.id)
        zip_name = f"archive_{envelope.envelope_code}.zip"
    else:
        cid = parse_center_id(center_id)
        if cid is not None:
            reg_ids = env_ids_for_center(cid, exam_ids=[exam.id])
            env_qs = env_qs.filter(Q(exam_center_id=cid) | Q(exam_center_id__isnull=True, id__in=reg_ids))
            zip_name = f"archive_exam_{exam.id}_center_{cid}.zip"
        else:
            zip_name = f"archive_exam_{exam.id}.zip"

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for env in env_qs:
            env_dir = resolve_envelope_archive_dir(exam, envelope=env)
            manifest = env_dir / "manifest.json"
            if manifest.is_file():
                zf.write(manifest, arcname=f"{env.envelope_code}/manifest.json")
            for sub in Submission.objects.filter(envelope=env, is_deleted=False):
                disk_path = resolve_stored_file_path(sub.archive_path or str(sub.original_image or ""))
                if disk_path is not None:
                    zf.write(disk_path, arcname=f"{env.envelope_code}/raw/{disk_path.name}")
    return zip_name, buf.getvalue()


ASSIGN_BLOCK_REASONS = {
    OMRQuarantineItem.Reason.WRONG_EXAM: "الباركود مقروء ويخص اختباراً/مادة أخرى — ممنوع ربطها يدوياً بهذا الاختبار، يُسمح بالاستبعاد الموثّق فقط.",
    OMRQuarantineItem.Reason.WRONG_ENVELOPE: "الباركود مقروء ويخص مظروفاً/مركزاً آخر — ممنوع ربطها يدوياً هنا، يُسمح بالاستبعاد الموثّق فقط وتوجيهها لمظروفها الصحيح.",
    OMRQuarantineItem.Reason.DUPLICATE_FILE: "ملف صورة مكرر (SHA-256) لورقة سبق أرشفتها أو عزلها — يُسمح بالاستبعاد الموثّق فقط.",
    OMRQuarantineItem.Reason.DUPLICATE_SEAT: "رقم الجلوس لديه ورقة مؤرشفة مسبقاً — ممنوع الربط المكرر، يُسمح بالاستبعاد الموثّق فقط.",
    OMRQuarantineItem.Reason.BLANK_PAGE: "صفحة بيضاء فارغة — يُسمح بالاستبعاد الموثّق فقط.",
    OMRQuarantineItem.Reason.CORRUPT_FILE: "ملف تالف غير قابل للقراءة — يُسمح بالاستبعاد الموثّق فقط.",
}


def quarantine_assign_policy(reason: str) -> tuple[bool, str]:
    block_msg = ASSIGN_BLOCK_REASONS.get(reason, "")
    return (not block_msg, block_msg)


def resolve_quarantine_item(
    item: OMRQuarantineItem, action: str, *, seat_number: str = "", notes: str = "", user=None
) -> tuple[int, dict[str, Any]]:
    """Resolve a quarantined sheet by assigning (if allowed & inside same envelope) or discarding."""
    if item.status != OMRQuarantineItem.Status.PENDING:
        return 409, {"success": False, "code": "ALREADY_RESOLVED", "message": "تمت معالجة هذه الورقة مسبقاً."}

    authed = user if (user and getattr(user, "is_authenticated", False)) else None
    now = timezone.now()
    clean_notes = (notes or "").strip()

    if action == "discard":
        if not clean_notes:
            return 400, {"success": False, "code": "REASON_REQUIRED", "message": "يجب كتابة سبب الاستبعاد لتوثيقه في سجل التدقيق."}
        item.status = OMRQuarantineItem.Status.DISCARDED
        item.resolution_notes = clean_notes
        item.resolved_by = authed
        item.resolved_at = now
        item.save(update_fields=["status", "resolution_notes", "resolved_by", "resolved_at"])
        if item.expected_envelope:
            sync_envelope_scan_status(item.expected_envelope)
        return 200, {"success": True, "message": "تم استبعاد الورقة مع توثيق السبب.", "status": item.status}

    if action != "assign":
        return 400, {"success": False, "code": "INVALID_ACTION", "message": "إجراء غير مدعوم (المتاح: assign أو discard)."}

    can_assign, block_msg = quarantine_assign_policy(item.reason)
    if not can_assign:
        return 403, {"success": False, "code": "ASSIGN_FORBIDDEN", "message": block_msg}

    seat = (seat_number or "").strip()
    if not seat:
        return 400, {"success": False, "code": "SEAT_REQUIRED", "message": "أدخل رقم الجلوس لربط الورقة بالطالب الصحيح."}

    reg = (
        StudentExamRegistration.objects.filter(examVersion__exam=item.exam, seatNumber=seat, is_deleted=False)
        .select_related("examVersion", "envelope", "exam_center", "student_profile__exam_center")
        .first()
    )
    if not reg:
        return 404, {"success": False, "code": "UNKNOWN_SEAT", "message": f"رقم الجلوس ({seat}) غير مسجّل في هذا الاختبار."}
    if item.expected_envelope_id and reg.envelope_id != item.expected_envelope_id:
        expected_code = item.expected_envelope.envelope_code if item.expected_envelope else str(item.expected_envelope_id)
        actual_code = reg.envelope.envelope_code if reg.envelope else "مظروف غير محدد"
        return 403, {
            "success": False,
            "code": "SEAT_NOT_IN_ENVELOPE",
            "message": f"ممنوع الربط: رقم الجلوس ({seat}) لا ينتمي للمظروف ({expected_code}) الذي رُفعت معه الورقة — الطالب مسجّل ضمن ({actual_code}).",
        }
    if Submission.objects.filter(registration=reg, is_deleted=False).exists():
        return 409, {"success": False, "code": "DUPLICATE_SEAT", "message": f"الطالب رقم الجلوس ({seat}) لديه ورقة مؤرشفة/مصححة مسبقاً."}

    src_path = resolve_stored_file_path(item.stored_path)
    if src_path is None:
        return 404, {"success": False, "code": "FILE_MISSING", "message": "ملف الصورة المعزول غير موجود على القرص."}

    env_obj = reg.envelope or item.expected_envelope
    target_dir = resolve_sheet_archive_dir(item.exam, envelope=env_obj, registration=reg, kind="raw")
    dest_path = target_dir / f"seat_{reg.seatNumber}_{(item.file_sha256 or 'manual')[:8]}{src_path.suffix.lower() or '.jpg'}"
    tmp_dest = target_dir / f".{dest_path.stem}.{os.getpid()}.tmp"
    shutil.copy2(str(src_path), str(tmp_dest))
    os.replace(tmp_dest, dest_path)
    rel_dest = to_relative_archive_path(dest_path)

    with transaction.atomic():
        sub = Submission.objects.create(
            batch=item.batch,
            exam=item.exam,
            exam_version=reg.examVersion,
            registration=reg,
            envelope=env_obj,
            original_image=rel_dest,
            archive_path=rel_dest,
            source_filename=item.source_filename,
            source_page_number=item.source_page_number,
            file_sha256=item.file_sha256,
            status=Submission.Status.ARCHIVED,
            current_engine="quarantine_manual_assign",
            layout_result={"seat_number": reg.seatNumber, "resolved_from_quarantine": item.id},
        )
        item.status = OMRQuarantineItem.Status.RESOLVED
        item.resolved_registration = reg
        item.resolution_notes = clean_notes or f"ربط يدوي برقم الجلوس {reg.seatNumber}"
        item.resolved_by = authed
        item.resolved_at = now
        item.save(update_fields=["status", "resolved_registration", "resolution_notes", "resolved_by", "resolved_at"])

    if env_obj is not None:
        sync_envelope_scan_status(env_obj)
    return 200, {
        "success": True,
        "message": f"تم ربط الورقة بالطالب (جلوس {reg.seatNumber}) ونقلها للأرشيف الرسمي بنجاح.",
        "submission_id": sub.id,
        "archive_path": rel_dest,
        "status": item.status,
    }
