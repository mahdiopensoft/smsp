"""
batch_repository.py — Persistence & atomic lifecycle transitions for SubmissionBatch.
"""

from __future__ import annotations

import logging
from typing import Any, Optional

logger = logging.getLogger("omr.batch.persistence")


class BatchRepository:
    """Encapsulates all SubmissionBatch DB writes and AuditLog recording."""

    @staticmethod
    def create_pending_batch(
        *,
        name: str,
        exam_obj: Any,
        uploaded_by: Any = None,
    ) -> Any:
        from submissions.models.SubmissionBatch import SubmissionBatch

        user = uploaded_by if (uploaded_by and getattr(uploaded_by, "is_authenticated", False)) else None
        return SubmissionBatch.objects.create(
            name=name,
            exam=exam_obj,
            uploaded_by=user,
            status=SubmissionBatch.Status.PENDING,
            total_papers=0,
            processed_papers=0,
            failed_papers=0,
        )

    @staticmethod
    def mark_processing(batch_record: Any, *, total_papers: int) -> None:
        from submissions.models.SubmissionBatch import SubmissionBatch

        batch_record.status = SubmissionBatch.Status.PROCESSING
        batch_record.total_papers = max(0, int(total_papers))
        batch_record.save(update_fields=["status", "total_papers"])

    @staticmethod
    def finalize_batch(
        batch_record: Any,
        *,
        status: str,
        total_papers: int,
        processed_papers: int,
        failed_papers: int,
        notes: str = "",
    ) -> None:
        batch_record.status = status
        batch_record.total_papers = max(0, int(total_papers))
        batch_record.processed_papers = max(0, int(processed_papers))
        batch_record.failed_papers = max(0, int(failed_papers))
        if notes:
            batch_record.notes = notes[:4000]
            batch_record.save(
                update_fields=["status", "total_papers", "processed_papers", "failed_papers", "notes"]
            )
        else:
            batch_record.save(
                update_fields=["status", "total_papers", "processed_papers", "failed_papers"]
            )

    @staticmethod
    def record_audit_log(
        *,
        batch_record: Any,
        request_user: Any,
        effective_total: int,
        success_count: int,
        needs_review_count: int,
        locked_count: int,
        failed_count: int,
        rejected_count: int = 0,
    ) -> None:
        try:
            from audit.models.AuditLog import AuditLog

            user = request_user if (request_user and getattr(request_user, "is_authenticated", False)) else None
            AuditLog.objects.create(
                user=user,
                action=AuditLog.ActionChoices.CREATE,
                resource_type="SubmissionBatch",
                resource_id=str(batch_record.id),
                description=(
                    f"مسح ومعالجة جماعية موحّدة لدفعة OMR: {effective_total} ورقة "
                    f"(نجاح: {success_count}، تدقيق بشري: {needs_review_count}، "
                    f"مقفل: {locked_count}، فشل تقني: {failed_count}، مرفوضة: {rejected_count})"
                ),
            )
        except Exception:
            logger.debug("AuditLog unavailable or skipped for batch %s", getattr(batch_record, "id", "?"))
