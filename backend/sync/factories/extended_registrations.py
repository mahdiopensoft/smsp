"""
Extended Gate Sync Receiver Registrations for SMSP (13 new Control -> SMSP screens).

Loaded by `sync/factories/default.py` so total registered receivers match all
30 Control Push screens (28 SMSP receiver screens, since Seat & Retake Seat
share `StudentSeatAssignmentMVS` and Subject & Retake Subject share
`StudentSubjectEnrollmentMVS`).
"""
from __future__ import annotations

from typing import List

from OpenSoftCoreV41.common.models.Branch import Organization
from OpenSoftCoreV41.gate_sync.lib.factory_types import RegisterModelType, RelationMapType

from academic.models import (
    AcademicYear,
    Estimate,
    ExamCenter,
    Religion,
    SchoolClassSubject,
    SchoolDistribution,
    SchoolMarksDistributionPlan,
    SchoolMarksSystem,
    SchoolResultApproval,
    SchoolSection,
    SchoolTypeOfGrade,
    SpecialCaseType,
    StudentClassification,
    StudentEnrollment,
    StudentSeatAssignment,
    StudentSpecialCaseRecord,
    StudentSubjectEnrollment,
)
from exams.models.ExamSchedule import ExamSchedule
from exams.models.SchoolExamAttendance import SchoolExamAttendance
from exams.models.SchoolExamInfraction import SchoolExamInfraction

from sync.factories.extended_serializers import (
    EstimateInboundSerializer,
    ReligionInboundSerializer,
    SchoolDistributionInboundSerializer,
    SchoolExamAttendanceInboundSerializer,
    SchoolExamInfractionInboundSerializer,
    SchoolMarksDistributionPlanInboundSerializer,
    SchoolMarksSystemInboundSerializer,
    SchoolResultApprovalInboundSerializer,
    SchoolSectionInboundSerializer,
    SchoolTypeOfGradeInboundSerializer,
    SpecialCaseTypeInboundSerializer,
    StudentClassificationInboundSerializer,
    StudentSpecialCaseRecordInboundSerializer,
)

BASE_FACTORY = 'sync.factories.default.BaseInboundFactory'


def fast_ensure_sync_screen_registered(factory_obj):
    """Bulk-optimized equivalent of GenericModelFactory.ensure_sync_screen_registered."""
    from OpenSoftCoreV41.gate_sync.lib.screen_adapter import ScreenAdapter
    from OpenSoftCoreV41.gate_sync.lib.utils import (
        configure_screen_adapter,
        deep_merge_settings,
        get_import_path,
    )
    from OpenSoftCoreV41.gate_sync.models import SyncScreen, SyncScreenGroup, SyncScreenOrg

    if not ScreenAdapter._screen_model:
        configure_screen_adapter()

    parent = None
    if hasattr(factory_obj, 'is_sync_viewset') and not factory_obj.is_sync_viewset:
        viewset = factory_obj.remote_model_name.split('.')[0]
        screen = ScreenAdapter.get_screen(viewset, raise_exception=False)
        parent, _ = SyncScreen.objects.get_or_create(
            fk_screen=screen,
            defaults={'settings': {'subject': viewset}},
        )

    incoming_settings = factory_obj.serialize_setting()
    existing_screen = SyncScreen.objects.filter(
        settings__subject=factory_obj.remote_model_name
    ).first()
    merged_screen_settings = (
        deep_merge_settings(existing_screen.settings, incoming_settings)
        if existing_screen else incoming_settings
    )
    updated_data = {
        'fk_screen': ScreenAdapter.get_screen(factory_obj.remote_model_name, raise_exception=False),
        'fk_parent': parent,
        'main_model': get_import_path(factory_obj.model_class),
        'remote_prefix_url': factory_obj.remote_prefix_url,
        'settings': merged_screen_settings,
    }
    if existing_screen is not None:
        SyncScreen.objects.filter(pk=existing_screen.pk).update(**updated_data)
        sync_screen = existing_screen
        sync_screen.settings = merged_screen_settings
    else:
        sync_screen = SyncScreen.objects.create(**updated_data)

    group = factory_obj.ensure_generate_group(factory_obj.group)
    existing_ssg = SyncScreenGroup.objects.filter(
        fk_sync_screen_id=sync_screen.id,
        fk_sync_group_id=group,
    ).first()
    merged_group_settings = (
        deep_merge_settings(existing_ssg.settings, incoming_settings)
        if existing_ssg else incoming_settings
    )
    SyncScreenGroup.objects.update_or_create(
        fk_sync_screen_id=sync_screen.id,
        fk_sync_group_id=group,
        defaults={'order': factory_obj.priority, 'settings': merged_group_settings},
    )

    org_ex_ids = list(
        Organization.objects.filter(ex_id__isnull=False).values_list('ex_id', flat=True)
    )
    existing_org_ids = set(
        SyncScreenOrg.objects.filter(fk_sync_screen=sync_screen).values_list(
            'fk_sync_org_ex_id', flat=True
        )
    )
    missing = [
        SyncScreenOrg(fk_sync_screen=sync_screen, fk_sync_org_ex_id=eid)
        for eid in org_ex_ids if eid not in existing_org_ids
    ]
    if missing:
        SyncScreenOrg.objects.bulk_create(missing, batch_size=1000, ignore_conflicts=True)


