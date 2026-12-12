"""
Gate Sync Serializers for SMSP (Pure Receiver).

Follows the standard OpenSoftCoreV41.gate_sync pattern (`sync/factories/serializers.py`):
- `IsDeletedSerializer(SyncModelSerializer)` for standard sync metadata.
- Lightweight DRF `InboundSyncSerializer` classes used by `GenericModelFactory`
  (`RegisterModelType.inbound_serializer_class`) to map Control field names,
  normalize dates/types, and enforce max-length safety before ORM save.
"""
from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.utils import timezone
from rest_framework import serializers
from OpenSoftCoreV41.gate_sync.lib.serializers import SyncModelSerializer

from academic.choices.school_choices import (
    ClassPhaseChoice,
    ClassTypeChoice,
    StudentSubjectStatusChoice,
    normalize_stage_value,
)
from academic.models import SchoolLevel, SchoolTrack

PERIOD_LABELS = {
    1: ('الفترة الأولى', 'First Period'),
    2: ('الفترة الثانية', 'Second Period'),
    3: ('الفترة الثالثة', 'Third Period'),
    4: ('الفترة الرابعة', 'Fourth Period'),
    5: ('الفترة الخامسة', 'Fifth Period'),
    6: ('الفترة السادسة', 'Sixth Period'),
    7: ('الفترة السابعة', 'Seventh Period'),
    8: ('الفترة الثامنة', 'Eighth Period'),
}


def get_deterministic_uuid(composite_key: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, str(composite_key)))


def _clean_str(val, max_len=None, default=None):
    if val is None:
        return default
    s = str(val).strip()
    if not s:
        return default
    return s[:max_len] if max_len else s


def _parse_int(val, default=None):
    if val in (None, ''):
        return default
    try:
        return int(val)
    except (TypeError, ValueError):
        return default


def _parse_bool(val, default=False):
    if val is None or val == '':
        return default
    if isinstance(val, bool):
        return val
    if isinstance(val, (int, float)):
        return bool(val)
    return str(val).strip().lower() in ('1', 'true', 'yes', 'on')


def _parse_date(val):
    if val in (None, ''):
        return None
    if isinstance(val, datetime):
        return val.date()
    if isinstance(val, date):
        return val
    s = str(val).strip()[:10]
    for fmt in ('%Y-%m-%d', '%Y/%m/%d', '%d-%m-%Y', '%d/%m/%Y'):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None


def _parse_decimal(val, default=None):
    if val in (None, ''):
        return default
    try:
        return Decimal(str(val))
    except (InvalidOperation, TypeError, ValueError):
        return default


class IsDeletedSerializer(SyncModelSerializer):
    """Standard base SyncModelSerializer matching Gate Sync Core conventions."""
    source_system = serializers.SerializerMethodField()

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data['source_system'] = self.get_source_system(instance)
        data['is_deleted'] = instance.is_deleted if hasattr(instance, 'is_deleted') else False
        return data

    def get_source_system(self, instance):
        return getattr(settings, 'SYNC_SYSTEM_ID', 'smsp-001')


class BaseControlInboundSerializer(serializers.Serializer):
    """
    Lightweight pass-through inbound serializer for GenericModelFactory.
    Subclasses override `transform(raw)` to rename/normalize fields for the SMSP model.
    Automatically preserves the UUID `ex_id` and sync metadata on every record.
    """

    def to_internal_value(self, data):
        raw = dict(data) if isinstance(data, dict) else {}
        out = self.transform(raw)
        if 'ex_id' not in out and raw.get('ex_id'):
            out['ex_id'] = raw.get('ex_id')
        if 'is_deleted' in raw:
            out['is_deleted'] = _parse_bool(raw.get('is_deleted'), default=False)
        out['last_synced_at'] = timezone.now()
        if raw.get('source_system'):
            out['source_system'] = _clean_str(raw.get('source_system'), 50)
        return out

    def transform(self, raw: dict) -> dict:
        out = dict(raw)
        if 'control_id' not in out and out.get('id') is not None:
            out['control_id'] = _parse_int(out.get('id'))
        return out


# ── Geography & Organizations ──────────────────────────────────────────────

