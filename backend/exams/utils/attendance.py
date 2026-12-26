"""Shared attendance status resolution and filtering helpers."""

from django.db.models import Q

ATTENDANCE_FILTER_CHOICES = (
    ('present', 'حاضر'),
    ('scanned', 'حاضر (تم مسح الورقة)'),
    ('pending', 'مُسكَّن (بانتظار الاختبار/الرصد)'),
    ('not_printed', 'مُسكَّن (لم تُطبع ورقته)'),
    ('absent', 'غائب'),
)


def resolve_attendance_meta(is_present, *, is_printed=False, has_submission=False):
    """Return (code, arabic_label, vuetify_color) for a StudentExamRegistration."""
    if is_present is True:
        return 'present', 'حاضر', 'success'
    if is_present is False:
        return 'absent', 'غائب', 'error'
    if has_submission:
        return 'scanned', 'حاضر (تم مسح الورقة)', 'success'
    if is_printed:
        return 'pending', 'مُسكَّن (بانتظار الاختبار/الرصد)', 'info'
    return 'not_printed', 'مُسكَّن (لم تُطبع ورقته)', 'secondary'


def parse_attendance_param(raw_value):
    """Normalize attendance query param to one of: true, false, pending, not_printed, scanned, or None."""
    if raw_value is None:
        return None
    val = str(raw_value).strip().lower()
    if not val or val == 'all':
        return None
    if val in ('true', '1', 'yes', 'present'):
        return 'present'
    if val in ('false', '0', 'no', 'absent'):
        return 'absent'
    if val in ('pending', 'waiting', 'printed_pending'):
        return 'pending'
    if val in ('not_printed', 'unprinted', 'seated'):
        return 'not_printed'
    if val == 'scanned':
        return 'scanned'
    if val in ('null', 'none', 'unrecorded'):
        return 'unrecorded'
    return None


def apply_attendance_filter(qs, raw_value, *, scanned_reg_ids=None):
    """Apply multi-state attendance filter on a StudentExamRegistration queryset."""
    status = parse_attendance_param(raw_value)
    if status is None:
        return qs
    if status == 'present':
        return qs.filter(isPresent=True)
    if status == 'absent':
        return qs.filter(isPresent=False)
    if status == 'unrecorded':
        return qs.filter(isPresent__isnull=True)
    if status == 'scanned':
        if scanned_reg_ids is None:
            return qs.filter(isPresent__isnull=True)
        return qs.filter(isPresent__isnull=True, id__in=scanned_reg_ids)
    if status == 'pending':
        q = Q(isPresent__isnull=True, is_printed=True)
        if scanned_reg_ids:
            q &= ~Q(id__in=scanned_reg_ids)
        return qs.filter(q)
    if status == 'not_printed':
        q = Q(isPresent__isnull=True, is_printed=False)
        if scanned_reg_ids:
            q &= ~Q(id__in=scanned_reg_ids)
        return qs.filter(q)
    return qs
