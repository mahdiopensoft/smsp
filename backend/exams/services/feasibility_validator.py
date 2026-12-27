"""Multi-dimensional blueprint feasibility validator (Unit x Difficulty x Type x Bloom).

Unlike single-dimension marginal counts (which can falsely pass when e.g. Unit 1 has
5 Easy MCQ and Unit 2 has 5 Hard T/F while the user asks for 5 Easy T/F from Unit 1),
this validator checks whether an ACTUAL set of distinct questions exists that
simultaneously satisfies every requested constraint.
"""

from __future__ import annotations

from collections import Counter
from typing import Dict, Iterable, List, Optional, Tuple

from bank.utils.bloom import normalize_bloom_level
from exams.services.bank_availability_service import (
    DIFFICULTY_ENUM_MAP,
    classify_question_type_strict,
    resolve_question_unit_id,
)

MAX_SEARCH_NODES = 25000


def _targets_from_items(items: List[Dict], key_fn, total_questions: int) -> Dict[str, int]:
    """Extract exact integer targets from blueprint items (`count` first, else Hamilton %)."""
    if not items or total_questions <= 0:
        return {}
    if any(isinstance(it.get("count"), (int, float)) for it in items):
        out: Dict[str, int] = {}
        for it in items:
            cnt = max(0, int(round(float(it.get("count") or 0))))
            if cnt > 0:
                k = key_fn(it)
                if k:
                    out[k] = out.get(k, 0) + cnt
        return out

    # Fallback: Largest Remainder Method on percentages
    active = [(key_fn(it), max(0.0, float(it.get("percentage") or 0))) for it in items]
    active = [(k, p) for k, p in active if k and p > 0]
    pct_sum = sum(p for _, p in active)
    if pct_sum <= 0:
        return {}
    exact = [(k, (p * total_questions) / pct_sum) for k, p in active]
    floors = [(k, int(v), v - int(v)) for k, v in exact]
    rem = total_questions - sum(f for _, f, _ in floors)
    ranked = sorted(range(len(floors)), key=lambda i: (-floors[i][2], i))
    result = {k: f for k, f, _ in floors}
    for idx in ranked[:rem]:
        k = floors[idx][0]
        result[k] += 1
    return {k: v for k, v in result.items() if v > 0}


def _diff_key(item: Dict) -> Optional[str]:
    name = str(item.get("name") or item.get("key") or "").strip().lower()
    if name == "easy" or "سهل" in name:
        return "easy"
    if name == "medium" or "متوسط" in name:
        return "medium"
    if name == "hard" or "صعب" in name:
        return "hard"
    return None


def _type_key(item: Dict) -> Optional[str]:
    raw = str(item.get("value") or item.get("id") or "").strip().lower()
    aliases = {
        "mcq": "single_choice",
        "single choice": "single_choice",
        "single_choice": "single_choice",
        "tf": "true_false",
        "true/false": "true_false",
        "true_false": "true_false",
        "multiple choice": "multiple_choice",
        "multiple_choice": "multiple_choice",
        "fill in the blanks": "fill_blanks",
        "fill_blanks": "fill_blanks",
        "case study": "case_study",
        "case_study": "case_study",
        "essay": "essay",
        "matching": "matching",
        "ordering": "ordering",
    }
    return aliases.get(raw)


def _bloom_key(item: Dict) -> Optional[str]:
    raw = item.get("value") or item.get("id") or item.get("name") or ""
    return normalize_bloom_level(raw) if raw else None


