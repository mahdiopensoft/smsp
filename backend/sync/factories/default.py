"""
Default Gate Sync registration and inbound factories module for SMSP (Pure Receiver).
Receives the 18 active SMSP receiver screens (covering 20 Control Push screens, 100% UUID `ex_id`).
"""
from __future__ import annotations

import logging
import sys
import threading

logger = logging.getLogger(__name__)
from contextlib import contextmanager
from typing import Any, Dict, List, Optional

from django.utils.module_loading import import_string
from OpenSoftCoreV41.common.models.Branch import Organization
from OpenSoftCoreV41.common.models.Country import Country
from OpenSoftCoreV41.common.models.Directorate import Directorate
from OpenSoftCoreV41.common.models.Governorate import Governorate
from OpenSoftCoreV41.common.models.Region import Region
from OpenSoftCoreV41.gate_sync.lib.factory_types import (
    GenericModelFactory,
    RegisterModelType,
    RelationMapType,
)

from academic.models import (
    AcademicYear,
    ExamCenter,
    ExamCommittee,
    SchoolClassSubject,
    SchoolClassTrack,
    SchoolExamPeriod,
    SchoolLevel,
    SchoolMarksSystem,
    SchoolSubject,
    SchoolTrack,
    Student,
    StudentEnrollment,
    StudentSeatAssignment,
    StudentSubjectEnrollment,
)
from exams.models.ExamSchedule import ExamSchedule

from sync.factories.serializers import (
    AcademicYearInboundSerializer,
    ExamCenterInboundSerializer,
    ExamCommitteeInboundSerializer,
    ExamScheduleInboundSerializer,
    OrganizationInboundSerializer,
    SchoolClassSubjectInboundSerializer,
    SchoolClassTrackInboundSerializer,
    SchoolExamPeriodInboundSerializer,
    SchoolLevelInboundSerializer,
    SchoolSubjectInboundSerializer,
    SchoolTrackInboundSerializer,
    StudentEnrollmentInboundSerializer,
    StudentInboundSerializer,
    StudentSeatAssignmentInboundSerializer,
    StudentSubjectEnrollmentInboundSerializer,
)

CONTROL_SYNC_GROUP_NAME = 'control_sync'
CONTROL_SYNC_GROUP_AR = 'استقبال مزامنة نظام الكنترول'

_sync_tls = threading.local()
_audit_log_lock = threading.Lock()
_audit_log_patched = False


def _ensure_sync_audit_guard():
    """
    Wrap OpenSoftCoreV41's `log_add_change_action` post_save receiver so bulk
    Gate Sync imports (already audited by `SyncLog`) skip per-row writes to the
    separate `log` database without modifying `OpenSoftCoreV41` or affecting
    normal user operations.
    """
    global _audit_log_patched
    if _audit_log_patched:
        return
    with _audit_log_lock:
        if _audit_log_patched:
            return
        try:
            from django.db.models.signals import post_save
            from OpenSoftCoreV41.log.models.log import log_add_change_action

            def _guarded_log_add_change_action(sender, instance, created, **kwargs):
                if getattr(_sync_tls, 'skip_audit_log', False):
                    return
                return log_add_change_action(sender, instance, created, **kwargs)

            if post_save.disconnect(log_add_change_action):
                post_save.connect(_guarded_log_add_change_action, weak=False)
        except Exception as exc:
            logger.debug("Skipping sync audit guard patch: %s", exc)
        _audit_log_patched = True


@contextmanager
def _skip_audit_log():
    _ensure_sync_audit_guard()
    prev = getattr(_sync_tls, 'skip_audit_log', False)
    _sync_tls.skip_audit_log = True
    try:
        yield
    finally:
        _sync_tls.skip_audit_log = prev


class BaseInboundFactory(GenericModelFactory):
    """Standard GenericModelFactory receiver with bulk screen registration & audit guard."""

    _request = None

    @property
    def request(self):
        return self._request

    @request.setter
    def request(self, value):
        if value is not None:
            for attr, default in (
                ('headers', {'Accept-Language': 'ar'}),
                ('META', {'HTTP_ACCEPT_LANGUAGE': 'ar'}),
                ('query_params', {}),
                ('GET', {}),
                ('data', {}),
            ):
                if not hasattr(value, attr):
                    try:
                        setattr(value, attr, default)
                    except (AttributeError, TypeError) as exc:
                        logger.debug("Could not set default request attr %s: %s", attr, exc)
        self._request = value

    def validate_inbound_data(self, data: Dict[str, Any], system_id: Optional[str] = None) -> Dict[str, Any]:
        if isinstance(self.inbound_serializer_class, str):
            self.inbound_serializer_class = import_string(self.inbound_serializer_class)
        return super().validate_inbound_data(data, system_id=system_id)

    def ensure_sync_screen_registered(self):
        from sync.factories.extended_registrations import fast_ensure_sync_screen_registered
        return fast_ensure_sync_screen_registered(self)

    def update_or_create_local(self, *args, **kwargs):
        with _skip_audit_log():
            return super().update_or_create_local(*args, **kwargs)


