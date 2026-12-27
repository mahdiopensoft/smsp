import logging

from django.apps import apps
from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Count, Q
from rest_framework import status
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS
from bank.models.ApprovalWorkflow import QuestionApprovalStage, QuestionApprovalWorkflow
from bank.models.AuditLog import AuditLog
from bank.models.Question import Question
from bank.serializers.ApprovalWorkflow import QuestionApprovalWorkflowSerializer
from bank.services.approval_workflow_service import (
    get_user_display_name,
    is_workflow_admin,
    resolve_workflow_for_context,
)

logger = logging.getLogger(__name__)


def _ensure_scoped_group_for_routes(user, routes_subset, default_name_ar, default_name_en):
    """
    Attach user to an existing active CustomGroup whose granted screens exactly match
    `routes_subset` (e.g. Group 'محكّم علمي' -> {'review-queue'}, Group 'معد اسئلة' ->
    {'question-bank', 'question-bank-new'}). Creates a strictly scoped group if absent.
    This is required because OpenSoftCoreV41's `/screens/systems/all/` resolves accessible
    systems and sidebar screens through the user's CustomGroup -> GroupScreenPermission links.
    """
    User = get_user_model()
    GroupModel = User._meta.get_field('groups').related_model
    Screen = apps.get_model('screens', 'Screen')
    ScreenPermission = apps.get_model('screens', 'ScreenPermission')
    GroupScreenPermission = apps.get_model('screens', 'GroupScreenPermission')

    target_set = set(routes_subset)
    if not target_set:
        return

    # Find an existing active group whose granted screen routes match target_set exactly
    matched_group = None
    active_groups = GroupModel.objects.filter(is_deleted=False, is_active=True).order_by('id')
    for grp in active_groups:
        grp_routes = set(
            GroupScreenPermission.objects.filter(group_id=grp.pk)
            .values_list('fk_screen_permission__fk_screen__route', flat=True)
        )
        if grp_routes == target_set:
            matched_group = grp
            break

    if matched_group is None:
        extra = {}
        for attr in ('fk_organization_id', 'fk_user_type_id'):
            val = getattr(user, attr, None)
            if val is not None and any(f.name == attr.replace('_id', '') for f in GroupModel._meta.fields):
                extra[attr] = val
        matched_group = GroupModel.objects.create(
            name_ar=default_name_ar,
            name_en=default_name_en,
            is_active=True,
            **extra,
        )
        screens = Screen.objects.filter(route__in=target_set, is_deleted=False)
        for sp in ScreenPermission.objects.filter(fk_screen__in=screens):
            GroupScreenPermission.objects.get_or_create(
                group_id=matched_group.pk,
                fk_screen_permission=sp,
            )

    user.groups.add(matched_group)


def grant_screen_access_to_user(user, screen_routes):
    """
    Ensure a non-superuser account has both direct screen permissions AND the scoped
    OpenSoftCoreV41 CustomGroup(s) so `/screens/systems/all/` immediately exposes the
    assigned screens (e.g., review-queue, question-bank, question-bank-new).
    """
    if not user or getattr(user, 'is_superuser', False):
        return
    try:
        Screen = apps.get_model('screens', 'Screen')
        ScreenPermission = apps.get_model('screens', 'ScreenPermission')
        UserScreenPermission = apps.get_model('screens', 'UserScreenPermission')
        UserSystem = apps.get_model('screens', 'UserSystem')
        ScreenSystemUser = apps.get_model('screens', 'ScreenSystemUser')

        routes_set = set(screen_routes or [])
        screens = list(Screen.objects.filter(route__in=routes_set, is_deleted=False))
        for sc in screens:
            if sc.fk_default_system_id:
                UserSystem.objects.get_or_create(
                    user_id=user.pk,
                    fk_system_id=sc.fk_default_system_id,
                    defaults={'order': 1},
                )
                ScreenSystemUser.objects.get_or_create(
                    user_id=user.pk,
                    fk_screen=sc,
                    fk_system_id=sc.fk_default_system_id,
                    defaults={'is_active': True, 'order': sc.order_in_default_system or 1},
                )
            for sp in ScreenPermission.objects.filter(fk_screen=sc):
                UserScreenPermission.objects.get_or_create(
                    user_id=user.pk,
                    fk_screen_permission=sp,
                )

        # Bind strictly scoped OpenSoftCoreV41 CustomGroups matching requested roles
        if 'review-queue' in routes_set:
            _ensure_scoped_group_for_routes(
                user, ['review-queue'], 'محكّم علمي', 'Question Reviewer'
            )
        author_routes = [r for r in ('question-bank', 'question-bank-new') if r in routes_set]
        if author_routes:
            _ensure_scoped_group_for_routes(
                user, author_routes, 'معد اسئلة', 'Question Author'
            )
    except Exception:
        logger.exception(
            "Failed to grant screen access to user %s for routes %s",
            getattr(user, 'pk', None),
            screen_routes,
        )


