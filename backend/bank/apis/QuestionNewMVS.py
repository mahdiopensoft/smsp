from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS
from bank.apis.mixins import RequestContextSerializerMixin
from bank.models.Question import Question
from bank.models.QuestionMetrics import QuestionMetrics
from bank.models.AuditLog import AuditLog
from bank.models.AdvancedQuestionStructures import MatchingPair, OrderingItem, BlankAnswer, CaseStudySubQuestion
from bank.serializers.Question import QuestionSerializer
from bank.serializers.Answer import AnswerSerializer
from bank.utils.similarity_checker import check_question_similarity
from bank.services.approval_workflow_service import (
    ApprovalWorkflowError,
    build_question_workflow_summary,
    can_user_edit_question,
    get_user_display_name,
    is_workflow_admin,
    serialize_question_approval_history,
    submit_question_for_review,
)
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework import status
from django.db import transaction

class QuestionNewMVS(RequestContextSerializerMixin, AllMVS):
    """
    Dedicated ModelViewSet for Question Creation & Single Question Editing.
    Endpoint: /api/bank/question-new/
    Used by: QuestionNewView.vue
    """
    queryset = Question.objects.select_related(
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
        'school_lesson__unit', 'semester',
        'school_lesson__unit__school_subject',
        'school_lesson__unit__class_subject__school_subject',
        'school_lesson__unit__class_subject__subject',
        'school_lesson__unit__class_subject__class_track__level',
        'institute_lesson',
        'institute_lesson__subject',
        'institute_lesson__unit',
        'institute_lesson__unit__subject__field',
        'createdBy',
        'reviewer',
        'approval_workflow',
        'current_approval_stage',
        'current_approval_stage__assigned_user',
        'current_approval_stage__backup_user',
        'current_reviewer',
        'returned_by',
    ).prefetch_related('options', 'matching_pairs', 'ordering_items', 'blank_answers', 'case_study_sub_questions')
    serializer_class = QuestionSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        user = getattr(self.request, 'user', None)
        if user and user.is_authenticated and not is_workflow_admin(user):
            # Authors can retrieve/edit their own questions, or reviewers with can_edit_question
            from django.db.models import Q

            qs = qs.filter(
                Q(createdBy=user)
                | Q(current_reviewer=user, current_approval_stage__can_edit_question=True)
                | Q(current_approval_stage__backup_user=user, current_approval_stage__can_edit_question=True)
            )
        return qs

    def perform_create(self, serializer):
        user = self.request.user if self.request.user.is_authenticated else None
        requested_status = serializer.validated_data.get('status') or self.request.data.get('status')
        submit_now = (
            bool(self.request.data.get('submit_for_review'))
            or requested_status == Question.StatusChoices.PENDING
        )

        # Never allow creating a question directly as APPROVED; always start as DRAFT and route through workflow
        serializer.validated_data['status'] = Question.StatusChoices.DRAFT

        with transaction.atomic():
            question = serializer.save(createdBy=user)
            QuestionMetrics.objects.get_or_create(question=question)

            AuditLog.objects.create(
                user=user,
                action=AuditLog.ActionChoices.CREATE,
                resource_type='Question',
                resource_id=str(question.id),
                description=f"إنشاء سؤال جديد #{question.id} ({question.questionType})",
            )

            if submit_now:
                try:
                    submit_question_for_review(question, actor=user, allow_from_create=True)
                    question.refresh_from_db()
                except ApprovalWorkflowError as exc:
                    raise ValidationError({'detail': exc.message, 'message': exc.message})

    def perform_update(self, serializer):
        user = self.request.user if self.request.user.is_authenticated else None
        instance = serializer.instance

        if not can_user_edit_question(instance, user):
            if instance.status == Question.StatusChoices.APPROVED or getattr(instance, 'is_locked', False):
                raise PermissionDenied("لا يمكن تعديل سؤال معتمد نهائياً؛ يمكنك إنشاء إصدار جديد منه.")
            if instance.status == Question.StatusChoices.PENDING:
                raise PermissionDenied("لا يمكن تعديل السؤال أثناء وجوده قيد المراجعة لدى المحكّمين.")
            raise PermissionDenied("لا تملك صلاحية تعديل هذا السؤال.")

        requested_status = serializer.validated_data.get('status') or self.request.data.get('status')
        is_submittable_status = instance.status in (
            Question.StatusChoices.DRAFT,
            Question.StatusChoices.REJECTED,
            Question.StatusChoices.IMPORTED,
        )
        should_submit = is_submittable_status and (
            bool(self.request.data.get('submit_for_review'))
            or requested_status == Question.StatusChoices.PENDING
        )

        # Prevent raw status tampering to APPROVED or unauthorized status jumps
        if 'status' in serializer.validated_data:
            if serializer.validated_data['status'] == Question.StatusChoices.DRAFT and instance.status in (
                Question.StatusChoices.DRAFT,
                Question.StatusChoices.REJECTED,
            ):
                pass
            else:
                serializer.validated_data['status'] = instance.status

        with transaction.atomic():
            question = serializer.save()

            metrics, _ = QuestionMetrics.objects.get_or_create(question=question)
            metrics.edit_count += 1
            metrics.save(update_fields=['edit_count'])

            AuditLog.objects.create(
                user=user,
                action=AuditLog.ActionChoices.UPDATE,
                resource_type='Question',
                resource_id=str(question.id),
                description=f"تعديل بيانات السؤال #{question.id}",
            )

            if should_submit:
                try:
                    submit_question_for_review(question, actor=user)
                    question.refresh_from_db()
                except ApprovalWorkflowError as exc:
                    raise ValidationError({'detail': exc.message, 'message': exc.message})

    @action(detail=False, methods=['post'])
    def check_similarity(self, request):
        """API to check text similarity for duplicate detection."""
        content = request.data.get('content', '')
        lesson_id = request.data.get('lesson_id')
        exclude_id = request.data.get('exclude_id')
        threshold = float(request.data.get('threshold', 0.80))
        
        result = check_question_similarity(
            content_text=content,
            lesson_id=lesson_id,
            threshold=threshold,
            exclude_question_id=exclude_id
        )
        return Response(result)

    @action(detail=True, methods=['get'])
    def details(self, request, pk=None):
        question = self.get_object()
        
        # 1. Format clean answers array
        answers = []
        for opt in question.options.all():
            answers.append({
                'id': opt.id,
                'text': opt.text,
                'isTrue': opt.isTrue,
                'latex': opt.latex,
            })
        
        resolved_image = (
            question.image.url
            if getattr(question, 'image', None) and hasattr(question.image, 'url')
            else (question.image if isinstance(question.image, str) else None)
        )
        if not resolved_image and getattr(question, 'media_asset', None) and question.media_asset.file:
            resolved_image = question.media_asset.file.url

        # 2. Build exact needed fields payload
        data = {
            'id': question.id,
            'content': question.content,
            'difficulty': question.difficulty,
            'bloomLevel': question.bloomLevel,
            'defaultMark': question.defaultMark,
            'expected_time_minutes': question.expected_time_minutes,
            'image': resolved_image,
            'media_asset': question.media_asset_id,
            'school_objectives': list(question.school_objectives.values_list('id', flat=True)),
            'is_suitable_for_deaf_mute': bool(question.is_suitable_for_deaf_mute),
            'questionType': question.questionType,
            'status': question.status,
            'rejectionReason': question.rejectionReason,
            'returned_reason': question.returned_reason or question.rejectionReason,
            'returned_by_name': get_user_display_name(getattr(question, 'returned_by', None)),
            'returned_at': question.returned_at,
            'approval_summary': build_question_workflow_summary(question, user=request.user),
            'approval_history': serialize_question_approval_history(question),
            'institution_type': question.institution_type or 'school',
            'answers': answers,
            'matching_pairs': [
                {'id': mp.id, 'left_text': mp.left_text, 'right_text': mp.right_text, 'order': mp.order}
                for mp in question.matching_pairs.all()
            ],
            'ordering_items': [
                {'id': oi.id, 'text': oi.text, 'correct_position': oi.correct_position}
                for oi in question.ordering_items.all()
            ],
            'blank_answers': [
                {'id': ba.id, 'blank_index': ba.blank_index, 'accepted_answers': ba.accepted_answers, 'is_case_sensitive': ba.is_case_sensitive}
                for ba in question.blank_answers.all()
            ],
            # Academic Hierarchy IDs
            'college_id': None,
            'department_id': None,
            'specialization_id': None,
            'semester_subject_id': None,
            'semester_id': question.semester_id or None,
            'stage_id': None,
            'class_track_id': None,
            'subject_id': None,
            'unit_id': None,
            'lesson': None,
        }

        target_inst = getattr(question, 'institution_type', None) or 'school'
        data['institution_type'] = target_inst

        if target_inst == 'school':
            lesson = getattr(question, 'school_lesson', None) or getattr(question, 'lesson', None)
        elif target_inst == 'institute':
            lesson = getattr(question, 'institute_lesson', None) or getattr(question, 'lesson', None)
        else:
            lesson = getattr(question, 'lesson', None) or getattr(question, 'school_lesson', None) or getattr(question, 'institute_lesson', None)

        if lesson:
            data['lesson'] = lesson.id
            sub_id = getattr(lesson, 'subject_id', None) or getattr(lesson, 'school_subject_id', None)
            if sub_id:
                data['subject_id'] = sub_id
                data['fk_subject'] = sub_id

            unit = getattr(lesson, 'unit', None)
            if unit:
                data['fk_unit'] = unit.id
                data['unit_id'] = unit.id
                
                # Check unit semester (fallback only if question does not store an explicit semester)
                if getattr(unit, 'semester_id', None) and not data.get('semester_id'):
                    data['semester_id'] = unit.semester_id

                # Check school-specific relations
                if target_inst == 'school':
                    class_sub = getattr(unit, 'class_subject', None)
                    school_sub = getattr(unit, 'school_subject', None)
                    if class_sub:
                        resolved_sub_id = (
                            getattr(class_sub, 'school_subject_id', None)
                            or getattr(class_sub, 'subject_id', None)
                            or getattr(school_sub, 'id', None)
                            or data.get('subject_id')
                        )
                        data['fk_subject'] = resolved_sub_id
                        data['subject_id'] = resolved_sub_id
                        if getattr(class_sub, 'semester_id', None) and not data.get('semester_id'):
                            data['semester_id'] = class_sub.semester_id
                        if getattr(class_sub, 'class_track', None):
                            data['class_track_id'] = class_sub.class_track_id
                            if getattr(class_sub.class_track, 'level', None):
                                data['stage_id'] = class_sub.class_track.level.stage
                    elif school_sub:
                        data['fk_subject'] = school_sub.id
                        data['subject_id'] = school_sub.id

                # Check institute-specific relations
                inst_sub = getattr(unit, 'subject', None)
                if target_inst == 'institute' and inst_sub:
                    data['fk_subject'] = inst_sub.id
                    data['subject_id'] = inst_sub.id
                    data['institute_subject_id'] = inst_sub.id
                    if getattr(inst_sub, 'field_id', None):
                        data['institute_field_id'] = inst_sub.field_id

                # Check university-specific relations
                if target_inst == 'university':
                    sem_sub = getattr(unit, 'semester_subject', None)
                    if sem_sub:
                        data['fk_subject'] = sem_sub.fk_subject_id
                        data['subject_id'] = sem_sub.fk_subject_id
                        data['semester_subject_id'] = sem_sub.id
                        if getattr(sem_sub, 'semester_id', None) and not data.get('semester_id'):
                            data['semester_id'] = sem_sub.semester_id
                        if getattr(sem_sub, 'fk_specialization', None):
                            spec = sem_sub.fk_specialization
                            data['specialization_id'] = spec.id
                            data['department_id'] = getattr(spec, 'fk_section_id', None)
                            data['college_id'] = getattr(spec, 'fk_college_id', None)

        # Fallback 1: If university fields are missing, try resolving from subject ONLY for university questions
        if target_inst == 'university' and not data.get('semester_subject_id'):
            sub_id = data.get('subject_id') or getattr(lesson, 'subject_id', None)
            if sub_id:
                from django.db.models import Q
                from academic.models.universities.UniversitySemesterSubject import UniversitySemesterSubject as SemesterSubject
                sem_sub = SemesterSubject.objects.filter(Q(fk_subject_id=sub_id) | Q(course_id=sub_id)).select_related(
                    'fk_specialization__fk_college', 'fk_specialization__fk_section'
                ).first()
                if sem_sub:
                    data['semester_subject_id'] = sem_sub.id
                    data['subject_id'] = sem_sub.fk_subject_id
                    data['fk_subject'] = sem_sub.fk_subject_id
                    if getattr(sem_sub, 'semester_id', None) and not data.get('semester_id'):
                        data['semester_id'] = sem_sub.semester_id
                    if sem_sub.fk_specialization:
                        data['specialization_id'] = sem_sub.fk_specialization_id
                        data['department_id'] = sem_sub.fk_specialization.fk_section_id
                        data['college_id'] = sem_sub.fk_specialization.fk_college_id

        # Fallback 2: If school fields are missing, try resolving from subject ONLY for school questions
        if target_inst == 'school' and not data.get('class_track_id'):
            sub_id = (
                data.get('subject_id')
                or getattr(lesson, 'school_subject_id', None)
                or getattr(lesson, 'subject_id', None)
            )
            if sub_id:
                from django.db.models import Q
                from academic.models.schools.SchoolClassSubject import SchoolClassSubject
                cs = SchoolClassSubject.objects.filter(
                    Q(school_subject_id=sub_id) | Q(subject_id=sub_id)
                ).select_related(
                    'class_track__level'
                ).first()
                if cs:
                    resolved_sub_id = cs.school_subject_id or cs.subject_id or sub_id
                    data['subject_id'] = resolved_sub_id
                    data['fk_subject'] = resolved_sub_id
                    if getattr(cs, 'semester_id', None) and not data.get('semester_id'):
                        data['semester_id'] = cs.semester_id
                    if cs.class_track:
                        data['class_track_id'] = cs.class_track_id
                        if cs.class_track.level:
                            data['stage_id'] = cs.class_track.level.stage

        # Final check on institution_type
        if getattr(question, 'institution_type', None) == 'institute' or target_inst == 'institute':
            data['institution_type'] = 'institute'
        elif target_inst == 'school':
            data['institution_type'] = 'school'
        elif target_inst == 'university':
            data['institution_type'] = 'university'
        elif data.get('semester_subject_id') or data.get('college_id'):
            data['institution_type'] = 'university'
        elif data.get('stage_id') or data.get('class_track_id'):
            data['institution_type'] = 'school'
        else:
            data['institution_type'] = getattr(question, 'institution_type', 'school') or 'school'

        return Response(data)