def check_blueprint_feasibility(
    questions: Iterable,
    questions_count: int,
    blueprint: Dict,
    bloom_enabled: bool = False,
    institution_type: Optional[str] = None,
) -> Dict:
    """Check whether `questions_count` distinct questions satisfy ALL constraints simultaneously.

    Uses bucketed multi-dimensional MRV backtracking over `(unit, difficulty, type, bloom)`
    equivalence classes so even 10,000+ bank questions validate in milliseconds.
    """
    target_total = max(0, int(questions_count or 0))
    if target_total == 0:
        return {"feasible": True, "assignedCount": 0, "shortfall": 0, "conflicts": [], "searchExhausted": False}

    bp = blueprint or {}
    unit_targets = _targets_from_items(bp.get("units") or [], lambda u: str(u.get("id")) if u.get("id") is not None and not u.get("isExcluded") else None, target_total)
    diff_targets = _targets_from_items(bp.get("difficulty") or [], _diff_key, target_total)
    type_targets = _targets_from_items(bp.get("types") or [], _type_key, target_total)
    bloom_targets = _targets_from_items(bp.get("bloom") or [], _bloom_key, target_total) if bloom_enabled else {}

    # Build equivalence-class buckets `(u_key, d_key, t_key, b_key) -> available count`
    buckets: Counter = Counter()
    for q in questions:
        u_id = resolve_question_unit_id(q, institution_type=institution_type)
        u_k = str(u_id) if u_id is not None else ""
        if unit_targets and u_k not in unit_targets:
            continue
        d_raw = getattr(q, "difficulty", None)
        d_k = DIFFICULTY_ENUM_MAP.get(int(d_raw)) if d_raw is not None else ""
        if diff_targets and d_k not in diff_targets:
            continue
        t_k = classify_question_type_strict(q) or ""
        if type_targets and t_k not in type_targets:
            continue
        if bloom_targets:
            b_k = normalize_bloom_level(getattr(q, "bloomLevel", None)) or ""
            if b_k not in bloom_targets:
                continue
        else:
            b_k = ""
        buckets[(u_k, d_k, t_k, b_k)] += 1

    dims: List[Tuple[int, str, Dict[str, int]]] = []
    if unit_targets:
        dims.append((0, "الوحدة", unit_targets))
    if diff_targets:
        dims.append((1, "الصعوبة", diff_targets))
    if type_targets:
        dims.append((2, "النوع", type_targets))
    if bloom_targets:
        dims.append((3, "بلوم", bloom_targets))

    conflicts: List[str] = []
    total_eligible = sum(buckets.values())
    if total_eligible < target_total:
        conflicts.append(
            f"إجمالي الأسئلة التي تحقق تقاطع الشروط معاً هو ({total_eligible}) فقط، والمطلوب ({target_total})."
        )

    # Immediate per-constraint feasibility check inside the intersected pool
    max_dim_deficit = 0
    for d_idx, d_label, t_map in dims:
        dim_deficit = 0
        for val_key, needed in t_map.items():
            avail = sum(cnt for bkey, cnt in buckets.items() if bkey[d_idx] == val_key)
            if avail < needed:
                dim_deficit += needed - avail
                conflicts.append(
                    f"ضمن تقاطع الشروط، {d_label} «{val_key}» يتوفر منها ({avail}) فقط والمطلوب ({needed})."
                )
        if dim_deficit > max_dim_deficit:
            max_dim_deficit = dim_deficit

    if conflicts:
        shortfall = max(target_total - total_eligible, max_dim_deficit, 1)
        return {
            "feasible": False,
            "assignedCount": max(0, target_total - shortfall),
            "shortfall": shortfall,
            "conflicts": conflicts[:8],
            "searchExhausted": False,
        }

    # Build remaining-demand map and run MRV DFS over bucket classes
    remaining: List[Dict[str, int]] = [dict(t_map) for _, _, t_map in dims]
    bucket_keys = list(buckets.keys())
    bucket_caps = [buckets[k] for k in bucket_keys]

    # Map each (dim_idx, val_key) -> matching bucket indices
    idx_by_constraint: Dict[Tuple[int, str], List[int]] = {}
    for d_i in range(len(dims)):
        tuple_pos = dims[d_i][0]
        for b_i, b_key in enumerate(bucket_keys):
            idx_by_constraint.setdefault((d_i, b_key[tuple_pos]), []).append(b_i)

    nodes = [0]
    best_assigned = [0]

    def _pick_most_constrained():
        best_choice = None
        best_score = None
        for d_i, rem_map in enumerate(remaining):
            for v_key, need in rem_map.items():
                if need <= 0:
                    continue
                cands = [bi for bi in idx_by_constraint.get((d_i, v_key), []) if bucket_caps[bi] > 0]
                cap_sum = sum(bucket_caps[bi] for bi in cands)
                if cap_sum < need:
                    return ("DEAD", d_i, v_key, need, cap_sum)
                # MRV: smallest slack first, then fewest bucket choices
                score = (cap_sum - need, len(cands))
                if best_score is None or score < best_score:
                    best_score = score
                    best_choice = (d_i, v_key, need, cands)
        return best_choice

    def _dfs(assigned_so_far: int) -> bool:
        nodes[0] += 1
        if assigned_so_far > best_assigned[0]:
            best_assigned[0] = assigned_so_far
        if assigned_so_far >= target_total or all(v <= 0 for rm in remaining for v in rm.values()):
            return True
        if nodes[0] > MAX_SEARCH_NODES:
            return False

        choice = _pick_most_constrained()
        if choice is None:
            return assigned_so_far >= target_total
        if choice[0] == "DEAD":
            return False

        _, _, need, cands = choice
        # Sort buckets by highest remaining capacity for fast solution discovery
        cands.sort(key=lambda bi: -bucket_caps[bi])
        b_i = cands[0]
        b_key = bucket_keys[b_i]

        max_take = min(bucket_caps[b_i], need)
        for d_i, (tuple_pos, _, _) in enumerate(dims):
            r_val = remaining[d_i].get(b_key[tuple_pos], 0)
            if r_val < max_take:
                max_take = r_val

        # Decide EXACTLY how many items to take from bucket `b_i` once;
        # zero out `bucket_caps[b_i]` during recursion so we never re-branch on `b_i`!
        saved_cap = bucket_caps[b_i]
        for take in range(max_take, -1, -1):
            if take == 0 and len(cands) == 1:
                continue
            bucket_caps[b_i] = 0
            for d_i, (tuple_pos, _, _) in enumerate(dims):
                remaining[d_i][b_key[tuple_pos]] -= take
            if _dfs(assigned_so_far + take):
                return True
            for d_i, (tuple_pos, _, _) in enumerate(dims):
                remaining[d_i][b_key[tuple_pos]] += take
            bucket_caps[b_i] = saved_cap
        return False

    ok = _dfs(0)
    exhausted = nodes[0] > MAX_SEARCH_NODES and not ok
    shortfall = 0 if ok else max(1, target_total - best_assigned[0])
    out_conflicts = []
    if not ok:
        if exhausted:
            out_conflicts.append("تعذر إيجاد توليفة متوافقة ضمن حد البحث الآمن؛ يرجى تبسيط القيود المتقاطعة أو تقليل العدد.")
        else:
            out_conflicts.append(
                f"تقاطع القيود (الوحدة × الصعوبة × النوع{' × بلوم' if bloom_enabled else ''}) لا يسمح بتكوين ({target_total}) سؤالاً معاً. أقصى ما أمكن تكوينه هو ({best_assigned[0]}) سؤال."
            )

    return {
        "feasible": ok,
        "assignedCount": target_total if ok else best_assigned[0],
        "shortfall": shortfall,
        "conflicts": out_conflicts,
        "searchExhausted": exhausted,
    }
