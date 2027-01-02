"""
Imported Ready-Made Exam Models ViewSet (Zero-Mix Hybrid Architecture).

Endpoint base: /api/exams/imported-models/
Actions:
- GET  /template/?mode=single|multi_sheet
- POST /parse-preview/
- POST /commit/
- POST /{exam_id}/append/
- POST /{exam_id}/replace-version/{version_id}/
- DELETE /{exam_id}/delete-version/{version_id}/
- POST /{exam_id}/rollback-batch/{batch_id}/
"""

import base64, json, logging, uuid
logger = logging.getLogger(__name__)
from django.core.files.base import ContentFile
from django.db import transaction
from django.db.models import Q
from django.http import HttpResponse
from rest_framework import status
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS
from exams.serializers.Exam import ExamSerializer

from bank.models.Answer import Answer
from bank.models.AuditLog import AuditLog
from bank.models.Question import Question
from exams.models.Exam import Exam
from exams.models.ExamModelImportBatch import ExamModelImportBatch
from exams.models.ExamQuestionOrder import ExamQuestionOrder
from exams.models.ExamVersion import ExamVersion
from exams.services.excel_models_parser import (
    build_existing_exam_fingerprints,
    build_ready_models_template_xlsx,
    parse_ministry_package_entries,
    parse_uploaded_excel_models,
    validate_and_audit_models,
)
from exams.services.subject_guard import (
    annotate_models_subject_mismatch,
    get_exam_subject_name,
)
from exams.services.archive_unpacker import is_archive_filename, unpack_archive_to_entries
from exams.services.ministry_package import (
    EXCEL_EXTENSIONS,
    IMAGE_EXTENSIONS,
    _decode_zip_filename,
    is_ignored_system_file,
)


def _decode_data_uri_to_content_file(image_ref: str, filename_prefix: str):
    """
    Loads an image reference into a Django ContentFile.
    Supports:
    1. Staged media URLs (`/media/staged_ready_models/<uuid32>.<ext>`) with strict filename validation.
    2. Base64 data URIs (`data:image/png;base64,...`).
    """
    import os
    import re
    from django.conf import settings as django_settings

    if not image_ref or not isinstance(image_ref, str):
        return None

    # 1. Staged image path from parse-preview
    if "staged_ready_models/" in image_ref:
        clean_name = os.path.basename(image_ref.split("?", 1)[0])
        if not re.match(r"^[a-f0-9]{32}\.(png|jpg|jpeg|gif|webp)$", clean_name):
            return None
        staged_path = os.path.join(django_settings.MEDIA_ROOT, "staged_ready_models", clean_name)
        if not os.path.isfile(staged_path):
            return None
        try:
            ext = clean_name.rsplit(".", 1)[1]
            with open(staged_path, "rb") as fp:
                raw = fp.read()
            return ContentFile(raw, name=f"{filename_prefix}_{uuid.uuid4().hex[:8]}.{ext}")
        except Exception:
            return None

    # 2. Legacy base64 data URI
    if not image_ref.startswith("data:"):
        return None
    try:
        header, b64_data = image_ref.split(",", 1)
        ext = "png"
        if "jpeg" in header or "jpg" in header:
            ext = "jpg"
        elif "gif" in header:
            ext = "gif"
        elif "webp" in header:
            ext = "webp"
        raw = base64.b64decode(b64_data)
        return ContentFile(raw, name=f"{filename_prefix}_{uuid.uuid4().hex[:8]}.{ext}")
    except Exception:
        return None


def _resolve_school_and_legacy_subject(raw_subject_id):
    """Resolve SchoolSubject directly without fabricating new UniversitySubject rows."""
    if not raw_subject_id:
        return None, None
    from academic.models.schools.SchoolSubject import SchoolSubject
    from academic.models.universities.UniversitySubject import UniversitySubject as Subject

    ssub = SchoolSubject.objects.filter(id=int(raw_subject_id), is_deleted=False).first()
    if not ssub:
        return None, None

    legacy_sub = (
        Subject.objects.filter(name_ar=ssub.name_ar, is_deleted=False).first()
        or (Subject.objects.filter(subject_code=ssub.subject_code, is_deleted=False).first() if ssub.subject_code else None)
    )
    return ssub, legacy_sub


