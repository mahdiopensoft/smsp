"""
High-performance batch context builder for `ExamListSerializer` (used by ExamArchiveMVS,
Ready Exams Archive, and OMR Print Registry).

Replaces catastrophic `COUNT(DISTINCT versions__registered_students)` JOINs on the main
queryset (which took 20–40s on 250k–500k seated students) and eliminates per-row N+1 queries
by computing all counts & summaries for ONLY the current page's `exam_ids` in ~5 tiny queries.
"""
from __future__ import annotations

from collections import defaultdict
from typing import Any

from django.db.models import Count

from exams.models.ExamDistribution import ExamDistribution
from exams.models.ExamModelRegionAssignment import ExamModelRegionAssignment
from exams.models.ExamQuestionOrder import ExamQuestionOrder
from exams.models.ExamTargetScope import ExamTargetScope
from exams.models.ExamVersion import ExamVersion
from exams.models.StudentExamRegistration import StudentExamRegistration

ACTIVE_DISTRIBUTION_STATUSES = ('scheduled', 'dispatched', 'accessible', 'in_progress')


def build_exam_list_batch_context(exam_ids: list[int], include_print_status: bool = True) -> dict[str, Any]:
    """Build batched lookup maps for a single page of exams (typically 10–25 IDs)."""
    if not exam_ids:
        return {}

    # 1. All active versions for the page exams (1 tiny query)
    versions_list_map: dict[int, list[dict[str, Any]]] = defaultdict(list)
    version_to_exam: dict[int, int] = {}
    first_version_by_exam: dict[int, int] = {}

    v_rows = (
        ExamVersion.objects.filter(exam_id__in=exam_ids, is_deleted=False)
        .order_by('sequence_order', 'versionCode', 'id')
        .values('id', 'exam_id', 'versionCode', 'sequence_order', 'display_label', 'key_status')
    )
    for v in v_rows:
        eid = v['exam_id']
        vid = v['id']
        version_to_exam[vid] = eid
        first_version_by_exam.setdefault(eid, vid)
        versions_list_map[eid].append({
            'id': vid,
            'versionCode': v['versionCode'],
            'sequence_order': v['sequence_order'] or 1,
            'display_label': v['display_label'] or v['versionCode'],
            'key_status': v['key_status'] or 'DRAFT',
        })

    versions_count_map = {eid: len(versions_list_map.get(eid, ())) for eid in exam_ids}

    # 2. Questions count from ONLY each exam's first version (1 tiny query)
    questions_count_map: dict[int, int] = {eid: 0 for eid in exam_ids}
    first_vids = list(first_version_by_exam.values())
    if first_vids:
        q_counts = (
            ExamQuestionOrder.objects.filter(examVersion_id__in=first_vids, is_deleted=False)
            .values('examVersion_id')
            .annotate(cnt=Count('id'))
        )
        vid_to_qcnt = {row['examVersion_id']: row['cnt'] for row in q_counts}
        for eid, fvid in first_version_by_exam.items():
            questions_count_map[eid] = vid_to_qcnt.get(fvid, 0)

    # 3. Seated students count via index-only scan on examVersion_id (NO JOIN to ExamVersion!)
    students_count_map: dict[int, int] = {eid: 0 for eid in exam_ids}
    all_page_vids = list(version_to_exam.keys())
    if all_page_vids:
        reg_counts = (
            StudentExamRegistration.objects.filter(examVersion_id__in=all_page_vids, is_deleted=False)
            .values('examVersion_id')
            .annotate(cnt=Count('id'))
        )
        for row in reg_counts:
            eid = version_to_exam.get(row['examVersion_id'])
            if eid is not None:
                students_count_map[eid] += int(row['cnt'] or 0)

    # 4. Latest active distribution per exam (1 tiny query)
    active_dist_map: dict[int, dict[str, Any] | None] = {eid: None for eid in exam_ids}
    dists = (
        ExamDistribution.objects.filter(
            exam_id__in=exam_ids,
            is_deleted=False,
            status__in=ACTIVE_DISTRIBUTION_STATUSES,
        )
        .order_by('exam_id', '-created_at')
    )
    for dist in dists:
        if active_dist_map.get(dist.exam_id) is None:
            active_dist_map[dist.exam_id] = {
                'id': dist.id,
                'title': dist.title,
                'status': dist.status,
                'status_display': dist.get_status_display(),
                'created_at': dist.created_at.isoformat() if dist.created_at else None,
            }

    # 5. Target scopes & model region assignments (2 tiny queries, eliminating per-row N+1s)
    target_scopes_map: dict[int, list] = {eid: [] for eid in exam_ids}
    for ts in ExamTargetScope.objects.filter(exam_id__in=exam_ids, is_deleted=False).select_related(
        'country', 'governorate', 'directorate', 'region', 'organization'
    ):
        target_scopes_map[ts.exam_id].append(ts)

    region_assign_map: dict[int, list] = {eid: [] for eid in exam_ids}
    for ra in ExamModelRegionAssignment.objects.filter(exam_id__in=exam_ids, is_deleted=False):
        region_assign_map[ra.exam_id].append(ra)

    ctx: dict[str, Any] = {
        '_versions_list_map': dict(versions_list_map),
        '_versions_count_map': versions_count_map,
        '_questions_count_map': questions_count_map,
        '_students_count_map': students_count_map,
        '_active_dist_map': active_dist_map,
        '_target_scopes_map': target_scopes_map,
        '_region_assign_map': region_assign_map,
    }
    if include_print_status:
        from exams.services.printing.print_status_service import build_exam_print_status_map
        ctx['_print_status_map'] = build_exam_print_status_map(exam_ids)
    return ctx
