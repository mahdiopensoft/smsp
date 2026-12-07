from django.db import models
from django.conf import settings
from django.utils.translation import gettext_lazy as _
from OpenSoftCoreV41.utils.abstract_models.soft_delete_model import SoftDeleteModel


class QuestionApprovalWorkflow(SoftDeleteModel):
    class InstitutionScopeChoices(models.TextChoices):
        ALL = 'all', _('عام لجميع القطاعات')
        SCHOOL = 'school', _('تعليم مدرسي')
        UNIVERSITY = 'university', _('تعليم جامعي')
        INSTITUTE = 'institute', _('معاهد وتدريب مهني')

    name = models.CharField(max_length=200, verbose_name=_("اسم مسار الاعتماد"))
    description = models.TextField(null=True, blank=True, verbose_name=_("وصف المسار"))
    institution_type = models.CharField(
        max_length=20,
        choices=InstitutionScopeChoices.choices,
        default=InstitutionScopeChoices.ALL,
        db_index=True,
        verbose_name=_("نطاق المؤسسة"),
    )
    school_subject = models.ForeignKey(
        'academic.SchoolSubject',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='approval_workflows',
        verbose_name=_("المادة المدرسية"),
    )
    university_subject = models.ForeignKey(
        'academic.UniversitySubject',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='approval_workflows',
        verbose_name=_("المقرر الجامعي"),
    )
    institute_subject = models.ForeignKey(
        'academic.InstituteSubject',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='approval_workflows',
        verbose_name=_("المادة التدريبية للمعهد"),
    )
    is_default = models.BooleanField(default=False, db_index=True, verbose_name=_("مسار افتراضي؟"))
    is_active = models.BooleanField(default=True, db_index=True, verbose_name=_("نشط؟"))
    allow_self_review = models.BooleanField(
        default=False,
        verbose_name=_("السماح للمُعدّ بتحكيم سؤاله؟"),
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='created_approval_workflows',
        verbose_name=_("أنشئ بواسطة"),
    )

    class Meta:
        ordering = ['-is_default', '-created_at']
        verbose_name = _('مسار اعتماد الأسئلة')
        verbose_name_plural = _('مسارات اعتماد الأسئلة')

    def __str__(self):
        return self.name


class QuestionApprovalStage(SoftDeleteModel):
    workflow = models.ForeignKey(
        'bank.QuestionApprovalWorkflow',
        on_delete=models.CASCADE,
        related_name='stages',
        verbose_name=_("مسار الاعتماد"),
    )
    stage_order = models.PositiveIntegerField(verbose_name=_("ترتيب المرحلة"))
    name = models.CharField(max_length=150, verbose_name=_("اسم المرحلة / المحكّم"))
    assigned_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='assigned_approval_stages',
        verbose_name=_("المستخدم المحكّم المُسند"),
    )
    backup_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='backup_approval_stages',
        verbose_name=_("المحكّم البديل (اختياري)"),
    )
    require_checklist = models.BooleanField(
        default=False,
        verbose_name=_("إلزام قائمة الفحص قبل الاعتماد؟"),
    )
    can_edit_question = models.BooleanField(
        default=False,
        verbose_name=_("السماح للمحكّم بتعديل السؤال؟"),
    )
    is_active = models.BooleanField(default=True, verbose_name=_("نشطة؟"))

    class Meta:
        ordering = ['stage_order', 'id']
        verbose_name = _('مرحلة تحكيم واعتماد')
        verbose_name_plural = _('مراحل التحكيم والاعتماد')
        constraints = [
            models.UniqueConstraint(
                fields=['workflow', 'stage_order'],
                condition=models.Q(is_deleted=False),
                name='uniq_active_workflow_stage_order',
            )
        ]

    def __str__(self):
        return f"{self.workflow.name} - [{self.stage_order}] {self.name}"


class QuestionApprovalAction(SoftDeleteModel):
    class ActionTypeChoices(models.TextChoices):
        SUBMIT = 'SUBMIT', _('تقديم للمراجعة')
        RESUBMIT = 'RESUBMIT', _('إعادة تقديم بعد التعديل')
        APPROVE_STAGE = 'APPROVE_STAGE', _('اعتماد مرحلة وتحويل للتالي')
        FINAL_APPROVE = 'FINAL_APPROVE', _('اعتماد نهائي')
        RETURN_TO_PREVIOUS = 'RETURN_TO_PREVIOUS', _('إلغاء الاعتماد وإرجاع للسابق')
        RETURN_TO_AUTHOR = 'RETURN_TO_AUTHOR', _('إرجاع للمُعدّ للتعديل')
        REVOKE_FINAL_APPROVAL = 'REVOKE_FINAL_APPROVAL', _('إلغاء الاعتماد النهائي')
        REASSIGN = 'REASSIGN', _('إعادة إسناد محكّم')

    question = models.ForeignKey(
        'bank.Question',
        on_delete=models.CASCADE,
        related_name='approval_actions',
        verbose_name=_("السؤال"),
    )
    workflow = models.ForeignKey(
        'bank.QuestionApprovalWorkflow',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='actions',
        verbose_name=_("مسار الاعتماد"),
    )
    action = models.CharField(
        max_length=35,
        choices=ActionTypeChoices.choices,
        db_index=True,
        verbose_name=_("نوع الحركة"),
    )
    from_stage = models.ForeignKey(
        'bank.QuestionApprovalStage',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='+',
        verbose_name=_("من المرحلة"),
    )
    from_stage_order = models.PositiveIntegerField(default=0, verbose_name=_("ترتيب المرحلة السابقة"))
    from_stage_name = models.CharField(max_length=150, blank=True, default='', verbose_name=_("اسم المرحلة السابقة"))
    to_stage = models.ForeignKey(
        'bank.QuestionApprovalStage',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='+',
        verbose_name=_("إلى المرحلة"),
    )
    to_stage_order = models.PositiveIntegerField(null=True, blank=True, verbose_name=_("ترتيب المرحلة التالية"))
    to_stage_name = models.CharField(max_length=150, blank=True, default='', verbose_name=_("اسم المرحلة التالية"))
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='question_approval_actions',
        verbose_name=_("المنفّذ"),
    )
    target_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='+',
        verbose_name=_("المستلم التالي"),
    )
    comment = models.TextField(blank=True, default='', verbose_name=_("الملاحظة / سبب الإرجاع"))
    checklist = models.ForeignKey(
        'bank.ReviewChecklist',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='approval_actions',
        verbose_name=_("قائمة الفحص"),
    )

    class Meta:
        ordering = ['created_at', 'id']
        verbose_name = _('حركة اعتماد سؤال')
        verbose_name_plural = _('سجل حركات اعتماد الأسئلة')
        indexes = [
            models.Index(fields=['question', '-created_at']),
            models.Index(fields=['actor', '-created_at']),
        ]

    def __str__(self):
        return f"Question #{self.question_id} - {self.action}"
