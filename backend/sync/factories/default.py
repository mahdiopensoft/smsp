"""
Default Gate Sync registration module for SMSP (Question Bank — Pure Receiver).

Follows the official Gate Sync Core architecture (`OpenSoftCoreV41.gate_sync`):
- SMSP operates strictly as a Receiver (`IS_SYNC_RECIVER = True`, `can_pull = False`).
- ALL 15 receiver screens (receiving from 17 Control Push screens) use
  `remote_id='ex_id'` (UUID via `ExIdModel`) and resolve EVERY ForeignKey relation
  via `RelationMapType(..., field='ex_id')`.
- Geography tables (`Country`, `Governorate`, `Directorate`, `Region`) are seeded once
  via JSON fixtures rather than synced; `BaseInboundFactory` preserves `ex_id` resolution
  for geo FKs and automatically falls back to `code`/`name_ar` matching if needed.
- Uses `BaseInboundFactory(GenericModelFactory)` by default; custom `factory=` is
  specified ONLY for the 3 narrow constraint-handling subclasses in `sync/factories/inbound.py`.
- Compatible with both `python manage.py register_sync_screen` and
  `python manage.py setup_control_gate_sync`.
"""
from __future__ import annotations

import sys
from typing import List, Optional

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


def get_control_sync_registrations() -> List[RegisterModelType]:
    """Ordered Gate Sync Core receiver registrations for SMSP (`can_pull=False`, 100% `ex_id`)."""
    return [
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
            factory='sync.factories.inbound.OrganizationInboundFactory',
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
            factory='sync.factories.inbound.BaseInboundFactory',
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
            factory='sync.factories.inbound.BaseInboundFactory',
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
            factory='sync.factories.inbound.BaseInboundFactory',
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
            factory='sync.factories.inbound.SchoolClassTrackInboundFactory',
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
            factory='sync.factories.inbound.BaseInboundFactory',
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
            },
            factory='sync.factories.inbound.BaseInboundFactory',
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
            factory='sync.factories.inbound.BaseInboundFactory',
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
            factory='sync.factories.inbound.BaseInboundFactory',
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
            factory='sync.factories.inbound.BaseInboundFactory',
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
            factory='sync.factories.inbound.BaseInboundFactory',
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
            factory='sync.factories.inbound.BaseInboundFactory',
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
            factory='sync.factories.inbound.NaturalKeyFallbackInboundFactory',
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
            factory='sync.factories.inbound.BaseInboundFactory',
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
            factory='sync.factories.inbound.NaturalKeyFallbackInboundFactory',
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


def register_control_sync_factories(server_url: Optional[str] = None):
    """Idempotently register all 15 SMSP Receiver Gate Sync screens and prune removed ones."""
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
