"""
Service for synchronizing and toggling CurriculumExclusion records without
hiding/deleting rows when an excluded unit or lesson is re-included.
"""
from __future__ import annotations

from typing import Any, Mapping

from django.db import transaction
from django.db.models import Q

from academic.choices.school_choices import normalize_stage_value
from academic.models.institutes.InstituteLesson import InstituteLesson
from academic.models.schools.SchoolClassSubject import SchoolClassSubject
from academic.models.schools.SchoolLesson import SchoolLesson
from academic.models.universities.UniversityLesson import UniversityLesson
from exams.models.CurriculumExclusion import CurriculumExclusion


def _resolve_sector_config(inst_type: str, class_track_id: Any, subject_id: Any, class_subject_id: Any):
    school_subject_id = None
    if inst_type == "school":
        if not class_subject_id and class_track_id and subject_id:
            cs = (
                SchoolClassSubject.objects.filter(class_track_id=class_track_id, is_deleted=False)
                .filter(Q(school_subject_id=subject_id) | Q(subject_id=subject_id))
                .first()
            )
            if cs:
                class_subject_id = cs.id
                school_subject_id = cs.school_subject_id or subject_id
        if not school_subject_id and subject_id:
            school_subject_id = subject_id
        elif not school_subject_id and class_subject_id:
            cs_obj = SchoolClassSubject.objects.filter(id=class_subject_id).first()
            if cs_obj:
                school_subject_id = cs_obj.school_subject_id
        return SchoolLesson, "school_unit_id", "school_lesson_id", class_subject_id, school_subject_id
    if inst_type == "institute":
        return InstituteLesson, "institute_unit_id", "institute_lesson_id", class_subject_id, None
    return UniversityLesson, "unit_id", "lesson_id", class_subject_id, None