class OrganizationInboundFactory(BaseInboundFactory):
    """
    Matches organizations strictly by `ex_id` first:
    - Unifies pre-seeded local root organization (`id=1`) or exact same-name local
      organization on `(branch_no, company_level, is_deleted=False)` with Control's `ex_id`.
    - Never overwrites a DIFFERENT Control organization that happens to share the same
      `(branch_no, company_level)` (e.g. two schools in different governorates both with
      `branch_no='3'`); instead disambiguates `branch_no` within 10 chars so both rows
      coexist cleanly with their exact Control `ex_id`s (including on re-sync updates).
    - Protects root organization (`id=1`) from being soft-deleted.
    """

    @staticmethod
    def _ensure_unique_branch_no(qs, regular_data, remote_id, exclude_pk=None, current_branch_no=None):
        if regular_data.get('is_deleted', False):
            return
        company_level = regular_data.get('company_level')
        branch_no = regular_data.get('branch_no')
        if company_level is None or branch_no in (None, ''):
            return

        branch_str = str(branch_no)[:10]
        conflict_qs = qs.filter(company_level=company_level, is_deleted=False)
        if exclude_pk is not None:
            conflict_qs = conflict_qs.exclude(pk=exclude_pk)

        if not conflict_qs.filter(branch_no=branch_str).exists():
            regular_data['branch_no'] = branch_str
            return

        # Keep existing unique branch_no on updates if still free
        if current_branch_no and not conflict_qs.filter(branch_no=str(current_branch_no)[:10]).exists():
            regular_data['branch_no'] = str(current_branch_no)[:10]
            return

        # Deterministic <=10-char disambiguation derived from UUID ex_id
        hex_id = str(remote_id or '').replace('-', '')
        candidates = []
        if hex_id:
            candidates.append(f"{branch_str[:4]}-{hex_id[:5]}"[:10])
            candidates.append(hex_id[:10])
            candidates.append(hex_id[-10:])
        for idx in range(1, 50):
            sfx = f"-{idx}"
            candidates.append(f"{branch_str[:10 - len(sfx)]}{sfx}")

        for cand in candidates:
            if cand and not conflict_qs.filter(branch_no=cand).exists():
                regular_data['branch_no'] = cand
                return

    def save(self, remote_id, system_id, target_field, regular_data):
        qs = self.use_all_object_func(self.model_class).using(self.using)
        existing = qs.filter(ex_id=remote_id).first()

        if existing is None and not regular_data.get('is_deleted', False):
            branch_no = regular_data.get('branch_no')
            company_level = regular_data.get('company_level')
            incoming_name = (regular_data.get('name_ar') or '').strip()
            if branch_no not in (None, '') and company_level is not None:
                candidate = qs.filter(
                    branch_no=str(branch_no)[:10],
                    company_level=company_level,
                    is_deleted=False,
                ).first()
                if candidate is not None:
                    cand_name = (candidate.name_ar or '').strip()
                    # Only unify pre-seeded root org (id=1) or exact same-name org;
                    # NEVER overwrite a distinct organization that happens to share branch_no!
                    if candidate.id == 1 or (incoming_name and cand_name == incoming_name):
                        existing = candidate

        if existing is not None:
            self._ensure_unique_branch_no(
                qs,
                regular_data,
                remote_id,
                exclude_pk=existing.pk,
                current_branch_no=existing.branch_no,
            )
            if remote_id and str(existing.ex_id) != str(remote_id):
                existing.ex_id = remote_id
            for k, v in regular_data.items():
                if k in ('id', 'ex_id'):
                    continue
                if existing.id == 1 and k == 'is_deleted':
                    continue
                if k == 'fk_parent_organization' and getattr(v, 'pk', None) == existing.pk:
                    continue
                setattr(existing, k, v)
            existing.save(using=self.using)
            return existing, False

        self._ensure_unique_branch_no(qs, regular_data, remote_id)
        return super().save(remote_id, system_id, target_field, regular_data)


