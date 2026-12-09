"""
Base Gate Sync serializers & deterministic UUID helpers for SMSP (Receiver),
following the standard OpenSoftCoreV41.gate_sync pattern (`sync/factories/serializers.py`).
"""
import uuid
from django.conf import settings
from rest_framework import serializers
from OpenSoftCoreV41.gate_sync.lib.serializers import SyncModelSerializer


def get_deterministic_uuid(composite_key: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, str(composite_key)))


class IsDeletedSerializer(SyncModelSerializer):
    source_system = serializers.SerializerMethodField()

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data['source_system'] = self.get_source_system(instance)
        data['is_deleted'] = instance.is_deleted if hasattr(instance, 'is_deleted') else False
        return data

    def get_source_system(self, instance):
        return getattr(settings, 'SYNC_SYSTEM_ID', 'smsp-001')
