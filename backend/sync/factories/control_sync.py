"""
OpenSoftCoreV41.gate_sync Factories for direct network synchronization
between Control (control_system_backend) and SMSP (Question Bank).

Supports BOTH:
1. Inbound Push from Control -> SMSP (`POST /<prefix>/sync/import/` via SyncActionMixin)
2. Direct Pull from SMSP <- Control (`GET /<prefix>/sync/pull/` & ControlGateSyncMVS)

Delegates every record merge to the verified idempotent `upsert_*` sync utilities
in `academic/utils/*_sync.py`, preventing PK collisions and duplicate rows.
"""
from __future__ import annotations

import logging
from typing import Any, Callable, Dict, List, Optional, Tuple

import requests
from django.conf import settings
from django.db import transaction
from django.utils import timezone

from OpenSoftCoreV41.common.models.Branch import Organization
from OpenSoftCoreV41.common.models.Country import Country
from OpenSoftCoreV41.common.models.Directorate import Directorate
from OpenSoftCoreV41.common.models.Governorate import Governorate
from OpenSoftCoreV41.common.models.Region import Region
from OpenSoftCoreV41.gate_sync.choices import DirectionChoices, OperationChoices
from OpenSoftCoreV41.gate_sync.lib.factory_types import GenericModelFactory, RegisterModelType

from academic.models import (
    AcademicYear,
    ExamCenter,
    ExamCommittee,
    Guardian,
    Religion,
    SchoolCenterDistribution,
    SchoolClassSubject,
    SchoolClassTrack,
    SchoolExamPeriod,
    SchoolLevel,
    SchoolResultApproval,
    SchoolSection,
    SchoolSubject,
    SchoolTrack,
    SpecialCaseType,
    Student,
    StudentClassification,
    StudentEnrollment,
    StudentInfractionRecord,
    StudentSeatAssignment,
    StudentSpecialCaseRecord,
    StudentSubjectEnrollment,
)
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
from exams.models.ExamSchedule import ExamSchedule
from exams.models.SchoolExamAttendance import SchoolExamAttendance

logger = logging.getLogger(__name__)

CONTROL_SYNC_GROUP_NAME = 'control_sync'
CONTROL_SYNC_GROUP_AR = 'مزامنة نظام الكنترول'


def _mark_sync_metadata(instance, system_id: Optional[str]):
    """Stamp source_system & last_synced_at on models inheriting BaseSyncModel."""
    update_fields = []
    if hasattr(instance, 'source_system'):
        src = system_id or 'control'
        if instance.source_system != src:
            instance.source_system = src
            update_fields.append('source_system')
    if hasattr(instance, 'last_synced_at'):
        instance.last_synced_at = timezone.now()
        update_fields.append('last_synced_at')
    if update_fields and getattr(instance, 'pk', None):
        instance.__class__.objects.filter(pk=instance.pk).update(
            **{f: getattr(instance, f) for f in update_fields}
        )


