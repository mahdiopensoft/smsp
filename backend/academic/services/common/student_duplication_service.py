"""Student identity integrity and same-organization duplication checks (Control parity)."""
from __future__ import annotations

from datetime import date, datetime
from typing import Any, Dict, List, Optional

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Q
from django.utils.dateparse import parse_date
from django.utils.translation import gettext_lazy as _

TRIPLE_DUPLICATE_MSG = _("يوجد طالب مسجل مسبقاً بنفس الاسم والمديرية وتاريخ الميلاد.")


def _normalize_date(val: Any) -> Optional[date]:
    if val in (None, '', 'null', 'undefined'):
        return None
    if isinstance(val, datetime):
        return val.date()
    if isinstance(val, date):
        return val
    return parse_date(str(val).strip()[:10])


def _extract_pk(val: Any) -> Optional[int]:
    if val in (None, '', 'null', 'undefined'):
        return None
    if hasattr(val, 'pk'):
        return val.pk
    try:
        return int(val)
    except (TypeError, ValueError):
        return None


def validate_student_triple_identity(
    model_cls,
    name_ar: Optional[str],
    directorate: Any,
    birthdate: Any,
    exclude_pk: Optional[int] = None,
) -> None:
    """Hard integrity check matching Control's `(name_ar, directorate, birthdate)` unique constraint."""
    clean_name = (name_ar or '').strip()
    dir_id = _extract_pk(directorate)
    bdate = _normalize_date(birthdate)
    if not clean_name or not dir_id or not bdate:
        return

    qs = model_cls._base_manager.filter(
        is_deleted=False,
        name_ar=clean_name,
        directorate_id=dir_id,
        birthdate=bdate,
    )
    if exclude_pk is not None:
        qs = qs.exclude(pk=exclude_pk)
    if qs.exists():
        raise DjangoValidationError({'name_ar': [str(TRIPLE_DUPLICATE_MSG)]})


def find_duplicate_students_in_organization(
    model_cls,
    organization: Any,
    name_ar: Optional[str],
    birth_place: Optional[str] = None,
    registration_date: Any = None,
    exclude_pk: Optional[int] = None,
) -> List[Dict[str, Any]]:
    """
    Soft duplication check matching Control's `check_student_duplication`:
    checks active students with the same `name_ar` in the same organization
    (narrowed by `birth_place` and/or `registration_date` when provided).
    """
    clean_name = (name_ar or '').strip()
    org_id = _extract_pk(organization)
    if not clean_name or not org_id:
        return []

    qs = model_cls.objects.filter(
        is_deleted=False,
        organization_id=org_id,
        name_ar__iexact=clean_name,
    )
    reg_year_id = _extract_pk(registration_date)
    if reg_year_id:
        qs = qs.filter(
            Q(registration_date_id=reg_year_id)
            | Q(enrollments__academic_year_id=reg_year_id, enrollments__is_deleted=False)
        )

    clean_birth_place = (birth_place or '').strip()
    if clean_birth_place:
        qs = qs.filter(birth_place__iexact=clean_birth_place)

    if exclude_pk is not None:
        qs = qs.exclude(pk=exclude_pk)

    rows = qs.distinct().order_by('-id')[:5]
    return [
        {
            'id': st.id,
            'name_ar': st.name_ar,
            'academic_number': st.academic_number,
            'birthdate': st.birthdate.isoformat() if st.birthdate else None,
            'birth_place': st.birth_place or '',
        }
        for st in rows
    ]


def build_duplicate_warning_payload(
    matches: List[Dict[str, Any]],
    birth_place: Optional[str] = None,
) -> Dict[str, Any]:
    """Structured HTTP 409 payload for Control-parity duplicate student confirmation."""
    has_place = bool((birth_place or '').strip())
    if has_place:
        msg = (
            "WARNING_DUPLICATE: يوجد طالب مسجل مسبقاً بنفس الاسم ومكان الميلاد في هذه المؤسسة. "
            "هل تريد الاستمرار وإضافته كطالب جديد؟"
        )
    else:
        msg = (
            "WARNING_DUPLICATE: يوجد طالب مسجل مسبقاً بنفس الاسم في هذه المؤسسة. "
            "هل تريد الاستمرار وإضافته كطالب جديد؟"
        )
    return {
        'success': False,
        'code': 'WARNING_DUPLICATE',
        'requires_confirmation': True,
        'message': msg,
        'existing_students': matches,
    }