class CountryInboundSerializer(BaseControlInboundSerializer):
    def transform(self, raw: dict) -> dict:
        name_ar = _clean_str(raw.get('name_ar'), 100) or _clean_str(raw.get('name_en'), 100) or 'غير محدد'
        return {
            'ex_id': raw.get('ex_id'),
            'code': _clean_str(raw.get('code'), 10),
            'name_ar': name_ar,
            'name_en': _clean_str(raw.get('name_en'), 100),
            'nationality_name_ar': _clean_str(raw.get('nationality_name_ar'), 100) or name_ar,
            'nationality_name_en': _clean_str(raw.get('nationality_name_en'), 100),
        }


class GeoChildInboundSerializer(BaseControlInboundSerializer):
    """Shared inbound normalizer for Governorate, Directorate, and Region."""
    def transform(self, raw: dict) -> dict:
        return {
            'ex_id': raw.get('ex_id'),
            'code': _clean_str(raw.get('code'), 10),
            'name_ar': _clean_str(raw.get('name_ar'), 100) or _clean_str(raw.get('name_en'), 100) or 'غير محدد',
            'name_en': _clean_str(raw.get('name_en'), 100),
        }


class OrganizationInboundSerializer(BaseControlInboundSerializer):
    def transform(self, raw: dict) -> dict:
        name_ar = _clean_str(raw.get('name_ar'), 255) or _clean_str(raw.get('name_en'), 255) or 'مؤسسة'
        name_en = _clean_str(raw.get('name_en'), 255) or name_ar
        branch_no = _clean_str(raw.get('branch_no'), 10) or _clean_str(raw.get('id'), 10) or '0'
        out = {
            'ex_id': raw.get('ex_id'),
            'name_ar': name_ar,
            'name_en': name_en,
            'description': _clean_str(raw.get('description'), 1500),
            'company_level': _parse_int(raw.get('company_level'), default=50),
            'type_of_main_system': _clean_str(raw.get('type_of_main_system'), 400) or 'access-login-role-unified-educational-platform',
            'branch_no': branch_no,
            'student_type': _parse_int(raw.get('student_type')),
            'branch_type': _parse_int(raw.get('branch_type')),
        }
        if raw.get('parent_ex_id'):
            out['fk_parent_organization_ex_id'] = raw.get('parent_ex_id')
        return out


# ── Academic Structure ─────────────────────────────────────────────────────

class AcademicYearInboundSerializer(BaseControlInboundSerializer):
    def transform(self, raw: dict) -> dict:
        hijri = (_clean_str(raw.get('year') or raw.get('hijri_year'), 50) or '').replace('/', '-')
        greg = (_clean_str(raw.get('year_m') or raw.get('gregorian_year'), 50) or '').replace('/', '-')
        return {
            'control_id': _parse_int(raw.get('control_id') or raw.get('id')),
            'hijri_year': hijri or greg or str(raw.get('id') or ''),
            'gregorian_year': greg or hijri or str(raw.get('id') or ''),
            'is_current': _parse_bool(raw.get('current_year', raw.get('is_current')), default=False),
            'is_closed': _parse_bool(raw.get('is_closed'), default=False),
            'is_active': True,
        }


class SchoolLevelInboundSerializer(BaseControlInboundSerializer):
    def transform(self, raw: dict) -> dict:
        cid = _parse_int(raw.get('control_id') or raw.get('id'))
        ex_id = raw.get('ex_id')
        raw_stage = raw.get('phase') if raw.get('phase') is not None else raw.get('stage')
        stage = normalize_stage_value(raw_stage) or ClassPhaseChoice.PRIMARY
        level_type = _parse_int(raw.get('type', raw.get('level_type')), default=ClassTypeChoice.REGULAR)
        if level_type not in ClassTypeChoice.values:
            level_type = ClassTypeChoice.REGULAR

        code = _clean_str(raw.get('code'), 50)
        name_ar = _clean_str(raw.get('name_ar'), 255) or f"صف {cid}"
        name_en = _clean_str(raw.get('name_en'), 255)
        order = max(1, min(1000, _parse_int(raw.get('class_order', raw.get('order')), default=1)))

        base_qs = SchoolLevel.objects.filter(is_deleted=False)
        if ex_id:
            base_qs = base_qs.exclude(ex_id=ex_id)
        elif cid is not None:
            base_qs = base_qs.exclude(control_id=cid)

        # Avoid unique_active_school_level_order collision when Control has two classes with the same order
        if base_qs.filter(order=order).exists():
            used_orders = set(base_qs.values_list('order', flat=True))
            candidate = max(order + 1, 100)
            while candidate in used_orders and candidate <= 1000:
                candidate += 1
            if candidate > 1000:
                candidate = next((n for n in range(1, 1001) if n not in used_orders), order)
            order = candidate

        # Defensively disambiguate code / name_ar / name_en if Control has duplicate active values
        if code and base_qs.filter(code__iexact=code).exists():
            suffix = f"-{cid}"
            code = f"{code[:50 - len(suffix)]}{suffix}"
        if name_ar and base_qs.filter(name_ar__iexact=name_ar).exists():
            suffix = f" ({cid})"
            name_ar = f"{name_ar[:255 - len(suffix)]}{suffix}"
        if name_en and base_qs.filter(name_en__iexact=name_en).exists():
            suffix = f" ({cid})"
            name_en = f"{name_en[:255 - len(suffix)]}{suffix}"

        return {
            'control_id': cid,
            'code': code,
            'name_ar': name_ar,
            'name_en': name_en,
            'stage': stage,
            'level_type': level_type,
            'ministerial': _parse_bool(raw.get('ministerial'), default=False),
            'order': order,
            'note': _clean_str(raw.get('note'), 250),
            'is_active': True,
        }


