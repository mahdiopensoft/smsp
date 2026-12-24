"""
Extended Gate Sync Inbound Serializers for SMSP (Grading Systems: 3 Control -> SMSP screens).

Split from `sync/factories/serializers.py` to keep every module compact and maintainable.
"""
from __future__ import annotations

from academic.choices.school_choices import GradeCategoryChoice
from sync.factories.serializers import (
    BaseControlInboundSerializer,
    _clean_str,
    _parse_bool,
    _parse_int,
)

_VALID_GRADE_CATEGORIES = {c[0] for c in GradeCategoryChoice.choices}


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
