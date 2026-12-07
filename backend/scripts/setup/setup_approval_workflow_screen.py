import os
import sys
import django

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from django.apps import apps
from django.contrib.auth import get_user_model
from OpenSoftCoreV41.screens.models.screen import Screen
from bank.models.ApprovalWorkflow import QuestionApprovalStage, QuestionApprovalWorkflow
from bank.models.Question import Question
from bank.apis.ApprovalWorkflowMVS import grant_screen_access_to_user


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
    print("🚀 تسجيل شاشة «إعدادات مسارات الاعتماد والمحكّمين» وتهيئة المسار الافتراضي...")

    # 1. تسجيل/تحديث الشاشة تحت نظام المراجعة والاعتماد (sys=2, order=2)
    ref_screen = Screen.objects.filter(route='review-queue', is_deleted=False).first()
    ref_id = ref_screen.id if ref_screen else 5

    s_wf = (
        Screen.objects.filter(route='approval-workflow-settings').first()
        or Screen.objects.filter(component='ApprovalWorkflowSettingsView').first()
    )
    if not s_wf:
        s_wf = Screen.objects.create(
            route='approval-workflow-settings',
            path='approval-workflow-settings',
            component='ApprovalWorkflowSettingsView',
            name_ar='إعدادات مسارات الاعتماد والمحكّمين',
            name_en='Approval Workflows & Reviewers',
            icon='sitemap-outline',
            fk_parent_screen=None,
            fk_default_system_id=2,
            order_in_default_system=2,
            screen_type=1,
            type_of_screen=3,
            company_level=20,
            for_admin=True,
            for_ministry=True,
            for_college=True,
            is_active=True,
            is_report=False,
            view='ApprovalWorkflowMVS',
        )
        copy_screen_permissions(ref_id, s_wf)
        print(f"  ✓ تم إنشاء شاشة «إعدادات مسارات الاعتماد والمحكّمين» (ID={s_wf.id}) تحت sys=2")
    else:
        s_wf.fk_default_system_id = 2
        s_wf.fk_parent_screen = None
        s_wf.order_in_default_system = 2
        s_wf.name_ar = 'إعدادات مسارات الاعتماد والمحكّمين'
        s_wf.name_en = 'Approval Workflows & Reviewers'
        s_wf.component = 'ApprovalWorkflowSettingsView'
        s_wf.route = 'approval-workflow-settings'
        s_wf.path = 'approval-workflow-settings'
        s_wf.icon = 'sitemap-outline'
        s_wf.view = 'ApprovalWorkflowMVS'
        s_wf.for_admin = True
        s_wf.is_active = True
        s_wf.is_report = False
        s_wf.is_deleted = False
        s_wf.save()
        copy_screen_permissions(ref_id, s_wf)
        print(f"  ✓ تم تحديث شاشة «إعدادات مسارات الاعتماد والمحكّمين» (ID={s_wf.id})")

    # 2. إنشاء مسار اعتماد افتراضي أولي إن لم يوجد أي مسار بعد
    if not QuestionApprovalWorkflow.objects.filter(is_deleted=False).exists():
        User = get_user_model()
        eligible_qs = User.objects.filter(is_active=True, is_deleted=False).exclude(username__startswith='std_')
        if any(f.name == 'student_profile' for f in User._meta.get_fields()):
            eligible_qs = eligible_qs.filter(student_profile__isnull=True)
        staff_users = list(eligible_qs.order_by('-is_superuser', 'id')[:3])

        if staff_users:
            creator = staff_users[0]
            r1 = staff_users[1] if len(staff_users) > 1 else staff_users[0]
            r2 = staff_users[2] if len(staff_users) > 2 else staff_users[0]

            wf = QuestionApprovalWorkflow.objects.create(
                name='المسار الافتراضي لاعتماد أسئلة البنك',
                description='مسار الاعتماد التسلسلي الافتراضي لأسئلة بنك الأسئلة (قابل للتعديل وإضافة مراحل ومحكّمين).',
                institution_type='all',
                is_default=True,
                is_active=True,
                allow_self_review=False,
                created_by=creator,
            )
            st1 = QuestionApprovalStage.objects.create(
                workflow=wf,
                stage_order=1,
                name='المحكّم الأول (المراجعة العلمية واللغوية)',
                assigned_user=r1,
                require_checklist=False,
                can_edit_question=False,
                is_active=True,
            )
            st2 = QuestionApprovalStage.objects.create(
                workflow=wf,
                stage_order=2,
                name='المحكّم الثاني (الاعتماد النهائي)',
                assigned_user=r2,
                require_checklist=False,
                can_edit_question=False,
                is_active=True,
            )
            grant_screen_access_to_user(r1, ['review-queue'])
            grant_screen_access_to_user(r2, ['review-queue'])

            # ربط أي أسئلة قديمة بحالة «قيد المراجعة» لم تكن مرتبطة بمرحلة بعد
            migrated_cnt = Question.objects.filter(
                source_origin=Question.SourceOriginChoices.BANK,
                status=Question.StatusChoices.PENDING,
                current_approval_stage__isnull=True,
                is_deleted=False,
            ).update(
                approval_workflow=wf,
                current_approval_stage=st1,
                current_stage_order=1,
                current_reviewer=r1,
            )
            print(
                f"  ✓ تم إنشاء المسار الافتراضي (ID={wf.id}) بمرحلتين: "
                f"[1: {r1.username}] -> [2: {r2.username}]، وربط ({migrated_cnt}) سؤال معلّق سابق."
            )

    print("🎉 اكتمل إعداد الشاشة والمسار الافتراضي بنجاح!")


if __name__ == '__main__':
    run()
