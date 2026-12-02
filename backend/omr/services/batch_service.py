"""
batch_service.py — Unified Single-Source-of-Truth OMR Batch Processing Service
==============================================================================
Eliminates the duplication between:
  - POST /api/submissions/submissions/bulk-upload/ (used by /omr-scanner)
  - POST /api/omr/batch-scan/
  - Upcoming Server-Side Hot-Folder Industrial Scanner Daemon (Package 2)

Every caller goes through ONE clean pipeline with:
  • Unified image extraction (JPEG/PNG/WEBP, ZIP, multi-page PDF, multi-page TIFF)
  • Automatic blank duplex page skipping
  • Sheet-wide batched YOLOv8 + ResNet CNN + Academic Scoring Policy
  • Immutable raw scan archival (SHA-256) + on-demand grievance rendering
  • PostgreSQL bulk_create + live OMRTelemetryStore profiling + AuditLog
"""

from __future__ import annotations

import io
import logging
import os
import tempfile
import zipfile
from typing import Any, Dict, Iterable, List, Optional, Tuple

import cv2
import numpy as np
from django.utils import timezone

logger = logging.getLogger("omr.batch_service")

IMAGE_EXTENSIONS = (".png", ".jpg", ".jpeg", ".tif", ".tiff", ".webp")


def is_blank_duplex_page(img_bytes: bytes, std_thr: float = 10.0, mean_thr: float = 240.0) -> bool:
    """Detect blank back pages emitted by high-speed duplex sheet-fed scanners."""
    try:
        arr = np.frombuffer(img_bytes, dtype=np.uint8)
        gray = cv2.imdecode(arr, cv2.IMREAD_GRAYSCALE)
        if gray is None:
            return False
        return float(np.std(gray)) < std_thr and float(np.mean(gray)) > mean_thr
    except Exception:
        return False


def _extract_multipage_tiff(filename: str, file_bytes: bytes) -> List[Tuple[str, bytes]]:
    """Decompose single- or multi-page TIFF files (standard Kodak/Fujitsu scanner output)."""
    pages: List[Tuple[str, bytes]] = []
    try:
        from PIL import Image, ImageSequence
        base = os.path.splitext(filename)[0]
        with Image.open(io.BytesIO(file_bytes)) as im:
            n_frames = getattr(im, "n_frames", 1)
            if n_frames <= 1:
                return [(filename, file_bytes)]
            for idx, frame in enumerate(ImageSequence.Iterator(im)):
                buf = io.BytesIO()
                rgb = frame.convert("RGB") if frame.mode not in ("L", "RGB") else frame
                rgb.save(buf, format="JPEG", quality=90)
                pages.append((f"{base}_page_{idx + 1}.jpg", buf.getvalue()))
        return pages
    except Exception as exc:
        logger.warning("TIFF decomposition fallback for %s: %s", filename, exc)
        return [(filename, file_bytes)]


def extract_images_from_uploads(
    uploaded_files: Iterable[Any],
    dpi: int = 300,
) -> List[Tuple[str, bytes]]:
    """
    Extract individual sheet images from uploaded files:
      - Direct images (.png, .jpg, .jpeg, .webp)
      - Single or multi-page TIFF (.tif, .tiff)
      - ZIP archives containing images
      - Multi-page PDFs (rendered via PyMuPDF as fast JPEG @ requested DPI)
    """
    try:
        import fitz
    except ImportError:
        fitz = None

    extracted: List[Tuple[str, bytes]] = []
    for up_file in uploaded_files:
        name = getattr(up_file, "name", "sheet.jpg")
        fn_lower = name.lower()
        file_bytes = up_file.read()

        if fn_lower.endswith(".zip"):
            try:
                with zipfile.ZipFile(io.BytesIO(file_bytes)) as zf:
                    for zinfo in zf.infolist():
                        if zinfo.is_dir():
                            continue
                        zname = os.path.basename(zinfo.filename)
                        if zname.lower().endswith(IMAGE_EXTENSIONS):
                            zbytes = zf.read(zinfo.filename)
                            if zname.lower().endswith((".tif", ".tiff")):
                                extracted.extend(_extract_multipage_tiff(zname, zbytes))
                            else:
                                extracted.append((zname, zbytes))
            except Exception as ze:
                logger.warning("Error reading ZIP archive %s: %s", name, ze)
        elif fn_lower.endswith(".pdf"):
            if fitz is not None:
                try:
                    doc = fitz.open(stream=file_bytes, filetype="pdf")
                    base = os.path.splitext(name)[0]
                    for p_idx in range(len(doc)):
                        pix = doc[p_idx].get_pixmap(dpi=dpi)
                        # Encode fast JPEG (90% smaller & 15x faster than raw PNG)
                        extracted.append((f"{base}_page_{p_idx + 1}.jpg", pix.tobytes("jpeg")))
                except Exception as pe:
                    logger.warning("Error rendering PDF %s: %s", name, pe)
            else:
                logger.warning("PyMuPDF (fitz) is not installed; skipping PDF %s.", name)
        elif fn_lower.endswith((".tif", ".tiff")):
            extracted.extend(_extract_multipage_tiff(name, file_bytes))
        elif fn_lower.endswith(IMAGE_EXTENSIONS):
            extracted.append((name, file_bytes))

    return extracted


