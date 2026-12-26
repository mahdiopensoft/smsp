"""Service helpers for replacing a single draft ready-made ExamVersion."""

import json

from django.db import transaction

from bank.models.AuditLog import AuditLog
from bank.models.Question import Question
from exams.models.ExamQuestionOrder import ExamQuestionOrder
from exams.services.excel_models_parser import (
    build_existing_exam_fingerprints,
    parse_ministry_package_entries,
    parse_uploaded_excel_models,
)
from exams.services.ministry_package import (
    EXCEL_EXTENSIONS,
    IMAGE_EXTENSIONS,
    is_ignored_system_file,
    unpack_zip_to_entries,
)
from exams.services.subject_guard import check_model_subject_mismatch, get_exam_subject_name


def parse_and_validate_replacement(exam, version, files, raw_rel_paths):
    """
    Parses an uploaded Excel file, ZIP archive, or unpacked model folder
    (with companion images via `relative_paths`), enforcing:
    - at least one supported file
    - exactly one model per replacement
    - SHA-256 semantic duplicate rejection against all active ExamVersions
      in the same exam (including the target version itself)
    - zero validation errors (`can_commit == True`)

    Returns `(error_payload_or_none, new_model_or_none, source_file_name_or_none)`.
    """
    if not files:
        return (
            {
                "success": False,
                "message": "يرجى إرفاق ملف Excel (.xls/.xlsx) أو أرشيف (.zip) أو مجلد نموذج كامل مع الصور.",
            },
            None,
            None,
        )

    rel_paths = list(raw_rel_paths or [])
    if len(rel_paths) == 1 and str(rel_paths[0]).strip().startswith("["):
        try:
            rel_paths = json.loads(rel_paths[0])
        except (ValueError, TypeError):
            rel_paths = []

    has_zip = any(f.name.lower().endswith(".zip") for f in files)
    has_folder_paths = bool(rel_paths) and any("/" in str(p).replace("\\", "/") for p in rel_paths)
    has_images = any(f.name.lower().endswith(IMAGE_EXTENSIONS) for f in files)
    use_package_pipeline = has_zip or has_folder_paths or has_images or len(files) > 1

    existing_fps = build_existing_exam_fingerprints(exam.id)

    try:
        if use_package_pipeline:
            entries = []
            for idx, f in enumerate(files):
                low = f.name.lower()
                if low.endswith(".zip"):
                    entries.extend(unpack_zip_to_entries(f.read()))
                else:
                    rel_path = (
                        str(rel_paths[idx])
                        if idx < len(rel_paths) and rel_paths[idx]
                        else f.name
                    )
                    if is_ignored_system_file(rel_path):
                        continue
                    if low.endswith(EXCEL_EXTENSIONS) or low.endswith(IMAGE_EXTENSIONS):
                        entries.append((rel_path, f.read()))

            if not entries:
                return (
                    {
                        "success": False,
                        "message": "المجلد أو الأرشيف المرفوع لا يحتوي على ملفات Excel أو صور مدعومة.",
                    },
                    None,
                    None,
                )

            parsed = parse_ministry_package_entries(
                entries=entries,
                expected_total_marks=exam.total_marks,
                existing_content_fingerprints=existing_fps,
                start_sequence=version.sequence_order,
            )
        else:
            up_file = files[0]
            if not up_file.name.lower().endswith(EXCEL_EXTENSIONS):
                return (
                    {
                        "success": False,
                        "message": (
                            f"الملف '{up_file.name}' غير مدعوم. يرجى استخدام صيغة Excel "
                            "(.xlsx أو .xls أو .xlsm) أو أرشيف (.zip) أو مجلد نموذج كامل."
                        ),
                    },
                    None,
                    None,
                )
            parsed = parse_uploaded_excel_models(
                uploaded_files=[(up_file.name, up_file.read())],
                import_mode="separate_files",
                expected_total_marks=exam.total_marks,
                existing_content_fingerprints=existing_fps,
                start_sequence=version.sequence_order,
            )
    except Exception as exc:
        return (
            {"success": False, "message": f"تعذر قراءة الملفات المرفوعة: {exc}"},
            None,
            None,
        )

    models_list = parsed.get("models") or []
    if len(models_list) > 1:
        return (
            {
                "success": False,
                "message": (
                    f"المجلد أو الأرشيف المرفوع يحتوي على ({len(models_list)}) نماذج، "
                    "والاستبدال يقبل نموذجاً واحداً فقط في كل مرة."
                ),
            },
            None,
            None,
        )

    if not models_list:
        return (
            {
                "success": False,
                "message": "لم يتم العثور على نموذج صالح داخل الملفات المرفوعة.",
                "validation_report": parsed.get("validation_report"),
            },
            None,
            None,
        )

    new_model = models_list[0]
    subject_err = check_model_subject_mismatch(new_model, get_exam_subject_name(exam))
    if subject_err:
        new_model.setdefault("errors", []).append(subject_err)
        new_model["status"] = "error"
        return (
            {
                "success": False,
                "error_code": "ERR_SUBJECT_MISMATCH",
                "message": subject_err["message"],
                "validation_report": parsed.get("validation_report"),
                "models": models_list,
            },
            None,
            None,
        )

    dup_err = next(
        (e for e in (new_model.get("errors") or []) if e.get("code") == "ERR_DUPLICATE_MODEL_CONTENT"),
        None,
    )
    if dup_err:
        matched_code = dup_err.get("matched_code") or ""
        if matched_code and matched_code == version.versionCode:
            dup_msg = (
                f"محتوى الملف البديل مطابق تماماً للنموذج الحالي ({version.versionCode}) "
                "— لا يوجد أي تغيير للاستبدال."
            )
        elif matched_code:
            dup_msg = (
                f"محتوى الملف البديل مطابق 100% لنموذج آخر موجود مسبقاً ({matched_code}) "
                "في نفس الاختبار — لا يمكن إنشاء نموذج مكرر."
            )
        else:
            dup_msg = dup_err.get("message") or "محتوى الملف البديل مكرر داخل نفس الاختبار."
        return (
            {
                "success": False,
                "error_code": "ERR_DUPLICATE_MODEL_CONTENT",
                "matched_code": matched_code,
                "message": dup_msg,
                "validation_report": parsed.get("validation_report"),
                "models": models_list,
            },
            None,
            None,
        )

    if not parsed["validation_report"]["can_commit"]:
        return (
            {
                "success": False,
                "message": "الملف البديل يحتوي على أخطاء تمنع الاستبدال.",
                "validation_report": parsed["validation_report"],
                "models": models_list,
            },
            None,
            None,
        )

    source_file_name = new_model.get("source_file_name") or files[0].name
    return None, new_model, source_file_name


