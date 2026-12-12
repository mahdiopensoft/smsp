"""
Gate Sync Core Inbound Factories for SMSP (Pure Receiver).

All standard SMSP screens use `BaseInboundFactory(GenericModelFactory)`, which
delegates 100% of validation, relation resolution (`RelationMapType` via `ex_id`),
and persistence (`update_or_create_local`) to `OpenSoftCoreV41.gate_sync`'s
`GenericModelFactory` while resolving dotted `inbound_serializer_class` strings
loaded from `SyncScreen.settings` and bypassing redundant per-row cross-DB audit
writes during bulk sync imports (`SyncLog` already audits every batch).

Only 4 narrow subclasses override `save()` for genuine database uniqueness
constraints in Control data.
"""
from __future__ import annotations

import threading
from contextlib import contextmanager
from typing import Any, Dict, Optional

from django.utils.module_loading import import_string
from OpenSoftCoreV41.common.models.Branch import Organization
from OpenSoftCoreV41.gate_sync.lib.factory_types import GenericModelFactory

from academic.models import (
    SchoolClassTrack,
    StudentSeatAssignment,
    StudentSubjectEnrollment,
)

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
        except Exception:
            pass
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
    """
    Standard GenericModelFactory receiver that resolves dotted
    `inbound_serializer_class` strings stored in `SyncScreen.settings`
    and skips redundant per-row cross-DB audit logging during bulk sync.
    """

    def validate_inbound_data(self, data: Dict[str, Any], system_id: Optional[str] = None) -> Dict[str, Any]:
        if isinstance(self.inbound_serializer_class, str):
            self.inbound_serializer_class = import_string(self.inbound_serializer_class)
        return super().validate_inbound_data(data, system_id=system_id)

    def update_or_create_local(self, *args, **kwargs):
        with _skip_audit_log():
            return super().update_or_create_local(*args, **kwargs)


class RegionInboundFactory(BaseInboundFactory):
    """Avoids IntegrityError on `unique_name_ar_region_no_deleted` when Control has duplicate names."""

    def save(self, remote_id, system_id, target_field, regular_data):
        qs = self.use_all_object_func(self.model_class).using(self.using)
        existing = qs.filter(ex_id=remote_id).first()
        if existing is None and regular_data.get('name_ar') and regular_data.get('fk_directorate'):
            existing = qs.filter(
                name_ar=regular_data['name_ar'],
                fk_directorate=regular_data['fk_directorate'],
                is_deleted=False,
            ).first()
        if existing is not None:
            for k, v in regular_data.items():
                if k not in ('id', 'ex_id'):
                    setattr(existing, k, v)
            existing.save(using=self.using)
            return existing, False
        return super().save(remote_id, system_id, target_field, regular_data)


class OrganizationInboundFactory(BaseInboundFactory):
    """
    Matches organizations strictly by `ex_id` (since `branch_no` is NOT unique
    across levels/schools in Control) and protects root organization (`id=1`)
    from being soft-deleted.
    """

    def save(self, remote_id, system_id, target_field, regular_data):
        qs = self.use_all_object_func(self.model_class).using(self.using)
        existing = qs.filter(ex_id=remote_id).first()
        if existing is not None:
            for k, v in regular_data.items():
                if k == 'id':
                    continue
                if existing.id == 1 and k == 'is_deleted':
                    continue
                setattr(existing, k, v)
            existing.save(using=self.using)
            return existing, False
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
