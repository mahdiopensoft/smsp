"""
Service for synchronizing and toggling CurriculumExclusion records without
hiding/deleting rows when an excluded unit or lesson is re-included.
"""
from __future__ import annotations

from typing import Any, Mapping

from django.db import transaction
from django.db.models import Q

from academic.choices.school_choices import get_stage_name, normalize_stage_value
from academic.models.institutes.InstituteLesson import InstituteLesson
from academic.models.schools.SchoolClassSubject import SchoolClassSubject
from academic.models.schools.SchoolLesson import SchoolLesson
from academic.models.universities.UniversityLesson import UniversityLesson
from exams.models.CurriculumExclusion import CurriculumExclusion


class DuplicateExclusionError(Exception):
    """Raised when submitted curriculum exclusions match existing active records with no changes."""


def _group_key_for_exclusion(ex: CurriculumExclusion) -> tuple:
    inst = ex.institution_type or "school"
    if inst == "school":
        subj_id = ex.school_subject_id or (ex.class_subject.school_subject_id if ex.class_subject else None) or ex.subject_id
        return (ex.academic_year_id, inst, ex.stage, ex.class_track_id, subj_id)
    if inst == "university":
        return (ex.academic_year_id, inst, ex.college_id, ex.department_id, ex.specialization_id, ex.semester_subject_id or ex.subject_id)
    return (
        ex.academic_year_id,
        inst,
        ex.institute_field_id,
        ex.institute_education_system_id,
        ex.institute_specialization_id,
        ex.institute_curriculum_id,
        ex.institute_subject_id,
    )


def _extract_target_name(ex: CurriculumExclusion) -> tuple[str, str]:
    unit_name = ""
    for rel in (ex.school_unit, ex.institute_unit, ex.unit):
        if rel:
            unit_name = getattr(rel, "name_ar", "") or getattr(rel, "name_en", "") or f"الوحدة #{rel.id}"
            break
    lesson_name = ""
    for rel in (ex.school_lesson, ex.institute_lesson, ex.lesson):
        if rel:
            lesson_name = getattr(rel, "name_ar", "") or getattr(rel, "name_en", "") or f"الدرس #{rel.id}"
            if not unit_name and getattr(rel, "unit", None):
                u = rel.unit
                unit_name = getattr(u, "name_ar", "") or getattr(u, "name_en", "") or f"الوحدة #{u.id}"
            break
    return unit_name, lesson_name


def _subject_display(ex: CurriculumExclusion) -> str:
    if ex.school_subject:
        return ex.school_subject.name_ar or ex.school_subject.name_en or ""
    if ex.class_subject and ex.class_subject.school_subject:
        return ex.class_subject.school_subject.name_ar or ""
    if ex.semester_subject:
        return getattr(ex.semester_subject, "name_ar", "") or str(ex.semester_subject)
    if ex.institute_subject:
        return getattr(ex.institute_subject, "name_ar", "") or str(ex.institute_subject)
    if ex.subject:
        return getattr(ex.subject, "name_ar", "") or ""
    return "-"


def _name(rel) -> str:
    return getattr(rel, "name_ar", "") if rel else ""