def get_extended_control_sync_registrations(group_name: str) -> List[RegisterModelType]:
    """Return the 13 extended receiver registrations ordered by dependency priority."""
    return [
        # ── Reference Tables (62 - 68) ──────────────────────────────────────
        RegisterModelType(
            subject='ReligionMVS',
            model_class=Religion,
            inbound_serializer_class=ReligionInboundSerializer,
            factory=BASE_FACTORY,
            group=group_name,
            priority=62,
            remote_prefix_url='api/academic/religions',
            viewset='academic.apis.common.ReligionMVS.ReligionMVS',
            can_pull=False,
            create_missing_relations=False,
            remote_id='ex_id',
            label='الديانات',
        ),
        RegisterModelType(
            subject='EstimateMVS',
            model_class=Estimate,
            inbound_serializer_class=EstimateInboundSerializer,
            factory=BASE_FACTORY,
            group=group_name,
            priority=64,
            remote_prefix_url='api/academic/estimates',
            viewset='academic.apis.schools.EstimateMVS.EstimateMVS',
            can_pull=False,
            create_missing_relations=False,
            remote_id='ex_id',
            label='التقديرات',
        ),
        RegisterModelType(
            subject='StudentClassificationMVS',
            model_class=StudentClassification,
            inbound_serializer_class=StudentClassificationInboundSerializer,
            factory=BASE_FACTORY,
            group=group_name,
            priority=66,
            remote_prefix_url='api/academic/student-classifications',
            viewset='academic.apis.common.StudentClassificationMVS.StudentClassificationMVS',
            can_pull=False,
            create_missing_relations=False,
            remote_id='ex_id',
            label='تصنيفات الطلاب',
        ),
        RegisterModelType(
            subject='SchoolSectionMVS',
            model_class=SchoolSection,
            inbound_serializer_class=SchoolSectionInboundSerializer,
            relation_mappings={
                'organization_ex_id': RelationMapType(
                    model=Organization, field='ex_id', target_field='organization'
                ),
            },
            factory=BASE_FACTORY,
            group=group_name,
            priority=68,
            remote_prefix_url='api/academic/sections',
            viewset='academic.apis.schools.SchoolSectionMVS.SchoolSectionMVS',
            can_pull=False,
            create_missing_relations=False,
            remote_id='ex_id',
            label='الأقسام والشُعب',
        ),

        # ── Grading Systems & Distribution Plans (102 - 106) ────────────────
        RegisterModelType(
            subject='SchoolTypeOfGradeMVS',
            model_class=SchoolTypeOfGrade,
            inbound_serializer_class=SchoolTypeOfGradeInboundSerializer,
            factory=BASE_FACTORY,
            group=group_name,
            priority=102,
            remote_prefix_url='api/academic/grade-types',
            viewset='academic.apis.schools.SchoolTypeOfGradeMVS.SchoolTypeOfGradeMVS',
            can_pull=False,
            create_missing_relations=False,
            remote_id='ex_id',
            label='أنواع الدرجات',
        ),
        RegisterModelType(
            subject='SchoolMarksSystemMVS',
            model_class=SchoolMarksSystem,
            inbound_serializer_class=SchoolMarksSystemInboundSerializer,
            factory=BASE_FACTORY,
            group=group_name,
            priority=104,
            remote_prefix_url='api/academic/marks-systems',
            viewset='academic.apis.schools.SchoolMarksSystemMVS.SchoolMarksSystemMVS',
            can_pull=False,
            create_missing_relations=False,
            remote_id='ex_id',
            label='أنظمة توزيع الدرجات',
        ),
        RegisterModelType(
            subject='SchoolMarksDistributionPlanMVS',
            model_class=SchoolMarksDistributionPlan,
            inbound_serializer_class=SchoolMarksDistributionPlanInboundSerializer,
            relation_mappings={
                'marks_system_ex_id': RelationMapType(
                    model=SchoolMarksSystem, field='ex_id', target_field='fk_marks_system'
                ),
                'type_of_grade_ex_id': RelationMapType(
                    model=SchoolTypeOfGrade, field='ex_id', target_field='fk_type_of_grade'
                ),
            },
            factory=BASE_FACTORY,
            group=group_name,
            priority=106,
            remote_prefix_url='api/academic/marks-distribution-plans',
            viewset='academic.apis.schools.SchoolMarksDistributionPlanMVS.SchoolMarksDistributionPlanMVS',
            can_pull=False,
            create_missing_relations=False,
            remote_id='ex_id',
            label='خطط توزيع الدرجات',
        ),

        # ── Special Case Types & School Distribution (120, 145) ─────────────
        RegisterModelType(
            subject='SpecialCaseTypeMVS',
            model_class=SpecialCaseType,
            inbound_serializer_class=SpecialCaseTypeInboundSerializer,
            factory=BASE_FACTORY,
            group=group_name,
            priority=120,
            remote_prefix_url='api/exams/special-case-types',
            viewset='academic.apis.schools.SpecialCaseTypeMVS.SpecialCaseTypeMVS',
            can_pull=False,
            create_missing_relations=False,
            remote_id='ex_id',
            label='أنواع الحالات الخاصة',
        ),
        RegisterModelType(
            subject='SchoolDistributionMVS',
            model_class=SchoolDistribution,
            inbound_serializer_class=SchoolDistributionInboundSerializer,
            relation_mappings={
                'year_ex_id': RelationMapType(
                    model=AcademicYear, field='ex_id', target_field='academic_year'
                ),
                'exam_center_ex_id': RelationMapType(
                    model=ExamCenter, field='ex_id', target_field='exam_center'
                ),
                'organization_ex_id': RelationMapType(
                    model=Organization, field='ex_id', target_field='organization'
                ),
            },
            factory=BASE_FACTORY,
            group=group_name,
            priority=145,
            remote_prefix_url='api/academic/school-distributions',
            viewset='academic.apis.schools.SchoolDistributionMVS.SchoolDistributionMVS',
            can_pull=False,
            create_missing_relations=False,
            remote_id='ex_id',
            label='توزيع المدارس على المراكز',
        ),

        # ── Operational Exam Records (250 - 270) ────────────────────────────
        RegisterModelType(
            subject='SchoolExamAttendanceMVS',
            model_class=SchoolExamAttendance,
            inbound_serializer_class=SchoolExamAttendanceInboundSerializer,
            relation_mappings={
                'exam_schedule_ex_id': RelationMapType(
                    model=ExamSchedule, field='ex_id', target_field='exam_schedule'
                ),
                'seat_assignment_ex_id': RelationMapType(
                    model=StudentSeatAssignment, field='ex_id', target_field='seat_assignment'
                ),
            },
            factory=BASE_FACTORY,
            group=group_name,
            priority=250,
            remote_prefix_url='api/exams/exam-student-attendances',
            viewset='exams.apis.SchoolExamAttendanceMVS.SchoolExamAttendanceMVS',
            can_pull=False,
            create_missing_relations=False,
            remote_id='ex_id',
            label='حضور وغياب الطلاب في الامتحان',
        ),
        RegisterModelType(
            subject='StudentSpecialCaseRecordMVS',
            model_class=StudentSpecialCaseRecord,
            inbound_serializer_class=StudentSpecialCaseRecordInboundSerializer,
            relation_mappings={
                'enrollment_ex_id': RelationMapType(
                    model=StudentEnrollment, field='ex_id', target_field='enrollment'
                ),
                'class_subject_ex_id': RelationMapType(
                    model=SchoolClassSubject, field='ex_id', target_field='class_subject'
                ),
                'year_ex_id': RelationMapType(
                    model=AcademicYear, field='ex_id', target_field='academic_year'
                ),
                'special_case_type_ex_id': RelationMapType(
                    model=SpecialCaseType, field='ex_id', target_field='case_type'
                ),
            },
            factory=BASE_FACTORY,
            group=group_name,
            priority=255,
            remote_prefix_url='api/exams/student-special-cases',
            viewset='academic.apis.schools.StudentSpecialCaseRecordMVS.StudentSpecialCaseRecordMVS',
            can_pull=False,
            create_missing_relations=False,
            remote_id='ex_id',
            label='الحالات الخاصة للطلاب',
        ),
        RegisterModelType(
            subject='SchoolExamInfractionMVS',
            model_class=SchoolExamInfraction,
            inbound_serializer_class=SchoolExamInfractionInboundSerializer,
            relation_mappings={
                'student_subject_ex_id': RelationMapType(
                    model=StudentSubjectEnrollment,
                    field='ex_id',
                    target_field='student_subject_enrollment',
                ),
            },
            factory=BASE_FACTORY,
            group=group_name,
            priority=260,
            remote_prefix_url='api/exams/exam-infractions',
            viewset='exams.apis.SchoolExamInfractionMVS.SchoolExamInfractionMVS',
            can_pull=False,
            create_missing_relations=False,
            remote_id='ex_id',
            label='المخالفات الامتحانية',
        ),
        RegisterModelType(
            subject='SchoolResultApprovalMVS',
            model_class=SchoolResultApproval,
            inbound_serializer_class=SchoolResultApprovalInboundSerializer,
            relation_mappings={
                'organization_ex_id': RelationMapType(
                    model=Organization, field='ex_id', target_field='organization'
                ),
                'year_ex_id': RelationMapType(
                    model=AcademicYear, field='ex_id', target_field='academic_year'
                ),
            },
            factory=BASE_FACTORY,
            group=group_name,
            priority=270,
            remote_prefix_url='api/exams/result-approvals',
            viewset='academic.apis.schools.SchoolResultApprovalMVS.SchoolResultApprovalMVS',
            can_pull=False,
            create_missing_relations=False,
            remote_id='ex_id',
            label='اعتماد النتائج',
        ),
    ]
