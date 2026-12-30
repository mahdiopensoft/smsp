"""Archive-backed OMR grading executor (parallel GPU micro-batched pipeline on closed envelopes)."""

from __future__ import annotations

import json
import logging
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

from exams.models.Exam import Exam
from exams.models.ExamPrintEnvelope import ExamPrintEnvelope
from omr.services.archive_grading_queries import GRADING_ALLOWED_STATUSES
from omr.services.batch.progress import BatchProgressTracker
from submissions.models.Submission import Submission
from submissions.models.SubmissionBatch import SubmissionBatch

logger = logging.getLogger("omr.archive_grading")

CPU_CORES = os.cpu_count() or 2
DEFAULT_CPU_WORKERS = max(4, min(8, CPU_CORES // 2))
DEFAULT_DB_WORKERS = 2
_BACKEND_DIR = str(Path(__file__).resolve().parents[2])


def grade_archived_envelopes(
    *,
    exam: Exam,
    envelope_ids: list[int],
    user=None,
    progress_token: str | None = None,
    force_regrade: bool = False,
    dpi: int = 220,
    engine_mode: str = "dual",
) -> tuple[int, dict[str, Any]]:
    """Grade archived sheets inside closed (`scanned`) envelopes via parallel GPU batching."""
    clean_ids = sorted({int(x) for x in (envelope_ids or []) if str(x).isdigit()})
    if not clean_ids:
        return 400, {"success": False, "code": "NO_ENVELOPES", "message": "حدد مظروفاً واحداً على الأقل للتصحيح."}

    envelopes = list(
        ExamPrintEnvelope.objects.filter(exam=exam, id__in=clean_ids, is_deleted=False)
        .select_related("exam_center")
        .order_by("id")
    )
    if len(envelopes) != len(clean_ids):
        return 404, {"success": False, "code": "ENVELOPE_NOT_FOUND", "message": "بعض المظاريف المحددة غير موجودة أو لا تخص هذا الاختبار."}

    not_closed = [e.envelope_code for e in envelopes if e.status not in GRADING_ALLOWED_STATUSES]
    if not_closed:
        return 403, {
            "success": False,
            "code": "ENVELOPE_NOT_SCANNED",
            "message": f"ممنوع التصحيح: المظاريف التالية لم يُغلق سحبها بعد من مركز الأرشفة: {', '.join(not_closed)}",
        }

    from omr.config import load_global_scoring_policy

    if str(load_global_scoring_policy().get("scan_to_grading_scope") or "BY_ENVELOPE").upper() == "FULL_CENTER":
        center_ids = {e.exam_center_id for e in envelopes if e.exam_center_id}
        if center_ids:
            incomplete = list(
                ExamPrintEnvelope.objects.filter(exam=exam, exam_center_id__in=center_ids, is_deleted=False)
                .exclude(status__in=GRADING_ALLOWED_STATUSES)
                .values_list("envelope_code", flat=True)
            )
            if incomplete:
                return 403, {
                    "success": False,
                    "code": "CENTER_SCAN_INCOMPLETE",
                    "message": (
                        "السياسة المفعّلة تشترط اكتمال واعتماد مسح المركز كاملاً قبل بدء التصحيح. "
                        f"المظاريف المتبقية: {', '.join(incomplete[:6])}"
                    ),
                }

    locked_approved = [e.envelope_code for e in envelopes if e.status in (ExamPrintEnvelope.Status.GRADING_APPROVED, ExamPrintEnvelope.Status.REVIEW_APPROVED)]
    if locked_approved:
        return 403, {
            "success": False,
            "code": "ENVELOPE_LOCKED_APPROVED",
            "message": f"ممنوع إعادة التصحيح: تم اعتماد تصحيح المظاريف التالية وإحالتها للتدقيق: {', '.join(locked_approved)}",
        }

    already_graded = [e.envelope_code for e in envelopes if e.status == ExamPrintEnvelope.Status.GRADED]
    if already_graded and not force_regrade:
        return 409, {
            "success": False,
            "code": "ALREADY_GRADED",
            "message": f"المظاريف التالية تم تصحيحها مسبقاً: {', '.join(already_graded)}. فعّل خيار إعادة التصحيح الصريح إذا لزم.",
        }

    target_statuses = [Submission.Status.ARCHIVED, Submission.Status.FAILED]
    if force_regrade:
        target_statuses.extend([Submission.Status.COMPLETED, Submission.Status.NEEDS_REVIEW])

    submissions = list(
        Submission.objects.filter(exam=exam, envelope_id__in=clean_ids, status__in=target_statuses, is_deleted=False)
        .select_related("envelope", "exam_version", "registration")
        .order_by("envelope_id", "id")
    )
    if not submissions:
        return 400, {"success": False, "code": "NO_ARCHIVED_SHEETS", "message": "لا توجد أوراق مؤرشفة بانتظار التصحيح داخل المظاريف المحددة."}

    authed = user if (user and getattr(user, "is_authenticated", False)) else None
    batch = SubmissionBatch.objects.create(
        name=f"تصحيح متوازي من الأرشيف — {exam.title} ({len(envelopes)} مظروف)",
        exam=exam,
        envelope=envelopes[0] if len(envelopes) == 1 else None,
        uploaded_by=authed,
        total_papers=len(submissions),
        intake_mode=SubmissionBatch.IntakeMode.BY_ENVELOPE,
        stage=SubmissionBatch.Stage.QUEUED_FOR_GRADING,
        status=SubmissionBatch.Status.PROCESSING,
    )

    env_totals: dict[int, int] = {}
    for sub in submissions:
        env_totals[sub.envelope_id] = env_totals.get(sub.envelope_id, 0) + 1
    env_progress = [
        {"envelope_id": e.id, "envelope_code": e.envelope_code, "done": 0, "total": env_totals.get(e.id, 0), "status": "pending"}
        for e in envelopes
    ]

    tracker = BatchProgressTracker(progress_token, user_id=getattr(authed, "id", None))
    tracker.extraction_finished(source_total_pages=len(submissions), rejected_files=0, batch_id=batch.id)
    tracker.set_extra(
        total_envelopes=len(envelopes),
        current_envelope_index=0,
        current_envelope_code="",
        current_seat="",
        envelopes_progress=[dict(x) for x in env_progress],
    )

    for env in envelopes:
        env.status = ExamPrintEnvelope.Status.GRADING
        env.save(update_fields=["status"])

    try:
        with tempfile.TemporaryDirectory() as tmpdir:
            from omr.providers.master_yolo_verifier import resolve_ai_device

            active_dev = resolve_ai_device()
            eff_workers = DEFAULT_CPU_WORKERS if engine_mode in ("cnn_only", "cascade") else max(2, min(4, DEFAULT_CPU_WORKERS // 2))
            spec_path = Path(tmpdir) / "spec.json"
            out_path = Path(tmpdir) / "out.json"
            spec = {
                "exam_id": exam.id,
                "batch_id": batch.id,
                "submission_ids": [s.id for s in submissions],
                "envelope_ids": [e.id for e in envelopes],
                "progress_token": progress_token,
                "user_id": getattr(authed, "id", None),
                "dpi": dpi,
                "engine_mode": engine_mode,
                "cpu_workers": eff_workers,
            }
            spec_path.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
            env_vars = dict(os.environ)
            env_vars["OMR_AI_DEVICE"] = active_dev
            if active_dev == "cpu":
                env_vars["CUDA_VISIBLE_DEVICES"] = ""
            env_vars["PYTHONPATH"] = _BACKEND_DIR + (os.pathsep + env_vars["PYTHONPATH"] if env_vars.get("PYTHONPATH") else "")
            worker_script = str(Path(__file__).resolve().with_name("archive_mp_worker.py"))
            proc = subprocess.run(
                [sys.executable, worker_script, str(spec_path), str(out_path)],
                cwd=_BACKEND_DIR,
                env=env_vars,
                capture_output=True,
                text=True,
                timeout=3600,
                check=False,
            )
            if not out_path.is_file():
                raise RuntimeError((proc.stderr or proc.stdout or "فشل تشغيل عامل المعالجة المتوازية.")[-500:])
            parsed = json.loads(out_path.read_text(encoding="utf-8"))
            if not parsed.get("ok"):
                raise RuntimeError(parsed.get("error") or "فشل عامل المعالجة المتوازية.")
            outcome = parsed["result"]
    except Exception as exc:
        logger.exception("Parallel archive grading crashed for batch %s", batch.id)
        batch.status = SubmissionBatch.Status.FAILED
        batch.notes = str(exc)[:500]
        batch.save(update_fields=["status", "notes"])
        tracker.finish(status=SubmissionBatch.Status.FAILED, batch_id=batch.id, message=str(exc))
        return 500, {"success": False, "batch_id": batch.id, "batch_status": batch.status, "message": str(exc)}

    completed_cnt = outcome["completed"]
    review_cnt = outcome["needs_review"]
    failed_cnt = outcome["failed"]
    metrics = outcome["metrics"]

    for env in envelopes:
        rem = Submission.objects.filter(
            envelope=env, is_deleted=False, status__in=[Submission.Status.ARCHIVED, Submission.Status.FAILED]
        ).count()
        env.status = ExamPrintEnvelope.Status.GRADED if rem == 0 else ExamPrintEnvelope.Status.GRADING
        env.save(update_fields=["status"])

    batch.processed_papers = completed_cnt + review_cnt
    batch.failed_papers = failed_cnt
    if failed_cnt == 0:
        batch.status = SubmissionBatch.Status.COMPLETED
        batch.stage = SubmissionBatch.Stage.GRADED
    elif (completed_cnt + review_cnt) > 0:
        batch.status = SubmissionBatch.Status.PARTIALLY_COMPLETED
    else:
        batch.status = SubmissionBatch.Status.FAILED
    batch.notes = (
        f"mode={metrics['engine_mode']} wall={metrics['wall_seconds']}s speed={metrics['sheets_per_sec']}/s "
        f"gpu_batches={metrics['gpu_batches_executed']} crops={metrics['total_crops_batched']} esc={metrics['escalated_crops']}"
    )
    batch.save(update_fields=["processed_papers", "failed_papers", "status", "stage", "notes"])

    msg = (
        f"تم تصحيح {completed_cnt + review_cnt} ورقة ({completed_cnt} مكتمل، {review_cnt} يحتاج مراجعة، {failed_cnt} فشل) "
        f"في {metrics['wall_seconds']} ثانية ({metrics['sheets_per_sec']} ورقة/ث)."
    )
    tracker.finish(status=batch.status, batch_id=batch.id, message=msg)
    http_code = 200 if failed_cnt == 0 else (207 if (completed_cnt + review_cnt) > 0 else 500)
    return http_code, {
        "success": failed_cnt == 0,
        "batch_id": batch.id,
        "batch_status": batch.status,
        "message": msg,
        "summary": {"total": len(submissions), "completed": completed_cnt, "needs_review": review_cnt, "failed": failed_cnt},
        "metrics": metrics,
        "errors": outcome["errors"],
    }
