from django.db import transaction
from academic.models.schools.SchoolClassSubject import SchoolClassSubject
from academic.models.schools.SchoolClassTrack import SchoolClassTrack
from academic.models.schools.SchoolSubject import SchoolSubject
from academic.models.universities.UniversityGradingSystem import UniversityGradingSystem
from academic.utils.school_class_track_sync import resolve_school_class_track
from academic.utils.school_level_sync import _clean_optional_str, _parse_bool, _parse_optional_int
from academic.utils.school_subject_sync import resolve_school_subject


def _parse_class_subject_bundle_key(key_value):
    """Parse '<level_code>__<track_code>__<subject_code>' into (class_track_key, subject_code)."""
    clean_key = _clean_optional_str(key_value)
    if not clean_key:
        return None, None
    parts = [p.strip() for p in clean_key.split('__')]
    if len(parts) >= 3:
        ct_key = f"{parts[0]}__{parts[1]}" if (parts[0] or parts[1]) else None
        return ct_key, (parts[2] or None)
    return None, None


def _resolve_class_track_obj(
    class_track=None,
    class_track_control_id=None,
    class_track_key=None,
    level_control_id=None,
    level_code=None,
    level_name_ar=None,
    track_control_id=None,
    track_code=None,
    track_name_ar=None,
    include_inactive=True,
):
    if isinstance(class_track, SchoolClassTrack):
        return class_track
    ct_id = _parse_optional_int(class_track)
    if ct_id is not None:
        qs = SchoolClassTrack.objects.filter(id=ct_id, is_deleted=False)
        if not include_inactive:
            qs = qs.filter(is_active=True)
        found = qs.first()
        if found is not None:
            return found
    resolved, _ = resolve_school_class_track(
        control_id=class_track_control_id,
        level_control_id=level_control_id,
        level_code=level_code,
        level_name_ar=level_name_ar,
        track_control_id=track_control_id,
        track_code=track_code,
        track_name_ar=track_name_ar,
        key=class_track_key,
        include_inactive=include_inactive,
    )
    return resolved


def _resolve_school_subject_obj(
    school_subject=None,
    subject_control_id=None,
    subject_code=None,
    subject_name_ar=None,
    include_inactive=True,
):
    if isinstance(school_subject, SchoolSubject):
        return school_subject
    ss_id = _parse_optional_int(school_subject)
    if ss_id is not None:
        qs = SchoolSubject.objects.filter(id=ss_id, is_deleted=False)
        if not include_inactive:
            qs = qs.filter(is_active=True)
        found = qs.first()
        if found is not None:
            return found
    resolved, _ = resolve_school_subject(
        control_id=subject_control_id,
        subject_code=subject_code,
        name_ar=subject_name_ar,
        include_inactive=include_inactive,
    )
    return resolved


def resolve_school_class_subject(
    control_id=None,
    class_track=None,
    school_subject=None,
    class_track_control_id=None,
    class_track_key=None,
    level_control_id=None,
    level_code=None,
    level_name_ar=None,
    track_control_id=None,
    track_code=None,
    track_name_ar=None,
    subject_control_id=None,
    subject_code=None,
    subject_name_ar=None,
    key=None,
    include_inactive=True,
):
    """
    Resolve an existing active (non-deleted) SchoolClassSubject using strict priority:
    1) control_id
    2) (class_track, school_subject) resolved directly or via key/codes/names
    Returns (instance, matched_by) where matched_by in ('control_id', 'class_track_school_subject', None).
    """
    qs = SchoolClassSubject.objects.select_related(
        'class_track', 'class_track__level', 'class_track__track', 'school_subject', 'grading_system'
    ).filter(is_deleted=False)
    if not include_inactive:
        qs = qs.filter(is_active=True)

    cid = _parse_optional_int(control_id)
    if cid is not None:
        match = qs.filter(control_id=cid).first()
        if match is not None:
            return match, 'control_id'

    parsed_ct_key, parsed_subj_code = _parse_class_subject_bundle_key(key)
    ct_obj = _resolve_class_track_obj(
        class_track=class_track,
        class_track_control_id=class_track_control_id,
        class_track_key=class_track_key or parsed_ct_key,
        level_control_id=level_control_id,
        level_code=level_code,
        level_name_ar=level_name_ar,
        track_control_id=track_control_id,
        track_code=track_code,
        track_name_ar=track_name_ar,
        include_inactive=include_inactive,
    )
    ss_obj = _resolve_school_subject_obj(
        school_subject=school_subject,
        subject_control_id=subject_control_id,
        subject_code=subject_code or parsed_subj_code,
        subject_name_ar=subject_name_ar,
        include_inactive=include_inactive,
    )

    if ct_obj is not None and ss_obj is not None:
        match = qs.filter(class_track_id=ct_obj.id, school_subject_id=ss_obj.id).first()
        if match is not None:
            return match, 'class_track_school_subject'

    return None, None