def _resolve_exam_subject(institution_type: str, raw_subject_id, raw_semester_subject_id=None, raw_institute_subject_id=None):
    """
    Resolves SchoolSubject / InstituteSubject / UniversitySemesterSubject / UniversitySubject
    into a valid academic.UniversitySubject instance for Exam.subject FK (or None for school).
    """
    from academic.models.universities.UniversitySubject import UniversitySubject as Subject
    from django.db.models import Max

    def _next_free_subject_order(preferred=None):
        active_orders = set(
            Subject.objects.filter(is_deleted=False).values_list("subject_order", flat=True)
        )
        if preferred is not None and preferred not in active_orders and 1 <= int(preferred) <= 1000:
            return int(preferred)
        max_order = Subject.objects.filter(is_deleted=False).aggregate(m=Max("subject_order"))["m"] or 0
        cand = max_order + 1
        while cand in active_orders:
            cand += 1
        return min(cand, 1000)

    if institution_type == "school" and raw_subject_id:
        _, legacy_sub = _resolve_school_and_legacy_subject(raw_subject_id)
        return legacy_sub

    if institution_type == "university" and raw_semester_subject_id:
        from academic.models.universities.UniversitySemesterSubject import UniversitySemesterSubject
        ss = UniversitySemesterSubject.objects.select_related("fk_subject").filter(id=int(raw_semester_subject_id)).first()
        if ss and ss.fk_subject:
            return ss.fk_subject

    if institution_type == "institute" and (raw_institute_subject_id or raw_subject_id):
        from academic.models.institutes.InstituteSubject import InstituteSubject
        iid = raw_institute_subject_id or raw_subject_id
        isub = InstituteSubject.objects.filter(id=int(iid)).first()
        if isub:
            sub = Subject.objects.filter(name_ar=isub.name_ar, is_deleted=False).first()
            if not sub:
                candidate_code = getattr(isub, "subject_code", None) or f"INST_{isub.id}"
                if Subject.objects.filter(subject_code=candidate_code, is_deleted=False).exists():
                    candidate_code = f"INST_{isub.id}_{uuid.uuid4().hex[:4].upper()}"
                sub = Subject.objects.create(
                    name_ar=isub.name_ar,
                    name_en=getattr(isub, "name_en", "") or "",
                    subject_code=candidate_code,
                    subject_order=_next_free_subject_order(getattr(isub, "subject_order", None)),
                )
            return sub

    if raw_subject_id:
        return Subject.objects.filter(id=int(raw_subject_id), is_deleted=False).first()
    return None


def _bulk_create_version_questions(exam: Exam, version: ExamVersion, questions: list, user) -> int:
    """
    High-performance atomic persistence of all Questions, Answers, and ExamQuestionOrders
    for ONE ExamVersion using `bulk_create` (~40x fewer SQL queries than per-row saves).
    Safely saves ImageField files before bulk_create and cleans up written media files
    if any DB error triggers a transaction rollback.
    """
    import os

    if not questions:
        return 0

    v_code = version.versionCode
    q_objs = []
    q_meta = []  # parallel list: (order_idx, mark_val, options_list)
    written_media_paths = []
    creator = user if (user and getattr(user, "is_authenticated", False)) else None

    try:
        for idx, q_item in enumerate(questions, start=1):
            order_idx = int(q_item.get("order_index") or idx)
            mark_val = float(q_item.get("mark") or 1.0)
            q_type = q_item.get("question_type") or Question.TypeChoices.SINGLE_CHOICE
            options = q_item.get("options") or []

            is_true_val = None
            if q_type == Question.TypeChoices.TRUE_FALSE:
                correct_idx = q_item.get("correct_option_index")
                if correct_idx is not None:
                    is_true_val = (int(correct_idx) == 0)

            q_obj = Question(
                content=q_item.get("content") or "",
                section_header=q_item.get("section_header") or None,
                questionType=q_type,
                defaultMark=mark_val,
                isTrue=is_true_val,
                answerText=q_item.get("answer_text") or None,
                institution_type=exam.institution_type or "school",
                status=Question.StatusChoices.READY_MODEL,
                source_origin=Question.SourceOriginChoices.IMPORTED_MODEL,
                is_locked=True,
                createdBy=creator,
            )
            img_file = _decode_data_uri_to_content_file(
                q_item.get("image"),
                f"exam{exam.id}_v{v_code}_q{order_idx}",
            )
            if img_file:
                q_obj.image.save(img_file.name, img_file, save=False)
                if q_obj.image and q_obj.image.path:
                    written_media_paths.append(q_obj.image.path)

            q_objs.append(q_obj)
            q_meta.append((order_idx, mark_val, options))

        # 1 SQL query inserts all Questions and populates primary keys (PostgreSQL RETURNING)
        Question.objects.bulk_create(q_objs, batch_size=250)

        a_objs = []
        qo_objs = []
        for q_obj, (order_idx, mark_val, options) in zip(q_objs, q_meta):
            qo_objs.append(
                ExamQuestionOrder(
                    examVersion=version,
                    question=q_obj,
                    orderIndex=order_idx,
                    assigned_mark=mark_val,
                )
            )
            for o_idx, opt in enumerate(options):
                a_obj = Answer(
                    question=q_obj,
                    text=opt.get("text") or "",
                    isTrue=bool(opt.get("is_true")),
                    order_index=o_idx,
                )
                opt_img = _decode_data_uri_to_content_file(
                    opt.get("image"),
                    f"exam{exam.id}_v{v_code}_q{order_idx}_opt{o_idx}",
                )
                if opt_img:
                    a_obj.image.save(opt_img.name, opt_img, save=False)
                    if a_obj.image and a_obj.image.path:
                        written_media_paths.append(a_obj.image.path)
                a_objs.append(a_obj)

        if a_objs:
            Answer.objects.bulk_create(a_objs, batch_size=500)
        ExamQuestionOrder.objects.bulk_create(qo_objs, batch_size=500)
        return len(q_objs)
    except Exception:
        for p in written_media_paths:
            try:
                if os.path.isfile(p):
                    os.remove(p)
            except OSError:
                pass
        raise


