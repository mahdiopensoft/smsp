import re
from django.db import transaction
from django.db.models import Max
from academic.choices.school_choices import (
    ClassPhaseChoice,
    ClassTypeChoice,
    normalize_class_type_value,
    normalize_stage_value,
)
from academic.models.schools.SchoolLevel import SchoolLevel

_INDIC_DIGITS_MAP = str.maketrans('٠١٢٣٤٥٦٧٨٩', '0123456789')
_ARABIC_NORM_MAP = str.maketrans({
    'أ': 'ا',
    'إ': 'ا',
    'آ': 'ا',
    'ى': 'ي',
    'ة': 'ه',
})


def normalize_level_name(name) -> str:
    """Normalize Arabic/Latin school level name for fallback matching."""
    if name is None:
        return ''
    text = str(name).translate(_INDIC_DIGITS_MAP).translate(_ARABIC_NORM_MAP)
    text = text.replace('ـ', '')
    text = re.sub(r'\s+', ' ', text).strip().lower()
    return text


def _clean_optional_str(value, max_len=None):
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    if max_len is not None:
        text = text[:max_len]
    return text


def _parse_optional_int(value):
    if value is None or value == '' or isinstance(value, bool):
        return None
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return None


def _parse_bool(value, default=False):
    if value is None or value == '':
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(int(value))
    text = str(value).strip().lower()
    if text in ('1', 'true', 'yes', 'on', 'نعم', 'مفعل'):
        return True
    if text in ('0', 'false', 'no', 'off', 'لا', 'معطل', 'غير مفعل'):
        return False
    return default


def resolve_school_level(control_id=None, code=None, name_ar=None, include_inactive=True):
    """
    Resolve an existing active (non-deleted) SchoolLevel using strict priority:
    1) control_id
    2) code (case-insensitive exact match)
    3) name_ar (case-insensitive exact match, then normalized fallback)
    Returns (instance, matched_by) where matched_by in ('control_id', 'code', 'name_ar', None).
    """
    qs = SchoolLevel.objects.filter(is_deleted=False)
    if not include_inactive:
        qs = qs.filter(is_active=True)

    cid = _parse_optional_int(control_id)
    if cid is not None:
        match = qs.filter(control_id=cid).first()
        if match is not None:
            return match, 'control_id'

    clean_code = _clean_optional_str(code)
    if clean_code:
        match = qs.filter(code__iexact=clean_code).first()
        if match is not None:
            return match, 'code'

    clean_name = _clean_optional_str(name_ar)
    if clean_name:
        match = qs.filter(name_ar__iexact=clean_name).first()
        if match is not None:
            return match, 'name_ar'

        norm_target = normalize_level_name(clean_name)
        if norm_target:
            for candidate in qs.only('id', 'name_ar'):
                if normalize_level_name(candidate.name_ar) == norm_target:
                    return candidate, 'name_ar'

    return None, None


def _find_next_free_order(exclude_pk=None) -> int:
    qs = SchoolLevel.objects.filter(is_deleted=False)
    if exclude_pk is not None:
        qs = qs.exclude(pk=exclude_pk)
    used = set(qs.values_list('order', flat=True))
    max_used = max(used) if used else 0
    candidate = max_used + 1
    if candidate <= 1000 and candidate not in used:
        return candidate
    for num in range(1, 1001):
        if num not in used:
            return num
    raise ValueError("لا يوجد رقم ترتيب متاح ضمن النطاق 1..1000")


def _resolve_order_conflict(target_order: int, instance=None):
    """Ensure target_order is free by swapping or shifting any conflicting active row."""
    qs = SchoolLevel.objects.filter(order=target_order, is_deleted=False)
    if instance is not None:
        qs = qs.exclude(pk=instance.pk)
    conflict = qs.first()
    if conflict is None:
        return

    # Move conflicting record temporarily or permanently to a free order (or swap)
    if instance is not None and instance.order is not None and instance.order != target_order:
        old_order = instance.order
        temp_order = _find_next_free_order()
        SchoolLevel.objects.filter(pk=instance.pk).update(order=temp_order)
        SchoolLevel.objects.filter(pk=conflict.pk).update(order=old_order)
        instance.order = temp_order
    else:
        next_free = _find_next_free_order(exclude_pk=conflict.pk)
        SchoolLevel.objects.filter(pk=conflict.pk).update(order=next_free)


