"""Official Control dispatch & rollback service backed by persisted `GradeDispatchBatch`."""

from __future__ import annotations

import json
from typing import Any

from django.db import transaction
from django.utils import timezone

from bank.models.AuditLog import AuditLog
from exams.models.Exam import Exam
from exams.models.StudentExamRegistration import StudentExamRegistration
from omr.services.gradebook_helpers import (
    approved_envelopes_for_scope,
    compute_tamper_seal,
    is_submission_dispatched,
    parse_int_list,
    resolve_exam_max_score,
)
from omr.services.review_approval_service import gradebook_submission_q
from submissions.models.GradeDispatchBatch import GradeDispatchBatch
from submissions.models.Submission import Submission


def _generate_receipt_code() -> str:
    """Generate sequential DB-backed receipt code `CTL-YYYYMMDD-XXXX`."""
    prefix = f"CTL-{timezone.now().strftime('%Y%m%d')}-"
    last = (
        GradeDispatchBatch._base_manager.select_for_update()
        .filter(receipt_code__startswith=prefix)
        .order_by("-receipt_code")
        .values_list("receipt_code", flat=True)
        .first()
    )
    seq = 1
    if last:
        tail = str(last).rsplit("-", 1)[-1]
        if tail.isdigit():
            seq = int(tail) + 1
    return f"{prefix}{seq:04d}"


