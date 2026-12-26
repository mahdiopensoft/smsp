from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework import status
from django.db import models, transaction
from django.db.models import Count, Prefetch, Q, Sum, Value, FloatField
from django.db.models.functions import Coalesce
import random

from bank.models.Answer import Answer
from exams.models.Exam import Exam
from exams.models.ExamVersion import ExamVersion
from exams.models.ExamQuestionOrder import ExamQuestionOrder
from exams.models.ExamModelImportBatch import ExamModelImportBatch
from exams.serializers.Exam import ExamSerializer


class ExamModelsMVS(AllMVS):
    """
    Dedicated ModelViewSet for Exam Models Management.
    Endpoint: /api/exams/exam-models/
    Used by: ExamModelsView.vue
    """
    queryset = Exam.objects.select_related('subject', 'school_subject', 'class_subject', 'year').prefetch_related('versions')
    serializer_class = ExamSerializer

    @staticmethod
    def _serialize_version_questions(q_orders):
        """Serialize prefetched ExamQuestionOrder rows without triggering N+1 queries."""
        questions_data = []
        version_total_marks = 0.0
        for qo in q_orders:
            q = qo.question
            raw_opts = [
                opt for opt in q.options.all()
                if not getattr(opt, 'is_deleted', False)
            ]
            raw_opts.sort(key=lambda o: (o.order_index if o.order_index is not None else 0, o.id))
            options_data = [
                {
                    "id": opt.id,
                    "orderIndex": opt.order_index,
                    "text": opt.text,
                    "isTrue": opt.isTrue,
                    "image": opt.image.url if opt.image else None,
                    "latex": opt.latex,
                }
                for opt in raw_opts
            ]

            unit_name = 'عام'
            lesson_name = 'عام'
            if q.lesson_id and q.lesson:
                lesson_name = q.lesson.name_ar
                if getattr(q.lesson, 'unit_id', None) and q.lesson.unit:
                    unit_name = q.lesson.unit.name_ar
            elif getattr(q, 'school_lesson_id', None) and q.school_lesson:
                lesson_name = q.school_lesson.name_ar
                if getattr(q.school_lesson, 'unit_id', None) and q.school_lesson.unit:
                    unit_name = q.school_lesson.unit.name_ar

            assigned_mark = float(
                qo.assigned_mark if qo.assigned_mark is not None else (q.defaultMark or 1.0)
            )
            version_total_marks += assigned_mark

            questions_data.append({
                "id": q.id,
                "orderId": qo.id,
                "orderIndex": qo.orderIndex,
                "content": q.content,
                "image": q.image.url if q.image else None,
                "sectionHeader": getattr(q, 'section_header', None) or "",
                "questionType": q.questionType,
                "difficulty": q.difficulty,
                "bloomLevel": q.bloomLevel,
                "assignedMark": assigned_mark,
                "unitName": unit_name,
                "lessonName": lesson_name,
                "options": options_data,
                "isTrue": q.isTrue,
                "answerText": q.answerText,
                "sourceOrigin": getattr(q, 'source_origin', 'bank'),
                "isLocked": bool(getattr(q, 'is_locked', False)),
            })

        return questions_data, round(version_total_marks, 2)

    @action(detail=True, methods=['get'])
    def details(self, request, pk=None):
        """
        Get detailed structure of an exam and its models (versions).
        Supports `?include_questions=false` for fast lightweight table loading
        (uses DB-level Count/Sum aggregation instead of serializing thousands of questions).
        """
        try:
            exam = Exam.objects.select_related('subject', 'school_subject', 'year', 'class_track').get(pk=pk, is_deleted=False)
        except Exam.DoesNotExist:
            return Response({"success": False, "message": "الاختبار غير موجود"}, status=status.HTTP_404_NOT_FOUND)

        include_questions_param = str(request.query_params.get('include_questions', 'true')).strip().lower()
        include_questions = include_questions_param not in ('false', '0', 'no')

        if include_questions:
            active_options_prefetch = Prefetch(
                'question__options',
                queryset=Answer.objects.filter(is_deleted=False).order_by('order_index', 'id'),
            )
            active_orders_prefetch = Prefetch(
                'question_orders',
                queryset=ExamQuestionOrder.objects.filter(is_deleted=False)
                .select_related('question', 'question__lesson__unit', 'question__school_lesson__unit')
                .prefetch_related(active_options_prefetch)
                .order_by('orderIndex', 'id'),
                to_attr='active_question_orders',
            )
            versions = ExamVersion.objects.filter(
                exam=exam,
                is_deleted=False,
            ).select_related('import_batch').prefetch_related(
                active_orders_prefetch,
            ).order_by('sequence_order', 'versionCode', 'id')
        else:
            versions = ExamVersion.objects.filter(
                exam=exam,
                is_deleted=False,
            ).select_related('import_batch').annotate(
                agg_questions_count=Count(
                    'question_orders',
                    filter=Q(question_orders__is_deleted=False),
                ),
                agg_total_marks=Coalesce(
                    Sum(
                        Coalesce(
                            'question_orders__assigned_mark',
                            'question_orders__question__defaultMark',
                            Value(1.0),
                            output_field=FloatField(),
                        ),
                        filter=Q(question_orders__is_deleted=False),
                        output_field=FloatField(),
                    ),
                    Value(0.0),
                    output_field=FloatField(),
                ),
            ).order_by('sequence_order', 'versionCode', 'id')

        enriched_versions = []
        for v in versions:
            if include_questions:
                q_orders = getattr(v, 'active_question_orders', [])
                questions_data, version_total_marks = self._serialize_version_questions(q_orders)
                q_count = len(questions_data)
            else:
                questions_data = []
                q_count = int(getattr(v, 'agg_questions_count', 0) or 0)
                version_total_marks = round(float(getattr(v, 'agg_total_marks', 0.0) or 0.0), 2)

            enriched_versions.append({
                "id": v.id,
                "versionCode": v.versionCode,
                "sequence_order": getattr(v, 'sequence_order', 1),
                "display_label": getattr(v, 'display_label', None) or v.versionCode,
                "source_file_name": getattr(v, 'source_file_name', None),
                "source_sheet_name": getattr(v, 'source_sheet_name', None),
                "content_hash": getattr(v, 'content_hash', None),
                "key_status": getattr(v, 'key_status', 'DRAFT'),
                "answer_key_hash": getattr(v, 'answer_key_hash', None),
                "import_batch_id": v.import_batch_id,
                "questions_count": q_count,
                "total_marks": version_total_marks,
                "questions_loaded": include_questions,
                "model_group_index": getattr(v, 'model_group_index', 0),
                "difficulty_profile": getattr(v, 'difficulty_profile', 'mixed'),
                "difficulty_profile_display": v.get_difficulty_profile_display() if hasattr(v, 'get_difficulty_profile_display') else getattr(v, 'difficulty_profile', 'mixed'),
                "difficulty_distribution": getattr(v, 'difficulty_distribution', None),
                "questions": questions_data
            })

        batches_qs = list(ExamModelImportBatch.objects.filter(
            exam=exam,
            is_deleted=False
        ).select_related('uploaded_by').order_by('-created_at'))
        import_batches = []
        for b in batches_qs:
            uploader_name = (
                f"{getattr(b.uploaded_by, 'first_name', '') or ''} {getattr(b.uploaded_by, 'last_name', '') or ''}".strip()
                or getattr(b.uploaded_by, 'username', '')
            ) if b.uploaded_by else ''
            import_batches.append({
                "id": b.id,
                "import_mode": b.import_mode,
                "import_mode_display": b.get_import_mode_display(),
                "models_count": b.models_count,
                "total_questions_count": b.total_questions_count,
                "status": b.status,
                "status_display": b.get_status_display(),
                "files_summary": b.files_summary or [],
                "validation_report": b.validation_report or {},
                "uploaded_by": uploader_name,
                "uploaded_by_name": uploader_name,
                "created_at": b.created_at.isoformat() if b.created_at else None,
            })

        auxiliary_assets = []
        for b in batches_qs:
            rep = b.validation_report or {}
            for a in (rep.get("shared_auxiliary_assets") or []):
                if isinstance(a, dict) and a.get("image"):
                    auxiliary_assets.append(a)

        resolved_subject_name = (
            exam.school_subject.name_ar
            if exam.school_subject
            else (exam.subject.name_ar if exam.subject else 'عام')
        )

        return Response({
            "id": exam.id,
            "title": exam.title,
            "institution_type": exam.institution_type,
            "creation_mode": getattr(exam, 'creation_mode', 'bank_generated'),
            "creation_mode_display": exam.get_creation_mode_display() if hasattr(exam, 'get_creation_mode_display') else 'مولّد من بنك الأسئلة',
            "is_approved": bool(exam.is_approved),
            "total_marks": exam.total_marks,
            "uniqueCode": exam.uniqueCode,
            "subjectName": resolved_subject_name,
            "subject_name": resolved_subject_name,
            "yearName": str(exam.year) if exam.year else '-',
            "classTrackName": str(exam.class_track) if exam.class_track else '',
            "auxiliary_assets": auxiliary_assets,
            "import_batches": import_batches,
            "versions": enriched_versions
        })

    @action(detail=True, methods=['get'], url_path='version-questions')
    def version_questions(self, request, pk=None):
        """
        Lazy-load the ordered questions and options of a single ExamVersion on demand
        (used when opening or navigating inside the Model Preview dialog).
        """
        version_id = request.query_params.get('version_id') or request.query_params.get('versionId')
        if not version_id:
            return Response({"success": False, "message": "يجب تحديد معرف النموذج"}, status=status.HTTP_400_BAD_REQUEST)

        version = ExamVersion.objects.filter(
            pk=version_id,
            exam_id=pk,
            is_deleted=False,
        ).first()
        if not version:
            return Response({"success": False, "message": "النموذج غير موجود"}, status=status.HTTP_404_NOT_FOUND)

        active_options_prefetch = Prefetch(
            'question__options',
            queryset=Answer.objects.filter(is_deleted=False).order_by('order_index', 'id'),
        )
        q_orders = list(
            ExamQuestionOrder.objects.filter(examVersion=version, is_deleted=False)
            .select_related('question', 'question__lesson__unit', 'question__school_lesson__unit')
            .prefetch_related(active_options_prefetch)
            .order_by('orderIndex', 'id')
        )
        questions_data, version_total_marks = self._serialize_version_questions(q_orders)

        return Response({
            "success": True,
            "version_id": version.id,
            "questions_count": len(questions_data),
            "total_marks": version_total_marks,
            "questions": questions_data,
        })

    @action(detail=True, methods=['post'], url_path='versions-questions-bulk')
    def versions_questions_bulk(self, request, pk=None):
        """
        Load ordered questions and options for multiple ExamVersions in ONE request
        (avoids 25+ parallel HTTP calls when opening an envelope packet dialog).
        """
        raw_ids = request.data.get('version_ids') or request.data.get('versionIds') or []
        if not isinstance(raw_ids, list) or not raw_ids:
            return Response({"success": False, "message": "يجب تحديد قائمة النماذج"}, status=status.HTTP_400_BAD_REQUEST)

        version_ids = [int(v) for v in raw_ids if str(v).isdigit()]
        if not version_ids:
            return Response({"success": False, "message": "معرفات النماذج غير صالحة"}, status=status.HTTP_400_BAD_REQUEST)

        valid_ids = set(
            ExamVersion.objects.filter(id__in=version_ids, exam_id=pk, is_deleted=False).values_list('id', flat=True)
        )
        if not valid_ids:
            return Response({"success": True, "versions": {}})

        active_options_prefetch = Prefetch(
            'question__options',
            queryset=Answer.objects.filter(is_deleted=False).order_by('order_index', 'id'),
        )
        all_orders = (
            ExamQuestionOrder.objects.filter(examVersion_id__in=valid_ids, is_deleted=False)
            .select_related('question', 'question__lesson__unit', 'question__school_lesson__unit')
            .prefetch_related(active_options_prefetch)
            .order_by('examVersion_id', 'orderIndex', 'id')
        )
        grouped = {vid: [] for vid in valid_ids}
        for qo in all_orders:
            grouped[qo.examVersion_id].append(qo)

        versions_map = {}
        for vid, q_orders in grouped.items():
            questions_data, total_marks = self._serialize_version_questions(q_orders)
            versions_map[str(vid)] = {
                "version_id": vid,
                "questions_count": len(questions_data),
                "total_marks": total_marks,
                "questions": questions_data,
            }

        return Response({"success": True, "versions": versions_map})

    @action(detail=False, methods=['post'], url_path='shuffle')
    def shuffle_version(self, request):
        """
        Shuffles the question order of a specific model version atomically.
        Strictly forbidden for ready-made imported models (Zero-Mix Guarantee) and approved/frozen versions.
        """
        version_id = request.data.get('versionId') or request.data.get('version_id')
        if not version_id:
            return Response({"success": False, "message": "يجب تحديد معرف النموذج"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            version = ExamVersion.objects.select_related('exam').get(pk=version_id, is_deleted=False)
        except ExamVersion.DoesNotExist:
            return Response({"success": False, "message": "النموذج غير موجود"}, status=status.HTTP_404_NOT_FOUND)

        if getattr(version.exam, 'creation_mode', 'bank_generated') == 'imported_models':
            return Response(
                {"success": False, "message": "ممنوع خلط أسئلة النماذج الجاهزة المستوردة (ضمان تطابق النموذج 100% مع ملف الموجهين)."},
                status=status.HTTP_400_BAD_REQUEST
            )
        if version.exam.is_approved or version.key_status == ExamVersion.KeyStatus.FROZEN:
            return Response(
                {"success": False, "message": "لا يمكن خلط أسئلة نموذج معتمد ومجمّد."},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            orders = list(ExamQuestionOrder.objects.filter(examVersion_id=version_id, is_deleted=False).select_related('question'))
            if not orders:
                return Response({"success": False, "message": "لا توجد أسئلة في هذا النموذج"}, status=status.HTTP_400_BAD_REQUEST)

            def is_tf(qo):
                t = str(getattr(qo.question, 'questionType', '') or '').lower()
                return 'true' in t or 'false' in t or 'صح' in t or 'خطأ' in t

            tf_orders = [qo for qo in orders if is_tf(qo)]
            mcq_orders = [qo for qo in orders if not is_tf(qo)]

            random.shuffle(tf_orders)
            random.shuffle(mcq_orders)

            combined = tf_orders + mcq_orders
            with transaction.atomic():
                # Step 1: Use temporary negative indices to prevent unique collisions
                for idx, qo in enumerate(combined, start=1):
                    qo.orderIndex = -idx
                    qo.save(update_fields=['orderIndex'])
                # Step 2: Set final positive indices
                for idx, qo in enumerate(combined, start=1):
                    qo.orderIndex = idx
                    qo.save(update_fields=['orderIndex'])

            return Response({"success": True, "message": "تم خلط ترتيب الأسئلة بنجاح مع الحفاظ على الأقسام"})
        except Exception as e:
            return Response({"success": False, "message": str(e)}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=['post'], url_path='reorder')
    def reorder_version(self, request):
        """
        Reorders questions in a version according to a provided array of orders.
        Strictly forbidden for ready-made imported models and approved/frozen versions.
        """
        orders_payload = request.data.get('orders', [])
        if not orders_payload:
            return Response({"success": False, "message": "لا توجد بيانات ترتيب"}, status=status.HTTP_400_BAD_REQUEST)

        first_id = orders_payload[0].get('orderId') or orders_payload[0].get('id')
        if first_id:
            qo_check = ExamQuestionOrder.objects.select_related('examVersion__exam').filter(id=first_id).first()
            if qo_check and qo_check.examVersion:
                if getattr(qo_check.examVersion.exam, 'creation_mode', 'bank_generated') == 'imported_models':
                    return Response(
                        {"success": False, "message": "ممنوع إعادة ترتيب أسئلة النماذج الجاهزة المستوردة (Zero-Mix)."},
                        status=status.HTTP_400_BAD_REQUEST
                    )
                if qo_check.examVersion.exam.is_approved or qo_check.examVersion.key_status == ExamVersion.KeyStatus.FROZEN:
                    return Response(
                        {"success": False, "message": "لا يمكن تعديل ترتيب أسئلة نموذج معتمد ومجمّد."},
                        status=status.HTTP_400_BAD_REQUEST
                    )

        try:
            with transaction.atomic():
                for item in orders_payload:
                    order_id = item.get('orderId') or item.get('id')
                    new_idx = item.get('orderIndex')
                    if order_id and new_idx is not None:
                        ExamQuestionOrder.objects.filter(id=order_id).update(orderIndex=new_idx)

            return Response({"success": True, "message": "تم تحديث ترتيب الأسئلة بنجاح"})
        except Exception as e:
            return Response({"success": False, "message": str(e)}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=['post'], url_path='remove-question')
    def remove_question(self, request):
        """
        Removes a question from a version and re-indexes remaining questions.
        Forbidden on approved/frozen or ready-made imported models.
        """
        order_id = request.data.get('orderId') or request.data.get('id')
        if not order_id:
            return Response({"success": False, "message": "يجب تحديد معرف السؤال"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            qo = ExamQuestionOrder.objects.select_related('examVersion__exam').get(id=order_id)
            if getattr(qo.examVersion.exam, 'creation_mode', 'bank_generated') == 'imported_models':
                return Response(
                    {"success": False, "message": "ممنوع حذف أسئلة منفردة من نموذج جاهز مستورد؛ يمكنك استبدال ملف النموذج بالكامل قبل الاعتماد."},
                    status=status.HTTP_400_BAD_REQUEST
                )
            if qo.examVersion.exam.is_approved or qo.examVersion.key_status == ExamVersion.KeyStatus.FROZEN:
                return Response(
                    {"success": False, "message": "لا يمكن حذف سؤال من نموذج معتمد ومجمّد."},
                    status=status.HTTP_400_BAD_REQUEST
                )

            version_id = qo.examVersion_id
            deleted_idx = qo.orderIndex

            with transaction.atomic():
                qo.delete()
                # Shift subsequent indices down
                ExamQuestionOrder.objects.filter(
                    examVersion_id=version_id,
                    orderIndex__gt=deleted_idx,
                    is_deleted=False
                ).update(orderIndex=models.F('orderIndex') - 1)

            return Response({"success": True, "message": "تم حذف السؤال من النموذج بنجاح"})
        except ExamQuestionOrder.DoesNotExist:
            return Response({"success": False, "message": "السؤال غير موجود في النموذج"}, status=status.HTTP_404_NOT_FOUND)
