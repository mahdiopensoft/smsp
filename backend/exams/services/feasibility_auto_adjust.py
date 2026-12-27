"""Real solver-backed blueprint auto-adjustment (`unit x difficulty x type x bloom`).

When strict multi-dimensional feasibility fails, computes the closest ACTUAL
feasible blueprint from the real approved bank pool without ever inventing questions:
1. Keep Units + Types (+ Bloom) exact; adjust Difficulty minimally (closest match).
2. Keep Units exact; adjust Types + Difficulty minimally.
3. Adjust Unit quotas minimally to fit actual per-unit inventory, then Types + Difficulty.

Every returned suggestion is re-verified with strict `check_blueprint_feasibility`.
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
from exams.services.feasibility_trace import DIFF_LABELS_AR, TYPE_LABELS_AR, build_unit_names
from exams.services.feasibility_validator import (
    _bloom_key,
    _diff_key,
    _targets_from_items,
    _type_key,
    check_blueprint_feasibility,
)


def _largest_remainder_pct(counts: Dict[str, int], order: List[str]) -> Dict[str, int]:
    total = sum(max(0, counts.get(k, 0)) for k in order)
    if total <= 0:
        return {k: 0 for k in order}
    exact = [(k, (max(0, counts.get(k, 0)) * 100) / total) for k in order]
    floors = [(k, int(v), v - int(v)) for k, v in exact]
    rem = 100 - sum(f for _, f, _ in floors)
    ranked = sorted(range(len(floors)), key=lambda i: (-floors[i][2], i))
    out = {k: f for k, f, _ in floors}
    for idx in ranked[:rem]:
        out[floors[idx][0]] += 1
    return out


def _apply_difficulty_counts(bp: Dict, diff_counts: Dict[str, int]) -> Dict:
    out = dict(bp)
    diff_items = [dict(d) for d in (bp.get("difficulty") or [])]
    keys = ["easy", "medium", "hard"]
    pcts = _largest_remainder_pct(diff_counts, keys)
    seen = set()
    for it in diff_items:
        dk = _diff_key(it)
        if dk in keys:
            it["count"] = int(diff_counts.get(dk, 0))
            it["percentage"] = int(pcts.get(dk, 0))
            seen.add(dk)
    for dk in keys:
        if dk not in seen:
            diff_items.append({"name": DIFF_LABELS_AR[dk], "count": int(diff_counts.get(dk, 0)), "percentage": int(pcts.get(dk, 0))})
    out["difficulty"] = diff_items
    return out


def _apply_type_counts(bp: Dict, type_counts: Dict[str, int]) -> Dict:
    out = dict(bp)
    type_items = [dict(t) for t in (bp.get("types") or [])]
    order = []
    for it in type_items:
        tk = _type_key(it)
        if tk and tk not in order:
            order.append(tk)
    for tk in sorted(type_counts):
        if tk and tk not in order:
            order.append(tk)
    pcts = _largest_remainder_pct(type_counts, order)
    seen_types = set()
    for it in type_items:
        tk = _type_key(it)
        if tk:
            it["count"] = int(type_counts.get(tk, 0))
            it["percentage"] = int(pcts.get(tk, 0))
            seen_types.add(tk)
    for tk in order:
        if tk not in seen_types and type_counts.get(tk, 0) > 0:
            type_items.append({
                "id": tk,
                "value": tk,
                "name": TYPE_LABELS_AR.get(tk, tk),
                "count": int(type_counts.get(tk, 0)),
                "percentage": int(pcts.get(tk, 0)),
            })
    out["types"] = type_items
    return out


def _apply_unit_counts(bp: Dict, unit_counts: Dict[str, int]) -> Dict:
    out = dict(bp)
    unit_items = [dict(u) for u in (bp.get("units") or [])]
    active_ids = [str(u.get("id")) for u in unit_items if u.get("id") is not None and not u.get("isExcluded")]
    pcts = _largest_remainder_pct(unit_counts, active_ids)
    for u in unit_items:
        uid = str(u.get("id")) if u.get("id") is not None else ""
        if uid in active_ids:
            u["count"] = int(unit_counts.get(uid, 0))
            u["percentage"] = int(pcts.get(uid, 0))
    out["units"] = unit_items
    return out


def _diff_distance(a: Dict[str, int], b: Dict[str, int]) -> int:
    return sum(abs(a.get(k, 0) - b.get(k, 0)) for k in ("easy", "medium", "hard"))


def _format_changes(
    label: str,
    old_map: Dict[str, int],
    new_map: Dict[str, int],
    label_fn,
) -> List[str]:
    changes: List[str] = []
    all_keys = list(dict.fromkeys(list(old_map.keys()) + list(new_map.keys())))
    for k in all_keys:
        o, n = old_map.get(k, 0), new_map.get(k, 0)
        if o != n:
            changes.append(f"{label} «{label_fn(k)}»: {o} ← {n}")
    return changes


def _pick_closest_questions_for_unit_types(
    buckets: Counter,
    unit_targets: Dict[str, int],
    type_targets: Dict[str, int],
    bloom_targets: Dict[str, int],
    desired_diff: Dict[str, int],
) -> Optional[Counter]:
    """Find a valid assignment matching unit × type × bloom while staying close to desired_diff."""
    # Order candidate buckets favoring desired difficulty counts with remaining demand
    rem_u = dict(unit_targets)
    rem_t = dict(type_targets)
    rem_b = dict(bloom_targets)
    rem_d = dict(desired_diff)
    caps = Counter(buckets)
    picked: Counter = Counter()

    def _dfs_pick(assigned: int, target: int, nodes: List[int]) -> bool:
        nodes[0] += 1
        if assigned == target:
            return True
        if nodes[0] > 15000:
            return False
        # Pick most constrained active unit or type
        best_cands = None
        for u_k, need_u in rem_u.items():
            if need_u <= 0:
                continue
            cands = [
                bk for bk, cap in caps.items()
                if cap > 0 and bk[0] == u_k
                and (not rem_t or rem_t.get(bk[2], 0) > 0)
                and (not rem_b or rem_b.get(bk[3], 0) > 0)
            ]
            if not cands:
                return False
            if best_cands is None or len(cands) < len(best_cands):
                best_cands = cands
        if not best_cands:
            return False
        # Prefer difficulty keys with remaining desired quota; break ties by keeping rarer levels (hard > medium > easy)
        diff_rank = {"hard": 3, "medium": 2, "easy": 1}
        best_cands.sort(key=lambda bk: (-(1 if rem_d.get(bk[1], 0) > 0 else 0), -diff_rank.get(bk[1], 0), -caps[bk]))
        for bk in best_cands:
            caps[bk] -= 1
            picked[bk] += 1
            if rem_u:
                rem_u[bk[0]] -= 1
            if rem_t:
                rem_t[bk[2]] -= 1
            if rem_b:
                rem_b[bk[3]] -= 1
            if bk[1] in rem_d:
                rem_d[bk[1]] -= 1
            if _dfs_pick(assigned + 1, target, nodes):
                return True
            caps[bk] += 1
            picked[bk] -= 1
            if picked[bk] == 0:
                del picked[bk]
            if rem_u:
                rem_u[bk[0]] += 1
            if rem_t:
                rem_t[bk[2]] += 1
            if rem_b:
                rem_b[bk[3]] += 1
            if bk[1] in rem_d:
                rem_d[bk[1]] += 1
        return False

    total = sum(unit_targets.values()) if unit_targets else sum(type_targets.values())
    if _dfs_pick(0, total, [0]):
        return picked
    return None


def _build_greedy_unit_fill(
    buckets: Counter,
    unit_targets: Dict[str, int],
    desired_diff: Dict[str, int],
    desired_types: Dict[str, int],
    target_total: int,
    adjust_units: bool = False,
) -> Optional[Tuple[Dict[str, int], Dict[str, int], Dict[str, int]]]:
    caps = Counter(buckets)
    rem_u = dict(unit_targets)
    if adjust_units and rem_u:
        # Cap each unit to its available count and move deficit to units with surplus
        avail_by_u = Counter()
        for bk, c in caps.items():
            avail_by_u[bk[0]] += c
        if sum(avail_by_u[u] for u in rem_u) < target_total:
            return None
        overflow = 0
        for u in list(rem_u):
            if rem_u[u] > avail_by_u[u]:
                overflow += rem_u[u] - avail_by_u[u]
                rem_u[u] = avail_by_u[u]
        while overflow > 0:
            surplus = [u for u in rem_u if avail_by_u[u] > rem_u[u]]
            if not surplus:
                break
            surplus.sort(key=lambda u: -(avail_by_u[u] - rem_u[u]))
            rem_u[surplus[0]] += 1
            overflow -= 1

    out_u: Counter = Counter()
    out_d: Counter = Counter()
    out_t: Counter = Counter()
    rem_d = Counter(desired_diff)
    rem_t = Counter(desired_types)

    if rem_u:
        for u_k, need_u in rem_u.items():
            for _ in range(need_u):
                cands = [bk for bk, c in caps.items() if c > 0 and bk[0] == u_k]
                if not cands:
                    return None
                cands.sort(
                    key=lambda bk: (
                        -(1 if rem_t.get(bk[2], 0) > 0 else 0),
                        -(1 if rem_d.get(bk[1], 0) > 0 else 0),
                        -caps[bk],
                    )
                )
                bk = cands[0]
                caps[bk] -= 1
                out_u[bk[0]] += 1
                out_d[bk[1]] += 1
                out_t[bk[2]] += 1
                if rem_t[bk[2]] > 0:
                    rem_t[bk[2]] -= 1
                if rem_d[bk[1]] > 0:
                    rem_d[bk[1]] -= 1
    else:
        for _ in range(target_total):
            cands = [bk for bk, c in caps.items() if c > 0]
            if not cands:
                return None
            cands.sort(
                key=lambda bk: (
                    -(1 if rem_t.get(bk[2], 0) > 0 else 0),
                    -(1 if rem_d.get(bk[1], 0) > 0 else 0),
                    -caps[bk],
                )
            )
            bk = cands[0]
            caps[bk] -= 1
            out_d[bk[1]] += 1
            out_t[bk[2]] += 1
            if rem_t[bk[2]] > 0:
                rem_t[bk[2]] -= 1
            if rem_d[bk[1]] > 0:
                rem_d[bk[1]] -= 1

    return dict(out_u), dict(out_d), dict(out_t)


def auto_adjust_blueprint(
    questions: Iterable,
    questions_count: int,
    blueprint: Dict,
    bloom_enabled: bool = False,
    institution_type: Optional[str] = None,
) -> Dict:
    """Compute and strictly verify the closest feasible blueprint for `questions_count`."""
    q_list = list(questions)
    target_total = max(0, int(questions_count or 0))
    bp = blueprint or {}
    unit_names = build_unit_names(bp)

    strict_now = check_blueprint_feasibility(
        q_list, target_total, bp, bloom_enabled=bloom_enabled, institution_type=institution_type
    )
    if strict_now["feasible"]:
        return {
            "feasible": True,
            "adjusted": False,
            "strategy": "already_feasible",
            "changes": [],
            "suggestedBlueprint": bp,
            "verification": strict_now,
        }

    unit_targets = _targets_from_items(
        bp.get("units") or [],
        lambda u: str(u.get("id")) if u.get("id") is not None and not u.get("isExcluded") else None,
        target_total,
    )
    diff_targets = _targets_from_items(bp.get("difficulty") or [], _diff_key, target_total)
    type_targets = _targets_from_items(bp.get("types") or [], _type_key, target_total)
    bloom_targets = _targets_from_items(bp.get("bloom") or [], _bloom_key, target_total) if bloom_enabled else {}

    buckets: Counter = Counter()
    for q in q_list:
        u_id = resolve_question_unit_id(q, institution_type=institution_type)
        u_k = str(u_id) if u_id is not None else ""
        if unit_targets and u_k not in unit_targets:
            continue
        d_raw = getattr(q, "difficulty", None)
        d_k = DIFFICULTY_ENUM_MAP.get(int(d_raw)) if d_raw is not None else ""
        t_k = classify_question_type_strict(q) or ""
        b_k = (normalize_bloom_level(getattr(q, "bloomLevel", None)) or "") if bloom_targets else ""
        if not t_k or d_k not in ("easy", "medium", "hard"):
            continue
        buckets[(u_k, d_k, t_k, b_k)] += 1

    # Strategy 1: keep Units + Types (+ Bloom) exact; adjust Difficulty only
    picked_1 = _pick_closest_questions_for_unit_types(buckets, unit_targets, type_targets, bloom_targets, diff_targets)
    if picked_1:
        new_diff = Counter()
        for bk, cnt in picked_1.items():
            new_diff[bk[1]] += cnt
        candidate_bp = _apply_difficulty_counts(bp, dict(new_diff))
        verify = check_blueprint_feasibility(
            q_list, target_total, candidate_bp, bloom_enabled=bloom_enabled, institution_type=institution_type
        )
        if verify["feasible"]:
            changes = _format_changes("الصعوبة", diff_targets, dict(new_diff), lambda k: DIFF_LABELS_AR.get(k, k))
            return {
                "feasible": True,
                "adjusted": True,
                "strategy": "adjust_difficulty_only",
                "changes": changes,
                "suggestedBlueprint": candidate_bp,
                "verification": verify,
            }

    # Strategy 2: keep Units exact; adjust Types + Difficulty
    for adjust_units, strategy_name in ((False, "adjust_types_and_difficulty"), (True, "adjust_units_types_difficulty")):
        res = _build_greedy_unit_fill(
            buckets, unit_targets, diff_targets, type_targets, target_total, adjust_units=adjust_units
        )
        if not res:
            continue
        new_u, new_d, new_t = res
        candidate_bp = _apply_difficulty_counts(_apply_type_counts(bp, new_t), new_d)
        if adjust_units and new_u:
            candidate_bp = _apply_unit_counts(candidate_bp, new_u)
        verify = check_blueprint_feasibility(
            q_list, target_total, candidate_bp, bloom_enabled=bloom_enabled, institution_type=institution_type
        )
        if verify["feasible"]:
            changes = []
            if adjust_units:
                changes.extend(_format_changes("الوحدة", unit_targets, new_u, lambda k: unit_names.get(k, k)))
            changes.extend(_format_changes("النوع", type_targets, new_t, lambda k: TYPE_LABELS_AR.get(k, k)))
            changes.extend(_format_changes("الصعوبة", diff_targets, new_d, lambda k: DIFF_LABELS_AR.get(k, k)))
            return {
                "feasible": True,
                "adjusted": True,
                "strategy": strategy_name,
                "changes": changes,
                "suggestedBlueprint": candidate_bp,
                "verification": verify,
            }

    return {
        "feasible": False,
        "adjusted": False,
        "strategy": "insufficient_pool",
        "changes": [],
        "message": f"إجمالي الأسئلة المعتمدة المتوافقة داخل الوحدات المختارة ({sum(buckets.values())}) أقل من المطلوب ({target_total}).",
        "suggestedBlueprint": None,
        "verification": strict_now,
    }