def apply_model_replacement(exam, version, new_model, source_file_name, user, bulk_create_fn):
    """Atomically swaps a version's questions, updates content_hash, and logs AuditLog."""
    from exams.services.excel_reader import cleanup_staged_images_from_models

    with transaction.atomic():
        old_q_ids = list(
            ExamQuestionOrder.objects.filter(examVersion=version, is_deleted=False)
            .values_list("question_id", flat=True)
        )
        ExamQuestionOrder.objects.filter(examVersion=version, is_deleted=False).update(is_deleted=True)
        Question.objects.filter(
            id__in=old_q_ids,
            source_origin=Question.SourceOriginChoices.IMPORTED_MODEL,
        ).update(is_deleted=True)

        questions = new_model.get("questions", [])
        bulk_create_fn(exam, version, questions, user)

        version.source_file_name = source_file_name
        version.source_sheet_name = new_model.get("source_sheet_name") or version.source_sheet_name
        version.content_hash = version.compute_content_hash()
        version.save(update_fields=["source_file_name", "source_sheet_name", "content_hash"])

        transaction.on_commit(lambda _models=[new_model]: cleanup_staged_images_from_models(_models))

        AuditLog.objects.create(
            user=user,
            action=AuditLog.ActionChoices.UPDATE,
            resource_type="ExamVersion",
            resource_id=str(version.id),
            description=(
                f"استبدال ملف النموذج '{version.versionCode}' في الاختبار '{exam.title}' "
                f"بالملف '{source_file_name}' ({len(questions)} سؤال)."
            ),
        )

    return len(questions)
