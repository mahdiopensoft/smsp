"""
Extended Gate Sync Receiver Registrations for SMSP (Grading Systems: 3 Control -> SMSP screens).

Loaded by `sync/factories/default.py` so total registered receivers are the 18 active
SMSP receiver screens (covering the 18 Round-1 + 2 Round-2 Control Push screens,
since Seat & Retake Seat share `StudentSeatAssignmentMVS` and Subject & Retake Subject
share `StudentSubjectEnrollmentMVS`).
"""
from __future__ import annotations

from typing import List

from OpenSoftCoreV41.common.models.Branch import Organization
from OpenSoftCoreV41.gate_sync.lib.factory_types import RegisterModelType, RelationMapType

from academic.models import (
    SchoolMarksDistributionPlan,
    SchoolMarksSystem,
    SchoolTypeOfGrade,
)

from sync.factories.extended_serializers import (
    SchoolMarksDistributionPlanInboundSerializer,
    SchoolMarksSystemInboundSerializer,
    SchoolTypeOfGradeInboundSerializer,
)

BASE_FACTORY = 'sync.factories.default.BaseInboundFactory'


def _fallback_deep_merge_settings(existing, incoming, respect_user_override: bool = True):
    """Fallback deep-merge for older OpenSoftCoreV41 versions without deep_merge_settings."""
    if not isinstance(existing, dict):
        return dict(incoming) if isinstance(incoming, dict) else incoming
    if not isinstance(incoming, dict):
        return dict(existing)
    merged = dict(existing)
    for key, incoming_val in incoming.items():
        existing_val = merged.get(key)
        if isinstance(existing_val, dict) and isinstance(incoming_val, dict):
            if respect_user_override and existing_val.get('user_overridden') is True:
                preserved = dict(incoming_val)
                preserved.update(existing_val)
                if 'available_file_fields' in incoming_val:
                    preserved['available_file_fields'] = incoming_val['available_file_fields']
                merged[key] = preserved
            else:
                merged[key] = _fallback_deep_merge_settings(existing_val, incoming_val, respect_user_override)
        else:
            merged[key] = incoming_val
    return merged


def fast_ensure_sync_screen_registered(factory_obj):
    """Bulk-optimized equivalent of GenericModelFactory.ensure_sync_screen_registered."""
    from OpenSoftCoreV41.gate_sync.lib.screen_adapter import ScreenAdapter
    from OpenSoftCoreV41.gate_sync.lib.utils import (
        configure_screen_adapter,
        get_import_path,
    )
    try:
        from OpenSoftCoreV41.gate_sync.lib.utils import deep_merge_settings
    except ImportError:
        deep_merge_settings = _fallback_deep_merge_settings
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
    if 'relation_mappings' in incoming_settings:
        merged_screen_settings['relation_mappings'] = incoming_settings['relation_mappings']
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
    if 'relation_mappings' in incoming_settings:
        merged_group_settings['relation_mappings'] = incoming_settings['relation_mappings']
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
    """Return the 3 grading-system receiver registrations ordered by dependency priority."""
    return [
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
    ]
