from django.apps import apps
from OpenSoftCoreV41.screens.models.screen import Screen
from OpenSoftCoreV41.screens.models.system import System

RESULTS_SYSTEM_ID = 10

RESULTS_SCREENS = [
    {
        "route": "results-posting",
        "component": "ResultsPostingView",
        "name_ar": "رصد ومطابقة درجات الاختبارات",
        "name_en": "Exam Grades Posting",
        "icon": "clipboard-check-outline",
        "view": "ResultsPostingView",
        "order": 1,
    },
    {
        "route": "results-dispatch",
        "component": "ResultsDispatchView",
        "name_ar": "الاعتماد والقفل والترحيل للكنترول",
        "name_en": "Approval & Control Dispatch",
        "icon": "shield-lock-outline",
        "view": "GradeDispatchBatchMVS",
        "order": 2,
    },
    {
        "route": "results-adjustments",
        "component": "ResultsAdjustmentsView",
        "name_ar": "التظلمات وإعادة الرصد وتعديل الدرجات",
        "name_en": "Grievances & Grade Adjustments",
        "icon": "file-document-edit-outline",
        "view": "StudentGradeAdjustmentMVS",
        "order": 3,
    },
    {
        "route": "student-results-ledger",
        "component": "StudentResultsLedgerView",
        "name_ar": "سجل وكشوف درجات الطلاب",
        "name_en": "Student Official Grades Ledger",
        "icon": "table-account",
        "view": "StudentExamGradeMVS",
        "order": 4,
    },
]


def sync_results_screens(upsert_fn=None) -> list[Screen]:
    """Create/update System 10 (النتائج ورصد الدرجات) and its 4 official screens + permissions."""
    sys_obj, _ = System.objects.get_or_create(
        id=RESULTS_SYSTEM_ID,
        defaults={
            "name_ar": "النتائج ورصد الدرجات",
            "name_en": "Results & Gradebook",
            "is_main": True,
            "is_deleted": False,
            "order": 6,
        },
    )
    sys_obj.name_ar = "النتائج ورصد الدرجات"
    sys_obj.name_en = "Results & Gradebook"
    sys_obj.is_main = True
    sys_obj.is_deleted = False
    sys_obj.order = 6
    sys_obj.save()

    # Keep Reports, User Manager, Chatting, and Sync ordered cleanly after Results (order 7..10)
    for sid, ord_val in ((5, 7), (6, 8), (7, 9), (9, 10)):
        System.objects.filter(id=sid, is_deleted=False).update(order=ord_val)

    ref_screen = Screen.objects.filter(route="omr-exams", is_deleted=False).first()
    synced = []

    for cfg in RESULTS_SCREENS:
        if upsert_fn is not None:
            sc, _ = upsert_fn(
                route=cfg["route"],
                component=cfg["component"],
                name_ar=cfg["name_ar"],
                name_en=cfg["name_en"],
                icon=cfg["icon"],
                system_id=RESULTS_SYSTEM_ID,
                order=cfg["order"],
                screen_type=1,
                view=cfg["view"],
                ref_screen=ref_screen,
            )
            synced.append(sc)
            continue

        sc = Screen.objects.filter(route=cfg["route"], is_deleted=False).first()
        if sc is None:
            sc = Screen(route=cfg["route"])
        sc.route = cfg["route"]
        sc.path = cfg["route"]
        sc.component = cfg["component"]
        sc.name_ar = cfg["name_ar"]
        sc.name_en = cfg["name_en"]
        if hasattr(sc, "name"):
            sc.name = cfg["name_ar"]
        sc.icon = cfg["icon"]
        sc.fk_default_system_id = RESULTS_SYSTEM_ID
        sc.order_in_default_system = cfg["order"]
        sc.fk_parent_screen = None
        sc.screen_type = 1
        sc.type_of_screen = 1
        sc.type_of_main_system = "access-login-role-unified-educational-platform"
        sc.company_level = 30
        sc.is_active = True
        sc.is_deleted = False
        sc.is_report = False
        sc.view = cfg["view"]
        for k, v in (
            ("for_admin", True), ("for_ministry", True), ("for_governorate", True),
            ("for_directorate", True), ("for_region", False), ("for_college", True), ("for_company", True),
        ):
            if hasattr(sc, k):
                setattr(sc, k, v)
        sc.save()
        synced.append(sc)

    ScreenPermission = apps.get_model("screens", "ScreenPermission")
    GroupScreenPermission = apps.get_model("screens", "GroupScreenPermission")
    group_ids = list(GroupScreenPermission.objects.values_list("group_id", flat=True).distinct()) or [1]
    for sc in synced:
        for op_type in (1, 2, 3, 4):
            perm, _ = ScreenPermission.objects.get_or_create(fk_screen=sc, operation_type=op_type)
            for gid in group_ids:
                GroupScreenPermission.objects.get_or_create(
                    group_id=gid,
                    fk_screen_permission=perm,
                    defaults={"is_related": False},
                )
    return synced
