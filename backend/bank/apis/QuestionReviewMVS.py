from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Exists, OuterRef, Q
from rest_framework import status
from rest_framework.decorators import action
from rest_framework.response import Response

from OpenSoftCoreV41.utils.helpers.exceptions import ValidationException
from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS
from OpenSoftCoreV41.utils.model_view_set.query_set import QuerySetForOrderingAndSearchMVS
from OpenSoftCoreV41.utils.services.ordering import ModelQuerySetForOrderingAndSearchMVS
from bank.apis.mixins import QuestionAuditTrailMixin, RequestContextSerializerMixin
from bank.models.ApprovalWorkflow import QuestionApprovalAction, QuestionApprovalStage
from bank.models.Question import Question
from bank.serializers.Question import QuestionSerializer
from bank.services.approval_workflow_service import (
    ApprovalWorkflowError,
    approve_current_stage,
    build_question_workflow_summary,
    get_user_display_name,
    is_workflow_admin,
    reassign_question_reviewer,
    return_question_to_previous,
    revoke_final_approval,
    serialize_question_approval_history,
)


class QuestionReviewMVS(QuestionAuditTrailMixin, RequestContextSerializerMixin, AllMVS):
    """
    Dedicated ModelViewSet for Dynamic Multi-Stage Question Review Queue.
    Endpoint: /api/bank/question-review/
    Used by: ReviewQueueView.vue
    """

    DETAIL_ACTIONS = (
        'retrieve',
        'approve',
        'return_previous',
        'reject',
        'revoke_final',
        'reassign',
        'approval_history',
        'audit_trail',
        'escalate_dept_head',
    )

    queryset = (
        Question.objects.filter(source_origin=Question.SourceOriginChoices.BANK)
        .select_related(
            'lesson',
            'lesson__subject',
            'lesson__unit',
            'lesson__unit__semester_subject__fk_subject',
            'lesson__unit__semester_subject__course',
            'lesson__unit__semester_subject__fk_specialization__fk_college',
            'lesson__unit__semester_subject__fk_specialization__fk_section',
            'lesson__unit__semester_subject__semester',
            'school_lesson',
            'school_lesson__school_subject',
            'school_lesson__unit',
            'school_lesson__unit__school_subject',
            'school_lesson__unit__class_subject__subject',
            'school_lesson__unit__class_subject__school_subject',
            'school_lesson__unit__class_subject__class_track',
            'school_lesson__unit__class_subject__class_track__level',
            'institute_lesson',
            'institute_lesson__subject',
            'institute_lesson__unit',
            'institute_lesson__unit__subject__field',
            'institute_lesson__unit__curriculum__specialization',
            'createdBy',
            'reviewer',
            'approval_workflow',
            'current_approval_stage',
            'current_approval_stage__assigned_user',
            'current_approval_stage__backup_user',
            'current_reviewer',
            'returned_by',
            'metrics',
        )
        .prefetch_related('options', 'review_checklists')
    )
    serializer_class = QuestionSerializer
    fields_4_search = ['content', 'description']
    filterset_fields = {
        'status': ['exact', 'in'],
        'difficulty': ['exact', 'in'],
        'questionType': ['exact', 'in'],
        'bloomLevel': ['exact', 'in'],
        'institution_type': ['exact', 'in'],
        'lesson': ['exact'],
        'lesson__subject': ['exact'],
        'lesson__unit': ['exact'],
        'lesson__unit__semester_subject': ['exact'],
        'lesson__unit__semester_subject__fk_subject': ['exact'],
        'lesson__unit__semester_subject__course': ['exact'],
        'lesson__unit__semester_subject__fk_specialization': ['exact'],
        'lesson__unit__semester_subject__fk_specialization__fk_college': ['exact'],
        'lesson__unit__semester_subject__fk_specialization__fk_section': ['exact'],
    }

    def _apply_school_filters(self, qs, stage, class_track):
        if not stage and not class_track:
            return qs

        from academic.choices.school_choices import normalize_stage_value
        from academic.models.schools.SchoolClassSubject import SchoolClassSubject
        from academic.models.schools.SchoolLesson import SchoolLesson
        from academic.models.universities.UniversityLesson import UniversityLesson

        scs_qs = SchoolClassSubject.objects.filter(is_deleted=False)
        stage_val = normalize_stage_value(stage)
        if stage_val is not None:
            scs_qs = scs_qs.filter(class_track__level__stage=stage_val)
        if class_track:
            scs_qs = scs_qs.filter(class_track_id=class_track)

        scs_rows = list(scs_qs.values_list('id', 'school_subject_id'))
        if not scs_rows:
            return qs.none()

        cs_ids = [row[0] for row in scs_rows]
        school_subj_ids = list({row[1] for row in scs_rows if row[1]})

        sl_query = Q(unit__class_subject_id__in=cs_ids)
        ul_query = Q(unit__class_subject_id__in=cs_ids)
        if school_subj_ids:
            sl_query |= Q(unit__school_subject_id__in=school_subj_ids) | Q(school_subject_id__in=school_subj_ids)
            ul_query |= Q(unit__school_subject_id__in=school_subj_ids)

        sl_ids = list(SchoolLesson.objects.filter(sl_query).values_list('id', flat=True))
        ul_ids = list(UniversityLesson.objects.filter(ul_query).values_list('id', flat=True))
        if not sl_ids and not ul_ids:
            return qs.none()

        match_q = Q()
        if sl_ids:
            match_q |= Q(school_lesson_id__in=sl_ids)
        if ul_ids:
            match_q |= Q(lesson_id__in=ul_ids)
        return qs.filter(match_q)

    def _apply_institute_filters(self, qs, params):
        inst_field = params.get('field') or params.get('institute_field')
        inst_edu_system = params.get('institute_education_system') or params.get('education_system')
        inst_specialization = params.get('institute_specialization')
        inst_subject = params.get('institute_subject')

        if not any([inst_field, inst_edu_system, inst_specialization, inst_subject]):
            return qs

        from academic.models.institutes.InstituteCurriculumSubject import InstituteCurriculumSubject
        from academic.models.institutes.InstituteLesson import InstituteLesson

        qs = qs.filter(institution_type='institute')
        il_qs = InstituteLesson.objects.all()

        if inst_field:
            il_qs = il_qs.filter(
                Q(unit__subject__field_id=inst_field)
                | Q(subject__field_id=inst_field)
                | Q(unit__curriculum__specialization__field_id=inst_field)
            )

        if inst_edu_system or inst_specialization:
            ics_qs = InstituteCurriculumSubject.objects.filter(is_deleted=False)
            if inst_edu_system:
                ics_qs = ics_qs.filter(curriculum__specialization__education_system_id=inst_edu_system)
            if inst_specialization:
                ics_qs = ics_qs.filter(curriculum__specialization_id=inst_specialization)
            matching_subj_ids = list(ics_qs.values_list('subject_id', flat=True).distinct())

            spec_q = Q()
            if inst_edu_system:
                spec_q &= Q(unit__curriculum__specialization__education_system_id=inst_edu_system)
            if inst_specialization:
                spec_q &= Q(unit__curriculum__specialization_id=inst_specialization)
            if matching_subj_ids:
                spec_q = spec_q | Q(unit__subject_id__in=matching_subj_ids) | Q(subject_id__in=matching_subj_ids)
            elif not (inst_edu_system or inst_specialization):
                return qs.none()
            il_qs = il_qs.filter(spec_q)

        if inst_subject:
            il_qs = il_qs.filter(Q(unit__subject_id=inst_subject) | Q(subject_id=inst_subject))

        il_ids = list(il_qs.values_list('id', flat=True))
        return qs.filter(institute_lesson_id__in=il_ids) if il_ids else qs.none()

    def _apply_academic_filters(self, qs, params):
        inst_type = params.get('institution_type')
        if inst_type and inst_type != 'all':
            qs = qs.filter(institution_type=inst_type)

        for param_key in ('difficulty', 'questionType', 'bloomLevel'):
            val = params.get(param_key)
            if val not in (None, ''):
                qs = qs.filter(**{param_key: val})

        # University filters
        college = params.get('college') or params.get('fk_college')
        if college:
            qs = qs.filter(lesson__unit__semester_subject__fk_specialization__fk_college_id=college)

        department = params.get('department') or params.get('fk_department') or params.get('section')
        if department:
            qs = qs.filter(lesson__unit__semester_subject__fk_specialization__fk_section_id=department)

        specialization = params.get('specialization') or params.get('fk_specialization')
        if specialization:
            qs = qs.filter(lesson__unit__semester_subject__fk_specialization_id=specialization)

        semester_subject = params.get('semester_subject') or params.get('fk_semester_subject')
        if semester_subject:
            qs = qs.filter(lesson__unit__semester_subject_id=semester_subject)

        # School & Institute filters
        qs = self._apply_school_filters(qs, params.get('stage'), params.get('class_track'))
        qs = self._apply_institute_filters(qs, params)

        subject = params.get('subject') or params.get('school_subject')
        if subject:
            school_subject_q = (
                Q(school_lesson__unit__class_subject__school_subject_id=subject)
                | Q(school_lesson__unit__class_subject__subject_id=subject)
                | Q(school_lesson__unit__school_subject_id=subject)
                | Q(school_lesson__school_subject_id=subject)
                | Q(lesson__unit__school_subject_id=subject)
                | Q(lesson__unit__class_subject__school_subject_id=subject)
                | Q(lesson__unit__class_subject__subject_id=subject)
                | Q(lesson__subject_id=subject)
            )
            univ_subject_q = (
                Q(lesson__unit__semester_subject__fk_subject_id=subject)
                | Q(lesson__subject_id=subject)
                | Q(lesson__unit__semester_subject__course_id=subject)
            )
            inst_subject_q = (
                Q(institute_lesson__unit__subject_id=subject)
                | Q(institute_lesson__subject_id=subject)
                | Q(lesson__subject_id=subject)
            )
            if inst_type == 'school':
                qs = qs.filter(school_subject_q)
            elif inst_type == 'university':
                qs = qs.filter(univ_subject_q)
            elif inst_type == 'institute':
                qs = qs.filter(inst_subject_q)
            else:
                qs = qs.filter(school_subject_q | univ_subject_q | inst_subject_q)

        unit = params.get('unit') or params.get('lesson__unit')
        if unit:
            if inst_type == 'school':
                qs = qs.filter(Q(school_lesson__unit_id=unit) | Q(lesson__unit_id=unit))
            elif inst_type == 'institute':
                qs = qs.filter(Q(institute_lesson__unit_id=unit) | Q(lesson__unit_id=unit))
            elif inst_type == 'university':
                qs = qs.filter(lesson__unit_id=unit)
            else:
                qs = qs.filter(
                    Q(school_lesson__unit_id=unit)
                    | Q(institute_lesson__unit_id=unit)
                    | Q(lesson__unit_id=unit)
                )

        search = (params.get('search') or '').strip()
        if search:
            search_q = (
                Q(content__icontains=search)
                | Q(description__icontains=search)
                | Q(school_lesson__name_ar__icontains=search)
                | Q(school_lesson__school_subject__name_ar__icontains=search)
                | Q(lesson__name_ar__icontains=search)
                | Q(institute_lesson__name_ar__icontains=search)
            )
            clean_id = search.lstrip('#')
            if clean_id.isdigit():
                search_q |= Q(id=int(clean_id))
            qs = qs.filter(search_q)

        return qs

    def get_queryset(self):
        params = self.request.query_params
        search_query = (params.get('search') or '').strip()
        if search_query:
            # Bypass AllMVS SearchUtils CharField-only limitation so Question.content (TextField) is searched cleanly.
            qs = super(QuerySetForOrderingAndSearchMVS, self).get_queryset()
            order_by = params.get('sort_by')
            if order_by:
                try:
                    qs = ModelQuerySetForOrderingAndSearchMVS.apply_ordering_multifields(qs, order_by)
                except ValidationException:
                    raise
                except Exception:
                    raise ValidationException(message='معامل الترتيب غير صالح.')
        else:
            qs = super().get_queryset()

        user = getattr(self.request, 'user', None)
        action_name = getattr(self, 'action', None)

        if not user or not user.is_authenticated:
            return qs.none()

        is_admin = is_workflow_admin(user)

        # For detail actions (approve, return_previous, revoke_final, approval_history, retrieve),
        # scope to questions the user is assigned to, previously acted on, or admin.
        if action_name in self.DETAIL_ACTIONS:
            if is_admin:
                return qs
            acted_subq = Exists(
                QuestionApprovalAction.objects.filter(
                    question_id=OuterRef('pk'),
                    actor_id=user.id,
                    is_deleted=False,
                )
            )
            return qs.annotate(_user_acted=acted_subq).filter(
                Q(current_reviewer=user)
                | Q(current_approval_stage__backup_user=user)
                | Q(reviewer=user)
                | Q(_user_acted=True)
            )

        # List / Queue Modes
        queue_mode = (params.get('queue_mode') or 'my_pending').strip().lower()
        if queue_mode == 'all_monitoring' and not is_admin:
            queue_mode = 'my_pending'

        if queue_mode == 'my_pending':
            assign_q = Q(current_reviewer=user) | Q(current_approval_stage__backup_user=user)
            if is_admin:
                # Include legacy pending questions without a bound stage/reviewer so admin never loses sight of them
                assign_q = assign_q | Q(current_reviewer__isnull=True, current_approval_stage__isnull=True)
            qs = qs.filter(
                status__in=[Question.StatusChoices.PENDING, Question.StatusChoices.DEPT_HEAD_REVIEW]
            ).filter(assign_q)

            if params.get('only_returned') in ('true', '1', 'yes'):
                qs = qs.filter(returned_reason__isnull=False).exclude(returned_reason='')

        elif queue_mode == 'my_history':
            acted_subq = Exists(
                QuestionApprovalAction.objects.filter(
                    question_id=OuterRef('pk'),
                    actor_id=user.id,
                    is_deleted=False,
                )
            )
            qs = qs.annotate(_user_acted=acted_subq).filter(Q(_user_acted=True) | Q(reviewer=user))
            status_val = params.get('status')
            if status_val not in (None, ''):
                qs = qs.filter(status=status_val)

        elif queue_mode == 'all_monitoring':
            status_val = params.get('status')
            if status_val not in (None, ''):
                qs = qs.filter(status=status_val)
            else:
                # Default monitoring view focuses on active review & final/returned questions
                # (excluding private drafts and incomplete bulk-imported questions)
                qs = qs.exclude(
                    status__in=[
                        Question.StatusChoices.DRAFT,
                        Question.StatusChoices.IMPORTED,
                    ]
                )

            reviewer_filter = params.get('current_reviewer') or params.get('reviewer_id')
            if reviewer_filter and str(reviewer_filter).isdigit():
                qs = qs.filter(current_reviewer_id=int(reviewer_filter))

            wf_filter = params.get('workflow') or params.get('approval_workflow')
            if wf_filter and str(wf_filter).isdigit():
                qs = qs.filter(approval_workflow_id=int(wf_filter))

            stage_order = params.get('stage_order')
            if stage_order not in (None, '') and str(stage_order).isdigit():
                qs = qs.filter(current_stage_order=int(stage_order))

        qs = self._apply_academic_filters(qs, params)
        return qs

    @action(detail=False, methods=['get'])
    def stats(self, request):
        """Return live per-reviewer & monitoring queue statistics."""
        user = request.user
        if not user or not user.is_authenticated:
            return Response({})

        is_admin = is_workflow_admin(user)
        base_bank = Question.objects.filter(
            source_origin=Question.SourceOriginChoices.BANK,
            is_deleted=False,
        )

        assign_q = Q(current_reviewer=user) | Q(current_approval_stage__backup_user=user)
        if is_admin:
            assign_q = assign_q | Q(current_reviewer__isnull=True, current_approval_stage__isnull=True)

        my_pending_qs = base_bank.filter(
            status__in=[Question.StatusChoices.PENDING, Question.StatusChoices.DEPT_HEAD_REVIEW]
        ).filter(assign_q)

        my_pending_count = my_pending_qs.count()
        returned_to_me_count = (
            my_pending_qs.filter(returned_reason__isnull=False).exclude(returned_reason='').count()
        )

        my_actions = QuestionApprovalAction.objects.filter(actor=user, is_deleted=False)
        my_approved_count = (
            my_actions.filter(
                action__in=[
                    QuestionApprovalAction.ActionTypeChoices.APPROVE_STAGE,
                    QuestionApprovalAction.ActionTypeChoices.FINAL_APPROVE,
                ]
            )
            .values('question_id')
            .distinct()
            .count()
        )
        my_returned_count = (
            my_actions.filter(
                action__in=[
                    QuestionApprovalAction.ActionTypeChoices.RETURN_TO_PREVIOUS,
                    QuestionApprovalAction.ActionTypeChoices.RETURN_TO_AUTHOR,
                    QuestionApprovalAction.ActionTypeChoices.REVOKE_FINAL_APPROVAL,
                ]
            )
            .values('question_id')
            .distinct()
            .count()
        )

        my_stages_qs = (
            QuestionApprovalStage.objects.filter(
                is_deleted=False,
                is_active=True,
                workflow__is_deleted=False,
                workflow__is_active=True,
            )
            .filter(Q(assigned_user=user) | Q(backup_user=user))
            .select_related('workflow')
            .order_by('workflow_id', 'stage_order')
        )
        my_stages = [
            {
                'id': st.id,
                'name': st.name,
                'stage_order': st.stage_order,
                'workflow_id': st.workflow_id,
                'workflow_name': st.workflow.name,
                'require_checklist': st.require_checklist,
            }
            for st in my_stages_qs
        ]

        return Response(
            {
                'is_admin': is_admin,
                'my_pending_count': my_pending_count,
                'returned_to_me_count': returned_to_me_count,
                'my_approved_count': my_approved_count,
                'my_returned_count': my_returned_count,
                'my_history_count': (
                    my_actions.values('question_id').distinct().count()
                ),
                'all_pending_count': (
                    base_bank.filter(status=Question.StatusChoices.PENDING).count() if is_admin else my_pending_count
                ),
                'pending': my_pending_count,
                'approved': base_bank.filter(status=Question.StatusChoices.APPROVED).count() if is_admin else my_approved_count,
                'rejected': base_bank.filter(status=Question.StatusChoices.REJECTED).count() if is_admin else my_returned_count,
                'my_stages': my_stages,
            }
        )

    @action(detail=True, methods=['get'], url_path='approval-history')
    def approval_history(self, request, pk=None):
        """Retrieve full multi-stage approval history + audit trail for a question."""
        question = self.get_object()
        data = self.get_serializer(question).data
        return Response(
            {
                'success': True,
                'approval_summary': build_question_workflow_summary(question, user=request.user),
                'approval_history': serialize_question_approval_history(question),
                'audit_trail': data.get('audit_trail', []),
            }
        )

    @action(detail=True, methods=['post'])
    def approve(self, request, pk=None):
        """Approve the current stage and advance to the next reviewer (or finalize if last stage)."""
        question = self.get_object()
        checklist_data = request.data.get('checklist')
        comment = request.data.get('comment') or request.data.get('notes') or ''

        try:
            updated, is_final, next_stage = approve_current_stage(
                question,
                actor=request.user,
                checklist_data=checklist_data,
                comment=comment,
            )
        except ApprovalWorkflowError as exc:
            return Response(
                {'success': False, 'error': exc.message, 'message': exc.message},
                status=exc.status_code,
            )

        if is_final:
            msg = "تم الاعتماد النهائي للسؤال وإدراجه رسمياً في بنك الأسئلة."
        else:
            next_user = get_user_display_name(next_stage.assigned_user) if next_stage else ''
            user_part = f" ({next_user})" if next_user else ''
            msg = f"تم اعتماد المرحلة وتحويل السؤال تلقائياً إلى: {next_stage.name}{user_part}"

        return Response(
            {
                'success': True,
                'is_final': is_final,
                'message': msg,
                'approval_summary': build_question_workflow_summary(updated, user=request.user),
                'data': self.get_serializer(updated).data,
            }
        )

    @action(detail=True, methods=['post'], url_path='return-previous')
    def return_previous(self, request, pk=None):
        """
        Cancel approval at current stage and return the question one step backward:
        - Stage K (K >= 2) -> Stage K-1 (previous reviewer)
        - Stage 1 -> Author (for editing & resubmission)
        """
        question = self.get_object()
        reason = (
            request.data.get('reason')
            or request.data.get('comment')
            or request.data.get('rejectionReason')
            or ''
        )

        try:
            updated, prev_stage = return_question_to_previous(
                question,
                actor=request.user,
                reason=reason,
            )
        except ApprovalWorkflowError as exc:
            return Response(
                {'success': False, 'error': exc.message, 'message': exc.message},
                status=exc.status_code,
            )

        if prev_stage:
            prev_user = get_user_display_name(prev_stage.assigned_user) or ''
            user_part = f" ({prev_user})" if prev_user else ''
            msg = f"تم إلغاء الاعتماد وإرجاع السؤال تلقائياً إلى: {prev_stage.name}{user_part}"
        else:
            author_name = get_user_display_name(updated.createdBy) or 'المُعدّ'
            msg = f"تم إرجاع السؤال إلى المُعدّ ({author_name}) لمراجعة الملاحظة والتعديل."

        return Response(
            {
                'success': True,
                'returned_to_author': prev_stage is None,
                'message': msg,
                'approval_summary': build_question_workflow_summary(updated, user=request.user),
                'data': self.get_serializer(updated).data,
            }
        )

    @action(detail=True, methods=['post'])
    def reject(self, request, pk=None):
        """Backward-compatible alias routing through the sequential return engine."""
        return self.return_previous(request, pk=pk)

    @action(detail=True, methods=['post'], url_path='revoke-final')
    def revoke_final(self, request, pk=None):
        """Revoke final approval (if not locked in an approved exam) and return to review."""
        question = self.get_object()
        reason = request.data.get('reason') or request.data.get('comment') or ''

        try:
            updated, target_stage = revoke_final_approval(
                question,
                actor=request.user,
                reason=reason,
            )
        except ApprovalWorkflowError as exc:
            return Response(
                {'success': False, 'error': exc.message, 'message': exc.message},
                status=exc.status_code,
            )

        target_user = get_user_display_name(target_stage.assigned_user) if target_stage else ''
        user_part = f" ({target_user})" if target_user else ''
        return Response(
            {
                'success': True,
                'message': f"تم إلغاء الاعتماد النهائي وإرجاع السؤال إلى: {target_stage.name}{user_part}",
                'approval_summary': build_question_workflow_summary(updated, user=request.user),
                'data': self.get_serializer(updated).data,
            }
        )

    @action(detail=True, methods=['post'])
    def reassign(self, request, pk=None):
        """Admin-only: Reassign an in-flight pending question to another eligible reviewer."""
        question = self.get_object()
        new_reviewer_id = request.data.get('reviewer_id') or request.data.get('assigned_user')
        comment = request.data.get('comment') or request.data.get('reason') or ''

        if not new_reviewer_id:
            return Response(
                {'success': False, 'message': 'يرجى تحديد المستخدم المحكّم الجديد.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        User = get_user_model()
        new_user = User.objects.filter(pk=new_reviewer_id, is_active=True, is_deleted=False).first()
        if not new_user:
            return Response(
                {'success': False, 'message': 'المستخدم المحدد غير موجود أو غير نشط.'},
                status=status.HTTP_404_NOT_FOUND,
            )

        try:
            updated = reassign_question_reviewer(
                question,
                actor=request.user,
                new_reviewer=new_user,
                comment=comment,
            )
        except ApprovalWorkflowError as exc:
            return Response(
                {'success': False, 'error': exc.message, 'message': exc.message},
                status=exc.status_code,
            )

        from bank.apis.ApprovalWorkflowMVS import grant_screen_access_to_user

        grant_screen_access_to_user(new_user, ['review-queue'])

        return Response(
            {
                'success': True,
                'message': f"تمت إعادة إسناد مراجعة السؤال إلى ({get_user_display_name(new_user)}) بنجاح.",
                'approval_summary': build_question_workflow_summary(updated, user=request.user),
                'data': self.get_serializer(updated).data,
            }
        )

    @action(detail=False, methods=['post'], url_path='bulk-approve')
    def bulk_approve(self, request):
        """Sequentially advance multiple pending questions through their respective stages."""
        question_ids = request.data.get('ids') or request.data.get('question_ids', [])
        comment = request.data.get('comment') or ''
        if not question_ids:
            return Response(
                {'success': False, 'message': 'يجب تحديد أسئلة للاعتماد.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        processed = 0
        final_count = 0
        forwarded_count = 0
        errors = []

        with transaction.atomic():
            for qid in question_ids:
                try:
                    _, is_final, _ = approve_current_stage(qid, actor=request.user, comment=comment)
                    processed += 1
                    if is_final:
                        final_count += 1
                    else:
                        forwarded_count += 1
                except ApprovalWorkflowError as exc:
                    errors.append({'id': qid, 'message': exc.message})

        if processed == 0 and errors:
            return Response(
                {'success': False, 'message': errors[0]['message'], 'errors': errors},
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(
            {
                'success': True,
                'count': processed,
                'final_approved': final_count,
                'forwarded': forwarded_count,
                'errors': errors,
                'message': f"تم اعتماد {processed} سؤالاً بنجاح (محوّل للمرحلة التالية: {forwarded_count}، معتمد نهائياً: {final_count}).",
            }
        )

    @action(detail=False, methods=['post'], url_path='bulk-reject')
    def bulk_reject(self, request):
        """Sequentially return multiple pending questions to their previous stage / author."""
        question_ids = request.data.get('ids') or request.data.get('question_ids', [])
        reason = request.data.get('reason') or request.data.get('rejectionReason') or ''
        if not question_ids:
            return Response(
                {'success': False, 'message': 'يجب تحديد أسئلة للإرجاع.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if not (reason or '').strip():
            return Response(
                {'success': False, 'message': 'سبب الإرجاع إجباري.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        processed = 0
        errors = []
        with transaction.atomic():
            for qid in question_ids:
                try:
                    return_question_to_previous(qid, actor=request.user, reason=reason)
                    processed += 1
                except ApprovalWorkflowError as exc:
                    errors.append({'id': qid, 'message': exc.message})

        if processed == 0 and errors:
            return Response(
                {'success': False, 'message': errors[0]['message'], 'errors': errors},
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(
            {
                'success': True,
                'count': processed,
                'errors': errors,
                'message': f"تم إرجاع {processed} سؤالاً إلى المرحلة السابقة بنجاح.",
            }
        )
