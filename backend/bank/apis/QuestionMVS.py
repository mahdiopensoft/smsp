from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS
from OpenSoftCoreV41.utils.model_view_set.query_set import QuerySetForOrderingAndSearchMVS
from OpenSoftCoreV41.utils.services.ordering import ModelQuerySetForOrderingAndSearchMVS
from OpenSoftCoreV41.utils.services.deletion_service_for_api import DeletionService
from OpenSoftCoreV41.utils.helpers.exceptions import ValidationException
from OpenSoftCoreV41.utils.helpers.exceptions.response_handler import ResponseHandler
from bank.apis.mixins import QuestionAuditTrailMixin, RequestContextSerializerMixin
from bank.models.Question import Question
from bank.models.QuestionMetrics import QuestionMetrics
from bank.models.DistractorAnalysis import DistractorAnalysis
from bank.models.QuestionVersion import QuestionVersion
from bank.models.AuditLog import AuditLog
from bank.serializers.Question import QuestionSerializer, QuestionListSerializer
from bank.serializers.Answer import AnswerSerializer
from bank.services.approval_workflow_service import (
    ApprovalWorkflowError,
    build_question_workflow_summary,
    can_user_edit_question,
    is_workflow_admin,
    serialize_question_approval_history,
    submit_question_for_review,
)
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework import status
from django.db import transaction
from django.utils import timezone
from django.db.models import Q

