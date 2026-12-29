"""Unit & API verification tests for exam print lifecycle status summary."""

import os
import sys
import unittest

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

import django

django.setup()

from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from exams.models.DirectPrintJob import DirectPrintJob
from exams.services.printing.print_status_service import _resolve_exam_status


class ExamPrintStatusSummaryTests(unittest.TestCase):
    def test_state_machine_covers_all_print_lifecycle_statuses(self):
        # 1. Pending (no envelopes, no order)
        st = _resolve_exam_status({}, None, None)
        self.assertEqual(st['code'], 'pending')
        self.assertEqual(st['label'], 'قيد الانتظار')

        # 2. Ready to print (envelopes planned)
        st = _resolve_exam_status({'total': 12}, None, None)
        self.assertEqual(st['code'], 'ready_to_print')
        self.assertEqual(st['label'], 'جاهز للطباعة')

        # 3. Queued job
        st = _resolve_exam_status(
            {'total': 12},
            {'status': DirectPrintJob.Status.QUEUED, 'completed_envelopes': 0, 'total_envelopes': 12},
            None,
        )
        self.assertEqual(st['code'], 'queued')
        self.assertEqual(st['label'], 'في طابور الطباعة')

        # 4. Rendering / actively printing
        st = _resolve_exam_status(
            {'total': 12, 'printing': 12},
            {'status': DirectPrintJob.Status.RENDERING, 'completed_envelopes': 4, 'total_envelopes': 12},
            None,
        )
        self.assertEqual(st['code'], 'printing')
        self.assertEqual(st['label'], 'قيد الطباعة')

        # 5. Paused at checkpoint
        st = _resolve_exam_status(
            {'total': 12, 'printing': 12},
            {'status': DirectPrintJob.Status.PAUSED_CHECKPOINT, 'completed_envelopes': 6, 'total_envelopes': 12},
            None,
        )
        self.assertEqual(st['code'], 'paused')
        self.assertEqual(st['label'], 'متوقف مؤقتاً')

        # 6. Awaiting confirmation (all sent/rendered, envelopes still printing)
        st = _resolve_exam_status(
            {'total': 50, 'printing': 50, 'printed': 0},
            {'status': DirectPrintJob.Status.AWAITING_CONFIRMATION, 'completed_envelopes': 50, 'total_envelopes': 50},
            'printing',
        )
        self.assertEqual(st['code'], 'awaiting_confirmation')
        self.assertEqual(st['label'], 'بانتظار تأكيد الطباعة')

        # 7. Partially printed
        st = _resolve_exam_status({'total': 10, 'printed': 4, 'printing': 2}, None, None)
        self.assertEqual(st['code'], 'partially_printed')
        self.assertEqual(st['label'], 'مطبوع جزئياً')

        # 8. Fully printed (even if an older OMR sub-job was awaiting confirmation)
        st = _resolve_exam_status(
            {'total': 2, 'printed': 2, 'sealed': 1, 'dispatched': 1, 'received': 1},
            {'status': DirectPrintJob.Status.AWAITING_CONFIRMATION, 'completed_envelopes': 1, 'total_envelopes': 1},
            'completed',
        )
        self.assertEqual(st['code'], 'printed')
        self.assertEqual(st['label'], 'تمت الطباعة')

        # 9. Sealed / Dispatched / Received for grading
        self.assertEqual(_resolve_exam_status({'total': 5, 'printed': 5, 'sealed': 5}, None, None)['code'], 'sealed')
        self.assertEqual(
            _resolve_exam_status({'total': 5, 'printed': 5, 'sealed': 5, 'dispatched': 5}, None, None)['code'],
            'dispatched',
        )
        self.assertEqual(
            _resolve_exam_status(
                {'total': 5, 'printed': 5, 'sealed': 5, 'dispatched': 5, 'received': 5}, None, None
            )['code'],
            'received_for_grading',
        )

        # 10. Failed job
        st = _resolve_exam_status(
            {'total': 53, 'printed': 0},
            {'status': DirectPrintJob.Status.FAILED, 'completed_envelopes': 0, 'total_envelopes': 5},
            None,
        )
        self.assertEqual(st['code'], 'failed')
        self.assertEqual(st['label'], 'تعثّرت الطباعة')

    def test_exam_archive_ready_for_print_endpoint_includes_print_status(self):
        user_model = get_user_model()
        user = user_model.objects.filter(is_superuser=True).first() or user_model.objects.first()
        self.assertIsNotNone(user, 'Expected at least one user in database')

        client = APIClient()
        client.force_authenticate(user=user)
        resp = client.get('/api/exams/exam-archive/?page=1&page_size=10&sort_by=-id&hasPagination=true&ready_for_print=true')
        self.assertEqual(resp.status_code, 200)
        results = resp.data.get('results') or (resp.data.get('data') or {}).get('results') or []
        self.assertGreater(len(results), 0, 'Expected at least one ready_for_print exam')
        for row in results:
            ps = row.get('print_status')
            self.assertIsInstance(ps, dict, f"Missing print_status on exam #{row.get('id')}")
            for key in ('code', 'label', 'color', 'icon', 'detail'):
                self.assertIn(key, ps)
            print(f"[LIVE_ROW] Exam #{row['id']} ({row.get('title')}): {ps['code']} -> {ps['label']} ({ps['detail']})")


if __name__ == '__main__':
    unittest.main(verbosity=2)
