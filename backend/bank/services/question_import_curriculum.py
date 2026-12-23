"""
Curriculum lookup & strict validation helper for Question Bank Excel imports.

Supports hybrid imports:
  - Single-lesson fallback: rows with blank `unit`/`lesson` inherit the selected default lesson.
  - Multi-unit / multi-lesson: rows that supply `unit` and/or `lesson` are strictly verified
    against the existing database records inside the selected subject/sector.
  - Optional learning outcome (`objective`) matching against `SchoolLearningOutcome`.
  - Zero silent creation of phantom units, lessons, or objectives.
"""
import re
from typing import Dict, List, Optional, Tuple

from django.db.models import Q


_AR_ALEF_RE = re.compile(r"[أإآٱ]")
_AR_SPACE_RE = re.compile(r"\s+")


def normalize_ar_name(value: str) -> str:
    if not value:
        return ""
    text = str(value).strip().lower()
    text = _AR_ALEF_RE.sub("ا", text)
    text = text.replace("ة", "ه").replace("ى", "ي").replace("ـ", "")
    text = _AR_SPACE_RE.sub(" ", text)
    return text.strip()


def _load_school_index(subject_id: Optional[int], default_lesson_id: Optional[int]):
    from academic.models.schools.SchoolLearningOutcome import SchoolLearningOutcome
    from academic.models.schools.SchoolLesson import SchoolLesson
    from academic.models.schools.SchoolUnit import SchoolUnit

    default_lesson = None
    if default_lesson_id:
        default_lesson = SchoolLesson.objects.select_related("unit").filter(
            id=default_lesson_id, is_deleted=False
        ).first()
        if not subject_id and default_lesson:
            subject_id = default_lesson.school_subject_id or getattr(default_lesson.unit, "school_subject_id", None)

    units_qs = SchoolUnit.objects.filter(is_deleted=False)
    lessons_qs = SchoolLesson.objects.select_related("unit").filter(is_deleted=False)
    outcomes_qs = SchoolLearningOutcome.objects.filter(is_deleted=False)

    if subject_id:
        units_qs = units_qs.filter(
            Q(school_subject_id=subject_id) | Q(class_subject__school_subject_id=subject_id)
        )
        lessons_qs = lessons_qs.filter(
            Q(school_subject_id=subject_id)
            | Q(unit__school_subject_id=subject_id)
            | Q(unit__class_subject__school_subject_id=subject_id)
        )
        outcomes_qs = outcomes_qs.filter(
            Q(school_subject_id=subject_id)
            | Q(unit__school_subject_id=subject_id)
            | Q(unit__class_subject__school_subject_id=subject_id)
        )

    units_by_key: Dict[str, List] = {}
    for u in units_qs:
        for raw in (u.name_ar, u.name_en):
            k = normalize_ar_name(raw)
            if k:
                units_by_key.setdefault(k, []).append(u)

    lessons_by_unit_and_key: Dict[Tuple[int, str], object] = {}
    lessons_by_key: Dict[str, List] = {}
    for lsn in lessons_qs:
        for raw in (lsn.name_ar, lsn.name_en):
            k = normalize_ar_name(raw)
            if k:
                lessons_by_unit_and_key[(lsn.unit_id, k)] = lsn
                lessons_by_key.setdefault(k, []).append(lsn)

    outcomes_by_key: Dict[str, List] = {}
    for out in outcomes_qs:
        for raw in (out.description, out.code):
            k = normalize_ar_name(raw)
            if k:
                outcomes_by_key.setdefault(k, []).append(out)

    return default_lesson, units_by_key, lessons_by_unit_and_key, lessons_by_key, outcomes_by_key


def _load_non_school_index(institution_type: str, subject_id: Optional[int], default_lesson_id: Optional[int]):
    if institution_type == "institute":
        from academic.models.institutes.InstituteLesson import InstituteLesson as LessonModel
        from academic.models.institutes.InstituteUnit import InstituteUnit as UnitModel
        subj_filter = {"institute_subject_id": subject_id} if subject_id else {}
        unit_subj_filter = {"unit__institute_subject_id": subject_id} if subject_id else {}
    else:
        from academic.models.universities.UniversityLesson import UniversityLesson as LessonModel
        from academic.models.universities.UniversityUnit import UniversityUnit as UnitModel
        subj_filter = {"semester_subject_id": subject_id} if subject_id else {}
        unit_subj_filter = {"unit__semester_subject_id": subject_id} if subject_id else {}

    default_lesson = None
    if default_lesson_id:
        default_lesson = LessonModel.objects.select_related("unit").filter(
            id=default_lesson_id, is_deleted=False
        ).first()

    units_by_key: Dict[str, List] = {}
    for u in UnitModel.objects.filter(is_deleted=False, **subj_filter):
        for raw in (getattr(u, "name_ar", None), getattr(u, "name_en", None)):
            k = normalize_ar_name(raw)
            if k:
                units_by_key.setdefault(k, []).append(u)

    lessons_by_unit_and_key: Dict[Tuple[int, str], object] = {}
    lessons_by_key: Dict[str, List] = {}
    for lsn in LessonModel.objects.select_related("unit").filter(is_deleted=False, **unit_subj_filter):
        for raw in (getattr(lsn, "name_ar", None), getattr(lsn, "name_en", None)):
            k = normalize_ar_name(raw)
            if k:
                lessons_by_unit_and_key[(lsn.unit_id, k)] = lsn
                lessons_by_key.setdefault(k, []).append(lsn)

    return default_lesson, units_by_key, lessons_by_unit_and_key, lessons_by_key, {}


