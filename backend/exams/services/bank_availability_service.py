"""Exact bank availability & honest shortage helpers for ExamCreateMVS.

Contract guarantees:
  1. `questionType` is mapped ONLY via exact match against `Question.TypeChoices`
     (plus explicit legacy DB aliases `'mcq'` and `'true_false'`). Zero substring guessing.
  2. Unknown/legacy unrecognized types are NEVER merged into `byType`; they are
     reported separately via `unknownTypesCount` and `unknownTypes`.
  3. `difficulty` uses `Question.DifficultyChoices` directly (no magic ints).
  4. `selected_unit_ids` contract is strict:
       - `None`   -> `scopeMode = "all_units"` (include all subject units)
       - `[]`     -> `scopeMode = "none"` (explicit zero units -> `scopedTotal = 0`)
       - `[...]`  -> `scopeMode = "selected_units"` (only listed unit IDs)
  5. `byUnit` ALWAYS contains full-subject per-unit counts (for unit cards),
     while `byDifficulty`, `byType`, `byBloom`, and `scopedTotal` strictly reflect `scopeMode`.
  6. `overallMissing` (raw total gap) is kept separate from `constraintShortageEstimate`
     (lower-bound estimate across single-dimension deficits, since one question can satisfy multiple constraints).
"""

from __future__ import annotations

from typing import Dict, Iterable, List, Optional, Tuple

from bank.models.Question import Question
from bank.utils.bloom import normalize_bloom_level

# Strict exact-match mapping keyed by lower-cased official `Question.TypeChoices` values.
CANONICAL_TYPE_MAP: Dict[str, str] = {
    Question.TypeChoices.SINGLE_CHOICE.value.lower(): "single_choice",
    Question.TypeChoices.MULTIPLE_CHOICE.value.lower(): "multiple_choice",
    Question.TypeChoices.TRUE_FALSE.value.lower(): "true_false",
    Question.TypeChoices.ESSAY.value.lower(): "essay",
    Question.TypeChoices.FILL_BLANK.value.lower(): "fill_blanks",
    Question.TypeChoices.MATCHING.value.lower(): "matching",
    Question.TypeChoices.ORDERING.value.lower(): "ordering",
    Question.TypeChoices.CASE_STUDY.value.lower(): "case_study",
}

# Explicit legacy aliases confirmed present in existing PostgreSQL rows (exact match only).
LEGACY_TYPE_ALIASES: Dict[str, str] = {
    "mcq": "single_choice",
    "true_false": "true_false",
}

CANONICAL_TYPE_KEYS = (
    "single_choice",
    "true_false",
    "multiple_choice",
    "essay",
    "fill_blanks",
    "matching",
    "ordering",
    "case_study",
)

DIFFICULTY_ENUM_MAP: Dict[int, str] = {
    int(Question.DifficultyChoices.EASY): "easy",
    int(Question.DifficultyChoices.MEDIUM): "medium",
    int(Question.DifficultyChoices.HARD): "hard",
}


def classify_question_type_strict(q) -> Optional[str]:
    """Return canonical type key by exact lookup, or None if unrecognized."""
    raw = str(getattr(q, "questionType", "") or "").strip().lower()
    if not raw:
        return None
    if raw in CANONICAL_TYPE_MAP:
        return CANONICAL_TYPE_MAP[raw]
    return LEGACY_TYPE_ALIASES.get(raw)


def resolve_question_unit_id(q, institution_type: Optional[str] = None) -> Optional[int]:
    """Resolve owning unit ID respecting `institution_type` across the 3 lesson FKs."""
    if institution_type == "school":
        attrs = ("school_lesson", "lesson")
    elif institution_type == "institute":
        attrs = ("institute_lesson", "lesson")
    elif institution_type == "university":
        attrs = ("lesson",)
    else:
        attrs = ("school_lesson", "institute_lesson", "lesson")
    for attr in attrs:
        lesson_obj = getattr(q, attr, None)
        if lesson_obj is not None:
            unit_id = getattr(lesson_obj, "unit_id", None)
            if unit_id is not None:
                return int(unit_id)
    return None


