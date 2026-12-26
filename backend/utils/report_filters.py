"""Shared safe filtering, validation, and sorting helpers for report ViewSets."""

from django.utils.dateparse import parse_date

_TRUE_TOKENS = {'true', '1', 'yes'}
_FALSE_TOKENS = {'false', '0', 'no'}
_EMPTY_TOKENS = {'', 'all', 'null', 'none', 'undefined'}


def parse_int_param(raw):
    """Return (int_value, is_valid). Empty tokens return (None, True)."""
    if raw is None:
        return None, True
    text = str(raw).strip()
    if text.lower() in _EMPTY_TOKENS:
        return None, True
    if text.isdigit():
        return int(text), True
    return None, False


def parse_bool_param(raw):
    """Return True, False, or None (for empty/null/all/unrecognized)."""
    if raw is None:
        return None
    if isinstance(raw, bool):
        return raw
    text = str(raw).strip().lower()
    if text in _TRUE_TOKENS:
        return True
    if text in _FALSE_TOKENS:
        return False
    return None


def parse_date_param(raw):
    """Return (date_obj, is_valid). Empty tokens return (None, True)."""
    if raw is None:
        return None, True
    text = str(raw).strip()
    if text.lower() in _EMPTY_TOKENS:
        return None, True
    parsed = parse_date(text)
    return (parsed, True) if parsed is not None else (None, False)


def apply_safe_sort(qs, request, sort_map, tie_breaker='-id'):
    """Apply whitelisted sort_by ordering to avoid Core AllMVS FieldError/400."""
    raw = (request.query_params.get('sort_by') or '').strip()
    if not raw:
        return qs
    desc = raw.startswith('-')
    key = raw.lstrip('-')
    db_field = sort_map.get(key)
    if not db_field:
        return qs
    prefix = '-' if desc else ''
    return qs.order_by(f'{prefix}{db_field}', tie_breaker)


def exam_subject_display(exam):
    """Return accurate subject Arabic/English name for school, university, or institute exams."""
    if not exam:
        return ''
    if getattr(exam, 'institution_type', None) == 'school':
        subj = getattr(exam, 'school_subject', None) or getattr(exam, 'subject', None)
    else:
        subj = getattr(exam, 'subject', None) or getattr(exam, 'school_subject', None)
    if not subj:
        return ''
    return getattr(subj, 'name_ar', None) or getattr(subj, 'name_en', None) or ''
