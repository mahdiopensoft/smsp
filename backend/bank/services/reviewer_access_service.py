import logging

from django.apps import apps
from django.contrib.auth import get_user_model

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
