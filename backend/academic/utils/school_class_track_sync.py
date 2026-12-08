from django.db import transaction
from academic.models.schools.SchoolClassTrack import SchoolClassTrack
from academic.models.schools.SchoolLevel import SchoolLevel
from academic.models.schools.SchoolTrack import SchoolTrack
from academic.utils.school_level_sync import (
    _clean_optional_str,
    _parse_bool,
    _parse_optional_int,
    normalize_level_name,
    resolve_school_level,
)


def resolve_school_track(control_id=None, code=None, name_ar=None, include_inactive=True):
    """
    Resolve an existing active (non-deleted) SchoolTrack using priority:
    1) control_id
    2) code (case-insensitive)
    3) name_ar (case-insensitive, then normalized fallback)
    Returns (instance, matched_by) where matched_by in ('control_id', 'code', 'name_ar', None).
    """
    qs = SchoolTrack.objects.filter(is_deleted=False)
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


def _parse_bundle_key(key_value):
    clean_key = _clean_optional_str(key_value)
    if not clean_key or '__' not in clean_key:
        return None, None
    parts = [p.strip() for p in clean_key.split('__', 1)]
    return (parts[0] or None), (parts[1] or None)


def _resolve_level_obj(
    level=None,
    level_control_id=None,
    level_code=None,
    level_name_ar=None,
    include_inactive=True,
):
    if isinstance(level, SchoolLevel):
        return level
    level_id = _parse_optional_int(level)
    if level_id is not None:
        qs = SchoolLevel.objects.filter(id=level_id, is_deleted=False)
        if not include_inactive:
            qs = qs.filter(is_active=True)
        found = qs.first()
        if found is not None:
            return found
    resolved, _ = resolve_school_level(
        control_id=level_control_id,
        code=level_code,
        name_ar=level_name_ar,
        include_inactive=include_inactive,
    )
    return resolved


def _resolve_track_obj(
    track=None,
    track_control_id=None,
    track_code=None,
    track_name_ar=None,
    include_inactive=True,
):
    if isinstance(track, SchoolTrack):
        return track
    track_id = _parse_optional_int(track)
    if track_id is not None:
        qs = SchoolTrack.objects.filter(id=track_id, is_deleted=False)
        if not include_inactive:
            qs = qs.filter(is_active=True)
        found = qs.first()
        if found is not None:
            return found
    resolved, _ = resolve_school_track(
        control_id=track_control_id,
        code=track_code,
        name_ar=track_name_ar,
        include_inactive=include_inactive,
    )
    return resolved


def resolve_school_class_track(
    control_id=None,
    level=None,
    track=None,
    level_control_id=None,
    level_code=None,
    level_name_ar=None,
    track_control_id=None,
    track_code=None,
    track_name_ar=None,
    key=None,
    include_inactive=True,
):
    """
    Resolve an existing active (non-deleted) SchoolClassTrack using strict priority:
    1) control_id
    2) (level, track) resolved directly or via control_id/code/name_ar/key
    Returns (instance, matched_by) where matched_by in ('control_id', 'level_track', None).
    """
    qs = SchoolClassTrack.objects.select_related('level', 'track').filter(is_deleted=False)
    if not include_inactive:
        qs = qs.filter(is_active=True)

    cid = _parse_optional_int(control_id)
    if cid is not None:
        match = qs.filter(control_id=cid).first()
        if match is not None:
            return match, 'control_id'

    key_level_code, key_track_code = _parse_bundle_key(key)
    level_obj = _resolve_level_obj(
        level=level,
        level_control_id=level_control_id,
        level_code=level_code or key_level_code,
        level_name_ar=level_name_ar,
        include_inactive=include_inactive,
    )
    track_obj = _resolve_track_obj(
        track=track,
        track_control_id=track_control_id,
        track_code=track_code or key_track_code,
        track_name_ar=track_name_ar,
        include_inactive=include_inactive,
    )

    if level_obj is not None and track_obj is not None:
        match = qs.filter(level_id=level_obj.id, track_id=track_obj.id).first()
        if match is not None:
            return match, 'level_track'

    return None, None


