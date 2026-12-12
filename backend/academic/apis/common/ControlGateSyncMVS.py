from django.conf import settings
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from OpenSoftCoreV41.gate_sync.models import SyncGroup, SyncLog, SyncScreenGroup
from sync.factories.default import (
    CONTROL_SYNC_GROUP_NAME,
    register_control_sync_factories,
)


class ControlGateSyncMVS(viewsets.ViewSet):
    """
    واجهة مراقبة وتهيئة استقبال المزامنة الشبكية في بنك الأسئلة (SMSP — Receiver Only).

    وفق المعمارية المعتمدة لـ OpenSoftCoreV41.gate_sync:
    - نظام الكنترول (Sender) هو الجهة الوحيدة التي تنفّذ المزامنة (Push) عبر `/sync/screen-sync`.
    - بنك الأسئلة (Receiver — `IS_SYNC_RECIVER = True`) يستقبل الدفعات الموقّعة بـ HMAC-SHA256
      عبر نقاط `/<prefix>/sync/import/` فقط، ولا يسحب بيانات من الكنترول.
    """
    permission_classes = [IsAuthenticated]

    def _get_or_create_group(self):
        group = SyncGroup.objects.filter(name_en=CONTROL_SYNC_GROUP_NAME, is_deleted=False).first()
        if group is None:
            group, _ = register_control_sync_factories()
        return group

    @action(detail=False, methods=['get'], url_path='status')
    def status(self, request):
        group = self._get_or_create_group()
        screens_qs = (
            SyncScreenGroup.objects.filter(fk_sync_group=group)
            .select_related('fk_sync_screen')
            .order_by('order', 'id')
        )
        screens = []
        for ssg in screens_qs:
            cfg = ssg.settings or (ssg.fk_sync_screen.settings if ssg.fk_sync_screen else {}) or {}
            prefix = (cfg.get('remote_prefix_url') or '').strip('/')
            screens.append({
                'id': ssg.fk_sync_screen_id,
                'order': ssg.order,
                'subject': cfg.get('subject'),
                'label': cfg.get('label') or cfg.get('subject'),
                'import_endpoint': f'/{prefix}/sync/import/' if prefix else '',
                'can_pull': False,
            })

        recent_logs = list(
            SyncLog.objects.filter(is_deleted=False)
            .order_by('-started_at')[:30]
            .values(
                'id', 'system_id', 'direction', 'operation', 'subject',
                'status', 'records_created', 'records_updated', 'records_failed',
                'error_message', 'started_at', 'completed_at', 'duration_ms',
            )
        )
        return Response({
            'success': True,
            'data': {
                'mode': 'receiver_only',
                'is_sync_receiver': bool(getattr(settings, 'IS_SYNC_RECIVER', True)),
                'group': {
                    'id': group.id,
                    'name_ar': group.name_ar,
                    'name_en': group.name_en,
                },
                'system_id': getattr(settings, 'SYNC_SYSTEM_ID', 'smsp-001'),
                'allowed_control_systems': list(getattr(settings, 'SYNC_ALLOWED_SYSTEMS', {}).keys()),
                'screens_count': len(screens),
                'screens': screens,
                'recent_logs': recent_logs,
            },
        })

    @action(detail=False, methods=['post'], url_path='setup-screens')
    def setup_screens(self, request):
        group, count = register_control_sync_factories()
        return Response({
            'success': True,
            'message': f'تم تسجيل وتحديث {count} نقطة استقبال مزامنة (Receiver Only) بنجاح',
            'data': {
                'group_id': group.id,
                'screens_count': count,
            },
        })
