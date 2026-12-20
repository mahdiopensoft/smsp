from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS
from OpenSoftCoreV41.utils.model_view_set.query_set import QuerySetForOrderingAndSearchMVS
from OpenSoftCoreV41.utils.services.ordering import ModelQuerySetForOrderingAndSearchMVS
from OpenSoftCoreV41.utils.services.deletion_service_for_api import DeletionService
from OpenSoftCoreV41.utils.helpers.exceptions import ValidationException
from OpenSoftCoreV41.utils.helpers.exceptions.response_handler import ResponseHandler
from bank.apis.mixins import RequestContextSerializerMixin
from bank.models.Question import Question
from bank.models.QuestionMetrics import QuestionMetrics
from bank.models.AuditLog import AuditLog
from bank.serializers.Question import QuestionSerializer
from bank.services.approval_workflow_service import is_workflow_admin
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from rest_framework import status
from django.db import transaction
from django.db.models import Count, Q


HAS_LESSON_Q = (
    Q(school_lesson__isnull=False)
    | Q(institute_lesson__isnull=False)
    | Q(lesson__isnull=False)
)
MISSING_LESSON_Q = Q(
    school_lesson__isnull=True,
    institute_lesson__isnull=True,
    lesson__isnull=True,
)


class QuestionBulkCompleteMVS(RequestContextSerializerMixin, AllMVS):
    """
    Dedicated ModelViewSet for Two-Phase Bulk Import Data Completion Screen.
    Endpoint: /api/bank/bulk-complete/
    Used by: QuestionBulkCompleteView.vue

    Backend Responsibilities:
    1. Filter and query all bank questions in 'مستورد' (IMPORTED) status across School, University, and Institute.
    2. Server-side calculations of data completeness metrics (Total, Missing Lesson, Ready to Activate).
    3. Atomically assign academic attributes (Sector Lesson, Bloom, Difficulty) across batches of questions.
    4. Guard business validation: Enforce that NO imported question can be moved to 'مسودة' without a Lesson.
    5. Support safe single and bulk soft-deletion of imported questions with owned Answer records.
    6. Log all batch operations in AuditLog.
    """
    queryset = Question.objects.filter(
        status=Question.StatusChoices.IMPORTED,
        source_origin=Question.SourceOriginChoices.BANK,
    ).select_related(
        'lesson',
        'lesson__subject',
        'lesson__unit',
        'lesson__unit__semester_subject__fk_subject',
        'lesson__unit__semester_subject__course',
        'lesson__unit__semester_subject__fk_specialization__fk_college',
        'lesson__unit__semester_subject__fk_specialization__fk_section',
        'school_lesson',
        'school_lesson__school_subject',
        'school_lesson__unit',
        'school_lesson__unit__school_subject',
        'school_lesson__unit__class_subject__school_subject',
        'school_lesson__unit__class_subject__subject',
        'school_lesson__unit__class_subject__class_track__level',
        'institute_lesson',
        'institute_lesson__subject',
        'institute_lesson__unit',
        'institute_lesson__unit__subject__field',
        'institute_lesson__unit__curriculum__specialization',
        'import_session',
        'createdBy',
    ).prefetch_related('options')
    serializer_class = QuestionSerializer
    fields_4_search = ['content', 'description']

    def _apply_school_filters(self, qs, stage, class_track):
        """Filter school questions by stage/class_track via pre-resolved lesson IDs (avoids reverse-FK DISTINCT joins)."""
        if not stage and not class_track:
            return qs

        from academic.choices.school_choices import normalize_stage_value
        from academic.models.schools.SchoolClassSubject import SchoolClassSubject
        from academic.models.schools.SchoolLesson import SchoolLesson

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
        if school_subj_ids:
            sl_query |= Q(unit__school_subject_id__in=school_subj_ids) | Q(school_subject_id__in=school_subj_ids)

        sl_ids = list(SchoolLesson.objects.filter(sl_query).values_list('id', flat=True))
        if not sl_ids:
            return qs.none()
        return qs.filter(school_lesson_id__in=sl_ids)

    def _apply_institute_filters(self, qs, params):
        """Filter institute questions via pre-resolved InstituteLesson IDs."""
        inst_field = params.get('field') or params.get('institute_field')
        inst_edu_system = params.get('institute_education_system') or params.get('education_system')
        inst_specialization = params.get('institute_specialization') or (
            params.get('specialization') if params.get('institution_type') == 'institute' else None
        )
        inst_curriculum = params.get('curriculum') or params.get('institute_curriculum')
        inst_subject = params.get('institute_subject') or (
            params.get('subject') if params.get('institution_type') == 'institute' else None
        )

        if not any([inst_field, inst_edu_system, inst_specialization, inst_curriculum, inst_subject]):
            return qs

        from academic.models.institutes.InstituteLesson import InstituteLesson

        qs = qs.filter(institution_type='institute')
        il_qs = InstituteLesson.objects.all()

        if inst_field:
            il_qs = il_qs.filter(
                Q(unit__subject__field_id=inst_field)
                | Q(subject__field_id=inst_field)
                | Q(unit__curriculum__specialization__field_id=inst_field)
            )
        if inst_edu_system:
            il_qs = il_qs.filter(unit__curriculum__specialization__education_system_id=inst_edu_system)
        if inst_specialization:
            il_qs = il_qs.filter(unit__curriculum__specialization_id=inst_specialization)
        if inst_curriculum:
            il_qs = il_qs.filter(unit__curriculum_id=inst_curriculum)
        if inst_subject:
            il_qs = il_qs.filter(Q(unit__subject_id=inst_subject) | Q(subject_id=inst_subject))

        il_ids = list(il_qs.values_list('id', flat=True))
        return qs.filter(institute_lesson_id__in=il_ids) if il_ids else qs.none()

    def get_queryset(self):
        params = self.request.query_params
        search_query = (params.get('search') or '').strip()

        if search_query:
            # Bypass AllMVS SearchUtils CharField-only limitation so Question.content (TextField) is searched.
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
                | Q(lesson__name_ar__icontains=search_query)
                | Q(institute_lesson__name_ar__icontains=search_query)
            )
            clean_id = search_query.lstrip('#')
            if clean_id.isdigit():
                search_q |= Q(id=int(clean_id))
            qs = qs.filter(search_q)
        else:
            qs = super().get_queryset()

        # Author ownership scoping for non-admin users
        user = getattr(self.request, 'user', None)
        if user and user.is_authenticated and not is_workflow_admin(user):
            qs = qs.filter(createdBy=user)

        # Filter by Institution Type
        inst_type = params.get('institution_type')
        if inst_type and inst_type != 'all':
            qs = qs.filter(institution_type=inst_type)

        # Filter by Import Session
        session_id = params.get('import_session')
        if session_id:
            qs = qs.filter(import_session_id=session_id)

        # School Filters
        qs = self._apply_school_filters(
            qs,
            params.get('stage') or params.get('stage_id'),
            params.get('class_track') or params.get('class_track_id'),
        )

        # University Filters
        college_id = params.get('college') or params.get('college_id')
        if college_id:
            qs = qs.filter(lesson__unit__semester_subject__fk_specialization__fk_college_id=college_id)

        department_id = params.get('department') or params.get('department_id')
        if department_id:
            qs = qs.filter(lesson__unit__semester_subject__fk_specialization__fk_section_id=department_id)

        if inst_type != 'institute':
            specialization_id = params.get('specialization') or params.get('specialization_id')
            if specialization_id:
                qs = qs.filter(lesson__unit__semester_subject__fk_specialization_id=specialization_id)

        semester_subject_id = params.get('semester_subject') or params.get('semester_subject_id')
        if semester_subject_id:
            qs = qs.filter(lesson__unit__semester_subject_id=semester_subject_id)

        # Institute Filters
        qs = self._apply_institute_filters(qs, params)

        # Unified Subject Filter (School / University / Institute)
        subject_id = params.get('subject') or params.get('subject_id') or params.get('school_subject')
        if subject_id and inst_type != 'institute':
            school_subject_q = (
                Q(school_lesson__unit__class_subject__school_subject_id=subject_id)
                | Q(school_lesson__unit__class_subject__subject_id=subject_id)
                | Q(school_lesson__unit__school_subject_id=subject_id)
                | Q(school_lesson__school_subject_id=subject_id)
            )
            univ_subject_q = (
                Q(lesson__unit__semester_subject__fk_subject_id=subject_id)
                | Q(lesson__subject_id=subject_id)
                | Q(lesson__unit__semester_subject__course_id=subject_id)
            )
            inst_subject_q = (
                Q(institute_lesson__unit__subject_id=subject_id)
                | Q(institute_lesson__subject_id=subject_id)
            )
            if inst_type == 'school':
                qs = qs.filter(school_subject_q)
            elif inst_type == 'university':
                qs = qs.filter(univ_subject_q)
            else:
                qs = qs.filter(school_subject_q | univ_subject_q | inst_subject_q)

        # Unified Unit Filter
        unit_id = params.get('unit') or params.get('unit_id')
        if unit_id:
            if inst_type == 'school':
                qs = qs.filter(school_lesson__unit_id=unit_id)
            elif inst_type == 'institute':
                qs = qs.filter(institute_lesson__unit_id=unit_id)
            elif inst_type == 'university':
                qs = qs.filter(lesson__unit_id=unit_id)
            else:
                qs = qs.filter(
                    Q(school_lesson__unit_id=unit_id)
                    | Q(institute_lesson__unit_id=unit_id)
                    | Q(lesson__unit_id=unit_id)
                )

        # Unified Lesson Filter
        lesson_id = params.get('lesson') or params.get('lesson_id')
        if lesson_id:
            if inst_type == 'school':
                qs = qs.filter(school_lesson_id=lesson_id)
            elif inst_type == 'institute':
                qs = qs.filter(institute_lesson_id=lesson_id)
            elif inst_type == 'university':
                qs = qs.filter(lesson_id=lesson_id)
            else:
                qs = qs.filter(
                    Q(school_lesson_id=lesson_id)
                    | Q(institute_lesson_id=lesson_id)
                    | Q(lesson_id=lesson_id)
                )

        # Filter by Difficulty
        difficulty = params.get('difficulty')
        if difficulty not in (None, ''):
            qs = qs.filter(difficulty=difficulty)

        # Filter by Bloom Level
        bloom_level = params.get('bloom_level') or params.get('bloomLevel')
        if bloom_level:
            qs = qs.filter(bloomLevel=bloom_level)

        # Filter by Readiness Status (across ALL 3 sectors)
        readiness = params.get('readiness')
        if readiness == 'ready':
            qs = qs.filter(HAS_LESSON_Q)
        elif readiness == 'missing':
            qs = qs.filter(MISSING_LESSON_Q)

        if not params.get('sort_by'):
            qs = qs.order_by('-id')
        return qs

    @action(detail=False, methods=['get'])
    def stats(self, request):
        """Aggregate metrics calculated directly in the database across all 3 sectors."""
        base_qs = self.get_queryset()
        aggregates = base_qs.aggregate(
            total=Count('id'),
            missing_lessons=Count('id', filter=MISSING_LESSON_Q),
            ready_to_activate=Count('id', filter=HAS_LESSON_Q),
        )
        total = aggregates['total'] or 0
        ready = aggregates['ready_to_activate'] or 0
        missing = aggregates['missing_lessons'] or 0
        return Response({
            "total_imported": total,
            "missing_lessons": missing,
            "ready_to_activate": ready,
            "completion_rate": round((ready / total) * 100, 1) if total > 0 else 0,
        })

    @action(detail=False, methods=['get'])
    def imported_list(self, request):
        """Fetch imported questions with pagination and metadata."""
        qs = self.get_queryset()
        page = self.paginate_queryset(qs)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = self.get_serializer(qs, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=['post'])
    def bulk_assign(self, request):
        """
        Batch assign attributes to multiple imported questions at once.
        Properly routes lesson_id to school_lesson_id / institute_lesson_id / lesson_id by institution_type.
        """
        question_ids = request.data.get('question_ids', [])
        if not question_ids or not isinstance(question_ids, list):
            return Response(
                {"success": False, "message": "يرجى تحديد قائمة الأسئلة المراد تعديلها"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        updates = {}
        inst_type = (request.data.get('institution_type') or '').strip().lower()
        raw_lesson_id = request.data.get('lesson_id')

        if raw_lesson_id not in (None, ''):
            try:
                lesson_pk = int(raw_lesson_id)
            except (ValueError, TypeError):
                return Response(
                    {"success": False, "message": "معرّف الدرس المحدد غير صالح."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            effective_inst = inst_type or 'school'
            updates['institution_type'] = effective_inst
            if effective_inst == 'school':
                from academic.models.schools.SchoolLesson import SchoolLesson
                if not SchoolLesson.objects.filter(id=lesson_pk, is_deleted=False).exists():
                    return Response(
                        {"success": False, "message": "الدرس المدرسي المحدد غير موجود."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
                updates['school_lesson_id'] = lesson_pk
                updates['lesson_id'] = None
                updates['institute_lesson_id'] = None
            elif effective_inst == 'institute':
                from academic.models.institutes.InstituteLesson import InstituteLesson
                if not InstituteLesson.objects.filter(id=lesson_pk, is_deleted=False).exists():
                    return Response(
                        {"success": False, "message": "درس المعهد المحدد غير موجود."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
                updates['institute_lesson_id'] = lesson_pk
                updates['lesson_id'] = None
                updates['school_lesson_id'] = None
            else:
                from academic.models.universities.UniversityLesson import UniversityLesson
                if not UniversityLesson.objects.filter(id=lesson_pk, is_deleted=False).exists():
                    return Response(
                        {"success": False, "message": "الدرس الجامعي المحدد غير موجود."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
                updates['lesson_id'] = lesson_pk
                updates['school_lesson_id'] = None
                updates['institute_lesson_id'] = None

        bloom_level = request.data.get('bloom_level')
        if bloom_level:
            if bloom_level not in Question.BloomChoices.values:
                return Response(
                    {"success": False, "message": "مستوى بلوم المعرفي المحدد غير صالح."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            updates['bloomLevel'] = bloom_level

        raw_difficulty = request.data.get('difficulty')
        if raw_difficulty not in (None, ''):
            try:
                diff_val = int(raw_difficulty)
            except (ValueError, TypeError):
                return Response(
                    {"success": False, "message": "مستوى الصعوبة المحدد غير صالح."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if diff_val not in Question.DifficultyChoices.values:
                return Response(
                    {"success": False, "message": "مستوى الصعوبة المحدد غير صالح."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            updates['difficulty'] = diff_val

        if not updates:
            return Response(
                {"success": False, "message": "لم يتم تحديد أي خاصية صالحة لتطبيقها على الأسئلة."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        user = request.user if request.user and request.user.is_authenticated else None
        with transaction.atomic():
            target_qs = Question.objects.filter(
                id__in=question_ids,
                status=Question.StatusChoices.IMPORTED,
                source_origin=Question.SourceOriginChoices.BANK,
            )
            if user and not is_workflow_admin(user):
                target_qs = target_qs.filter(createdBy=user)
            count = target_qs.update(**updates)

            if count > 0:
                AuditLog.objects.create(
                    user=user,
                    action=AuditLog.ActionChoices.UPDATE,
                    resource_type='Question',
                    resource_id=f"{count} questions",
                    description=f"تعيين جماعي لخصائص ({count}) سؤالاً مستورداً",
                )

        return Response({
            "success": True,
            "message": f"تم تحديث بيانات ({count}) سؤال بنجاح",
            "updated_count": count,
        })

    @action(detail=False, methods=['post'])
    def bulk_activate(self, request):
        """
        Move completed questions from 'مستورد' (IMPORTED) strictly to 'مسودة' (DRAFT).
        Backend Rule: Requires a lesson (school_lesson, institute_lesson, or lesson) to be set.
        """
        question_ids = request.data.get('question_ids', [])
        if not question_ids or not isinstance(question_ids, list):
            return Response(
                {"success": False, "message": "يرجى تحديد الأسئلة المراد ترحيلها"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Enforce strict DRAFT target status so approval workflow cannot be bypassed
        target_status = Question.StatusChoices.DRAFT
        user = request.user if request.user and request.user.is_authenticated else None

        valid_qs = Question.objects.filter(
            id__in=question_ids,
            status=Question.StatusChoices.IMPORTED,
            source_origin=Question.SourceOriginChoices.BANK,
        ).filter(HAS_LESSON_Q)
        if user and not is_workflow_admin(user):
            valid_qs = valid_qs.filter(createdBy=user)

        valid_count = valid_qs.count()
        if valid_count == 0:
            return Response({
                "success": False,
                "message": "لا يمكن ترحيل أي سؤال؛ يجب تعيين الدرس أولاً قبل النقل إلى مسودة.",
            }, status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            valid_qs.update(status=target_status)
            AuditLog.objects.create(
                user=user,
                action=AuditLog.ActionChoices.UPDATE,
                resource_type='Question',
                resource_id=f"{valid_count} questions",
                description=f"ترحيل ({valid_count}) سؤالاً مستورداً إلى بنك الأسئلة بحالة ({target_status})",
            )

        skipped_count = len(question_ids) - valid_count
        msg = f"تم ترحيل ({valid_count}) سؤال بنجاح إلى مسودة في بنك الأسئلة"
        if skipped_count > 0:
            msg += f" (تم تخطي {skipped_count} لعدم تعيين الدرس)"

        return Response({
            "success": True,
            "message": msg,
            "activated_count": valid_count,
            "skipped_count": skipped_count,
        })

    def _soft_delete_imported_question(self, instance, user):
        """Safely soft-delete an imported question and its owned child records (Answer, QuestionMetrics)."""
        if instance.exam_appearances.filter(is_deleted=False).exists():
            return False
        QuestionMetrics.objects.filter(question=instance, is_deleted=False).update(is_deleted=True)
        res = DeletionService.delete_single_object(
            queryset=Question.objects.all_objects(),
            obj_id=instance.pk,
            force_delete=True,
        )
        if res["status"] in (status.HTTP_200_OK, status.HTTP_204_NO_CONTENT):
            AuditLog.objects.create(
                user=user,
                action=AuditLog.ActionChoices.DELETE,
                resource_type='Question',
                resource_id=str(instance.id),
                description=f"حذف السؤال المستورد #{instance.id} من شاشة الاستكمال",
            )
            return True
        return False

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        user = request.user if request.user and request.user.is_authenticated else None
        if user and not is_workflow_admin(user) and instance.createdBy_id != user.id:
            raise PermissionDenied("لا تملك صلاحية حذف هذا السؤال.")
        if instance.exam_appearances.filter(is_deleted=False).exists():
            return super().destroy(request, *args, **kwargs)

        with transaction.atomic():
            QuestionMetrics.objects.filter(question=instance, is_deleted=False).update(is_deleted=True)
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
                    description=f"حذف السؤال المستورد #{instance.id} من شاشة الاستكمال",
                )
        return ResponseHandler._create_response(
            data=result["data"],
            status_code=result["status"],
            success=result["status"] == status.HTTP_200_OK,
        )

    @action(detail=False, methods=['delete', 'post'])
    def bulk_delete(self, request):
        """
        Safely soft-delete a batch of imported questions and their owned options.
        Supports both `custom-data-table` ConfirmDeletion (`DELETE` with raw ID list `[1, 2]`)
        and JSON object payloads (`{'question_ids': [1, 2]}` or `{'ids': [1, 2]}`).
        """
        raw = request.data
        if isinstance(raw, list):
            question_ids = raw
        elif isinstance(raw, dict):
            question_ids = raw.get('question_ids') or raw.get('ids') or []
        else:
            question_ids = []

        if not question_ids or not isinstance(question_ids, list):
            return Response(
                {"success": False, "message": "يرجى تحديد الأسئلة المراد حذفها"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        user = request.user if request.user and request.user.is_authenticated else None
        qs = Question.objects.filter(
            id__in=question_ids,
            status=Question.StatusChoices.IMPORTED,
            source_origin=Question.SourceOriginChoices.BANK,
        )
        if user and not is_workflow_admin(user):
            qs = qs.filter(createdBy=user)

        deleted_objects = []
        skipped_ids = []
        with transaction.atomic():
            for q in qs:
                q_id = q.id
                q_label = (q.content or f"سؤال #{q_id}").strip()[:70]
                if self._soft_delete_imported_question(q, user):
                    deleted_objects.append({"id": q_id, "name": q_label})
                else:
                    skipped_ids.append(q_id)

        deleted_count = len(deleted_objects)
        skipped_count = len(skipped_ids)
        if deleted_count == 0:
            return Response(
                {"success": False, "message": "لم يتم حذف أي سؤال؛ تأكد من الصلاحيات وعدم ارتباط الأسئلة باختبارات."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        msg = f"تم حذف ({deleted_count}) سؤال مستورد بنجاح"
        if skipped_count > 0:
            msg += f" (تم تخطي {skipped_count})"
        return Response({
            "success": True,
            "message": msg,
            "deleted_count": deleted_count,
            "skipped_count": skipped_count,
            "data": {
                "message": msg,
                "deleted_objects": deleted_objects,
                "related_dependencies": [],
                "invalid_ids": skipped_ids,
            },
        })