class SchoolClassTrackInboundFactory(BaseInboundFactory):
    """Prevents `unique_default_school_class_track_per_level` violation when Control marks >1 default per level."""

    def save(self, remote_id, system_id, target_field, regular_data):
        if regular_data.get('is_default') and regular_data.get('level') is not None:
            conflict = SchoolClassTrack.objects.using(self.using).filter(
                level=regular_data['level'],
                is_default=True,
                is_deleted=False,
            ).exclude(ex_id=remote_id).exists()
            if conflict:
                regular_data['is_default'] = False
        return super().save(remote_id, system_id, target_field, regular_data)


class NaturalKeyFallbackInboundFactory(BaseInboundFactory):
    """
    Matches by `ex_id` first (native Gate Sync Core), with natural-key fallback for
    models whose UniqueConstraint can collide on duplicate active Control rows
    (`StudentSeatAssignment`, `StudentSubjectEnrollment`).
    """

    def save(self, remote_id, system_id, target_field, regular_data):
        qs = self.use_all_object_func(self.model_class).using(self.using)
        existing = qs.filter(ex_id=remote_id).first()
        matched_by_fallback = False

        if existing is None and self.model_class is StudentSeatAssignment:
            if regular_data.get('enrollment') is not None:
                existing = qs.filter(
                    enrollment=regular_data['enrollment'],
                    exam_round=regular_data.get('exam_round', 1),
                    is_retake=regular_data.get('is_retake', False),
                    is_deleted=False,
                ).first()
                matched_by_fallback = existing is not None
        elif existing is None and self.model_class is StudentSubjectEnrollment:
            if regular_data.get('enrollment') is not None and regular_data.get('class_subject') is not None:
                existing = qs.filter(
                    enrollment=regular_data['enrollment'],
                    class_subject=regular_data['class_subject'],
                    is_retake=regular_data.get('is_retake', False),
                    is_deleted=False,
                ).first()
                matched_by_fallback = existing is not None

        if existing is not None:
            skip_keys = {'id', 'ex_id'} if matched_by_fallback else {'id'}
            for k, v in regular_data.items():
                if k not in skip_keys:
                    setattr(existing, k, v)
            existing.save(using=self.using)
            return existing, False

        return super().save(remote_id, system_id, target_field, regular_data)