class SchoolTrackInboundSerializer(BaseControlInboundSerializer):
    def transform(self, raw: dict) -> dict:
        cid = _parse_int(raw.get('control_id') or raw.get('id'))
        ex_id = raw.get('ex_id')
        code = _clean_str(raw.get('code'), 50) or f"TRK-{cid}"
        name_ar = _clean_str(raw.get('name_ar'), 100) or code
        name_en = _clean_str(raw.get('name_en'), 100)

        base_qs = SchoolTrack.objects.filter(is_deleted=False)
        if ex_id:
            base_qs = base_qs.exclude(ex_id=ex_id)
        elif cid is not None:
            base_qs = base_qs.exclude(control_id=cid)

        # Avoid unique_active_school_track_code / name_ar / name_en collisions on duplicate Control rows
        if base_qs.filter(code__iexact=code).exists():
            suffix = f"-{cid}"
            code = f"{code[:50 - len(suffix)]}{suffix}"
        if name_ar and base_qs.filter(name_ar__iexact=name_ar).exists():
            suffix = f" ({cid})"
            name_ar = f"{name_ar[:100 - len(suffix)]}{suffix}"
        if name_en and base_qs.filter(name_en__iexact=name_en).exists():
            suffix = f" ({code})"
            name_en = f"{name_en[:100 - len(suffix)]}{suffix}"

        return {
            'control_id': cid,
            'code': code,
            'name_ar': name_ar,
            'name_en': name_en,
            'is_active': _parse_bool(raw.get('is_active'), default=True),
            'note': _clean_str(raw.get('note'), 250),
        }


class SchoolClassTrackInboundSerializer(BaseControlInboundSerializer):
    def transform(self, raw: dict) -> dict:
        return {
            'control_id': _parse_int(raw.get('control_id') or raw.get('id')),
            'is_default': _parse_bool(raw.get('is_default'), default=False),
            'is_active': _parse_bool(raw.get('is_active'), default=True),
            'note': _clean_str(raw.get('note'), 250),
        }


class SchoolSubjectInboundSerializer(BaseControlInboundSerializer):
    def transform(self, raw: dict) -> dict:
        cid = _parse_int(raw.get('control_id') or raw.get('id'))
        return {
            'control_id': cid,
            'name_ar': _clean_str(raw.get('name_ar'), 150) or f"مادة {cid}",
            'name_en': _clean_str(raw.get('name_en'), 150),
            'subject_code': _clean_str(raw.get('subject_code'), 50),
            'subject_order': max(1, _parse_int(raw.get('subject_order'), default=cid or 1)),
            'is_ministerial': _parse_bool(raw.get('is_ministerial'), default=True),
            'is_detailed': _parse_bool(raw.get('is_detailed'), default=False),
            'note': _clean_str(raw.get('note'), 250),
            'is_active': True,
        }


