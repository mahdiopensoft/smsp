from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers


def validate_unique_sync_field(instance, field_name: str, message: str):
    """Validate that a non-null field value is unique among active (is_deleted=False) model rows."""
    val = getattr(instance, field_name, None)
    if val is None or (isinstance(val, str) and not val.strip()):
        return
    qs = instance.__class__.objects.filter(**{field_name: val, 'is_deleted': False})
    if instance.pk:
        qs = qs.exclude(pk=instance.pk)
    if qs.exists():
        raise DjangoValidationError({field_name: message})


def validate_drf_unique_sync_field(model_cls, instance, attrs: dict, field_name: str, message: str):
    """Validate that a non-null field value in DRF attrs is unique among active (is_deleted=False) rows."""
    val = attrs.get(field_name) if field_name in attrs else getattr(instance, field_name, None)
    if val is None or (isinstance(val, str) and not val.strip()):
        return
    qs = model_cls.objects.filter(**{field_name: val, 'is_deleted': False})
    if instance and instance.pk:
        qs = qs.exclude(pk=instance.pk)
    if qs.exists():
        raise serializers.ValidationError({field_name: message})


def strip_sync_unique_validators(validators, excluded_fields=('control_id', 'ex_id', 'academic_number')):
    """Remove auto-generated DRF UniqueTogetherValidators on nullable/soft-delete sync fields."""
    excluded = set(excluded_fields)
    filtered = []
    for v in validators:
        fields = getattr(v, 'fields', None)
        if fields:
            field_list = list(fields) if isinstance(fields, (list, tuple, set)) else [fields]
            if any(f in excluded for f in field_list):
                continue
        if getattr(v, 'field_name', None) in excluded:
            continue
        constraint = getattr(v, 'constraint', None)
        if constraint and any(f in excluded for f in getattr(constraint, 'fields', [])):
            continue
        filtered.append(v)
    return filtered