def dispatch_approved_grades(exam: Exam, data: dict[str, Any], user: Any = None) -> tuple[int, dict[str, Any]]:
    """Persist an official `GradeDispatchBatch` receipt and lock approved submissions."""
    authed = user if (user and getattr(user, "is_authenticated", False)) else None
    user_label = getattr(authed, "username", "") or "مستخدم الكنترول"
    center_ids = parse_int_list(data.get("center_ids") or data.get("center_id"))
    reg_ids = parse_int_list(data.get("registration_ids") or data.get("selected_ids") or data.get("ids"))

    approved_env_ids, cmap = approved_envelopes_for_scope(exam, center_ids=center_ids)
    if not approved_env_ids:
        return 403, {
            "success": False,
            "code": "NO_APPROVED_CENTERS",
            "message": "لا توجد مراكز معتمدة بالكامل للرصد ضمن النطاق المحدد — اعتمد المظاريف والمركز أولاً من شاشة المراجعة.",
        }

    with transaction.atomic():
        subs_qs = (
            Submission.objects.select_for_update(of=("self",))
            .filter(exam=exam, envelope_id__in=approved_env_ids, is_deleted=False)
            .filter(gradebook_submission_q())
            .select_related("envelope", "registration")
        )
        if reg_ids:
            subs_qs = subs_qs.filter(registration_id__in=reg_ids)

        candidates = list(subs_qs)
        if not candidates:
            return 400, {
                "success": False,
                "code": "NO_READY_SUBMISSIONS",
                "message": "لا توجد أوراق إجابة معتمدة وجاهزة للترحيل ضمن هذا النطاق.",
            }

        pending_subs = [s for s in candidates if not is_submission_dispatched(s)]
        if not pending_subs:
            return 409, {
                "success": False,
                "code": "ALREADY_DISPATCHED",
                "message": "جميع الأوراق في هذا النطاق مرحّلة ومقفلة للكنترول مسبقاً.",
            }

        receipt_code = _generate_receipt_code()
        now = timezone.now()
        now_str = now.strftime("%Y-%m-%d %H:%M:%S")
        max_score = resolve_exam_max_score(exam, pending_subs)
        pass_threshold = max_score * 0.5

        touched_env_ids = {int(s.envelope_id) for s in pending_subs if s.envelope_id}
        touched_center_ids = sorted({cmap.get(eid, (None, "", ""))[0] for eid in touched_env_ids if cmap.get(eid, (None, "", ""))[0] is not None})
        touched_center_names = sorted({cmap.get(eid, (None, "", ""))[2] for eid in touched_env_ids if cmap.get(eid, (None, "", ""))[2]})
        touched_env_codes = sorted({s.envelope.envelope_code for s in pending_subs if s.envelope and s.envelope.envelope_code})

        reg_total_in_scope = StudentExamRegistration.objects.filter(
            examVersion__exam=exam, envelope_id__in=approved_env_ids, is_deleted=False
        ).count()
        present_total_in_scope = len(candidates)
        absent_count = 0 if reg_ids else max(0, reg_total_in_scope - present_total_in_scope)
        scores = [float(s.total_score or 0.0) for s in pending_subs]
        avg_score = round(sum(scores) / len(scores), 2) if scores else 0.0
        pass_rate = round((sum(1 for v in scores if v >= pass_threshold) / len(scores)) * 100.0, 1) if scores else 0.0

        seals: list[str] = []
        for s in pending_subs:
            seal = compute_tamper_seal(s.id, s.total_score, s.mcq_score, now_str)
            seals.append(f"{s.id}:{seal}")

        batch_checksum = GradeDispatchBatch.compute_checksum(receipt_code, seals)
        meta = {
            "center_ids": touched_center_ids,
            "center_names": touched_center_names,
            "envelope_ids": sorted(touched_env_ids),
            "envelope_codes": touched_env_codes,
            "max_score": max_score,
            "avg_score": avg_score,
            "pass_rate": pass_rate,
        }
        batch = GradeDispatchBatch.objects.create(
            receipt_code=receipt_code,
            exam=exam,
            target_system=GradeDispatchBatch.TargetSystem.CONTROL,
            status=GradeDispatchBatch.Status.DISPATCHED,
            students_count=len(pending_subs),
            present_count=len(pending_subs),
            absent_count=absent_count,
            batch_checksum=batch_checksum,
            dispatched_by=authed,
            dispatched_at=now,
            notes=json.dumps(meta, ensure_ascii=False),
        )

        from omr.services.admin_status_service import ADMIN_STATUS_ABSENT, get_submission_admin_status

        reg_ids_present: list[int] = []
        reg_ids_absent: list[int] = []
        for s in pending_subs:
            lr = dict(s.layout_result or {})
            seal = compute_tamper_seal(s.id, s.total_score, s.mcq_score, now_str)
            lr["dispatched_to_control"] = True
            lr["dispatched_at"] = now_str
            lr["dispatched_by"] = user_label
            lr["control_receipt_code"] = receipt_code
            lr["control_batch_id"] = batch.id
            lr["tamper_seal"] = seal
            s.layout_result = lr
            s.save(update_fields=["layout_result"])
            if s.registration_id:
                if get_submission_admin_status(s) == ADMIN_STATUS_ABSENT:
                    reg_ids_absent.append(s.registration_id)
                else:
                    reg_ids_present.append(s.registration_id)

        if reg_ids_present:
            StudentExamRegistration.objects.filter(id__in=reg_ids_present).update(isPresent=True)
        if reg_ids_absent:
            StudentExamRegistration.objects.filter(id__in=reg_ids_absent).update(isPresent=False)

        AuditLog.objects.create(
            user=authed,
            action=AuditLog.ActionChoices.UPDATE,
            resource_type="GradeDispatchBatch",
            resource_id=str(batch.id),
            description=(
                f"ترحيل رسمي لـ ({len(pending_subs)}) ورقة في اختبار '{exam.title}' "
                f"المراكز: {', '.join(touched_center_names) or '—'} — إيصال: {receipt_code}."
            ),
        )

    return 200, {
        "success": True,
        "message": f"تم ترحيل ({len(pending_subs)}) درجة بنجاح إلى الكنترول المركزي (إيصال: {receipt_code}).",
        "batch_id": batch.id,
        "control_receipt_code": receipt_code,
        "batch_checksum": batch_checksum,
        "dispatched_count": len(pending_subs),
        "absent_count": absent_count,
        "dispatched_at": now_str,
    }


