"""
Extended Gate Sync Inbound Serializers for SMSP (13 additional Control -> SMSP screens).

Split from `sync/factories/serializers.py` to keep every module compact and maintainable.
"""
from __future__ import annotations

import uuid
from datetime import datetime

from django.utils import timezone
from django.utils.dateparse import parse_datetime

from academic.choices.school_choices import ApprovalStatusChoice, GradeCategoryChoice
from academic.models import StudentClassification
from sync.factories.serializers import (
    BaseControlInboundSerializer,
    _clean_str,
    _parse_bool,
    _parse_date,
    _parse_decimal,
    _parse_int,
)

_VALID_APPROVAL_STATUSES = {c[0] for c in ApprovalStatusChoice.choices}
_VALID_GRADE_CATEGORIES = {c[0] for c in GradeCategoryChoice.choices}


def _parse_datetime(val):
    if val in (None, ''):
        return None
    if isinstance(val, datetime):
        return timezone.make_aware(val) if timezone.is_naive(val) else val
    s = str(val).strip()
    dt = parse_datetime(s)
    if dt is None:
        for fmt in ('%Y-%m-%d %H:%M:%S', '%Y-%m-%dT%H:%M:%S', '%Y-%m-%d'):
            try:
                dt = datetime.strptime(s[:19], fmt)
                break
            except ValueError:
                continue
    if dt is not None and timezone.is_naive(dt):
        dt = timezone.make_aware(dt)
    return dt


def resolve_classification_ids(raw_ex_ids) -> list[int]:
    """Resolve Control `classification_ex_ids` UUID list into local StudentClassification PKs."""
    if not isinstance(raw_ex_ids, (list, tuple)):
        return []
    valid_uuids = []
    for item in raw_ex_ids:
        if not item:
            continue
        try:
            valid_uuids.append(uuid.UUID(str(item)))
        except (ValueError, TypeError):
            continue
    if not valid_uuids:
        return []
    return list(
        StudentClassification.objects.filter(
            ex_id__in=valid_uuids,
            is_deleted=False,
        ).values_list('id', flat=True)
    )


class ReligionInboundSerializer(BaseControlInboundSerializer):
    def transform(self, raw: dict) -> dict:
        cid = _parse_int(raw.get('control_id') or raw.get('id'))
        return {
            'control_id': cid,
            'name_ar': _clean_str(raw.get('name_ar'), 100) or f"ديانة {cid}",
            'name_en': _clean_str(raw.get('name_en'), 100),
            'code': _clean_str(raw.get('code'), 50),
            'is_active': _parse_bool(raw.get('is_active'), default=True),
        }


class EstimateInboundSerializer(BaseControlInboundSerializer):
    def transform(self, raw: dict) -> dict:
        cid = _parse_int(raw.get('control_id') or raw.get('id'))
        return {
            'control_id': cid,
            'name_ar': _clean_str(raw.get('name_ar'), 100) or f"تقدير {cid}",
            'name_en': _clean_str(raw.get('name_en'), 100),
            'degree_min': _parse_int(raw.get('degree_min'), default=0),
            'degree_max': _parse_int(raw.get('degree_max'), default=100),
            'note': _clean_str(raw.get('note'), 250),
            'is_active': _parse_bool(raw.get('is_active'), default=True),
        }


class StudentClassificationInboundSerializer(BaseControlInboundSerializer):
    def transform(self, raw: dict) -> dict:
        cid = _parse_int(raw.get('control_id') or raw.get('id'))
        return {
            'control_id': cid,
            'name': _clean_str(raw.get('name'), 150) or f"تصنيف {cid}",
            'description': _clean_str(raw.get('description')),
            'color': _clean_str(raw.get('color'), 20) or '#1976D2',
            'is_active': _parse_bool(raw.get('is_active'), default=True),
        }


class SchoolSectionInboundSerializer(BaseControlInboundSerializer):
    def transform(self, raw: dict) -> dict:
        cid = _parse_int(raw.get('control_id') or raw.get('id'))
        return {
            'control_id': cid,
            'name_ar': _clean_str(raw.get('name_ar'), 100) or f"شعبة {cid}",
            'name_en': _clean_str(raw.get('name_en'), 100),
            'code': _clean_str(raw.get('code'), 50),
            'is_active': _parse_bool(raw.get('is_active'), default=True),
        }


class SchoolTypeOfGradeInboundSerializer(BaseControlInboundSerializer):
    def transform(self, raw: dict) -> dict:
        cid = _parse_int(raw.get('control_id') or raw.get('id'))
        category = _parse_int(raw.get('category'), default=GradeCategoryChoice.FINAL_EXAM)
        if category not in _VALID_GRADE_CATEGORIES:
            category = GradeCategoryChoice.FINAL_EXAM
        return {
            'control_id': cid,
            'name_ar': _clean_str(raw.get('name_ar'), 100) or f"بند درجة {cid}",
            'name_en': _clean_str(raw.get('name_en'), 100),
            'code': _clean_str(raw.get('code'), 20),
            'order': _clean_str(raw.get('order'), 10),
            'description': _clean_str(raw.get('description'), 250),
            'category': category,
            'is_active': _parse_bool(raw.get('is_active'), default=True),
        }


