from django.db.models import F, Max
from django.utils.translation import gettext_lazy as _
from rest_framework import serializers

# Safe for both PostgreSQL smallint (max 32767) and integer columns with orders 1..1000.
SHIFT_OFFSET = 10000
TEMP_SLOT = 30000
DEFAULT_MAX_ORDER = 1000


def get_next_order(model, field_name, *, scope=None, max_limit=DEFAULT_MAX_ORDER):
    """Return the next free order (1..max_limit) among active (non-deleted) rows."""
    filters = {'is_deleted': False, **(scope or {})}
    qs = model._base_manager.filter(**filters)
    max_order = qs.aggregate(m=Max(field_name))['m'] or 0
    if max_order < max_limit:
        return max_order + 1
    used = set(qs.values_list(field_name, flat=True))
    for candidate in range(1, max_limit + 1):
        if candidate not in used:
            return candidate
    raise serializers.ValidationError({
        field_name: _(f"تم الوصول إلى الحد الأقصى للترتيب ({max_limit}).")
    })


def shift_for_insert(model, field_name, target_order, *, scope=None, max_limit=DEFAULT_MAX_ORDER):
    """If target_order is occupied, push all active rows >= target_order up by 1 safely.

    Returns the displaced occupant instance (if any), else None.
    """
    filters = {'is_deleted': False, **(scope or {})}
    base_qs = model._base_manager.select_for_update().filter(**filters)
    occupant = base_qs.filter(**{field_name: target_order}).order_by('id').first()
    if not occupant:
        return None
    max_order = base_qs.aggregate(m=Max(field_name))['m'] or 0
    if max_order >= max_limit:
        raise serializers.ValidationError({
            field_name: _(f"لا يمكن إزاحة الترتيب لأن الحد الأقصى ({max_limit}) مستخدم بالفعل.")
        })
    base_qs.filter(**{f"{field_name}__gte": target_order}).update(
        **{field_name: F(field_name) + SHIFT_OFFSET}
    )
    model._base_manager.filter(
        **filters,
        **{f"{field_name}__gte": SHIFT_OFFSET, f"{field_name}__lt": TEMP_SLOT},
    ).update(**{field_name: F(field_name) - (SHIFT_OFFSET - 1)})
    return occupant


def move_to_order(model, field_name, instance, target_order, *, scope=None, max_limit=DEFAULT_MAX_ORDER):
    """Atomically move an existing row to target_order, shifting intervening active rows.

    Returns the displaced occupant instance (if any), else None.
    """
    old_order = getattr(instance, field_name)
    if old_order == target_order:
        return None
    filters = {'is_deleted': False, **(scope or {})}
    base_qs = model._base_manager.select_for_update().filter(**filters).exclude(pk=instance.pk)
    occupant = base_qs.filter(**{field_name: target_order}).order_by('id').first()
    if not occupant:
        setattr(instance, field_name, target_order)
        instance.save(update_fields=[field_name])
        return None
    model._base_manager.filter(pk=instance.pk).update(**{field_name: TEMP_SLOT})
    if target_order < old_order:
        base_qs.filter(**{
            f"{field_name}__gte": target_order,
            f"{field_name}__lt": old_order,
        }).update(**{field_name: F(field_name) + SHIFT_OFFSET})
        shift_back = SHIFT_OFFSET - 1
    else:
        base_qs.filter(**{
            f"{field_name}__gt": old_order,
            f"{field_name}__lte": target_order,
        }).update(**{field_name: F(field_name) + SHIFT_OFFSET})
        shift_back = SHIFT_OFFSET + 1
    model._base_manager.filter(
        **filters,
        **{f"{field_name}__gte": SHIFT_OFFSET, f"{field_name}__lt": TEMP_SLOT},
    ).update(**{field_name: F(field_name) - shift_back})
    model._base_manager.filter(pk=instance.pk).update(**{field_name: target_order})
    setattr(instance, field_name, target_order)
    return occupant