def sync_curriculum_exclusions_batch(data: Mapping[str, Any], user: Any) -> dict[str, Any]:
    """
    Atomically sync curriculum exclusions for a subject & academic year:
      - Re-activates existing inactive rows instead of creating duplicates.
      - Deactivates (`is_active=False`, keeping `is_deleted=False`) previously active rows
        that were re-included so they remain visible in the exclusions table as «غير مفعل».
      - Creates new rows for newly excluded units/lessons.
    """
    year_id = data.get("academic_year_id") or data.get("year_id")
    inst_type = data.get("institution_type") or "school"
    if not year_id:
        raise ValueError("حقل العام الدراسي مطلوب")

    excluded_unit_ids = set(data.get("excluded_unit_ids", []))
    excluded_lesson_ids = set(data.get("excluded_lesson_ids", []))
    general_reason = str(data.get("reason") or "").strip()

    stage_val = normalize_stage_value(data.get("stage_id") if "stage_id" in data else data.get("stage"))
    class_track_id = data.get("class_track_id")
    subject_id = data.get("subject_id")
    class_subject_id = data.get("class_subject_id")

    LessonModel, unit_fk_field, lesson_fk_field, class_subject_id, school_subject_id = _resolve_sector_config(
        inst_type, class_track_id, subject_id, class_subject_id
    )

    scope_unit_ids = list(data.get("scope_unit_ids") or [])
    if not scope_unit_ids and (excluded_unit_ids or excluded_lesson_ids):
        scope_unit_ids = list(excluded_unit_ids)
        if excluded_lesson_ids:
            scope_unit_ids.extend(list(LessonModel.objects.filter(id__in=excluded_lesson_ids).values_list("unit_id", flat=True)))

    lessons_in_excluded_units = (
        set(LessonModel.objects.filter(unit_id__in=excluded_unit_ids).values_list("id", flat=True))
        if excluded_unit_ids
        else set()
    )
    direct_lesson_ids = {lid for lid in excluded_lesson_ids if lid not in lessons_in_excluded_units}
    auth_user = user if getattr(user, "is_authenticated", False) else None

    base_kwargs = {
        "academic_year_id": year_id,
        "institution_type": inst_type,
        "stage": stage_val,
        "class_track_id": class_track_id,
        "subject_id": None if inst_type in ("school", "institute") else subject_id,
        "school_subject_id": school_subject_id if inst_type == "school" else None,
        "class_subject_id": class_subject_id if inst_type == "school" else None,
        "college_id": data.get("college_id"),
        "department_id": data.get("department_id"),
        "specialization_id": data.get("specialization_id"),
        "semester_subject_id": data.get("semester_subject_id"),
        "institute_field_id": data.get("institute_field_id"),
        "institute_education_system_id": data.get("institute_education_system_id"),
        "institute_specialization_id": data.get("institute_specialization_id"),
        "institute_curriculum_id": data.get("institute_curriculum_id"),
        "institute_subject_id": data.get("institute_subject_id"),
        "reason": general_reason,
        "is_active": True,
        "createdBy": auth_user,
    }

    with transaction.atomic():
        existing_rows: list[CurriculumExclusion] = []
        if scope_unit_ids:
            scope_lessons = list(LessonModel.objects.filter(unit_id__in=scope_unit_ids).values_list("id", flat=True))
            existing_rows = list(
                CurriculumExclusion.objects.filter(
                    academic_year_id=year_id, institution_type=inst_type, is_deleted=False
                ).filter(
                    Q(**{f"{unit_fk_field}__in": scope_unit_ids}) | Q(**{f"{lesson_fk_field}__in": scope_lessons})
                )
            )

        existing_by_key: dict[tuple[str, Any], CurriculumExclusion] = {}
        for row in existing_rows:
            target_id = getattr(row, unit_fk_field) if row.exclusion_type == "unit" else getattr(row, lesson_fk_field)
            key = (row.exclusion_type, target_id)
            if key not in existing_by_key or row.is_active:
                existing_by_key[key] = row

        desired_keys = {("unit", uid) for uid in excluded_unit_ids} | {("lesson", lid) for lid in direct_lesson_ids}
        active_before = sum(1 for row in existing_rows if row.is_active)
        if not desired_keys and active_before == 0:
            raise ValueError("يرجى تحديد وحدة واحدة أو درس واحد على الأقل للاستبعاد قبل الحفظ.")

        cleared_count = 0
        to_deactivate_ids = [
            row.id
            for row in existing_rows
            if row.is_active
            and (
                row.exclusion_type,
                getattr(row, unit_fk_field) if row.exclusion_type == "unit" else getattr(row, lesson_fk_field),
            )
            not in desired_keys
        ]
        if to_deactivate_ids:
            cleared_count = CurriculumExclusion.objects.filter(id__in=to_deactivate_ids).update(is_active=False)

        to_reactivate_ids: list[int] = []
        created_records: list[CurriculumExclusion] = []

        for uid in excluded_unit_ids:
            existing = existing_by_key.get(("unit", uid))
            if existing:
                if not existing.is_active or (general_reason and existing.reason != general_reason):
                    to_reactivate_ids.append(existing.id)
            else:
                created_records.append(CurriculumExclusion(**{**base_kwargs, "exclusion_type": "unit", unit_fk_field: uid}))

        lesson_unit_map = dict(LessonModel.objects.filter(id__in=direct_lesson_ids).values_list("id", "unit_id")) if direct_lesson_ids else {}
        for lid in direct_lesson_ids:
            existing = existing_by_key.get(("lesson", lid))
            if existing:
                if not existing.is_active or (general_reason and existing.reason != general_reason):
                    to_reactivate_ids.append(existing.id)
            else:
                created_records.append(
                    CurriculumExclusion(
                        **{**base_kwargs, "exclusion_type": "lesson", unit_fk_field: lesson_unit_map.get(lid), lesson_fk_field: lid}
                    )
                )

        if to_reactivate_ids:
            update_fields: dict[str, Any] = {"is_active": True}
            if general_reason:
                update_fields["reason"] = general_reason
            CurriculumExclusion.objects.filter(id__in=to_reactivate_ids).update(**update_fields)

        if created_records:
            CurriculumExclusion.objects.bulk_create(created_records)

        total_saved = len(created_records) + len(to_reactivate_ids)
        success_msg = (
            "تم إلغاء جميع المحذوفات السابقة وتضمين كافة وحدات ودروس المادة بنجاح."
            if not desired_keys and cleared_count > 0
            else "تم حفظ واعتماد المحذوفات لهذا العام الدراسي بنجاح"
        )
        return {
            "success": True,
            "message": success_msg,
            "excluded_units_count": len(excluded_unit_ids),
            "excluded_lessons_count": len(excluded_lesson_ids),
            "cleared_count": cleared_count,
            "total_saved": total_saved,
        }
