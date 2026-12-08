from datetime import time
from django.db import transaction
from django.db.models import Max
from academic.choices.school_choices import (
    EXAM_PERIOD_ENGLISH_LABELS,
    ExamPeriodChoice,
    normalize_exam_period_code,
)
from academic.models.common.AcademicYear import AcademicYear
from academic.models.schools.SchoolExamPeriod import SchoolExamPeriod
from academic.utils.school_level_sync import (
    _clean_optional_str,
    _parse_bool,
    _parse_optional_int,
    normalize_level_name,
)


def parse_optional_time(value):
    """Parse HH:MM[:SS] string or time object into datetime.time (or None)."""
    if value is None or value == '':
        return None
    if isinstance(value, time):
        return value
    text = str(value).strip()
    if not text:
        return None
    parts = text.split(':')
    try:
        hour = int(parts[0])
        minute = int(parts[1]) if len(parts) > 1 else 0
        second = int(float(parts[2])) if len(parts) > 2 else 0
        return time(hour=hour, minute=minute, second=second)
    except (ValueError, TypeError):
        return None


def resolve_academic_year(academic_year=None, year_control_id=None, gregorian_year=None, hijri_year=None):
    """Resolve AcademicYear by instance/id, control_id, gregorian_year, or hijri_year."""
    if isinstance(academic_year, AcademicYear):
        return academic_year
    qs = AcademicYear.objects.filter(is_deleted=False)
    yid = _parse_optional_int(academic_year)
    if yid is not None:
        match = qs.filter(id=yid).first()
        if match is not None:
            return match
    ycid = _parse_optional_int(year_control_id)
    if ycid is not None:
        match = qs.filter(control_id=ycid).first()
        if match is not None:
            return match
    clean_greg = _clean_optional_str(gregorian_year, max_len=50)
    if clean_greg:
        match = qs.filter(gregorian_year__iexact=clean_greg).first()
        if match is not None:
            return match
    clean_hijri = _clean_optional_str(hijri_year, max_len=50)
    if clean_hijri:
        match = qs.filter(hijri_year__iexact=clean_hijri).first()
        if match is not None:
            return match
    return None


def resolve_school_exam_period(
    control_id=None,
    academic_year=None,
    code=None,
    period=None,
    name_ar=None,
    include_inactive=True,
):
    """
    Resolve active SchoolExamPeriod using priority:
    1) control_id
    2) (academic_year, code) or global global code (academic_year=None)
    3) name_ar exact/normalized within academic_year or globally
    """
    qs = SchoolExamPeriod.objects.filter(is_deleted=False)
    if not include_inactive:
        qs = qs.filter(is_active=True)

    cid = _parse_optional_int(control_id)
    if cid is not None:
        match = qs.filter(control_id=cid).first()
        if match is not None:
            return match, 'control_id'

    year_obj = resolve_academic_year(academic_year=academic_year)
    scoped_qs = (
        qs.filter(academic_year_id=year_obj.id)
        if year_obj is not None
        else qs.filter(academic_year__isnull=True)
    )

    norm_code = normalize_exam_period_code(code if code not in (None, '') else period)
    if norm_code:
        match = scoped_qs.filter(code__iexact=norm_code).first()
        if match is not None:
            return match, 'code'

    clean_name = _clean_optional_str(name_ar, max_len=255)
    if clean_name:
        match = scoped_qs.filter(name_ar__iexact=clean_name).first()
        if match is not None:
            return match, 'name_ar'

        norm_target = normalize_level_name(clean_name)
        if norm_target:
            for cand in scoped_qs.only('id', 'name_ar'):
                if normalize_level_name(cand.name_ar) == norm_target:
                    return cand, 'name_ar'

    return None, None


def upsert_school_exam_period(payload: dict):
    """
    Idempotent upsert for SchoolExamPeriod from Control MinisterialExamsPeriod payloads.
    Returns (instance, created, matched_by).
    """
    if not isinstance(payload, dict):
        raise ValueError("payload must be a dictionary")

    control_id = _parse_optional_int(payload.get('control_id'))
    year_obj = resolve_academic_year(
        academic_year=payload.get('academic_year') if payload.get('academic_year') is not None else payload.get('fk_year'),
        year_control_id=payload.get('year_control_id') or payload.get('fk_year_control_id'),
        gregorian_year=payload.get('gregorian_year') or payload.get('year_name'),
        hijri_year=payload.get('hijri_year'),
    )
    raw_period = payload.get('period') if payload.get('period') not in (None, '') else payload.get('code')
    norm_code = normalize_exam_period_code(raw_period)
    name_ar = _clean_optional_str(payload.get('name_ar') or payload.get('name'), max_len=255)
    name_en = _clean_optional_str(payload.get('name_en'), max_len=255)

    # Auto-derive standard Arabic/English names from Control PeriodChoice when missing
    period_num = int(norm_code) if (norm_code and norm_code.isdigit()) else None
    if not name_ar and period_num in ExamPeriodChoice.values:
        name_ar = str(ExamPeriodChoice(period_num).label)
    if not name_en and period_num in EXAM_PERIOD_ENGLISH_LABELS:
        name_en = EXAM_PERIOD_ENGLISH_LABELS[period_num]

    instance, matched_by = resolve_school_exam_period(
        control_id=control_id,
        academic_year=year_obj,
        code=norm_code,
        name_ar=name_ar,
        include_inactive=True,
    )

    start_at = parse_optional_time(payload.get('start_at'))
    end_at = parse_optional_time(payload.get('end_at'))
    raw_order = _parse_optional_int(payload.get('order'))
    if raw_order is None and period_num is not None:
        raw_order = period_num
    is_active = _parse_bool(payload.get('is_active') if 'is_active' in payload else payload.get('active'), default=True)

    with transaction.atomic():
        if instance is None:
            if raw_order is None:
                max_order = SchoolExamPeriod.objects.filter(is_deleted=False).aggregate(m=Max('order'))['m'] or 0
                raw_order = max_order + 1
            instance = SchoolExamPeriod(
                academic_year=year_obj,
                code=norm_code or str(raw_order),
                name_ar=name_ar or f"الفترة {raw_order}",
                name_en=name_en,
                start_at=start_at,
                end_at=end_at,
                order=raw_order,
                is_active=is_active,
                control_id=control_id,
            )
            instance.full_clean()
            instance.save()
            return instance, True, matched_by

        changed = False
        if control_id is not None and instance.control_id != control_id:
            instance.control_id = control_id
            changed = True
        if year_obj is not None and instance.academic_year_id != year_obj.id:
            instance.academic_year = year_obj
            changed = True
        if norm_code and instance.code != norm_code:
            instance.code = norm_code
            changed = True
        if name_ar and instance.name_ar != name_ar:
            instance.name_ar = name_ar
            changed = True
        if name_en and instance.name_en != name_en:
            instance.name_en = name_en
            changed = True
        if start_at is not None and instance.start_at != start_at:
            instance.start_at = start_at
            changed = True
        if end_at is not None and instance.end_at != end_at:
            instance.end_at = end_at
            changed = True
        if raw_order is not None and instance.order != raw_order:
            instance.order = raw_order
            changed = True
        if ('is_active' in payload or 'active' in payload) and instance.is_active != is_active:
            instance.is_active = is_active
            changed = True

        if changed:
            instance.full_clean()
            instance.save()
        return instance, False, matched_by
