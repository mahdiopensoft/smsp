import time
import requests
from django.conf import settings
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from OpenSoftCoreV41.gate_sync.lib.config import sync_config
from OpenSoftCoreV41.gate_sync.lib.utils import make_factory_class
from OpenSoftCoreV41.gate_sync.models import SyncGroup, SyncLog, SyncScreenGroup
from sync.factories.control_sync import (
    CONTROL_SYNC_GROUP_NAME,
    register_control_sync_factories,
)


class ControlGateSyncMVS(viewsets.ViewSet):
    """
    واجهة إدارة وتشغيل المزامنة الشبكية المباشرة بين بنك الأسئلة (SMSP) ونظام الكنترول (Control)
    عبر محرك OpenSoftCoreV41.gate_sync (بدون ملفات JSON أو Excel).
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
            screens.append({
                'id': ssg.fk_sync_screen_id,
                'order': ssg.order,
                'subject': cfg.get('subject'),
                'label': cfg.get('label') or cfg.get('subject'),
                'remote_prefix_url': cfg.get('remote_prefix_url'),
                'can_pull': bool(cfg.get('can_pull', True)),
            })

        recent_logs = list(
            SyncLog.objects.filter(is_deleted=False)
            .order_by('-started_at')[:25]
            .values(
                'id', 'system_id', 'direction', 'operation', 'subject',
                'status', 'records_created', 'records_updated', 'records_failed',
                'error_message', 'started_at', 'completed_at', 'duration_ms',
            )
        )
        return Response({
            'success': True,
            'data': {
                'group': {
                    'id': group.id,
                    'name_ar': group.name_ar,
                    'name_en': group.name_en,
                    'server_url': group.server_url or getattr(settings, 'CONTROL_BACKEND_URL', ''),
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
        server_url = (request.data.get('server_url') or '').strip() or None
        group, count = register_control_sync_factories(server_url=server_url)
        return Response({
            'success': True,
            'message': f'تم تسجيل وتحديث {count} شاشة مزامنة بنجاح',
            'data': {
                'group_id': group.id,
                'server_url': group.server_url,
                'screens_count': count,
            },
        })

    @action(detail=False, methods=['post'], url_path='update-server-url')
    def update_server_url(self, request):
        server_url = (request.data.get('server_url') or '').strip().rstrip('/')
        if not server_url:
            return Response({'success': False, 'message': 'يرجى إدخال عنوان سيرفر الكنترول'}, status=400)
        group = self._get_or_create_group()
        group.server_url = server_url
        group.save(update_fields=['server_url'])
        return Response({
            'success': True,
            'message': 'تم حفظ عنوان سيرفر الكنترول بنجاح',
            'data': {'group_id': group.id, 'server_url': group.server_url},
        })

    @action(detail=False, methods=['post'], url_path='test-connection')
    def test_connection(self, request):
        group = self._get_or_create_group()
        target_url = (request.data.get('server_url') or group.server_url or getattr(settings, 'CONTROL_BACKEND_URL', '')).strip().rstrip('/')
        if not target_url:
            return Response({'success': False, 'message': 'عنوان سيرفر الكنترول غير مضبوط'}, status=400)

        probe_url = f"{target_url}/system-management/year-of-study/sync/export/"
        headers = sync_config.get_auth_headers(payload={'system_id': sync_config.SYSTEM_ID})
        from OpenSoftCoreV41.common.models.Branch import Organization
        org = getattr(request.user, 'fk_organization', None)
        org_ex_id = str(org.ex_id) if (org and getattr(org, 'ex_id', None)) else None
        if not org_ex_id:
            first_org = Organization.objects.filter(is_deleted=False, ex_id__isnull=False).order_by('company_level', 'id').first()
            org_ex_id = str(first_org.ex_id) if first_org else ''
        t0 = time.time()
        try:
            params = {'limit': 1}
            if org_ex_id:
                params['org'] = org_ex_id
            resp = requests.get(probe_url, params=params, headers=headers, timeout=10)
            elapsed_ms = int((time.time() - t0) * 1000)
            if resp.status_code == 200:
                body = resp.json()
                return Response({
                    'success': True,
                    'message': f'تم الاتصال بسيرفر الكنترول بنجاح ({elapsed_ms}ms)',
                    'data': {
                        'reachable': True,
                        'status_code': resp.status_code,
                        'elapsed_ms': elapsed_ms,
                        'probe_url': probe_url,
                        'records_preview': len(body.get('data', [])) if isinstance(body, dict) else 0,
                    },
                })
            return Response({
                'success': False,
                'message': f'استجاب السيرفر بحالة HTTP {resp.status_code}: {resp.text[:300]}',
                'data': {
                    'reachable': False,
                    'status_code': resp.status_code,
                    'elapsed_ms': elapsed_ms,
                    'probe_url': probe_url,
                },
            }, status=400)
        except Exception as exc:
            return Response({
                'success': False,
                'message': f'تعذر الاتصال بسيرفر الكنترول ({probe_url}): {exc}',
                'data': {'reachable': False, 'probe_url': probe_url},
            }, status=400)

    @action(detail=False, methods=['post'], url_path='pull-all')
    def pull_all(self, request):
        """
        سحب شبكي مباشر ومرتّب لجميع كيانات الكنترول (أو كيانات مختارة) عبر OpenSoftCoreV41.gate_sync.
        """
        group = self._get_or_create_group()
        requested_subjects = request.data.get('subjects')
        year_filter = request.data.get('year_control_id') or request.data.get('fk_year')
        server_override = (request.data.get('server_url') or '').strip().rstrip('/')
        if server_override and server_override != group.server_url:
            group.server_url = server_override
            group.save(update_fields=['server_url'])

        screens_qs = (
            SyncScreenGroup.objects.filter(fk_sync_group=group)
            .select_related('fk_sync_screen')
            .order_by('order', 'id')
        )
        if not screens_qs.exists():
            register_control_sync_factories(server_url=group.server_url)
            screens_qs = (
                SyncScreenGroup.objects.filter(fk_sync_group=group)
                .select_related('fk_sync_screen')
                .order_by('order', 'id')
            )

        results = []
        totals = {'created': 0, 'updated': 0, 'errors': 0}
        t_start = time.time()

        for ssg in screens_qs:
            cfg = dict(ssg.settings or (ssg.fk_sync_screen.settings if ssg.fk_sync_screen else {}) or {})
            subj = cfg.get('subject')
            if requested_subjects and subj not in requested_subjects:
                continue

            cfg['group'] = group.id
            factory = make_factory_class(**cfg)
            factory.request = request
            factory.user = request.user
            if group.server_url:
                factory._sync_server_url = group.server_url

            filters = {}
            if year_filter:
                filters['fk_year'] = year_filter

            step_t0 = time.time()
            res = factory.pull(filters=filters)
            step_ms = int((time.time() - step_t0) * 1000)
            stats = res.get('stats') or {'created': 0, 'updated': 0, 'errors': 0}
            totals['created'] += stats.get('created', 0)
            totals['updated'] += stats.get('updated', 0)
            totals['errors'] += stats.get('errors', 0)
            results.append({
                'order': ssg.order,
                'subject': subj,
                'label': cfg.get('label') or subj,
                'status': res.get('status'),
                'message': res.get('msg'),
                'stats': stats,
                'duration_ms': step_ms,
            })

        return Response({
            'success': totals['errors'] == 0 and all(r['status'] == 'success' for r in results),
            'message': f"اكتملت المزامنة الشبكية: إنشاء {totals['created']}، تحديث {totals['updated']}، أخطاء {totals['errors']}",
            'data': {
                'totals': totals,
                'duration_ms': int((time.time() - t_start) * 1000),
                'steps': results,
            },
        })
