from django.db import transaction
from django.db.models import Exists, OuterRef, Q
from django.utils import timezone

from bank.models.ApprovalWorkflow import (
    QuestionApprovalAction,
    QuestionApprovalStage,
    QuestionApprovalWorkflow,
)
from bank.models.AuditLog import AuditLog
from bank.models.Question import Question
from bank.models.QuestionMetrics import QuestionMetrics
from bank.models.ReviewChecklist import ReviewChecklist


class ApprovalWorkflowError(Exception):
    """Domain validation error raised on invalid approval workflow operations."""

    def __init__(self, message, status_code=400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def is_workflow_admin(user):
    if not user or not getattr(user, 'is_authenticated', False):
        return False
    return bool(getattr(user, 'is_superuser', False) or getattr(user, 'is_manager', False))


def get_user_display_name(user):
    if not user:
        return None
    full = f"{getattr(user, 'first_name', '') or ''} {getattr(user, 'last_name', '') or ''}".strip()
    return full or getattr(user, 'username', None) or f"User #{user.pk}"


def extract_question_subject_info(question):
    """Return (institution_type, subject_id) for workflow resolution."""
    inst_type = getattr(question, 'institution_type', None) or 'school'

    if inst_type == 'school':
        sl = getattr(question, 'school_lesson', None)
        if sl:
            if getattr(sl, 'school_subject_id', None):
                return 'school', sl.school_subject_id
            unit = getattr(sl, 'unit', None)
            if unit:
                if getattr(unit, 'school_subject_id', None):
                    return 'school', unit.school_subject_id
                cs = getattr(unit, 'class_subject', None)
                if cs and getattr(cs, 'school_subject_id', None):
                    return 'school', cs.school_subject_id
        return 'school', None

    if inst_type == 'institute':
        il = getattr(question, 'institute_lesson', None)
        if il:
            if getattr(il, 'subject_id', None):
                return 'institute', il.subject_id
            unit = getattr(il, 'unit', None)
            if unit and getattr(unit, 'subject_id', None):
                return 'institute', unit.subject_id
        return 'institute', None

    # University
    ul = getattr(question, 'lesson', None)
    if ul:
        if getattr(ul, 'subject_id', None):
            return 'university', ul.subject_id
        unit = getattr(ul, 'unit', None)
        if unit:
            ss = getattr(unit, 'semester_subject', None)
            if ss:
                return 'university', (getattr(ss, 'fk_subject_id', None) or getattr(ss, 'course_id', None))
    return inst_type, None


def get_ordered_active_stages(workflow):
    if not workflow:
        return []
    if hasattr(workflow, '_prefetched_active_stages'):
        return workflow._prefetched_active_stages
    stages = list(
        QuestionApprovalStage.objects.filter(
            workflow=workflow,
            is_active=True,
            is_deleted=False,
        )
        .select_related('assigned_user', 'backup_user')
        .order_by('stage_order', 'id')
    )
    workflow._prefetched_active_stages = stages
    return stages


def _normalize_university_subject_id(subject_id):
    """Accept either UniversitySubject.id or UniversitySemesterSubject.id."""
    if not subject_id:
        return None
    try:
        from academic.models.universities.UniversitySubject import UniversitySubject
        from academic.models.universities.UniversitySemesterSubject import UniversitySemesterSubject

        if UniversitySubject.objects.filter(pk=subject_id).exists():
            return int(subject_id)
        ss = UniversitySemesterSubject.objects.filter(pk=subject_id).first()
        if ss:
            return ss.fk_subject_id or ss.course_id
    except Exception:
        pass
    return int(subject_id)


def resolve_workflow_for_context(institution_type='school', subject_id=None):
    """
    Deterministically resolve the active workflow and its ordered stages:
    1) Active workflow matching (institution_type + subject)
    2) Active workflow matching (institution_type + no subject)
    3) Active global default workflow (institution_type='all')
    4) Any active workflow with at least 1 active stage
    """
    has_active_stage = Exists(
        QuestionApprovalStage.objects.filter(
            workflow_id=OuterRef('pk'),
            is_active=True,
            is_deleted=False,
        )
    )
    base_qs = (
        QuestionApprovalWorkflow.objects.annotate(_has_stage=has_active_stage)
        .filter(is_active=True, is_deleted=False, _has_stage=True)
        .select_related('school_subject', 'university_subject', 'institute_subject')
        .order_by('-is_default', '-created_at', '-id')
    )

    inst = (institution_type or 'all').strip().lower()
    subj = int(subject_id) if subject_id and str(subject_id).isdigit() else None

    # 1. Exact sector + subject match
    if inst in ('school', 'university', 'institute') and subj:
        if inst == 'school':
            wf = base_qs.filter(institution_type='school', school_subject_id=subj).first()
        elif inst == 'institute':
            wf = base_qs.filter(institution_type='institute', institute_subject_id=subj).first()
        else:
            u_subj = _normalize_university_subject_id(subj)
            wf = base_qs.filter(institution_type='university', university_subject_id=u_subj).first() if u_subj else None
        if wf:
            return wf, get_ordered_active_stages(wf)

    # 2. Sector-wide default (no specific subject bound)
    if inst in ('school', 'university', 'institute'):
        wf = base_qs.filter(
            institution_type=inst,
            school_subject__isnull=True,
            university_subject__isnull=True,
            institute_subject__isnull=True,
        ).first()
        if wf:
            return wf, get_ordered_active_stages(wf)

    # 3. Global default workflow
    wf = base_qs.filter(
        institution_type='all',
        school_subject__isnull=True,
        university_subject__isnull=True,
        institute_subject__isnull=True,
    ).first()
    if wf:
        return wf, get_ordered_active_stages(wf)

    # 4. Last fallback: any active workflow with stages
    wf = base_qs.first()
    if wf:
        return wf, get_ordered_active_stages(wf)

    return None, []


def resolve_workflow_for_question(question, prefer_bound=True):
    """Resolve workflow for an existing Question instance."""
    if prefer_bound and getattr(question, 'approval_workflow_id', None):
        wf = question.approval_workflow
        if wf and not wf.is_deleted and wf.is_active:
            stages = get_ordered_active_stages(wf)
            if stages:
                return wf, stages

    inst_type, subj_id = extract_question_subject_info(question)
    return resolve_workflow_for_context(inst_type, subj_id)


def can_user_edit_question(question, user):
    if not user or not getattr(user, 'is_authenticated', False):
        return False

    if getattr(question, 'is_locked', False) or question.status == Question.StatusChoices.APPROVED:
        return False

    if question.status in (
        Question.StatusChoices.DRAFT,
        Question.StatusChoices.REJECTED,
        Question.StatusChoices.IMPORTED,
    ):
        return bool(
            is_workflow_admin(user)
            or question.createdBy_id is None
            or question.createdBy_id == user.id
        )

    if question.status in (Question.StatusChoices.PENDING, Question.StatusChoices.DEPT_HEAD_REVIEW):
        stage = getattr(question, 'current_approval_stage', None)
        if stage and stage.can_edit_question:
            return bool(
                user.id == question.current_reviewer_id
                or user.id == stage.backup_user_id
                or is_workflow_admin(user)
            )
        return False

    return is_workflow_admin(user)


def is_self_review_blocked(question, user, workflow=None):
    """Return True if workflow forbids the question creator from reviewing their own question."""
    if not user or not getattr(user, 'is_authenticated', False):
        return False
    if question.createdBy_id != user.id:
        return False
    wf = workflow
    if wf is None and getattr(question, 'approval_workflow_id', None):
        wf = getattr(question, 'approval_workflow', None)
    if wf is None or getattr(wf, 'is_deleted', False) or not getattr(wf, 'is_active', True):
        wf, _ = resolve_workflow_for_question(question, prefer_bound=True)
    return bool(wf and not getattr(wf, 'allow_self_review', False))


def can_user_review_question(question, user, workflow=None):
    if not user or not getattr(user, 'is_authenticated', False):
        return False
    if question.status not in (Question.StatusChoices.PENDING, Question.StatusChoices.DEPT_HEAD_REVIEW):
        return False

    if is_self_review_blocked(question, user, workflow=workflow):
        return False

    if question.current_reviewer_id and question.current_reviewer_id == user.id:
        return True

    stage = getattr(question, 'current_approval_stage', None)
    if stage and stage.backup_user_id and stage.backup_user_id == user.id:
        return True

    if is_workflow_admin(user):
        return True

    return False


def can_user_submit_question(question, user):
    if not user or not getattr(user, 'is_authenticated', False):
        return False
    if question.status not in (
        Question.StatusChoices.DRAFT,
        Question.StatusChoices.REJECTED,
        Question.StatusChoices.IMPORTED,
    ):
        return False
    return bool(
        is_workflow_admin(user)
        or question.createdBy_id is None
        or question.createdBy_id == user.id
    )


def _lock_question(question_or_id):
    qid = question_or_id.pk if isinstance(question_or_id, Question) else int(question_or_id)
    try:
        return (
            Question.objects.select_for_update(of=('self',))
            .select_related(
                'approval_workflow',
                'current_approval_stage',
                'current_approval_stage__assigned_user',
                'current_approval_stage__backup_user',
                'createdBy',
                'reviewer',
                'current_reviewer',
                'school_lesson__unit__class_subject',
                'institute_lesson__unit',
                'lesson__unit__semester_subject',
            )
            .get(pk=qid, is_deleted=False)
        )
    except Question.DoesNotExist:
        raise ApprovalWorkflowError("السؤال غير موجود أو تم حذفه.", status_code=404)


def submit_question_for_review(question_or_id, actor, comment='', allow_from_create=False):
    """
    Transition a Question from Draft/Rejected -> Stage 1 of the resolved active workflow.
    """
    if not actor or not getattr(actor, 'is_authenticated', False):
        raise ApprovalWorkflowError("يجب تسجيل الدخول لتقديم السؤال للمراجعة.", status_code=401)

    with transaction.atomic():
        question = _lock_question(question_or_id)

        if not allow_from_create and not can_user_submit_question(question, actor):
            if question.status == Question.StatusChoices.PENDING:
                raise ApprovalWorkflowError("السؤال مُرسل بالفعل وهو حالياً قيد المراجعة.")
            if question.status == Question.StatusChoices.APPROVED:
                raise ApprovalWorkflowError("السؤال معتمد نهائياً بالفعل.")
            raise ApprovalWorkflowError("لا تملك صلاحية تقديم هذا السؤال للمراجعة.", status_code=403)

        workflow, stages = resolve_workflow_for_question(question, prefer_bound=False)
        if not workflow or not stages:
            raise ApprovalWorkflowError(
                "لا يوجد مسار اعتماد نشط مُهيّأ في النظام. يرجى إعداد مسار الاعتماد وتحديد المحكّمين أولاً من شاشة «إعدادات مسارات الاعتماد والمحكّمين»."
            )

        first_stage = stages[0]
        prior_actions_exist = QuestionApprovalAction.objects.filter(
            question=question, is_deleted=False
        ).exists()
        is_resubmit = (question.status == Question.StatusChoices.REJECTED) or prior_actions_exist

        question.approval_workflow = workflow
        question.current_approval_stage = first_stage
        question.current_stage_order = first_stage.stage_order
        question.current_reviewer = first_stage.assigned_user
        question.status = Question.StatusChoices.PENDING
        question.is_locked = False
        question.rejectionReason = None
        question.returned_reason = None
        question.returned_by = None
        question.returned_at = None
        question.save(
            update_fields=[
                'approval_workflow',
                'current_approval_stage',
                'current_stage_order',
                'current_reviewer',
                'status',
                'is_locked',
                'rejectionReason',
                'returned_reason',
                'returned_by',
                'returned_at',
            ]
        )

        action_type = (
            QuestionApprovalAction.ActionTypeChoices.RESUBMIT
            if is_resubmit
            else QuestionApprovalAction.ActionTypeChoices.SUBMIT
        )
        QuestionApprovalAction.objects.create(
            question=question,
            workflow=workflow,
            action=action_type,
            from_stage=None,
            from_stage_order=0,
            from_stage_name='المُعدّ',
            to_stage=first_stage,
            to_stage_order=first_stage.stage_order,
            to_stage_name=first_stage.name,
            actor=actor,
            target_user=first_stage.assigned_user,
            comment=(comment or '').strip(),
        )

        reviewer_label = get_user_display_name(first_stage.assigned_user) or ''
        AuditLog.objects.create(
            user=actor,
            action=AuditLog.ActionChoices.SUBMIT,
            resource_type='Question',
            resource_id=str(question.id),
            description=(
                f"{'إعادة تقديم' if is_resubmit else 'تقديم'} السؤال #{question.id} للمراجعة "
                f"إلى المرحلة ({first_stage.name} — {reviewer_label})"
            ),
        )

        return question


def approve_current_stage(question_or_id, actor, checklist_data=None, comment=''):
    """
    Approve the current reviewer stage:
    - If a subsequent active stage exists: advance to Stage K+1 and remove from Stage K's queue.
    - If this is the final active stage: mark Question APPROVED & locked.
    """
    if not actor or not getattr(actor, 'is_authenticated', False):
        raise ApprovalWorkflowError("يجب تسجيل الدخول لاعتماد السؤال.", status_code=401)

    with transaction.atomic():
        question = _lock_question(question_or_id)

        if question.status not in (Question.StatusChoices.PENDING, Question.StatusChoices.DEPT_HEAD_REVIEW):
            raise ApprovalWorkflowError("لا يمكن اعتماد هذا السؤال لأنه ليس في حالة قيد المراجعة حالياً.")

        workflow, stages = resolve_workflow_for_question(question, prefer_bound=True)
        if is_self_review_blocked(question, actor, workflow=workflow):
            raise ApprovalWorkflowError(
                "لا يُسمح لمُعدّ السؤال بتحكيم واعتماد سؤاله بنفسه وفق سياسة المسار.",
                status_code=403,
            )

        if not can_user_review_question(question, actor, workflow=workflow):
            raise ApprovalWorkflowError(
                "لا تملك صلاحية اعتماد هذه المرحلة؛ السؤال موكّل حالياً لمحكّم آخر.",
                status_code=403,
            )

        current_stage = question.current_approval_stage
        if not current_stage and stages:
            # Attach legacy pending question to stage 1 before advancing
            current_stage = stages[0]

        # Validate & record ReviewChecklist when required or supplied
        checklist_obj = None
        notes_text = (comment or '').strip()
        if isinstance(checklist_data, dict) and checklist_data:
            if not notes_text and checklist_data.get('notes'):
                notes_text = str(checklist_data.get('notes') or '').strip()
            checklist_obj = ReviewChecklist.objects.create(
                question=question,
                linguistic_check=bool(checklist_data.get('linguistic_check', False)),
                scientific_check=bool(checklist_data.get('scientific_check', False)),
                image_check=bool(checklist_data.get('image_check', True)),
                answer_check=bool(checklist_data.get('answer_check', False)),
                curriculum_check=bool(checklist_data.get('curriculum_check', False)),
                learning_outcome_check=bool(checklist_data.get('learning_outcome_check', True)),
                bloom_check=bool(checklist_data.get('bloom_check', False)),
                notes=notes_text,
                decision='Approved',
                reviewer=actor,
            )
            if current_stage and current_stage.require_checklist and not checklist_obj.is_all_passed():
                raise ApprovalWorkflowError(
                    "تشترط هذه المرحلة استيفاء جميع بنود قائمة تدقيق الجودة قبل الاعتماد."
                )
        elif current_stage and current_stage.require_checklist:
            raise ApprovalWorkflowError(
                "تشترط هذه المرحلة تعبئة قائمة تدقيق الجودة قبل اعتماد السؤال."
            )

        next_stage = None
        if current_stage and stages:
            for st in stages:
                if st.stage_order > current_stage.stage_order:
                    next_stage = st
                    break

        from_order = current_stage.stage_order if current_stage else 1
        from_name = current_stage.name if current_stage else 'مراجعة أولية'

        if next_stage:
            question.approval_workflow = workflow
            question.current_approval_stage = next_stage
            question.current_stage_order = next_stage.stage_order
            question.current_reviewer = next_stage.assigned_user
            question.status = Question.StatusChoices.PENDING
            question.reviewer = actor
            question.rejectionReason = None
            question.returned_reason = None
            question.returned_by = None
            question.returned_at = None
            question.save(
                update_fields=[
                    'approval_workflow',
                    'current_approval_stage',
                    'current_stage_order',
                    'current_reviewer',
                    'status',
                    'reviewer',
                    'rejectionReason',
                    'returned_reason',
                    'returned_by',
                    'returned_at',
                ]
            )

            QuestionApprovalAction.objects.create(
                question=question,
                workflow=workflow,
                action=QuestionApprovalAction.ActionTypeChoices.APPROVE_STAGE,
                from_stage=current_stage,
                from_stage_order=from_order,
                from_stage_name=from_name,
                to_stage=next_stage,
                to_stage_order=next_stage.stage_order,
                to_stage_name=next_stage.name,
                actor=actor,
                target_user=next_stage.assigned_user,
                comment=notes_text,
                checklist=checklist_obj,
            )

            next_user_label = get_user_display_name(next_stage.assigned_user) or ''
            AuditLog.objects.create(
                user=actor,
                action=AuditLog.ActionChoices.APPROVE,
                resource_type='Question',
                resource_id=str(question.id),
                description=(
                    f"اعتماد المرحلة ({from_name}) للسؤال #{question.id} "
                    f"وتحويله تلقائياً إلى ({next_stage.name} — {next_user_label})"
                ),
            )
            return question, False, next_stage

        # Final stage completed -> Final Approved!
        question.approval_workflow = workflow
        question.status = Question.StatusChoices.APPROVED
        question.approved_at = timezone.now()
        question.reviewer = actor
        question.current_approval_stage = None
        question.current_stage_order = from_order
        question.current_reviewer = None
        question.is_locked = True
        question.rejectionReason = None
        question.returned_reason = None
        question.returned_by = None
        question.returned_at = None
        question.save(
            update_fields=[
                'approval_workflow',
                'status',
                'approved_at',
                'reviewer',
                'current_approval_stage',
                'current_stage_order',
                'current_reviewer',
                'is_locked',
                'rejectionReason',
                'returned_reason',
                'returned_by',
                'returned_at',
            ]
        )

        QuestionApprovalAction.objects.create(
            question=question,
            workflow=workflow,
            action=QuestionApprovalAction.ActionTypeChoices.FINAL_APPROVE,
            from_stage=current_stage,
            from_stage_order=from_order,
            from_stage_name=from_name,
            to_stage=None,
            to_stage_order=None,
            to_stage_name='معتمد نهائياً',
            actor=actor,
            target_user=None,
            comment=notes_text,
            checklist=checklist_obj,
        )

        AuditLog.objects.create(
            user=actor,
            action=AuditLog.ActionChoices.APPROVE,
            resource_type='Question',
            resource_id=str(question.id),
            description=f"الاعتماد النهائي للسؤال #{question.id} بعد اجتياز المرحلة ({from_name})",
        )
        return question, True, None


def return_question_to_previous(question_or_id, actor, reason):
    """
    Cancel / return a pending question one step backward:
    - If at Stage K (K >= 2): return automatically to Stage K-1 (previous reviewer).
    - If at Stage 1 (first reviewer): return automatically to Author (status='مرفوض').
    """
    if not actor or not getattr(actor, 'is_authenticated', False):
        raise ApprovalWorkflowError("يجب تسجيل الدخول لتنفيذ الإرجاع.", status_code=401)

    clean_reason = (reason or '').strip()
    if not clean_reason:
        raise ApprovalWorkflowError("يرجى كتابة سبب إلغاء الاعتماد / الإرجاع بشكل واضح.")

    with transaction.atomic():
        question = _lock_question(question_or_id)

        if question.status not in (Question.StatusChoices.PENDING, Question.StatusChoices.DEPT_HEAD_REVIEW):
            raise ApprovalWorkflowError("لا يمكن إرجاع هذا السؤال لأنه ليس قيد المراجعة حالياً.")

        if not can_user_review_question(question, actor):
            raise ApprovalWorkflowError(
                "لا تملك صلاحية إرجاع هذه المرحلة؛ السؤال موكّل حالياً لمحكّم آخر.",
                status_code=403,
            )

        workflow, stages = resolve_workflow_for_question(question, prefer_bound=True)
        current_stage = question.current_approval_stage

        prev_stage = None
        if current_stage and stages:
            earlier = [st for st in stages if st.stage_order < current_stage.stage_order]
            if earlier:
                prev_stage = earlier[-1]

        from_order = current_stage.stage_order if current_stage else 1
        from_name = current_stage.name if current_stage else 'المراجعة'
        now = timezone.now()

        if prev_stage:
            question.current_approval_stage = prev_stage
            question.current_stage_order = prev_stage.stage_order
            question.current_reviewer = prev_stage.assigned_user
            question.status = Question.StatusChoices.PENDING
            question.returned_reason = clean_reason
            question.returned_by = actor
            question.returned_at = now
            question.reviewer = actor
            question.save(
                update_fields=[
                    'current_approval_stage',
                    'current_stage_order',
                    'current_reviewer',
                    'status',
                    'returned_reason',
                    'returned_by',
                    'returned_at',
                    'reviewer',
                ]
            )

            QuestionApprovalAction.objects.create(
                question=question,
                workflow=workflow,
                action=QuestionApprovalAction.ActionTypeChoices.RETURN_TO_PREVIOUS,
                from_stage=current_stage,
                from_stage_order=from_order,
                from_stage_name=from_name,
                to_stage=prev_stage,
                to_stage_order=prev_stage.stage_order,
                to_stage_name=prev_stage.name,
                actor=actor,
                target_user=prev_stage.assigned_user,
                comment=clean_reason,
            )

            prev_user_label = get_user_display_name(prev_stage.assigned_user) or ''
            AuditLog.objects.create(
                user=actor,
                action=AuditLog.ActionChoices.RETURN,
                resource_type='Question',
                resource_id=str(question.id),
                description=(
                    f"إلغاء اعتماد من المرحلة ({from_name}) وإرجاع السؤال #{question.id} "
                    f"إلى المرحلة السابقة ({prev_stage.name} — {prev_user_label}): {clean_reason}"
                ),
            )
            return question, prev_stage

        # Stage 1 -> Return to Author!
        question.status = Question.StatusChoices.REJECTED
        question.current_approval_stage = None
        question.current_stage_order = 0
        question.current_reviewer = None
        question.is_locked = False
        question.rejectionReason = clean_reason
        question.returned_reason = clean_reason
        question.returned_by = actor
        question.returned_at = now
        question.reviewer = actor
        question.save(
            update_fields=[
                'status',
                'current_approval_stage',
                'current_stage_order',
                'current_reviewer',
                'is_locked',
                'rejectionReason',
                'returned_reason',
                'returned_by',
                'returned_at',
                'reviewer',
            ]
        )

        metrics, _ = QuestionMetrics.objects.get_or_create(question=question)
        metrics.rejection_count = (metrics.rejection_count or 0) + 1
        metrics.save(update_fields=['rejection_count'])

        QuestionApprovalAction.objects.create(
            question=question,
            workflow=workflow,
            action=QuestionApprovalAction.ActionTypeChoices.RETURN_TO_AUTHOR,
            from_stage=current_stage,
            from_stage_order=from_order,
            from_stage_name=from_name,
            to_stage=None,
            to_stage_order=0,
            to_stage_name='المُعدّ (للتعديل)',
            actor=actor,
            target_user=question.createdBy,
            comment=clean_reason,
        )

        AuditLog.objects.create(
            user=actor,
            action=AuditLog.ActionChoices.REJECT,
            resource_type='Question',
            resource_id=str(question.id),
            description=f"إرجاع السؤال #{question.id} من ({from_name}) إلى المُعدّ للتعديل: {clean_reason}",
        )
        return question, None


def revoke_final_approval(question_or_id, actor, reason):
    """
    Revoke final approval of an APPROVED question (if not locked inside an approved Exam)
    and return it back into the last workflow stage for re-review.
    """
    if not actor or not getattr(actor, 'is_authenticated', False):
        raise ApprovalWorkflowError("يجب تسجيل الدخول لإلغاء الاعتماد.", status_code=401)

    clean_reason = (reason or '').strip()
    if not clean_reason:
        raise ApprovalWorkflowError("يرجى كتابة سبب إلغاء الاعتماد النهائي.")

    with transaction.atomic():
        question = _lock_question(question_or_id)

        if question.status != Question.StatusChoices.APPROVED:
            raise ApprovalWorkflowError("هذا السؤال ليس معتمداً نهائياً حالياً.")

        if not (is_workflow_admin(actor) or question.reviewer_id == actor.id):
            raise ApprovalWorkflowError(
                "يقتصر إلغاء الاعتماد النهائي على المحكّم النهائي الذي اعتمده أو المشرف العام.",
                status_code=403,
            )

        from exams.models.ExamQuestionOrder import ExamQuestionOrder

        used_in_approved_exam = ExamQuestionOrder.objects.filter(
            question=question,
            is_deleted=False,
            examVersion__is_deleted=False,
            examVersion__exam__is_deleted=False,
            examVersion__exam__is_approved=True,
        ).exists()
        if used_in_approved_exam:
            raise ApprovalWorkflowError(
                "لا يمكن إلغاء اعتماد هذا السؤال لأنه مدرج بالفعل داخل اختبار معتمد ومجمّد."
            )

        workflow, stages = resolve_workflow_for_question(question, prefer_bound=True)
        if not workflow or not stages:
            raise ApprovalWorkflowError("لا يوجد مسار اعتماد نشط لإرجاع السؤال إليه.")

        # If the final approver themselves is cancelling, step back to previous stage when >=2 stages exist,
        # otherwise place on the final stage.
        if len(stages) >= 2 and question.reviewer_id == actor.id and stages[-1].assigned_user_id == actor.id:
            target_stage = stages[-2]
        else:
            target_stage = stages[-1]

        now = timezone.now()
        question.approval_workflow = workflow
        question.status = Question.StatusChoices.PENDING
        question.approved_at = None
        question.is_locked = False
        question.current_approval_stage = target_stage
        question.current_stage_order = target_stage.stage_order
        question.current_reviewer = target_stage.assigned_user
        question.returned_reason = clean_reason
        question.returned_by = actor
        question.returned_at = now
        question.save(
            update_fields=[
                'approval_workflow',
                'status',
                'approved_at',
                'is_locked',
                'current_approval_stage',
                'current_stage_order',
                'current_reviewer',
                'returned_reason',
                'returned_by',
                'returned_at',
            ]
        )

        QuestionApprovalAction.objects.create(
            question=question,
            workflow=workflow,
            action=QuestionApprovalAction.ActionTypeChoices.REVOKE_FINAL_APPROVAL,
            from_stage=None,
            from_stage_order=stages[-1].stage_order,
            from_stage_name='معتمد نهائياً',
            to_stage=target_stage,
            to_stage_order=target_stage.stage_order,
            to_stage_name=target_stage.name,
            actor=actor,
            target_user=target_stage.assigned_user,
            comment=clean_reason,
        )

        AuditLog.objects.create(
            user=actor,
            action=AuditLog.ActionChoices.REVOKE,
            resource_type='Question',
            resource_id=str(question.id),
            description=(
                f"إلغاء الاعتماد النهائي للسؤال #{question.id} "
                f"وإعادته إلى المرحلة ({target_stage.name}): {clean_reason}"
            ),
        )
        return question, target_stage


def reassign_question_reviewer(question_or_id, actor, new_reviewer, comment=''):
    """Admin action to reassign the current reviewer of an in-flight question."""
    if not is_workflow_admin(actor):
        raise ApprovalWorkflowError("إعادة إسناد المحكّم متاحة لمدير النظام / المشرف فقط.", status_code=403)

    with transaction.atomic():
        question = _lock_question(question_or_id)
        if question.status != Question.StatusChoices.PENDING:
            raise ApprovalWorkflowError("لا يمكن إعادة إسناد سؤال ليس قيد المراجعة.")

        old_reviewer_name = get_user_display_name(question.current_reviewer) or 'غير محدد'
        new_reviewer_name = get_user_display_name(new_reviewer) or 'غير محدد'
        stage = question.current_approval_stage

        question.current_reviewer = new_reviewer
        question.save(update_fields=['current_reviewer'])

        note = (comment or '').strip() or f"تحويل المراجعة من ({old_reviewer_name}) إلى ({new_reviewer_name})"
        QuestionApprovalAction.objects.create(
            question=question,
            workflow=question.approval_workflow,
            action=QuestionApprovalAction.ActionTypeChoices.REASSIGN,
            from_stage=stage,
            from_stage_order=stage.stage_order if stage else question.current_stage_order,
            from_stage_name=stage.name if stage else 'قيد المراجعة',
            to_stage=stage,
            to_stage_order=stage.stage_order if stage else question.current_stage_order,
            to_stage_name=stage.name if stage else 'قيد المراجعة',
            actor=actor,
            target_user=new_reviewer,
            comment=note,
        )

        AuditLog.objects.create(
            user=actor,
            action=AuditLog.ActionChoices.REASSIGN,
            resource_type='Question',
            resource_id=str(question.id),
            description=f"إعادة إسناد مراجعة السؤال #{question.id}: {note}",
        )
        return question


def preload_workflow_stages_map(workflow_ids):
    """Batch preload active ordered stages for a set of workflow IDs (zero N+1 queries)."""
    wf_ids = {wid for wid in workflow_ids if wid}
    if not wf_ids:
        return {}
    stages = (
        QuestionApprovalStage.objects.filter(
            workflow_id__in=wf_ids,
            is_active=True,
            is_deleted=False,
        )
        .select_related('assigned_user', 'backup_user')
        .order_by('workflow_id', 'stage_order', 'id')
    )
    mapping = {wid: [] for wid in wf_ids}
    for st in stages:
        mapping.setdefault(st.workflow_id, []).append(st)
    return mapping


def build_question_workflow_summary(question, user=None, stages_map=None):
    """
    Build a rich, zero-N+1 workflow state summary for list tables and detail dialogs.
    """
    wf_id = getattr(question, 'approval_workflow_id', None)
    wf = getattr(question, 'approval_workflow', None) if wf_id else None
    current_stage = getattr(question, 'current_approval_stage', None)
    current_order = getattr(question, 'current_stage_order', 0) or 0

    if stages_map is not None and wf_id:
        stages = stages_map.get(wf_id, [])
    elif wf:
        stages = get_ordered_active_stages(wf)
    else:
        stages = []

    total_stages = len(stages)
    stage_position = 0
    next_stage = None
    prev_stage = None

    if current_stage and stages:
        for idx, st in enumerate(stages):
            if st.id == current_stage.id:
                stage_position = idx + 1
                if idx + 1 < total_stages:
                    next_stage = stages[idx + 1]
                if idx - 1 >= 0:
                    prev_stage = stages[idx - 1]
                break
        if stage_position == 0:
            # Fallback by stage_order if stage record was replaced
            earlier = [st for st in stages if st.stage_order < current_stage.stage_order]
            later = [st for st in stages if st.stage_order > current_stage.stage_order]
            stage_position = len(earlier) + 1
            prev_stage = earlier[-1] if earlier else None
            next_stage = later[0] if later else None

    is_pending = question.status in (Question.StatusChoices.PENDING, Question.StatusChoices.DEPT_HEAD_REVIEW)
    is_approved = question.status == Question.StatusChoices.APPROVED
    is_rejected = question.status == Question.StatusChoices.REJECTED
    is_draft = question.status == Question.StatusChoices.DRAFT
    has_return_note = bool(getattr(question, 'returned_reason', None))

    # Build human-readable stage badge text
    if is_approved:
        stage_badge_text = 'معتمد نهائياً'
    elif is_rejected:
        stage_badge_text = 'مُعاد للمُعدّ للتعديل'
    elif is_draft:
        stage_badge_text = 'مسودة عند المُعدّ'
    elif is_pending and current_stage:
        pos_txt = f" ({stage_position}/{total_stages})" if total_stages else ""
        stage_badge_text = f"{current_stage.name}{pos_txt}"
    elif is_pending:
        stage_badge_text = 'قيد المراجعة'
    else:
        stage_badge_text = question.status

    stages_chain = []
    for idx, st in enumerate(stages):
        pos = idx + 1
        if is_approved:
            st_state = 'completed'
        elif is_pending and current_stage:
            if st.stage_order < current_stage.stage_order:
                st_state = 'completed'
            elif st.id == current_stage.id or st.stage_order == current_stage.stage_order:
                st_state = 'returned' if has_return_note else 'current'
            else:
                st_state = 'upcoming'
        else:
            st_state = 'upcoming'

        stages_chain.append({
            'id': st.id,
            'position': pos,
            'stage_order': st.stage_order,
            'name': st.name,
            'assigned_user_id': st.assigned_user_id,
            'assigned_user_name': get_user_display_name(st.assigned_user),
            'require_checklist': st.require_checklist,
            'state': st_state,
        })

    self_review_blocked = bool(
        is_pending
        and user
        and is_self_review_blocked(question, user, workflow=wf)
    )
    can_review = can_user_review_question(question, user, workflow=wf) if user else False
    can_edit = can_user_edit_question(question, user) if user else False
    can_submit = can_user_submit_question(question, user) if user else False
    can_revoke_final = bool(
        is_approved
        and user
        and getattr(user, 'is_authenticated', False)
        and (is_workflow_admin(user) or question.reviewer_id == user.id)
    )

    return {
        'workflow_id': wf_id,
        'workflow_name': wf.name if wf else None,
        'total_stages': total_stages,
        'stage_position': stage_position,
        'current_stage_id': current_stage.id if current_stage else None,
        'current_stage_order': current_order,
        'current_stage_name': current_stage.name if current_stage else None,
        'current_reviewer_id': question.current_reviewer_id,
        'current_reviewer_name': get_user_display_name(getattr(question, 'current_reviewer', None)),
        'stage_badge_text': stage_badge_text,
        'require_checklist': bool(current_stage.require_checklist) if current_stage else False,
        'is_final_stage': bool(is_pending and next_stage is None),
        'next_stage_id': next_stage.id if next_stage else None,
        'next_stage_name': next_stage.name if next_stage else None,
        'next_reviewer_name': get_user_display_name(next_stage.assigned_user) if next_stage else None,
        'prev_stage_id': prev_stage.id if prev_stage else None,
        'prev_stage_name': prev_stage.name if prev_stage else None,
        'prev_reviewer_name': get_user_display_name(prev_stage.assigned_user) if prev_stage else None,
        'returns_to_author': bool(is_pending and prev_stage is None),
        'is_returned': has_return_note,
        'returned_reason': question.returned_reason,
        'returned_by_name': get_user_display_name(getattr(question, 'returned_by', None)),
        'returned_at': question.returned_at,
        'can_user_review': can_review,
        'self_review_blocked': self_review_blocked,
        'can_user_edit': can_edit,
        'can_user_submit': can_submit,
        'can_user_revoke_final': can_revoke_final,
        'stages_chain': stages_chain,
    }


def serialize_question_approval_history(question):
    actions = (
        QuestionApprovalAction.objects.filter(question=question, is_deleted=False)
        .select_related('actor', 'target_user', 'workflow', 'checklist')
        .order_by('created_at', 'id')
    )
    return [
        {
            'id': act.id,
            'action': act.action,
            'action_display': act.get_action_display(),
            'from_stage_order': act.from_stage_order,
            'from_stage_name': act.from_stage_name,
            'to_stage_order': act.to_stage_order,
            'to_stage_name': act.to_stage_name,
            'actor_id': act.actor_id,
            'actor_name': get_user_display_name(act.actor) or 'النظام',
            'target_user_id': act.target_user_id,
            'target_user_name': get_user_display_name(act.target_user),
            'comment': act.comment,
            'has_checklist': bool(act.checklist_id),
            'created_at': act.created_at,
        }
        for act in actions
    ]