def build_grouped_exclusions_response(qs, page: int = 1, page_size: int = 10) -> dict[str, Any]:
    """Group CurriculumExclusion rows into ONE summary row per subject & academic year."""
    groups: dict[tuple, dict[str, Any]] = {}
    ordered_keys: list[tuple] = []

    for ex in qs:
        key = _group_key_for_exclusion(ex)
        if key not in groups:
            ordered_keys.append(key)
            school_subj_id = ex.school_subject_id or (ex.class_subject.school_subject_id if ex.class_subject else None)
            ct_name = getattr(ex.class_track, "full_name", "") or _name(ex.class_track) or (str(ex.class_track) if ex.class_track else "")
            groups[key] = {
                "id": ex.id, "exclusion_ids": [],
                "academic_year": ex.academic_year_id, "academic_year_name": str(ex.academic_year) if ex.academic_year else "-",
                "institution_type": ex.institution_type, "stage": ex.stage, "stage_name": get_stage_name(ex.stage) or "",
                "class_track": ex.class_track_id, "class_track_name": ct_name,
                "school_subject": school_subj_id, "subject": ex.subject_id, "subject_name": _subject_display(ex),
                "college": ex.college_id, "college_name": _name(ex.college),
                "department": ex.department_id, "department_name": _name(ex.department),
                "specialization": ex.specialization_id, "specialization_name": _name(ex.specialization),
                "semester_subject": ex.semester_subject_id, "semester_subject_name": _name(ex.semester_subject),
                "institute_field": ex.institute_field_id, "institute_field_name": _name(ex.institute_field),
                "institute_education_system": ex.institute_education_system_id,
                "institute_specialization": ex.institute_specialization_id, "institute_specialization_name": _name(ex.institute_specialization),
                "institute_curriculum": ex.institute_curriculum_id,
                "institute_subject": ex.institute_subject_id, "institute_subject_name": _name(ex.institute_subject),
                "reason": ex.reason or "", "unit_names": [], "lesson_names": [],
                "excluded_units_count": 0, "excluded_lessons_count": 0,
                "active_records_count": 0, "total_records_count": 0,
                "is_active": False, "created_at": ex.created_at,
            }

        g = groups[key]
        g["exclusion_ids"].append(ex.id)
        g["total_records_count"] += 1
        if ex.is_active:
            g["active_records_count"] += 1
            g["is_active"] = True
        if not g["reason"] and ex.reason:
            g["reason"] = ex.reason

        u_name, l_name = _extract_target_name(ex)
        if ex.exclusion_type == "unit":
            g["excluded_units_count"] += 1
            if u_name and u_name not in g["unit_names"]:
                g["unit_names"].append(u_name)
        else:
            g["excluded_lessons_count"] += 1
            label = f"{l_name} ({u_name})" if (l_name and u_name) else (l_name or u_name)
            if label and label not in g["lesson_names"]:
                g["lesson_names"].append(label)

    all_rows = []
    for key in ordered_keys:
        g = groups[key]
        u_cnt = g["excluded_units_count"]
        l_cnt = g["excluded_lessons_count"]
        parts = []
        if u_cnt:
            parts.append(f"{u_cnt} {'وحدة كاملة' if u_cnt == 1 else 'وحدات كاملة'}")
        if l_cnt:
            parts.append(f"{l_cnt} {'درس محدد' if l_cnt == 1 else 'دروس محددة'}")
        g["exclusion_type_display"] = " + ".join(parts) if parts else "-"
        g["exclusion_type"] = "mixed" if (u_cnt and l_cnt) else ("unit" if u_cnt else "lesson")
        all_rows.append(g)

    total = len(all_rows)
    safe_size = max(1, min(200, int(page_size or 10)))
    num_pages = max(1, (total + safe_size - 1) // safe_size)
    safe_page = max(1, min(int(page or 1), num_pages))
    start = (safe_page - 1) * safe_size
    page_rows = all_rows[start : start + safe_size]

    return {
        "count": total,
        "results": page_rows,
        "pagination": {
            "count": total,
            "current_page": safe_page,
            "num_pages": num_pages,
            "page_size": safe_size,
        },
    }


def expand_exclusion_group_ids(raw_ids: list[Any], include_deleted: bool = False) -> list[int]:
    """Expand representative exclusion ID(s) to ALL sibling IDs in the same subject group."""
    seed_ids = [int(i) for i in raw_ids if str(i).isdigit()]
    if not seed_ids:
        return []
    base_qs = CurriculumExclusion._base_manager if include_deleted else CurriculumExclusion.objects
    seeds = list(
        base_qs.select_related("class_subject").filter(id__in=seed_ids, is_deleted=include_deleted)
    )
    if not seeds:
        return seed_ids

    target_keys = {_group_key_for_exclusion(s) for s in seeds}
    year_ids = {s.academic_year_id for s in seeds}
    inst_types = {s.institution_type for s in seeds}

    candidates = base_qs.select_related("class_subject").filter(
        academic_year_id__in=year_ids,
        institution_type__in=inst_types,
        is_deleted=include_deleted,
    )
    expanded = [c.id for c in candidates if _group_key_for_exclusion(c) in target_keys]
    return expanded or seed_ids


def toggle_grouped_exclusions_active(exclusion_ids: list[int], next_active: bool) -> dict[str, Any]:
    """Activate or deactivate ALL exclusion rows belonging to a grouped subject entry."""
    clean_ids = [int(i) for i in (exclusion_ids or []) if str(i).isdigit()]
    if not clean_ids:
        raise ValueError("معرّفات سجلات الاستبعاد مفقودة.")
    with transaction.atomic():
        updated = CurriculumExclusion.objects.filter(id__in=clean_ids, is_deleted=False).update(is_active=bool(next_active))
    if not updated:
        raise ValueError("لم يتم العثور على سجلات استبعاد صالحة للتحديث.")
    return {
        "success": True,
        "updated_count": updated,
        "is_active": bool(next_active),
        "message": (
            f"تم إعادة تفعيل استبعاد جميع المحذوفات ({updated}) بنجاح"
            if next_active
            else f"تم إلغاء الحذف وتضمين جميع المحذوفات ({updated}) في المنهج بنجاح"
        ),
    }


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
        active_rows_before = [row for row in existing_rows if row.is_active]
        active_before = len(active_rows_before)
        if not desired_keys and active_before == 0:
            raise ValueError("يرجى تحديد وحدة واحدة أو درس واحد على الأقل للاستبعاد قبل الحفظ.")

        active_keys_before = {
            (
                row.exclusion_type,
                getattr(row, unit_fk_field) if row.exclusion_type == "unit" else getattr(row, lesson_fk_field),
            )
            for row in active_rows_before
        }
        reasons_before = {str(row.reason or "").strip() for row in active_rows_before}
        if active_before > 0 and desired_keys == active_keys_before and reasons_before == {general_reason}:
            raise DuplicateExclusionError("هذه المحذوفات مسجّلة مسبقاً بنفس البيانات دون أي تعديل.")

        had_any_existing = bool(existing_rows)

        cleared_count = 0
        to_remove_ids = [
            row.id
            for row in existing_rows
            if (
                row.exclusion_type,
                getattr(row, unit_fk_field) if row.exclusion_type == "unit" else getattr(row, lesson_fk_field),
            )
            not in desired_keys
        ]
        if to_remove_ids:
            if desired_keys:
                # Subject still has active exclusions: soft-delete unchecked items so group toggle only tracks chosen items
                cleared_count = CurriculumExclusion.objects.filter(id__in=to_remove_ids).update(is_deleted=True, is_active=False)
            else:
                # All exclusions cleared: keep records visible as «غير مفعل»
                cleared_count = CurriculumExclusion.objects.filter(id__in=to_remove_ids).update(is_active=False)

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
        operation = "update" if had_any_existing else "create"
        if not desired_keys and cleared_count > 0:
            success_msg = "تم إلغاء جميع المحذوفات السابقة وتضمين كافة وحدات ودروس المادة بنجاح."
        elif operation == "update":
            success_msg = "تم تعديل المحذوفات لهذا العام الدراسي بنجاح"
        else:
            success_msg = "تم إضافة واعتماد المحذوفات لهذا العام الدراسي بنجاح"
        return {
            "success": True,
            "operation": operation,
            "message": success_msg,
            "excluded_units_count": len(excluded_unit_ids),
            "excluded_lessons_count": len(excluded_lesson_ids),
            "cleared_count": cleared_count,
            "total_saved": total_saved,
        }