def rollback_dispatch_batch(exam: Exam, data: dict[str, Any], user: Any = None) -> tuple[int, dict[str, Any]]:
    """Roll back a specific `GradeDispatchBatch` (or one center) with mandatory documented reason."""
    reason = str(data.get("reason") or "").strip()
    if len(reason) < 5:
        return 400, {
            "success": False,
            "code": "ROLLBACK_REASON_REQUIRED",
            "message": "يجب إدخال مبرّر واضح لإلغاء الترحيل (5 أحرف على الأقل) لأغراض التدقيق.",
        }

    authed = user if (user and getattr(user, "is_authenticated", False)) else None
    batch_id = data.get("batch_id")
    center_id = data.get("center_id")
    confirm_all = bool(data.get("confirm_all"))

    if not batch_id and not center_id and not confirm_all:
        return 400, {
            "success": False,
            "code": "ROLLBACK_SCOPE_REQUIRED",
            "message": "يجب تحديد رقم إيصال الترحيل أو المركز المطلوب إلغاء ترحيله.",
        }

    with transaction.atomic():
        b_qs = GradeDispatchBatch.objects.select_for_update().filter(
            exam=exam, status=GradeDispatchBatch.Status.DISPATCHED, is_deleted=False
        )
        if batch_id and str(batch_id).isdigit():
            b_qs = b_qs.filter(pk=int(batch_id))
        batches = list(b_qs)
        target_receipt_codes: set[str] = set()
        if center_id and str(center_id).isdigit() and not batch_id:
            cid_int = int(center_id)
            filtered = []
            for b in batches:
                try:
                    cids = json.loads(b.notes or "{}").get("center_ids") or []
                except (ValueError, TypeError):
                    cids = []
                if cid_int in cids:
                    filtered.append(b)
            batches = filtered
        target_receipt_codes = {b.receipt_code for b in batches}

        subs_qs = Submission.objects.select_for_update().filter(exam=exam, is_deleted=False)
        if center_id and str(center_id).isdigit():
            env_ids, _ = approved_envelopes_for_scope(exam, center_ids=[int(center_id)])
            if env_ids:
                subs_qs = subs_qs.filter(envelope_id__in=env_ids)

        unlocked_count = 0
        for s in subs_qs:
            if not is_submission_dispatched(s):
                continue
            lr = dict(s.layout_result or {})
            rc = str(lr.get("control_receipt_code") or "")
            if target_receipt_codes and rc and rc not in target_receipt_codes and not confirm_all:
                continue
            lr["dispatched_to_control"] = False
            lr["dispatched_at"] = None
            lr["dispatched_by"] = None
            lr["last_rolled_back_receipt"] = rc
            lr["rollback_reason"] = reason
            s.layout_result = lr
            s.save(update_fields=["layout_result"])
            unlocked_count += 1

        now = timezone.now()
        rolled_receipts: list[str] = []
        for b in batches:
            b.status = GradeDispatchBatch.Status.ROLLED_BACK
            b.rolled_back_by = authed
            b.rolled_back_at = now
            b.rollback_reason = reason
            b.save(update_fields=["status", "rolled_back_by", "rolled_back_at", "rollback_reason"])
            rolled_receipts.append(b.receipt_code)

        if unlocked_count == 0 and not rolled_receipts:
            return 404, {
                "success": False,
                "code": "NOTHING_TO_ROLLBACK",
                "message": "لا توجد سجلات أو إيصالات مرحّلة مطابقة للنطاق المحدد.",
            }

        AuditLog.objects.create(
            user=authed,
            action=AuditLog.ActionChoices.UPDATE,
            resource_type="GradeDispatchBatch",
            resource_id=str(batches[0].id if batches else exam.id),
            description=(
                f"إلغاء ترحيل ({unlocked_count}) سجل في اختبار '{exam.title}' — "
                f"إيصالات: {', '.join(rolled_receipts) or '—'} — السبب: {reason}"
            ),
        )

    return 200, {
        "success": True,
        "message": f"تم إلغاء ترحيل ({unlocked_count}) سجل وتوثيق السبب بنجاح.",
        "count": unlocked_count,
        "rolled_back_receipts": rolled_receipts,
    }
