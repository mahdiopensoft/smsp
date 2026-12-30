"""Batch-computed print lifecycle status summary for exams in OMR Print Registry."""

from collections import defaultdict
from django.db.models import Count, Q

from exams.models.DirectPrintJob import DirectPrintJob
from exams.models.ExamPrintEnvelope import ExamPrintEnvelope
from exams.services.printing.print_governance_service import build_governance_flags
from omr.models.OMRPrintOrder import OMRPrintOrder

PRINTED_OR_BEYOND = (
    ExamPrintEnvelope.Status.PRINTED,
    ExamPrintEnvelope.Status.VERIFIED_SEALED,
    ExamPrintEnvelope.Status.DISPATCHED,
    ExamPrintEnvelope.Status.RECEIVED_FOR_GRADING,
    ExamPrintEnvelope.Status.SCANNING,
    ExamPrintEnvelope.Status.SCANNED,
    ExamPrintEnvelope.Status.GRADING,
    ExamPrintEnvelope.Status.GRADED,
    ExamPrintEnvelope.Status.GRADING_APPROVED,
)
SEALED_OR_BEYOND = PRINTED_OR_BEYOND[1:]
DISPATCHED_OR_BEYOND = PRINTED_OR_BEYOND[2:]
RECEIVED_OR_BEYOND = PRINTED_OR_BEYOND[3:]

ACTIVE_JOB_STATUSES = (
    DirectPrintJob.Status.QUEUED,
    DirectPrintJob.Status.RENDERING,
    DirectPrintJob.Status.SPOOLING,
)
FAILED_JOB_STATUSES = (
    DirectPrintJob.Status.FAILED,
    DirectPrintJob.Status.PARTIALLY_FAILED,
)


def _make_payload(
    code,
    label,
    color,
    icon,
    detail='',
    counts=None,
    latest_job=None,
    order_status=None,
):
    c = counts or {}
    return {
        'code': code,
        'label': label,
        'color': color,
        'icon': icon,
        'detail': detail,
        'total_envelopes': c.get('total', 0),
        'printed_envelopes': c.get('printed', 0),
        'printing_envelopes': c.get('printing', 0),
        'sealed_envelopes': c.get('sealed', 0),
        'dispatched_envelopes': c.get('dispatched', 0),
        'received_envelopes': c.get('received', 0),
        'latest_job_status': latest_job['status'] if latest_job else None,
        'print_order_status': order_status,
        'governance': build_governance_flags(code, c),
    }


