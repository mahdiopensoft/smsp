"""
Pure Inbound (Receiver) Gate Sync Factories for SMSP (Question Bank).

Following the official OpenSoftCoreV41.gate_sync architecture:
- Control (Sender) initiates Push (`POST /<prefix>/sync/import/` with HMAC-SHA256).
- SMSP (Receiver, `IS_SYNC_RECIVER = True`, `can_pull = False`) receives pushed
  batches and merges every record idempotently via `academic/utils/*_sync.py`.
- SMSP NEVER pulls data from Control.
"""
from __future__ import annotations

import logging
from typing import Any, Callable, Dict, Optional, Tuple

from django.utils import timezone
from OpenSoftCoreV41.gate_sync.lib.factory_types import GenericModelFactory

from academic.utils.control_records_sync import (
    upsert_exam_schedule,
    upsert_school_exam_attendance,
    upsert_school_result_approval,
    upsert_special_case_type,
    upsert_student_infraction,
    upsert_student_special_case,
    upsert_student_subject_enrollment,
)
from academic.utils.core_control_sync import (
    upsert_academic_year,
    upsert_country,
    upsert_directorate,
    upsert_exam_center,
    upsert_exam_committee,
    upsert_governorate,
    upsert_organization,
    upsert_region,
    upsert_school_center_distribution,
    upsert_school_section,
    upsert_school_track,
    upsert_student,
    upsert_student_enrollment,
    upsert_student_seat_assignment,
)
from academic.utils.exam_period_sync import upsert_school_exam_period
from academic.utils.school_class_subject_sync import upsert_school_class_subject
from academic.utils.school_class_track_sync import upsert_school_class_track
from academic.utils.school_level_sync import upsert_school_level
from academic.utils.school_subject_sync import upsert_school_subject
from academic.utils.student_metadata_sync import (
    upsert_guardian,
    upsert_religion,
    upsert_student_classification,
)

logger = logging.getLogger(__name__)


def _mark_sync_metadata(instance, system_id: Optional[str], is_deleted: Optional[bool] = None):
    """Stamp source_system, last_synced_at, and optional soft-delete state."""
    update_fields = []
    if hasattr(instance, 'source_system'):
        src = system_id or 'control'
        if instance.source_system != src:
            instance.source_system = src
            update_fields.append('source_system')
    if hasattr(instance, 'last_synced_at'):
        instance.last_synced_at = timezone.now()
        update_fields.append('last_synced_at')
    if is_deleted is True and hasattr(instance, 'is_deleted') and not instance.is_deleted:
        instance.is_deleted = True
        update_fields.append('is_deleted')
    if update_fields and getattr(instance, 'pk', None):
        instance.__class__.objects.filter(pk=instance.pk).update(
            **{f: getattr(instance, f) for f in update_fields}
        )


class BaseControlInboundFactory(GenericModelFactory):
    """
    Pure receiver factory on SMSP side (`can_pull = False`).
    Handles incoming `POST /<prefix>/sync/import/` batches pushed by Control.
    """

    upsert_fn: Optional[Callable[[dict], Tuple[Any, bool, Optional[str]]]] = None
    default_payload_overrides: Optional[Dict[str, Any]] = None

    def get_remote_id(self, record):
        if isinstance(record, dict):
            return record.get('ex_id') or record.get('control_id') or record.get('id')
        return None

    def validate_inbound_data(self, data: Dict[str, Any], system_id: Optional[str] = None) -> Dict[str, Any]:
        payload = dict(data) if isinstance(data, dict) else {}
        if 'control_id' not in payload and payload.get('id') is not None:
            payload['control_id'] = payload['id']
        if self.default_payload_overrides:
            for k, v in self.default_payload_overrides.items():
                payload.setdefault(k, v)
        return payload

    def update_or_create_local(
        self,
        remote_id: Any,
        data: Dict[str, Any],
        stats: Dict[str, int],
        system_id: Optional[str] = None,
        target_field: Optional[str] = None,
    ):
        if self.upsert_fn is None:
            raise ValueError(f"{self.__class__.__name__}.upsert_fn is not configured")
        is_deleted = bool(data.get('is_deleted')) if 'is_deleted' in data else False
        instance, created, _matched_by = self.upsert_fn(data)
        _mark_sync_metadata(instance, system_id, is_deleted=is_deleted)
        stats["created" if created else "updated"] += 1
        return instance