class QuestionMVS(QuestionAuditTrailMixin, RequestContextSerializerMixin, AllMVS):
    """
    Dedicated ModelViewSet exclusively for Question Bank View.
    Endpoint: /api/bank/questions/
    Used by: QuestionBankView.vue
    """
    LIST_ACTIONS = (
        'list', 'filter_paginate', 'filter_by_field_paginate',
        'filter', 'filter_by_fields', 'second_list', 'all', 'select',
    )
    QUESTION_TYPE_ALIASES = {
        'single_choice': Question.TypeChoices.SINGLE_CHOICE,
        'multiple_choice': Question.TypeChoices.MULTIPLE_CHOICE,
        'true_false': Question.TypeChoices.TRUE_FALSE,
        'essay': Question.TypeChoices.ESSAY,
        'fill_blanks': Question.TypeChoices.FILL_BLANK,
        'matching': Question.TypeChoices.MATCHING,
        'ordering': Question.TypeChoices.ORDERING,
        'case_study': Question.TypeChoices.CASE_STUDY,
    }

    queryset = Question.objects.filter(source_origin=Question.SourceOriginChoices.BANK)
    serializer_class = QuestionSerializer
    fields_4_search = ['content', 'description']
    enable_actions = [
        'all', 'select', 'list', 'second_list', 'filter', 'filter_paginate',
        'create', 'update', 'destroy', 'retrieve', 'partial_update'
    ]

    def get_serializer_class(self):
        if getattr(self, 'action', None) in self.LIST_ACTIONS:
            return QuestionListSerializer
        return QuestionSerializer

    def get_serializer(self, *args, **kwargs):
        # AllMVS's CustomListRetrieveMixin hardcodes self.serializer_class and
        # ignores get_serializer_class(); bypass it for lightweight list payloads
        # while relying on RequestContextSerializerMixin for request context.
        self._ensure_serializer_request_context(kwargs)
        if getattr(self, 'action', None) in self.LIST_ACTIONS:
            return QuestionListSerializer(*args, **kwargs)
        return super().get_serializer(*args, **kwargs)

    def _with_optimized_relations(self, qs):
        """Attach only the relations required by the current action."""
        action_name = getattr(self, 'action', None)
        if action_name in self.LIST_ACTIONS:
            return qs.select_related(
                'school_lesson__school_subject',
                'school_lesson__unit__school_subject',
                'school_lesson__unit__class_subject__school_subject',
                'school_lesson__unit__class_subject__subject',
                'institute_lesson__subject',
                'institute_lesson__unit__subject',
                'lesson__subject',
                'lesson__unit__semester_subject__fk_subject',
                'lesson__unit__semester_subject__course',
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
        return qs.select_related(
            'lesson',
            'lesson__subject',
            'lesson__unit',
            'lesson__unit__semester',
            'lesson__unit__semester_subject__fk_subject',
            'lesson__unit__semester_subject__course',
            'lesson__unit__semester_subject__fk_specialization__fk_college',
            'lesson__unit__semester_subject__fk_specialization__fk_section',
            'lesson__unit__semester_subject__semester',
            'school_lesson',
            'school_lesson__school_subject',
            'school_lesson__unit', 'semester',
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
        ).prefetch_related('options', 'distractor_analyses')

    def perform_create(self, serializer):
        user = self.request.user if (self.request and self.request.user and self.request.user.is_authenticated) else None
        serializer.validated_data['status'] = Question.StatusChoices.DRAFT
        question = serializer.save(createdBy=user)
        QuestionMetrics.objects.get_or_create(question=question)
        AuditLog.objects.create(
            user=user,
            action=AuditLog.ActionChoices.CREATE,
            resource_type='Question',
            resource_id=str(question.id),
            description=f"إنشاء سؤال جديد #{question.id} ({question.questionType})"
        )

    def perform_update(self, serializer):
        user = self.request.user if (self.request and self.request.user and self.request.user.is_authenticated) else None
        instance = serializer.instance
        if not can_user_edit_question(instance, user):
            raise PermissionDenied("لا يمكن تعديل هذا السؤال أثناء وجوده قيد المراجعة أو بعد الاعتماد النهائي.")

        requested_status = serializer.validated_data.get('status')
        if requested_status in (Question.StatusChoices.APPROVED, Question.StatusChoices.DEPT_HEAD_REVIEW):
            raise ValidationError({'status': 'لا يمكن اعتماد السؤال مباشرة؛ يجب مروره عبر مسار المحكّمين المعتمد.'})

        submit_via_patch = (
            requested_status == Question.StatusChoices.PENDING
            and instance.status in (
                Question.StatusChoices.DRAFT,
                Question.StatusChoices.REJECTED,
                Question.StatusChoices.IMPORTED,
            )
        )
        if submit_via_patch:
            serializer.validated_data['status'] = instance.status

        question = serializer.save()
        metrics, _ = QuestionMetrics.objects.get_or_create(question=question)
        metrics.edit_count += 1
        metrics.save(update_fields=['edit_count'])
        AuditLog.objects.create(
            user=user,
            action=AuditLog.ActionChoices.UPDATE,
            resource_type='Question',
            resource_id=str(question.id),
            description=f"تعديل بيانات السؤال #{question.id}"
        )
        if submit_via_patch:
            try:
                submit_question_for_review(question, actor=user)
            except ApprovalWorkflowError as exc:
                raise ValidationError({'detail': exc.message, 'message': exc.message})

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        if instance.status == Question.StatusChoices.APPROVED:
            raise PermissionDenied("لا يمكن حذف سؤال معتمد نهائياً؛ يرجى نقله إلى الأرشيف.")
        if instance.status == Question.StatusChoices.PENDING and not is_workflow_admin(request.user):
            raise PermissionDenied("لا يمكن حذف سؤال قيد المراجعة.")

        # Preserve 409 Conflict protection when the question is actively referenced
        # in generated exams or has active derived versions.
        has_external_blockers = (
            instance.exam_appearances.filter(is_deleted=False).exists()
            or instance.versions.filter(is_deleted=False).exists()
            or instance.version_records.filter(is_deleted=False).exists()
            or instance.forked_from_versions.filter(is_deleted=False).exists()
        )
        if has_external_blockers:
            return super().destroy(request, *args, **kwargs)

        user = request.user if (request and request.user and request.user.is_authenticated) else None
        with transaction.atomic():
            # QuestionMetrics is a OneToOneField skipped by SoftDeleteModel's reverse manager scan
            QuestionMetrics.objects.filter(question=instance, is_deleted=False).update(is_deleted=True)
            # Cascade soft-delete cleanly to owned composition children (Answer, MatchingPair, etc.)
            # while recording parent_log so OpenSoftCoreV41 restoration stays intact.
            result = DeletionService.delete_single_object(
                queryset=Question.objects.all_objects(),
                obj_id=instance.pk,
                force_delete=True,
            )
            if result["status"] in (status.HTTP_200_OK, status.HTTP_204_NO_CONTENT):
                AuditLog.objects.create(
                    user=user,
                    action=AuditLog.ActionChoices.DELETE,
                    resource_type='Question',
                    resource_id=str(instance.id),
                    description=f"نقل السؤال #{instance.id} إلى سلة المحذوفات",
                )
        return ResponseHandler._create_response(
            data=result["data"],
            status_code=result["status"],
            success=result["status"] == status.HTTP_200_OK,
        )
    filterset_fields = {
        'status': ['exact', 'in'],
        'difficulty': ['exact', 'in'],
        'questionType': ['exact', 'in'],
        'bloomLevel': ['exact', 'in'],
        'institution_type': ['exact', 'in'],
        'lesson': ['exact'],
        'lesson__subject': ['exact'],
        'lesson__unit': ['exact'],
        'lesson__unit__semester': ['exact'],
        'lesson__unit__semester_subject': ['exact'],
        'lesson__unit__semester_subject__fk_subject': ['exact'],
        'lesson__unit__semester_subject__course': ['exact'],
        'lesson__unit__semester_subject__fk_specialization': ['exact'],
        'lesson__unit__semester_subject__fk_specialization__fk_college': ['exact'],
        'lesson__unit__semester_subject__fk_specialization__fk_section': ['exact'],
    }

    def _apply_school_filters(self, qs, stage, class_track):
        """Filter school questions by stage/class_track via pre-resolved lesson IDs (avoids reverse-FK DISTINCT joins)."""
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
        """Filter institute questions via pre-resolved InstituteLesson IDs (avoids reverse-FK DISTINCT joins)."""
        inst_field = params.get('field') or params.get('institute_field')
        inst_edu_system = params.get('institute_education_system') or params.get('education_system')
        inst_specialization = params.get('institute_specialization')
        inst_subject = params.get('institute_subject')

        if not any([inst_field, inst_edu_system, inst_specialization, inst_subject]):
            return qs

        from academic.models.institutes.InstituteLesson import InstituteLesson
        from academic.models.institutes.InstituteCurriculumSubject import InstituteCurriculumSubject

        qs = qs.filter(institution_type='institute')
        il_qs = InstituteLesson.objects.all()

        if inst_field:
            il_qs = il_qs.filter(
                Q(unit__subject__field_id=inst_field) |
                Q(subject__field_id=inst_field) |
                Q(unit__curriculum__specialization__field_id=inst_field)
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
        if inst_subject and not any([inst_field, inst_edu_system, inst_specialization]):
            match_q = Q(lesson__subject_id=inst_subject)
            if il_ids:
                match_q |= Q(institute_lesson_id__in=il_ids)
            return qs.filter(match_q)
        return qs.filter(institute_lesson_id__in=il_ids) if il_ids else qs.none()

    def get_queryset(self):
        params = self.request.query_params
        search_query = (params.get('search') or '').strip()

        if search_query:
            # AllMVS SearchUtils only matches CharField and skips TextField (Question.content).
            # Bypass only QuerySetForOrderingAndSearchMVS for search requests while preserving
            # standard ordering and applying forward-FK-only search across Question.content.
            qs = super(QuerySetForOrderingAndSearchMVS, self).get_queryset()
            order_by = params.get('sort_by')
            if order_by:
                try:
                    qs = ModelQuerySetForOrderingAndSearchMVS.apply_ordering_multifields(qs, order_by)
                except ValidationException:
                    raise
                except Exception:
                    raise ValidationException(message='معامل الترتيب غير صالح.')

            search_q = (
                Q(content__icontains=search_query)
                | Q(description__icontains=search_query)
                | Q(school_lesson__name_ar__icontains=search_query)
                | Q(school_lesson__school_subject__name_ar__icontains=search_query)
                | Q(school_lesson__unit__class_subject__school_subject__name_ar__icontains=search_query)
                | Q(lesson__name_ar__icontains=search_query)
                | Q(institute_lesson__name_ar__icontains=search_query)
            )
            clean_id = search_query.lstrip('#')
            if clean_id.isdigit():
                search_q |= Q(id=int(clean_id))
            qs = qs.filter(search_q)
        else:
            qs = super().get_queryset()

        qs = self._with_optimized_relations(qs)
        user = getattr(self.request, 'user', None)

        # 0. Strict Author Ownership Scoping:
        # Standard authors strictly see ONLY their own questions (createdBy = request.user).
        # Superusers/Managers can toggle between scope=mine and scope=all (default all), or filter by created_by.
        if user and user.is_authenticated:
            if not is_workflow_admin(user):
                qs = qs.filter(createdBy=user)
            else:
                scope = (params.get('scope') or '').strip().lower()
                created_by_param = params.get('created_by') or params.get('author')
                if scope == 'mine':
                    qs = qs.filter(createdBy=user)
                elif created_by_param and str(created_by_param).isdigit():
                    qs = qs.filter(createdBy_id=int(created_by_param))

        stage_order_param = params.get('stage_order')
        if stage_order_param not in (None, '') and str(stage_order_param).isdigit():
            qs = qs.filter(current_stage_order=int(stage_order_param))

        # 1. Institution Type Filter
        inst_type = params.get('institution_type')
        if inst_type and inst_type != 'all':
            qs = qs.filter(institution_type=inst_type)

        # Standard attribute filters (also used directly by QuestionBankView GET queries)
        for param_key in ('status', 'difficulty', 'questionType', 'bloomLevel'):
            val = params.get(param_key)
            if val not in (None, ''):
                if param_key == 'questionType':
                    val = self.QUESTION_TYPE_ALIASES.get(str(val).strip(), val)
                qs = qs.filter(**{param_key: val})

        # 2. University Filters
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

        # 3. School Filters
        qs = self._apply_school_filters(qs, params.get('stage'), params.get('class_track'))

        # 4. Institute Filters
        qs = self._apply_institute_filters(qs, params)

        # 5. Subject & Unit Filters (strictly Many-to-One forward FKs -> no row multiplication or DISTINCT)
        subject = params.get('subject') or params.get('school_subject')
        if subject:
            school_subject_q = (
                Q(school_lesson__unit__class_subject__school_subject_id=subject) |
                Q(school_lesson__unit__class_subject__subject_id=subject) |
                Q(school_lesson__unit__school_subject_id=subject) |
                Q(school_lesson__school_subject_id=subject) |
                Q(lesson__unit__school_subject_id=subject) |
                Q(lesson__unit__class_subject__school_subject_id=subject) |
                Q(lesson__unit__class_subject__subject_id=subject) |
                Q(lesson__subject_id=subject)
            )
            univ_subject_q = (
                Q(lesson__unit__semester_subject__fk_subject_id=subject) |
                Q(lesson__subject_id=subject) |
                Q(lesson__unit__semester_subject__course_id=subject)
            )
            inst_subject_q = (
                Q(institute_lesson__unit__subject_id=subject) |
                Q(institute_lesson__subject_id=subject) |
                Q(lesson__subject_id=subject)
            )
            if inst_type == 'school':
                qs = qs.filter(school_subject_q)
            elif inst_type == 'university':
                qs = qs.filter(univ_subject_q)
            elif inst_type == 'institute':
                qs = qs.filter(inst_subject_q)
            else:
                qs = qs.filter(school_subject_q | univ_subject_q | inst_subject_q)

        unit = params.get('unit')
        if unit:
            if inst_type == 'school':
                qs = qs.filter(Q(school_lesson__unit_id=unit) | Q(lesson__unit_id=unit))
            elif inst_type == 'institute':
                qs = qs.filter(Q(institute_lesson__unit_id=unit) | Q(lesson__unit_id=unit))
            elif inst_type == 'university':
                qs = qs.filter(lesson__unit_id=unit)
            else:
                qs = qs.filter(
                    Q(school_lesson__unit_id=unit) |
                    Q(institute_lesson__unit_id=unit) |
                    Q(lesson__unit_id=unit)
                )

        return qs

    @action(detail=True, methods=['get'])
    def details(self, request, pk=None):
        """Retrieve full question details including options, psychometrics, and academic hierarchy."""
        question = self.get_object()
        serializer = self.get_serializer(question)
        data = serializer.data
        
        answers = question.options.all()
        data['answers'] = AnswerSerializer(answers, many=True).data
        
        # Include psychometrics
        metrics, _ = QuestionMetrics.objects.get_or_create(question=question)
        data['metrics'] = {
            'usage_count': metrics.usage_count,
            'last_used_at': metrics.last_used_at,
            'total_correct_answers': metrics.total_correct_answers,
            'total_respondents': metrics.total_respondents,
            'actual_difficulty': metrics.actual_difficulty,
            'discrimination_index': metrics.discrimination_index,
            'point_biserial': metrics.point_biserial,
            'avg_answer_time': metrics.avg_answer_time,
            'rejection_count': metrics.rejection_count,
            'edit_count': metrics.edit_count,
        }
        
        # Distractor analysis
        distractors = DistractorAnalysis.objects.filter(question=question).select_related('answer')
        data['distractor_analysis'] = [
            {
                'answer_id': d.answer_id,
                'answer_text': d.answer.text if d.answer else '',
                'is_correct': d.answer.isTrue if d.answer else False,
                'selection_count': d.selection_count,
                'selection_rate': d.selection_rate,
                'upper_group_rate': d.upper_group_rate,
                'lower_group_rate': d.lower_group_rate,
            }
            for d in distractors
        ]

        lesson = question.school_lesson or question.institute_lesson or question.lesson
        if lesson and getattr(lesson, 'unit', None):
            unit = lesson.unit
            data['fk_unit'] = unit.id
            class_sub = getattr(unit, 'class_subject', None)
            sem_sub = getattr(unit, 'semester_subject', None)
            if class_sub:
                data['fk_subject'] = class_sub.school_subject_id or class_sub.subject_id
            elif getattr(unit, 'school_subject_id', None):
                data['fk_subject'] = unit.school_subject_id
            elif sem_sub:
                data['fk_subject'] = sem_sub.fk_subject_id
            elif getattr(lesson, 'school_subject_id', None):
                data['fk_subject'] = lesson.school_subject_id
            elif getattr(lesson, 'subject_id', None):
                data['fk_subject'] = lesson.subject_id
            else:
                data['fk_subject'] = None
        else:
            data['fk_unit'] = None
            data['fk_subject'] = (
                getattr(lesson, 'school_subject_id', None) or getattr(lesson, 'subject_id', None)
            ) if lesson else None
            
        return Response(data)

    @action(detail=True, methods=['get'], url_path='audit_trail')
    def audit_trail_legacy(self, request, pk=None):
        """Backward-compatible underscore alias returning paginated audit logs."""
        question = self._get_question_for_audit(request)
        return self._paginated_question_audit_response(question, request)

    @action(detail=True, methods=['post'], url_path='submit-for-review')
    def submit_for_review(self, request, pk=None):
        """Submit or resubmit an author's draft/returned question to Stage 1 of the dynamic workflow."""
        question = self.get_object()
        comment = request.data.get('comment') or ''
        try:
            updated = submit_question_for_review(question, actor=request.user, comment=comment)
        except ApprovalWorkflowError as exc:
            return Response(
                {'success': False, 'message': exc.message, 'error': exc.message},
                status=exc.status_code,
            )

        summary = build_question_workflow_summary(updated, user=request.user)
        reviewer_txt = f" ({summary['current_reviewer_name']})" if summary.get('current_reviewer_name') else ''
        stage_txt = summary.get('current_stage_name') or 'المرحلة الأولى'
        return Response({
            'success': True,
            'message': f"تم إرسال السؤال للمراجعة إلى: {stage_txt}{reviewer_txt}",
            'approval_summary': summary,
            'data': QuestionListSerializer(updated, context={'request': request}).data,
        })

    @action(detail=True, methods=['get'], url_path='approval-history')
    def approval_history(self, request, pk=None):
        """Return full multi-stage approval & return tracking history for a question."""
        question = self.get_object()
        return Response({
            'success': True,
            'approval_summary': build_question_workflow_summary(question, user=request.user),
            'approval_history': serialize_question_approval_history(question),
        })

    @action(detail=False, methods=['get'])
    def stats(self, request):
        """Returns statistics for Question Bank stat cards."""
        queryset = self.get_queryset()
        return Response({
            "total": queryset.count(),
            "drafts": queryset.filter(status="مسودة").count(),
            "pending": queryset.filter(status="قيد المراجعة").count(),
            "approved": queryset.filter(status="معتمد").count(),
            "rejected": queryset.filter(status="مرفوض").count(),
            "archived": queryset.filter(status="مؤرشف").count(),
            "disabled": queryset.filter(status="معطل").count(),
        })

    @action(detail=True, methods=['post'])
    def duplicate(self, request, pk=None):
        """Duplicate a question as a new Draft within the same lesson."""
        original = self.get_object()
        with transaction.atomic():
            new_q = Question.objects.create(
                content=f"{original.content}",
                description=original.description,
                institution_type=original.institution_type,
                lesson=original.lesson,
                school_lesson=original.school_lesson,
                institute_lesson=original.institute_lesson,
                difficulty=original.difficulty,
                bloomLevel=original.bloomLevel,
                questionType=original.questionType,
                isTrue=original.isTrue,
                answerText=original.answerText,
                status=Question.StatusChoices.DRAFT,
                defaultMark=original.defaultMark,
                expected_time_minutes=original.expected_time_minutes,
                image=original.image,
                version_number=1,
                createdBy=request.user if request.user.is_authenticated else None
            )
            
            # Duplicate options
            from bank.models.Answer import Answer
            for opt in original.options.all():
                Answer.objects.create(
                    question=new_q,
                    text=opt.text,
                    image=opt.image,
                    latex=opt.latex,
                    isTrue=opt.isTrue,
                    order_index=opt.order_index
                )
            
            # Create blank metrics
            QuestionMetrics.objects.create(question=new_q)
            
            # Audit log
            AuditLog.objects.create(
                user=request.user if request.user.is_authenticated else None,
                action=AuditLog.ActionChoices.DUPLICATE,
                resource_type='Question',
                resource_id=str(new_q.id),
                description=f"استنساخ السؤال #{original.id} إلى سؤال مسودة جديد #{new_q.id}"
            )
            
        return Response({
            "success": True,
            "message": "تم استنساخ السؤال بنجاح",
            "new_question_id": new_q.id
        }, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['post'])
    def archive(self, request, pk=None):
        """Archive a question."""
        question = self.get_object()
        question.status = Question.StatusChoices.ARCHIVED
        question.save(update_fields=['status'])
        
        AuditLog.objects.create(
            user=request.user if request.user.is_authenticated else None,
            action=AuditLog.ActionChoices.ARCHIVE,
            resource_type='Question',
            resource_id=str(question.id),
            description=f"أرشفة السؤال #{question.id}"
        )
        return Response({"success": True, "message": "تمت أرشفة السؤال بنجاح"})

    @action(detail=True, methods=['post'])
    def restore(self, request, pk=None):
        """Restore an archived question back to Draft."""
        question = self.get_object()
        question.status = Question.StatusChoices.DRAFT
        question.save(update_fields=['status'])
        
        AuditLog.objects.create(
            user=request.user if request.user.is_authenticated else None,
            action=AuditLog.ActionChoices.RESTORE,
            resource_type='Question',
            resource_id=str(question.id),
            description=f"استعادة السؤال #{question.id} إلى مسودة"
        )
        return Response({"success": True, "message": "تمت استعادة السؤال إلى مسودة"})

    @action(detail=True, methods=['post'])
    def create_version(self, request, pk=None):
        """Create a new version (v+1) for an approved question."""
        original = self.get_object()
        reason = request.data.get('reason', '')
        
        with transaction.atomic():
            new_version_num = (original.version_number or 1) + 1
            new_q = Question.objects.create(
                content=original.content,
                description=original.description,
                institution_type=original.institution_type,
                lesson=original.lesson,
                school_lesson=original.school_lesson,
                institute_lesson=original.institute_lesson,
                difficulty=original.difficulty,
                bloomLevel=original.bloomLevel,
                questionType=original.questionType,
                isTrue=original.isTrue,
                answerText=original.answerText,
                status=Question.StatusChoices.DRAFT,
                defaultMark=original.defaultMark,
                expected_time_minutes=original.expected_time_minutes,
                image=original.image,
                version_number=new_version_num,
                parent_version=original,
                createdBy=request.user if request.user.is_authenticated else None
            )
            
            # Duplicate options
            from bank.models.Answer import Answer
            for opt in original.options.all():
                Answer.objects.create(
                    question=new_q,
                    text=opt.text,
                    image=opt.image,
                    latex=opt.latex,
                    isTrue=opt.isTrue,
                    order_index=opt.order_index
                )
            
            # Copy old metrics to new version as starting point
            old_metrics = getattr(original, 'metrics', None)
            QuestionMetrics.objects.create(
                question=new_q,
                usage_count=old_metrics.usage_count if old_metrics else 0,
                actual_difficulty=old_metrics.actual_difficulty if old_metrics else None,
                discrimination_index=old_metrics.discrimination_index if old_metrics else None,
                point_biserial=old_metrics.point_biserial if old_metrics else None,
                avg_answer_time=old_metrics.avg_answer_time if old_metrics else None,
                total_correct_answers=old_metrics.total_correct_answers if old_metrics else 0,
                total_respondents=old_metrics.total_respondents if old_metrics else 0,
            )
            
            # Record QuestionVersion link
            QuestionVersion.objects.create(
                original_question=original,
                version_question=new_q,
                version_number=new_version_num,
                change_reason=reason,
                createdBy=request.user if request.user.is_authenticated else None
            )
            
            # Audit log
            AuditLog.objects.create(
                user=request.user if request.user.is_authenticated else None,
                action=AuditLog.ActionChoices.NEW_VERSION,
                resource_type='Question',
                resource_id=str(new_q.id),
                description=f"إنشاء الإصدار {new_version_num} من السؤال #{original.id}"
            )

        return Response({
            "success": True,
            "message": f"تم إنشاء الإصدار {new_version_num} بنجاح",
            "new_question_id": new_q.id
        }, status=status.HTTP_201_CREATED)
