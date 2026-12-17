from django.db.models import Q
from rest_framework.decorators import action
from rest_framework.response import Response

from bank.models.AuditLog import AuditLog


class RequestContextSerializerMixin:
    """
    AllMVS's CustomListRetrieveMixin skips get_serializer_context() whenever
    list/retrieve_serializer_fields is '__all__' or when invoking custom actions.
    Ensure 'request' is always injected into serializer context so approval_summary
    and role-based flags evaluate against the authenticated user.
    """

    def _ensure_serializer_request_context(self, kwargs):
        ctx = dict(kwargs.get('context') or {})
        if 'request' not in ctx:
            ctx['request'] = getattr(self, 'request', None)
        ctx.setdefault('fields', None)
        kwargs['context'] = ctx
        return kwargs

    def get_serializer(self, *args, **kwargs):
        self._ensure_serializer_request_context(kwargs)
        return super().get_serializer(*args, **kwargs)


def serialize_audit_log_entry(entry):
    """Serialize a single AuditLog row for paginated question audit tables."""
    user = getattr(entry, 'user', None)
    user_full = ''
    if user:
        user_full = f"{getattr(user, 'first_name', '') or ''} {getattr(user, 'last_name', '') or ''}".strip() or user.username
    return {
        'id': entry.id,
        'action': entry.action,
        'user_name': user_full or 'النظام',
        'username': user.username if user else 'system',
        'description': entry.description,
        'created_at': entry.created_at.isoformat() if entry.created_at else None,
        'ip_address': entry.ip_address,
    }


def _build_initial_question_audit_fallback(question):
    """Fallback single creation row when a legacy question has no AuditLog rows."""
    if not (getattr(question, 'createdBy_id', None) or getattr(question, 'created_at', None)):
        return None
    creator = getattr(question, 'createdBy', None)
    creator_full = ''
    if creator:
        creator_full = f"{getattr(creator, 'first_name', '') or ''} {getattr(creator, 'last_name', '') or ''}".strip() or creator.username
    is_imp = bool(getattr(question, 'import_session_id', None) or getattr(question, 'status', None) == 'مستورد')
    action_name = AuditLog.ActionChoices.IMPORT if is_imp else AuditLog.ActionChoices.CREATE
    action_desc = (
        f"تم استيراد السؤال #{question.id} من ملف إكسل ({question.questionType})"
        if is_imp
        else f"إنشاء السؤال #{question.id} ({question.questionType})"
    )
    return {
        'id': 'initial',
        'action': action_name,
        'user_name': creator_full or 'مستخدم النظام',
        'username': creator.username if creator else 'system',
        'description': action_desc,
        'created_at': question.created_at.isoformat() if question.created_at else None,
        'ip_address': None,
    }


class QuestionAuditTrailMixin:
    """
    Shared server-side paginated audit-trail action for Question viewsets
    (/api/bank/question-review/{id}/audit-trail/ and /api/bank/questions/{id}/audit-trail/).
    """

    AUDIT_SORT_FIELDS = {
        'created_at': 'created_at',
        '-created_at': '-created_at',
        'action': 'action',
        '-action': '-action',
        'user_name': 'user__first_name',
        '-user_name': '-user__first_name',
        'id': 'id',
        '-id': '-id',
    }

    def _paginated_question_audit_response(self, question, request):
        qs = (
            AuditLog.objects.filter(
                resource_type='Question',
                resource_id=str(question.id),
                is_deleted=False,
            )
            .select_related('user')
        )

        search = (request.query_params.get('search') or '').strip()
        if search:
            qs = qs.filter(
                Q(action__icontains=search)
                | Q(description__icontains=search)
                | Q(user__username__icontains=search)
                | Q(user__first_name__icontains=search)
                | Q(user__last_name__icontains=search)
            )

        sort_by = (request.query_params.get('sort_by') or '').strip()
        order_expr = self.AUDIT_SORT_FIELDS.get(sort_by)
        if order_expr:
            qs = qs.order_by(order_expr, '-id')
        else:
            qs = qs.order_by('-created_at', '-id')

        if not search and not qs.exists():
            fallback_row = _build_initial_question_audit_fallback(question)
            try:
                page_size = max(1, min(100, int(request.query_params.get('page_size') or 10)))
            except (TypeError, ValueError):
                page_size = 10
            results = [fallback_row] if fallback_row else []
            return Response({
                'results': results,
                'pagination': {
                    'count': len(results),
                    'current_page': 1,
                    'num_pages': 1,
                    'page_size': page_size,
                    'links': {'next': None, 'previous': None},
                },
            })

        page = self.paginate_queryset(qs)
        rows = [serialize_audit_log_entry(entry) for entry in (page if page is not None else qs)]
        if page is not None:
            return self.get_paginated_response(rows)

        return Response({
            'results': rows,
            'pagination': {
                'count': len(rows),
                'current_page': 1,
                'num_pages': 1,
                'page_size': max(10, len(rows)),
                'links': {'next': None, 'previous': None},
            },
        })

    def _get_question_for_audit(self, request):
        """
        Look up the target Question through viewset access-scoping without letting
        AllMVS's QuerySetForOrderingAndSearchMVS apply AuditLog's 'search'/'sort_by'
        parameters to the Question model.
        """
        django_req = getattr(request, '_request', request)
        orig_get = getattr(django_req, 'GET', None)
        if orig_get is not None:
            clean_get = orig_get.copy()
            clean_get.pop('search', None)
            clean_get.pop('sort_by', None)
            django_req.GET = clean_get
        try:
            return self.get_object()
        finally:
            if orig_get is not None:
                django_req.GET = orig_get

    @action(detail=True, methods=['get'], url_path='audit-trail')
    def audit_trail(self, request, pk=None):
        """Return server-paginated AuditLog entries for a specific question."""
        question = self._get_question_for_audit(request)
        return self._paginated_question_audit_response(question, request)