def _build_url(request: Any, rel_path: str) -> str:
    if not rel_path:
        return ""
    if request is not None and hasattr(request, "build_absolute_uri"):
        try:
            return request.build_absolute_uri(rel_path)
        except Exception:
            return rel_path
    return rel_path


def _normalize_sheet_summary(
    raw_res: Dict[str, Any],
    filename: str,
    page_number: int,
    request: Any = None,
) -> Dict[str, Any]:
    """
    Produce a single unified response record backward-compatible with BOTH:
      - OMRScanningView.vue (/omr-scanner via bulk-upload)
      - Direct callers of /api/omr/batch-scan/
    """
    from submissions.models.Submission import Submission

    sub_id = raw_res.get("submission_id")
    score_val = float(raw_res.get("score") or 0.0)
    max_score_val = float(raw_res.get("max_score") or 0.0)
    score_pct = float(raw_res.get("score_percent") or 0.0)
    sub_status = raw_res.get("status", Submission.Status.COMPLETED)
    err_msg = raw_res.get("error_message") or ""
    v_code = raw_res.get("version_code") or "A"

    img_url = _build_url(request, raw_res.get("original_image_url") or "")
    # Point annotated_url directly to our on-demand grievance endpoint when available
    annotated_rel = raw_res.get("annotated_image_url") or (f"/api/omr/annotated/{sub_id}/" if sub_id else "")
    annotated_url = _build_url(request, annotated_rel)

    return {
        "id": sub_id,
        "result_id": raw_res.get("result_id"),
        "submission_id": sub_id,
        "page_number": page_number,
        "filename": filename,
        "seat_number": raw_res.get("seat_number") or "—",
        "student_name": raw_res.get("student_name") or "",
        "institution_name": raw_res.get("institution_name") or "",
        "exam_id": raw_res.get("exam_id"),
        "exam_title": raw_res.get("exam_title") or "",
        "model_code": v_code,
        "version_code": v_code,
        "score": score_val,
        "max_score": max_score_val,
        "total_questions": raw_res.get("total_questions", 0),
        "correct_answers": raw_res.get("total_correct", 0),
        "total_correct": raw_res.get("total_correct", 0),
        "total_wrong": raw_res.get("total_wrong", 0),
        "total_answered": raw_res.get("total_answered", 0),
        "total_empty": raw_res.get("total_empty", 0),
        "percentage": score_pct,
        "score_percent": score_pct,
        "confidence": float(raw_res.get("confidence") or 0.0),
        "status": sub_status,
        "needs_review": sub_status == Submission.Status.NEEDS_REVIEW or bool(err_msg),
        "error_message": err_msg,
        "ambiguous_count": raw_res.get("ai_corrections", 0),
        "ai_corrections": raw_res.get("ai_corrections", 0),
        "barcode": raw_res.get("barcode") or "",
        "qr": raw_res.get("qr") or "",
        "image_url": img_url,
        "annotated_url": annotated_url,
        "processing_ms": raw_res.get("processing_ms", 0.0),
        "timings": raw_res.get("timings", {}),
        "engine_used": raw_res.get("engine_used", "template_driven"),
        "template_id": raw_res.get("template_id"),
        "template_name": raw_res.get("template_name", ""),
        "questions": raw_res.get("questions", []),
    }