def _persist_single_model(exam: Exam, model_payload: dict, batch: ExamModelImportBatch, user):
    """
    Atomically persists ONE ready-made ExamVersion with dedicated isolated Question + Answer + ExamQuestionOrder records
    using bulk_create and computes its cryptographic SHA-256 content_hash.
    """
    v_code = str(model_payload.get("version_code") or f"M{str(model_payload.get('sequence_order', 1)).zfill(2)}").strip()
    seq_order = int(model_payload.get("sequence_order") or 1)
    display_label = str(model_payload.get("display_label") or v_code).strip()

    soft_deleted = (
        ExamVersion._base_manager.filter(
            exam=exam, versionCode__iexact=v_code, is_deleted=True
        ).first()
    )
    if soft_deleted:
        ExamQuestionOrder.objects.filter(examVersion=soft_deleted, is_deleted=False).update(is_deleted=True)
        soft_deleted.is_deleted = False
        soft_deleted.versionCode = v_code
        soft_deleted.sequence_order = soft_deleted.sequence_order or seq_order
        soft_deleted.display_label = display_label
        soft_deleted.source_file_name = model_payload.get("source_file_name") or None
        soft_deleted.source_sheet_name = model_payload.get("source_sheet_name") or None
        soft_deleted.import_batch = batch
        soft_deleted.difficulty_profile = "mixed"
        soft_deleted.key_status = ExamVersion.KeyStatus.DRAFT
        soft_deleted.save()
        version = soft_deleted
    else:
        version = ExamVersion.objects.create(
            exam=exam,
            versionCode=v_code,
            sequence_order=seq_order,
            display_label=display_label,
            source_file_name=model_payload.get("source_file_name") or None,
            source_sheet_name=model_payload.get("source_sheet_name") or None,
            import_batch=batch,
            difficulty_profile="mixed",
            key_status=ExamVersion.KeyStatus.DRAFT,
        )

    questions = model_payload.get("questions", [])
    created_q_count = _bulk_create_version_questions(exam, version, questions, user)

    # Compute & store SHA-256 content fingerprint
    version.content_hash = version.compute_content_hash()
    version.save(update_fields=["content_hash"])
    return version, created_q_count