def resolve_curriculum_batch(
    rows: List[dict],
    institution_type: str = "school",
    subject_id: Optional[int] = None,
    default_lesson_id: Optional[int] = None,
) -> Tuple[List[dict], List[dict]]:
    """
    Validates & resolves every row's target lesson (and optional learning outcome).

    Returns `(resolved_results, errors)`:
      - `resolved_results[i]` has:
        `{row_index, lesson_id, lesson_name, unit_id, unit_name, objective_id, objective_label, source, errors}`
      - `errors` is a flat list of `{row, code, message}` for rows that failed validation.
    """
    inst = (institution_type or "school").strip().lower()
    if inst == "school":
        default_lesson, units_by_key, lessons_by_unit_and_key, lessons_by_key, outcomes_by_key = _load_school_index(
            subject_id, default_lesson_id
        )
    else:
        default_lesson, units_by_key, lessons_by_unit_and_key, lessons_by_key, outcomes_by_key = _load_non_school_index(
            inst, subject_id, default_lesson_id
        )

    results: List[dict] = []
    flat_errors: List[dict] = []

    for idx, row in enumerate(rows, start=1):
        row_errors: List[str] = []
        raw_unit = str(row.get("unit") or "").strip()
        raw_lesson = str(row.get("lesson") or "").strip()
        raw_obj = str(row.get("objective") or "").strip()

        resolved_lesson = None
        resolved_source = "default"
        matched_unit = None
        matched_units = []

        if raw_unit:
            u_matches = units_by_key.get(normalize_ar_name(raw_unit), [])
            if not u_matches:
                msg = f"الصف {idx}: الوحدة «{raw_unit}» غير موجودة في قاعدة البيانات لهذه المادة."
                row_errors.append("unit_not_found")
                flat_errors.append({"row": idx, "code": "unit_not_found", "message": msg})
            else:
                matched_units = u_matches
                matched_unit = u_matches[0]

        if raw_lesson:
            l_key = normalize_ar_name(raw_lesson)
            if matched_units:
                unit_candidates = [
                    lessons_by_unit_and_key[(u.id, l_key)]
                    for u in matched_units
                    if (u.id, l_key) in lessons_by_unit_and_key
                ]
                if unit_candidates:
                    resolved_lesson = unit_candidates[0]
                    matched_unit = resolved_lesson.unit
                else:
                    msg = f"الصف {idx}: الدرس «{raw_lesson}» غير موجود ضمن الوحدة «{matched_unit.name_ar}»."
                    row_errors.append("lesson_not_found")
                    flat_errors.append({"row": idx, "code": "lesson_not_found", "message": msg})
            elif not raw_unit:
                candidates = lessons_by_key.get(l_key, [])
                if len(candidates) == 1:
                    resolved_lesson = candidates[0]
                    matched_unit = resolved_lesson.unit
                elif len(candidates) > 1:
                    msg = f"الصف {idx}: الدرس «{raw_lesson}» مكرر في أكثر من وحدة؛ يرجى تحديد عمود «الوحدة»."
                    row_errors.append("lesson_ambiguous")
                    flat_errors.append({"row": idx, "code": "lesson_ambiguous", "message": msg})
                else:
                    msg = f"الصف {idx}: الدرس «{raw_lesson}» غير موجود في قاعدة البيانات لهذه المادة."
                    row_errors.append("lesson_not_found")
                    flat_errors.append({"row": idx, "code": "lesson_not_found", "message": msg})
            if resolved_lesson:
                resolved_source = "excel"
        elif not raw_unit:
            if default_lesson:
                resolved_lesson = default_lesson
                matched_unit = default_lesson.unit
                resolved_source = "default"
            else:
                msg = f"الصف {idx}: الدرس مطلوب — اختر درساً افتراضياً من القائمة أو حدّده في ملف الإكسل."
                row_errors.append("lesson_required")
                flat_errors.append({"row": idx, "code": "lesson_required", "message": msg})
        elif matched_unit:
            msg = f"الصف {idx}: تم تحديد الوحدة «{matched_unit.name_ar}» بدون تحديد عمود «الدرس»."
            row_errors.append("lesson_required")
            flat_errors.append({"row": idx, "code": "lesson_required", "message": msg})

        resolved_obj = None
        if raw_obj and inst == "school":
            o_key = normalize_ar_name(raw_obj)
            o_candidates = outcomes_by_key.get(o_key, [])
            if resolved_lesson and o_candidates:
                o_exact = [o for o in o_candidates if o.lesson_id == resolved_lesson.id or (o.unit_id == resolved_lesson.unit_id and o.lesson_id is None)]
                resolved_obj = o_exact[0] if o_exact else o_candidates[0]
            elif o_candidates:
                resolved_obj = o_candidates[0]
            else:
                msg = f"الصف {idx}: الهدف التعليمي «{raw_obj}» غير موجود في هذه المادة."
                row_errors.append("objective_not_found")
                flat_errors.append({"row": idx, "code": "objective_not_found", "message": msg})

        results.append({
            "row_index": idx - 1,
            "lesson_id": resolved_lesson.id if resolved_lesson else None,
            "lesson_name": getattr(resolved_lesson, "name_ar", None) if resolved_lesson else None,
            "unit_id": matched_unit.id if matched_unit else None,
            "unit_name": getattr(matched_unit, "name_ar", None) if matched_unit else None,
            "objective_id": resolved_obj.id if resolved_obj else None,
            "objective_label": getattr(resolved_obj, "description", None) if resolved_obj else None,
            "source": resolved_source,
            "errors": row_errors,
        })

    return results, flat_errors
