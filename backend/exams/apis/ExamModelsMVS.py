from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework import status
from django.db import models, transaction
import random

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
    queryset = Exam.objects.select_related('subject', 'year').prefetch_related('versions')
    serializer_class = ExamSerializer

    @action(detail=True, methods=['get'])
    def details(self, request, pk=None):
        """
        Get full detailed structure of an exam and its models (versions)
        with all question orders, options, correct answers, images, marks,
        cryptographic hashes, and import batch audit records.
        """
        try:
            exam = Exam.objects.select_related('subject', 'year', 'class_track').get(pk=pk, is_deleted=False)
        except Exam.DoesNotExist:
            return Response({"success": False, "message": "الاختبار غير موجود"}, status=status.HTTP_404_NOT_FOUND)

        versions = ExamVersion.objects.filter(
            exam=exam,
            is_deleted=False
        ).select_related('import_batch').prefetch_related(
            'question_orders__question__options',
            'question_orders__question__lesson__unit'
        ).order_by('sequence_order', 'versionCode', 'id')

        enriched_versions = []
        for v in versions:
            q_orders = v.question_orders.filter(is_deleted=False).order_by('orderIndex', 'id')
            questions_data = []
            version_total_marks = 0.0
            for qo in q_orders:
                q = qo.question
                options_data = [
                    {
                        "id": opt.id,
                        "orderIndex": opt.order_index,
                        "text": opt.text,
                        "isTrue": opt.isTrue,
                        "image": opt.image.url if opt.image else None,
                        "latex": opt.latex,
                    }
                    for opt in q.options.filter(is_deleted=False).order_by('order_index', 'id')
                ]

                unit_name = 'عام'
                lesson_name = 'عام'
                if q.lesson:
                    lesson_name = q.lesson.name_ar
                    if hasattr(q.lesson, 'unit') and q.lesson.unit:
                        unit_name = q.lesson.unit.name_ar
                elif getattr(q, 'school_lesson', None):
                    lesson_name = q.school_lesson.name_ar
                    if getattr(q.school_lesson, 'unit', None):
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
                "questions_count": len(questions_data),
                "total_marks": round(version_total_marks, 2),
                "model_group_index": getattr(v, 'model_group_index', 0),
                "difficulty_profile": getattr(v, 'difficulty_profile', 'mixed'),
                "difficulty_profile_display": v.get_difficulty_profile_display() if hasattr(v, 'get_difficulty_profile_display') else getattr(v, 'difficulty_profile', 'mixed'),
                "difficulty_distribution": getattr(v, 'difficulty_distribution', None),
                "questions": questions_data
            })

        batches_qs = ExamModelImportBatch.objects.filter(
            exam=exam,
            is_deleted=False
        ).select_related('uploaded_by').order_by('-created_at')
        import_batches = [
            {
                "id": b.id,
                "import_mode": b.import_mode,
                "import_mode_display": b.get_import_mode_display(),
                "models_count": b.models_count,
                "total_questions_count": b.total_questions_count,
                "status": b.status,
                "status_display": b.get_status_display(),
                "files_summary": b.files_summary or [],
                "validation_report": b.validation_report or {},
                "uploaded_by": (
                    f"{getattr(b.uploaded_by, 'first_name', '') or ''} {getattr(b.uploaded_by, 'last_name', '') or ''}".strip()
                    or getattr(b.uploaded_by, 'username', '')
                ) if b.uploaded_by else '',
                "created_at": b.created_at.isoformat() if b.created_at else None,
            }
            for b in batches_qs
        ]

        auxiliary_assets = []
        for b in batches_qs:
            rep = b.validation_report or {}
            for a in (rep.get("shared_auxiliary_assets") or []):
                if isinstance(a, dict) and a.get("image"):
                    auxiliary_assets.append(a)

        return Response({
            "id": exam.id,
            "title": exam.title,
            "institution_type": exam.institution_type,
            "creation_mode": getattr(exam, 'creation_mode', 'bank_generated'),
            "creation_mode_display": exam.get_creation_mode_display() if hasattr(exam, 'get_creation_mode_display') else 'مولّد من بنك الأسئلة',
            "is_approved": bool(exam.is_approved),
            "total_marks": exam.total_marks,
            "uniqueCode": exam.uniqueCode,
            "subjectName": exam.subject.name_ar if exam.subject else 'عام',
            "yearName": str(exam.year) if exam.year else '-',
            "classTrackName": str(exam.class_track) if exam.class_track else '',
            "auxiliary_assets": auxiliary_assets,
            "import_batches": import_batches,
            "versions": enriched_versions
        })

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