# ═══════════════════════════════════════════════════════════════════════════
# Concrete Receiver Factories (All 29 Receiving Endpoints in SMSP)
# ═══════════════════════════════════════════════════════════════════════════

class CountryInboundFactory(BaseControlInboundFactory):
    upsert_fn = staticmethod(upsert_country)


class GovernorateInboundFactory(BaseControlInboundFactory):
    upsert_fn = staticmethod(upsert_governorate)


class DirectorateInboundFactory(BaseControlInboundFactory):
    upsert_fn = staticmethod(upsert_directorate)


class RegionInboundFactory(BaseControlInboundFactory):
    upsert_fn = staticmethod(upsert_region)


class OrganizationInboundFactory(BaseControlInboundFactory):
    upsert_fn = staticmethod(upsert_organization)


class AcademicYearInboundFactory(BaseControlInboundFactory):
    upsert_fn = staticmethod(upsert_academic_year)


class SchoolLevelInboundFactory(BaseControlInboundFactory):
    upsert_fn = staticmethod(upsert_school_level)


class SchoolTrackInboundFactory(BaseControlInboundFactory):
    upsert_fn = staticmethod(upsert_school_track)


class SchoolClassTrackInboundFactory(BaseControlInboundFactory):
    upsert_fn = staticmethod(upsert_school_class_track)


class SchoolSubjectInboundFactory(BaseControlInboundFactory):
    upsert_fn = staticmethod(upsert_school_subject)


class SchoolClassSubjectInboundFactory(BaseControlInboundFactory):
    upsert_fn = staticmethod(upsert_school_class_subject)


class SchoolSectionInboundFactory(BaseControlInboundFactory):
    upsert_fn = staticmethod(upsert_school_section)


class SchoolExamPeriodInboundFactory(BaseControlInboundFactory):
    upsert_fn = staticmethod(upsert_school_exam_period)


class ExamCenterInboundFactory(BaseControlInboundFactory):
    upsert_fn = staticmethod(upsert_exam_center)


class ExamCommitteeInboundFactory(BaseControlInboundFactory):
    upsert_fn = staticmethod(upsert_exam_committee)


class SchoolCenterDistributionInboundFactory(BaseControlInboundFactory):
    upsert_fn = staticmethod(upsert_school_center_distribution)


class ReligionInboundFactory(BaseControlInboundFactory):
    upsert_fn = staticmethod(upsert_religion)


class StudentClassificationInboundFactory(BaseControlInboundFactory):
    upsert_fn = staticmethod(upsert_student_classification)


class GuardianInboundFactory(BaseControlInboundFactory):
    upsert_fn = staticmethod(upsert_guardian)


class StudentInboundFactory(BaseControlInboundFactory):
    upsert_fn = staticmethod(upsert_student)


class StudentEnrollmentInboundFactory(BaseControlInboundFactory):
    upsert_fn = staticmethod(upsert_student_enrollment)


class StudentSeatAssignmentInboundFactory(BaseControlInboundFactory):
    upsert_fn = staticmethod(upsert_student_seat_assignment)


class ExamScheduleInboundFactory(BaseControlInboundFactory):
    upsert_fn = staticmethod(upsert_exam_schedule)


class StudentSubjectEnrollmentInboundFactory(BaseControlInboundFactory):
    upsert_fn = staticmethod(upsert_student_subject_enrollment)


class SpecialCaseTypeInboundFactory(BaseControlInboundFactory):
    upsert_fn = staticmethod(upsert_special_case_type)


class StudentSpecialCaseInboundFactory(BaseControlInboundFactory):
    upsert_fn = staticmethod(upsert_student_special_case)


class StudentInfractionInboundFactory(BaseControlInboundFactory):
    upsert_fn = staticmethod(upsert_student_infraction)


class SchoolExamAttendanceInboundFactory(BaseControlInboundFactory):
    upsert_fn = staticmethod(upsert_school_exam_attendance)


class SchoolResultApprovalInboundFactory(BaseControlInboundFactory):
    upsert_fn = staticmethod(upsert_school_result_approval)