class SchoolClassSubjectInboundSerializer(BaseControlInboundSerializer):
    def transform(self, raw: dict) -> dict:
        return {
            'control_id': _parse_int(raw.get('control_id') or raw.get('id')),
            'min_score': _parse_int(raw.get('min_score')),
            'max_score': _parse_int(raw.get('max_score')),
            'is_active': _parse_bool(raw.get('active', raw.get('is_active')), default=True),
            'added_to_total': _parse_bool(raw.get('added_to_total'), default=True),
            'optional': _parse_bool(raw.get('optional'), default=False),
            'is_core_subject': _parse_bool(raw.get('is_core_subject'), default=False),
            'priority_weight': _parse_int(raw.get('priority_weight'), default=0),
            'requires_double_entry': None if raw.get('requires_double_entry') is None else _parse_bool(raw.get('requires_double_entry')),
            'marks_system_control_id': _parse_int(raw.get('marks_system_control_id')),
        }


# ── Exam Periods, Centers, Committees, Distribution ────────────────────────

class SchoolExamPeriodInboundSerializer(BaseControlInboundSerializer):
    def transform(self, raw: dict) -> dict:
        cid = _parse_int(raw.get('control_id') or raw.get('id'))
        period_num = _parse_int(raw.get('period') or raw.get('code'), default=1)
        ar_default, en_default = PERIOD_LABELS.get(period_num, (f"الفترة {period_num}", f"Period {period_num}"))
        return {
            'control_id': cid,
            'code': str(period_num),
            'order': period_num,
            'name_ar': _clean_str(raw.get('name_ar'), 255) or ar_default,
            'name_en': _clean_str(raw.get('name_en'), 255) or en_default,
            'start_at': raw.get('start_at') or None,
            'end_at': raw.get('end_at') or None,
            'is_active': True,
        }


class ExamCenterInboundSerializer(BaseControlInboundSerializer):
    def transform(self, raw: dict) -> dict:
        cid = _parse_int(raw.get('control_id') or raw.get('id'))
        code = _clean_str(raw.get('code'), 50) or f"CTR-{cid}"
        name_ar = _clean_str(raw.get('name_ar') or raw.get('name'), 150) or code
        return {
            'control_id': cid,
            'code': code,
            'name_ar': name_ar,
            'manager_name': _clean_str(raw.get('manager_name'), 150),
            'students_capacity': _parse_int(raw.get('students_capacity')),
            'reserve_capacity': _parse_int(raw.get('reserve_capacity')),
            'committees_num': _parse_int(raw.get('committees_num')),
            'teacher_committee_capacity': _parse_int(raw.get('teacher_committee_capacity')),
            'is_active': _parse_bool(raw.get('is_active'), default=True),
            'is_backup': _parse_bool(raw.get('is_backup'), default=False),
            'use_reserve_capacity': _parse_bool(raw.get('use_reserve_capacity'), default=False),
        }


class ExamCommitteeInboundSerializer(BaseControlInboundSerializer):
    def transform(self, raw: dict) -> dict:
        cid = _parse_int(raw.get('control_id') or raw.get('id'))
        return {
            'control_id': cid,
            'name': _clean_str(raw.get('name'), 100) or f"لجنة {cid}",
            'num_students': _parse_int(raw.get('num_students'), default=0),
        }


class SchoolCenterDistributionInboundSerializer(BaseControlInboundSerializer):
    def transform(self, raw: dict) -> dict:
        return {
            'control_id': _parse_int(raw.get('control_id') or raw.get('id')),
            'students_count': _parse_int(raw.get('students_count'), default=0),
        }


# ── Students, Enrollments, Seats ───────────────────────────────────────────

class StudentInboundSerializer(BaseControlInboundSerializer):
    def transform(self, raw: dict) -> dict:
        cid = _parse_int(raw.get('control_id') or raw.get('id'))
        gender = _parse_int(raw.get('gender'), default=1)
        if gender not in (1, 2):
            gender = 1
        return {
            'control_id': cid,
            'ex_id': raw.get('ex_id'),
            'academic_number': _parse_int(raw.get('academic_number')),
            'student_id': _clean_str(raw.get('student_id'), 50),
            'name_ar': _clean_str(raw.get('name_ar'), 150) or f"طالب {cid}",
            'name_en': _clean_str(raw.get('name_en'), 150),
            'gender': gender,
            'birthdate': _parse_date(raw.get('birthdate')),
            'birth_place': _clean_str(raw.get('birth_place'), 100),
            'religion': _clean_str(raw.get('religion'), 50),
            'parent_name': _clean_str(raw.get('guardian_name') or raw.get('parent_name'), 150),
            'address': _clean_str(raw.get('address'), 255),
            'phone_number': _clean_str(raw.get('phone_number'), 20),
            'home_number': _clean_str(raw.get('home_number'), 20),
            'is_active': True,
        }


