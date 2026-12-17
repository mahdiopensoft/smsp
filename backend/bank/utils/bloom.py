"""
Single Source of Truth for Bloom's Taxonomy levels across the backend (REQ-08).

Canonical Arabic values match `Question.BloomChoices`:
    'تذكر', 'فهم', 'تطبيق', 'تحليل', 'تقييم', 'ابتكار'

Legacy aliases (e.g., 'تقويم' -> 'تقييم', 'إبداع'/'تركيب' -> 'ابتكار', English keys, numeric indices)
are normalized automatically so historical records, Excel imports, and API payloads never silently mismatch.
"""

from typing import Any, Iterable, Optional

CANONICAL_BLOOM_LEVELS = (
    'تذكر',
    'فهم',
    'تطبيق',
    'تحليل',
    'تقييم',
    'ابتكار',
)

BLOOM_DEFINITIONS = (
    {"key": "تذكر", "en": "remember", "label": "تذكر (Remember)", "color": "#38bdf8", "ui_color": "info", "default_pct": 20},
    {"key": "فهم", "en": "understand", "label": "فهم (Understand)", "color": "#6366f1", "ui_color": "success", "default_pct": 25},
    {"key": "تطبيق", "en": "apply", "label": "تطبيق (Apply)", "color": "#818cf8", "ui_color": "primary", "default_pct": 25},
    {"key": "تحليل", "en": "analyze", "label": "تحليل (Analyze)", "color": "#a855f7", "ui_color": "warning", "default_pct": 15},
    {"key": "تقييم", "en": "evaluate", "label": "تقييم (Evaluate)", "color": "#c084fc", "ui_color": "deep-orange", "default_pct": 10},
    {"key": "ابتكار", "en": "create", "label": "ابتكار (Create)", "color": "#ec4899", "ui_color": "error", "default_pct": 5},
)

BLOOM_ALIASES = {
    # Remember
    'تذكر': 'تذكر',
    'التذكر': 'تذكر',
    'تذكّر': 'تذكر',
    'remember': 'تذكر',
    'remembering': 'تذكر',
    'knowledge': 'تذكر',
    'معرفة': 'تذكر',
    '1': 'تذكر',
    # Understand
    'فهم': 'فهم',
    'الفهم': 'فهم',
    'استيعاب': 'فهم',
    'understand': 'فهم',
    'understanding': 'فهم',
    'comprehension': 'فهم',
    '2': 'فهم',
    # Apply
    'تطبيق': 'تطبيق',
    'التطبيق': 'تطبيق',
    'apply': 'تطبيق',
    'applying': 'تطبيق',
    'application': 'تطبيق',
    '3': 'تطبيق',
    # Analyze
    'تحليل': 'تحليل',
    'التحليل': 'تحليل',
    'analyze': 'تحليل',
    'analyzing': 'تحليل',
    'analysis': 'تحليل',
    '4': 'تحليل',
    # Evaluate -> Canonical: تقييم
    'تقييم': 'تقييم',
    'التقييم': 'تقييم',
    'تقويم': 'تقييم',
    'التقويم': 'تقييم',
    'evaluate': 'تقييم',
    'evaluating': 'تقييم',
    'evaluation': 'تقييم',
    '5': 'تقييم',
    # Create -> Canonical: ابتكار
    'ابتكار': 'ابتكار',
    'الابتكار': 'ابتكار',
    'إبداع': 'ابتكار',
    'ابداع': 'ابتكار',
    'الإبداع': 'ابتكار',
    'الابداع': 'ابتكار',
    'تركيب': 'ابتكار',
    'التركيب': 'ابتكار',
    'create': 'ابتكار',
    'creating': 'ابتكار',
    'creation': 'ابتكار',
    'synthesis': 'ابتكار',
    '6': 'ابتكار',
}


def normalize_bloom_level(value: Any, default: Optional[str] = None) -> Optional[str]:
    """
    Normalize any Arabic/English/numeric/legacy Bloom label to its canonical value
    in `Question.BloomChoices`.
    """
    if value is None:
        return default
    raw = str(value).strip()
    if not raw:
        return default

    low = raw.lower()
    if raw in BLOOM_ALIASES:
        return BLOOM_ALIASES[raw]
    if low in BLOOM_ALIASES:
        return BLOOM_ALIASES[low]

    # Substring fallback for strings like "تقويم (Evaluate)" or "مستوى الإبداع"
    for alias, canonical in BLOOM_ALIASES.items():
        if len(alias) >= 3 and (alias in raw or alias in low):
            return canonical

    return default


def get_bloom_percentage_from_blueprint(
    bloom_blueprint: Optional[Iterable[dict]],
    canonical_name: str,
    default: float = 0,
) -> float:
    """
    Read percentage for `canonical_name` from a blueprint bloom list, accepting both
    canonical names ('تقييم', 'ابتكار') and legacy aliases ('تقويم', 'إبداع').
    """
    if not bloom_blueprint:
        return default
    target = normalize_bloom_level(canonical_name, canonical_name)
    for item in bloom_blueprint:
        if not isinstance(item, dict):
            continue
        item_name = normalize_bloom_level(item.get('name') or item.get('key'))
        if item_name == target:
            val = item.get('percentage', default)
            return val if val is not None else default
    return default


def build_default_bloom_distribution(setting=None) -> list:
    """Build canonical bloom blueprint array (optionally populated from ExamGenerationSetting)."""
    if setting is not None:
        pct_map = {
            'تذكر': getattr(setting, 'rememberPercentage', 0) or 0,
            'فهم': getattr(setting, 'understandPercentage', 0) or 0,
            'تطبيق': getattr(setting, 'applyPercentage', 0) or 0,
            'تحليل': getattr(setting, 'analyzePercentage', 0) or 0,
            'تقييم': getattr(setting, 'evaluatePercentage', 0) or 0,
            'ابتكار': getattr(setting, 'createPercentage', 0) or 0,
        }
    else:
        pct_map = {d['key']: d['default_pct'] for d in BLOOM_DEFINITIONS}

    return [
        {
            'name': d['key'],
            'percentage': pct_map.get(d['key'], 0),
            'color': d['ui_color'],
        }
        for d in BLOOM_DEFINITIONS
    ]