def get_control_sync_registrations() -> List[RegisterModelType]:
    """Ordered Gate Sync Core receiver registrations for SMSP (`can_pull=False`, 100% `ex_id`)."""
    base_registrations = [
        # ── 1. Organizations (Geography is pre-seeded via JSON) ─────────────
        RegisterModelType(
            subject='OrganizationMVS',
            model_class=Organization,
            inbound_serializer_class=OrganizationInboundSerializer,
            relation_mappings={
                'parent_ex_id': RelationMapType(model=Organization, field='ex_id', target_field='fk_parent_organization'),
                'country_ex_id': RelationMapType(model=Country, field='ex_id', target_field='fk_country'),
                'governorate_ex_id': RelationMapType(model=Governorate, field='ex_id', target_field='fk_governorate'),
                'directorate_ex_id': RelationMapType(model=Directorate, field='ex_id', target_field='fk_directorate'),
                'region_ex_id': RelationMapType(model=Region, field='ex_id', target_field='fk_region'),
            },
            factory='sync.factories.default.OrganizationInboundFactory',
            group=CONTROL_SYNC_GROUP_NAME,
            priority=50,
            remote_prefix_url='common/branch',
            viewset='OpenSoftCoreV41.common.apis.Branch.OrganizationMVS',
            can_pull=False,
            create_missing_relations=False,
            remote_id='ex_id',
            label='المدارس والمنظمات',
        ),

        # ── 2. Academic Structure ───────────────────────────────────────────
        RegisterModelType(
            subject='AcademicYearMVS',
            model_class=AcademicYear,
            inbound_serializer_class=AcademicYearInboundSerializer,
            factory='sync.factories.default.BaseInboundFactory',
            group=CONTROL_SYNC_GROUP_NAME,
            priority=60,
            remote_prefix_url='api/academic/academic-years',
            viewset='academic.apis.common.AcademicYearMVS.AcademicYearMVS',
            can_pull=False,
            create_missing_relations=False,
            remote_id='ex_id',
            label='الأعوام الدراسية',
        ),
        RegisterModelType(
            subject='SchoolLevelMVS',
            model_class=SchoolLevel,
            inbound_serializer_class=SchoolLevelInboundSerializer,
            factory='sync.factories.default.BaseInboundFactory',
            group=CONTROL_SYNC_GROUP_NAME,
            priority=70,
            remote_prefix_url='api/academic/levels',
            viewset='academic.apis.schools.SchoolLevelMVS.SchoolLevelMVS',
            can_pull=False,
            create_missing_relations=False,
            remote_id='ex_id',
            label='الصفوف الدراسية',
        ),
        RegisterModelType(
            subject='SchoolTrackMVS',
            model_class=SchoolTrack,
            inbound_serializer_class=SchoolTrackInboundSerializer,
            factory='sync.factories.default.BaseInboundFactory',
            group=CONTROL_SYNC_GROUP_NAME,
            priority=80,
            remote_prefix_url='api/academic/tracks',
            viewset='academic.apis.schools.SchoolTrackMVS.SchoolTrackMVS',
            can_pull=False,
            create_missing_relations=False,
            remote_id='ex_id',
            label='المسارات التعليمية',
        ),
        RegisterModelType(
            subject='SchoolClassTrackMVS',
            model_class=SchoolClassTrack,
            inbound_serializer_class=SchoolClassTrackInboundSerializer,
            relation_mappings={
                'level_ex_id': RelationMapType(model=SchoolLevel, field='ex_id', target_field='level'),
                'track_ex_id': RelationMapType(model=SchoolTrack, field='ex_id', target_field='track'),
            },
            factory='sync.factories.default.SchoolClassTrackInboundFactory',
            group=CONTROL_SYNC_GROUP_NAME,
            priority=90,
            remote_prefix_url='api/academic/class-tracks',
            viewset='academic.apis.schools.SchoolClassTrackMVS.SchoolClassTrackMVS',
            can_pull=False,
            create_missing_relations=False,
            remote_id='ex_id',
            label='مسارات الصفوف',
        ),
        RegisterModelType(
            subject='SchoolSubjectMVS',
            model_class=SchoolSubject,
            inbound_serializer_class=SchoolSubjectInboundSerializer,
            factory='sync.factories.default.BaseInboundFactory',
            group=CONTROL_SYNC_GROUP_NAME,
            priority=100,
            remote_prefix_url='api/academic/school-subjects',
            viewset='academic.apis.schools.SchoolSubjectMVS.SchoolSubjectMVS',
            can_pull=False,
            create_missing_relations=False,
            remote_id='ex_id',
            label='المواد الدراسية',
        ),
        RegisterModelType(
            subject='SchoolClassSubjectMVS',
            model_class=SchoolClassSubject,
            inbound_serializer_class=SchoolClassSubjectInboundSerializer,
            relation_mappings={
                'class_track_ex_id': RelationMapType(model=SchoolClassTrack, field='ex_id', target_field='class_track'),
                'subject_ex_id': RelationMapType(model=SchoolSubject, field='ex_id', target_field='school_subject'),
                'marks_system_ex_id': RelationMapType(model=SchoolMarksSystem, field='ex_id', target_field='marks_system'),
            },
            factory='sync.factories.default.BaseInboundFactory',
            group=CONTROL_SYNC_GROUP_NAME,
            priority=110,
            remote_prefix_url='api/academic/class-subjects',
            viewset='academic.apis.schools.SchoolClassSubjectMVS.SchoolClassSubjectMVS',
            can_pull=False,
            create_missing_relations=False,
            remote_id='ex_id',
            label='مواد مسارات الصفوف',
        ),

        # ── 3. Exam Periods, Centers & Committees ───────────────────────────
        RegisterModelType(
            subject='SchoolExamPeriodMVS',
            model_class=SchoolExamPeriod,
            inbound_serializer_class=SchoolExamPeriodInboundSerializer,
            relation_mappings={
                'year_ex_id': RelationMapType(model=AcademicYear, field='ex_id', target_field='academic_year'),
            },
            factory='sync.factories.default.BaseInboundFactory',
            group=CONTROL_SYNC_GROUP_NAME,
            priority=130,
            remote_prefix_url='api/academic/school-exam-periods',
            viewset='academic.apis.schools.SchoolExamPeriodMVS.SchoolExamPeriodMVS',
            can_pull=False,
            create_missing_relations=False,
            remote_id='ex_id',
            label='الفترات الامتحانية',
        ),
        RegisterModelType(
            subject='ExamCenterMVS',
            model_class=ExamCenter,
            inbound_serializer_class=ExamCenterInboundSerializer,
            relation_mappings={
                'year_ex_id': RelationMapType(model=AcademicYear, field='ex_id', target_field='academic_year'),
                'organization_ex_id': RelationMapType(model=Organization, field='ex_id', target_field='organization'),
            },
            factory='sync.factories.default.BaseInboundFactory',
            group=CONTROL_SYNC_GROUP_NAME,
            priority=140,
            remote_prefix_url='api/academic/exam-centers',
            viewset='academic.apis.schools.ExamCenterMVS.ExamCenterMVS',
            can_pull=False,
            create_missing_relations=False,
            remote_id='ex_id',
            label='المراكز الامتحانية',
        ),
        RegisterModelType(
            subject='ExamCommitteeMVS',
            model_class=ExamCommittee,
            inbound_serializer_class=ExamCommitteeInboundSerializer,
            relation_mappings={
                'exam_center_ex_id': RelationMapType(model=ExamCenter, field='ex_id', target_field='exam_center'),
                'year_ex_id': RelationMapType(model=AcademicYear, field='ex_id', target_field='academic_year'),
            },
            factory='sync.factories.default.BaseInboundFactory',
            group=CONTROL_SYNC_GROUP_NAME,
            priority=150,
            remote_prefix_url='api/academic/exam-committees',
            viewset='academic.apis.schools.ExamCommitteeMVS.ExamCommitteeMVS',
            can_pull=False,
            create_missing_relations=False,
            remote_id='ex_id',
            label='اللجان الامتحانية',
        ),

        # ── 4. Students, Enrollments & Seats ────────────────────────────────
        RegisterModelType(
            subject='StudentMVS',
            model_class=Student,
            inbound_serializer_class=StudentInboundSerializer,
            relation_mappings={
                'country_ex_id': RelationMapType(model=Country, field='ex_id', target_field='country'),
                'nationality_ex_id': RelationMapType(model=Country, field='ex_id', target_field='nationality'),
                'governorate_ex_id': RelationMapType(model=Governorate, field='ex_id', target_field='governorate'),
                'directorate_ex_id': RelationMapType(model=Directorate, field='ex_id', target_field='directorate'),
                'registration_year_ex_id': RelationMapType(model=AcademicYear, field='ex_id', target_field='registration_date'),
            },
            factory='sync.factories.default.BaseInboundFactory',
            group=CONTROL_SYNC_GROUP_NAME,
            priority=200,
            remote_prefix_url='api/academic/students',
            viewset='academic.apis.common.StudentMVS.StudentMVS',
            can_pull=False,
            create_missing_relations=False,
            remote_id='ex_id',
            label='الطلاب',
        ),
        RegisterModelType(
            subject='StudentEnrollmentMVS',
            model_class=StudentEnrollment,
            inbound_serializer_class=StudentEnrollmentInboundSerializer,
            relation_mappings={
                'student_ex_id': RelationMapType(model=Student, field='ex_id', target_field='student'),
                'organization_ex_id': RelationMapType(model=Organization, field='ex_id', target_field='organization'),
                'class_track_ex_id': RelationMapType(model=SchoolClassTrack, field='ex_id', target_field='class_track'),
                'year_ex_id': RelationMapType(model=AcademicYear, field='ex_id', target_field='academic_year'),
            },
            factory='sync.factories.default.BaseInboundFactory',
            group=CONTROL_SYNC_GROUP_NAME,
            priority=210,
            remote_prefix_url='api/academic/student-enrollments',
            viewset='academic.apis.schools.StudentEnrollmentMVS.StudentEnrollmentMVS',
            can_pull=False,
            create_missing_relations=False,
            remote_id='ex_id',
            label='قيود الطلاب السنوية',
        ),
        RegisterModelType(
            subject='StudentSeatAssignmentMVS',
            model_class=StudentSeatAssignment,
            inbound_serializer_class=StudentSeatAssignmentInboundSerializer,
            relation_mappings={
                'enrollment_ex_id': RelationMapType(model=StudentEnrollment, field='ex_id', target_field='enrollment'),
                'year_ex_id': RelationMapType(model=AcademicYear, field='ex_id', target_field='academic_year'),
                'exam_center_ex_id': RelationMapType(model=ExamCenter, field='ex_id', target_field='exam_center'),
                'committee_ex_id': RelationMapType(model=ExamCommittee, field='ex_id', target_field='committee'),
            },
            factory='sync.factories.default.NaturalKeyFallbackInboundFactory',
            group=CONTROL_SYNC_GROUP_NAME,
            priority=220,
            remote_prefix_url='api/academic/student-seat-assignments',
            viewset='academic.apis.schools.StudentSeatAssignmentMVS.StudentSeatAssignmentMVS',
            can_pull=False,
            create_missing_relations=False,
            remote_id='ex_id',
            label='أرقام الجلوس',
        ),

        # ── 5. Schedules & Subjects ─────────────────────────────────────────
        RegisterModelType(
            subject='ExamScheduleMVS',
            model_class=ExamSchedule,
            inbound_serializer_class=ExamScheduleInboundSerializer,
            relation_mappings={
                'year_ex_id': RelationMapType(model=AcademicYear, field='ex_id', target_field='academic_year'),
                'exam_period_ex_id': RelationMapType(model=SchoolExamPeriod, field='ex_id', target_field='school_exam_period'),
                'class_subject_ex_id': RelationMapType(model=SchoolClassSubject, field='ex_id', target_field='class_subject'),
            },
            factory='sync.factories.default.BaseInboundFactory',
            group=CONTROL_SYNC_GROUP_NAME,
            priority=230,
            remote_prefix_url='api/exams/exam-schedules',
            viewset='exams.apis.ExamScheduleMVS.ExamScheduleMVS',
            can_pull=False,
            create_missing_relations=False,
            remote_id='ex_id',
            label='جدول الامتحانات',
        ),
        RegisterModelType(
            subject='StudentSubjectEnrollmentMVS',
            model_class=StudentSubjectEnrollment,
            inbound_serializer_class=StudentSubjectEnrollmentInboundSerializer,
            relation_mappings={
                'enrollment_ex_id': RelationMapType(model=StudentEnrollment, field='ex_id', target_field='enrollment'),
                'class_subject_ex_id': RelationMapType(model=SchoolClassSubject, field='ex_id', target_field='class_subject'),
            },
            factory='sync.factories.default.NaturalKeyFallbackInboundFactory',
            group=CONTROL_SYNC_GROUP_NAME,
            priority=240,
            remote_prefix_url='api/academic/student-subject-enrollments',
            viewset='academic.apis.schools.StudentSubjectEnrollmentMVS.StudentSubjectEnrollmentMVS',
            can_pull=False,
            create_missing_relations=False,
            remote_id='ex_id',
            label='مواد الطلاب الامتحانية',
        ),
    ]
    from sync.factories.extended_registrations import get_extended_control_sync_registrations
    registrations = base_registrations + get_extended_control_sync_registrations(CONTROL_SYNC_GROUP_NAME)
    return sorted(registrations, key=lambda r: r.priority)