class BaseControlInboundFactory(GenericModelFactory):
    """
    Base Gate Sync factory on SMSP side.
    - On `sync_import` (Push from Control): calls `upsert_fn(payload)` directly.
    - On `pull` (Pull from Control): calls Control's `/{remote_prefix_url}/sync/export/`
      with HMAC-SHA256 headers and feeds every returned record into `upsert_fn`.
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
        instance, created, _matched_by = self.upsert_fn(data)
        _mark_sync_metadata(instance, system_id)
        stats["created" if created else "updated"] += 1
        return instance

    def get_remote_data(self, filters: Optional[Dict[str, Any]] = None, done: bool = False) -> Dict[str, Any]:
        base_url = (self.sync_server_url or getattr(settings, 'CONTROL_BACKEND_URL', '')).rstrip('/')
        if not base_url:
            raise ValueError("عنوان سيرفر الكنترول غير مضبوط (CONTROL_BACKEND_URL)")
        prefix = (self.remote_prefix_url or '').strip('/')
        url = f"{base_url}/{prefix}/sync/export/"
        params = dict(filters or {})
        if done:
            params['done'] = 'true'
        if 'org' not in params:
            user = getattr(getattr(self, 'request', None), 'user', None) or self.user
            org = getattr(user, 'fk_organization', None) if user else None
            if org and getattr(org, 'ex_id', None):
                params['org'] = str(org.ex_id)
            else:
                first_org = Organization.objects.filter(is_deleted=False, ex_id__isnull=False).order_by('company_level', 'id').first()
                params['org'] = str(first_org.ex_id) if first_org else '__all__'

        headers = self.config.get_auth_headers(payload={"system_id": self.config.SYSTEM_ID})
        timeout = getattr(settings, 'SYNC_REQUEST_TIMEOUT', 120)
        resp = requests.get(url, params=params, headers=headers, timeout=timeout)
        resp.raise_for_status()
        return resp.json()

    def pull(self, filters: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        from OpenSoftCoreV41.gate_sync.lib.logging_utils import SyncLogger

        query_filters = dict(filters or {})
        stats = {"created": 0, "updated": 0, "errors": 0, "failed_records": []}

        with SyncLogger(
            system_id=self.config.SYSTEM_ID or 'smsp-001',
            operation=OperationChoices.PULL,
            subject=self.remote_model_name or self.__class__.__name__,
            direction=DirectionChoices.INBOUND,
            metadata={'filters': query_filters},
        ) as sync_log:
            try:
                res = self.get_remote_data(query_filters)
            except Exception as e:
                sync_log.update_stats(failed=1)
                return {"status": "error", "msg": str(e), "stats": stats}

            if not isinstance(res, dict) or not res.get('success', False):
                msg = res.get('message', 'فشل جلب البيانات من الكنترول') if isinstance(res, dict) else str(res)
                sync_log.update_stats(failed=1)
                return {"status": "error", "msg": msg, "stats": stats}

            records = res.get('data') or []
            if not records:
                return {"status": "success", "msg": "لا توجد سجلات للمزامنة", "stats": stats}

            for record in records:
                try:
                    with transaction.atomic():
                        clean = self.validate_inbound_data(record, system_id='control')
                        self.update_or_create_local(self.get_remote_id(record), clean, stats, system_id='control')
                except Exception as exc:
                    rec_id = str(self.get_remote_id(record) or 'unknown')
                    logger.error("Pull error for %s record %s: %s", self.__class__.__name__, rec_id, exc)
                    stats["errors"] += 1
                    stats["failed_records"].append({"record_id": rec_id, "error": str(exc)})

            sync_log.update_stats(
                created=stats["created"],
                updated=stats["updated"],
                failed=stats["errors"],
            )
            return {"status": "success", "stats": stats, "msg": None}


# ═══════════════════════════════════════════════════════════════════════════
# Concrete Inbound Factories (All 29 Ordered Entities)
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


def get_control_sync_registrations() -> List[RegisterModelType]:
    """Ordered Gate Sync model registrations for SMSP <-> Control."""
    return [
        RegisterModelType(
            subject='CountryMVS',
            model_class=Country,
            group=CONTROL_SYNC_GROUP_NAME,
            priority=10,
            remote_prefix_url='common/country',
            viewset='OpenSoftCoreV41.common.apis.Country.CountryMVS',
            factory='sync.factories.control_sync.CountryInboundFactory',
            can_pull=True,
            remote_id='ex_id',
            label='الدول',
        ),
        RegisterModelType(
            subject='GovernorateMVS',
            model_class=Governorate,
            group=CONTROL_SYNC_GROUP_NAME,
            priority=20,
            remote_prefix_url='common/governorate',
            viewset='OpenSoftCoreV41.common.apis.Governorate.GovernorateMVS',
            factory='sync.factories.control_sync.GovernorateInboundFactory',
            can_pull=True,
            remote_id='ex_id',
            label='المحافظات',
        ),
        RegisterModelType(
            subject='DirectorateMVS',
            model_class=Directorate,
            group=CONTROL_SYNC_GROUP_NAME,
            priority=30,
            remote_prefix_url='common/directorate',
            viewset='OpenSoftCoreV41.common.apis.Directorate.DirectorateMVS',
            factory='sync.factories.control_sync.DirectorateInboundFactory',
            can_pull=True,
            remote_id='ex_id',
            label='المديريات',
        ),
        RegisterModelType(
            subject='RegionMVS',
            model_class=Region,
            group=CONTROL_SYNC_GROUP_NAME,
            priority=40,
            remote_prefix_url='common/region',
            viewset='OpenSoftCoreV41.common.apis.Region.RegionMVS',
            factory='sync.factories.control_sync.RegionInboundFactory',
            can_pull=True,
            remote_id='ex_id',
            label='المناطق والعزل',
        ),
        RegisterModelType(
            subject='OrganizationMVS',
            model_class=Organization,
            group=CONTROL_SYNC_GROUP_NAME,
            priority=50,
            remote_prefix_url='common/branch',
            viewset='OpenSoftCoreV41.common.apis.Branch.OrganizationMVS',
            factory='sync.factories.control_sync.OrganizationInboundFactory',
            can_pull=True,
            remote_id='ex_id',
            label='المدارس والمنظمات',
        ),
        RegisterModelType(
            subject='AcademicYearMVS',
            model_class=AcademicYear,
            group=CONTROL_SYNC_GROUP_NAME,
            priority=60,
            remote_prefix_url='system-management/year-of-study',
            viewset='academic.apis.common.AcademicYearMVS.AcademicYearMVS',
            factory='sync.factories.control_sync.AcademicYearInboundFactory',
            can_pull=True,
            remote_id='control_id',
            label='الأعوام الدراسية',
        ),
        RegisterModelType(
            subject='SchoolLevelMVS',
            model_class=SchoolLevel,
            group=CONTROL_SYNC_GROUP_NAME,
            priority=70,
            remote_prefix_url='system-management/class',
            viewset='academic.apis.schools.SchoolLevelMVS.SchoolLevelMVS',
            factory='sync.factories.control_sync.SchoolLevelInboundFactory',
            can_pull=True,
            remote_id='control_id',
            label='الصفوف الدراسية',
        ),
        RegisterModelType(
            subject='SchoolTrackMVS',
            model_class=SchoolTrack,
            group=CONTROL_SYNC_GROUP_NAME,
            priority=80,
            remote_prefix_url='system-management/track',
            viewset='academic.apis.schools.SchoolTrackMVS.SchoolTrackMVS',
            factory='sync.factories.control_sync.SchoolTrackInboundFactory',
            can_pull=True,
            remote_id='control_id',
            label='المسارات التعليمية',
        ),
        RegisterModelType(
            subject='SchoolClassTrackMVS',
            model_class=SchoolClassTrack,
            group=CONTROL_SYNC_GROUP_NAME,
            priority=90,
            remote_prefix_url='system-management/class-track',
            viewset='academic.apis.schools.SchoolClassTrackMVS.SchoolClassTrackMVS',
            factory='sync.factories.control_sync.SchoolClassTrackInboundFactory',
            can_pull=True,
            remote_id='control_id',
            label='مسارات الصفوف',
        ),
        RegisterModelType(
            subject='SchoolSubjectMVS',
            model_class=SchoolSubject,
            group=CONTROL_SYNC_GROUP_NAME,
            priority=100,
            remote_prefix_url='system-management/subject',
            viewset='academic.apis.schools.SchoolSubjectMVS.SchoolSubjectMVS',
            factory='sync.factories.control_sync.SchoolSubjectInboundFactory',
            can_pull=True,
            remote_id='control_id',
            label='المواد الدراسية',
        ),
        RegisterModelType(
            subject='SchoolClassSubjectMVS',
            model_class=SchoolClassSubject,
            group=CONTROL_SYNC_GROUP_NAME,
            priority=110,
            remote_prefix_url='system-management/class-subject',
            viewset='academic.apis.schools.SchoolClassSubjectMVS.SchoolClassSubjectMVS',
            factory='sync.factories.control_sync.SchoolClassSubjectInboundFactory',
            can_pull=True,
            remote_id='control_id',
            label='مواد مسارات الصفوف',
        ),
        RegisterModelType(
            subject='SchoolSectionMVS',
            model_class=SchoolSection,
            group=CONTROL_SYNC_GROUP_NAME,
            priority=120,
            remote_prefix_url='school/sections',
            viewset='academic.apis.schools.SchoolSectionMVS.SchoolSectionMVS',
            factory='sync.factories.control_sync.SchoolSectionInboundFactory',
            can_pull=True,
            remote_id='control_id',
            label='الشعب والفصول',
        ),
        RegisterModelType(
            subject='SchoolExamPeriodMVS',
            model_class=SchoolExamPeriod,
            group=CONTROL_SYNC_GROUP_NAME,
            priority=130,
            remote_prefix_url='control/exam-periods',
            viewset='academic.apis.schools.SchoolExamPeriodMVS.SchoolExamPeriodMVS',
            factory='sync.factories.control_sync.SchoolExamPeriodInboundFactory',
            can_pull=True,
            remote_id='control_id',
            label='الفترات الامتحانية',
        ),
        RegisterModelType(
            subject='ExamCenterMVS',
            model_class=ExamCenter,
            group=CONTROL_SYNC_GROUP_NAME,
            priority=140,
            remote_prefix_url='control/exam-centers',
            viewset='academic.apis.schools.ExamCenterMVS.ExamCenterMVS',
            factory='sync.factories.control_sync.ExamCenterInboundFactory',
            can_pull=True,
            remote_id='control_id',
            label='المراكز الامتحانية',
        ),
        RegisterModelType(
            subject='ExamCommitteeMVS',
            model_class=ExamCommittee,
            group=CONTROL_SYNC_GROUP_NAME,
            priority=150,
            remote_prefix_url='control/committees',
            viewset='academic.apis.schools.ExamCommitteeMVS.ExamCommitteeMVS',
            factory='sync.factories.control_sync.ExamCommitteeInboundFactory',
            can_pull=True,
            remote_id='control_id',
            label='اللجان الامتحانية',
        ),
        RegisterModelType(
            subject='SchoolCenterDistributionMVS',
            model_class=SchoolCenterDistribution,
            group=CONTROL_SYNC_GROUP_NAME,
            priority=160,
            remote_prefix_url='control/school-distribution',
            viewset='academic.apis.schools.SchoolCenterDistributionMVS.SchoolCenterDistributionMVS',
            factory='sync.factories.control_sync.SchoolCenterDistributionInboundFactory',
            can_pull=True,
            remote_id='control_id',
            label='توزيع المدارس على المراكز',
        ),
        RegisterModelType(
            subject='ReligionMVS',
            model_class=Religion,
            group=CONTROL_SYNC_GROUP_NAME,
            priority=170,
            remote_prefix_url='system-management/religions',
            viewset='academic.apis.common.ReligionMVS.ReligionMVS',
            factory='sync.factories.control_sync.ReligionInboundFactory',
            can_pull=True,
            remote_id='control_id',
            label='الديانات',
        ),
        RegisterModelType(
            subject='StudentClassificationMVS',
            model_class=StudentClassification,
            group=CONTROL_SYNC_GROUP_NAME,
            priority=180,
            remote_prefix_url='school/student-classifications',
            viewset='academic.apis.common.StudentClassificationMVS.StudentClassificationMVS',
            factory='sync.factories.control_sync.StudentClassificationInboundFactory',
            can_pull=True,
            remote_id='control_id',
            label='تصنيفات الطلاب',
        ),
        RegisterModelType(
            subject='GuardianMVS',
            model_class=Guardian,
            group=CONTROL_SYNC_GROUP_NAME,
            priority=190,
            remote_prefix_url='school/guardians',
            viewset='academic.apis.common.GuardianMVS.GuardianMVS',
            factory='sync.factories.control_sync.GuardianInboundFactory',
            can_pull=True,
            remote_id='control_id',
            label='أولياء الأمور',
        ),
        RegisterModelType(
            subject='StudentMVS',
            model_class=Student,
            group=CONTROL_SYNC_GROUP_NAME,
            priority=200,
            remote_prefix_url='school/students',
            viewset='academic.apis.common.StudentMVS.StudentMVS',
            factory='sync.factories.control_sync.StudentInboundFactory',
            can_pull=True,
            remote_id='ex_id',
            label='الطلاب',
        ),
        RegisterModelType(
            subject='StudentEnrollmentMVS',
            model_class=StudentEnrollment,
            group=CONTROL_SYNC_GROUP_NAME,
            priority=210,
            remote_prefix_url='school/student-class',
            viewset='academic.apis.schools.StudentEnrollmentMVS.StudentEnrollmentMVS',
            factory='sync.factories.control_sync.StudentEnrollmentInboundFactory',
            can_pull=True,
            remote_id='control_id',
            label='قيود الطلاب السنوية',
        ),
        RegisterModelType(
            subject='StudentSeatAssignmentMVS',
            model_class=StudentSeatAssignment,
            group=CONTROL_SYNC_GROUP_NAME,
            priority=220,
            remote_prefix_url='control/seat-numbers',
            viewset='academic.apis.schools.StudentSeatAssignmentMVS.StudentSeatAssignmentMVS',
            factory='sync.factories.control_sync.StudentSeatAssignmentInboundFactory',
            can_pull=True,
            remote_id='control_id',
            label='أرقام الجلوس',
        ),
        RegisterModelType(
            subject='ExamScheduleMVS',
            model_class=ExamSchedule,
            group=CONTROL_SYNC_GROUP_NAME,
            priority=230,
            remote_prefix_url='control/exam-schedule',
            viewset='exams.apis.ExamScheduleMVS.ExamScheduleMVS',
            factory='sync.factories.control_sync.ExamScheduleInboundFactory',
            can_pull=True,
            remote_id='control_id',
            label='جدول الامتحانات',
        ),
        RegisterModelType(
            subject='StudentSubjectEnrollmentMVS',
            model_class=StudentSubjectEnrollment,
            group=CONTROL_SYNC_GROUP_NAME,
            priority=240,
            remote_prefix_url='control/student-exam-subject',
            viewset='academic.apis.schools.StudentSubjectEnrollmentMVS.StudentSubjectEnrollmentMVS',
            factory='sync.factories.control_sync.StudentSubjectEnrollmentInboundFactory',
            can_pull=True,
            remote_id='control_id',
            label='مواد الطلاب الامتحانية',
        ),
        RegisterModelType(
            subject='SpecialCaseTypeMVS',
            model_class=SpecialCaseType,
            group=CONTROL_SYNC_GROUP_NAME,
            priority=250,
            remote_prefix_url='control/special-case-type',
            viewset='academic.apis.schools.SpecialCaseTypeMVS.SpecialCaseTypeMVS',
            factory='sync.factories.control_sync.SpecialCaseTypeInboundFactory',
            can_pull=True,
            remote_id='control_id',
            label='أنواع الحالات الخاصة',
        ),
        RegisterModelType(
            subject='StudentSpecialCaseRecordMVS',
            model_class=StudentSpecialCaseRecord,
            group=CONTROL_SYNC_GROUP_NAME,
            priority=260,
            remote_prefix_url='control/student-special-case',
            viewset='academic.apis.schools.StudentSpecialCaseRecordMVS.StudentSpecialCaseRecordMVS',
            factory='sync.factories.control_sync.StudentSpecialCaseInboundFactory',
            can_pull=True,
            remote_id='control_id',
            label='الحالات الخاصة للطلاب',
        ),
        RegisterModelType(
            subject='StudentInfractionRecordMVS',
            model_class=StudentInfractionRecord,
            group=CONTROL_SYNC_GROUP_NAME,
            priority=270,
            remote_prefix_url='control/exam-infractions',
            viewset='academic.apis.schools.StudentInfractionRecordMVS.StudentInfractionRecordMVS',
            factory='sync.factories.control_sync.StudentInfractionInboundFactory',
            can_pull=True,
            remote_id='control_id',
            label='المخالفات الامتحانية',
        ),
        RegisterModelType(
            subject='SchoolExamAttendanceMVS',
            model_class=SchoolExamAttendance,
            group=CONTROL_SYNC_GROUP_NAME,
            priority=280,
            remote_prefix_url='control/exam-student-attendances',
            viewset='exams.apis.SchoolExamAttendanceMVS.SchoolExamAttendanceMVS',
            factory='sync.factories.control_sync.SchoolExamAttendanceInboundFactory',
            can_pull=True,
            remote_id='control_id',
            label='حضور الطلاب في الامتحانات',
        ),
        RegisterModelType(
            subject='SchoolResultApprovalMVS',
            model_class=SchoolResultApproval,
            group=CONTROL_SYNC_GROUP_NAME,
            priority=290,
            remote_prefix_url='control/result-approvals',
            viewset='academic.apis.schools.SchoolResultApprovalMVS.SchoolResultApprovalMVS',
            factory='sync.factories.control_sync.SchoolResultApprovalInboundFactory',
            can_pull=True,
            remote_id='control_id',
            label='اعتماد النتائج المدرسية',
        ),
    ]


def register_control_sync_factories(server_url: Optional[str] = None):
    """Idempotently register all Control <-> SMSP gate_sync screens and SyncGroup."""
    from OpenSoftCoreV41.gate_sync.lib.utils import configure_screen_adapter
    from OpenSoftCoreV41.gate_sync.models import SyncGroup

    configure_screen_adapter()
    target_url = (server_url or getattr(settings, 'CONTROL_BACKEND_URL', 'http://127.0.0.1:8000')).rstrip('/')
    group, _ = SyncGroup.objects.update_or_create(
        name_en=CONTROL_SYNC_GROUP_NAME,
        defaults={
            'name_ar': CONTROL_SYNC_GROUP_AR,
            'server_url': target_url,
        },
    )
    registrations = get_control_sync_registrations()
    GenericModelFactory.register_models(registrations)
    return group, len(registrations)
