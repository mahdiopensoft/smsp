from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS
from bank.models.Question import Question
from bank.serializers.Question import QuestionSerializer
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework import status
from django.db import transaction

class QuestionFastEntryMVS(AllMVS):
    """
    Dedicated ModelViewSet for Fast Multi-Question Entry.
    Endpoint: /api/bank/question-fast-entry/
    Used by: QuestionFastEntryView.vue
    """
    queryset = Question.objects.all()
    serializer_class = QuestionSerializer

    def create(self, request, *args, **kwargs):
        # Support direct POST to endpoint as well as bulk_create_full
        return self._process_bulk_create(request)

    @action(detail=False, methods=['post'])
    def bulk_create_full(self, request):
        return self._process_bulk_create(request)

    def _process_bulk_create(self, request):
        lesson_id = request.data.get('lesson') or request.data.get('fk_lesson')
        top_semester = request.data.get('semester') or request.data.get('semester_id')
        questions_data = request.data.get('questions', [])
        
        if not questions_data:
            return Response(
                {"success": False, "message": "لا يوجد أسئلة للحفظ", "code": "NO_DATA"},
                status=status.HTTP_400_BAD_REQUEST
            )

        if not lesson_id:
            return Response(
                {"success": False, "message": "يجب تحديد الدرس الأكاديمي المشترك للأسئلة", "code": "NO_LESSON"},
                status=status.HTTP_400_BAD_REQUEST
            )

        created_by = request.user if request.user and request.user.is_authenticated else None
        created_count = 0
        
        try:
            with transaction.atomic():
                for q_data in questions_data:
                    # Create question
                    institution_type = q_data.get('institution_type') or request.data.get('institution_type', 'school')

                    # Process helper image if present
                    image_file = None
                    raw_image = q_data.get('image')
                    if raw_image and isinstance(raw_image, str) and raw_image.startswith('data:image'):
                        try:
                            import base64
                            import uuid
                            from django.core.files.base import ContentFile
                            format_part, imgstr = raw_image.split(';base64,')
                            ext = format_part.split('/')[-1]
                            if ext == 'jpeg':
                                ext = 'jpg'
                            file_name = f"{uuid.uuid4()}.{ext}"
                            image_file = ContentFile(base64.b64decode(imgstr), name=file_name)
                        except Exception:
                            image_file = None

                    # Route lesson to proper sector foreign key
                    extra_lesson_kwargs = {}
                    if institution_type == 'school':
                        extra_lesson_kwargs['school_lesson_id'] = lesson_id
                    elif institution_type == 'institute':
                        extra_lesson_kwargs['institute_lesson_id'] = lesson_id
                    else:
                        extra_lesson_kwargs['lesson_id'] = lesson_id

                    requested_status = q_data.get('status', 'قيد المراجعة')
                    media_asset_id = q_data.get('media_asset') or q_data.get('media_asset_id') or None
                    objective_ids = q_data.get('school_objectives') or q_data.get('objective_ids') or []
                    is_deaf_mute = bool(q_data.get('is_suitable_for_deaf_mute', False))
                    from bank.utils.bloom import normalize_bloom_level
                    bloom_val = normalize_bloom_level(
                        q_data.get('bloomLevel') or q_data.get('bloom_level'),
                        default='تطبيق',
                    )
                    raw_semester = q_data.get('semester') if 'semester' in q_data else (q_data.get('semester_id') if 'semester_id' in q_data else top_semester)
                    semester_id = int(raw_semester) if raw_semester is not None and str(raw_semester).isdigit() else None
                    q = Question.objects.create(
                        content=q_data.get('content', ''),
                        image=image_file,
                        media_asset_id=media_asset_id,
                        semester_id=semester_id,
                        questionType=q_data.get('questionType') or q_data.get('question_type', 'Single Choice'),
                        difficulty=q_data.get('difficulty', 2),
                        bloomLevel=bloom_val,
                        defaultMark=q_data.get('defaultMark') or q_data.get('default_mark', 1),
                        expected_time_minutes=q_data.get('expected_time_minutes') or q_data.get('expectedTimeMinutes', 1),
                        is_suitable_for_deaf_mute=is_deaf_mute,
                        status=Question.StatusChoices.DRAFT,
                        institution_type=institution_type,
                        createdBy=created_by,
                        **extra_lesson_kwargs
                    )
                    if objective_ids and isinstance(objective_ids, (list, tuple)):
                        clean_obj_ids = [int(oid) for oid in objective_ids if str(oid).isdigit()]
                        if clean_obj_ids:
                            q.school_objectives.set(clean_obj_ids)
                            if not q.is_suitable_for_deaf_mute:
                                if q.school_objectives.filter(is_suitable_for_deaf_mute=True).exists():
                                    q.is_suitable_for_deaf_mute = True
                                    q.save(update_fields=['is_suitable_for_deaf_mute'])
                    if requested_status == Question.StatusChoices.PENDING and created_by:
                        from bank.services.approval_workflow_service import submit_question_for_review
                        submit_question_for_review(q, actor=created_by, allow_from_create=True)
                    
                    # Prepare answers (including optional images and media assets)
                    from bank.services.answer_media_service import create_answers_for_question
                    answers_data = q_data.get('answers') or q_data.get('options', [])
                    create_answers_for_question(q, answers_data)
                    created_count += 1

            return Response({
                "success": True,
                "message": f"تم حفظ {created_count} أسئلة بنجاح",
                "count": created_count
            }, status=status.HTTP_201_CREATED)
        except Exception as e:
            return Response({"success": False, "message": str(e)}, status=status.HTTP_400_BAD_REQUEST)
