import os
import sys
import django

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from django.apps import apps
from OpenSoftCoreV41.screens.models.screen import Screen


def copy_screen_permissions(source_screen_id, target_screen):
    ScreenPermission = apps.get_model('screens', 'ScreenPermission')
    GroupScreenPermission = apps.get_model('screens', 'GroupScreenPermission')

    ref_perms = list(ScreenPermission.objects.filter(fk_screen_id=source_screen_id))
    if not ref_perms:
        return
    for rp in ref_perms:
        np, _ = ScreenPermission.objects.get_or_create(
            fk_screen=target_screen,
            operation_type=rp.operation_type,
        )
        for gp in GroupScreenPermission.objects.filter(fk_screen_permission=rp):
            GroupScreenPermission.objects.get_or_create(
                group_id=gp.group_id,
                fk_screen_permission=np,
                defaults={'is_related': gp.is_related},
            )


def run():
    print("🚀 تحديث وتنظيم شاشات التقييم والاختبارات والطباعة والنماذج الجاهزة...")

    # 1. نقل شاشة طباعة أوراق الإجابة (ID=113) من التصحيح الآلي (sys=4) إلى التقييم والاختبارات (sys=3)
    s_print = Screen.objects.filter(id=113).first() or Screen.objects.filter(route='omr-print-registry').first()
    if s_print:
        s_print.fk_default_system_id = 3
        s_print.fk_parent_screen = None
        s_print.order_in_default_system = 4
        s_print.name_ar = "طباعة أوراق الاختبار والإجابة"
        s_print.name_en = "Exam & Answer Sheet Printing"
        s_print.icon = "printer-pos-outline"
        s_print.is_active = True
        s_print.is_report = False
        s_print.save()
        print(f"  ✓ تم نقل وتحديث شاشة الطباعة (ID={s_print.id}) إلى التقييم والاختبارات (sys=3, order=4)")

    # 2. إنشاء/تحديث شاشة «أرشيف وإدارة النماذج الجاهزة» (imported_models فقط) تحت التقييم والاختبارات (sys=3)
    s_ready = Screen.objects.filter(route='ready-exams-archive').first() or Screen.objects.filter(component='ReadyExamsArchiveView').first()
    if not s_ready:
        s_ready = Screen.objects.create(
            route='ready-exams-archive',
            path='ready-exams-archive',
            component='ReadyExamsArchiveView',
            name_ar='أرشيف وإدارة النماذج الجاهزة',
            name_en='Ready Exam Models Archive',
            icon='file-excel-box',
            fk_parent_screen=None,
            fk_default_system_id=3,
            order_in_default_system=5,
            screen_type=1,
            type_of_screen=3,
            company_level=20,
            for_admin=True,
            for_ministry=True,
            for_college=True,
            is_active=True,
            is_report=False,
            view='ExamArchiveMVS',
        )
        copy_screen_permissions(8, s_ready)
        print(f"  ✓ تم إنشاء شاشة «أرشيف وإدارة النماذج الجاهزة» (ID={s_ready.id}) تحت sys=3")
    else:
        s_ready.fk_default_system_id = 3
        s_ready.fk_parent_screen = None
        s_ready.order_in_default_system = 5
        s_ready.name_ar = 'أرشيف وإدارة النماذج الجاهزة'
        s_ready.component = 'ReadyExamsArchiveView'
        s_ready.path = 'ready-exams-archive'
        s_ready.icon = 'file-excel-box'
        s_ready.is_active = True
        s_ready.is_report = False
        s_ready.save()
        copy_screen_permissions(8, s_ready)
        print(f"  ✓ تم تحديث شاشة «أرشيف وإدارة النماذج الجاهزة» (ID={s_ready.id})")

    # 3. إنشاء/تحديث شاشة «إعدادات الطباعة والمظاريف» تحت التقييم والاختبارات (sys=3)
    s_cfg = Screen.objects.filter(route='exam-print-settings').first() or Screen.objects.filter(component='ExamPrintSettingsView').first()
    if not s_cfg:
        s_cfg = Screen.objects.create(
            route='exam-print-settings',
            path='exam-print-settings',
            component='ExamPrintSettingsView',
            name_ar='إعدادات الطباعة والمظاريف',
            name_en='Print & Envelopes Settings',
            icon='printer-settings',
            fk_parent_screen=None,
            fk_default_system_id=3,
            order_in_default_system=6,
            screen_type=1,
            type_of_screen=3,
            company_level=20,
            for_admin=True,
            for_ministry=True,
            for_college=True,
            is_active=True,
            is_report=False,
            view='PrintSettingsProfileMVS',
        )
        copy_screen_permissions(8, s_cfg)
        print(f"  ✓ تم إنشاء شاشة «إعدادات الطباعة والمظاريف» (ID={s_cfg.id}) تحت sys=3")
    else:
        s_cfg.fk_default_system_id = 3
        s_cfg.fk_parent_screen = None
        s_cfg.order_in_default_system = 6
        s_cfg.name_ar = 'إعدادات الطباعة والمظاريف'
        s_cfg.component = 'ExamPrintSettingsView'
        s_cfg.path = 'exam-print-settings'
        s_cfg.icon = 'printer-settings'
        s_cfg.is_active = True
        s_cfg.is_report = False
        s_cfg.save()
        copy_screen_permissions(8, s_cfg)
        print(f"  ✓ تم تحديث شاشة «إعدادات الطباعة والمظاريف» (ID={s_cfg.id})")

    # 4. ضبط ترتيب الشاشات في sys=3 (التقييم والاختبارات)
    order_map = {
        'exams-create': 1,
        'exams-models': 2,
        'exams-archive': 3,
        'omr-print-registry': 4,
        'ready-exams-archive': 5,
        'exam-print-settings': 6,
        'table-of-specifications': 7,
        'exam-dispatch': 8,
    }
    for route, ord_val in order_map.items():
        Screen.objects.filter(route=route, is_deleted=False).update(
            fk_default_system_id=3,
            order_in_default_system=ord_val,
        )

    print("🎉 اكتمل تنظيم شاشات التقييم والاختبارات ونقل شاشة الطباعة بنجاح!")


if __name__ == '__main__':
    run()