class StudentEnrollmentInboundSerializer(BaseControlInboundSerializer):
    def transform(self, raw: dict) -> dict:
        return {
            'control_id': _parse_int(raw.get('control_id') or raw.get('id')),
            'status': _parse_bool(raw.get('status'), default=True),
            'study_mode': _parse_int(raw.get('study_mode'), default=1),
            'eligibility_status': _parse_int(raw.get('eligibility_status'), default=1),
            'progress_status': _parse_int(raw.get('progress_status'), default=1),
            'withdrawal_date': _parse_date(raw.get('withdrawal_date')),
            'withdrawal_reason': _clean_str(raw.get('withdrawal_reason')),
        }


class StudentSeatAssignmentInboundSerializer(BaseControlInboundSerializer):
    def transform(self, raw: dict) -> dict:
        is_retake = _parse_bool(raw.get('is_retake'), default=False)
        src_model = _clean_str(raw.get('control_source_model'), 20) or ('retake_seat' if is_retake else 'seat')
        return {
            'control_id': _parse_int(raw.get('control_id') or raw.get('id')),
            'control_source_model': src_model,
            'is_retake': is_retake,
            'exam_round': _parse_int(raw.get('exam_round'), default=2 if is_retake else 1),
            'seat_number': _clean_str(raw.get('seat_number'), 20),
            'secret_number': _clean_str(raw.get('secret_number'), 30),
            'psn': _clean_str(raw.get('psn'), 30),
            'issue_date': _parse_date(raw.get('issue_date')),
            'previous_seat_number': _clean_str(raw.get('previous_seat_number'), 20),
            'is_approved': _parse_bool(raw.get('is_approved'), default=True),
            'is_withheld': _parse_bool(raw.get('is_withheld'), default=False),
            'withhold_reason': _clean_str(raw.get('withhold_reason'), 500),
        }


# ── Exam Schedules, Subjects, Infractions ──────────────────────────────────

class ExamScheduleInboundSerializer(BaseControlInboundSerializer):
    def transform(self, raw: dict) -> dict:
        cid = _parse_int(raw.get('control_id') or raw.get('id'))
        raw_date = raw.get('exam_date') or raw.get('date')
        parsed_date = _parse_date(raw_date)
        date_label = _clean_str(raw_date, 30)
        return {
            'control_id': cid,
            'name': _clean_str(raw.get('name'), 255) or f"جدول امتحان #{cid}",
            'date': parsed_date,
            'exam_date_label': date_label,
            'isActive': True,
        }


class StudentSubjectEnrollmentInboundSerializer(BaseControlInboundSerializer):
    def transform(self, raw: dict) -> dict:
        is_retake = _parse_bool(raw.get('is_retake'), default=False)
        src_model = _clean_str(raw.get('control_source_model'), 32) or (
            'retake_student_subject' if is_retake else 'student_subject'
        )
        return {
            'control_id': _parse_int(raw.get('control_id') or raw.get('id')),
            'control_source_model': src_model,
            'is_retake': is_retake,
            'status': StudentSubjectStatusChoice.normalize(raw.get('status')),
            'is_pass': None if raw.get('is_pass') is None else _parse_bool(raw.get('is_pass')),
        }


class StudentInfractionInboundSerializer(BaseControlInboundSerializer):
    def transform(self, raw: dict) -> dict:
        return {
            'control_id': _parse_int(raw.get('control_id') or raw.get('id')),
            'infraction_type': _parse_int(raw.get('infraction_type', raw.get('type')), default=1),
            'sanction_type': _parse_int(raw.get('sanction_type')),
            'status': _parse_int(raw.get('status'), default=1),
            'is_enforced': _parse_bool(raw.get('is_enforced'), default=False),
            'decision_number': _clean_str(raw.get('decision_number'), 100),
            'decision_date': _parse_date(raw.get('decision_date')),
            'deducted_marks': _parse_decimal(raw.get('deducted_marks')),
            'description': _clean_str(raw.get('description')),
        }