class ApprovalWorkflowMVS(AllMVS):
    """
    ModelViewSet for configuring Dynamic Multi-Stage Question Approval Workflows & Reviewers.
    Endpoint: /api/bank/approval-workflows/
    Used by: ApprovalWorkflowSettingsView.vue, QuestionNewView.vue, ReviewQueueView.vue
    """

    queryset = QuestionApprovalWorkflow.objects.filter(is_deleted=False).select_related(
        'school_subject',
        'university_subject',
        'institute_subject',
        'created_by',
    )
    serializer_class = QuestionApprovalWorkflowSerializer
    fields_4_search = ['name', 'description']
    enable_actions = [
        'all',
        'select',
        'list',
        'second_list',
        'filter',
        'filter_paginate',
        'create',
        'update',
        'destroy',
        'retrieve',
        'partial_update', 'disactive', 'restore'
    ]

    def get_queryset(self):
        return (
            super()
            .get_queryset()
            .annotate(
                pending_cnt=Count(
                    'questions',
                    filter=Q(
                        questions__status=Question.StatusChoices.PENDING,
                        questions__is_deleted=False,
                    ),
                )
            )
            .order_by('-is_default', '-created_at')
        )

    def _require_admin(self, request):
        if not is_workflow_admin(request.user):
            raise PermissionDenied("إدارة مسارات الاعتماد والمحكّمين مخصصة لمدير النظام / المشرف العام فقط.")

    def _grant_stage_reviewers_access(self, workflow):
        User = get_user_model()
        user_ids = set()
        for st in QuestionApprovalStage.objects.filter(workflow=workflow, is_deleted=False):
            if st.assigned_user_id:
                user_ids.add(st.assigned_user_id)
            if st.backup_user_id:
                user_ids.add(st.backup_user_id)
        for u in User.objects.filter(pk__in=user_ids):
            grant_screen_access_to_user(u, ['review-queue'])

    def create(self, request, *args, **kwargs):
        self._require_admin(request)
        serializer = QuestionApprovalWorkflowSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        workflow = serializer.save()
        self._grant_stage_reviewers_access(workflow)
        AuditLog.objects.create(
            user=request.user,
            action=AuditLog.ActionChoices.CREATE,
            resource_type='QuestionApprovalWorkflow',
            resource_id=str(workflow.id),
            description=f"إنشاء مسار اعتماد جديد: {workflow.name}",
        )
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        self._require_admin(request)
        partial = kwargs.pop('partial', False)
        instance = self.get_object()
        serializer = QuestionApprovalWorkflowSerializer(
            instance, data=request.data, partial=partial, context={'request': request}
        )
        serializer.is_valid(raise_exception=True)
        workflow = serializer.save()
        self._grant_stage_reviewers_access(workflow)
        AuditLog.objects.create(
            user=request.user,
            action=AuditLog.ActionChoices.UPDATE,
            resource_type='QuestionApprovalWorkflow',
            resource_id=str(workflow.id),
            description=f"تحديث مسار الاعتماد: {workflow.name}",
        )
        return Response(serializer.data)

    def partial_update(self, request, *args, **kwargs):
        kwargs['partial'] = True
        return self.update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        self._require_admin(request)
        instance = self.get_object()
        pending_cnt = Question.objects.filter(
            approval_workflow=instance,
            status=Question.StatusChoices.PENDING,
            is_deleted=False,
        ).count()
        if pending_cnt > 0:
            raise ValidationError(
                {
                    'detail': (
                        f"لا يمكن حذف مسار الاعتماد «{instance.name}» لوجود ({pending_cnt}) سؤال قيد المراجعة مرتبط به حالياً."
                    )
                }
            )
        instance.is_deleted = True
        instance.is_active = False
        instance.save(update_fields=['is_deleted', 'is_active'])
        AuditLog.objects.create(
            user=request.user,
            action=AuditLog.ActionChoices.DELETE,
            resource_type='QuestionApprovalWorkflow',
            resource_id=str(instance.id),
            description=f"حذف مسار الاعتماد: {instance.name}",
        )
        return Response({'success': True, 'message': 'تم حذف مسار الاعتماد بنجاح.'})

    @action(detail=False, methods=['get'])
    def resolve(self, request):
        """Return the effective active workflow & ordered stages for a given institution_type & subject."""
        inst_type = request.query_params.get('institution_type') or 'school'
        subject_id = request.query_params.get('subject') or request.query_params.get('subject_id')
        workflow, stages = resolve_workflow_for_context(inst_type, subject_id)
        if not workflow or not stages:
            return Response(
                {
                    'has_workflow': False,
                    'workflow': None,
                    'stages': [],
                }
            )
        return Response(
            {
                'has_workflow': True,
                'workflow': {
                    'id': workflow.id,
                    'name': workflow.name,
                    'institution_type': workflow.institution_type,
                    'institution_type_display': workflow.get_institution_type_display(),
                    'is_default': workflow.is_default,
                    'allow_self_review': workflow.allow_self_review,
                    'stages_count': len(stages),
                },
                'stages': [
                    {
                        'id': st.id,
                        'position': idx + 1,
                        'stage_order': st.stage_order,
                        'name': st.name,
                        'assigned_user_id': st.assigned_user_id,
                        'assigned_user_name': get_user_display_name(st.assigned_user),
                        'require_checklist': st.require_checklist,
                    }
                    for idx, st in enumerate(stages)
                ],
            }
        )

    @action(detail=False, methods=['get'], url_path='eligible-reviewers')
    def eligible_reviewers(self, request):
        """Return active staff/reviewer/author users (excluding student accounts)."""
        User = get_user_model()
        qs = User.objects.filter(is_active=True, is_deleted=False)
        # Exclude student accounts via student_profile relation and std_ username prefix
        if any(f.name == 'student_profile' for f in User._meta.get_fields()):
            qs = qs.filter(student_profile__isnull=True)
        qs = qs.exclude(username__startswith='std_')

        search = (request.query_params.get('search') or '').strip()
        if search:
            qs = qs.filter(
                Q(username__icontains=search)
                | Q(first_name__icontains=search)
                | Q(last_name__icontains=search)
                | Q(email__icontains=search)
            )

        users = qs.order_by('first_name', 'username')[:150]
        results = []
        for u in users:
            full_name = get_user_display_name(u) or u.username
            label = f"{full_name} (@{u.username})" if full_name != u.username else u.username
            results.append(
                {
                    'id': u.id,
                    'username': u.username,
                    'full_name': full_name,
                    'display_label': label,
                    'email': getattr(u, 'email', '') or '',
                    'is_superuser': bool(getattr(u, 'is_superuser', False)),
                    'is_manager': bool(getattr(u, 'is_manager', False)),
                }
            )
        return Response({'results': results})

    @action(detail=False, methods=['post'], url_path='create-reviewer-user')
    def create_reviewer_user(self, request):
        """
        Quick-create a dedicated Reviewer (or Author+Reviewer) user account directly from
        the workflow configuration screen and grant them immediate screen access.
        """
        self._require_admin(request)
        User = get_user_model()

        username = str(request.data.get('username') or '').strip()
        password = str(request.data.get('password') or '').strip()
        first_name = str(request.data.get('first_name') or '').strip()
        last_name = str(request.data.get('last_name') or '').strip()
        email = str(request.data.get('email') or '').strip()
        role_scope = str(request.data.get('role_scope') or 'reviewer').strip()  # reviewer | author | both

        if not username:
            return Response({'message': 'اسم المستخدم مطلوب.'}, status=status.HTTP_400_BAD_REQUEST)
        if len(password) < 4:
            return Response(
                {'message': 'كلمة المرور مطلوبة (4 أحرف على الأقل).'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if User.objects.filter(username__iexact=username).exists():
            return Response(
                {'message': f'اسم المستخدم «{username}» مستخدم مسبقاً.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        with transaction.atomic():
            extra_fields = {}
            for opt_attr in ('fk_organization_id', 'fk_user_type_id'):
                if hasattr(request.user, opt_attr) and getattr(request.user, opt_attr, None):
                    extra_fields[opt_attr] = getattr(request.user, opt_attr)
            if any(f.name == 'is_approved' for f in User._meta.fields):
                extra_fields['is_approved'] = True

            user = User(
                username=username,
                first_name=first_name or username,
                last_name=last_name or '',
                email=email or '',
                is_active=True,
                is_staff=False,
                is_superuser=False,
                **extra_fields,
            )
            user.set_password(password)
            user.save()

            routes = ['review-queue']
            if role_scope in ('author', 'both'):
                routes.extend(['question-bank', 'question-bank-new'])
                if role_scope == 'author':
                    routes = ['question-bank', 'question-bank-new']
            grant_screen_access_to_user(user, routes)

            # Also attach to CustomGroup 1 ONLY if they don't get broad admin screens; UserScreenPermission
            # + ScreenSystemUser already gives clean scoped access.

            AuditLog.objects.create(
                user=request.user,
                action=AuditLog.ActionChoices.CREATE,
                resource_type='User',
                resource_id=str(user.id),
                description=f"إنشاء حساب مستخدم ({role_scope}): {username}",
            )

        full_name = get_user_display_name(user) or user.username
        label = f"{full_name} (@{user.username})" if full_name != user.username else user.username
        return Response(
            {
                'success': True,
                'message': f'تم إنشاء حساب المستخدم «{full_name}» ومنحه الصلاحيات بنجاح.',
                'user': {
                    'id': user.id,
                    'username': user.username,
                    'full_name': full_name,
                    'display_label': label,
                },
            },
            status=status.HTTP_201_CREATED,
        )