def upsert_school_level(payload: dict):
    """
    Idempotent upsert for SchoolLevel from Control/Bundle payloads.
    Accepts Control field aliases (phase, class_order, type, stage_code) as well as SMSP names.
    Returns (instance, created, matched_by).
    """
    if not isinstance(payload, dict):
        raise ValueError("payload must be a dictionary")

    control_id = _parse_optional_int(payload.get('control_id'))
    code = _clean_optional_str(payload.get('code'), max_len=50)
    name_ar = _clean_optional_str(payload.get('name_ar'), max_len=255)
    name_en = _clean_optional_str(payload.get('name_en'), max_len=255)

    raw_stage = payload.get('stage')
    if raw_stage in (None, ''):
        raw_stage = payload.get('phase')
    if raw_stage in (None, ''):
        raw_stage = payload.get('stage_code')
    stage = normalize_stage_value(raw_stage)

    raw_type = payload.get('level_type')
    if raw_type in (None, ''):
        raw_type = payload.get('type')
    level_type = normalize_class_type_value(raw_type)

    raw_order = payload.get('order')
    if raw_order in (None, ''):
        raw_order = payload.get('class_order')
    order_val = _parse_optional_int(raw_order)

    has_ministerial = 'ministerial' in payload
    ministerial = _parse_bool(payload.get('ministerial'), default=False) if has_ministerial else None

    has_is_active = 'is_active' in payload
    is_active = _parse_bool(payload.get('is_active'), default=True) if has_is_active else None

    has_note = 'note' in payload
    note = _clean_optional_str(payload.get('note'), max_len=250) if has_note else None

    instance, matched_by = resolve_school_level(
        control_id=control_id,
        code=code,
        name_ar=name_ar,
        include_inactive=True,
    )

    with transaction.atomic(savepoint=True):
        if instance is None:
            if not name_ar:
                raise ValueError("name_ar is required when creating a new SchoolLevel")
            if order_val is None:
                max_order = SchoolLevel.objects.filter(is_deleted=False).aggregate(m=Max('order'))['m'] or 0
                order_val = min(1000, max_order + 1)
            if order_val < 1 or order_val > 1000:
                raise ValueError(f"order/class_order out of bounds (1..1000): {order_val}")
            _resolve_order_conflict(order_val, instance=None)

            instance = SchoolLevel.objects.create(
                control_id=control_id,
                code=code,
                name_ar=name_ar,
                name_en=name_en,
                stage=stage if stage is not None else ClassPhaseChoice.PRIMARY,
                level_type=level_type if level_type is not None else ClassTypeChoice.REGULAR,
                order=order_val,
                ministerial=bool(ministerial) if ministerial is not None else False,
                is_active=bool(is_active) if is_active is not None else True,
                note=note,
            )
            return instance, True, None

        update_fields = []

        if control_id is not None and instance.control_id != control_id:
            instance.control_id = control_id
            update_fields.append('control_id')
        if code is not None and instance.code != code:
            instance.code = code
            update_fields.append('code')
        if name_ar is not None and instance.name_ar != name_ar:
            instance.name_ar = name_ar
            update_fields.append('name_ar')
        if 'name_en' in payload and instance.name_en != name_en:
            instance.name_en = name_en
            update_fields.append('name_en')
        if stage is not None and instance.stage != stage:
            instance.stage = stage
            update_fields.append('stage')
        if level_type is not None and instance.level_type != level_type:
            instance.level_type = level_type
            update_fields.append('level_type')
        if ministerial is not None and instance.ministerial != ministerial:
            instance.ministerial = ministerial
            update_fields.append('ministerial')
        if is_active is not None and instance.is_active != is_active:
            instance.is_active = is_active
            update_fields.append('is_active')
        if has_note and instance.note != note:
            instance.note = note
            update_fields.append('note')
        if order_val is not None and instance.order != order_val:
            if order_val < 1 or order_val > 1000:
                raise ValueError(f"order/class_order out of bounds (1..1000): {order_val}")
            _resolve_order_conflict(order_val, instance=instance)
            instance.order = order_val
            update_fields.append('order')

        if update_fields:
            instance.save(update_fields=update_fields)

        return instance, False, matched_by
