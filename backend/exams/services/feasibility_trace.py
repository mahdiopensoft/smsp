"""Transparent trace builder for multi-dimensional blueprint feasibility failures.

Turns raw `(unit, difficulty, type, bloom)` equivalence buckets and the solver's
best partial assignment into crystal-clear Arabic breakdown structures that
explain WHICH exact questions exist inside each unit, WHICH slots were filled,
and WHICH quotas remained unfulfilled.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from typing import Dict, List, Tuple

DIFF_LABELS_AR: Dict[str, str] = {
    "easy": "سهل",
    "medium": "متوسط",
    "hard": "صعب",
}

TYPE_LABELS_AR: Dict[str, str] = {
    "single_choice": "اختيار من متعدد (إجابة واحدة)",
    "multiple_choice": "اختيار متعدد (أكثر من إجابة)",
    "true_false": "صواب / خطأ",
    "essay": "أسئلة مقالية (إنشائية)",
    "fill_blanks": "إكمال الفراغات",
    "matching": "مطابقة وتوصيل (مزاوجة)",
    "ordering": "ترتيب وتسلسل",
    "case_study": "دراسة حالة",
}

TYPE_SHORT_AR: Dict[str, str] = {
    "single_choice": "فردي",
    "multiple_choice": "متعدد",
    "true_false": "صواب/خطأ",
    "essay": "مقالي",
    "fill_blanks": "فراغات",
    "matching": "مطابقة",
    "ordering": "ترتيب",
    "case_study": "دراسة حالة",
}


def format_dim_value(pos: int, val: str, unit_names: Dict[str, str], short: bool = False) -> str:
    if pos == 0:
        return unit_names.get(val, f"وحدة #{val}")
    if pos == 1:
        return DIFF_LABELS_AR.get(val, val)
    if pos == 2:
        return (TYPE_SHORT_AR if short else TYPE_LABELS_AR).get(val, val)
    return val


def build_unit_names(blueprint: Dict) -> Dict[str, str]:
    return {
        str(u.get("id")): (u.get("name") or u.get("name_ar") or f"وحدة #{u.get('id')}")
        for u in (blueprint.get("units") or [])
        if u.get("id") is not None
    }


def build_feasibility_trace(
    buckets: Counter,
    bucket_keys: List[Tuple[str, str, str, str]],
    best_taken: Dict[int, int],
    dims: List[Tuple[int, str, Dict[str, int]]],
    unit_targets: Dict[str, int],
    unit_names: Dict[str, str],
) -> Dict:
    """Build structured `unfulfilled` and `unitMatrix` arrays for UI transparency."""
    picked_by_unit: Dict[str, List[Dict]] = defaultdict(list)
    picked_dim_counts: List[Counter] = [Counter() for _ in dims]
    picked_total = 0

    for b_i, cnt in sorted(best_taken.items()):
        if cnt <= 0:
            continue
        bk = bucket_keys[b_i]
        u_k, d_k, t_k, b_k = bk
        picked_total += cnt
        picked_by_unit[u_k].append(
            {
                "count": cnt,
                "difficulty": d_k,
                "difficultyLabel": DIFF_LABELS_AR.get(d_k, d_k) if d_k else "",
                "type": t_k,
                "typeLabel": TYPE_SHORT_AR.get(t_k, t_k) if t_k else "",
                "bloom": b_k,
            }
        )
        for d_i, (tuple_pos, _, _) in enumerate(dims):
            picked_dim_counts[d_i][bk[tuple_pos]] += cnt

    # 1. Exact unmet quotas across every active dimension
    unfulfilled: List[Dict] = []
    for d_i, (tuple_pos, d_label, t_map) in enumerate(dims):
        for val_key, needed in t_map.items():
            filled = picked_dim_counts[d_i].get(val_key, 0)
            missing = max(0, needed - filled)
            if missing > 0:
                unfulfilled.append(
                    {
                        "dimension": d_label,
                        "key": val_key,
                        "label": format_dim_value(tuple_pos, val_key, unit_names),
                        "needed": needed,
                        "filled": filled,
                        "missing": missing,
                    }
                )

    # 2. Per-unit actual inventory + picked items
    avail_by_unit: Dict[str, Counter] = defaultdict(Counter)
    for (u_k, d_k, t_k, _b_k), cnt in buckets.items():
        if cnt > 0:
            avail_by_unit[u_k][(d_k, t_k)] += cnt

    unit_order = list(unit_targets.keys()) if unit_targets else sorted(avail_by_unit.keys())
    unit_matrix: List[Dict] = []
    for u_k in unit_order:
        req = unit_targets.get(u_k, 0)
        picked_items = sorted(
            picked_by_unit.get(u_k, []),
            key=lambda x: (x["difficulty"], x["type"]),
        )
        picked_cnt = sum(x["count"] for x in picked_items)
        cells = []
        for (d_k, t_k), cnt in sorted(avail_by_unit.get(u_k, {}).items()):
            cells.append(
                {
                    "count": cnt,
                    "difficulty": d_k,
                    "difficultyLabel": DIFF_LABELS_AR.get(d_k, d_k) if d_k else "",
                    "type": t_k,
                    "typeLabel": TYPE_SHORT_AR.get(t_k, t_k) if t_k else "",
                }
            )
        unit_matrix.append(
            {
                "unitId": u_k,
                "unitName": unit_names.get(u_k, f"وحدة #{u_k}") if u_k else "بدون وحدة",
                "required": req,
                "pickedCount": picked_cnt,
                "missing": max(0, req - picked_cnt),
                "pickedItems": picked_items,
                "availableTotal": sum(c["count"] for c in cells),
                "availableCells": cells,
            }
        )

    return {
        "pickedTotal": picked_total,
        "unfulfilled": unfulfilled,
        "unitMatrix": unit_matrix,
    }


def complete_partial_assignment(
    bucket_keys: List[Tuple[str, str, str, str]],
    bucket_caps: List[int],
    dims: List[Tuple[int, str, Dict[str, int]]],
    base_taken: Dict[int, int],
) -> Dict[int, int]:
    """Extend a solver partial assignment greedily (respecting all remaining quotas).

    MRV DFS prunes dead branches early once `target_total` becomes unreachable, which
    can leave an otherwise valid slot blank in the failure explanation. This pass
    fills every remaining valid slot strictly without exceeding any quota so the
    UI trace pinpoints the TRUE irreducible gap.
    """
    taken: Dict[int, int] = dict(base_taken)
    remaining: List[Dict[str, int]] = [dict(t_map) for _, _, t_map in dims]
    caps = list(bucket_caps)
    for b_i, cnt in taken.items():
        if cnt <= 0:
            continue
        bk = bucket_keys[b_i]
        caps[b_i] = max(0, caps[b_i] - cnt)
        for d_i, (tuple_pos, _, _) in enumerate(dims):
            if bk[tuple_pos] in remaining[d_i]:
                remaining[d_i][bk[tuple_pos]] = max(0, remaining[d_i][bk[tuple_pos]] - cnt)

    # Greedily take from the tightest bucket that satisfies positive remaining quotas
    while True:
        best_bi = None
        best_slack = None
        for b_i, cap in enumerate(caps):
            if cap <= 0:
                continue
            bk = bucket_keys[b_i]
            can_take = cap
            for d_i, (tuple_pos, _, _) in enumerate(dims):
                can_take = min(can_take, remaining[d_i].get(bk[tuple_pos], 0))
            if can_take <= 0:
                continue
            slack = sum(remaining[d_i].get(bk[tuple_pos], 0) for d_i, (tuple_pos, _, _) in enumerate(dims))
            if best_slack is None or slack < best_slack:
                best_slack = slack
                best_bi = b_i
        if best_bi is None:
            break
        bk = bucket_keys[best_bi]
        taken[best_bi] = taken.get(best_bi, 0) + 1
        caps[best_bi] -= 1
        for d_i, (tuple_pos, _, _) in enumerate(dims):
            remaining[d_i][bk[tuple_pos]] -= 1
    return taken


def build_bottleneck_notes(
    buckets: Counter,
    dims: List[Tuple[int, str, Dict[str, int]]],
    unit_names: Dict[str, str],
    limit: int = 5,
) -> List[str]:
    notes: List[str] = []
    for d_pos, d_label, t_map in dims:
        for val_key, needed in t_map.items():
            matching = [(bk, cnt) for bk, cnt in buckets.items() if bk[d_pos] == val_key]
            avail = sum(cnt for _, cnt in matching)
            if avail <= needed:
                val_lbl = format_dim_value(d_pos, val_key, unit_names)
                if d_pos == 1:
                    u_set = sorted({format_dim_value(0, bk[0], unit_names) for bk, _ in matching if bk[0]})
                    t_set = sorted({format_dim_value(2, bk[2], unit_names) for bk, _ in matching if bk[2]})
                    notes.append(
                        f"ملاحظة: {d_label} «{val_lbl}» متوفر ({avail} من {needed}) لكنه محصور داخل [{('، '.join(u_set[:3]))}] بنوع [{('، '.join(t_set[:3]))}]، مما يستهلك حصة هذه الوحدة وهذا النوع معاً."
                    )
                elif d_pos == 2:
                    u_set = sorted({format_dim_value(0, bk[0], unit_names) for bk, _ in matching if bk[0]})
                    d_set = sorted({format_dim_value(1, bk[1], unit_names) for bk, _ in matching if bk[1]})
                    notes.append(
                        f"ملاحظة: {d_label} «{val_lbl}» متوفر ({avail} من {needed}) لكنه محصور داخل [{('، '.join(u_set[:3]))}] بصعوبة [{('، '.join(d_set[:3]))}]، مما يقيّد بقية الوحدات."
                    )
                elif d_pos == 0:
                    t_set = sorted({format_dim_value(2, bk[2], unit_names) for bk, _ in matching if bk[2]})
                    d_set = sorted({format_dim_value(1, bk[1], unit_names) for bk, _ in matching if bk[1]})
                    notes.append(
                        f"ملاحظة: {d_label} «{val_lbl}» متوفر فيها ({avail} من {needed}) فقط وكلها بصعوبة [{('، '.join(d_set[:3]))}] ونوع [{('، '.join(t_set[:3]))}]، مما يقيّد بقية الصعوبات والأنواع."
                    )
                if len(notes) >= limit:
                    return notes
    return notes