class ImportedExamModelsMVS(AllMVS):
    """Ready-Made Exam Models Excel Import & Management API."""
    queryset = Exam.objects.all()
    serializer_class = ExamSerializer
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    @action(detail=False, methods=["get"], url_path="template")
    def download_template(self, request):
        mode = request.query_params.get("mode", "single")
        xlsx_bytes = build_ready_models_template_xlsx(mode=mode)
        fname = "ready_exam_models_multi_sheet_template.xlsx" if mode == "multi_sheet" else "ready_exam_model_single_template.xlsx"
        resp = HttpResponse(
            xlsx_bytes,
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        resp["Content-Disposition"] = f'attachment; filename="{fname}"'
        return resp

    @action(detail=False, methods=["get"], url_path="check-existing")
    def check_existing(self, request):
        """
        Checks if a draft Ready-Made Exam (`creation_mode='imported_models'`, `is_approved=False`)
        already exists for the selected (institution_type, year, subject, class_track) so the UI can
        prevent accidental duplicate exams and offer 1-click append into the existing exam.
        """
        institution_type = request.query_params.get("institution_type") or "school"
        year_id = request.query_params.get("year")
        subject_id = request.query_params.get("subject")
        semester_subject_id = request.query_params.get("semester_subject")
        institute_subject_id = request.query_params.get("institute_subject")
        class_track_id = request.query_params.get("class_track")

        if not year_id or not (subject_id or semester_subject_id or institute_subject_id):
            return Response({"success": True, "matches": []})

        if institution_type == "school":
            school_sub_obj, resolved_subject = _resolve_school_and_legacy_subject(subject_id)
            if not school_sub_obj:
                return Response({"success": True, "matches": []})
            subj_q = Q(school_subject=school_sub_obj)
            if resolved_subject:
                subj_q |= Q(subject=resolved_subject)
        else:
            resolved_subject = _resolve_exam_subject(
                institution_type=institution_type,
                raw_subject_id=subject_id,
                raw_semester_subject_id=semester_subject_id,
                raw_institute_subject_id=institute_subject_id,
            )
            if not resolved_subject:
                return Response({"success": True, "matches": []})
            subj_q = Q(subject=resolved_subject)

        qs = Exam.objects.filter(
            Q(creation_mode="imported_models") | Q(is_approved=True),
            is_deleted=False,
            institution_type=institution_type,
            year_id=year_id,
        ).filter(subj_q).select_related("subject", "school_subject", "year", "class_track").order_by("-is_approved", "-created_at")

        if institution_type == "school" and class_track_id:
            qs = qs.filter(class_track_id=class_track_id)

        matches = []
        for ex in qs[:5]:
            vs = list(
                ExamVersion.objects.filter(exam=ex, is_deleted=False)
                .order_by("sequence_order", "versionCode", "id")
                .values("id", "versionCode", "sequence_order", "display_label")
            )
            max_seq = max((v["sequence_order"] for v in vs), default=0)
            matches.append({
                "id": ex.id,
                "title": ex.title,
                "is_approved": bool(ex.is_approved),
                "total_marks": float(ex.total_marks or 0),
                "subject_name": (
                    ex.school_subject.name_ar
                    if ex.school_subject
                    else (ex.subject.name_ar if ex.subject else "")
                ),
                "year_name": str(ex.year) if ex.year else "",
                "class_track_name": str(ex.class_track) if ex.class_track else "",
                "models_count": len(vs),
                "version_codes": [v["versionCode"] for v in vs],
                "next_sequence": max_seq + 1,
            })

        selected_subject_name = ""
        if institution_type == "school" and school_sub_obj:
            selected_subject_name = school_sub_obj.name_ar or ""
        elif resolved_subject:
            selected_subject_name = resolved_subject.name_ar or ""

        return Response({
            "success": True,
            "selected_subject_name": selected_subject_name,
            "matches": matches,
        })

    @action(detail=False, methods=["post"], url_path="stage-image")
    def stage_image(self, request):
        """
        Stages a single manually uploaded image from the preview UI into
        `MEDIA_ROOT/staged_ready_models/<uuid32>.<ext>` so the operator can attach
        or replace an image on any question prior to commit.
        """
        from exams.services.excel_reader import save_staged_image

        up_file = request.FILES.get("file") or request.FILES.get("image")
        if not up_file:
            return Response({"success": False, "message": "يرجى اختيار ملف صورة."}, status=status.HTTP_400_BAD_REQUEST)
        if not up_file.name.lower().endswith(IMAGE_EXTENSIONS):
            return Response({"success": False, "message": "صيغة الصورة غير مدعومة (PNG/JPG/WEBP/GIF)."}, status=status.HTTP_400_BAD_REQUEST)

        ext = up_file.name.rsplit(".", 1)[-1].lower()
        staged_url = save_staged_image(up_file.read(), ext)
        return Response({
            "success": True,
            "image": staged_url,
            "file_name": up_file.name,
        })

    @action(detail=False, methods=["post"], url_path="parse-preview")
    def parse_preview(self, request):
        files = request.FILES.getlist("files") or ([request.FILES["file"]] if "file" in request.FILES else [])
        if not files:
            return Response({"success": False, "message": "يرجى إرفاق ملف Excel واحد على الأقل (.xlsx أو .xls)."}, status=status.HTTP_400_BAD_REQUEST)

        import_mode = request.data.get("import_mode") or "separate_files"
        raw_sheets = request.data.get("selected_sheets")
        selected_sheets = None
        if raw_sheets:
            try:
                selected_sheets = json.loads(raw_sheets) if isinstance(raw_sheets, str) else list(raw_sheets)
            except Exception:
                selected_sheets = None

        raw_col_map = request.data.get("column_map")
        custom_col_map = None
        if raw_col_map:
            try:
                custom_col_map = json.loads(raw_col_map) if isinstance(raw_col_map, str) else dict(raw_col_map)
            except Exception:
                custom_col_map = None

        expected_marks = request.data.get("expected_total_marks")
        try:
            expected_marks = float(expected_marks) if expected_marks not in (None, "", "null") else None
        except (ValueError, TypeError):
            expected_marks = None

        start_seq = int(request.data.get("start_sequence") or 1)
        existing_codes = set()
        raw_existing = request.data.get("existing_version_codes")
        if raw_existing:
            try:
                parsed_ex = json.loads(raw_existing) if isinstance(raw_existing, str) else list(raw_existing)
                existing_codes = set(parsed_ex)
            except Exception:
                pass

        exam_id = request.data.get("exam_id")
        existing_fps = {}
        target_subject_name = ""
        if exam_id:
            target_exam = Exam.objects.select_related("school_subject", "subject").filter(pk=exam_id, is_deleted=False).first()
            if target_exam:
                target_subject_name = get_exam_subject_name(target_exam)
                if expected_marks is None and target_exam.total_marks:
                    expected_marks = float(target_exam.total_marks)
            db_versions = ExamVersion.objects.filter(exam_id=exam_id, is_deleted=False)
            existing_codes.update(db_versions.values_list("versionCode", flat=True))
            existing_fps = build_existing_exam_fingerprints(exam_id)
            max_seq = db_versions.order_by("-sequence_order").values_list("sequence_order", flat=True).first() or 0
            if start_seq <= max_seq:
                start_seq = max_seq + 1
        elif request.data.get("expected_subject_name"):
            target_subject_name = str(request.data.get("expected_subject_name")).strip()

        # Optional relative paths sent by browser Folder Upload (`webkitdirectory`)
        raw_rel_paths = request.POST.getlist("relative_paths")
        if len(raw_rel_paths) == 1 and raw_rel_paths[0].strip().startswith("["):
            try:
                raw_rel_paths = json.loads(raw_rel_paths[0])
            except Exception:
                pass

        has_archive = any(is_archive_filename(f.name) for f in files)
        has_folder_paths = bool(raw_rel_paths) and any("/" in str(p).replace("\\", "/") for p in raw_rel_paths)
        has_images = any(f.name.lower().endswith(IMAGE_EXTENSIONS) for f in files)
        use_package_pipeline = (import_mode == "ministry_package") or has_archive or has_folder_paths or has_images

        try:
            if use_package_pipeline:
                entries = []
                for idx, f in enumerate(files):
                    low = f.name.lower()
                    if is_archive_filename(f.name):
                        entries.extend(unpack_archive_to_entries(f.name, f.read(), _decode_zip_filename, is_ignored_system_file))
                    else:
                        rel_path = (
                            str(raw_rel_paths[idx])
                            if idx < len(raw_rel_paths) and raw_rel_paths[idx]
                            else f.name
                        )
                        if is_ignored_system_file(rel_path):
                            continue
                        if low.endswith(EXCEL_EXTENSIONS) or low.endswith(IMAGE_EXTENSIONS):
                            entries.append((rel_path, f.read()))

                result = parse_ministry_package_entries(
                    entries=entries,
                    custom_column_map=custom_col_map,
                    expected_total_marks=expected_marks,
                    existing_version_codes=existing_codes,
                    existing_content_fingerprints=existing_fps,
                    start_sequence=start_seq,
                )
                top_dirs = sorted({str(p).replace("\\", "/").split("/")[1] for p, _ in entries if len(str(p).replace("\\", "/").split("/")) >= 3})
                logger.info(
                    "parse_preview ministry_package: files=%d rel_paths=%d entries=%d top_dirs=%d (%s) models=%d",
                    len(files), len(raw_rel_paths), len(entries), len(top_dirs), top_dirs[:10], len(result.get("models") or []),
                )
                annotate_models_subject_mismatch(result.get("models") or [], result.get("validation_report"), target_subject_name)
                return Response({"success": True, "effective_import_mode": "ministry_package", **result})

            file_pairs = []
            for f in files:
                if is_ignored_system_file(f.name):
                    continue
                if not f.name.lower().endswith(EXCEL_EXTENSIONS):
                    return Response(
                        {"success": False, "message": f"الملف '{f.name}' غير مدعوم. يرجى استخدام صيغة Excel (.xlsx أو .xls أو .xlsm) أو أرشيف (.zip)."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
                file_pairs.append((f.name, f.read()))

            result = parse_uploaded_excel_models(
                uploaded_files=file_pairs,
                import_mode=import_mode,
                selected_sheets=selected_sheets,
                custom_column_map=custom_col_map,
                expected_total_marks=expected_marks,
                existing_version_codes=existing_codes,
                existing_content_fingerprints=existing_fps,
                start_sequence=start_seq,
            )
            annotate_models_subject_mismatch(result.get("models") or [], result.get("validation_report"), target_subject_name)
            return Response({"success": True, "effective_import_mode": import_mode, **result})
        except Exception as exc:
            return Response({"success": False, "message": f"تعذر قراءة الملفات المرفوعة: {exc}"}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=["post"], url_path="commit")
    def commit(self, request):
        """
        Atomically creates a Ready-Made Exam (`creation_mode='imported_models'`),
        an ExamModelImportBatch, and all validated ExamVersions + isolated Questions/Answers.
        """
        data = request.data
        models_list = data.get("models") or []
        if not models_list:
            return Response({"success": False, "message": "لا توجد نماذج جاهزة للحفظ."}, status=status.HTTP_400_BAD_REQUEST)

        institution_type = data.get("institution_type") or "school"
        year_id = data.get("year") or data.get("year_id")
        if not year_id:
            from academic.models.common.AcademicYear import AcademicYear
            active_year = AcademicYear.objects.filter(is_active=True, is_deleted=False).first() or AcademicYear.objects.filter(is_deleted=False).first()
            year_id = active_year.id if active_year else None
        if not year_id:
            return Response({"success": False, "message": "يرجى تحديد العام الدراسي."}, status=status.HTTP_400_BAD_REQUEST)

        school_sub_obj = None
        if institution_type == "school":
            school_sub_obj, subject_obj = _resolve_school_and_legacy_subject(
                data.get("school_subject") or data.get("subject") or data.get("subject_id")
            )
            if not school_sub_obj:
                return Response({"success": False, "message": "يرجى تحديد المادة الدراسية."}, status=status.HTTP_400_BAD_REQUEST)
        else:
            subject_obj = _resolve_exam_subject(
                institution_type=institution_type,
                raw_subject_id=data.get("subject") or data.get("subject_id"),
                raw_semester_subject_id=data.get("semester_subject") or data.get("semester_subject_id"),
                raw_institute_subject_id=data.get("institute_subject") or data.get("institute_subject_id"),
            )
            if not subject_obj:
                return Response({"success": False, "message": "يرجى تحديد المادة الدراسية."}, status=status.HTTP_400_BAD_REQUEST)

        expected_marks = data.get("total_marks")
        try:
            expected_marks = float(expected_marks) if expected_marks not in (None, "", "null") else None
        except (ValueError, TypeError):
            expected_marks = None

        from exams.services.ready_models_import_job_io import check_approved_exam_conflict
        raw_ct = data.get("class_track") or data.get("class_track_id")
        if (conflict := check_approved_exam_conflict(
            institution_type=institution_type, year_id=int(year_id),
            school_subject_id=school_sub_obj.id if school_sub_obj else None,
            subject_id=subject_obj.id if subject_obj else None, class_track_id=int(raw_ct) if raw_ct else None,
        )):
            return Response(conflict, status=status.HTTP_409_CONFLICT)

        # Re-run Zero-Trust server-side validation gate strictly before writing ANY DB rows
        report = validate_and_audit_models(
            models_list,
            expected_total_marks=expected_marks,
            strict_media_check=True,
        )
        if not report["can_commit"]:
            return Response(
                {
                    "success": False,
                    "message": f"يتعذر الحفظ لوجود ({report['total_errors']}) أخطاء يجب تصحيحها أولاً.",
                    "validation_report": report,
                    "models": models_list,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        display_subj_name = (school_sub_obj.name_ar if school_sub_obj else None) or (subject_obj.name_ar if subject_obj else "")
        subj_id_token = (school_sub_obj.id if school_sub_obj else None) or (subject_obj.id if subject_obj else 0)
        final_total_marks = expected_marks or report.get("computed_total_marks") or 50.0
        title = (data.get("title") or "").strip()
        if not title:
            title = f"اختبار {display_subj_name} (نماذج جاهزة)"

        class_track_id = data.get("class_track") or data.get("class_track_id") or None
        class_subject_id = None
        if institution_type == "school" and class_track_id and school_sub_obj:
            from academic.models.schools.SchoolClassSubject import SchoolClassSubject
            cs = SchoolClassSubject.objects.filter(
                class_track_id=int(class_track_id),
                school_subject_id=school_sub_obj.id,
                is_deleted=False,
            ).first()
            if cs:
                class_subject_id = cs.id
        import_mode = data.get("import_mode") or ExamModelImportBatch.ImportModeChoices.SEPARATE_FILES
        unique_code = f"IMP-{subj_id_token}-{uuid.uuid4().hex[:8].upper()}"
        user = request.user if request.user.is_authenticated else None

        with transaction.atomic():
            exam = Exam.objects.create(
                uniqueCode=unique_code,
                title=title,
                institution_type=institution_type,
                year_id=int(year_id),
                subject=subject_obj,
                school_subject=school_sub_obj,
                class_subject_id=class_subject_id,
                class_track_id=int(class_track_id) if class_track_id else None,
                bloom_enabled=False,
                models_mode="uniform",
                creation_mode="imported_models",
                distribution_policy="continuous_ordered_by_hall",
                total_marks=final_total_marks,
                is_approved=False,
            )

            files_summary = [
                {
                    "version_code": m.get("version_code"),
                    "display_label": m.get("display_label"),
                    "file_name": m.get("source_file_name"),
                    "sheet_name": m.get("source_sheet_name"),
                    "questions_count": m.get("questions_count", 0),
                    "total_marks": m.get("total_marks", 0),
                }
                for m in models_list
            ]

            # Persist optional shared auxiliary assets (e.g. Physics constants banners) permanently
            persisted_aux = []
            raw_aux = data.get("shared_auxiliary_assets") or []
            if isinstance(raw_aux, list) and raw_aux:
                import os
                from django.conf import settings as django_settings
                aux_dir = os.path.join(django_settings.MEDIA_ROOT, "exam_aux_assets")
                os.makedirs(aux_dir, exist_ok=True)
                for idx_a, aux_item in enumerate(raw_aux, start=1):
                    if not isinstance(aux_item, dict):
                        continue
                    cf = _decode_data_uri_to_content_file(aux_item.get("image"), f"exam{exam.id}_aux{idx_a}")
                    if cf:
                        dest_path = os.path.join(aux_dir, cf.name)
                        with open(dest_path, "wb") as fp:
                            fp.write(cf.read())
                        persisted_aux.append({
                            "role": aux_item.get("role") or "constants",
                            "file_name": aux_item.get("file_name") or cf.name,
                            "image": f"/media/exam_aux_assets/{cf.name}",
                        })
            if persisted_aux:
                report = {**report, "shared_auxiliary_assets": persisted_aux}

            batch = ExamModelImportBatch.objects.create(
                exam=exam,
                uploaded_by=user,
                import_mode=import_mode,
                files_summary=files_summary,
                models_count=len(models_list),
                total_questions_count=report["total_questions"],
                validation_report=report,
                status=ExamModelImportBatch.StatusChoices.COMMITTED,
            )

            created_versions = []
            total_q_saved = 0
            for idx, m_payload in enumerate(models_list, start=1):
                m_payload["sequence_order"] = int(m_payload.get("sequence_order") or idx)
                ver, q_cnt = _persist_single_model(exam, m_payload, batch, user)
                total_q_saved += q_cnt
                created_versions.append({
                    "id": ver.id,
                    "versionCode": ver.versionCode,
                    "sequence_order": ver.sequence_order,
                    "display_label": ver.display_label,
                    "content_hash": ver.content_hash,
                    "questions_count": q_cnt,
                })

            batch.total_questions_count = total_q_saved
            batch.save(update_fields=["total_questions_count"])

            AuditLog.objects.create(
                user=user,
                action=AuditLog.ActionChoices.CREATE,
                resource_type="ExamModelImportBatch",
                resource_id=str(batch.id),
                description=f"استيراد ({len(created_versions)}) نموذج جاهز للاختبار '{exam.title}' بإجمالي ({total_q_saved}) سؤال.",
            )

            from exams.services.excel_reader import cleanup_staged_images_from_models
            transaction.on_commit(lambda _models=models_list: cleanup_staged_images_from_models(_models))

        return Response(
            {
                "success": True,
                "exam_id": exam.id,
                "exam_title": exam.title,
                "unique_code": exam.uniqueCode,
                "batch_id": batch.id,
                "models_count": len(created_versions),
                "total_questions": total_q_saved,
                "total_marks": exam.total_marks,
                "versions": created_versions,
                "message": f"تم حفظ {len(created_versions)} نموذجاً جاهزاً بنجاح ({total_q_saved} سؤالاً معزولاً وبصمة SHA-256).",
            },
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=["post"], url_path="append")
    def append_models(self, request, pk=None):
        """Appends additional ready-made models (a new batch) to an existing draft imported_models exam."""
        try:
            exam = Exam.objects.get(pk=pk, is_deleted=False)
        except Exam.DoesNotExist:
            return Response({"success": False, "message": "الاختبار غير موجود."}, status=status.HTTP_404_NOT_FOUND)

        if exam.is_approved:
            return Response({"success": False, "message": "الاختبار معتمد ومجمّد؛ لا يمكن إضافة نماذج جديدة بعد الاعتماد."}, status=status.HTTP_400_BAD_REQUEST)
        from exams.services.exam_approval_job_service import check_active_approval_job_guard
        if (lock_err := check_active_approval_job_guard(exam.id)):
            return Response(lock_err, status=status.HTTP_409_CONFLICT)
        if getattr(exam, "creation_mode", "bank_generated") != "imported_models":
            return Response({"success": False, "message": "هذا الإجراء متاح فقط للاختبارات المستوردة كنماذج جاهزة."}, status=status.HTTP_400_BAD_REQUEST)

        models_list = request.data.get("models") or []
        if not models_list:
            return Response({"success": False, "message": "لا توجد نماذج للإضافة."}, status=status.HTTP_400_BAD_REQUEST)

        existing_codes = set(ExamVersion.objects.filter(exam=exam, is_deleted=False).values_list("versionCode", flat=True))
        existing_fps = build_existing_exam_fingerprints(exam.id)
        report = validate_and_audit_models(
            models_list,
            expected_total_marks=exam.total_marks,
            existing_version_codes=existing_codes,
            existing_content_fingerprints=existing_fps,
            strict_media_check=True,
        )
        annotate_models_subject_mismatch(models_list, report, get_exam_subject_name(exam))
        if not report["can_commit"]:
            return Response(
                {
                    "success": False,
                    "message": f"يتعذر الإضافة لوجود ({report['total_errors']}) أخطاء.",
                    "validation_report": report,
                    "models": models_list,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        max_seq = ExamVersion.objects.filter(exam=exam, is_deleted=False).order_by("-sequence_order").values_list("sequence_order", flat=True).first() or 0
        user = request.user if request.user.is_authenticated else None
        import_mode = request.data.get("import_mode") or ExamModelImportBatch.ImportModeChoices.SEPARATE_FILES

        with transaction.atomic():
            # Persist optional shared auxiliary assets (e.g. Physics constants banners) if uploaded with this batch
            persisted_aux = []
            raw_aux = request.data.get("shared_auxiliary_assets") or []
            if isinstance(raw_aux, list) and raw_aux:
                import os
                from django.conf import settings as django_settings
                aux_dir = os.path.join(django_settings.MEDIA_ROOT, "exam_aux_assets")
                os.makedirs(aux_dir, exist_ok=True)
                for idx_a, aux_item in enumerate(raw_aux, start=1):
                    if not isinstance(aux_item, dict):
                        continue
                    cf = _decode_data_uri_to_content_file(aux_item.get("image"), f"exam{exam.id}_append_aux{idx_a}")
                    if cf:
                        dest_path = os.path.join(aux_dir, cf.name)
                        with open(dest_path, "wb") as fp:
                            fp.write(cf.read())
                        persisted_aux.append({
                            "role": aux_item.get("role") or "constants",
                            "file_name": aux_item.get("file_name") or cf.name,
                            "image": f"/media/exam_aux_assets/{cf.name}",
                        })
            if persisted_aux:
                report = {**report, "shared_auxiliary_assets": persisted_aux}

            batch = ExamModelImportBatch.objects.create(
                exam=exam,
                uploaded_by=user,
                import_mode=import_mode,
                files_summary=[
                    {
                        "version_code": m.get("version_code"),
                        "display_label": m.get("display_label"),
                        "file_name": m.get("source_file_name"),
                        "sheet_name": m.get("source_sheet_name"),
                        "questions_count": m.get("questions_count", 0),
                    }
                    for m in models_list
                ],
                models_count=len(models_list),
                total_questions_count=report["total_questions"],
                validation_report=report,
                status=ExamModelImportBatch.StatusChoices.COMMITTED,
            )

            created_versions = []
            for offset, m_payload in enumerate(models_list, start=1):
                m_payload["sequence_order"] = max_seq + offset
                ver, q_cnt = _persist_single_model(exam, m_payload, batch, user)
                created_versions.append({
                    "id": ver.id,
                    "versionCode": ver.versionCode,
                    "sequence_order": ver.sequence_order,
                    "display_label": ver.display_label,
                    "questions_count": q_cnt,
                })

            AuditLog.objects.create(
                user=user,
                action=AuditLog.ActionChoices.UPDATE,
                resource_type="ExamModelImportBatch",
                resource_id=str(batch.id),
                description=f"إضافة دفعة ({len(created_versions)}) نماذج جاهزة للاختبار '{exam.title}'.",
            )

            from exams.services.excel_reader import cleanup_staged_images_from_models
            transaction.on_commit(lambda _models=models_list: cleanup_staged_images_from_models(_models))

        return Response({
            "success": True,
            "batch_id": batch.id,
            "added_models": created_versions,
            "message": f"تمت إضافة {len(created_versions)} نموذجاً بنجاح إلى الاختبار.",
        })

    @action(detail=True, methods=["post"], url_path=r"replace-version/(?P<version_id>\d+)")
    def replace_version(self, request, pk=None, version_id=None):
        """Replaces ONE draft ready-made model from Excel, ZIP, or unpacked folder with images."""
        from exams.services.replace_model_service import (
            apply_model_replacement,
            parse_and_validate_replacement,
        )

        try:
            exam = Exam.objects.get(pk=pk, is_deleted=False)
            version = ExamVersion.objects.get(pk=version_id, exam=exam, is_deleted=False)
        except (Exam.DoesNotExist, ExamVersion.DoesNotExist):
            return Response({"success": False, "message": "الاختبار أو النموذج غير موجود."}, status=status.HTTP_404_NOT_FOUND)

        if exam.is_approved or version.key_status == ExamVersion.KeyStatus.FROZEN:
            return Response({"success": False, "message": "لا يمكن استبدال نموذج بعد اعتماد الاختبار وتجميد المفاتيح."}, status=status.HTTP_400_BAD_REQUEST)
        from exams.services.exam_approval_job_service import check_active_approval_job_guard
        if (lock_err := check_active_approval_job_guard(exam.id)):
            return Response(lock_err, status=status.HTTP_409_CONFLICT)

        files = request.FILES.getlist("files") or ([request.FILES["file"]] if "file" in request.FILES else [])
        raw_rel_paths = request.POST.getlist("relative_paths")
        error_payload, new_model, source_file_name = parse_and_validate_replacement(
            exam=exam,
            version=version,
            files=files,
            raw_rel_paths=raw_rel_paths,
        )
        if error_payload:
            return Response(error_payload, status=status.HTTP_400_BAD_REQUEST)

        user = request.user if request.user.is_authenticated else None
        q_count = apply_model_replacement(
            exam=exam,
            version=version,
            new_model=new_model,
            source_file_name=source_file_name,
            user=user,
            bulk_create_fn=_bulk_create_version_questions,
        )
        return Response({
            "success": True,
            "version_id": version.id,
            "version_code": version.versionCode,
            "questions_count": q_count,
            "content_hash": version.content_hash,
            "message": f"تم استبدال النموذج ({version.versionCode}) بنجاح وتحديث بصمته التشفيرية.",
        })

    @action(detail=True, methods=["delete"], url_path=r"delete-version/(?P<version_id>\d+)")
    def delete_version(self, request, pk=None, version_id=None):
        """Soft-deletes ONE draft ready-made model and its dedicated isolated questions."""
        try:
            exam = Exam.objects.get(pk=pk, is_deleted=False)
            version = ExamVersion.objects.get(pk=version_id, exam=exam, is_deleted=False)
        except (Exam.DoesNotExist, ExamVersion.DoesNotExist):
            return Response({"success": False, "message": "الاختبار أو النموذج غير موجود."}, status=status.HTTP_404_NOT_FOUND)

        if exam.is_approved or version.key_status == ExamVersion.KeyStatus.FROZEN:
            return Response({"success": False, "message": "لا يمكن حذف نموذج بعد اعتماد الاختبار وتجميد المفاتيح."}, status=status.HTTP_400_BAD_REQUEST)
        from exams.services.exam_approval_job_service import check_active_approval_job_guard
        if (lock_err := check_active_approval_job_guard(exam.id)):
            return Response(lock_err, status=status.HTTP_409_CONFLICT)

        user = request.user if request.user.is_authenticated else None
        with transaction.atomic():
            q_ids = list(ExamQuestionOrder.objects.filter(examVersion=version, is_deleted=False).values_list("question_id", flat=True))
            ExamQuestionOrder.objects.filter(examVersion=version, is_deleted=False).update(is_deleted=True)
            Question.objects.filter(id__in=q_ids, source_origin=Question.SourceOriginChoices.IMPORTED_MODEL).update(is_deleted=True)
            version.is_deleted = True
            version.save(update_fields=["is_deleted"])

            AuditLog.objects.create(
                user=user,
                action=AuditLog.ActionChoices.DELETE,
                resource_type="ExamVersion",
                resource_id=str(version.id),
                description=f"حذف النموذج الجاهز '{version.versionCode}' من مسودة الاختبار '{exam.title}'.",
            )

        return Response({"success": True, "message": f"تم حذف النموذج ({version.versionCode}) بنجاح."})

    @action(detail=True, methods=["post"], url_path=r"rollback-batch/(?P<batch_id>\d+)")
    def rollback_batch(self, request, pk=None, batch_id=None):
        from exams.services.import_batch_rollback_service import rollback_imported_models_batch
        return Response(*rollback_imported_models_batch(int(pk), int(batch_id), user=request.user))

    @action(detail=False, methods=["post"], url_path="start-commit-job")
    def start_commit_job(self, request):
        from exams.services.ready_models_import_job_service import start_ready_models_import_job
        return Response(*start_ready_models_import_job(request.data, user=request.user, operation_mode="commit"))

    @action(detail=True, methods=["post"], url_path="start-append-job")
    def start_append_job(self, request, pk=None):
        from exams.services.ready_models_import_job_service import start_ready_models_import_job
        return Response(*start_ready_models_import_job(request.data, user=request.user, operation_mode="append", target_exam_id=int(pk)))

    @action(detail=False, methods=["get"], url_path=r"import-job-status/(?P<job_id>\d+)")
    def import_job_status(self, request, job_id=None):
        from exams.services.ready_models_import_job_service import get_ready_import_job_status
        return Response(*get_ready_import_job_status(int(job_id)))

    @action(detail=False, methods=["get"], url_path="active-import-job")
    def active_import_job(self, request):
        from exams.services.ready_models_import_job_service import get_active_ready_import_job
        raw_id = request.query_params.get("exam_id")
        return Response(get_active_ready_import_job(user=request.user, target_exam_id=int(raw_id) if raw_id and str(raw_id).isdigit() else None))
