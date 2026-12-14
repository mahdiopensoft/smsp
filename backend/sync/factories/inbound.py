"""
Gate Sync Core Inbound Factories for SMSP (Pure Receiver).

All standard SMSP screens use `BaseInboundFactory(GenericModelFactory)`, which
delegates 100% of validation, relation resolution (`RelationMapType` via `ex_id`),
and persistence (`update_or_create_local`) to `OpenSoftCoreV41.gate_sync`'s
`GenericModelFactory` while resolving dotted `inbound_serializer_class` strings
loaded from `SyncScreen.settings` and bypassing redundant per-row cross-DB audit
writes during bulk sync imports (`SyncLog` already audits every batch).

Only 3 narrow subclasses override `save()` for genuine database uniqueness
constraints in Control data.
"""
from __future__ import annotations

import re
import threading
from contextlib import contextmanager
from typing import Any, Dict, Optional

from django.utils.module_loading import import_string
from OpenSoftCoreV41.common.models.Branch import Organization
from OpenSoftCoreV41.common.models.Country import Country
from OpenSoftCoreV41.common.models.Directorate import Directorate
from OpenSoftCoreV41.common.models.Governorate import Governorate
from OpenSoftCoreV41.common.models.Region import Region
from OpenSoftCoreV41.gate_sync.lib.factory_types import GenericModelFactory

from academic.models import (
    SchoolClassTrack,
    Student,
    StudentSeatAssignment,
    StudentSubjectEnrollment,
)

_AR_NORM_MAP = str.maketrans({'أ': 'ا', 'إ': 'ا', 'آ': 'ا', 'ة': 'ه', 'ى': 'ي'})


def _norm_ar(text: Any) -> str:
    if not text:
        return ''
    return re.sub(r'\s+', ' ', str(text).strip()).translate(_AR_NORM_MAP).lower()


def _find_geo_by_code_or_name(
    model_cls,
    code: Any = None,
    name_ar: Any = None,
    parent_filter: Optional[Dict[str, Any]] = None,
    extra_name_field: Optional[str] = None,
    allow_unscoped_name_scan: bool = True,
    using: str = 'default',
):
    """Match pre-seeded JSON geography rows by code, exact name_ar, or normalized Arabic name."""
    code_str = str(code).strip() if code not in (None, '') else ''
    name_str = str(name_ar).strip() if name_ar not in (None, '') else ''
    if not code_str and not name_str:
        return None

    base_qs = model_cls.objects.using(using).filter(is_deleted=False)
    candidate_querysets = [base_qs.filter(**parent_filter), base_qs] if parent_filter else [base_qs]

    for idx, qs in enumerate(candidate_querysets):
        is_scoped = bool(parent_filter and idx == 0)
        if code_str:
            obj = qs.filter(code__iexact=code_str).first()
            if obj is not None:
                return obj
        if name_str:
            obj = qs.filter(name_ar__iexact=name_str).first()
            if obj is not None:
                return obj
            if extra_name_field:
                obj = qs.filter(**{f'{extra_name_field}__iexact': name_str}).first()
                if obj is not None:
                    return obj
            if is_scoped or allow_unscoped_name_scan:
                target_norm = _norm_ar(name_str)
                fields = ('id', 'name_ar', extra_name_field) if extra_name_field else ('id', 'name_ar')
                for row in qs.values(*fields):
                    if _norm_ar(row.get('name_ar')) == target_norm or (
                        extra_name_field and _norm_ar(row.get(extra_name_field)) == target_norm
                    ):
                        return qs.filter(id=row['id']).first()
    return None


def _resolve_geo_fallbacks(model_class, raw_data: Dict[str, Any], resolved: Dict[str, Any], using: str = 'default'):
    """Fallback geo FK lookup when Country/Governorate/Directorate/Region are JSON-seeded with differing ex_id."""
    if not isinstance(raw_data, dict):
        return
    if model_class is Organization:
        if resolved.get('fk_country') is None:
            country = _find_geo_by_code_or_name(
                Country,
                code=raw_data.get('country_code'),
                name_ar=raw_data.get('country_name_ar'),
                extra_name_field='nationality_name_ar',
                using=using,
            )
            if country is not None:
                resolved['fk_country'] = country
        if resolved.get('fk_governorate') is None:
            parent = {'fk_country': resolved['fk_country']} if resolved.get('fk_country') else None
            gov = _find_geo_by_code_or_name(
                Governorate,
                code=raw_data.get('governorate_code'),
                name_ar=raw_data.get('governorate_name_ar'),
                parent_filter=parent,
                using=using,
            )
            if gov is not None:
                resolved['fk_governorate'] = gov
        if resolved.get('fk_directorate') is None:
            parent = {'fk_governorate': resolved['fk_governorate']} if resolved.get('fk_governorate') else None
            dir_obj = _find_geo_by_code_or_name(
                Directorate,
                code=raw_data.get('directorate_code'),
                name_ar=raw_data.get('directorate_name_ar'),
                parent_filter=parent,
                using=using,
            )
            if dir_obj is not None:
                resolved['fk_directorate'] = dir_obj
        if resolved.get('fk_region') is None:
            parent = {'fk_directorate': resolved['fk_directorate']} if resolved.get('fk_directorate') else None
            region = _find_geo_by_code_or_name(
                Region,
                code=raw_data.get('region_code'),
                name_ar=raw_data.get('region_name_ar'),
                parent_filter=parent,
                allow_unscoped_name_scan=False,
                using=using,
            )
            if region is not None:
                resolved['fk_region'] = region
    elif model_class is Student:
        if resolved.get('country') is None:
            country = _find_geo_by_code_or_name(
                Country,
                code=raw_data.get('country_code'),
                name_ar=raw_data.get('country_name_ar'),
                extra_name_field='nationality_name_ar',
                using=using,
            )
            if country is not None:
                resolved['country'] = country
        if resolved.get('nationality') is None:
            nationality = _find_geo_by_code_or_name(
                Country,
                code=raw_data.get('nationality_code'),
                name_ar=raw_data.get('nationality_name_ar'),
                extra_name_field='nationality_name_ar',
                using=using,
            )
            if nationality is not None:
                resolved['nationality'] = nationality
        if resolved.get('governorate') is None:
            if resolved.get('directorate') is not None and getattr(resolved['directorate'], 'fk_governorate_id', None):
                resolved['governorate'] = resolved['directorate'].fk_governorate
            else:
                gov = _find_geo_by_code_or_name(
                    Governorate,
                    code=raw_data.get('governorate_code'),
                    name_ar=raw_data.get('governorate_name_ar'),
                    using=using,
                )
                if gov is not None:
                    resolved['governorate'] = gov
        if resolved.get('directorate') is None:
            parent = {'fk_governorate': resolved['governorate']} if resolved.get('governorate') else None
            dir_obj = _find_geo_by_code_or_name(
                Directorate,
                code=raw_data.get('directorate_code'),
                name_ar=raw_data.get('directorate_name_ar'),
                parent_filter=parent,
                using=using,
            )
            if dir_obj is not None:
                resolved['directorate'] = dir_obj
                if resolved.get('governorate') is None and getattr(dir_obj, 'fk_governorate_id', None):
                    resolved['governorate'] = dir_obj.fk_governorate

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
        resolved = super().validate_inbound_data(data, system_id=system_id)
        _resolve_geo_fallbacks(self.model_class, data, resolved, using=self.using or 'default')
        return resolved

    def update_or_create_local(self, *args, **kwargs):
        with _skip_audit_log():
            return super().update_or_create_local(*args, **kwargs)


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