def process_batch_uploads(
    *,
    uploaded_files: Iterable[Any],
    exam_obj: Any,
    template_id: str = "AUTO",
    dpi: int = 300,
    batch_title: Optional[str] = None,
    request_user: Any = None,
    request: Any = None,
    render_annotated: bool = False,
    skip_blank_pages: bool = True,
) -> Dict[str, Any]:
    """
    Unified high-performance batch OMR grading pipeline.
    Returns a standardized dict ready for DRF Response or background worker reporting.
    """
    from omr.api import _process_and_grade_image_file
    from submissions.models.Submission import Submission
    from submissions.models.SubmissionBatch import SubmissionBatch

    title = batch_title or f"دفعة مسح ضوئي {timezone.now().strftime('%Y-%m-%d %H:%M')}"
    batch_record = SubmissionBatch.objects.create(
        name=title,
        exam=exam_obj,
        uploaded_by=request_user if (request_user and getattr(request_user, "is_authenticated", False)) else None,
        status=SubmissionBatch.Status.PROCESSING,
    )

    extracted_images = extract_images_from_uploads(uploaded_files, dpi=dpi)
    if not extracted_images:
        batch_record.status = SubmissionBatch.Status.FAILED
        batch_record.save(update_fields=["status"])
        return {
            "success": False,
            "http_status": 400,
            "error": "لم يتم العثور على أوراق صالحة داخل الملفات المرفوعة",
            "message": "لم يتم العثور على أوراق صالحة داخل الملفات المرفوعة",
        }

    batch_record.total_papers = len(extracted_images)
    batch_record.save(update_fields=["total_papers"])

    processed_sheets: List[Dict[str, Any]] = []
    success_count = 0
    needs_review_count = 0
    locked_count = 0
    failed_count = 0
    skipped_blank_count = 0
    total_scores = 0.0

    for idx, (img_name, img_bytes) in enumerate(extracted_images):
        if skip_blank_pages and is_blank_duplex_page(img_bytes):
            skipped_blank_count += 1
            logger.info("Auto-skipped blank duplex page: %s", img_name)
            continue

        suffix = os.path.splitext(img_name)[1] or ".jpg"
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp_f:
            tmp_f.write(img_bytes)
            tmp_path = tmp_f.name

        try:
            raw_res = _process_and_grade_image_file(
                tmp_path,
                original_filename=img_name,
                template_id=template_id,
                dpi=dpi,
                exam_obj=exam_obj,
                batch_obj=batch_record,
                page_number=idx + 1,
                request_user=request_user if (request_user and getattr(request_user, "is_authenticated", False)) else None,
                render_annotated=render_annotated,
                store_annotated_on_disk=render_annotated,
            )
            sheet_summary = _normalize_sheet_summary(raw_res, img_name, idx + 1, request=request)
            processed_sheets.append(sheet_summary)
            total_scores += sheet_summary["score"]

            if sheet_summary["status"] == Submission.Status.COMPLETED:
                success_count += 1
            else:
                needs_review_count += 1
        except PermissionError as perm_err:
            locked_count += 1
            processed_sheets.append({
                "id": None,
                "page_number": idx + 1,
                "filename": img_name,
                "seat_number": "—",
                "student_name": "مقفل بالكنترول",
                "model_code": "—",
                "score": 0,
                "max_score": 0,
                "percentage": 0,
                "confidence": 1.0,
                "status": "locked_in_control",
                "needs_review": False,
                "error_message": str(perm_err),
                "error": str(perm_err),
                "questions": [],
            })
        except Exception as sheet_err:
            logger.exception("Error processing sheet %s: %s", img_name, sheet_err)
            failed_count += 1
            processed_sheets.append({
                "id": None,
                "page_number": idx + 1,
                "filename": img_name,
                "seat_number": "—",
                "student_name": "خطأ في المعالجة",
                "model_code": "—",
                "score": 0,
                "max_score": 0,
                "percentage": 0,
                "confidence": 0.0,
                "status": Submission.Status.FAILED,
                "needs_review": True,
                "error_message": str(sheet_err),
                "error": str(sheet_err),
                "questions": [],
            })
        finally:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)

    effective_total = len(extracted_images) - skipped_blank_count
    batch_record.total_papers = effective_total
    batch_record.processed_papers = success_count + needs_review_count
    batch_record.failed_papers = failed_count
    batch_record.status = (
        SubmissionBatch.Status.COMPLETED if failed_count == 0 else SubmissionBatch.Status.PARTIALLY_COMPLETED
    )
    batch_record.save(update_fields=["total_papers", "processed_papers", "failed_papers", "status"])

    # Record official AuditLog entry (non-blocking if AuditLog model unavailable in unit tests)
    try:
        from audit.models.AuditLog import AuditLog
        AuditLog.objects.create(
            user=request_user if (request_user and getattr(request_user, "is_authenticated", False)) else None,
            action=AuditLog.ActionChoices.CREATE,
            resource_type="SubmissionBatch",
            resource_id=str(batch_record.id),
            description=(
                f"مسح ومعالجة جماعية موحّدة لدفعة OMR: {effective_total} ورقة "
                f"(نجاح: {success_count}، تدقيق: {needs_review_count}، مقفل: {locked_count}، فشل: {failed_count})"
            ),
        )
    except Exception:
        pass

    graded_cnt = max(1, success_count + needs_review_count)
    return {
        "success": True,
        "http_status": 200,
        "message": f"اكتملت المعالجة الجماعية بنجاح ({batch_record.processed_papers}/{effective_total} ورقة)",
        "batch_id": batch_record.id,
        "batch_name": batch_record.name,
        "total_papers": effective_total,
        "skipped_blank_pages": skipped_blank_count,
        "completed_count": success_count,
        "needs_review_count": needs_review_count,
        "locked_count": locked_count,
        "failed_count": failed_count,
        "average_score": round(total_scores / float(graded_cnt), 2),
        "sheets": processed_sheets,
    }