def _resolve_matching_grading_system(grading_system=None, min_score=None, max_score=None):
    if isinstance(grading_system, UniversityGradingSystem):
        return grading_system
    gs_id = _parse_optional_int(grading_system)
    if gs_id is not None:
        return UniversityGradingSystem.objects.filter(id=gs_id, is_deleted=False).first()
    if min_score is not None and max_score is not None:
        return UniversityGradingSystem.objects.filter(
            is_deleted=False,
            is_active=True,
            success_grade=min_score,
            grade_total=max_score,
        ).first()
    return None


def upsert_school_class_subject(payload: dict):
    """
    Idempotent upsert for SchoolClassSubject from Control/Bundle payloads.
    Supports Control aliases (fk_class_track, fk_subject, active, fk_marks_system,
    is_core_subject, priority_weight, requires_double_entry) and nullable min/max scores.
    Returns (instance, created, matched_by).
    """
    if not isinstance(payload, dict):
        raise ValueError("payload must be a dictionary")

    control_id = _parse_optional_int(payload.get('control_id'))
    parsed_ct_key, parsed_subj_code = _parse_class_subject_bundle_key(payload.get('key'))

    raw_ct = payload.get('class_track') if payload.get('class_track') not in (None, '') else payload.get('fk_class_track')
    raw_ss = (
        payload.get('school_subject')
        if payload.get('school_subject') not in (None, '')
        else (payload.get('fk_subject') if payload.get('fk_subject') not in (None, '') else payload.get('school_subject_id'))
    )

    ct_obj = _resolve_class_track_obj(
        class_track=raw_ct,
        class_track_control_id=payload.get('class_track_control_id') or payload.get('fk_class_track_control_id'),
        class_track_key=payload.get('class_track_key') or parsed_ct_key,
        level_control_id=payload.get('level_control_id'),
        level_code=payload.get('level_code'),
        level_name_ar=payload.get('level_name_ar'),
        track_control_id=payload.get('track_control_id'),
        track_code=payload.get('track_code'),
        track_name_ar=payload.get('track_name_ar'),
        include_inactive=True,
    )
    ss_obj = _resolve_school_subject_obj(
        school_subject=raw_ss,
        subject_control_id=payload.get('subject_control_id') or payload.get('fk_subject_control_id'),
        subject_code=payload.get('subject_code') or parsed_subj_code,
        subject_name_ar=payload.get('subject_name_ar') or payload.get('fk_subject_name_ar'),
        include_inactive=True,
    )

    has_min = 'min_score' in payload
    min_score = _parse_optional_int(payload.get('min_score')) if has_min else None

    has_max = 'max_score' in payload
    max_score = _parse_optional_int(payload.get('max_score')) if has_max else None

    has_added = 'added_to_total' in payload
    added_to_total = _parse_bool(payload.get('added_to_total'), default=True) if has_added else None

    has_optional = 'optional' in payload
    optional = _parse_bool(payload.get('optional'), default=False) if has_optional else None

    has_core = 'is_core_subject' in payload
    is_core_subject = _parse_bool(payload.get('is_core_subject'), default=False) if has_core else None

    has_weight = 'priority_weight' in payload
    priority_weight = _parse_optional_int(payload.get('priority_weight')) if has_weight else None

    has_double = 'requires_double_entry' in payload
    requires_double_entry = (
        None if payload.get('requires_double_entry') in (None, '') else _parse_bool(payload.get('requires_double_entry'))
    ) if has_double else None

    raw_active = payload.get('is_active') if 'is_active' in payload else payload.get('active')
    has_active = 'is_active' in payload or 'active' in payload
    is_active = _parse_bool(raw_active, default=True) if has_active else None

    has_note = 'note' in payload
    note = _clean_optional_str(payload.get('note'), max_len=250) if has_note else None

    has_marks_ctrl = 'marks_system_control_id' in payload or 'fk_marks_system' in payload
    raw_marks_ctrl = payload.get('marks_system_control_id')
    if raw_marks_ctrl in (None, ''):
        raw_marks_ctrl = payload.get('fk_marks_system')
    marks_system_control_id = _parse_optional_int(raw_marks_ctrl) if has_marks_ctrl else None

    gs_obj = _resolve_matching_grading_system(
        grading_system=payload.get('grading_system') or payload.get('grading_system_id'),
        min_score=min_score,
        max_score=max_score,
    )

    instance, matched_by = resolve_school_class_subject(
        control_id=control_id,
        class_track=ct_obj,
        school_subject=ss_obj,
        include_inactive=True,
    )

    with transaction.atomic(savepoint=True):
        if instance is None:
            if ct_obj is None:
                raise ValueError("class_track/fk_class_track could not be resolved when creating SchoolClassSubject")
            if ss_obj is None:
                raise ValueError("school_subject/fk_subject could not be resolved when creating SchoolClassSubject")

            instance = SchoolClassSubject.objects.create(
                control_id=control_id,
                class_track=ct_obj,
                school_subject=ss_obj,
                min_score=min_score,
                max_score=max_score,
                added_to_total=bool(added_to_total) if added_to_total is not None else True,
                optional=bool(optional) if optional is not None else False,
                is_core_subject=bool(is_core_subject) if is_core_subject is not None else False,
                priority_weight=priority_weight if (priority_weight is not None and priority_weight >= 1) else 1,
                grading_system=gs_obj,
                marks_system_control_id=marks_system_control_id,
                requires_double_entry=requires_double_entry,
                is_active=bool(is_active) if is_active is not None else True,
                note=note,
            )
            return instance, True, None

        update_fields = []
        if control_id is not None and instance.control_id != control_id:
            instance.control_id = control_id
            update_fields.append('control_id')
        if ct_obj is not None and instance.class_track_id != ct_obj.id:
            instance.class_track = ct_obj
            update_fields.append('class_track')
        if ss_obj is not None and instance.school_subject_id != ss_obj.id:
            instance.school_subject = ss_obj
            update_fields.append('school_subject')
        if has_min and instance.min_score != min_score:
            instance.min_score = min_score
            update_fields.append('min_score')
        if has_max and instance.max_score != max_score:
            instance.max_score = max_score
            update_fields.append('max_score')
        if added_to_total is not None and instance.added_to_total != added_to_total:
            instance.added_to_total = added_to_total
            update_fields.append('added_to_total')
        if optional is not None and instance.optional != optional:
            instance.optional = optional
            update_fields.append('optional')
        if is_core_subject is not None and instance.is_core_subject != is_core_subject:
            instance.is_core_subject = is_core_subject
            update_fields.append('is_core_subject')
        if priority_weight is not None and priority_weight >= 1 and instance.priority_weight != priority_weight:
            instance.priority_weight = priority_weight
            update_fields.append('priority_weight')
        if has_double and instance.requires_double_entry != requires_double_entry:
            instance.requires_double_entry = requires_double_entry
            update_fields.append('requires_double_entry')
        if has_marks_ctrl and instance.marks_system_control_id != marks_system_control_id:
            instance.marks_system_control_id = marks_system_control_id
            update_fields.append('marks_system_control_id')
        if gs_obj is not None and instance.grading_system_id != gs_obj.id:
            instance.grading_system = gs_obj
            update_fields.append('grading_system')
        if is_active is not None and instance.is_active != is_active:
            instance.is_active = is_active
            update_fields.append('is_active')
        if has_note and instance.note != note:
            instance.note = note
            update_fields.append('note')

        if update_fields:
            instance.save(update_fields=update_fields)

        return instance, False, matched_by
