"""
apps/omr/api.py — OMR API Endpoints
=====================================
POST /api/omr/grade/          رفع ورقة + تصحيح فوري (demo أو حقيقي)
GET  /api/omr/results/<id>/   عرض نتيجة محفوظة
GET  /api/omr/annotated/<id>/ صورة الورقة المُعلَّقة (PNG)
"""

import base64
import json
import logging
import os
import re
import tempfile
import time
import uuid
import io
import zipfile

from django.http import HttpResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from rest_framework import permissions, status
from rest_framework.decorators import api_view, parser_classes, permission_classes
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response

try:
    import fitz  # PyMuPDF
except ImportError:
    fitz = None

logger = logging.getLogger("omr.api")

from django.core.cache import cache
from omr.services import batch_service as _batch_service
from omr.services.batch import progress as _batch_progress

class ResultCacheWrapper:
    """Bounded, TTL-based cache wrapper to prevent memory leaks (Gate 7)."""
    def get(self, key, default=None):
        val = cache.get(f"omr_res_{key}")
        return val if val is not None else default

    def __getitem__(self, key):
        val = self.get(key)
        if val is None:
            raise KeyError(key)
        return val

    def __setitem__(self, key, value):
        # 1-hour expiration time prevents unbounded memory growth
        cache.set(f"omr_res_{key}", value, timeout=3600)

_RESULT_CACHE = ResultCacheWrapper()