def register_control_sync_factories(server_url: Optional[str] = None):
    """Idempotently register all 18 SMSP Receiver Gate Sync screens and prune removed ones."""
    from OpenSoftCoreV41.gate_sync.lib.utils import configure_screen_adapter
    from OpenSoftCoreV41.gate_sync.models import SyncGroup, SyncObjectStatus, SyncScreenGroup, SyncScreenOrg

    configure_screen_adapter()
    group, _ = SyncGroup.objects.update_or_create(
        name_en=CONTROL_SYNC_GROUP_NAME,
        defaults={
            'name_ar': CONTROL_SYNC_GROUP_AR,
            'server_url': (server_url or '').rstrip('/'),
        },
    )
    registrations = get_control_sync_registrations()
    active_subjects = {r.subject for r in registrations}

    stale_links = []
    for ssg in SyncScreenGroup.objects.filter(fk_sync_group=group).select_related('fk_sync_screen'):
        subj = (ssg.settings or {}).get('subject') or (
            (ssg.fk_sync_screen.settings or {}).get('subject') if ssg.fk_sync_screen else None
        )
        if subj and subj not in active_subjects:
            stale_links.append(ssg)
    for ssg in stale_links:
        screen = ssg.fk_sync_screen
        ssg.delete()
        if screen and not SyncScreenGroup.objects.filter(fk_sync_screen=screen).exists():
            SyncObjectStatus.objects.filter(fk_sync_screen=screen).delete()
            SyncScreenOrg.objects.filter(fk_sync_screen=screen).delete()
            screen.delete()

    GenericModelFactory.register_models(registrations)
    return group, len(registrations)


# Auto-register when loaded by `python manage.py register_sync_screen`
if len(sys.argv) >= 2 and sys.argv[1] in ('register_sync_screen', 'register_sync_screen1', 'register_sync_screen2'):
    register_control_sync_factories()
