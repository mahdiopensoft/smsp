from django.contrib.auth import get_user_model
from django.db.models import Count, Max, Q
from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS
from rest_framework.decorators import action
from rest_framework.response import Response

from bank.models.Question import Question
from bank.serializers.Question import QuestionSerializer
from bank.services.question_report_filters import (
    QUESTION_REPORT_SELECT_RELATED,
    apply_question_hierarchy_filters,
    resolve_question_curriculum_labels,
)
from utils.report_pagination import paginate_records, paginated_report_response

User = get_user_model()


class AuthorsReportMVS(AllMVS):
    """
    Dedicated ModelViewSet for Question Authors Performance Report.
    Endpoint: /api/bank/authors-report/
    Used by: AuthorsReportView.vue
    """
    queryset = Question.objects.filter(is_deleted=False, source_origin=Question.SourceOriginChoices.BANK)
    serializer_class = QuestionSerializer

    def list(self, request, *args, **kwargs):
        # Bypass Core AllMVS.get_queryset() so DTO sort_by/search work accurately
        qs, valid = apply_question_hierarchy_filters(self.queryset.all().filter(createdBy__isnull=False), request.query_params)
        if not valid:
            return paginated_report_response([], {'count': 0, 'total': 0, 'num_pages': 1, 'current_page': 1, 'page_size': 20})

        search = (request.query_params.get('search') or '').strip()
        if search:
            qs = qs.filter(
                Q(createdBy__first_name__icontains=search)
                | Q(createdBy__last_name__icontains=search)
                | Q(createdBy__username__icontains=search)
                | Q(createdBy__email__icontains=search)
            )

        author_stats = list(qs.values(
            'createdBy__id', 'createdBy__first_name', 'createdBy__last_name',
            'createdBy__username', 'createdBy__email',
        ).annotate(
            total=Count('id'),
            approved=Count('id', filter=Q(status='معتمد') | Q(status='approved')),
            pending=Count('id', filter=Q(status='قيد المراجعة') | Q(status='مسودة') | Q(status='draft') | Q(status='pending')),
            rejected=Count('id', filter=Q(status='مرفوض') | Q(status='rejected')),
            last_activity=Max('created_at'),
        ).order_by('-total'))

        rows = []
        for item in author_stats:
            user_id = item['createdBy__id']
            full_name = f"{item['createdBy__first_name'] or ''} {item['createdBy__last_name'] or ''}".strip() or item['createdBy__username'] or f"مؤلف #{user_id}"
            total = item['total'] or 0
            approved = item['approved'] or 0
            rows.append({
                'id': user_id,
                'name': full_name,
                'email': item['createdBy__email'] or '',
                'total': total,
                'approved': approved,
                'pending': item['pending'] or 0,
                'rejected': item['rejected'] or 0,
                'approvalRate': round((approved / total * 100), 1) if total > 0 else 0,
                'lastActivity': item['last_activity'].strftime('%Y-%m-%d') if item['last_activity'] else '—',
                '_last_ts': item['last_activity'].timestamp() if item['last_activity'] else 0,
            })

        sort_by = (request.query_params.get('sort_by') or '').strip()
        if sort_by:
            desc = sort_by.startswith('-')
            key = '_last_ts' if sort_by.lstrip('-') == 'lastActivity' else sort_by.lstrip('-')
            if key in ('name', 'total', 'approved', 'pending', 'rejected', 'approvalRate', '_last_ts'):
                rows.sort(key=lambda r: r.get(key, 0), reverse=desc)

        paginated_rows, pagination_meta = paginate_records(rows, request, default_size=20)
        start_rank = (pagination_meta['current_page'] - 1) * pagination_meta['page_size']

        page_user_ids = [r['id'] for r in paginated_rows]
        sample_by_user = {}
        if page_user_ids:
            for q in qs.filter(createdBy_id__in=page_user_ids).select_related(*QUESTION_REPORT_SELECT_RELATED).order_by('createdBy_id', '-created_at'):
                if q.createdBy_id not in sample_by_user:
                    sample_by_user[q.createdBy_id] = q

        results = []
        for idx, r in enumerate(paginated_rows):
            first_q = sample_by_user.get(r['id'])
            subject_name, _, _, level_name, track_name = resolve_question_curriculum_labels(first_q) if first_q else ('', '', '', '', '')
            academic_info = ' — '.join(x for x in (subject_name, level_name or track_name) if x) or 'عام'
            results.append({
                'id': r['id'],
                'rank': start_rank + idx + 1,
                'name': r['name'],
                'email': r['email'],
                'subjectName': subject_name or 'مادة عامة',
                'levelName': level_name or '—',
                'branchName': track_name or '—',
                'academicInfo': academic_info,
                'institutionType': getattr(first_q, 'institution_type', 'school') if first_q else 'school',
                'total': r['total'],
                'approved': r['approved'],
                'pending': r['pending'],
                'rejected': r['rejected'],
                'approvalRate': r['approvalRate'],
                'lastActivity': r['lastActivity'],
            })

        return paginated_report_response(results, pagination_meta)

    @action(detail=False, methods=['get'])
    def stats(self, request):
        """Returns author leaderboard metrics matching active filters."""
        base_qs, valid = apply_question_hierarchy_filters(self.queryset.all(), request.query_params)
        if not valid:
            return Response({'activeAuthors': 0, 'totalAuthoredQuestions': 0, 'averageApprovalRate': 0})
        total_questions = base_qs.count()
        active_authors = base_qs.filter(createdBy__isnull=False).values('createdBy').distinct().count()
        approved_total = base_qs.filter(status__in=['معتمد', 'approved']).count()
        avg_rate = round((approved_total / total_questions) * 100, 1) if total_questions > 0 else 0
        return Response({
            'activeAuthors': active_authors,
            'totalAuthoredQuestions': total_questions,
            'averageApprovalRate': avg_rate,
        })