def compute_bank_availability(
    questions: Iterable,
    selected_unit_ids: Optional[Iterable[int]] = None,
    institution_type: Optional[str] = None,
) -> Dict:
    """Compute exact approved question counts with explicit `scopeMode` contract."""
    q_list = list(questions)

    if selected_unit_ids is None:
        scope_mode = "all_units"
        selected_set = None
    else:
        clean_ids = {int(x) for x in selected_unit_ids if str(x).isdigit()}
        if not clean_ids:
            scope_mode = "none"
            selected_set = set()
        else:
            scope_mode = "selected_units"
            selected_set = clean_ids

    by_unit: Dict[str, int] = {}
    by_difficulty = {"easy": 0, "medium": 0, "hard": 0}
    by_type = {k: 0 for k in CANONICAL_TYPE_KEYS}
    by_bloom: Dict[str, int] = {}
    unknown_types: Dict[str, int] = {}
    scoped_total = 0

    for q in q_list:
        uid = resolve_question_unit_id(q, institution_type=institution_type)
        if uid is not None:
            u_key = str(uid)
            by_unit[u_key] = by_unit.get(u_key, 0) + 1

        if scope_mode == "none":
            continue
        if scope_mode == "selected_units" and (uid is None or uid not in selected_set):
            continue

        scoped_total += 1

        diff_val = getattr(q, "difficulty", None)
        d_key = DIFFICULTY_ENUM_MAP.get(int(diff_val)) if diff_val is not None else None
        if d_key:
            by_difficulty[d_key] += 1

        t_key = classify_question_type_strict(q)
        if t_key is not None:
            by_type[t_key] += 1
        else:
            raw_label = str(getattr(q, "questionType", "") or "(empty)").strip()
            unknown_types[raw_label] = unknown_types.get(raw_label, 0) + 1

        raw_bloom = getattr(q, "bloomLevel", None)
        norm_bloom = normalize_bloom_level(raw_bloom) if raw_bloom else None
        if norm_bloom:
            by_bloom[norm_bloom] = by_bloom.get(norm_bloom, 0) + 1

    return {
        "scopeMode": scope_mode,
        "totalApproved": len(q_list),
        "scopedTotal": scoped_total,
        "selectedUnitIds": sorted(selected_set) if selected_set is not None else [],
        # Full-subject per-unit counts (for unit selector cards)
        "byUnit": by_unit,
        "allUnitsByUnit": by_unit,
        # Scoped counts strictly respecting `scopeMode`
        "byDifficulty": by_difficulty,
        "byType": by_type,
        "byBloom": by_bloom,
        # Data quality transparency: unrecognized question types kept OUT of `byType`
        "unknownTypesCount": sum(unknown_types.values()),
        "unknownTypes": [
            {"value": label, "count": cnt}
            for label, cnt in sorted(unknown_types.items(), key=lambda kv: -kv[1])
        ],
    }


def compute_honest_shortage_totals(
    questions_count: int,
    total_avail: int,
    types_breakdown: Dict,
    diff_entries: List[Dict],
    groups_shortage: List[Dict],
) -> Tuple[int, int, int]:
    """Return `(overall_missing, constraint_shortage_estimate, coverage_percent)`.

    Note: `constraint_shortage_estimate` is a lower-bound across single-dimension
    shortfalls (because a single missing question can satisfy multiple criteria at once).
    """
    overall_missing = max(0, int(questions_count) - int(total_avail))
    types_missing = sum(int(t.get("missing") or 0) for t in (types_breakdown or {}).values())
    diff_missing = sum(int(d.get("missing") or 0) for d in (diff_entries or []))
    group_missing = 0
    for grp in (groups_shortage or []):
        gm = sum(int((grp.get(k) or {}).get("missing") or 0) for k in ("easy", "medium", "hard"))
        if gm > group_missing:
            group_missing = gm

    estimate = max(overall_missing, types_missing, diff_missing, group_missing)
    if questions_count <= 0:
        return overall_missing, estimate, 100
    covered = max(0, int(questions_count) - estimate)
    coverage_pct = max(0, min(100, round((covered / int(questions_count)) * 100)))
    return overall_missing, estimate, coverage_pct