class SchoolMarksSystemInboundSerializer(BaseControlInboundSerializer):
    def transform(self, raw: dict) -> dict:
        cid = _parse_int(raw.get('control_id') or raw.get('id'))
        max_grade = max(1, _parse_int(raw.get('max_grade'), default=100))
        min_grade = max(0, _parse_int(raw.get('min_grade'), default=49))
        if min_grade >= max_grade:
            min_grade = max(0, max_grade - 1)
        num_number = max(1, min(20, _parse_int(raw.get('num_number'), default=1)))
        return {
            'control_id': cid,
            'name': _clean_str(raw.get('name'), 250) or f"نظام درجات {cid}",
            'num_number': num_number,
            'max_grade': max_grade,
            'min_grade': min_grade,
            'requires_double_entry': _parse_bool(raw.get('requires_double_entry'), default=True),
            'is_active': _parse_bool(raw.get('is_active'), default=True),
        }


class SchoolMarksDistributionPlanInboundSerializer(BaseControlInboundSerializer):
    def transform(self, raw: dict) -> dict:
        cid = _parse_int(raw.get('control_id') or raw.get('id'))
        grade = max(1, _parse_int(raw.get('grade'), default=20))
        fail_grade = max(0, _parse_int(raw.get('fail_grade'), default=0))
        if fail_grade > grade:
            fail_grade = grade
        return {
            'control_id': cid,
            'grade': grade,
            'fail_grade': fail_grade,
            'code': _clean_str(raw.get('code'), 20),
            'order': _clean_str(raw.get('order'), 10),
        }


class SpecialCaseTypeInboundSerializer(BaseControlInboundSerializer):
    def transform(self, raw: dict) -> dict:
        cid = _parse_int(raw.get('control_id') or raw.get('id'))
        return {
            'control_id': cid,
            'name': _clean_str(raw.get('name'), 150) or f"حالة خاصة {cid}",
            'order': max(0, _parse_int(raw.get('order'), default=0)),
            'is_active': _parse_bool(raw.get('is_active'), default=True),
        }


class SchoolDistributionInboundSerializer(BaseControlInboundSerializer):
    def transform(self, raw: dict) -> dict:
        return {
            'control_id': _parse_int(raw.get('control_id') or raw.get('id')),
            'students_count': max(0, _parse_int(raw.get('students_count'), default=0)),
        }


class SchoolExamAttendanceInboundSerializer(BaseControlInboundSerializer):
    def transform(self, raw: dict) -> dict:
        return {
            'control_id': _parse_int(raw.get('control_id') or raw.get('id')),
            'is_attendance': _parse_bool(raw.get('is_attendance'), default=False),
            'notes': _clean_str(raw.get('notes'), 255),
        }


class StudentSpecialCaseRecordInboundSerializer(BaseControlInboundSerializer):
    def transform(self, raw: dict) -> dict:
        return {
            'control_id': _parse_int(raw.get('control_id') or raw.get('id')),
            'case_date': _parse_date(raw.get('case_date')),
            'approved_by': _clean_str(raw.get('approved_by'), 150),
            'notes': _clean_str(raw.get('notes')),
        }


class SchoolExamInfractionInboundSerializer(BaseControlInboundSerializer):
    def transform(self, raw: dict) -> dict:
        inf_type = _parse_int(raw.get('type'), default=1)
        if inf_type not in range(1, 11):
            inf_type = 6
        inf_status = _parse_int(raw.get('status'), default=1)
        if inf_status not in (1, 2, 3):
            inf_status = 1
        sanction = _parse_int(raw.get('sanction_type'))
        if sanction not in range(1, 7):
            sanction = None
        return {
            'control_id': _parse_int(raw.get('control_id') or raw.get('id')),
            'type': inf_type,
            'description': _clean_str(raw.get('description')),
            'status': inf_status,
            'decision_number': _clean_str(raw.get('decision_number'), 100),
            'decision_date': _parse_date(raw.get('decision_date')),
            'sanction_type': sanction,
            'deducted_marks': _parse_decimal(raw.get('deducted_marks')),
            'is_enforced': _parse_bool(raw.get('is_enforced'), default=False),
            'enforced_at': _parse_datetime(raw.get('enforced_at')),
        }


class SchoolResultApprovalInboundSerializer(BaseControlInboundSerializer):
    @staticmethod
    def _norm_status(val) -> str:
        s = _clean_str(val, 20, default=ApprovalStatusChoice.PENDING).upper()
        return s if s in _VALID_APPROVAL_STATUSES else ApprovalStatusChoice.PENDING

    def transform(self, raw: dict) -> dict:
        return {
            'control_id': _parse_int(raw.get('control_id') or raw.get('id')),
            'school_status': self._norm_status(raw.get('school_status')),
            'directorate_status': self._norm_status(raw.get('directorate_status')),
            'governorate_status': self._norm_status(raw.get('governorate_status')),
            'ministry_status': self._norm_status(raw.get('ministry_status')),
            'rejection_reason': _clean_str(raw.get('rejection_reason')),
            'is_final_approved': _parse_bool(raw.get('is_final_approved'), default=False),
        }