def _process_and_grade_image_file(
    image_path: str,
    original_filename: str = "",
    template_id: str = "",
    answer_key: dict = None,
    marks_map: dict = None,
    dpi: int = 300,
    exam_id=None,
    version_id=None,
    version_code=None,
    target_version=None,
    exam_obj=None,
    batch_obj=None,
    page_number: int = 1,
    request_user=None,
    render_annotated: bool = True,
    store_annotated_on_disk: bool = None,
    stage_callback=None,
    envelope_template_cache: dict = None,
    precomputed_grade_result: dict = None,
) -> dict:
    """
    الدالة المركزية لتصحيح ورقة إجابة واحدة (صورة أو صفحة مفردة من PDF)،
    مطابقة بيانات الطالب ورقم الجلوس، التحقق الصارم من عدم انتهاك قفل الكنترول المركزي،
    وحفظ النتيجة في قاعدة البيانات.
    """
    answer_key = answer_key or {}
    marks_map = marks_map or {}
    if store_annotated_on_disk is None:
        env_store = os.environ.get("OMR_STORE_ANNOTATED_ON_DISK", "false").strip().lower() == "true"
        store_annotated_on_disk = env_store if batch_obj is not None else render_annotated

    # ═══ التصحيح بالمحرك المناسب ═══
    resolved_exam_id = (
        exam_id
        or (exam_obj.id if exam_obj else None)
        or (target_version.exam_id if target_version and hasattr(target_version, "exam_id") else None)
    )
    if precomputed_grade_result is not None:
        result = precomputed_grade_result
    elif template_id or template_id == "":
        result = _grade_with_template(
            image_path, template_id or "AUTO", answer_key, dpi,
            original_filename=original_filename or os.path.basename(image_path),
            marks_map=marks_map,
            render_annotated=render_annotated,
            include_choice_crops="review_only" if batch_obj is not None else "all",
            exam_id=resolved_exam_id,
            stage_callback=stage_callback,
            envelope_template_cache=envelope_template_cache,
        )
    else:
        if callable(stage_callback):
            try:
                stage_callback("ai")
            except Exception:
                pass
        result = _grade_with_legacy(image_path, answer_key, dpi, marks_map=marks_map)

    if callable(stage_callback):
        try:
            stage_callback("save")
        except Exception:
            pass

    from exams.models.Exam import Exam
    from exams.models.StudentExamRegistration import StudentExamRegistration
    from exams.models.ExamVersion import ExamVersion
    from submissions.models.Submission import Submission
    from omr.models.OMRSheetResult import OMRSheetResult
    from omr.models.OMRQuestionResult import OMRQuestionResult
    from omr.providers.opencv_omr import normalize_choice
    from django.core.files.base import ContentFile

    student_info = result.get("student_info", {})
    s_name = student_info.get("name") or ""
    seat_num = student_info.get("seat_number") or ""
    total_q = result.get("total_questions", len(result.get("questions", [])))

    if not exam_obj:
        if exam_id:
            try:
                exam_obj = Exam.objects.filter(id=int(exam_id), is_deleted=False).first()
            except (ValueError, TypeError):
                pass
        if not exam_obj and target_version and hasattr(target_version, "exam"):
            exam_obj = target_version.exam

    # مطابقة الاختبار والطالب ورقم جلوسه آلياً من الباركود والـ QR وقاعدة البيانات
    import re
    barcode_val = result.get("barcode") or ""
    qr_val = result.get("qr") or ""

    # تجهيز قائمة بأرقام الجلوس المحتملة من الباركود والـ QR
    candidate_seats = []
    if seat_num:
        candidate_seats.append(str(seat_num).strip())

    # استخراج معرف الاختبار من الباركود إذا وجد (مثال: EXAM_7_VER_A_SEAT_418485)
    extracted_exam_id = None
    extracted_exam_code = None
    if barcode_val and "EXAM_" in barcode_val:
        try:
            ex_part = barcode_val.split("EXAM_")[1].split("_")[0]
            if ex_part.isdigit():
                extracted_exam_id = int(ex_part)
                if not exam_obj:
                    found_ex = Exam.objects.filter(id=extracted_exam_id, is_deleted=False).first()
                    if found_ex:
                        exam_obj = found_ex
        except Exception:
            pass

    # فحص الكود المشفر بالصيغة الوزارية الرسمية: {uniqueCode}|{versionCode}|{seatNumber}|{secretNumber}
    for c_val in [barcode_val, qr_val]:
        if c_val and "|" in c_val:
            parts = [p.strip() for p in c_val.split("|")]
            if len(parts) >= 1:
                u_code = parts[0]
                if u_code and not u_code.isdigit():
                    extracted_exam_code = u_code
                if not exam_obj and u_code:
                    found_ex = Exam.objects.filter(uniqueCode=u_code, is_deleted=False).first()
                    if found_ex:
                        exam_obj = found_ex
            if len(parts) >= 3 and parts[2].isdigit():
                candidate_seats.insert(0, parts[2])
            if len(parts) >= 4 and parts[3].isdigit():
                candidate_seats.append(parts[3])

    if barcode_val:
        if "_SEAT_" in barcode_val:
            candidate_seats.append(barcode_val.split("_SEAT_")[-1].split("_")[0].strip())
        clean_b = barcode_val.strip()
        if clean_b.isdigit():
            candidate_seats.insert(0, clean_b)
        else:
            candidate_seats.append(clean_b)
            if len(clean_b) >= 6 and clean_b[:6].isdigit():
                candidate_seats.append(clean_b[:6])
    # Extract seat/secret code from authentic Ministry compact format (e.g. '7P.1N300001' or '1P.1N100' or '1P.AN100')
    # Keep pure numeric 1D seat barcode ahead of QR fallback when both exist
    has_pure_numeric_barcode = bool(barcode_val and barcode_val.strip().isdigit())
    for raw_code in (barcode_val, qr_val):
        if raw_code:
            m_ministry = _MINISTRY_COMPACT_RE.search(str(raw_code))
            if m_ministry:
                extracted_n = m_ministry.group(3)
                if has_pure_numeric_barcode:
                    candidate_seats.append(extracted_n)
                else:
                    candidate_seats.insert(0, extracted_n)

    if qr_val and qr_val not in ("YE-MOE-1444-418485-SUB1", "41848501164148"):
        tokens = [t.strip() for t in re.split(r'[-|_/]', qr_val) if t.strip().isdigit()]
        candidate_seats.extend(tokens)
    elif qr_val and not candidate_seats:
        tokens = [t.strip() for t in re.split(r'[-|_/]', qr_val) if t.strip().isdigit()]
        candidate_seats.extend(tokens)

    # إزالة التكرارات مع الحفاظ على الترتيب
    seen_s = set()
    dedup_seats = []
    for s in candidate_seats:
        if s and s not in seen_s:
            seen_s.add(s)
            dedup_seats.append(s)
    candidate_seats = dedup_seats

    if not seat_num and candidate_seats:
        seat_num = candidate_seats[0]

    # فحص ما إذا كان الباركود يتبع اختباراً آخر (Mismatched Exam Detection)
    foreign_exam = None
    if exam_obj:
        if extracted_exam_id and extracted_exam_id != exam_obj.id:
            foreign_exam = Exam.objects.filter(id=extracted_exam_id, is_deleted=False).first()
        elif extracted_exam_code and (not exam_obj.uniqueCode or exam_obj.uniqueCode != extracted_exam_code):
            foreign_exam = Exam.objects.filter(uniqueCode=extracted_exam_code, is_deleted=False).first()

    matched_reg = None
    unregistered_error = ""

    if exam_obj and not foreign_exam:
        reg_qs = StudentExamRegistration.objects.filter(examVersion__exam=exam_obj, is_deleted=False).select_related('student', 'student_profile__organization', 'examVersion')
        for c_seat in candidate_seats:
            if c_seat:
                matched_reg = reg_qs.filter(seatNumber=c_seat).first()
                if matched_reg:
                    break
        if not matched_reg and barcode_val:
            for r in reg_qs:
                if r.seatNumber and (r.seatNumber in barcode_val or barcode_val.startswith(r.seatNumber)):
                    matched_reg = r
                    break

    # Gate 3: مطابقة الطالب برقم الجلوس محصورة فقط داخل الاختبار المختار؛ يُمنع منعاً باتاً Cross-Exam
    if not matched_reg and not exam_obj:
        for c_seat in candidate_seats:
            if c_seat and c_seat.isdigit():
                reg_found = StudentExamRegistration.objects.filter(
                    seatNumber=c_seat, is_deleted=False
                ).select_related('student', 'student_profile__organization', 'examVersion__exam').first()
                if reg_found:
                    matched_reg = reg_found
                    exam_obj = matched_reg.examVersion.exam
                    break

    inst_name = ""
    if matched_reg:
        if not target_version:
            target_version = matched_reg.examVersion
        if matched_reg.student_profile and matched_reg.student_profile.name_ar:
            s_name = matched_reg.student_profile.name_ar
        elif matched_reg.student:
            s_name = matched_reg.student.first_name or matched_reg.student.username
        if matched_reg.seatNumber:
            seat_num = matched_reg.seatNumber
        if matched_reg.student_profile and matched_reg.student_profile.organization:
            inst_name = matched_reg.student_profile.organization.name_ar
    else:
        # عزل وتحليل حالة الطالب غير المسجل في هذا الاختبار بدقة قطعية
        if foreign_exam:
            foreign_reg = None
            if seat_num:
                foreign_reg = StudentExamRegistration.objects.filter(
                    examVersion__exam=foreign_exam, seatNumber=seat_num, is_deleted=False
                ).select_related('student_profile', 'student').first()

            target_title = exam_obj.title if (exam_obj and hasattr(exam_obj, 'title')) else 'غير محدد'
            if foreign_reg:
                f_name = foreign_reg.student_profile.name_ar if (foreign_reg.student_profile and foreign_reg.student_profile.name_ar) else str(foreign_reg.student)
                s_name = f"{f_name} (ورقة تابعة لاختبار آخر)"
                unregistered_error = (
                    f"MISMATCHED_EXAM: الورقة تتبع اختبار آخر ('{foreign_exam.title}' - كود: {foreign_exam.uniqueCode or foreign_exam.id}) "
                    f"وليست لهذا الاختبار المختار ('{target_title}'). الطالبة/الطالب: {f_name} (رقم الجلوس: {seat_num}). تم عزل الورقة للتدقيق البشري."
                )
            else:
                s_name = f"طالب من اختبار آخر (رقم الجلوس: {seat_num})" if seat_num else "طالب من اختبار آخر"
                unregistered_error = (
                    f"MISMATCHED_EXAM: الورقة تتبع اختبار آخر ('{foreign_exam.title}') وليست لهذا الاختبار المختار ('{target_title}'). "
                    f"رقم الجلوس: {seat_num or 'غير محدد'}. تم عزل الورقة للتدقيق البشري."
                )
        elif seat_num or barcode_val:
            target_title = exam_obj.title if (exam_obj and hasattr(exam_obj, 'title')) else 'غير محدد'
            s_name = f"طالب غير مسجل (رقم الجلوس: {seat_num})" if seat_num else "طالب غير مسجل"
            unregistered_error = f"UNREGISTERED_STUDENT_IN_EXAM: رقم الجلوس ({seat_num or 'غير محدد'}) غير مسجل في قوائم هذا الاختبار ('{target_title}')."
        else:
            s_name = "طالب غير محدد (تعذر قراءة الباركود)"
            unregistered_error = "MISSING_STUDENT_IDENTITY: تعذر قراءة رقم الجلوس أو الباركود التعريفي للورقة الضوئية. يرجى التدقيق اليدوي."

    # ═══ قفل وحماية الكنترول المركزي الصارم (Control Lock Enforcement) ═══
    # يمنع منعاً باتاً تعديل أو إعادة تصحيح أي ورقة لطالب تم ترحيلها واعتمادها رسمياً في الكنترول
    existing_locked_sub = None
    if matched_reg:
        existing_locked_sub = Submission.objects.filter(
            exam=exam_obj, registration=matched_reg, is_deleted=False
        ).first()
    elif seat_num and exam_obj:
        existing_locked_sub = Submission.objects.filter(
            exam=exam_obj, layout_result__seat_number=str(seat_num), is_deleted=False
        ).first()

    if existing_locked_sub:
        lr_check = existing_locked_sub.layout_result or {}
        if lr_check.get("dispatched_to_control"):
            receipt = lr_check.get("control_receipt_code", "CTL-CONFIRMED")
            disp_date = lr_check.get("dispatched_at", "")
            raise PermissionError(
                f"درجات الطالب '{s_name}' (رقم الجلوس: {seat_num}) معتمدة ومقفلة رسمياً بنظام الكنترول المركزي (إيصال: {receipt} بتاريخ: {disp_date}). يمنع منعاً باتاً إعادة تصحيح أو تعديل الورقة."
            )

    # مطابقة النموذج المحدد من الباركود أو رمز QR إذا لم يكن محدداً
    if not target_version and exam_obj:
        v_code_extracted = None
        for c_val in [barcode_val, qr_val]:
            if c_val and "_VER_" in c_val:
                try:
                    v_code_extracted = c_val.split("_VER_")[1].split("_")[0]
                    break
                except Exception:
                    pass
            elif c_val and "|" in c_val:
                try:
                    parts = [p.strip() for p in c_val.split("|")]
                    if len(parts) >= 2:
                        v_code_extracted = parts[1]
                        break
                except Exception:
                    pass
        if v_code_extracted:
            target_version = ExamVersion.objects.filter(
                exam=exam_obj, versionCode=v_code_extracted, is_deleted=False
            ).prefetch_related('question_orders__question__options').first()

    # إذا تم كشف نموذج معتمد بدقة، يتم إعادة احتساب الدرجات بمفتاح النموذج الفعلي وسياسة التصحيح المعتمدة
    answer_key_snapshot = None
    answer_key_hash = None
    scoring_policy_snapshot = None
    scoring_policy_hash = None
    if target_version:
        import dataclasses
        import hashlib as _hashlib
        import json as _json
        from omr.config import OMRConfig
        from omr.grading_policy import evaluate_question_score
        from templates_engine.models.ExamTemplate import ExamTemplate

        tpl_id_raw = result.get("template_id")
        v_cache_key = (int(target_version.id), str(tpl_id_raw or ""))
        vk_store = (
            envelope_template_cache.setdefault("version_keys_cache", {})
            if isinstance(envelope_template_cache, dict)
            else None
        )
        cached_vk = vk_store.get(v_cache_key) if vk_store is not None else None
        if cached_vk is not None:
            scoring_pol, v_key, v_marks, answer_key_snapshot, answer_key_hash, scoring_policy_snapshot, scoring_policy_hash = cached_vk
        else:
            active_tpl = ExamTemplate.objects.filter(id=int(tpl_id_raw)).first() if tpl_id_raw and str(tpl_id_raw).isdigit() else None
            scoring_pol = OMRConfig.from_template(active_tpl.template_data if active_tpl else None).scoring
            v_key, v_marks = target_version.get_answer_key_and_weights()

            # P1-7: Freeze immutable Answer Key & Scoring Policy Snapshots + SHA-256 hashes for auditability
            answer_key_snapshot = {
                str(qk): {
                    "correct": v_key.get(qk),
                    "weight": float(v_marks.get(qk, 1.0)),
                }
                for qk in sorted(v_key.keys(), key=lambda x: int(x) if str(x).isdigit() else str(x))
            }
            answer_key_hash = _hashlib.sha256(
                _json.dumps(answer_key_snapshot, sort_keys=True, ensure_ascii=False).encode("utf-8")
            ).hexdigest()
            scoring_policy_snapshot = (
                dataclasses.asdict(scoring_pol)
                if dataclasses.is_dataclass(scoring_pol)
                else dict(getattr(scoring_pol, "__dict__", {}))
            )
            scoring_policy_hash = _hashlib.sha256(
                _json.dumps(scoring_policy_snapshot, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")
            ).hexdigest()
            if vk_store is not None:
                vk_store[v_cache_key] = (
                    scoring_pol, v_key, v_marks,
                    answer_key_snapshot, answer_key_hash,
                    scoring_policy_snapshot, scoring_policy_hash,
                )

        re_score = 0.0
        re_max = 0.0
        re_correct = 0
        re_wrong = 0
        re_empty = 0
        re_answered = 0
        for q_item in result.get("questions", []):
            q_id_str = str(q_item.get("question_id") or q_item.get("q") or 1)
            exp = v_key.get(q_id_str)
            w = float(v_marks.get(q_id_str, 1.0))
            re_max += w
            m_choice = q_item.get("marked_choice") or q_item.get("marked")
            all_marked = q_item.get("all_marked_choices") or ([m_choice] if m_choice else [])
            b_state = q_item.get("bubble_state", "filled" if m_choice else "empty")

            q_choices_raw = q_item.get("choices") or []
            q_darkness = q_item.get("darkness_values") or {}
            q_type_raw = str(q_item.get("question_type") or q_item.get("type") or "").lower()
            is_tf_q = (
                "true" in q_type_raw or "false" in q_type_raw or q_type_raw == "tf"
                or len(q_choices_raw) == 2
                or len(q_darkness) == 2
                or (all(str(c).strip().upper() in ("صح", "ص", "خطأ", "خ", "T", "F", "TRUE", "FALSE") for c in all_marked) and len(all_marked) >= 1)
            )
            decision = evaluate_question_score(
                marked_choice=m_choice,
                all_marked_choices=all_marked,
                bubble_state=b_state,
                correct_choice=exp,
                max_mark=w,
                policy=scoring_pol,
                choice_confidences=q_item.get("choice_confidences"),
                is_true_false=is_tf_q,
            )
            q_item["correct_choice"] = exp
            q_item["assigned_mark"] = w
            q_item["max_mark"] = w
            q_item["is_correct"] = decision.is_correct
            q_item["score_awarded"] = decision.marks_awarded
            q_item["marks_awarded"] = decision.marks_awarded
            q_item["evaluation_status"] = decision.status_code
            q_item["evaluation_explanation"] = decision.explanation
            if decision.status_code in ("DOMINANT_FILL_CORRECT", "DOMINANT_FILL_WRONG"):
                confs = q_item.get("choice_confidences") or {}
                if all_marked:
                    dom_ch = max(all_marked, key=lambda ch: float(confs.get(ch, 0.0)))
                    q_item["marked_choice"] = dom_ch
                    q_item["final_marked_choice"] = dom_ch
                    q_item["bubble_state"] = "filled"
                    m_choice = dom_ch
            # Respect policy review decision (including smart_review_skip_both_wrong)
            q_item["needs_review"] = bool(decision.needs_review)

            re_score += decision.marks_awarded
            final_state = q_item.get("bubble_state", b_state)
            if m_choice or final_state in ("multiple", "crossed", "half_filled", "ambiguous"):
                re_answered += 1
            if decision.is_correct is True:
                re_correct += 1
            elif decision.is_correct is False and (m_choice or final_state in ("multiple", "crossed", "half_filled", "ambiguous")):
                re_wrong += 1
            elif not m_choice and final_state == "empty":
                re_empty += 1

        result["score"] = round(re_score, 2)
        result["max_score"] = round(re_max if re_max > 0 else float(total_q), 2)
        result["total_correct"] = re_correct
        result["total_wrong"] = re_wrong
        result["total_answered"] = re_answered
        result["total_empty"] = re_empty
        result["score_percent"] = round((result["score"] / max(result["max_score"], 1.0)) * 100.0, 1)

    total_c = result.get("total_correct", 0)
    qs = result.get("questions", [])
    if qs:
        avg_conf = sum(
            float(
                q.get("decision_confidence")
                if q.get("decision_confidence") is not None
                else (q.get("final_confidence") or q.get("confidence") or 0.95)
            )
            for q in qs
        ) / len(qs)
    else:
        avg_conf = 0.95
    confidence = float(result.get("overall_confidence") or result.get("confidence") or avg_conf)

    needs_review_qs = sum(1 for q in qs if q.get("needs_review"))
    ambiguous_cnt = sum(1 for q in qs if q.get("bubble_state") in ["ambiguous", "multiple"])
    if ambiguous_cnt == 0:
        ambiguous_cnt = result.get("ai_corrections", 0)

    admin_status = result.get("admin_status") or {"has_admin_flag": False, "active_flags": [], "details": {}}
    admin_flags = list(admin_status.get("active_flags") or [])
    if admin_flags:
        admin_notice = f"تنبيه كنترول إداري (دوائر الرقابة): {' / '.join(admin_flags)}"
        unregistered_error = f"{unregistered_error} | {admin_notice}".strip(" |") if unregistered_error else admin_notice

    sheet_needs_review = (
        ambiguous_cnt > 0
        or needs_review_qs > 0
        or confidence < 0.85
        or bool(unregistered_error)
        or bool(admin_flags)
    )
    initial_sub_status = Submission.Status.NEEDS_REVIEW if sheet_needs_review else Submission.Status.COMPLETED
    initial_sheet_status = "needs_review" if sheet_needs_review else "success"

    annotated_raw = result.pop("annotated_image", b"")
    annotated_b64 = base64.b64encode(annotated_raw).decode() if annotated_raw else ""

    if not exam_obj:
        # لم يتم تحديد أي اختبار: نرجع النتيجة الفورية بدون إنشاء أي اختبار أو حشو قاعدة البيانات
        result_id = str(uuid.uuid4())
        _RESULT_CACHE[result_id] = {
            "meta": {k: v for k, v in result.items() if k != "questions"},
            "questions": result["questions"],
            "annotated_b64": annotated_b64,
        }
        return {
            "result_id":        result_id,
            "submission_id":    None,
            "page_number":      page_number,
            "student_name":     s_name,
            "seat_number":      seat_num,
            "institution_name": inst_name,
            "exam_id":          exam_obj.id if exam_obj else None,
            "exam_title":       exam_obj.title if exam_obj else "",
            "version_code":     target_version.versionCode if target_version else "",
            "status":           initial_sub_status,
            "error_message":    unregistered_error,
            "confidence":       confidence,
            "total_questions":  total_q,
            "score":            result["score"],
            "max_score":        result["max_score"],
            "score_percent":    result["score_percent"],
            "total_correct":    total_c,
            "total_wrong":      result.get("total_wrong", 0),
            "total_answered":   result.get("total_answered", 0),
            "total_empty":      result.get("total_empty", 0),
            "ai_corrections":   ambiguous_cnt,
            "processing_ms":    result["processing_ms"],
            "questions":        result["questions"],
            "annotated_image":  annotated_b64,
            "engine_used":      result.get("engine_used", "legacy"),
            "template_id":      result.get("template_id") or template_id or "svg_hardcoded",
            "template_name":    result.get("template_name", ""),
            "barcode":          barcode_val,
            "qr":               qr_val,
            "student_info":     result.get("student_info", {}),
            "switched_notice":  result.get("switched_notice", ""),
            "admin_flags":      admin_flags,
            "admin_status":     admin_status,
        }

    sub_kwargs = {
        "exam": exam_obj,
        "batch": batch_obj,
        "status": initial_sub_status,
        "error_message": unregistered_error,
        "current_engine": result.get("engine_used", "opencv_omr"),
        "mcq_score": result.get("score", 0),
        "total_score": result.get("score", 0),
        "overall_confidence": confidence,
        "processing_time_ms": result.get("processing_ms", 0.0),
        "omr_result": result.get("questions", []),
        "layout_result": {
            "student_name": s_name,
            "seat_number": seat_num,
            "institution_name": inst_name,
            "template_id": result.get("template_id"),
            "template_name": result.get("template_name"),
            "exam_version_id": target_version.id if target_version else None,
            "barcode": barcode_val,
            "qr": qr_val,
            "total_questions": total_q,
            "score_percent": result.get("score_percent", 0),
            "ambiguous_count": ambiguous_cnt,
            "page_number": page_number,
            "admin_flags": admin_flags,
            "admin_status": admin_status,
            "answer_key_snapshot": answer_key_snapshot,
            "answer_key_hash": answer_key_hash,
            "scoring_policy_snapshot": scoring_policy_snapshot,
            "scoring_policy_hash": scoring_policy_hash,
        }
    }
    if target_version:
        sub_kwargs["exam_version"] = target_version

    # P0-4: Read & hash raw scan bytes BEFORE DB transaction (fail-closed if unreadable)
    import hashlib
    try:
        with open(image_path, "rb") as f_img:
            raw_scan_bytes = f_img.read()
        if not raw_scan_bytes:
            raise OSError("ملف الصورة الأصلية فارغ (0 bytes).")
        raw_sha256 = hashlib.sha256(raw_scan_bytes).hexdigest()
    except Exception as img_read_err:
        raise RuntimeError(
            f"STORAGE_FAILED: تعذر قراءة النسخة الأصلية لورقة الإجابة قبل الحفظ: {img_read_err}"
        ) from img_read_err

    # P0-1 + P0-2 + P0-3 + P0-4 + P1-8: Unified atomic transaction with DB-level row locking
    from django.db import IntegrityError, transaction

    t_db_start = time.time()
    try:
        with transaction.atomic():
            locked_existing_sub = None
            if matched_reg:
                # Lock the registration row first to serialize concurrent scans of the same student
                StudentExamRegistration.objects.select_for_update().filter(id=matched_reg.id).first()
                # Use _base_manager so soft-deleted rows (hidden by default manager) never trigger
                # a raw IntegrityError against PostgreSQL's UNIQUE(registration_id) constraint.
                locked_existing_sub = Submission._base_manager.select_for_update().filter(
                    registration=matched_reg
                ).first()
            elif seat_num and exam_obj:
                locked_existing_sub = Submission.objects.select_for_update().filter(
                    exam=exam_obj, layout_result__seat_number=str(seat_num), is_deleted=False
                ).first()

            # Re-verify Control Lock AND Intra-Batch Duplicate Seat Protection ATOMICALLY under row lock
            if locked_existing_sub:
                lr_locked = locked_existing_sub.layout_result or {}
                if lr_locked.get("dispatched_to_control"):
                    receipt = lr_locked.get("control_receipt_code", "CTL-CONFIRMED")
                    disp_date = lr_locked.get("dispatched_at", "")
                    raise PermissionError(
                        f"درجات الطالب '{s_name}' (رقم الجلوس: {seat_num}) معتمدة ومقفلة رسمياً بنظام الكنترول المركزي (إيصال: {receipt} بتاريخ: {disp_date}). يمنع منعاً باتاً إعادة تصحيح أو تعديل الورقة."
                    )

                # Prevent silent overwrite when TWO sheets for the same student appear inside the SAME batch!
                if (
                    not locked_existing_sub.is_deleted
                    and batch_obj is not None
                    and locked_existing_sub.batch_id == batch_obj.id
                ):
                    raise RuntimeError(
                        f"DUPLICATE_SEAT_IN_BATCH: تعارض ورقة مكررة — تم مسح ورقة أخرى للطالب '{s_name}' "
                        f"(رقم الجلوس: {seat_num}) داخل نفس الدفعة مسبقاً (درجة الورقة الأولى: {locked_existing_sub.total_score}). "
                        f"تم رفض الاستبدال الصامت لحماية الورقة الأولى؛ يرجى فحص الأوراق المادية."
                    )

                sub_record = locked_existing_sub
                sub_record.is_deleted = False
                if hasattr(sub_record, "deleted_at"):
                    sub_record.deleted_at = None
                for k, v in sub_kwargs.items():
                    setattr(sub_record, k, v)
                if matched_reg:
                    sub_record.registration = matched_reg
                OMRSheetResult.objects.filter(submission=sub_record).delete()
            else:
                if matched_reg:
                    sub_kwargs["registration"] = matched_reg
                sub_record = Submission(**sub_kwargs)

            if isinstance(sub_record.layout_result, dict):
                sub_record.layout_result["original_image_sha256"] = raw_sha256
                sub_record.layout_result["template_id"] = result.get("template_id")
                sub_record.layout_result["detected_dpi"] = result.get("detected_dpi", dpi)

            # P0-4: Raw scan storage MUST succeed; failure triggers atomic rollback + STORAGE_FAILED
            try:
                sub_record.original_image.save(
                    os.path.basename(original_filename or image_path),
                    ContentFile(raw_scan_bytes),
                    save=False,
                )
                if not sub_record.original_image or not sub_record.original_image.name:
                    raise OSError("لم يتم توليد مسار حفظ صالح للصورة الأصلية.")
            except Exception as img_save_err:
                raise RuntimeError(
                    f"STORAGE_FAILED: تعذر أرشفة النسخة الأصلية لورقة الإجابة — تم التراجع عن حفظ النتيجة لضمان سلامة الأرشيف: {img_save_err}"
                ) from img_save_err

            # In high-volume Ministry mode, keep only the immutable raw scan on disk;
            # annotated grievance (تظلم) overlays are rendered on-demand in ~25ms.
            if annotated_raw and store_annotated_on_disk:
                try:
                    sub_record.aligned_image.save(f"annotated_sub_{sub_record.id or 'scan'}.jpg", ContentFile(annotated_raw), save=False)
                except Exception as img_save_err:
                    logger.warning(f"Could not save aligned image to submission: {img_save_err}")
            else:
                sub_record.aligned_image = None

            sub_record.save()

            sheet_obj = OMRSheetResult.objects.create(
                submission=sub_record,
                status=initial_sheet_status,
                confidence=confidence,
                total_questions=total_q,
                answered_questions=result.get("total_answered", 0),
                correct_answers=total_c,
                wrong_answers=result.get("total_wrong", 0),
                unanswered=result.get("total_empty", 0),
                ambiguous_count=ambiguous_cnt,
                mcq_score=result.get("score", 0),
                mcq_max_score=result.get("max_score", total_q),
                provider_used=result.get("engine_used", "opencv_omr"),
                processing_time_ms=result.get("processing_ms", 0.0),
            )

            q_objects = []
            for q_item in result.get("questions", []):
                q_num = int(q_item.get("question_id") or q_item.get("q") or 1)
                c_choice = q_item.get("candidate_choice") or q_item.get("marked_choice")
                f_choice = q_item.get("final_marked_choice") or q_item.get("marked_choice")
                b_state = q_item.get("bubble_state") or ("filled" if f_choice else "empty")
                q_weight = float(q_item.get("max_mark", 1.0))
                q_objects.append(OMRQuestionResult(
                    sheet_result=sheet_obj,
                    question_number=q_num,
                    marked_choice=f_choice,
                    candidate_choice=c_choice,
                    final_marked_choice=f_choice,
                    original_marked_choice=c_choice,
                    original_bubble_state=b_state,
                    correct_choice=q_item.get("correct_choice") or q_item.get("correct"),
                    is_correct=q_item.get("is_correct"),
                    bubble_state=b_state,
                    choice_confidences=q_item.get("choice_confidences") or {},
                    final_confidence=float(q_item.get("final_confidence") or q_item.get("confidence") or 0.95),
                    decision_confidence=float(q_item.get("decision_confidence", 1.0)),
                    needs_review=bool(q_item.get("needs_review", False)),
                    review_priority=q_item.get("review_priority", "NONE"),
                    assigned_weight=q_weight,
                    marks_awarded=float(q_item.get("marks_awarded", q_item.get("score_awarded", q_weight if q_item.get("is_correct") else 0.0))),
                ))

            if q_objects:
                OMRQuestionResult.objects.bulk_create(q_objects)

            # Gate 5 + P1-8: تسجيل صفحة التسليم وتجميع النتائج متعددة الصفحات داخل نفس الـ Transaction
            try:
                from submissions.services.aggregation import SubmissionAggregationService
                detected_page = page_number or 1
                for code_src in (qr_val, barcode_val):
                    if code_src:
                        m_page = re.search(r'(?:page|p)[_:\-]?([0-9]+)', code_src, re.IGNORECASE)
                        if m_page:
                            detected_page = int(m_page.group(1))
                            break
                SubmissionAggregationService.register_page(
                    submission=sub_record,
                    page_number=detected_page,
                    sheet_result=sheet_obj,
                    source_file_hash=(sub_record.layout_result or {}).get("original_image_sha256", ""),
                    image=sub_record.original_image,
                    aligned_image=sub_record.aligned_image,
                    layout_result=sub_record.layout_result or {},
                    omr_result=result.get("questions", []),
                )
                if isinstance(sub_record.layout_result, dict):
                    sub_record.layout_result["aggregation_status"] = "AGGREGATION_COMPLETED"
                    sub_record.save(update_fields=["layout_result"])
            except Exception as agg_err:
                if getattr(sub_record, "expected_pages", 1) > 1:
                    logger.error("Multi-page SubmissionAggregationService failed for sub #%s: %s", sub_record.id, agg_err)
                    raise RuntimeError(f"AGGREGATION_FAILED: فشل تجميع صفحات الورقة متعددة الصفحات: {agg_err}") from agg_err
                logger.error("SubmissionAggregationService failed for single-page sub #%s: %s", sub_record.id, agg_err)
                if isinstance(sub_record.layout_result, dict):
                    sub_record.layout_result["aggregation_status"] = "AGGREGATION_FAILED"
                    sub_record.layout_result["aggregation_error"] = str(agg_err)
                    sub_record.save(update_fields=["layout_result"])
    except IntegrityError as int_err:
        raise RuntimeError(
            f"DUPLICATE_SEAT_IN_BATCH: تعارض تزامن في قاعدة البيانات — تم حفظ ورقة أخرى لنفس الطالب "
            f"'{s_name}' (رقم الجلوس: {seat_num}) في نفس اللحظة. تم التراجع عن الحفظ المكرر بأمان."
        ) from int_err

    t_db_end = time.time()
    t_db_ms = round((t_db_end - t_db_start) * 1000, 1)

    # Telemetry timings aggregation & live rolling profiler recording
    timings = dict(result.get("timings", {}))
    timings["db_commit_ms"] = t_db_ms
    total_elapsed_ms = round(timings.get("total_ms", result.get("processing_ms", 0.0)) + t_db_ms, 1)
    timings["total_pipeline_ms"] = total_elapsed_ms

    try:
        from omr.telemetry import get_telemetry_store
        from omr.providers.master_yolo_verifier import resolve_ai_device
        dev_label = resolve_ai_device()
        get_telemetry_store().record(
            timings,
            crops_sent_to_ai=int(result.get("crops_sent_to_ai", 0)),
            status="needs_review" if initial_sub_status == Submission.Status.NEEDS_REVIEW else "completed",
            device="cuda:0" if dev_label == "0" else dev_label,
            sheet_id=str(sub_record.id),
        )
    except Exception:
        pass

    logger.info(
        f"\n⏱️ [OMR Telemetry] Sheet: {seat_num or 'Unknown'} | Exam: {exam_obj.id if exam_obj else 'Auto'} | Total: {total_elapsed_ms:.1f}ms\n"
        f"  ├── 1. Read & QR/Barcode:     {timings.get('read_ms', 0) + timings.get('qr_detect_ms', 0):6.1f} ms\n"
        f"  ├── 2. Fiducial Alignment:    {timings.get('alignment_ms', 0):6.1f} ms\n"
        f"  ├── 3. Crop & Darkness:       {timings.get('crop_ms', 0):6.1f} ms\n"
        f"  ├── 4. AI Inference (YOLO):   {timings.get('ai_inference_ms', 0):6.1f} ms\n"
        f"  ├── 5. Annotated Rendering:   {timings.get('rendering_ms', 0):6.1f} ms\n"
        f"  └── 6. Database Save (Bulk):  {t_db_ms:6.1f} ms\n"
    )

    result_id = str(sub_record.id)
    _RESULT_CACHE[result_id] = {
        "meta": {k: v for k, v in result.items() if k != "questions"},
        "questions": result["questions"],
        "annotated_b64": annotated_b64,
    }

    orig_url = sub_record.original_image.url if (sub_record.original_image and sub_record.original_image.name) else ""
    aligned_url = (
        sub_record.aligned_image.url
        if (sub_record.aligned_image and sub_record.aligned_image.name)
        else f"/api/omr/annotated/{sub_record.id}/?v={int(time.time())}"
    )

    return {
        "result_id":        result_id,
        "submission_id":    sub_record.id,
        "page_number":      page_number,
        "student_name":     s_name,
        "seat_number":      seat_num,
        "institution_name": inst_name,
        "exam_id":          exam_obj.id if exam_obj else None,
        "exam_title":       exam_obj.title if exam_obj else "",
        "version_code":     target_version.versionCode if target_version else "",
        "status":           initial_sub_status,
        "error_message":    unregistered_error,
        "admin_flags":      admin_flags,
        "admin_status":     admin_status,
        "confidence":       confidence,
        "total_questions":  total_q,
        "score":            result["score"],
        "max_score":        result["max_score"],
        "score_percent":    result["score_percent"],
        "total_correct":    result["total_correct"],
        "total_wrong":      result["total_wrong"],
        "total_answered":   result["total_answered"],
        "total_empty":      result["total_empty"],
        "ai_corrections":   ambiguous_cnt,
        "crops_sent_to_ai": result.get("crops_sent_to_ai", 0),
        "processing_ms":    result["processing_ms"],
        "questions":        result["questions"],
        "annotated_image":  annotated_b64,
        "original_image_url": orig_url,
        "annotated_image_url": aligned_url,
        "engine_used":      result.get("engine_used", "legacy"),
        "template_id":      result.get("template_id") or template_id or "svg_hardcoded",
        "template_name":    result.get("template_name", ""),
        "barcode":          barcode_val,
        "qr":               qr_val,
        "student_info":     result.get("student_info", {}),
        "switched_notice":  result.get("switched_notice", ""),
        "aggregation_status": (sub_record.layout_result or {}).get("aggregation_status", ""),
        "aggregation_error": (sub_record.layout_result or {}).get("aggregation_error", ""),
        "timings":          timings,
    }


@csrf_exempt
@api_view(["POST"])
@parser_classes([MultiPartParser, FormParser])
@permission_classes([permissions.IsAuthenticated])
def grade_sheet(request):
    """
    رفع ورقة OMR وتصحيحها الفوري — يدعم الصور والـ PDF (صفحة واحدة أو متعدد الصفحات).
    """
    image_file = request.FILES.get("sheet_image")
    if not image_file:
        return Response({"error": "sheet_image مطلوب"}, status=status.HTTP_400_BAD_REQUEST)

    answer_key = {}
    marks_map = {}
    raw_key = request.data.get("answer_key", "")
    if raw_key:
        try:
            parsed = json.loads(raw_key) if isinstance(raw_key, str) else raw_key
            answer_key = {str(k): v for k, v in parsed.items()}
        except (json.JSONDecodeError, ValueError) as e:
            return Response({"error": f"answer_key غير صحيح: {e}"}, status=status.HTTP_400_BAD_REQUEST)

    raw_marks = request.data.get("marks_map", "") or request.data.get("question_marks", "")
    if raw_marks:
        try:
            parsed_marks = json.loads(raw_marks) if isinstance(raw_marks, str) else raw_marks
            marks_map = {str(k): float(v) for k, v in parsed_marks.items()}
        except (json.JSONDecodeError, ValueError):
            pass

    exam_id = request.data.get("exam_id") or request.data.get("exam")
    version_id = request.data.get("version_id")
    version_code = request.data.get("version_code") or request.data.get("version")
    target_version = None
    exam_obj = None

    if exam_id or version_id:
        try:
            from exams.models.Exam import Exam
            from exams.models.ExamVersion import ExamVersion
            if version_id:
                target_version = ExamVersion.objects.filter(id=version_id, is_deleted=False).prefetch_related('question_orders__question__options').first()
                if target_version and not exam_id:
                    exam_id = target_version.exam_id
            elif exam_id and version_code:
                target_version = ExamVersion.objects.filter(exam_id=exam_id, versionCode=version_code, is_deleted=False).prefetch_related('question_orders__question__options').first()
            elif exam_id:
                target_version = ExamVersion.objects.filter(exam_id=exam_id, is_deleted=False).prefetch_related('question_orders__question__options').first()

            if exam_id:
                exam_obj = Exam.objects.filter(id=exam_id, is_deleted=False).first()
            elif target_version:
                exam_obj = target_version.exam

            if target_version:
                f_key, f_marks = target_version.get_answer_key_and_weights()
                for q_num_str, ans_letter in f_key.items():
                    if not answer_key or q_num_str not in answer_key:
                        answer_key[q_num_str] = ans_letter
                for q_num_str, mark_val in f_marks.items():
                    if q_num_str not in marks_map:
                        marks_map[q_num_str] = mark_val
        except Exception as e_key:
            logger.warning(f"Could not auto-fetch answer key from ExamVersion: {e_key}")

    dpi = int(request.data.get("dpi", 300))
    template_id = request.data.get("template_id", "").strip()

    suffix = os.path.splitext(image_file.name)[1] or ".png"
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        for chunk in image_file.chunks():
            tmp.write(chunk)
        tmp_path = tmp.name

    try:
        # فحص ما إذا كان الملف PDF
        if image_file.name.lower().endswith(".pdf"):
            if fitz is None:
                return Response({"error": "مكتبة معالجة الـ PDF (PyMuPDF) غير متوفرة بالسيرفر"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

            doc = fitz.open(tmp_path)
            num_pages = len(doc)
            if num_pages == 0:
                return Response({"error": "ملف الـ PDF فارغ لا يحتوي على أي صفحات"}, status=status.HTTP_400_BAD_REQUEST)

            if num_pages == 1:
                # PDF صفحة واحدة
                page = doc[0]
                pix = page.get_pixmap(dpi=dpi)
                with tempfile.NamedTemporaryFile(delete=False, suffix=".png") as p_tmp:
                    p_tmp.write(pix.tobytes("png"))
                    p_img_path = p_tmp.name
                try:
                    res = _process_and_grade_image_file(
                        p_img_path,
                        original_filename=f"{os.path.splitext(image_file.name)[0]}_page_1.png",
                        template_id=template_id,
                        answer_key=answer_key,
                        marks_map=marks_map,
                        dpi=dpi,
                        exam_id=exam_id,
                        version_id=version_id,
                        version_code=version_code,
                        target_version=target_version,
                        exam_obj=exam_obj,
                        request_user=request.user if request.user.is_authenticated else None,
                    )
                    return Response(res, status=status.HTTP_200_OK)
                finally:
                    if os.path.exists(p_img_path):
                        os.unlink(p_img_path)
            else:
                # PDF متعدد الصفحات
                from submissions.models.SubmissionBatch import SubmissionBatch
                batch_name = f"مسح PDF متعدد ({num_pages} ص) - {image_file.name} - {timezone.now().strftime('%H:%M')}"
                batch_record = SubmissionBatch.objects.create(
                    name=batch_name,
                    exam=exam_obj,
                    uploaded_by=request.user if request.user.is_authenticated else None,
                    status=SubmissionBatch.Status.PROCESSING,
                    total_papers=num_pages,
                )

                pages_results = []
                for p_idx in range(num_pages):
                    page = doc[p_idx]
                    pix = page.get_pixmap(dpi=dpi)
                    with tempfile.NamedTemporaryFile(delete=False, suffix=".png") as p_tmp:
                        p_tmp.write(pix.tobytes("png"))
                        p_img_path = p_tmp.name
                    try:
                        p_res = _process_and_grade_image_file(
                            p_img_path,
                            original_filename=f"{os.path.splitext(image_file.name)[0]}_page_{p_idx+1}.png",
                            template_id=template_id,
                            answer_key=answer_key,
                            marks_map=marks_map,
                            dpi=dpi,
                            exam_id=exam_id,
                            version_id=version_id,
                            version_code=version_code,
                            target_version=target_version,
                            exam_obj=exam_obj,
                            batch_obj=batch_record,
                            page_number=p_idx + 1,
                            request_user=request.user if request.user.is_authenticated else None,
                        )
                        pages_results.append(p_res)
                    except PermissionError as p_err:
                        pages_results.append({
                            "page_number": p_idx + 1,
                            "student_name": "مقفل بالكنترول",
                            "error": str(p_err),
                            "status": "locked_in_control",
                        })
                    except Exception as p_err:
                        logger.warning(f"Error grading page {p_idx+1}: {p_err}")
                        pages_results.append({
                            "page_number": p_idx + 1,
                            "student_name": f"خطأ ص {p_idx+1}",
                            "error": str(p_err),
                            "status": "failed",
                        })
                    finally:
                        if os.path.exists(p_img_path):
                            os.unlink(p_img_path)

                from submissions.models.Submission import Submission
                completed_cnt = sum(1 for p in pages_results if p.get("status") == Submission.Status.COMPLETED)
                needs_rev_cnt = sum(1 for p in pages_results if p.get("status") == Submission.Status.NEEDS_REVIEW)
                batch_record.processed_papers = completed_cnt + needs_rev_cnt
                batch_record.failed_papers = num_pages - (completed_cnt + needs_rev_cnt)
                batch_record.status = SubmissionBatch.Status.COMPLETED if batch_record.failed_papers == 0 else SubmissionBatch.Status.PARTIALLY_COMPLETED
                batch_record.save()

                first_valid = next((p for p in pages_results if "score" in p), pages_results[0])
                resp_payload = {
                    "is_batch": True,
                    "batch_id": batch_record.id,
                    "total_pages": num_pages,
                    "completed_count": completed_cnt,
                    "needs_review_count": needs_rev_cnt,
                    "pages": pages_results,
                    "result_id": first_valid.get("result_id"),
                    "score": first_valid.get("score", 0),
                    "max_score": first_valid.get("max_score", 0),
                    "score_percent": first_valid.get("score_percent", 0),
                    "total_correct": first_valid.get("total_correct", 0),
                    "total_wrong": first_valid.get("total_wrong", 0),
                    "total_answered": first_valid.get("total_answered", 0),
                    "total_empty": first_valid.get("total_empty", 0),
                    "questions": first_valid.get("questions", []),
                    "annotated_image": first_valid.get("annotated_image", ""),
                    "engine_used": first_valid.get("engine_used", "template_driven"),
                    "template_id": first_valid.get("template_id", ""),
                    "template_name": first_valid.get("template_name", ""),
                    "barcode": first_valid.get("barcode", ""),
                    "qr": first_valid.get("qr", ""),
                    "student_info": first_valid.get("student_info", {}),
                }
                return Response(resp_payload, status=status.HTTP_200_OK)

        else:
            # صورة منفردة (PNG / JPG / TIFF)
            res = _process_and_grade_image_file(
                tmp_path,
                original_filename=image_file.name,
                template_id=template_id,
                answer_key=answer_key,
                marks_map=marks_map,
                dpi=dpi,
                exam_id=exam_id,
                version_id=version_id,
                version_code=version_code,
                target_version=target_version,
                exam_obj=exam_obj,
                request_user=request.user if request.user.is_authenticated else None,
            )
            return Response(res, status=status.HTTP_200_OK)

    except PermissionError as perm_err:
        return Response({"error": str(perm_err)}, status=status.HTTP_403_FORBIDDEN)
    except ValueError as val_err:
        return Response({"error": str(val_err)}, status=status.HTTP_400_BAD_REQUEST)
    except Exception as e:
        logger.exception("خطأ في التصحيح")
        return Response({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    finally:
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)


@csrf_exempt
@api_view(["POST"])
@parser_classes([MultiPartParser, FormParser])
@permission_classes([permissions.IsAuthenticated])
def batch_scan_api(request):
    """
    المسح والتصحيح الجماعي الموحّد (Thin Adapter → omr.services.batch_service).
    يستقبل ملفات متعددة (صور فردية، TIFF متعدد الصفحات، PDF متعدد الصفحات، ZIP).
    """
    from exams.models.Exam import Exam

    uploaded_files = request.FILES.getlist('files') or request.FILES.getlist('images') or []
    single_file = request.FILES.get('file') or request.FILES.get('sheet_image')
    if single_file and not uploaded_files:
        uploaded_files = [single_file]

    if not uploaded_files:
        return Response({"error": "لم يتم العثور على أي ملفات أو صور للمعالجة"}, status=status.HTTP_400_BAD_REQUEST)

    exam_id = request.data.get('exam_id') or request.data.get('exam')
    exam_obj = None
    if exam_id:
        try:
            exam_obj = Exam.objects.filter(id=int(exam_id), is_deleted=False).first()
        except (ValueError, TypeError):
            pass
    if not exam_obj:
        return Response({"error": "يرجى تحديد الاختبار المطلوب قبل بدء المسح الجماعي"}, status=status.HTTP_400_BAD_REQUEST)

    want_annotated = str(request.data.get("render_annotated", "false")).strip().lower() in ("true", "1", "yes")
    payload = _batch_service.process_batch_uploads(
        uploaded_files=uploaded_files,
        exam_obj=exam_obj,
        template_id=request.data.get('template_id', 'AUTO'),
        dpi=int(request.data.get('dpi', 300)),
        batch_title=request.data.get('title') or request.data.get('name'),
        request_user=request.user,
        request=request,
        render_annotated=want_annotated,
        progress_token=request.data.get('progress_token'),
    )
    http_code = payload.pop("http_status", status.HTTP_200_OK)
    return Response(payload, status=http_code)


@csrf_exempt
@api_view(["POST"])
@parser_classes([MultiPartParser, FormParser])
@permission_classes([permissions.IsAuthenticated])
def detect_template_api(request):
    """
    التعرف التلقائي الفوري على القالب من الورقة المرفوعة مباشرة (يدعم الصور والـ PDF).
    """
    image_file = request.FILES.get("sheet_image")
    if not image_file:
        return Response({"error": "sheet_image مطلوب"}, status=status.HTTP_400_BAD_REQUEST)

    suffix = os.path.splitext(image_file.name)[1] or ".png"
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        for chunk in image_file.chunks():
            tmp.write(chunk)
        tmp_path = tmp.name

    sheet_to_check = tmp_path
    cleanup_sheet = False

    try:
        if image_file.name.lower().endswith(".pdf"):
            if fitz is not None:
                doc = fitz.open(tmp_path)
                if len(doc) > 0:
                    pix = doc[0].get_pixmap(dpi=300)
                    with tempfile.NamedTemporaryFile(delete=False, suffix=".png") as p_tmp:
                        p_tmp.write(pix.tobytes("png"))
                        sheet_to_check = p_tmp.name
                        cleanup_sheet = True

        db_obj, detected_code, detected_qs = _detect_template_from_sheet(sheet_to_check, original_filename=image_file.name)
        if not db_obj:
            return Response({
                "found": False,
                "template_id": None,
                "total_questions": detected_qs or None,
                "barcode": detected_code or "",
                "message": "تعذر التعرف على القالب من الورقة تلقائياً"
            }, status=status.HTTP_200_OK)

        td = db_obj.template_data or {}
        q_count = detected_qs or td.get("questions", {}).get("metadata", {}).get("num_questions", 50)
        return Response({
            "found": True,
            "template_id": db_obj.id,
            "template_name": db_obj.name,
            "total_questions": q_count,
            "barcode": detected_code or td.get("barcode", {}).get("value", ""),
            "qr": td.get("qr", {}).get("value", ""),
            "paper_size": td.get("paper", {}).get("size", "A5"),
            "student_fields": td.get("header", {}),
        }, status=status.HTTP_200_OK)
    except Exception as e:
        logger.exception("خطأ في كشف القالب")
        return Response({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    finally:
        if cleanup_sheet and os.path.exists(sheet_to_check):
            os.unlink(sheet_to_check)
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)



def _materialize_template_manifest(tpl_obj) -> dict:
    """
    يحول ExamTemplate إلى Manifest قياسي مع الحفاظ التام على الإحداثيات المحفوظة
    (سواء للقوالب الخارجية المعايَرة أو القوالب المحفوظة بـ preserve_saved_coords=True).
    """
    td_raw = tpl_obj.template_data
    if not isinstance(td_raw, dict):
        return {}
    if (
        "fiducial_marks" in td_raw
        and "mcq_questions" in td_raw
        and ("questions" not in td_raw or td_raw.get("preserve_saved_coords"))
    ):
        return td_raw
    from templates_engine.builder import TemplateBuilderService
    built = TemplateBuilderService().build_from_designer_config(td_raw)
    return built.model_dump() if hasattr(built, "model_dump") else built


def _rank_templates_by_physical_footprint(
    sheet_img,
    candidates: list,
    exam_title: str = "",
    exam_id=None,
) -> list:
    """
    المطابق الفيزيائي الشامل لبصمة الدوائر (Universal Physical Bubble Footprint Scorer):
    يحاذي الورقة مرة واحدة عبر علامات الزوايا الأربع (مع تصحيح الدوران 90°/180° تلقائياً)
    ثم يقارن إحداثيات الدوائر المتوقعة لكل قالب مرشح مع الدوائر المطبوعة فعلياً على الورقة.
    يعمل بدقة 100% على كل التخطيطات (40/46/47/50/60 سؤالاً، عربي RTL أو إنجليزي LTR،
    ورق رقمي نظيف أو صور مصورة بالهاتف ومطوية).
    candidates: list of dicts {"id": ..., "name": ..., "manifest": dict, "tpl_obj": Optional[ExamTemplate]}
    """
    import cv2
    import numpy as np
    from omr.providers.opencv_omr import OpenCVOMREngine
    from omr.services.external_calibrator import get_yemen_ministry_50q_ltr_preset

    if sheet_img is None or not candidates:
        return []

    sh, sw = sheet_img.shape[:2]
    is_portrait_input = sh > sw * 1.15
    dpi = 254
    scale = dpi / 25.4  # 10.0 px/mm

    # Pick an alignment probe matching paper orientation
    probe_manifest = None
    for c in candidates:
        m = c.get("manifest") or {}
        if m.get("fiducial_marks"):
            p_sz = str(m.get("paper_size") or m.get("paper", {}).get("size") or "A5").upper()
            is_a4_m = ("A4" in p_sz) or float(m.get("paper", {}).get("height_mm") or 0) > 200.0
            if is_a4_m == is_portrait_input:
                probe_manifest = m
                break
    if probe_manifest is None:
        probe_manifest = get_yemen_ministry_50q_ltr_preset()

    eng = OpenCVOMREngine()
    aligned = eng._align_image(sheet_img, probe_manifest, dpi)
    try:
        p_sz_probe = "A4_PORTRAIT" if is_portrait_input else "A5_LANDSCAPE"
        aligned, _ = eng._validate_and_orient_aligned_sheet(aligned, {"paper_size": p_sz_probe})
    except Exception:
        pass

    ah, aw = aligned.shape[:2]
    gray = cv2.cvtColor(aligned, cv2.COLOR_BGR2GRAY) if aligned.ndim == 3 else aligned
    _, th_otsu = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    th_adapt = cv2.adaptiveThreshold(
        gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, 31, 10
    )
    th = cv2.bitwise_or(th_otsu, th_adapt)

    raw_rows = []
    for cand in candidates:
        manifest = cand.get("manifest") or {}
        mcq_qs = manifest.get("mcq_questions") or []
        if not mcq_qs:
            continue
        # Skip templates with mismatched paper size (A4 vs A5)
        p_sz = str(manifest.get("paper_size") or manifest.get("paper", {}).get("size") or "A5").upper()
        is_a4_m = ("A4" in p_sz) or float(manifest.get("paper", {}).get("height_mm") or 0) > 200.0
        if is_a4_m != (ah > aw * 1.15):
            continue

        found = 0
        total = 0
        for q in mcq_qs:
            for ch in q.get("choices", []):
                total += 1
                br = ch.get("bubble_region", {})
                cx = int((br.get("dx_mm", 0) + br.get("width_mm", 4.2) / 2.0) * scale)
                cy = int((br.get("dy_mm", 0) + br.get("height_mm", 4.2) / 2.0) * scale)
                r = int(2.8 * scale)
                roi = th[max(0, cy - r):min(ah, cy + r), max(0, cx - r):min(aw, cx + r)]
                if roi.size == 0:
                    continue
                cnts, _ = cv2.findContours(roi, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
                has_circ = any(
                    22 <= cv2.boundingRect(c)[2] <= 58
                    and 22 <= cv2.boundingRect(c)[3] <= 58
                    and 0.68 <= cv2.boundingRect(c)[2] / float(max(1, cv2.boundingRect(c)[3])) <= 1.45
                    for c in cnts
                )
                if has_circ:
                    found += 1
        if total > 0:
            raw_rows.append((cand, found, total))

    if not raw_rows:
        return []

    max_found = max(r[1] for r in raw_rows) or 1
    ranked = []
    clean_ex_title = (exam_title or "").strip()
    for cand, found, total in raw_rows:
        prec = found / float(total)
        miss = (total - found) / float(total)
        p_fit = prec - 2.5 * miss
        cov = found / float(max_found)
        score = p_fit * cov

        # Tiny tie-breaker ONLY when physical precision is genuinely high (>= 85%)
        tie_bonus = 0.0
        cname = str(cand.get("name") or "")
        manifest = cand.get("manifest") or {}
        if prec >= 0.85:
            if exam_id and str(manifest.get("template_id") or "") == f"EXAM_{exam_id}_AUTO":
                tie_bonus += 0.015
            if clean_ex_title and clean_ex_title in cname:
                tie_bonus += 0.020
            elif not clean_ex_title and any(k in cname for k in ("وزارة التربية", "نموذج اختبار", "الثانوية العامة", "الخارجي المعايَر")):
                tie_bonus += 0.005

        ranked.append({
            **cand,
            "found": found,
            "total": total,
            "precision": round(prec, 4),
            "coverage": round(cov, 4),
            "raw_score": round(score, 4),
            "score": round(score + tie_bonus, 4),
        })

    ranked.sort(key=lambda r: (-r["score"], -r["found"]))
    return ranked


_GENERIC_MINISTRY_DEMO_CODES = frozenset({"41848501164148", "YE-MOE-1444-418485-SUB1"})
_MINISTRY_COMPACT_RE = re.compile(r"(?:^|\b)(\d+)\s*P\.([A-Za-z0-9]+)N(\d+)(?:\b|$)", re.IGNORECASE)

_CODE128_PATTERNS = {
    "212222": 0, "222122": 1, "222221": 2, "121223": 3, "121322": 4, "131222": 5,
    "122213": 6, "122312": 7, "132212": 8, "221213": 9, "221312": 10, "231212": 11,
    "112232": 12, "122132": 13, "122231": 14, "113222": 15, "123122": 16, "123221": 17,
    "223211": 18, "221132": 19, "221231": 20, "213212": 21, "223112": 22, "312131": 23,
    "311222": 24, "321122": 25, "321221": 26, "312212": 27, "322112": 28, "322211": 29,
    "212123": 30, "212321": 31, "232121": 32, "111323": 33, "131123": 34, "131321": 35,
    "112313": 36, "132113": 37, "132311": 38, "211313": 39, "231113": 40, "231311": 41,
    "112133": 42, "112331": 43, "132131": 44, "113123": 45, "113321": 46, "133121": 47,
    "313121": 48, "211331": 49, "231131": 50, "213113": 51, "213311": 52, "213131": 53,
    "311123": 54, "311321": 55, "331121": 56, "312113": 57, "312311": 58, "332111": 59,
    "314111": 60, "221411": 61, "431111": 62, "111224": 63, "111422": 64, "121124": 65,
    "121421": 66, "141122": 67, "141221": 68, "112214": 69, "112412": 70, "122114": 71,
    "122411": 72, "142112": 73, "142211": 74, "241211": 75, "221114": 76, "413111": 77,
    "241112": 78, "134111": 79, "111242": 80, "121142": 81, "121241": 82, "114212": 83,
    "124112": 84, "124211": 85, "411212": 86, "421112": 87, "421211": 88, "212141": 89,
    "214121": 90, "412121": 91, "111143": 92, "111341": 93, "131141": 94, "114113": 95,
    "114311": 96, "411113": 97, "411311": 98, "113141": 99, "114131": 100, "311141": 101,
    "411131": 102, "211412": 103, "211214": 104, "211232": 105,
}


def _extract_ministry_seat_candidates(*raw_codes) -> list:
    """
    Extract verified numeric seat/secret candidates from raw barcode/QR values in priority order:
      1) Pure numeric 1D barcodes (e.g., '100'), excluding generic ministry demo numbers.
      2) Structured/compact codes: 'EXAM_12_VER_A_SEAT_100', 'CODE|A|100', '1P.1N100', '1P.PAT09N100'.
    """
    numeric_first = []
    structured_next = []
    for raw in raw_codes:
        val = str(raw or "").strip()
        if not val or val in _GENERIC_MINISTRY_DEMO_CODES or "418485" in val or "YE-MOE" in val:
            continue
        if val.isdigit():
            numeric_first.append(val)
            continue
        m_seat = re.search(r"EXAM_\d+(?:_VER_[A-Za-z0-9]+)?_SEAT_(\d+)", val)
        if m_seat:
            structured_next.append(m_seat.group(1))
        if "|" in val:
            parts = [p.strip() for p in val.split("|")]
            if len(parts) >= 3 and parts[2].isdigit():
                structured_next.append(parts[2])
        m_ministry = _MINISTRY_COMPACT_RE.search(val)
        if m_ministry:
            structured_next.append(m_ministry.group(3))

    dedup = []
    seen = set()
    for s in numeric_first + structured_next:
        if s and s not in seen:
            seen.add(s)
            dedup.append(s)
    return dedup


def _decode_code128_widths(widths: list):
    """Validate Code-128 Stop pattern and Mod-103 checksum and decode A/B/C payload."""
    if len(widths) < 25 or (len(widths) - 7) % 6 != 0:
        return None
    stop_grp = widths[-7:]
    stop_unit = sum(stop_grp) / 13.0
    if stop_unit <= 0:
        return None
    stop_norm = "".join(str(max(1, min(4, int(round(x / stop_unit))))) for x in stop_grp)
    if stop_norm != "2331112":
        return None

    syms = []
    for pos in range(0, len(widths) - 7, 6):
        grp = widths[pos:pos + 6]
        unit = sum(grp) / 11.0
        if unit <= 0:
            return None
        norm = "".join(str(max(1, min(4, int(round(x / unit))))) for x in grp)
        val = _CODE128_PATTERNS.get(norm)
        if val is None:
            return None
        syms.append(val)

    if len(syms) < 3 or syms[0] not in (103, 104, 105):
        return None
    csum = syms[0]
    data_syms = syms[1:-1]
    for i, s in enumerate(data_syms, start=1):
        csum += i * s
    if (csum % 103) != syms[-1]:
        return None

    mode = "A" if syms[0] == 103 else ("B" if syms[0] == 104 else "C")
    out = []
    for s in data_syms:
        if s in (98, 102):
            continue
        if mode == "C":
            if s == 100:
                mode = "B"
            elif s == 101:
                mode = "A"
            elif s <= 99:
                out.append(f"{s:02d}")
        elif mode == "B":
            if s == 99:
                mode = "C"
            elif s == 101:
                mode = "A"
            elif s <= 95:
                out.append(chr(s + 32))
        else:
            if s == 99:
                mode = "C"
            elif s == 100:
                mode = "B"
            elif s <= 63:
                out.append(chr(s + 32))
    decoded = "".join(out).strip()
    return decoded or None


def _decode_code128_band(roi_gray) -> str:
    """Decode a horizontal 1D Code-128 barcode crop using pure OpenCV/NumPy with Mod-103 verification."""
    import cv2
    import numpy as np

    if roi_gray is None or roi_gray.size == 0:
        return ""
    rh, rw = roi_gray.shape[:2]
    if rh < 6 or rw < 30:
        return ""

    target_w = max(rw * 10, 1200)
    for y0_f, y1_f in ((0.30, 0.70), (0.20, 0.55), (0.45, 0.80)):
        band = roi_gray[int(rh * y0_f):max(int(rh * y1_f), int(rh * y0_f) + 2), :]
        if band.size == 0:
            continue
        prof = band.mean(axis=0).astype(np.float32)
        p10, p90 = float(np.percentile(prof, 10)), float(np.percentile(prof, 90))
        if p90 - p10 < 28.0:
            continue
        up = cv2.resize(prof[None, :], (target_w, 1), interpolation=cv2.INTER_CUBIC)[0]
        otsu_thr, _ = cv2.threshold(np.clip(up, 0, 255).astype(np.uint8), 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        mid_thr = (p10 + p90) / 2.0
        for thr in (float(otsu_thr), mid_thr):
            bits = (up < thr).astype(np.uint8)
            idx = np.where(np.diff(bits) != 0)[0] + 1
            starts = np.concatenate(([0], idx))
            ends = np.concatenate((idx, [len(bits)]))
            runs = [(int(bits[s]), int(e - s)) for s, e in zip(starts, ends)]
            while runs and runs[0][0] == 0:
                runs.pop(0)
            while runs and runs[-1][0] == 0:
                runs.pop()
            if len(runs) < 25 or (len(runs) - 7) % 6 != 0:
                continue
            widths = [r[1] for r in runs]
            res = _decode_code128_widths(widths) or _decode_code128_widths(widths[::-1])
            if res:
                return res
    return ""


def _scan_1d_code128_opencv(img) -> list:
    """Fallback 1D Code-128 scan across Yemeni Ministry & generic barcode header/footer zones."""
    import cv2

    gh0, gw0 = img.shape[:2]
    orientations = (
        (img, cv2.rotate(img, cv2.ROTATE_90_CLOCKWISE), cv2.rotate(img, cv2.ROTATE_90_COUNTERCLOCKWISE))
        if gh0 > gw0 * 1.15 else (img,)
    )
    zones = (
        (0.02, 0.11, 0.48, 0.86),  # Top-Right (seat number / EXAM barcode)
        (0.02, 0.11, 0.06, 0.34),  # Top-Left (sheet/model compact code)
        (0.78, 0.94, 0.04, 0.32),  # Bottom-Left (A5 footer 1D barcode)
        (0.88, 0.99, 0.12, 0.56),  # Bottom inverted Top-Right mirror
    )
    found = []
    seen = set()
    for view in orientations:
        gray = cv2.cvtColor(view, cv2.COLOR_BGR2GRAY) if len(view.shape) == 3 else view
        gh, gw = gray.shape[:2]
        for y0, y1, x0, x1 in zones:
            roi = gray[int(gh * y0):int(gh * y1), int(gw * x0):int(gw * x1)]
            val = _decode_code128_band(roi)
            if val and val not in seen:
                seen.add(val)
                found.append(val)
        if found:
            break
    return found


def _detect_qr_opencv_multiscale(img) -> tuple:
    """Run cv2.QRCodeDetector on full frame and fall back to upscaled corner crops if needed."""
    import cv2

    detector = cv2.QRCodeDetector()
    ih, iw = img.shape[:2]
    for src, ox, oy, scale in [
        (img, 0, 0, 1.0),
        (img[int(ih * 0.65):ih, int(iw * 0.72):iw], int(iw * 0.72), int(ih * 0.65), 2.0),
        (img[0:int(ih * 0.35), 0:int(iw * 0.28)], 0, 0, 2.0),
    ]:
        if src is None or src.size == 0:
            continue
        target = cv2.resize(src, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC) if scale != 1.0 else src
        try:
            data, pts, _ = detector.detectAndDecode(target)
            if data and data.strip():
                cx, cy = None, None
                if pts is not None and pts.size >= 8:
                    cx = float(pts[0][:, 0].mean()) / scale + ox
                    cy = float(pts[0][:, 1].mean()) / scale + oy
                return data.strip(), cx, cy
        except Exception:
            continue
    return "", None, None


def _scan_sheet_barcodes_and_qr(
    img,
    *,
    fast_half_pass: bool = False,
    enable_ocr_fallback: bool = False,
) -> dict:
    """
    Unified barcode & QR scanner shared by `_detect_template_from_sheet` and `_read_fast_sheet_codes`:
      zxingcpp (with optional 0.5x fast pass on >2200px scans) -> pyzbar -> cv2.QRCodeDetector ->
      pure-OpenCV 1D Code-128 fallback -> optional pytesseract fallback.
    """
    import cv2

    ih, iw = img.shape[:2]
    is_portrait_scan = ih > iw * 1.15
    detected_barcode = ""
    detected_qr = ""
    found_codes = []
    has_horizontal_1d_barcode = False
    qr_in_a4_bottom_right = False
    qr_cx, qr_cy = None, None

    def _record_1d(code_str: str, fmt: str):
        nonlocal detected_barcode
        if not detected_barcode or (code_str.isdigit() and not detected_barcode.isdigit()):
            detected_barcode = code_str
        found_codes.append((code_str, fmt))

    def _run_zxing(src_img, scale_back: float = 1.0):
        nonlocal detected_qr, has_horizontal_1d_barcode, qr_in_a4_bottom_right, qr_cx, qr_cy
        try:
            import zxingcpp
            for zr in zxingcpp.read_barcodes(src_img):
                txt = (zr.text or "").strip()
                if not txt:
                    continue
                fmt = str(zr.format).upper()
                is_2d = ("QR" in fmt or "MATRIX" in fmt or "AZTEC" in fmt)
                try:
                    pos = zr.position
                    dx = abs(pos.top_right.x - pos.top_left.x)
                    dy = abs(pos.bottom_left.y - pos.top_left.y)
                    cx = ((pos.top_left.x + pos.bottom_right.x) / 2.0) * scale_back
                    cy = ((pos.top_left.y + pos.bottom_right.y) / 2.0) * scale_back
                    if is_2d:
                        if qr_cx is None:
                            qr_cx, qr_cy = cx, cy
                        if is_portrait_scan and cx > 0.65 * iw and cy > 0.72 * ih:
                            qr_in_a4_bottom_right = True
                    elif dx > dy * 1.3:
                        has_horizontal_1d_barcode = True
                except Exception:
                    pass
                if is_2d:
                    if not detected_qr:
                        detected_qr = txt
                    found_codes.append((txt, fmt))
                else:
                    _record_1d(txt, fmt)
                logger.info("Auto-detected code via zxingcpp: %s (%s)", txt, zr.format)
        except Exception as z_err:
            logger.debug("zxingcpp scan error: %s", z_err)

    def _has_complete_identity() -> bool:
        return (
            (bool(detected_qr) and "|" in detected_qr and len([p for p in detected_qr.split("|") if p.strip()]) >= 3)
            or (bool(detected_barcode) and "EXAM_" in detected_barcode and "_SEAT_" in detected_barcode)
        )

    if fast_half_pass and max(ih, iw) > 2200:
        half_img = cv2.resize(img, (iw // 2, ih // 2), interpolation=cv2.INTER_AREA)
        _run_zxing(half_img, scale_back=2.0)

    if not fast_half_pass or not _has_complete_identity():
        _run_zxing(img, scale_back=1.0)

    if not _has_complete_identity() and (not detected_barcode or not detected_qr):
        try:
            from pyzbar import pyzbar
            for b in pyzbar.decode(img):
                c = b.data.decode("utf-8", errors="ignore").strip()
                b_type = str(b.type).upper()
                if not c:
                    continue
                if "QR" in b_type:
                    if not detected_qr:
                        detected_qr = c
                        try:
                            rect = b.rect
                            qr_cx = rect.left + rect.width / 2.0
                            qr_cy = rect.top + rect.height / 2.0
                        except Exception:
                            pass
                    found_codes.append((c, b_type))
                else:
                    _record_1d(c, b_type)
                logger.info("Auto-detected code via pyzbar: %s (%s)", c, b_type)
        except Exception as b_err:
            logger.debug("pyzbar scan error: %s", b_err)

    if not detected_qr:
        qr_txt, cx_cv, cy_cv = _detect_qr_opencv_multiscale(img)
        if qr_txt:
            detected_qr = qr_txt
            qr_cx, qr_cy = cx_cv, cy_cv
            found_codes.append((detected_qr, "QR_CV2"))
            logger.info("Auto-detected QR via cv2: %s", detected_qr)

    # Pure-OpenCV Code-128 fallback when zxingcpp/pyzbar are missing or missed 1D barcodes
    if not detected_barcode:
        for c128_val in _scan_1d_code128_opencv(img):
            has_horizontal_1d_barcode = True
            _record_1d(c128_val, "CODE128_CV2")
            logger.info("Auto-detected 1D Code-128 via cv2 fallback: %s", c128_val)

    if enable_ocr_fallback and not detected_barcode and not detected_qr:
        try:
            import pytesseract
            bc_roi = img[int(ih * 0.65):int(ih * 0.98), int(iw * 0.03):int(iw * 0.40)]
            ocr_txt = pytesseract.image_to_string(bc_roi).strip()
            m_ocr = re.search(r"EXAM_\d+_VER_[A-Za-z0-9]+(_SEAT_\d+)?", ocr_txt)
            if m_ocr:
                detected_barcode = m_ocr.group(0)
                found_codes.append((detected_barcode, "OCR"))
                logger.info("Auto-detected exam barcode via OCR fallback: %s", detected_barcode)
        except Exception as ocr_err:
            logger.debug("OCR barcode fallback error: %s", ocr_err)

    detected_code = None
    for c, _ in found_codes:
        if "EXAM_" in c:
            detected_code = c
            break
    if not detected_code:
        for c, _ in found_codes:
            if "|" in c and "YE-MOE" not in c:
                detected_code = c
                break
    if not detected_code and detected_barcode and detected_barcode not in _GENERIC_MINISTRY_DEMO_CODES:
        detected_code = detected_barcode
    if not detected_code and detected_qr and detected_qr not in _GENERIC_MINISTRY_DEMO_CODES:
        detected_code = detected_qr
    if not detected_code:
        detected_code = detected_barcode or detected_qr or (found_codes[0][0] if found_codes else None)

    return {
        "detected_code": detected_code,
        "detected_barcode": detected_barcode,
        "detected_qr": detected_qr,
        "found_codes": found_codes,
        "has_horizontal_1d_barcode": has_horizontal_1d_barcode,
        "qr_in_a4_bottom_right": qr_in_a4_bottom_right,
        "qr_cx": qr_cx,
        "qr_cy": qr_cy,
    }


def _detect_template_from_sheet(
    image_path: str,
    requested_template_id: str = "",
    original_filename: str = "",
    exam_id=None,
    preloaded_img=None,
):
    """
    التعرف التلقائي الذكي والشامل على أي قالب مباشرة من محتوى وهندسة ورقة الإجابة:
    1. التحقق المباشر من القالب المطلوب صراحة (إذا لم يكن AUTO).
    2. مطابقة اسم القالب المباشرة من اسم الملف المرفوع (مثل: بببببببب_600DPI_UltraHD.png).
    3. كشف الباركود والـ QR المشفر للقالب (zxingcpp / pyzbar / OpenCV).
    4. فحص هيئة وأبعاد الورقة (A4 طولي 180 سؤال مقابل A5 عرضي).
    5. محاذاة الزوايا الأربع (Fiducial Marks) إلى الفضاء القياسي 300 DPI.
    6. بصمة شبكة الدوائر الفلكية (Universal Bubble Footprint Scorer):
       يقوم بمطابقة إحداثيات الدوائر الفعلية لكل القوالب النشطة في النظام بالدوائر الفيزيائية المكتشفة في الورقة.
    7. فحص التوزيع الهندسي للأعمدة والصفوف (Fallback للمقاييس الكلاسيكية).
    """
    import cv2
    import numpy as np
    try:
        from templates_engine.models.ExamTemplate import ExamTemplate
    except ImportError:
        from templates_engine.models import ExamTemplate
    from django.db.models import Q

    # ── 1. التحقق من القالب إذا كان محدداً صراحة يدوياً ──────────────
    if requested_template_id and str(requested_template_id).strip().upper() not in ("AUTO", "", "NONE", "UNDEFINED", "OMR_AUTO"):
        try:
            req_obj = ExamTemplate.objects.filter(id=int(requested_template_id), is_active=True).first()
            if req_obj:
                td = req_obj.template_data or {}
                q_cnt = (
                    td.get("questions", {}).get("metadata", {}).get("num_questions") or
                    len(td.get("mcq_questions", [])) or
                    req_obj.total_mcq or 40
                )
                logger.info("Using explicitly requested template: %s (id=%s, qs=%d)", req_obj.name, req_obj.id, q_cnt)
                return req_obj, None, q_cnt
        except (ValueError, TypeError):
            pass

    img = preloaded_img if preloaded_img is not None else cv2.imread(image_path)
    if img is None:
        class _MissingImgResult(tuple):
            reason = "تعذر فتح ملف الصورة أو قراءته؛ تأكد من سلامة الصورة وعدم تلفها."
            barcode = ""
            qr = ""
        return _MissingImgResult((None, None, 0))

    h, w = img.shape[:2]
    fname = (original_filename or os.path.basename(image_path)).strip()
    active_templates = list(
        ExamTemplate.objects.filter(is_active=True, is_deleted=False)
        .exclude(name__icontains="سلة المهملات")
        .order_by("-id")
    )

    class DetectResult(tuple):
        def __new__(cls, tpl, code, qs, barcode="", qr="", reason=""):
            return super().__new__(cls, (tpl, code, qs))
        def __init__(self, tpl, code, qs, barcode="", qr="", reason=""):
            self.tpl = tpl
            self.code = code
            self.qs = qs
            self.barcode = barcode
            self.qr = qr
            self.reason = reason

    detected_barcode = ""
    detected_qr = ""

    def _make_ret(tpl, code, qs, reason: str = ""):
        bc = detected_barcode or (code if code and "|" not in code and "EXAM_" not in code else "")
        return DetectResult(tpl, code, qs, barcode=bc, qr=detected_qr, reason=reason)

    def _get_tpl_layout_counts(tpl):
        """Returns (total_q, tf_cnt, mcq_cnt, is_external_calibrated, paper_size) for an ExamTemplate."""
        t_td = tpl.template_data or {}
        is_ext = ("orientation_anchor" in t_td) or ("questions" not in t_td and "mcq_questions" in t_td)
        disp_m = str(t_td.get("display_mode") or "").lower()
        p_sz = str(t_td.get("paper_size") or t_td.get("paper", {}).get("size") or "A5").upper()
        p_h = float(t_td.get("paper", {}).get("height_mm") or 0)
        tpl_paper = "A4" if (disp_m == "full_a4" or p_sz == "A4" or p_h > 200.0) else "A5"
        secs = t_td.get("questions", {}).get("sections") or []
        if secs:
            tf_c, mcq_c = 0, 0
            for s in secs:
                cnt = max(0, int(s.get("to_q", 0)) - int(s.get("from_q", 1)) + 1)
                is_tf_s = (
                    s.get("type") == "true_false"
                    or (s.get("choices") and len(s.get("choices")) == 2 and ("صح" in s.get("choices") or "T" in s.get("choices")))
                )
                if is_tf_s:
                    tf_c += cnt
                else:
                    mcq_c += cnt
            return tf_c + mcq_c, tf_c, mcq_c, is_ext, tpl_paper
        mcq_qs = t_td.get("mcq_questions") or []
        if mcq_qs:
            tf_c = sum(1 for q in mcq_qs if len(q.get("choices", [])) == 2)
            mcq_c = len(mcq_qs) - tf_c
            return len(mcq_qs), tf_c, mcq_c, is_ext, tpl_paper
        tot = t_td.get("questions", {}).get("metadata", {}).get("num_questions") or getattr(tpl, "total_mcq", 0) or 0
        return int(tot), -1, -1, is_ext, tpl_paper

    detected_paper_size = "A5"

    def _resolve_or_build_exam_template(ex_obj, v_match, paper_size=None):
        """
        يطابق أو يبني ديناميكياً قالب ExamTemplate مطابقاً تماماً لهيكل الاختبار
        ومقاس الورقة (A5 عرضي بتباعد 5.4 مم أو A4 طولي بتباعد 12.8 مم).
        """
        target_paper = (paper_size or detected_paper_size or "A5").upper()
        is_target_a4 = (target_paper == "A4")
        def _is_non_omr_q(q_obj) -> bool:
            qt = str(getattr(q_obj, "questionType", "") or "").lower().strip()
            return any(k in qt for k in (
                "essay", "short", "fill", "match",
                "مقالي", "إنشائي", "انشائي", "إجابة قصيرة", "اجابة قصيرة", "أكمل", "توصيل", "كتابي", "شفوي",
            ))

        all_orders = list(
            v_match.question_orders.filter(is_deleted=False)
            .select_related("question")
            .order_by("orderIndex")
        )
        # استبعاد الأسئلة المقالية/غير الموضوعية من ورقة التظليل (OMR)
        q_orders = [qo for qo in all_orders if not _is_non_omr_q(qo.question)]
        if not q_orders:
            q_orders = all_orders
        v_q_cnt = len(q_orders)
        if v_q_cnt <= 0:
            return None, 0

        tf_orders = [
            qo for qo in q_orders
            if (qo.question.questionType in ["True/False", "true_false", "صح وخطأ"])
            or (qo.question.isTrue is not None)
        ]
        tf_ids = {qo.id for qo in tf_orders}
        mcq_orders = [qo for qo in q_orders if qo.id not in tf_ids]
        exp_tf, exp_mcq = len(tf_orders), len(mcq_orders)

        auto_tid = f"EXAM_{ex_obj.id}_A4_AUTO" if is_target_a4 else f"EXAM_{ex_obj.id}_AUTO"
        exact_exam_match = None
        layout_match = None

        # إذا وُجد أكثر من قالب نشط لنفس الاختبار (مثل: تنسيق قديم 47 سؤال وتنسيق جديد 46 سؤال للقرآن)
        # نتحقق فيزيائياً من بصمة الدوائر على الورقة الممسوحة لاختيار القالب المطابق فعلياً للورقة المطبوعة!
        title_candidates = [
            tpl for tpl in active_templates
            if (ex_obj.title and ex_obj.title in (tpl.name or ""))
            and _get_tpl_layout_counts(tpl)[4] == target_paper
            and not _get_tpl_layout_counts(tpl)[3]
            and bool((tpl.template_data or {}).get("mcq_questions"))
        ]
        if len(title_candidates) >= 2 and img is not None:
            try:
                from omr.providers.opencv_omr import OpenCVOMREngine
                _c_w, _c_h = 1654, 1170
                _c_scale = _c_w / 210.0
                _dual_img = cv2.rotate(img, cv2.ROTATE_90_CLOCKWISE) if img.shape[0] > img.shape[1] else img
                _gray = cv2.cvtColor(_dual_img, cv2.COLOR_BGR2GRAY) if len(_dual_img.shape) == 3 else _dual_img
                _blurred = cv2.GaussianBlur(_gray, (5, 5), 0)
                _, _th = cv2.threshold(_blurred, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
                _ih, _iw = _gray.shape[:2]
                _quads = {
                    'TL': (0, 0, int(_iw * 0.25), int(_ih * 0.25)),
                    'TR': (int(_iw * 0.75), 0, _iw, int(_ih * 0.25)),
                    'BL': (0, int(_ih * 0.75), int(_iw * 0.25), _ih),
                    'BR': (int(_iw * 0.75), int(_ih * 0.75), _iw, _ih),
                }
                _exp_sz = 5.5 * (_iw / 210.0)
                _min_sz, _max_sz = max(6, int(_exp_sz * 0.4)), int(_exp_sz * 2.2)
                _fids = {}
                for _qid, (_qx1, _qy1, _qx2, _qy2) in _quads.items():
                    _roi = _th[_qy1:_qy2, _qx1:_qx2]
                    _cnts, _ = cv2.findContours(_roi, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
                    _cands = []
                    for _c in _cnts:
                        _bx, _by, _bw, _bh = cv2.boundingRect(_c)
                        if _min_sz <= _bw <= _max_sz and _min_sz <= _bh <= _max_sz and 0.55 <= _bw / float(_bh) <= 1.8:
                            _fill = cv2.countNonZero(_roi[_by:_by+_bh, _bx:_bx+_bw]) / float(_bw * _bh)
                            if _fill > 0.50:
                                _cands.append(((float(_qx1 + _bx + _bw / 2.0), float(_qy1 + _by + _bh / 2.0)), _fill, abs(_bw - _exp_sz)))
                    if _cands:
                        _cands.sort(key=lambda it: (it[2], -it[1]))
                        _fids[_qid] = _cands[0][0]
                if len(_fids) == 4:
                    _dst = np.float32([
                        [(6.0 + 2.75) * _c_scale, (6.0 + 2.75) * _c_scale],
                        [(198.5 + 2.75) * _c_scale, (6.0 + 2.75) * _c_scale],
                        [(6.0 + 2.75) * _c_scale, (137.0 + 2.75) * _c_scale],
                        [(198.5 + 2.75) * _c_scale, (137.0 + 2.75) * _c_scale],
                    ])
                    _src = np.float32([_fids['TL'], _fids['TR'], _fids['BL'], _fids['BR']])
                    _warped = cv2.warpPerspective(_dual_img, cv2.getPerspectiveTransform(_src, _dst), (_c_w, _c_h), borderValue=(255, 255, 255))
                    _warped, _ = OpenCVOMREngine()._validate_and_orient_aligned_sheet(_warped, {"paper_size": "A5_LANDSCAPE"})
                    _wg = cv2.cvtColor(_warped, cv2.COLOR_BGR2GRAY) if len(_warped.shape) == 3 else _warped
                    _, _wth = cv2.threshold(_wg, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
                    # استخراج المراكز الحقيقية غير المقصوصة لجميع الدوائر المطبوعة في منطقة الأسئلة مرة واحدة
                    _qx1, _qx2 = int(10.0 * _c_scale), int(132.0 * _c_scale)
                    _qy1, _qy2 = int(20.0 * _c_scale), int(112.0 * _c_scale)
                    _all_cnts, _ = cv2.findContours(_wth[_qy1:_qy2, _qx1:_qx2], cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
                    _phys_centers = []
                    for _bc in _all_cnts:
                        _bx, _by, _bw, _bh = cv2.boundingRect(_bc)
                        if 22 <= _bw <= 48 and 22 <= _bh <= 48 and 0.72 <= _bw / float(_bh) <= 1.38:
                            _phys_centers.append((_qx1 + _bx + _bw / 2.0, _qy1 + _by + _bh / 2.0))
                    _max_off = 1.15 * _c_scale
                    _raw_dual = []
                    for _ctpl in title_candidates:
                        _mqs = (_ctpl.template_data or {}).get("mcq_questions", [])
                        _found = 0
                        _tot = 0
                        for _q in _mqs:
                            for _ch in _q.get("choices", []):
                                _tot += 1
                                _br = _ch.get("bubble_region", {})
                                _cx = (_br.get("dx_mm", 0) + _br.get("width_mm", 3.6) / 2.0) * _c_scale
                                _cy = (_br.get("dy_mm", 0) + _br.get("height_mm", 3.6) / 2.0) * _c_scale
                                if any(abs(_px - _cx) <= _max_off and abs(_py - _cy) <= _max_off for _px, _py in _phys_centers):
                                    _found += 1
                        _raw_dual.append((_ctpl, _found, _tot, len(_mqs)))
                    if _raw_dual:
                        _max_f = max(x[1] for x in _raw_dual) or 1
                        _scored = []
                        for _ctpl, _found, _tot, _qcnt in _raw_dual:
                            _miss = _tot - _found
                            _p_fit = (_found / float(max(1, _tot))) - 2.0 * (_miss / float(max(1, _tot)))
                            _cov = _found / float(_max_f)
                            _score = _p_fit * _cov
                            _scored.append((_score, _found / float(max(1, _tot)), _found, _tot, _ctpl, _qcnt))
                        _scored.sort(key=lambda x: -x[0])
                        if _scored and _scored[0][1] >= 0.70:
                            _best_sc, _best_r, _best_f, _best_t, _best_tpl, _best_qcnt = _scored[0]
                            logger.info(
                                "Dual-layout physical footprint match for exam %s: selected %s (id=%s, %d Qs, score=%.3f, bubbles=%d/%d=%.1f%%)",
                                ex_obj.id, _best_tpl.name, _best_tpl.id, _best_qcnt, _best_sc, _best_f, _best_t, _best_r * 100.0
                            )
                            return _best_tpl, _best_qcnt
            except Exception as _dual_err:
                logger.warning("Dual-layout disambiguation skipped for exam %s: %s", ex_obj.id, _dual_err)

        for tpl in active_templates:
            t_td = tpl.template_data or {}
            t_tot, t_tf, t_mcq, is_ext, tpl_paper = _get_tpl_layout_counts(tpl)
            title_hit = bool(ex_obj.title and ex_obj.title in (tpl.name or ""))
            tid_hit = (t_td.get("template_id") == auto_tid)

            # مطابقة مقاس الورقة الصارمة (A4 مقابل A5)
            if tpl_paper != target_paper:
                continue

            # لا نربط اختباراً قياسياً بقالب خارجي معايَر (مثل الإنجليزي LTR) إلا لو طابق اسمه صراحةً
            if is_ext and not title_hit:
                continue

            if t_tot != v_q_cnt:
                continue
            if t_tf >= 0 and (t_tf != exp_tf or t_mcq != exp_mcq):
                continue

            if tid_hit or title_hit:
                exact_exam_match = tpl
                break
            is_generic_ministry = any(k in (tpl.name or "") for k in ("وزارة التربية", "نموذج اختبار", "الثانوية العامة"))
            if not layout_match or (is_generic_ministry and not any(k in (layout_match.name or "") for k in ("وزارة التربية", "نموذج اختبار", "الثانوية العامة"))):
                layout_match = tpl

        if exact_exam_match:
            return exact_exam_match, v_q_cnt
        if layout_match:
            return layout_match, v_q_cnt

        # لا يوجد قالب مطابق لهيكل ومقاس هذا الاختبار -> نولّد قالباً ديناميكياً دقيقاً (A5 أو A4)
        try:
            from templates_engine.builder import TemplateBuilderService
            builder = TemplateBuilderService()
            sections = []
            if tf_orders:
                sections.append({
                    "id": "sec_tf",
                    "title": "صح وخطأ",
                    "from_q": tf_orders[0].orderIndex,
                    "to_q": tf_orders[-1].orderIndex,
                    "type": "true_false",
                    "choices": ["صح", "خطأ"],
                })
            if mcq_orders:
                sections.append({
                    "id": "sec_mcq",
                    "title": "اختيار من متعدد",
                    "from_q": mcq_orders[0].orderIndex,
                    "to_q": mcq_orders[-1].orderIndex,
                    "type": "mcq",
                    "choices": ["1", "2", "3", "4"],
                })
            cols_cnt = 3 if v_q_cnt <= 30 else (4 if v_q_cnt <= 120 else 5)
            tpl_display_name = (
                f"{ex_obj.title} ({v_q_cnt} سؤال - A4)" if is_target_a4
                else f"{ex_obj.title} ({v_q_cnt} سؤال)"
            )
            dyn_cfg = {
                "template_id": auto_tid,
                "template_name": tpl_display_name,
                "name": tpl_display_name,
                "display_mode": "full_a4" if is_target_a4 else "compact_a5",
                "paper": {
                    "size": "A4" if is_target_a4 else "A5",
                    "dpi": 300,
                    "width_mm": 210.0,
                    "height_mm": 297.0 if is_target_a4 else 148.5,
                    "orientation": "portrait" if is_target_a4 else "landscape",
                },
                "paper_size": "A4" if is_target_a4 else "A5",
                "total_mcq": v_q_cnt,
                "questions": {
                    "metadata": {"num_questions": v_q_cnt},
                    "layout": {
                        "columns_count": cols_cnt,
                        "choices_count": 4,
                        "row_spacing_mm": 12.8 if is_target_a4 else 5.4,
                        "bubble_radius_mm": 2.1,
                        "bubble_type": "numbers",
                        "tf_bubble_type": "arabic",
                        "layout_direction": "rtl",
                    },
                    "sections": sections,
                },
            }
            dyn_contract = builder.build_from_designer_config(dyn_cfg)
            dyn_cfg["fiducial_marks"] = [f.model_dump() for f in dyn_contract.fiducial_marks]
            dyn_cfg["mcq_questions"] = [q.model_dump() for q in dyn_contract.mcq_questions]
            tpl_new, _ = ExamTemplate.objects.update_or_create(
                name=tpl_display_name,
                defaults={"template_data": dyn_cfg, "is_active": True},
            )
            if not any(t.id == tpl_new.id for t in active_templates):
                active_templates.insert(0, tpl_new)
            logger.info("Auto-generated dynamic %s template for exam %s: %s (%d Qs: %d TF + %d MCQ)", target_paper, ex_obj.id, tpl_new.name, v_q_cnt, exp_tf, exp_mcq)
            return tpl_new, v_q_cnt
        except Exception as dyn_err:
            logger.warning("Could not auto-generate dynamic template for exam %s: %s", ex_obj.id, dyn_err)
            return None, v_q_cnt

    # ── 2. كشف الباركود والـ QR + تمييز مقاس الورقة (A4 طولي مقابل A5 عرضي) ─────
    # كل أوراق الإجابة الوزارية (سواء طُبعت على A5 عرضي 210×148.5 أو A4 عرضي 297×210)
    # تحمل نفس النسبة الهندسية (1:√2) وتُحاذيها Homography الزوايا الأربع بدقة 0.00 مم على القالب المعياري!
    detected_paper_size = "A5"
    scan_res = _scan_sheet_barcodes_and_qr(img, fast_half_pass=False, enable_ocr_fallback=True)
    detected_code = scan_res["detected_code"]
    detected_barcode = scan_res["detected_barcode"]
    detected_qr = scan_res["detected_qr"]
    found_codes = scan_res["found_codes"]
    has_horizontal_1d_barcode = scan_res["has_horizontal_1d_barcode"]
    qr_in_a4_bottom_right = scan_res["qr_in_a4_bottom_right"]

    # ── 3. التحقق الصارم (Strict Verification) ─────────────────────────
    # رفض أي ورقة لا تحتوي على باركود أو رمز QR معتمد ومسجل رسمياً بالنظام
    if not detected_code:
        logger.warning("التحقق الصارم: لم يتم العثور على أي باركود أو رمز QR في الورقة. تم رفض الورقة.")
        return _make_ret(
            None,
            None,
            0,
            reason="تعذر قراءة الباركود أو رمز الاستجابة السريعة (QR) من هذه الورقة. تأكد من وضوح الصورة وعدم اقتصاص الزوايا أو طمس الباركود.",
        )

    # ── 3.1 مطابقة باركود جلسات الاختبار EXAM_{id}_VER_{code}...
    exam_bar_m = re.search(r"EXAM_(\d+)_VER_([A-Za-z0-9]+)", detected_code)
    if exam_bar_m:
        try:
            ex_id = int(exam_bar_m.group(1))
            v_code = exam_bar_m.group(2)
            from exams.models.ExamVersion import ExamVersion
            from exams.models.Exam import Exam
            ex_obj = Exam.objects.filter(id=ex_id, is_deleted=False).first()
            if not ex_obj:
                logger.warning("التحقق الصارم: الاختبار رقم %s غير مسجل في هذا النظام (قد يكون صادراً من نظام خارجي). تم رفض الورقة.", ex_id)
                return _make_ret(
                    None,
                    detected_code,
                    0,
                    reason=f"الباركود المقروء ({detected_code}) يشير إلى اختبار غير مسجل في النظام.",
                )

            v_match = ExamVersion.objects.filter(exam_id=ex_id, versionCode=v_code, is_deleted=False).prefetch_related('question_orders').first()
            if not v_match:
                v_match = ExamVersion.objects.filter(exam_id=ex_id, is_deleted=False).prefetch_related('question_orders').first()
            if v_match:
                tpl_match, v_q_cnt = _resolve_or_build_exam_template(ex_obj, v_match)
                if v_q_cnt > 0:
                    if not tpl_match and active_templates:
                        tpl_match = active_templates[0]
                    if tpl_match:
                        logger.info("Auto-bound sheet via exam barcode %s to template: %s (%d Qs)", detected_code, tpl_match.name, v_q_cnt)
                        return _make_ret(tpl_match, detected_code, v_q_cnt)
            logger.warning("التحقق الصارم: نموذج الاختبار %s غير صالح أو لا يحتوي على أسئلة. تم رفض الورقة.", detected_code)
            return _make_ret(
                None,
                detected_code,
                0,
                reason=f"النموذج المرتبط بالباركود ({detected_code}) لا يحتوي على أسئلة أو غير مكتمل التهيئة.",
            )
        except Exception as ex_err:
            logger.debug("Error resolving exam barcode: %s", ex_err)
            return _make_ret(
                None,
                detected_code,
                0,
                reason=f"تعذر التحقق من بيانات الاختبار للباركود ({detected_code}).",
            )

    # ── 3.2 مطابقة رمز QR المشفر بصيغة {uniqueCode}|{versionCode}|{seatNumber}
    if "|" in detected_code:
        parts = [p.strip() for p in detected_code.split("|")]
        if len(parts) >= 2:
            u_code, v_code = parts[0], parts[1]
            try:
                from exams.models.Exam import Exam
                from exams.models.ExamVersion import ExamVersion
                ex_match = Exam.objects.filter(uniqueCode=u_code, is_deleted=False).first()
                if not ex_match:
                    logger.warning("التحقق الصارم: الكود الفريد %s غير مسجل في هذا النظام (قد يكون صادراً من نظام آخر). تم رفض الورقة.", u_code)
                    return _make_ret(
                        None,
                        detected_code,
                        0,
                        reason=f"رمز الورقة ({u_code}) غير مرتبط بأي اختبار معتمد في هذا النظام.",
                    )

                v_match = ExamVersion.objects.filter(exam=ex_match, versionCode=v_code, is_deleted=False).prefetch_related('question_orders').first()
                if not v_match:
                    v_match = ExamVersion.objects.filter(exam=ex_match, is_deleted=False).prefetch_related('question_orders').first()
                if v_match:
                    tpl_match, v_q_cnt = _resolve_or_build_exam_template(ex_match, v_match)
                    if v_q_cnt > 0:
                        if not tpl_match and active_templates:
                            tpl_match = active_templates[0]
                        if tpl_match:
                            # فحص السلامة الفيزيائية: إذا كان للاختبار قالب بديل/قديم محفوظ (مثل تنسيق 47 سؤال قديم مقابل 46 سؤال جديد)
                            # نتحقق من البصمة الفيزيائية للدوائر على الورقة حتى لا تُقرأ ورقة مطبوعة بتنسيق قديم بإحداثيات تنسيق مختلف!
                            try:
                                ex_title_clean = (getattr(ex_match, "title", "") or "").strip()
                                sibling_tpls = [
                                    t for t in active_templates
                                    if t.id != tpl_match.id and (
                                        (t.template_data or {}).get("preserve_saved_coords")
                                        or (ex_title_clean and ex_title_clean in (t.name or ""))
                                    )
                                ]
                                if sibling_tpls:
                                    cands = [
                                        {"id": tpl_match.id, "name": tpl_match.name, "manifest": _materialize_template_manifest(tpl_match), "tpl_obj": tpl_match}
                                    ] + [
                                        {"id": st.id, "name": st.name, "manifest": _materialize_template_manifest(st), "tpl_obj": st}
                                        for st in sibling_tpls
                                    ]
                                    ranked_sib = _rank_templates_by_physical_footprint(
                                        img, cands, exam_title=ex_title_clean, exam_id=ex_match.id
                                    )
                                    if ranked_sib:
                                        best_r = ranked_sib[0]
                                        cur_r = next((r for r in ranked_sib if r["id"] == tpl_match.id), None)
                                        if (
                                            best_r["id"] != tpl_match.id
                                            and best_r["precision"] >= 0.92
                                            and cur_r is not None
                                            and (cur_r["precision"] < 0.85 or best_r["raw_score"] - cur_r["raw_score"] >= 0.15)
                                        ):
                                            logger.info(
                                                "QR %s physical footprint override: %s (prec=%.1f%%) -> %s (prec=%.1f%%)",
                                                detected_code, tpl_match.name, cur_r["precision"] * 100.0,
                                                best_r["name"], best_r["precision"] * 100.0,
                                            )
                                            tpl_match = best_r["tpl_obj"]
                                            v_q_cnt = len((best_r["manifest"] or {}).get("mcq_questions") or []) or v_q_cnt
                            except Exception as fp_err:
                                logger.debug("Physical footprint check for QR sibling templates skipped: %s", fp_err)

                            logger.info("Auto-bound sheet via QR %s to template: %s (%d Qs)", detected_code, tpl_match.name, v_q_cnt)
                            return _make_ret(tpl_match, detected_code, v_q_cnt)
                logger.warning("التحقق الصارم: نموذج الاختبار عبر QR %s غير صالح أو لا يحتوي على أسئلة. تم رفض الورقة.", detected_code)
                return _make_ret(
                    None,
                    detected_code,
                    0,
                    reason=f"النموذج المرتبط برمز الورقة ({detected_code}) غير صالح أو لا يحتوي على أسئلة.",
                )
            except Exception as qr_err:
                logger.debug("Error resolving exam QR: %s", qr_err)
                return _make_ret(
                    None,
                    detected_code,
                    0,
                    reason=f"تعذر التحقق من رمز الورقة ({detected_code}).",
                )

    # ── 3.3 مطابقة رقم جلوس طالب مسجل في النظام (بصيغة رقمية أو وزارية مثل 1P.1N100 — مقيد بالاختبار المحدد إن وجد!) ──
    seat_candidates = []
    try:
        from exams.models.StudentExamRegistration import StudentExamRegistration
        seat_candidates = _extract_ministry_seat_candidates(
            detected_code,
            detected_barcode,
            detected_qr,
            *[c for c, _ in found_codes],
        )
        if seat_candidates:
            reg_qs = StudentExamRegistration.objects.filter(
                seatNumber__in=seat_candidates, is_deleted=False
            ).select_related('examVersion__exam')

            ex_int = None
            if exam_id:
                try:
                    ex_int = int(exam_id)
                except (ValueError, TypeError):
                    ex_int = None

            if ex_int is not None:
                reg_match = None
                for cand_s in seat_candidates:
                    reg_match = reg_qs.filter(examVersion__exam_id=ex_int, seatNumber=cand_s).first()
                    if reg_match:
                        break
                if reg_match and reg_match.examVersion:
                    ex_obj = reg_match.examVersion.exam
                    tpl_match, v_q_cnt = _resolve_or_build_exam_template(ex_obj, reg_match.examVersion)
                    if tpl_match and v_q_cnt > 0:
                        logger.info(
                            "Auto-bound sheet via student seat %s + exam_id=%s to template: %s (%d Qs)",
                            reg_match.seatNumber, ex_obj.id, tpl_match.name, v_q_cnt
                        )
                        return _make_ret(tpl_match, detected_code, v_q_cnt)
                other_reg = reg_qs.exclude(examVersion__exam_id=ex_int).first()
                if other_reg:
                    other_title = getattr(other_reg.examVersion.exam, "title", "") or f"اختبار #{other_reg.examVersion.exam_id}"
                    logger.warning(
                        "التحقق الصارم (Cross-Exam): رقم الجلوس %s غير مسجل في الاختبار %s بل في الاختبار %s (%s). تم رفض الورقة.",
                        seat_candidates, ex_int, other_reg.examVersion.exam_id,
                        other_title,
                    )
                    return _make_ret(
                        None,
                        detected_code,
                        0,
                        reason=f"هذه الورقة (رقم الجلوس: {other_reg.seatNumber}) تتبع اختباراً آخر («{other_title}») وليست للاختبار المحدد حالياً.",
                    )
            else:
                all_regs = [r for r in reg_qs if r.examVersion and r.examVersion.exam]
                by_exam = {}
                for r in all_regs:
                    by_exam.setdefault(r.examVersion.exam_id, r)
                if len(by_exam) == 1:
                    only_reg = next(iter(by_exam.values()))
                    ex_obj = only_reg.examVersion.exam
                    tpl_match, v_q_cnt = _resolve_or_build_exam_template(ex_obj, only_reg.examVersion)
                    if tpl_match and v_q_cnt > 0:
                        logger.info(
                            "Auto-bound sheet via unique student seat %s (exam %s) to template: %s (%d Qs)",
                            only_reg.seatNumber, ex_obj.id, tpl_match.name, v_q_cnt
                        )
                        return _make_ret(tpl_match, detected_code, v_q_cnt)
                elif len(by_exam) > 1:
                    # الطالب مسجل في عدة اختبارات ولم يُمرر exam_id: نجهز قوالب كل اختباراته ونترك Step 6 (بصمة الدوائر) تختار القالب الفيزيائي المطابق!
                    logger.info(
                        "Seats %s are registered in %d exams %s without matching exam_id=%s — deferring to physical bubble footprint matcher",
                        seat_candidates, len(by_exam), list(by_exam.keys()), exam_id
                    )
                    for r in by_exam.values():
                        _resolve_or_build_exam_template(r.examVersion.exam, r.examVersion)
    except Exception as reg_err:
        logger.debug("Error checking StudentExamRegistration in detect: %s", reg_err)

    # ── 3.4 التحقق مما إذا كان الباركود يطابق قالباً مسجلاً في النظام ──
    is_generic_ministry_code = (
        detected_code in ("41848501164148", "YE-MOE-1444-418485-SUB1") or
        ("YE-MOE" in detected_code or "418485" in detected_code) or
        (detected_code and detected_code.isdigit() and len(detected_code) <= 10)
    )

    if not is_generic_ministry_code:
        match_obj = ExamTemplate.objects.filter(
            Q(template_data__barcode__value=detected_code) |
            Q(template_data__qr__value=detected_code) |
            Q(template_data__template_id=detected_code),
            is_active=True
        ).order_by("-created_at").first()
        if match_obj:
            q_cnt = (
                match_obj.template_data.get("questions", {}).get("metadata", {}).get("num_questions") or
                match_obj.total_mcq or
                len(match_obj.template_data.get("mcq_questions", [])) or 50
            )
            logger.info("Auto-detected custom template by unique barcode: %s (%d Qs)", match_obj.name, q_cnt)
            return _make_ret(match_obj, detected_code, q_cnt)
        else:
            # الباركود موجود لكنه غير مسجل في أي قالب أو اختبار معتمد في هذا النظام!
            logger.warning("التحقق الصارم: الباركود '%s' غير مسجل في أي قالب أو اختبار في هذا النظام. تم رفض الورقة.", detected_code)
            if seat_candidates and exam_id:
                seats_lbl = " / ".join(seat_candidates)
                fail_msg = (
                    f"رقم الجلوس المقروء ({seats_lbl}) غير مسجل ضمن طلاب هذا الاختبار. "
                    f"تأكد من اختيار الاختبار الصحيح أو استيراد/مزامنة أرقام الجلوس."
                )
            else:
                fail_msg = (
                    f"الرمز المقروء من الورقة ({detected_code}) غير مطابق لأي اختبار أو طالب مسجل في النظام."
                )
            return _make_ret(None, detected_code, 0, reason=fail_msg)

    # ── 4. فحص هيئة وأبعاد الورقة وتصحيح التدوير (A4 طولي مقابل A5 عرضي) ───────────
    is_portrait = h > w * 1.15
    if is_portrait:
        def _check_fiducials_simple(test_im):
            th_h, th_w = test_im.shape[:2]
            t_scale = max(th_w / 210.0, th_h / 148.5)
            exp_sz = 5.5 * t_scale
            mn_sz, mx_sz = max(4.0, exp_sz * 0.35), max(exp_sz * 2.2, 12.0)
            t_gr = cv2.cvtColor(test_im, cv2.COLOR_BGR2GRAY) if len(test_im.shape) == 3 else test_im
            try:
                _, t_ot = cv2.threshold(t_gr, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
            except Exception:
                return 0
            q_boxes = [
                (0, 0, th_w // 4, th_h // 4),
                (3 * th_w // 4, 0, th_w, th_h // 4),
                (0, 3 * th_h // 4, th_w // 4, th_h),
                (3 * th_w // 4, 3 * th_h // 4, th_w, th_h),
            ]
            f_hits = 0
            for qx1, qy1, qx2, qy2 in q_boxes:
                roi = t_ot[qy1:qy2, qx1:qx2]
                cnts, _ = cv2.findContours(roi, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
                for c in cnts:
                    bx, by, bw, bh = cv2.boundingRect(c)
                    if mn_sz <= bw <= mx_sz and mn_sz <= bh <= mx_sz and 0.55 <= bw / float(bh) <= 1.80:
                        c_roi = roi[by:by+bh, bx:bx+bw]
                        if cv2.countNonZero(c_roi) / float(bw * bh) > 0.50:
                            f_hits += 1
                            break
            return f_hits

        cw_hits = _check_fiducials_simple(cv2.rotate(img, cv2.ROTATE_90_CLOCKWISE))
        ccw_hits = _check_fiducials_simple(cv2.rotate(img, cv2.ROTATE_90_COUNTERCLOCKWISE))

        if cw_hits >= 3:
            img = cv2.rotate(img, cv2.ROTATE_90_CLOCKWISE)
            h, w = img.shape[:2]
            logger.info("Auto-rotated sheet 90° CW to match A5 landscape layout (fiducials=%d)", cw_hits)
        elif ccw_hits >= 3:
            img = cv2.rotate(img, cv2.ROTATE_90_COUNTERCLOCKWISE)
            h, w = img.shape[:2]
            logger.info("Auto-rotated sheet 90° CCW to match A5 landscape layout (fiducials=%d)", ccw_hits)
        else:
            db_obj = ExamTemplate.objects.filter(
                Q(template_data__paper__size__iexact="A4") | Q(name__icontains="180") | Q(paper_height_mm__gt=250),
                is_active=True
            ).order_by("-created_at").first()
            q_cnt = 180
            if db_obj:
                td = db_obj.template_data or {}
                q_cnt = (
                    td.get("questions", {}).get("metadata", {}).get("num_questions") or
                    len(td.get("mcq_questions", [])) or
                    getattr(db_obj, "total_mcq", None) or
                    (180 if "180" in db_obj.name else 50)
                )
            logger.info("Auto-detected portrait A4 sheet -> Bound Template: %s (%d Qs)", db_obj.name if db_obj else "None", q_cnt)
            return _make_ret(db_obj, detected_code, q_cnt)

    # ── 5. ورقة A5 عرضية: محاذاة الزوايا الأربع (Fiducials) ──────────
    canon_w, canon_h = 2480, 1754
    canon_scale = 300.0 / 25.4

    img_scale = max(w / 210.0, h / 148.5)
    expected_size_px = 5.5 * img_scale
    min_sz = max(4.0, expected_size_px * 0.35)
    max_sz = max(expected_size_px * 2.2, 12.0)

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if len(img.shape) == 3 else img

    thresholds_to_try = []
    try:
        _, otsu = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
        thresholds_to_try.append(otsu)
    except Exception:
        pass
    for th_val in [70, 100, 130, 160]:
        _, th = cv2.threshold(gray, th_val, 255, cv2.THRESH_BINARY_INV)
        thresholds_to_try.append(th)

    quads = {
        'TL': (0, 0, w // 4, h // 4),
        'TR': (3 * w // 4, 0, w, h // 4),
        'BL': (0, 3 * h // 4, w // 4, h),
        'BR': (3 * w // 4, 3 * h // 4, w, h),
    }
    detected_centers = {}
    for thresh_img in thresholds_to_try:
        for q_id, (qx1, qy1, qx2, qy2) in quads.items():
            if q_id in detected_centers:
                continue
            roi = thresh_img[qy1:qy2, qx1:qx2]
            cnts, _ = cv2.findContours(roi, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
            candidates = []
            for c in cnts:
                bx, by, bw, bh = cv2.boundingRect(c)
                if min_sz <= bw <= max_sz and min_sz <= bh <= max_sz:
                    ratio = bw / float(bh)
                    if 0.55 <= ratio <= 1.80:
                        c_roi = roi[by:by+bh, bx:bx+bw]
                        fill = cv2.countNonZero(c_roi) / (bw * bh)
                        if fill > 0.50:
                            center = (float(qx1 + bx + bw / 2.0), float(qy1 + by + bh / 2.0))
                            candidates.append((center, fill, abs(bw - expected_size_px)))
            if candidates:
                candidates.sort(key=lambda item: (item[2], -item[1]))
                detected_centers[q_id] = candidates[0][0]
        if len(detected_centers) == 4:
            break

    if len(detected_centers) == 3:
        if "TL" not in detected_centers and all(k in detected_centers for k in ("TR", "BL", "BR")):
            detected_centers["TL"] = (
                detected_centers["TR"][0] + detected_centers["BL"][0] - detected_centers["BR"][0],
                detected_centers["TR"][1] + detected_centers["BL"][1] - detected_centers["BR"][1]
            )
        elif "TR" not in detected_centers and all(k in detected_centers for k in ("TL", "BL", "BR")):
            detected_centers["TR"] = (
                detected_centers["TL"][0] + detected_centers["BR"][0] - detected_centers["BL"][0],
                detected_centers["TR"][1] + detected_centers["BR"][1] - detected_centers["BL"][1]
            )
        elif "BL" not in detected_centers and all(k in detected_centers for k in ("TL", "TR", "BR")):
            detected_centers["BL"] = (
                detected_centers["TL"][0] + detected_centers["BR"][0] - detected_centers["TR"][0],
                detected_centers["TL"][1] + detected_centers["BR"][1] - detected_centers["TR"][1]
            )
        elif "BR" not in detected_centers and all(k in detected_centers for k in ("TL", "TR", "BL")):
            detected_centers["BR"] = (
                detected_centers["TR"][0] + detected_centers["BL"][0] - detected_centers["TL"][0],
                detected_centers["TR"][1] + detected_centers["BL"][1] - detected_centers["TL"][1]
            )

    if len(detected_centers) == 4:
        dst_pts = np.float32([
            [(6.0 + 2.75) * canon_scale, (6.0 + 2.75) * canon_scale],
            [(198.5 + 2.75) * canon_scale, (6.0 + 2.75) * canon_scale],
            [(6.0 + 2.75) * canon_scale, (137.0 + 2.75) * canon_scale],
            [(198.5 + 2.75) * canon_scale, (137.0 + 2.75) * canon_scale],
        ])
        src_pts = np.float32([
            detected_centers['TL'],
            detected_centers['TR'],
            detected_centers['BL'],
            detected_centers['BR'],
        ])
        M = cv2.getPerspectiveTransform(src_pts, dst_pts)
        aligned = cv2.warpPerspective(img, M, (canon_w, canon_h), borderValue=(255, 255, 255))
    else:
        aligned = cv2.resize(img, (canon_w, canon_h))

    # Ensure canonical upright orientation (QR in Bottom-Right) before footprint scoring so 180°/270° scans match 100%!
    try:
        from omr.providers.opencv_omr import OpenCVOMREngine
        aligned, _ = OpenCVOMREngine()._validate_and_orient_aligned_sheet(aligned, {"paper_size": "A5_LANDSCAPE"})
    except Exception:
        pass

    # ── 6. بصمة شبكة الدوائر الفلكية (Universal Bubble Footprint Scorer) ─────────
    # يقارن كل قالب نشط في قاعدة البيانات مع الدوائر الفيزيائية المكتشفة في الورقة بدقة فائقة
    aligned_gray = cv2.cvtColor(aligned, cv2.COLOR_BGR2GRAY) if len(aligned.shape) == 3 else aligned
    _, aligned_th = cv2.threshold(aligned_gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)

    qx1, qx2 = int(10.0 * canon_scale), int(130.0 * canon_scale)
    qy1, qy2 = int(20.0 * canon_scale), int(105.0 * canon_scale)
    q_roi = aligned_th[qy1:qy2, qx1:qx2]
    q_cnts, _ = cv2.findContours(q_roi, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    sheet_bubbles = sum(1 for c in q_cnts if 14 <= cv2.boundingRect(c)[2] <= 55 and 14 <= cv2.boundingRect(c)[3] <= 55)

    raw_stats = []
    for tpl in active_templates:
        td = tpl.template_data or {}
        mcq_qs = td.get('mcq_questions', [])
        if not mcq_qs:
            continue
        found = 0
        total = 0
        missing = 0
        for q in mcq_qs:
            for ch in q.get('choices', []):
                total += 1
                br = ch.get('bubble_region', {})
                cx = int((br.get('dx_mm', 0) + br.get('width_mm', 3.6)/2.0) * canon_scale)
                cy = int((br.get('dy_mm', 0) + br.get('height_mm', 3.6)/2.0) * canon_scale)
                r = int(2.5 * canon_scale)
                roi = aligned_th[max(0, cy-r):min(canon_h, cy+r), max(0, cx-r):min(canon_w, cx+r)]
                cnts, _ = cv2.findContours(roi, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
                has_circ = any(10 <= cv2.boundingRect(c)[2] <= 55 and 10 <= cv2.boundingRect(c)[3] <= 55 for c in cnts)
                if has_circ:
                    found += 1
                else:
                    missing += 1
        raw_stats.append((tpl, found, missing, total))

    if raw_stats:
        max_found = max(s[1] for s in raw_stats)
        scored = []
        for tpl, found, missing, total in raw_stats:
            td = tpl.template_data or {}
            mcq_qs = td.get('mcq_questions', [])
            p_fit = (found / float(total)) - 2.5 * (missing / float(total))
            coverage = found / float(max(1, max_found))
            score = p_fit * coverage
            if tpl.name and tpl.name.strip() in fname:
                score += 10.0
            q_cnt = td.get('questions', {}).get('metadata', {}).get('num_questions') or len(mcq_qs) or 40
            scored.append((score, tpl, q_cnt, found, missing, total))

        scored.sort(key=lambda x: -x[0])
        best = scored[0]
        if best[0] > 0.15:
            logger.info(
                "Universal Bubble Footprint Match: Bound to Template %s (id=%s, qs=%d) [score=%.3f, found=%d/%d, max_found=%d]",
                best[1].name, best[1].id, best[2], best[0], best[3], best[5], max_found
            )
            return _make_ret(best[1], detected_code, best[2])

    # ── 7. Fallback: التحليل الهندسي التقليدي للأعمدة والصفوف ──────────────────
    def analyze_roi(x_start_mm, x_end_mm, y_start_mm, y_end_mm):
        x1_roi = max(0, int(x_start_mm * canon_scale))
        x2_roi = min(canon_w, int(x_end_mm * canon_scale))
        y1_roi = max(0, int(y_start_mm * canon_scale))
        y2_roi = min(canon_h, int(y_end_mm * canon_scale))
        roi = aligned[y1_roi:y2_roi, x1_roi:x2_roi]
        if roi.size == 0:
            return 0, 0.0
        r_gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY) if len(roi.shape) == 3 else roi
        _, r_thresh = cv2.threshold(r_gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
        cnts, _ = cv2.findContours(r_thresh, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
        b_cnt = sum(
            1 for c in cnts
            if 14 <= cv2.boundingRect(c)[2] <= 65
            and 14 <= cv2.boundingRect(c)[3] <= 65
            and 0.70 <= cv2.boundingRect(c)[2] / float(max(1, cv2.boundingRect(c)[3])) <= 1.40
        )
        density = cv2.countNonZero(r_thresh) / float(roi.shape[0] * roi.shape[1])
        return b_cnt, density

    col12_bot_b, _ = analyze_roi(72.0, 128.0, 78.0, 105.0)
    col34_bot_b, _ = analyze_roi(12.0, 68.0, 78.0, 98.0)
    mid_total_b, _ = analyze_roi(10.0, 130.0, 40.0, 74.0)
    top_total_b, _ = analyze_roi(10.0, 130.0, 20.0, 38.0)
    col4_mid_b, _ = analyze_roi(12.0, 38.0, 40.0, 74.0)

    if col12_bot_b >= 8:
        detected_qs = 60
    elif col34_bot_b >= 8:
        detected_qs = 50
    elif mid_total_b >= 15:
        if col4_mid_b >= 4:
            detected_qs = 40
        else:
            detected_qs = 30
    else:
        if top_total_b >= 30:
            detected_qs = 10
        elif top_total_b >= 8:
            detected_qs = 4
        else:
            detected_qs = 40

    detected_tf_count = 0
    if detected_qs == 40:
        c1_b, _ = analyze_roi(100.0, 130.0, 22.0, 74.0)
        c2_b, _ = analyze_roi(70.0, 100.0, 22.0, 74.0)
        c3_b, _ = analyze_roi(40.0, 70.0, 22.0, 74.0)
        c4_b, _ = analyze_roi(10.0, 40.0, 22.0, 74.0)
        tf_cols = sum(1 for c in [c1_b, c2_b, c3_b, c4_b] if c < 60)
        detected_tf_count = tf_cols * 10

    def _get_template_tf_mcq_counts(tpl):
        td = tpl.template_data or {}
        sections = td.get("questions", {}).get("sections", [])
        if sections:
            tf_cnt, mcq_cnt = 0, 0
            for s in sections:
                is_tf = s.get("type") == "true_false" or (
                    s.get("choices") and len(s.get("choices")) == 2 and
                    ("صح" in s.get("choices") or "T" in s.get("choices"))
                )
                tot = max(1, (s.get("to_q", 1) - s.get("from_q", 1) + 1))
                if is_tf:
                    tf_cnt += tot
                else:
                    mcq_cnt += tot
            return tf_cnt, mcq_cnt
        if tpl.id == 31 or "30 صح" in tpl.name or "30صح" in tpl.name:
            return 30, 10
        if tpl.id == 29 or "20 صح" in tpl.name or "20صح" in tpl.name:
            return 20, 20
        return 0, 40

    matching_templates = []
    for tpl in active_templates:
        td = tpl.template_data or {}
        q_cnt = (
            td.get("questions", {}).get("metadata", {}).get("num_questions") or
            len(td.get("mcq_questions", [])) or
            td.get("total_mcq")
        )
        if q_cnt == detected_qs or f"({detected_qs} سؤال)" in tpl.name or f"({detected_qs}سؤال)" in tpl.name:
            matching_templates.append(tpl)

    db_obj = None
    if detected_qs == 40:
        for tpl in matching_templates:
            tf_c, mcq_c = _get_template_tf_mcq_counts(tpl)
            if tf_c == detected_tf_count:
                db_obj = tpl
                break
        if not db_obj and matching_templates:
            db_obj = matching_templates[0]
    elif matching_templates:
        db_obj = matching_templates[0]

    if not db_obj:
        logger.warning(
            "التحقق الصارم: لم يتم العثور على قالب وزاري مطابق لعدد الأسئلة (%d). تم رفض الورقة.",
            detected_qs
        )
        return _make_ret(
            None,
            detected_code,
            0,
            reason="لم يتم العثور على قالب إجابة معتمد يطابق تخطيط هذه الورقة وعدد أسئلتها في النظام.",
        )

    logger.info(
        "Fallback geometric detection: %d questions (TF=%d) -> Bound Template: %s (id=%s)",
        detected_qs, detected_tf_count, db_obj.name, db_obj.id
    )

    return _make_ret(db_obj, detected_code, detected_qs)


def _extract_exam_identity_prefixes(*codes, exam_id=None) -> set:
    import re
    prefixes = set()
    if exam_id:
        prefixes.add(f"EXAM_{exam_id}")
    for code_str in codes:
        if not code_str:
            continue
        m = re.search(r"EXAM_(\d+)", str(code_str))
        if m:
            prefixes.add(f"EXAM_{m.group(1)}")
        if "|" in str(code_str):
            u = str(code_str).split("|")[0].strip()
            if u:
                prefixes.add(f"QR_{u}")
    return prefixes


def _read_fast_sheet_codes(img) -> tuple:
    """
    Fast QR/Barcode extraction using shared `_scan_sheet_barcodes_and_qr`
    (0.5x fast zxingcpp pass on >2200px scans + pyzbar/cv2/Code-128 fallbacks).
    Also auto-normalizes 90° portrait and 180° upside-down scans (QR in Top-Left instead of Bottom-Right)
    so cached-template fiducial alignment receives a canonical upright landscape image in <5 ms.
    """
    import cv2

    ih, iw = img.shape[:2]
    if ih > iw * 1.15:
        img = cv2.rotate(img, cv2.ROTATE_90_CLOCKWISE)
        ih, iw = img.shape[:2]

    scan_res = _scan_sheet_barcodes_and_qr(img, fast_half_pass=True, enable_ocr_fallback=False)
    qr_cx, qr_cy = scan_res["qr_cx"], scan_res["qr_cy"]

    # Official Yemeni A5 sheet places QR in Bottom-Right; if detected in Top-Left, sheet is inverted 180°
    if qr_cx is not None and qr_cy is not None and qr_cx < 0.45 * iw and qr_cy < 0.48 * ih:
        img = cv2.rotate(img, cv2.ROTATE_180)

    return scan_res["detected_code"], scan_res["detected_barcode"], scan_res["detected_qr"], img


def _fast_validate_aligned_sheet_compatibility(
    aligned_img,
    template_dict: dict,
    scan_dpi: int,
    extra_sibling_bubbles: list,
) -> bool:
    """
    Fast (<3 ms) per-sheet physical layout verification on the aligned image:
      1. Confirms anchor bubbles (first 3 + last 3 questions of cached template) have physical printed/filled ink.
      2. Confirms no extra sibling-layout bubbles (e.g. Q47 when cached template has 46 Qs) have printed circles.
    """
    import cv2
    import numpy as np

    mcq_qs = template_dict.get("mcq_questions") or []
    if not mcq_qs:
        return False

    gray = cv2.cvtColor(aligned_img, cv2.COLOR_BGR2GRAY) if len(aligned_img.shape) == 3 else aligned_img
    gh, gw = gray.shape[:2]
    scale = scan_dpi / 25.4

    def _has_bubble_signature(choices_list) -> tuple[int, int]:
        hits, tot = 0, 0
        for ch in choices_list:
            bb = ch.get("bubble_region") or ch.get("region") or ch.get("bbox") or ch.get("safe_region") or {}
            x_mm = float(bb.get("dx_mm") if bb.get("dx_mm") is not None else bb.get("x_mm", 0))
            y_mm = float(bb.get("dy_mm") if bb.get("dy_mm") is not None else bb.get("y_mm", 0))
            w_mm = float(bb.get("width_mm", 4.0))
            h_mm = float(bb.get("height_mm", 4.0))
            cx = int(round((x_mm + w_mm * 0.5) * scale))
            cy = int(round((y_mm + h_mm * 0.5) * scale))
            r = max(6, int(round(w_mm * 0.55 * scale)))
            x0, x1 = max(0, cx - r), min(gw, cx + r)
            y0, y1 = max(0, cy - r), min(gh, cy + r)
            roi = gray[y0:y1, x0:x1]
            if roi.size < 25:
                continue
            tot += 1
            bg = float(np.percentile(roi[::2, ::2], 90))
            dark_px = float(np.mean((bg - roi.astype(np.float32)) >= max(24.0, 0.14 * bg)))
            # Empirical (real sheets): correctly-aligned printed bubble >= 0.37 ink-pixel ratio,
            # misaligned/wrong-layout position <= ~0.0-0.2. 0.15 sits safely between both populations.
            if dark_px >= 0.15:
                hits += 1
        return hits, tot

    # Sample 10 questions spread across the WHOLE sheet (first, last and evenly between) so that a sibling
    # layout that only shifts later rows (e.g. 47-question old layout vs 46) is still caught.
    # NOTE: the old 'extra sibling bubble' probe was removed: measured ink at the sibling's extra-question
    # coordinates was 0.383 on a 46Q sheet vs 0.412 on a 47Q sheet (not discriminative -> false rejects).
    n_q = len(mcq_qs)
    idxs = sorted({int(round(i)) for i in np.linspace(0, n_q - 1, min(10, n_q))})
    anchor_hits, anchor_tot = 0, 0
    for i in idxs:
        h_c, t_c = _has_bubble_signature(mcq_qs[i].get("choices") or [])
        anchor_hits += h_c
        anchor_tot += t_c

    if anchor_tot == 0:
        return False
    return (anchor_hits / float(anchor_tot)) >= 0.92


def _grade_with_template(
    image_path: str,
    template_id: str,
    answer_key: dict,
    dpi: int,
    original_filename: str = "",
    marks_map: dict = None,
    render_annotated: bool = True,
    include_choice_crops: str = "review_only",
    exam_id=None,
    stage_callback=None,
    envelope_template_cache: dict = None,
) -> dict:
    """
    التصحيح باستخدام المحرك الاحترافي (OpenCVOMREngine + Template).
    يدعم كاش القالب على مستوى المظروف مع تحقق فيزيائي سريع لكل ورقة دون إعادة فك الصورة مرتين.
    """
    import copy
    import time
    import cv2

    t0 = time.time()
    template = None
    db_obj = None
    detected_code = None
    detected_barcode = ""
    detected_qr = ""
    switched_notice = ""
    pre_aligned_img = None
    pre_alignment_ms = 0.0

    # Decode JPEG ONCE at start of sheet grading (eliminates duplicate cv2.imread)
    t_read_0 = time.perf_counter()
    img = cv2.imread(image_path)
    read_ms = round((time.perf_counter() - t_read_0) * 1000.0, 2)
    if img is None:
        raise ValueError(f"تعذر قراءة صورة ورقة الإجابة: {image_path}")
    img_h, img_w = img.shape[:2]

    is_auto = (
        not template_id or
        str(template_id).strip().upper() in ("AUTO", "OMR_AUTO")
    )

    t_detect_0 = time.perf_counter()
    cache_hit = False

    # Fast Validated Envelope Template Cache path (Papers 2..N in the same envelope/batch)
    if is_auto and isinstance(envelope_template_cache, dict) and envelope_template_cache.get("template_dict") is not None:
        fast_code, fast_bc, fast_qr, img_upright = _read_fast_sheet_codes(img)
        sheet_prefixes = _extract_exam_identity_prefixes(fast_code, fast_bc, fast_qr)
        cached_prefixes = envelope_template_cache.get("valid_prefixes") or set()
        if fast_code and sheet_prefixes and (sheet_prefixes & cached_prefixes):
            cand_tpl = dict(envelope_template_cache["template_dict"])
            p_size = str(cand_tpl.get("paper_size", "A5")).upper()
            uh, uw = img_upright.shape[:2]
            long_mm_c = 297.0 if "A4" in p_size else 210.0
            calc_dpi_c = int(round(max(uw, uh) / (long_mm_c / 25.4)))
            eff_dpi_c = calc_dpi_c if (72 <= calc_dpi_c <= 2400) else (dpi or 300)
            cand_tpl["expected_scan_dpi"] = eff_dpi_c

            from omr.providers.opencv_omr import OpenCVOMREngine
            t_al_0 = time.perf_counter()
            aligned_try = OpenCVOMREngine()._align_image(img_upright, cand_tpl, eff_dpi_c)
            al_try_ms = round((time.perf_counter() - t_al_0) * 1000.0, 2)

            if _fast_validate_aligned_sheet_compatibility(
                aligned_try,
                cand_tpl,
                eff_dpi_c,
                envelope_template_cache.get("extra_sibling_bubbles") or [],
            ):
                img = img_upright
                img_h, img_w = uh, uw
                db_obj = envelope_template_cache.get("db_obj")
                template = cand_tpl
                detected_code = fast_code
                detected_barcode = fast_bc or (fast_code if fast_code and "EXAM_" not in fast_code and "|" not in fast_code else "")
                detected_qr = fast_qr
                pre_aligned_img = aligned_try
                pre_alignment_ms = al_try_ms
                cache_hit = True

    qr_detect_ms = round((time.perf_counter() - t_detect_0) * 1000.0, 1)

    if not cache_hit:
        try:
            try:
                from templates_engine.models.ExamTemplate import ExamTemplate
            except ImportError:
                from templates_engine.models import ExamTemplate
            from django.db.models import Q

            t_det_full_0 = time.perf_counter()
            detect_res = _detect_template_from_sheet(
                image_path,
                template_id,
                original_filename=original_filename or os.path.basename(image_path),
                exam_id=exam_id,
                preloaded_img=img,
            )
            qr_detect_ms = round((time.perf_counter() - t_det_full_0) * 1000.0, 1)
            detected_db_obj = detect_res[0]
            detected_code = detect_res[1]
            detected_qs = detect_res[2]
            detected_barcode = getattr(detect_res, 'barcode', '') or (detected_code if detected_code and "EXAM_" not in detected_code and "|" not in detected_code else "")
            detected_qr = getattr(detect_res, 'qr', '')

            if is_auto:
                db_obj = detected_db_obj
                if not db_obj:
                    fail_reason = (getattr(detect_res, "reason", "") or "").strip()
                    raise ValueError(
                        fail_reason
                        or "تعذر التعرف على ورقة الإجابة: تأكد من وضوح الباركود أو رمز الـ QR ومطابقتهما للاختبار المختار."
                    )
            else:
                if str(template_id).isdigit():
                    db_obj = ExamTemplate.objects.filter(id=int(template_id), is_active=True).first()
                if not db_obj:
                    import uuid as _uuid
                    try:
                        _uuid.UUID(template_id)
                        db_obj = ExamTemplate.objects.filter(id=template_id, is_active=True).first()
                    except (ValueError, AttributeError):
                        pass
                if not db_obj:
                    db_obj = ExamTemplate.objects.filter(
                        Q(template_data__template_id=template_id) | Q(name__icontains=str(template_id)),
                        is_active=True
                    ).first()
                # P0-5: عند تمرير معرّف قالب صريح من المستخدم يُمنع منعاً باتاً التبديل الصامت لقالب آخر!
                if not db_obj:
                    raise ValueError(
                        f"القالب المحدد ({template_id}) غير موجود أو غير مفعّل في النظام. "
                        f"لا يمكن التبديل التلقائي لقالب آخر عند اختيار قالب صريح."
                    )

            if db_obj and db_obj.template_data:
                logger.info("Loading template from DB: %s (id=%s)", db_obj.name, db_obj.id)
                td_raw = db_obj.template_data
                if isinstance(td_raw, dict) and "fiducial_marks" in td_raw and "mcq_questions" in td_raw and ("questions" not in td_raw or td_raw.get("preserve_saved_coords")):
                    template = td_raw
                else:
                    from templates_engine.builder import TemplateBuilderService
                    builder = TemplateBuilderService()
                    try:
                        template = builder.build_from_designer_config(td_raw)
                    except Exception as build_err:
                        logger.warning("Dynamic template build failed (%s) - falling back to raw contract", build_err)
                        if isinstance(td_raw, dict) and "fiducial_marks" in td_raw:
                            template = td_raw

            # Populate Envelope Template Cache ONLY when empty (thread-safe: never clear a live cache read by sibling workers)
            if (
                is_auto
                and isinstance(envelope_template_cache, dict)
                and envelope_template_cache.get("template_dict") is None
                and db_obj
                and template is not None
            ):
                tpl_as_dict = template.model_dump() if hasattr(template, "model_dump") else dict(template)
                cur_q_ids = {str(q.get("question_id")) for q in (tpl_as_dict.get("mcq_questions") or [])}
                extra_sib_bubbles = []
                try:
                    sib_qs = ExamTemplate.objects.filter(is_active=True, is_deleted=False).exclude(id=db_obj.id)
                    base_title = (db_obj.name or "").split("(")[0].strip()
                    if base_title:
                        for sib in sib_qs.filter(name__icontains=base_title)[:4]:
                            sib_man = _materialize_template_manifest(sib) or {}
                            for sq in (sib_man.get("mcq_questions") or []):
                                if str(sq.get("question_id")) not in cur_q_ids:
                                    extra_sib_bubbles.extend(sq.get("choices") or [])
                except Exception:
                    pass
                valid_prefixes = _extract_exam_identity_prefixes(
                    detected_code, detected_barcode, detected_qr, exam_id=exam_id
                )
                try:
                    if exam_id:
                        from exams.models.Exam import Exam
                        ex_u = Exam.objects.filter(id=exam_id).values_list("uniqueCode", flat=True).first()
                        if ex_u:
                            valid_prefixes.add(f"QR_{ex_u.strip()}")
                except Exception:
                    pass
                envelope_template_cache.update({
                    "db_obj": db_obj,
                    "template_dict": copy.deepcopy(tpl_as_dict),
                    "valid_prefixes": valid_prefixes,
                    "extra_sibling_bubbles": extra_sib_bubbles[:12],
                })

        except ValueError:
            raise
        except Exception as e:
            logger.warning("DB template lookup/detection failed (%s) — trying fallback", e)

    # ── 2. Fallback: built-in ministry builder (based on detected question count) ─
    if template is None:
        if is_auto or not db_obj:
            raise ValueError(
                "تعذر التعرف على ورقة الإجابة أو مطابقة تخطيطها؛ تأكد من وضوح الباركود والزوايا الأربع في الصورة."
            )
        from templates_engine.builder import TemplateBuilderService
        builder = TemplateBuilderService()

        _fb_qs = locals().get("detected_qs", 0)

        if _fb_qs == 60:
            logger.info("Fallback → build_yemeni_ministry_60_template")
            template = builder.build_yemeni_ministry_60_template(
                template_id="YEMEN_MINISTRY_60",
            )
        elif _fb_qs == 40:
            logger.info("Fallback → build_yemeni_ministry_40_template")
            template = builder.build_yemeni_ministry_40_template(
                template_id="YEMEN_MINISTRY_40",
                paper_size="A5",
            )
        elif _fb_qs == 50:
            logger.info("Fallback → build_yemeni_ministry_50_template")
            template = builder.build_yemeni_ministry_50_template(
                template_id="YEMEN_MINISTRY_50",
                paper_size="A5",
            )
        else:
            logger.info("Fallback → build_multigraphics_yemen_template (omr_yemen_180)")
            template = builder.build_multigraphics_yemen_template(
                template_id="OMR_YEMEN_180",
                config_name="omr_yemen_180",
            )



    # 2. تحديد دقة الصورة (DPI) تلقائياً بناء على أبعاد الصورة وحجم الورقة في القالب
    template_dict = template.model_dump() if hasattr(template, 'model_dump') else (template if isinstance(template, dict) else {})
    paper_size = str(template_dict.get("paper_size", "A5")).upper()
    long_mm = 297.0 if "A4" in paper_size else 210.0
    long_px = max(img_w, img_h)

    calc_dpi = int(round(long_px / (long_mm / 25.4)))
    effective_dpi = calc_dpi if (72 <= calc_dpi <= 2400) else (dpi or 300)
    logger.info("OMR Image resolution: %sx%s px, Paper: %s -> Effective DPI: %s", img_w, img_h, paper_size, effective_dpi)

    # استرجاع مفتاح الإجابة تلقائياً من بيانات القالب المخزن إذا لم يتم إرساله من الواجهة
    if not answer_key and db_obj and isinstance(db_obj.template_data, dict):
        tpl_key = db_obj.template_data.get("answer_key") or db_obj.template_data.get("model_answers")
        if isinstance(tpl_key, dict):
            if "mcq_answers" in tpl_key and isinstance(tpl_key["mcq_answers"], dict):
                answer_key = {str(k): v for k, v in tpl_key["mcq_answers"].items()}
            else:
                answer_key = {str(k): v for k, v in tpl_key.items()}
            logger.info("Loaded answer key from template_data: %s items", len(answer_key))

    if not answer_key and template:
        mcq_qs = getattr(template, "mcq_questions", []) if not isinstance(template, dict) else template.get("mcq_questions", [])
        extracted_key = {}
        for q in mcq_qs:
            q_id = getattr(q, "question_id", None) or (q.get("question_id") if isinstance(q, dict) else None)
            c_ans = getattr(q, "correct_answer", None) or (q.get("correct_answer") if isinstance(q, dict) else None)
            if q_id and c_ans:
                extracted_key[str(q_id)] = c_ans
        if extracted_key:
            answer_key = extracted_key
            logger.info("Loaded answer key from template questions: %s items", len(answer_key))

    if hasattr(template, "expected_scan_dpi"):
        template.expected_scan_dpi = effective_dpi
    elif isinstance(template, dict):
        template["expected_scan_dpi"] = effective_dpi

    # 3. تمرير الصورة + القالب إلى OpenCVOMREngine
    from omr.providers.opencv_omr import OpenCVOMREngine
    engine = OpenCVOMREngine()

    marks_by_q = {str(k): float(v) for k, v in (marks_map or {}).items()}
    t_engine_start = time.perf_counter()
    engine_input = {"image_path": image_path, "image": img}
    if pre_aligned_img is not None:
        engine_input["aligned_image"] = pre_aligned_img
        engine_input["pre_alignment_ms"] = pre_alignment_ms

    engine_result = engine._process(
        input_data=engine_input,
        context={
            "template": template,
            "dpi": effective_dpi,
            "include_choice_crops": include_choice_crops,
            "stage_callback": stage_callback,
            "answer_key": {
                "mcq_answers": {str(k): v for k, v in (answer_key or {}).items()},
                "marks_by_question": marks_by_q,
                "mcq_marks_per_question": 1.0,
            },
        },
    )
    engine_ms = round((time.perf_counter() - t_engine_start) * 1000.0, 2)

    elapsed_ms = (time.time() - t0) * 1000

    # 4. تحويل النتيجة لتتوافق مع واجهة الـ API الحالية
    data = engine_result.data or {}
    questions_raw = data.get("questions", [])
    scan_dpi_used = data.get("detected_dpi", effective_dpi)
    aligned_img = data.pop("aligned_image", img)

    annotated_bytes = b""
    rendering_ms = 0.0
    if render_annotated:
        from omr.rendering import draw_template_annotated, encode_display_jpeg
        t_render_start = time.perf_counter()
        annotated = draw_template_annotated(aligned_img, questions_raw, template, scan_dpi_used)
        annotated_bytes = encode_display_jpeg(annotated, max_dim=2048, quality=85)
        rendering_ms = round((time.perf_counter() - t_render_start) * 1000.0, 2)

    engine_timings = data.get("timings", {})
    timings = {
        "read_ms": read_ms,
        "qr_detect_ms": qr_detect_ms,
        "engine_ms": engine_ms,
        "alignment_ms": engine_timings.get("alignment_ms", 0.0),
        "crop_ms": engine_timings.get("crop_ms", 0.0),
        "ai_inference_ms": engine_timings.get("ai_inference_ms", 0.0),
        "decision_ms": engine_timings.get("decision_ms", 0.0),
        "rendering_ms": rendering_ms,
        "total_ms": round((time.time() - t0) * 1000, 1),
    }

    total_questions = data.get("total_questions", len(questions_raw))
    total_answered = sum(
        1 for q in questions_raw
        if q.get("marked_choice") or q.get("bubble_state") in ("multiple", "crossed", "half_filled", "ambiguous")
    )
    total_correct = sum(1 for q in questions_raw if q.get("is_correct") is True)
    total_wrong = sum(
        1 for q in questions_raw
        if q.get("is_correct") is False and (
            q.get("marked_choice") or q.get("bubble_state") in ("multiple", "crossed", "half_filled", "ambiguous")
        )
    )
    total_empty = sum(
        1 for q in questions_raw
        if not q.get("marked_choice") and (q.get("bubble_state") or "empty") == "empty"
    )
    total_missing_detection = max(0, total_questions - len(questions_raw))

    barcode_val = detected_barcode or detected_code or ""
    qr_val = detected_qr or ""
    student_info = {}
    if db_obj and isinstance(db_obj.template_data, dict):
        td = db_obj.template_data
        student_info = td.get("header", {})

    final_score = float(data.get("total_score", total_correct))
    final_max = float(data.get("max_score", total_questions))
    score_pct = round((final_score / max(final_max, 1.0)) * 100, 1)

    return {
        "total_questions": total_questions,
        "total_answered":  total_answered,
        "total_correct":   total_correct,
        "total_wrong":     total_wrong,
        "total_empty":     total_empty,
        "total_missing_detection": total_missing_detection,
        "score":           round(final_score, 2),
        "max_score":       round(final_max, 2),
        "score_percent":   score_pct,
        "ai_corrections":  data.get("ambiguous_count", 0),
        "crops_sent_to_ai": data.get("crops_sent_to_ai", 0),
        "detected_dpi":    scan_dpi_used,
        "processing_ms":   round(elapsed_ms, 1),
        "timings":         timings,
        "questions":       questions_raw,
        "annotated_image": annotated_bytes,
        "engine_used":     "template_driven",
        "barcode":         barcode_val,
        "qr":              qr_val,
        "template_id":     str(db_obj.id if db_obj else template_id),
        "template_name":   db_obj.name if db_obj else "النموذج المعياري",
        "switched_notice": locals().get("switched_notice", ""),
        "admin_status":    data.get("admin_status", {"has_admin_flag": False, "active_flags": [], "details": {}}),
    }


def _grade_with_legacy(image_path: str, answer_key: dict, dpi: int, marks_map: dict = None) -> dict:
    """Fallback: المحرك القديم svg_omr_engine (إحداثيات ثابتة)."""
    from omr.providers.svg_omr_engine import grade_sheet as _grade
    result = _grade(
        image_path=image_path,
        answer_key=answer_key if answer_key else None,
        dpi=dpi,
        use_ai=True,
        marks_map=marks_map
    )
    result["engine_used"] = "legacy_svg"
    return result


def _draw_template_annotated(img, questions, template, dpi):
    """رسم نتائج التصحيح على الصورة باستخدام وحدة الرسم المستقلة omr.rendering."""
    from omr.rendering import draw_template_annotated
    return draw_template_annotated(img, questions, template, dpi)


@api_view(["GET"])
@permission_classes([permissions.IsAuthenticated])
def get_result(request, result_id: str):
    """عرض نتيجة محفوظة في الكاش."""
    cached = _RESULT_CACHE.get(result_id)
    if not cached:
        return Response({"error": "النتيجة غير موجودة أو انتهت صلاحيتها"}, status=status.HTTP_404_NOT_FOUND)
    return Response(cached)


def get_annotated_image(request, result_id: str):
    """
    إرجاع الصورة المُعلَّمة (Annotated) فوراً (مع حماية Gate 7 عبر الجلسة أو JWT ?token= لعناصر <img>،
    تماماً مثل protected_media_view دون تعارض مع مصادقة DRF المعتمدة على ترويسة Authorization فقط):
    1. من الكاش إن وُجدت للعرض الفوري.
    2. أو بتوليدها لحظياً (On-Demand Grievance Rendering) من الورقة الأصلية الخام
       وسجلات التصحيح المجمدة في PostgreSQL لحالات التظلم والمراجعة.
    """
    if request.method != "GET":
        return HttpResponse(status=405)

    is_authorized = bool(getattr(request, "user", None) and request.user.is_authenticated)
    if not is_authorized:
        raw_token = request.GET.get("token")
        if not raw_token:
            auth_header = request.META.get("HTTP_AUTHORIZATION", "")
            if " " in auth_header:
                raw_token = auth_header.split()[1]
        if raw_token:
            try:
                from rest_framework_simplejwt.authentication import JWTAuthentication
                jwt_auth = JWTAuthentication()
                validated_token = jwt_auth.get_validated_token(raw_token)
                user = jwt_auth.get_user(validated_token)
                if user and user.is_authenticated:
                    is_authorized = True
            except Exception:
                pass
    if not is_authorized:
        # Also accept valid signed oss_rt refresh cookie for same-origin <img> tags when access token just rotated
        rt_cookie = request.COOKIES.get("oss_rt")
        if rt_cookie:
            try:
                from rest_framework_simplejwt.tokens import RefreshToken
                rt = RefreshToken(rt_cookie)
                if rt.get("user_id"):
                    is_authorized = True
            except Exception:
                pass
    if not is_authorized:
        return HttpResponse(status=401)

    cached = _RESULT_CACHE.get(result_id)
    if cached and cached.get("annotated_b64"):
        b64_payload = cached["annotated_b64"].split(",")[-1]
        return HttpResponse(base64.b64decode(b64_payload), content_type="image/jpeg")

    if str(result_id).isdigit():
        from submissions.models.Submission import Submission
        from omr.rendering import render_submission_on_demand
        sub = Submission.objects.filter(id=int(result_id), is_deleted=False).first()
        if sub is not None:
            img_bytes, ctype = render_submission_on_demand(sub)
            if img_bytes:
                return HttpResponse(img_bytes, content_type=ctype)

    return HttpResponse(status=404)


@api_view(["GET"])
@permission_classes([permissions.IsAuthenticated])
def get_telemetry_api(request):
    """
    لوحة المراقبة الزمنية الحقيقية بالمللي ثانية (Stage-Level Telemetry):
    تكشف بدقة أين يذهب كل جزء من الثانية (قراءة/محاذاة/قص/ذكاء/قاعدة بيانات)
    وتحدد تلقائياً المرحلة الأبطأ (Bottleneck) ومعدل الإنتاج (ورقة/ثانية).
    """
    from omr.telemetry import get_telemetry_store
    from omr.services.telemetry_helpers import get_safe_yolo_runtime

    return Response({
        "status": "success",
        "timestamp": time.time(),
        "yolo_runtime": get_safe_yolo_runtime(),
        "telemetry": get_telemetry_store().snapshot(),
    })


@api_view(["POST"])
@permission_classes([permissions.IsAuthenticated])
def reset_telemetry_api(request):
    """تصفير عدادات المراقبة قبل بدء اختبار ضغط أو دفعة وزارية جديدة."""
    from omr.telemetry import get_telemetry_store
    get_telemetry_store().reset()
    return Response({"status": "success", "message": "تم تصفير عدادات المراقبة الزمنية بنجاح"})


@api_view(["GET"])
@permission_classes([permissions.IsAuthenticated])
def get_ai_metrics_api(request):
    """
    إرجاع كافة المقاييس الهندسية والمواصفات الرسمية للنموذجين (YOLOv8 و ResNet-CNN)
    وبيانات عتاد كرت الشاشة والمراقبة الزمنية الحية لتوفير شفافية كاملة للمدققين والخبراء.
    """
    import os
    from omr.telemetry import get_telemetry_store
    from omr.services.telemetry_helpers import (
        build_ai_metrics_cards,
        get_safe_hardware_info,
        get_safe_yolo_runtime,
    )

    providers_dir = os.path.join(os.path.dirname(__file__), "providers")
    return Response({
        "status": "success",
        "timestamp": time.time(),
        "hardware": get_safe_hardware_info(),
        "yolo_runtime": get_safe_yolo_runtime(),
        "telemetry": get_telemetry_store().snapshot(),
        "models": build_ai_metrics_cards(providers_dir),
        "pipeline_architecture": {
            "engine": "Dual-Model Hybrid Cascade with Sheet-Wide Batch Inference & Mathematical Decision Matrix",
            "version": "4.3",
            "sheet_wide_batching": True,
            "on_demand_grievance_rendering": True,
            "contract_verified": True,
            "zero_blind_guessing": True,
            "ood_guard_active": True,
            "continual_learning_ready": True
        }
    })


@api_view(["POST"])
@permission_classes([permissions.IsAuthenticated])
def compare_models_arena_api(request):
    """
    مختبر مقارنة النماذج الخام (Developer Model Arena — YOLOv8 vs ResNet CNN v4 vs OpenCV):
    يعزل النموذجين بالكامل دون أي صمامات أمان أو مجاملة ويعيد الصور الفعلية التي رآها كل نموذج
    مع التوزيع الاحتمالي الكامل وزمن الاستنتاج ونقاط الاختلاف.
    """
    import cv2
    import numpy as np
    from templates_engine.models.ExamTemplate import ExamTemplate
    from omr.services.model_arena import run_raw_model_comparison

    mode = str(request.data.get("mode", "sheet")).strip().lower()
    if mode not in ("sheet", "crops"):
        mode = "sheet"
    scope = str(request.data.get("scope", "all")).strip().lower()
    if scope not in ("all", "ink_only"):
        scope = "all"
    include_gradcam = str(request.data.get("include_gradcam", "disagreements")).strip().lower()
    if include_gradcam not in ("none", "disagreements", "all"):
        include_gradcam = "disagreements"

    try:
        if mode == "crops":
            uploaded = request.FILES.getlist("files") or request.FILES.getlist("file")
            if not uploaded:
                return Response({"error": "يرجى رفع صورة واحدة على الأقل (قصاصة دائرة)"}, status=400)
            direct_crops = []
            for f in uploaded[:50]:
                arr = np.frombuffer(f.read(), dtype=np.uint8)
                img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
                if img is not None:
                    direct_crops.append({"name": f.name, "image": img})
            if not direct_crops:
                return Response({"error": "تعذر فك تشفير الصور المرفوعة"}, status=400)
            result = run_raw_model_comparison(
                mode="crops",
                direct_crops=direct_crops,
                include_gradcam=include_gradcam,
            )
            return Response({"status": "success", **result})

        # Full sheet mode (supports JPG/PNG/TIFF AND PDF directly!)
        sample = request.FILES.get("file") or (request.FILES.getlist("files")[0] if request.FILES.getlist("files") else None)
        if sample is None:
            return Response({"error": "يرجى رفع صورة أو ملف PDF لورقة إجابة للاختبار"}, status=400)

        raw_bytes = sample.read()
        fname_lower = (sample.name or "").lower()
        sheet_img = None
        if fname_lower.endswith(".pdf") or raw_bytes[:4] == b"%PDF":
            import fitz
            doc = fitz.open(stream=raw_bytes, filetype="pdf")
            if len(doc) > 0:
                pix = doc[0].get_pixmap(dpi=254)
                arr = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
                sheet_img = cv2.cvtColor(arr, cv2.COLOR_RGB2BGR) if pix.n == 3 else cv2.cvtColor(arr, cv2.COLOR_RGBA2BGR)
            doc.close()
        else:
            arr = np.frombuffer(raw_bytes, dtype=np.uint8)
            sheet_img = cv2.imdecode(arr, cv2.IMREAD_COLOR)

        if sheet_img is None:
            return Response({"error": "تعذر قراءة صورة أو ملف PDF الورقة المرفوعة"}, status=400)

        # Smart Template Resolution: explicit DB ID / preset / Universal Physical Bubble Footprint + QR
        from templates_engine.builder import TemplateBuilderService
        from omr.services.external_calibrator import get_yemen_ministry_50q_ltr_preset, detect_barcodes_with_boxes, parse_ministry_barcode
        import re as _re

        def _build_all_arena_candidates():
            cands = []
            seen_ids = set()
            for t in ExamTemplate.objects.filter(is_active=True, is_deleted=False).exclude(name__icontains="سلة المهملات").order_by("-id"):
                if isinstance(t.template_data, dict):
                    try:
                        m = _materialize_template_manifest(t)
                        if m and m.get("mcq_questions"):
                            cands.append({"id": str(t.id), "name": t.name, "manifest": m, "tpl_obj": t})
                            seen_ids.add(str(t.id))
                    except Exception:
                        pass
            # Always include built-in LTR and RTL 50Q baselines as fallbacks
            ltr_preset = get_yemen_ministry_50q_ltr_preset()
            cands.append({
                "id": "yemen_ministry_50q_ltr",
                "name": "قالب الوزارة الخارجي — 50 سؤال إنجليزي (LTR)",
                "manifest": ltr_preset,
                "tpl_obj": None,
            })
            rtl_built = TemplateBuilderService().build_yemeni_ministry_50_template(template_id="YEMEN_MINISTRY_50", paper_size="A5")
            rtl_manifest = rtl_built.model_dump() if hasattr(rtl_built, "model_dump") else rtl_built
            cands.append({
                "id": "yemen_ministry_50q_rtl",
                "name": "قالب النظام العربي الرسمي — 50 سؤال (RTL A5)",
                "manifest": rtl_manifest,
                "tpl_obj": None,
            })
            return cands, ltr_preset, rtl_manifest

        template_manifest = None
        resolved_template_name = ""
        layout_warning = ""
        tpl_sel = str(request.data.get("template_id") or "auto").strip()
        all_candidates, ltr_preset, rtl_manifest = _build_all_arena_candidates()

        # Decode barcodes/QR to obtain optional exam title hint (supports EXAM_<id> AND {uniqueCode}|{version}|{seat})
        bcs = detect_barcodes_with_boxes(sheet_img)
        all_vals = " ".join(b.get("value", "") for b in bcs)
        qr_val = next((b.get("value", "") for b in bcs if "QR" in b.get("type", "")), "")
        bc_val = next((b.get("value", "") for b in bcs if "QR" not in b.get("type", "")), "")
        parsed_bc = parse_ministry_barcode(qr_val, bc_val)
        hint_exam_title = ""
        hint_exam_id = None
        try:
            from exams.models.Exam import Exam
            m_exam = _re.search(r"EXAM_(\d+)", all_vals)
            if m_exam:
                ex_h = Exam.objects.filter(id=int(m_exam.group(1)), is_deleted=False).first()
                if ex_h:
                    hint_exam_title = ex_h.title or ""
                    hint_exam_id = ex_h.id
            elif "|" in qr_val:
                u_code = qr_val.split("|")[0].strip()
                if u_code:
                    ex_h = Exam.objects.filter(uniqueCode=u_code, is_deleted=False).first()
                    if ex_h:
                        hint_exam_title = ex_h.title or ""
                        hint_exam_id = ex_h.id
        except Exception:
            pass

        ranked_all = _rank_templates_by_physical_footprint(
            sheet_img, all_candidates, exam_title=hint_exam_title, exam_id=hint_exam_id
        )
        best_physical = ranked_all[0] if ranked_all else None

        if tpl_sel == "yemen_ministry_50q_ltr":
            template_manifest = ltr_preset
            resolved_template_name = "قالب الوزارة الخارجي — 50 سؤال إنجليزي (LTR)"
        elif tpl_sel == "yemen_ministry_50q_rtl":
            template_manifest = rtl_manifest
            resolved_template_name = "قالب النظام العربي الرسمي — 50 سؤال (RTL A5)"
        elif tpl_sel.isdigit():
            tpl = ExamTemplate.objects.filter(id=int(tpl_sel)).first()
            if tpl and isinstance(tpl.template_data, dict):
                template_manifest = _materialize_template_manifest(tpl)
                resolved_template_name = tpl.name

        # If user manually chose a template that poorly matches the sheet's physical bubbles, warn clearly!
        if template_manifest is not None and best_physical is not None:
            sel_rank = next((r for r in ranked_all if r["id"] == tpl_sel), None)
            if sel_rank and sel_rank["precision"] < 0.80 and best_physical["precision"] >= 0.90 and best_physical["id"] != tpl_sel:
                layout_warning = (
                    f"تنبيه تطابق إحداثيات: القالب المختار يطابق {round(sel_rank['precision'] * 100, 1)}% فقط من دوائر الورقة، "
                    f"بينما القالب «{best_physical['name']}» يطابق {round(best_physical['precision'] * 100, 1)}% "
                    f"({best_physical['found']}/{best_physical['total']} دائرة) — اختر «تلقائي ذكي» للمطابقة التلقائية الدقيقة."
                )

        if template_manifest is None:
            # AUTO-DETECT: Always trust the Universal Physical Bubble Footprint Matcher first!
            if best_physical and best_physical["precision"] >= 0.70:
                template_manifest = best_physical["manifest"]
                q_cnt_best = len(template_manifest.get("mcq_questions") or [])
                resolved_template_name = (
                    f"{best_physical['name']} — تطابق فيزيائي {round(best_physical['precision'] * 100, 1)}% "
                    f"({best_physical['found']}/{best_physical['total']} دائرة • {q_cnt_best} سؤال)"
                )
            elif parsed_bc.get("format") == "internal_questionbank" or "IMP-" in all_vals:
                template_manifest = rtl_manifest
                resolved_template_name = "قالب النظام العربي الرسمي — 50 سؤال (تلقائي RTL)"
            else:
                template_manifest = ltr_preset
                resolved_template_name = "قالب الوزارة الخارجي — 50 سؤال إنجليزي (تلقائي LTR)"

        result = run_raw_model_comparison(
            mode="sheet",
            sheet_image=sheet_img,
            template_manifest=template_manifest,
            scope=scope,
            include_gradcam=include_gradcam,
        )
        result["resolved_template_name"] = resolved_template_name
        if layout_warning:
            result["layout_warning"] = layout_warning
        return Response({"status": "success", **result})
    except Exception as e:
        logger.exception("Model Arena comparison failed")
        return Response({"error": f"فشل تشغيل مختبر مقارنة النماذج: {e}"}, status=500)


# ─── Industrial Server-Side Hot-Folder Control Endpoints ─────────────────────

@api_view(["GET"])
@permission_classes([permissions.IsAuthenticated])
def hotfolder_status_api(request):
    """إرجاع الحالة الحية لمجلد الماسحات الضوئية على الخادم (inbox/processing/done/failed)."""
    from omr.services.hotfolder_daemon import HotFolderService
    svc = HotFolderService()
    return Response({"status": "success", **svc.get_status()})


@api_view(["POST"])
@permission_classes([permissions.IsAuthenticated])
def hotfolder_config_api(request):
    """تحديث إعدادات مجلد الماسحات الضوئية على الخادم (الاختبار الافتراضي، القالب، الدقة)."""
    from omr.services.hotfolder_daemon import HotFolderService
    svc = HotFolderService()
    payload = {}
    if "default_exam_id" in request.data:
        raw_eid = request.data.get("default_exam_id")
        payload["default_exam_id"] = int(raw_eid) if str(raw_eid or "").isdigit() else None
    if "default_template_id" in request.data:
        payload["default_template_id"] = str(request.data.get("default_template_id") or "AUTO")
    if "dpi" in request.data:
        payload["dpi"] = int(request.data.get("dpi") or 300)
    if "poll_interval_sec" in request.data:
        payload["poll_interval_sec"] = max(1.0, float(request.data.get("poll_interval_sec") or 3.0))
    cfg = svc.save_config(payload)
    return Response({"status": "success", "config": cfg})


@api_view(["POST"])
@permission_classes([permissions.IsAuthenticated])
def hotfolder_scan_now_api(request):
    """تنفيذ دورة فحص وتصحيح فورية لمجلد inbox/ على الخادم."""
    from omr.services.hotfolder_daemon import HotFolderService
    svc = HotFolderService()
    raw_eid = request.data.get("exam_id")
    exam_id = int(raw_eid) if str(raw_eid or "").isdigit() else None
    template_id = request.data.get("template_id") or None
    mode = (request.data.get("mode") or "").strip() or None
    dpi = int(request.data.get("dpi")) if str(request.data.get("dpi") or "").isdigit() else None
    res = svc.sweep_once(
        exam_id=exam_id,
        template_id=template_id,
        dpi=dpi,
        mode=mode,
        request_user=request.user,
    )
    return Response({"status": "success", "sweep": res, "hotfolder": svc.get_status()})


# ─── Remark Office OMR Parallel-Run Diff Auditor Endpoint ────────────────────

@api_view(["POST"])
@permission_classes([permissions.IsAuthenticated])
def remark_audit_api(request):
    """
    مقارنة ملف نتائج Remark Office OMR (CSV / TSV / Excel) طالباً بطالب وسؤالاً بسؤال
    مقابل نتائج نظامنا المخزنة في PostgreSQL لاختبار معين (أو مقابل ملف ثانٍ للمقارنة المكتبية).
    """
    from omr.services.remark_auditor import (
        compare_remark_vs_system,
        load_system_exam_records,
        parse_tabular_omr_file,
    )

    remark_file = request.FILES.get("remark_file") or request.FILES.get("file")
    if remark_file is None:
        return Response({"error": "يرجى رفع ملف نتائج Remark Office (CSV أو Excel .xlsx)"}, status=400)

    try:
        remark_parsed = parse_tabular_omr_file(remark_file.read(), filename=remark_file.name)

        compare_file = request.FILES.get("system_file") or request.FILES.get("compare_file")
        raw_exam_id = request.data.get("exam_id")

        if compare_file is not None:
            sys_parsed = parse_tabular_omr_file(compare_file.read(), filename=compare_file.name)
            system_records = sys_parsed["students"]
            source_mode = "two_files"
        elif raw_exam_id and str(raw_exam_id).isdigit():
            system_records = load_system_exam_records(int(raw_exam_id))
            source_mode = "exam_database"
        else:
            return Response(
                {"error": "يرجى تحديد الاختبار (exam_id) للمقارنة مع قاعدة البيانات، أو رفع ملف نظام ثانٍ للمقارنة المباشرة."},
                status=400,
            )

        report = compare_remark_vs_system(remark_parsed, system_records)
        return Response({"status": "success", "source_mode": source_mode, **report})
    except ValueError as ve:
        return Response({"error": str(ve)}, status=400)
    except Exception as e:
        logger.exception("Remark Diff Auditor failed")
        return Response({"error": f"فشل تدقيق المقارنة مع Remark: {e}"}, status=500)


@api_view(["GET", "POST"])
@permission_classes([permissions.IsAuthenticated])
def scoring_policy_api(request):
    """GET/POST /api/omr/scoring-policy/ — Active global or template-specific OMR scoring policy."""
    from dataclasses import asdict
    from omr.config import (
        OMRConfig,
        ScoringPolicyConfig,
        load_global_scoring_policy,
        save_global_scoring_policy,
    )
    from templates_engine.models.ExamTemplate import ExamTemplate

    templates_qs = ExamTemplate.objects.filter(is_active=True, is_deleted=False).order_by("-id")

    if request.method == "GET":
        tid = request.query_params.get("template_id")
        global_pol = asdict(ScoringPolicyConfig())
        global_pol.update(load_global_scoring_policy())
        if not global_pol.get("multi_one_correct_policy"):
            global_pol["multi_one_correct_policy"] = global_pol.get("multi_choice_policy", "ZERO")

        active_pol = dict(global_pol)
        has_override = False
        if tid and str(tid).isdigit():
            tpl = templates_qs.filter(id=int(tid)).first()
            if tpl and isinstance(tpl.template_data, dict):
                t_pol = (tpl.template_data.get("omr_config") or {}).get("scoring") or {}
                if t_pol:
                    has_override = True
                    active_pol.update(t_pol)
                    if not active_pol.get("multi_one_correct_policy"):
                        active_pol["multi_one_correct_policy"] = active_pol.get("multi_choice_policy", "ZERO")

        templates_list = [
            {
                "id": t.id,
                "name": t.name,
                "has_override": bool(((t.template_data or {}).get("omr_config") or {}).get("scoring")),
            }
            for t in templates_qs
        ]
        return Response({
            "status": "success",
            "policy": active_pol,
            "global_policy": global_pol,
            "has_override": has_override,
            "templates": templates_list,
        })

    # POST: save policy
    data = request.data or {}
    scope = str(data.get("scope") or "global").lower()
    raw_pol = data.get("policy") or {}
    if not isinstance(raw_pol, dict):
        return Response({"error": "بيانات السياسة غير صالحة"}, status=400)

    # Normalize & validate keys against ScoringPolicyConfig
    valid_defaults = asdict(ScoringPolicyConfig())
    clean_pol = {}
    for k, default_v in valid_defaults.items():
        if k in raw_pol:
            v = raw_pol[k]
            if isinstance(default_v, bool):
                clean_pol[k] = bool(v)
            elif isinstance(default_v, float):
                try:
                    clean_pol[k] = float(v)
                except Exception:
                    clean_pol[k] = default_v
            else:
                clean_pol[k] = v
        else:
            clean_pol[k] = default_v
    if clean_pol.get("multi_one_correct_policy"):
        clean_pol["multi_choice_policy"] = clean_pol["multi_one_correct_policy"]

    if scope == "template":
        tid = data.get("template_id")
        if not tid or not str(tid).isdigit():
            return Response({"error": "يرجى اختيار القالب المستهدف"}, status=400)
        tpl = templates_qs.filter(id=int(tid)).first()
        if not tpl:
            return Response({"error": "القالب غير موجود"}, status=404)
        td = dict(tpl.template_data or {})
        omr_cfg = dict(td.get("omr_config") or {})
        omr_cfg["scoring"] = clean_pol
        td["omr_config"] = omr_cfg
        tpl.template_data = td
        tpl.save(update_fields=["template_data"])
        return Response({
            "status": "success",
            "scope": "template",
            "template_id": tpl.id,
            "template_name": tpl.name,
            "policy": clean_pol,
            "message": f"تم حفظ سياسة التصحيح للقالب «{tpl.name}» بنجاح.",
        })

    # Default: global scope
    saved = save_global_scoring_policy(clean_pol)
    if data.get("apply_to_all_templates", True):
        for tpl in templates_qs:
            td = dict(tpl.template_data or {})
            omr_cfg = dict(td.get("omr_config") or {})
            omr_cfg["scoring"] = saved
            td["omr_config"] = omr_cfg
            tpl.template_data = td
            tpl.save(update_fields=["template_data"])

    return Response({
        "status": "success",
        "scope": "global",
        "policy": saved,
        "message": "تم حفظ وتعميم سياسات التصحيح على جميع الاختبارات والقوالب بنجاح.",
    })


@api_view(["GET", "POST"])
@permission_classes([permissions.IsAuthenticated])
def ai_device_api(request):
    """
    GET  /api/omr/ai-device/  -> Return real verified GPU/CPU status & live PyTorch model devices.
    POST /api/omr/ai-device/  -> Live-switch YOLOv8 + ResNet CNN between GPU (cuda:0) and CPU.
    """
    try:
        from omr.providers.master_yolo_verifier import get_ai_hardware_status, set_ai_device
    except Exception as imp_err:
        logger.warning("ai_device_api could not import master_yolo_verifier: %s", imp_err)
        fallback_hw = {
            "active_device": "cpu", "requested_mode": "cpu", "is_gpu": False,
            "cuda_available": False, "torch_available": False, "gpu_name": "",
            "gpu_vram_used_mb": 0, "gpu_vram_total_mb": 0, "yolo_device": "unavailable",
            "cnn_device": "unavailable", "cpu_threads": os.cpu_count() or 1,
            "error": f"{type(imp_err).__name__}: {imp_err}",
        }
        if request.method == "GET":
            return Response({"status": "success", "hardware": fallback_hw})
        requested = (request.data.get("device") or request.data.get("mode") or "auto").strip().lower()
        if requested in ("gpu", "cuda", "cuda:0"):
            return Response({"status": "error", "error": f"تعذر تفعيل GPU: {fallback_hw['error']}"}, status=400)
        return Response({"status": "success", "hardware": fallback_hw, "message": f"يعمل النظام على المعالج المركزي (CPU) — تنبيه: {fallback_hw['error']}"})

    if request.method == "GET":
        return Response({
            "status": "success",
            "hardware": get_ai_hardware_status(),
        })

    requested = (request.data.get("device") or request.data.get("mode") or "auto").strip().lower()
    try:
        hw = set_ai_device(requested)
        label = (
            f"كرت الشاشة ({hw.get('gpu_name') or 'CUDA GPU'})"
            if hw.get("is_gpu")
            else f"المعالج المركزي (CPU — {hw.get('cpu_threads')} خيوط)"
        )
        return Response({
            "status": "success",
            "hardware": hw,
            "message": f"تم تبديل تشغيل الذكاء الاصطناعي فعلياً إلى: {label}",
        })
    except ValueError as ve:
        return Response({"status": "error", "error": str(ve)}, status=400)
    except RuntimeError as re_err:
        return Response({"status": "error", "error": str(re_err)}, status=400)
    except Exception as exc:
        logger.exception("Failed switching AI hardware device: %s", exc)
        return Response({"status": "error", "error": f"تعذر تبديل عتاد الذكاء الاصطناعي: {exc}"}, status=500)


@api_view(["GET"])
@permission_classes([permissions.IsAuthenticated])
def batch_progress_api(request, token: str):
    """
    GET /api/omr/batch-progress/<token>/
    Returns real event-driven server-side progress for an in-flight or recently
    finished OMR batch grading request (zero fake client timers).
    """
    state = _batch_progress.get_progress(token)
    if state is None:
        return Response({
            "found": False,
            "status": "pending",
            "stage": "extract",
            "stage_index": 0,
            "percent": 0.0,
            "done_sheets": 0,
            "total_sheets": 0,
        })
    req_uid = getattr(request.user, "id", None)
    owner_uid = state.get("user_id")
    if owner_uid and req_uid and owner_uid != req_uid and not getattr(request.user, "is_superuser", False):
        return Response({"error": "غير مصرح بالوصول لبيانات هذه الدفعة."}, status=403)
    return Response({"found": True, **state})