def _resolve_exam_status(counts, latest_job, order_status):
    total = counts.get('total', 0)
    printed = counts.get('printed', 0)
    printing = counts.get('printing', 0)
    sealed = counts.get('sealed', 0)
    dispatched = counts.get('dispatched', 0)
    received = counts.get('received', 0)
    any_track = counts.get('any_track', 0)
    job_st = latest_job['status'] if latest_job else None

    # 1. Active background print/packaging job
    if job_st in ACTIVE_JOB_STATUSES:
        is_queued = job_st == DirectPrintJob.Status.QUEUED
        done_env = latest_job.get('completed_envelopes', 0)
        tot_env = latest_job.get('total_envelopes') or total
        detail = f'{done_env}/{tot_env} مظروف' if tot_env else ''
        return _make_payload(
            'queued' if is_queued else 'printing',
            'في طابور الطباعة' if is_queued else 'قيد الطباعة',
            'info',
            'mdi-printer-sync',
            detail,
            counts,
            latest_job,
            order_status,
        )

    # 2. Paused job waiting for operator resume
    if job_st == DirectPrintJob.Status.PAUSED_CHECKPOINT:
        done_env = latest_job.get('completed_envelopes', 0)
        tot_env = latest_job.get('total_envelopes') or total
        detail = f'{done_env}/{tot_env} مظروف' if tot_env else ''
        return _make_payload(
            'paused',
            'متوقف مؤقتاً',
            'warning',
            'mdi-pause-circle-outline',
            detail,
            counts,
            latest_job,
            order_status,
        )

    # 3. Envelopes exist: evaluate envelope lifecycle accurately
    if total > 0:
        if printed >= total:
            if received >= total:
                return _make_payload(
                    'received_for_grading',
                    'تم الاستلام للتصحيح',
                    'success',
                    'mdi-package-variant-closed-check',
                    f'{received}/{total} مظروف',
                    counts,
                    latest_job,
                    order_status,
                )
            if dispatched >= total:
                return _make_payload(
                    'dispatched',
                    'تم التسليم للمراكز',
                    'success',
                    'mdi-truck-check-outline',
                    f'{dispatched}/{total} مظروف',
                    counts,
                    latest_job,
                    order_status,
                )
            if sealed >= total:
                return _make_payload(
                    'sealed',
                    'مُغلّف ومختوم',
                    'success',
                    'mdi-seal-variant',
                    f'{sealed}/{total} مظروف',
                    counts,
                    latest_job,
                    order_status,
                )
            extra = f' • {received} مستلم' if received > 0 else ''
            return _make_payload(
                'printed',
                'تمت الطباعة',
                'success',
                'mdi-check-decagram-outline',
                f'{printed}/{total} مظروف{extra}',
                counts,
                latest_job,
                order_status,
            )

        if job_st == DirectPrintJob.Status.AWAITING_CONFIRMATION:
            done_env = latest_job.get('completed_envelopes', 0)
            tot_env = latest_job.get('total_envelopes') or total
            return _make_payload(
                'awaiting_confirmation',
                'بانتظار تأكيد الطباعة',
                'warning',
                'mdi-printer-alert',
                f'{done_env}/{tot_env} مظروف جاهز للتأكيد',
                counts,
                latest_job,
                order_status,
            )

        if job_st in FAILED_JOB_STATUSES:
            return _make_payload(
                'failed',
                'تعثّرت الطباعة',
                'error',
                'mdi-alert-circle-outline',
                f'{printed}/{total} مظروف مطبوع',
                counts,
                latest_job,
                order_status,
            )

        if printed > 0:
            return _make_payload(
                'partially_printed',
                'مطبوع جزئياً',
                'info',
                'mdi-progress-clock',
                f'{printed}/{total} مظروف',
                counts,
                latest_job,
                order_status,
            )

        if printing > 0 or any_track > 0:
            active_cnt = max(printing, any_track)
            return _make_payload(
                'printing',
                'قيد الطباعة',
                'info',
                'mdi-printer-sync',
                f'{active_cnt}/{total} مظروف',
                counts,
                latest_job,
                order_status,
            )

        return _make_payload(
            'ready_to_print',
            'جاهز للطباعة',
            'primary',
            'mdi-printer-outline',
            f'{total} مظروف مُخطّط',
            counts,
            latest_job,
            order_status,
        )

    # 4. No envelopes generated yet — fallback to OMRPrintOrder if present
    if order_status == OMRPrintOrder.Status.COMPLETED:
        return _make_payload(
            'printed',
            'تمت الطباعة',
            'success',
            'mdi-check-decagram-outline',
            'عبر أمر الطباعة',
            counts,
            latest_job,
            order_status,
        )
    if order_status == OMRPrintOrder.Status.PRINTING:
        return _make_payload(
            'printing',
            'قيد الطباعة',
            'info',
            'mdi-printer-sync',
            '',
            counts,
            latest_job,
            order_status,
        )
    if order_status == OMRPrintOrder.Status.FAILED:
        return _make_payload(
            'failed',
            'تعثّرت الطباعة',
            'error',
            'mdi-alert-circle-outline',
            '',
            counts,
            latest_job,
            order_status,
        )
    if order_status == OMRPrintOrder.Status.CANCELLED:
        return _make_payload(
            'cancelled',
            'ملغى',
            'error',
            'mdi-cancel',
            '',
            counts,
            latest_job,
            order_status,
        )
    if order_status == OMRPrintOrder.Status.SCHEDULED:
        return _make_payload(
            'scheduled',
            'مجدول للطباعة',
            'primary',
            'mdi-calendar-clock-outline',
            'لم تُولّد المظاريف بعد',
            counts,
            latest_job,
            order_status,
        )

    return _make_payload(
        'pending',
        'قيد الانتظار',
        'grey',
        'mdi-clock-outline',
        'لم تُولّد المظاريف بعد',
        counts,
        latest_job,
        order_status,
    )


def build_exam_print_status_map(exam_ids):
    """
    Compute print lifecycle status for a batch of exam IDs in 3 lightweight SQL queries
    (zero N+1 queries, safe for nationwide pagination).
    """
    ids = [int(eid) for eid in exam_ids if eid is not None]
    if not ids:
        return {}

    env_rows = (
        ExamPrintEnvelope.objects.filter(exam_id__in=ids, is_deleted=False)
        .values('exam_id')
        .annotate(
            total=Count('id'),
            printing=Count('id', filter=Q(status=ExamPrintEnvelope.Status.PRINTING)),
            printed=Count('id', filter=Q(status__in=PRINTED_OR_BEYOND)),
            sealed=Count('id', filter=Q(status__in=SEALED_OR_BEYOND)),
            dispatched=Count('id', filter=Q(status__in=DISPATCHED_OR_BEYOND)),
            received=Count('id', filter=Q(status__in=RECEIVED_OR_BEYOND)),
            any_track=Count(
                'id',
                filter=Q(questions_printed=True) | Q(omr_printed=True) | Q(label_printed=True),
            ),
        )
    )
    env_map = {row['exam_id']: row for row in env_rows}

    latest_jobs = {}
    job_rows = (
        DirectPrintJob.objects.filter(exam_id__in=ids, is_deleted=False)
        .order_by('exam_id', '-id')
        .values('exam_id', 'status', 'completed_envelopes', 'total_envelopes', 'confirmed_envelopes')
    )
    for row in job_rows:
        eid = row['exam_id']
        if eid not in latest_jobs:
            latest_jobs[eid] = row

    order_map = defaultdict(lambda: None)
    order_rows = (
        OMRPrintOrder.objects.filter(exam_id__in=ids, is_deleted=False)
        .order_by('exam_id', '-id')
        .values('exam_id', 'status')
    )
    for row in order_rows:
        eid = row['exam_id']
        if eid not in order_map:
            order_map[eid] = row['status']

    return {
        eid: _resolve_exam_status(env_map.get(eid) or {}, latest_jobs.get(eid), order_map.get(eid))
        for eid in ids
    }
