"""Idempotent seeder for Report Configuration (تهيئة التقارير) screens under System 8."""
from __future__ import annotations

from django.apps import apps
from django.db import router, transaction
from OpenSoftCoreV41.screens.models.screen import Screen

SETTINGS_SYSTEM_ID = 8
REPORT_CONFIG_FOLDER_ORDER = 6

REPORT_CONFIG_CHILDREN = [
    {
        "route": "header-footer",
        "path": "header-footer",
        "component": "HeaderAndFooterView",
        "name_ar": "عرض الرأس والتذييل",
        "name_en": "Header & Footer view",
        "icon": None,
        "order": 1,
        "view": "PrintReportSettingMVS",
        "json_fields": {"fields": [], "main_model": None},
    },
    {
        "route": "initialize-variables",
        "path": "initialize-variables",
        "component": "InitializeVariablesView",
        "name_ar": "تهيئة متغيرات الراس والتذييل",
        "name_en": "Initialize variables",
        "icon": None,
        "order": 2,
        "view": "EnvironmentVariablesRMVS",
        "json_fields": {
            "fields": [
                {"icon": "abjad-arabic", "name": "name_ar", "group": None, "index": 1},
                {"icon": "alpha-e", "name": "name_en", "group": None, "index": 2},
                {"icon": None, "name": "value_ar", "group": None, "index": 3},
                {"icon": None, "name": "value_en", "group": None, "index": 4},
                {"icon": "", "name": "icon_type", "group": None, "index": 5},
                {"icon": None, "name": "name_code", "group": None, "index": 6},
                {"icon": None, "name": "image", "group": None, "index": 7},
            ],
            "main_model": "EnvironmentVariablesR",
        },
    },
]


def _ensure_permissions(screen: Screen, op_types: tuple[int, ...], ref_screen: Screen | None = None) -> None:
    ScreenPermission = apps.get_model("screens", "ScreenPermission")
    GroupScreenPermission = apps.get_model("screens", "GroupScreenPermission")
    UserScreenPermission = apps.get_model("screens", "UserScreenPermission")

    group_ids = set(GroupScreenPermission.objects.values_list("group_id", flat=True).distinct())
    if not group_ids:
        group_ids = {1}

    user_ids = set()
    if ref_screen is not None:
        ref_perm_ids = list(ScreenPermission.objects.filter(fk_screen=ref_screen).values_list("id", flat=True))
        if ref_perm_ids:
            user_ids = set(
                UserScreenPermission.objects.filter(fk_screen_permission_id__in=ref_perm_ids)
                .values_list("user_id", flat=True)
                .distinct()
            )

    for op_type in op_types:
        perm, _ = ScreenPermission.objects.get_or_create(fk_screen=screen, operation_type=op_type)
        for gid in group_ids:
            GroupScreenPermission.objects.get_or_create(
                group_id=gid,
                fk_screen_permission=perm,
                defaults={"is_related": False},
            )
        for uid in user_ids:
            UserScreenPermission.objects.get_or_create(
                user_id=uid,
                fk_screen_permission=perm,
                defaults={"is_related": False},
            )


def sync_report_config_screens() -> tuple[Screen, list[Screen]]:
    """Create/update 'تهيئة التقارير' folder & children under System 8 right after Geographic Hierarchy."""
    db_alias = router.db_for_write(Screen)
    ref_screen = (
        Screen.objects.filter(route="academic-years", is_deleted=False).first()
        or Screen.objects.filter(id=41, is_deleted=False).first()
        or Screen.objects.filter(fk_default_system_id=SETTINGS_SYSTEM_ID, is_deleted=False).first()
    )

    with transaction.atomic(using=db_alias):
        # Keep «إدارة الشاشات» cleanly ordered below «تهيئة التقارير» (order 7)
        Screen.objects.filter(
            fk_default_system_id=SETTINGS_SYSTEM_ID,
            fk_parent_screen__isnull=True,
            route="screen-view",
            is_deleted=False,
            order_in_default_system__lte=REPORT_CONFIG_FOLDER_ORDER,
        ).update(order_in_default_system=REPORT_CONFIG_FOLDER_ORDER + 1)

        folder = (
            Screen.objects.filter(screen_type=3, name_ar="تهيئة التقارير", is_deleted=False).first()
            or Screen.objects.filter(screen_type=3, name_en="Report Configuration", is_deleted=False).first()
        )
        if folder is None:
            folder = Screen(name_ar="تهيئة التقارير", screen_type=3)

        folder.name_ar = "تهيئة التقارير"
        folder.name_en = "Report Configuration"
        folder.route = None
        folder.component = None
        folder.path = None
        folder.back_end_link = None
        folder.screen_type = 3
        folder.is_report = False
        folder.icon = "file-cog-outline"
        folder.type_of_screen = 3
        folder.fk_parent_screen = None
        folder.fk_default_system_id = SETTINGS_SYSTEM_ID
        folder.order_in_default_system = REPORT_CONFIG_FOLDER_ORDER
        folder.view = None
        folder.json_fields = {"fields": [], "main_model": None}
        folder.has_sync_push = True
        folder.has_sync_pull = True
        folder.is_active = True
        folder.is_deleted = False
        folder.type_of_main_system = "access-login-role-unified-educational-platform"
        folder.company_level = 20
        for k, v in (
            ("for_admin", True),
            ("for_ministry", True),
            ("for_governorate", True),
            ("for_directorate", True),
            ("for_company", True),
            ("for_college", True),
            ("for_region", False),
        ):
            if hasattr(folder, k):
                setattr(folder, k, v)
        folder.save()
        _ensure_permissions(folder, (1,), ref_screen=ref_screen)

        children: list[Screen] = []
        for cfg in REPORT_CONFIG_CHILDREN:
            sc = (
                Screen.objects.filter(route=cfg["route"], is_deleted=False).first()
                or Screen.objects.filter(component=cfg["component"], is_deleted=False).first()
                or Screen.objects.filter(view=cfg["view"], is_deleted=False).first()
            )
            if sc is None:
                sc = Screen(route=cfg["route"])

            sc.name_ar = cfg["name_ar"]
            sc.name_en = cfg["name_en"]
            sc.route = cfg["route"]
            sc.path = cfg["path"]
            sc.component = cfg["component"]
            sc.back_end_link = None
            sc.screen_type = 1
            sc.is_report = False
            sc.icon = cfg["icon"]
            sc.type_of_screen = 3
            sc.fk_parent_screen = folder
            sc.fk_default_system_id = SETTINGS_SYSTEM_ID
            sc.order_in_default_system = cfg["order"]
            sc.view = cfg["view"]
            sc.json_fields = cfg["json_fields"]
            sc.has_sync_push = False
            sc.has_sync_pull = False
            sc.is_active = True
            sc.is_deleted = False
            sc.type_of_main_system = "access-login-role-unified-educational-platform"
            sc.company_level = 20
            for k, v in (
                ("for_admin", True),
                ("for_ministry", True),
                ("for_governorate", False),
                ("for_directorate", False),
                ("for_company", True),
                ("for_college", True),
                ("for_region", False),
            ):
                if hasattr(sc, k):
                    setattr(sc, k, v)
            sc.save()
            _ensure_permissions(sc, (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 15, 16), ref_screen=ref_screen)
            children.append(sc)

    return folder, children
