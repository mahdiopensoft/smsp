from django.db import transaction
from django.db.models import Max
from academic.models.schools.SchoolSubject import SchoolSubject
from academic.utils.school_level_sync import (
    _clean_optional_str,
    _parse_bool,
    _parse_optional_int,
    normalize_level_name,
)


def resolve_school_subject(control_id=None, subject_code=None, name_ar=None, include_inactive=True):
    """
    Resolve an existing active (non-deleted) SchoolSubject using priority:
    1) control_id
    2) subject_code (case-insensitive exact match)
    3) name_ar (case-insensitive exact match, then normalized fallback)
    Returns (instance, matched_by) where matched_by in ('control_id', 'subject_code', 'name_ar', None).
    """
    qs = SchoolSubject.objects.filter(is_deleted=False)
    if not include_inactive:
        qs = qs.filter(is_active=True)

    cid = _parse_optional_int(control_id)
    if cid is not None:
        match = qs.filter(control_id=cid).first()
        if match is not None:
            return match, 'control_id'

    clean_code = _clean_optional_str(subject_code, max_len=50)
    if clean_code:
        match = qs.filter(subject_code__iexact=clean_code).first()
        if match is not None:
            return match, 'subject_code'

    clean_name = _clean_optional_str(name_ar, max_len=150)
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


def _find_next_free_subject_order(exclude_pk=None) -> int:
    qs = SchoolSubject.objects.filter(is_deleted=False)
    if exclude_pk is not None:
        qs = qs.exclude(pk=exclude_pk)
    used = set(qs.values_list('subject_order', flat=True))
    max_used = max(used) if used else 0
    candidate = max_used + 1
    if candidate <= 1000 and candidate not in used:
        return candidate
    for num in range(1, 1001):
        if num not in used:
            return num
    raise ValueError("لا يوجد رقم ترتيب متاح للمادة ضمن النطاق 1..1000")


def _resolve_subject_order_conflict(target_order: int, instance=None):
    """Ensure target subject_order is free by swapping or shifting any conflicting active row."""
    qs = SchoolSubject.objects.filter(subject_order=target_order, is_deleted=False)
    if instance is not None:
        qs = qs.exclude(pk=instance.pk)
    conflict = qs.first()
    if conflict is None:
        return

    if instance is not None and instance.subject_order is not None and instance.subject_order != target_order:
        old_order = instance.subject_order
        temp_order = _find_next_free_subject_order()
        SchoolSubject.objects.filter(pk=instance.pk).update(subject_order=temp_order)
        SchoolSubject.objects.filter(pk=conflict.pk).update(subject_order=old_order)
        instance.subject_order = temp_order
    else:
        next_free = _find_next_free_subject_order(exclude_pk=conflict.pk)
        SchoolSubject.objects.filter(pk=conflict.pk).update(subject_order=next_free)


def upsert_school_subject(payload: dict):
    """
    Idempotent upsert for SchoolSubject from Control/Bundle payloads.
    Accepts Control aliases (code, active) as well as SMSP field names.
    Returns (instance, created, matched_by).
    """
    if not isinstance(payload, dict):
        raise ValueError("payload must be a dictionary")

    control_id = _parse_optional_int(payload.get('control_id'))
    raw_code = payload.get('subject_code')
    if raw_code in (None, ''):
        raw_code = payload.get('code')
    has_code = 'subject_code' in payload or 'code' in payload
    subject_code = _clean_optional_str(raw_code, max_len=50) if has_code else None

    name_ar = _clean_optional_str(payload.get('name_ar'), max_len=150)
    has_name_en = 'name_en' in payload
    name_en = _clean_optional_str(payload.get('name_en'), max_len=150) if has_name_en else None

    has_ministerial = 'is_ministerial' in payload
    is_ministerial = _parse_bool(payload.get('is_ministerial'), default=True) if has_ministerial else None

    has_detailed = 'is_detailed' in payload
    is_detailed = _parse_bool(payload.get('is_detailed'), default=True) if has_detailed else None

    raw_active = payload.get('is_active') if 'is_active' in payload else payload.get('active')
    has_active = 'is_active' in payload or 'active' in payload
    is_active = _parse_bool(raw_active, default=True) if has_active else None

    has_note = 'note' in payload
    note = _clean_optional_str(payload.get('note'), max_len=250) if has_note else None

    order_val = _parse_optional_int(payload.get('subject_order'))

    instance, matched_by = resolve_school_subject(
        control_id=control_id,
        subject_code=subject_code,
        name_ar=name_ar,
        include_inactive=True,
    )

    with transaction.atomic(savepoint=True):
        if instance is None:
            if not name_ar:
                raise ValueError("name_ar is required when creating a new SchoolSubject")
            if order_val is None:
                max_order = SchoolSubject.objects.filter(is_deleted=False).aggregate(m=Max('subject_order'))['m'] or 0
                order_val = min(1000, max_order + 1)
            if order_val < 1 or order_val > 1000:
                raise ValueError(f"subject_order out of bounds (1..1000): {order_val}")
            _resolve_subject_order_conflict(order_val, instance=None)

            instance = SchoolSubject.objects.create(
                control_id=control_id,
                subject_code=subject_code,
                name_ar=name_ar,
                name_en=name_en,
                is_ministerial=bool(is_ministerial) if is_ministerial is not None else True,
                is_detailed=bool(is_detailed) if is_detailed is not None else True,
                subject_order=order_val,
                is_active=bool(is_active) if is_active is not None else True,
                note=note,
            )
            return instance, True, None

        update_fields = []
        if control_id is not None and instance.control_id != control_id:
            instance.control_id = control_id
            update_fields.append('control_id')
        if subject_code is not None and instance.subject_code != subject_code:
            instance.subject_code = subject_code
            update_fields.append('subject_code')
        if name_ar is not None and instance.name_ar != name_ar:
            instance.name_ar = name_ar
            update_fields.append('name_ar')
        if has_name_en and instance.name_en != name_en:
            instance.name_en = name_en
            update_fields.append('name_en')
        if is_ministerial is not None and instance.is_ministerial != is_ministerial:
            instance.is_ministerial = is_ministerial
            update_fields.append('is_ministerial')
        if is_detailed is not None and instance.is_detailed != is_detailed:
            instance.is_detailed = is_detailed
            update_fields.append('is_detailed')
        if is_active is not None and instance.is_active != is_active:
            instance.is_active = is_active
            update_fields.append('is_active')
        if has_note and instance.note != note:
            instance.note = note
            update_fields.append('note')
        if order_val is not None and instance.subject_order != order_val:
            if order_val < 1 or order_val > 1000:
                raise ValueError(f"subject_order out of bounds (1..1000): {order_val}")
            _resolve_subject_order_conflict(order_val, instance=instance)
            instance.subject_order = order_val
            update_fields.append('subject_order')

        if update_fields:
            instance.save(update_fields=update_fields)

        return instance, False, matched_by