def _clear_other_default_for_level(level_id: int, exclude_pk=None):
    """Demote any other active default class track on the same level so unique default constraint holds."""
    qs = SchoolClassTrack.objects.filter(
        level_id=level_id,
        is_default=True,
        is_deleted=False,
    )
    if exclude_pk is not None:
        qs = qs.exclude(pk=exclude_pk)
    qs.update(is_default=False)


def upsert_school_class_track(payload: dict):
    """
    Idempotent upsert for SchoolClassTrack from Control/Bundle payloads.
    Accepts Control aliases (fk_class, fk_track, key, level_code, track_code) as well as SMSP names.
    Handles single-default-per-level constraint safely by shifting previous default when incoming is_default=True.
    Returns (instance, created, matched_by).
    """
    if not isinstance(payload, dict):
        raise ValueError("payload must be a dictionary")

    control_id = _parse_optional_int(payload.get('control_id'))
    key_level_code, key_track_code = _parse_bundle_key(payload.get('key'))

    raw_level = payload.get('level') if payload.get('level') not in (None, '') else payload.get('fk_class')
    raw_track = payload.get('track') if payload.get('track') not in (None, '') else payload.get('fk_track')

    level_obj = _resolve_level_obj(
        level=raw_level,
        level_control_id=payload.get('level_control_id') or payload.get('fk_class_control_id'),
        level_code=payload.get('level_code') or key_level_code,
        level_name_ar=payload.get('level_name_ar') or payload.get('fk_class_name_ar'),
        include_inactive=True,
    )
    track_obj = _resolve_track_obj(
        track=raw_track,
        track_control_id=payload.get('track_control_id') or payload.get('fk_track_control_id'),
        track_code=payload.get('track_code') or key_track_code,
        track_name_ar=payload.get('track_name_ar') or payload.get('fk_track_name_ar'),
        include_inactive=True,
    )

    has_is_default = 'is_default' in payload
    is_default = _parse_bool(payload.get('is_default'), default=False) if has_is_default else None

    has_is_active = 'is_active' in payload
    is_active = _parse_bool(payload.get('is_active'), default=True) if has_is_active else None

    has_note = 'note' in payload
    note = _clean_optional_str(payload.get('note'), max_len=250) if has_note else None

    instance, matched_by = resolve_school_class_track(
        control_id=control_id,
        level=level_obj,
        track=track_obj,
        include_inactive=True,
    )

    with transaction.atomic(savepoint=True):
        if instance is None:
            if level_obj is None:
                raise ValueError("level/fk_class could not be resolved when creating SchoolClassTrack")
            if track_obj is None:
                raise ValueError("track/fk_track could not be resolved when creating SchoolClassTrack")

            target_default = bool(is_default) if is_default is not None else False
            if target_default:
                _clear_other_default_for_level(level_obj.id, exclude_pk=None)

            instance = SchoolClassTrack.objects.create(
                control_id=control_id,
                level=level_obj,
                track=track_obj,
                is_default=target_default,
                is_active=bool(is_active) if is_active is not None else True,
                note=note,
            )
            return instance, True, None

        update_fields = []
        target_level_id = level_obj.id if level_obj is not None else instance.level_id

        if control_id is not None and instance.control_id != control_id:
            instance.control_id = control_id
            update_fields.append('control_id')
        if level_obj is not None and instance.level_id != level_obj.id:
            instance.level = level_obj
            update_fields.append('level')
        if track_obj is not None and instance.track_id != track_obj.id:
            instance.track = track_obj
            update_fields.append('track')
        if is_active is not None and instance.is_active != is_active:
            instance.is_active = is_active
            update_fields.append('is_active')
        if has_note and instance.note != note:
            instance.note = note
            update_fields.append('note')

        target_default = is_default if is_default is not None else instance.is_default
        if target_default:
            _clear_other_default_for_level(target_level_id, exclude_pk=instance.pk)
        if is_default is not None and instance.is_default != is_default:
            instance.is_default = is_default
            update_fields.append('is_default')

        if update_fields:
            instance.save(update_fields=update_fields)

        return instance, False, matched_by
