import logging
from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS
from academic.choices.school_choices import normalize_stage_value
from submissions.models.Submission import Submission
from submissions.serializers.Submission import SubmissionSerializer
from bank.models.AuditLog import AuditLog
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework import status
from rest_framework.parsers import MultiPartParser, FormParser
from django.db import transaction
from django.db.models import Q, Count, Avg
from omr.services import batch_service as _batch_service
logger = logging.getLogger(__name__)

class SubmissionMVS(AllMVS):
    """
    Dedicated ModelViewSet for OMR Submissions & Processed Answer Sheets.
    Endpoint: /api/submissions/submissions/
    Used by: OMRSubmissionsView.vue
    """
    queryset = Submission.objects.select_related(
        'batch',
        'exam__subject',
        'exam_version',
        'registration__student',
        'registration__student_profile'
    ).all().distinct()
    serializer_class = SubmissionSerializer
    enable_actions = ['all', 'select', 'list', 'second_list', 'retrieve', 'filter', 'filter_paginate', 'destroy', 'disactive', 'restore']
    filterset_fields = {'status': ['exact'], 'batch': ['exact']}

    def get_queryset(self):
        qs = super().get_queryset()

        inst_type = self.request.query_params.get('institution_type')
        if inst_type and inst_type != 'all':
            qs = qs.filter(exam__institution_type=inst_type)

        exam_id = self.request.query_params.get('exam') or self.request.query_params.get('exam_id')
        if exam_id and exam_id != 'all':
            if str(exam_id).isdigit():
                qs = qs.filter(exam_id=int(exam_id))
            else:
                qs = qs.filter(Q(exam__uniqueCode=exam_id) | Q(exam__title__icontains=exam_id))

        version_param = (
            self.request.query_params.get('exam_version') or 
            self.request.query_params.get('examVersion') or 
            self.request.query_params.get('version_code') or 
            self.request.query_params.get('version')
        )
        if version_param and version_param != 'all':
            if str(version_param).isdigit():
                qs = qs.filter(exam_version_id=int(version_param))
            else:
                qs = qs.filter(
                    Q(exam_version__versionCode__iexact=str(version_param)) |
                    Q(omr_result__model_code__iexact=str(version_param)) |
                    Q(omr_result__detected_model__iexact=str(version_param)) |
                    Q(omr_result__barcode_data__model_code__iexact=str(version_param))
                )

        institution_type = self.request.query_params.get('institution_type')
        if institution_type and institution_type != 'all':
            qs = qs.filter(exam__institution_type=institution_type)

        subject_id = self.request.query_params.get('subject') or self.request.query_params.get('subject_id')
        if subject_id:
            qs = qs.filter(
                Q(exam__subject_id=subject_id) |
                Q(exam__versions__question_orders__question__lesson__unit__class_subject__subject_id=subject_id) |
                Q(exam__versions__question_orders__question__lesson__unit__semester_subject__fk_subject_id=subject_id)
            )

        # Administrative & School Organization Hierarchy (الهيكل الإداري والمؤسسي)
        # يدعم معرّفاً واحداً أو قائمة معرّفات مفصولة بفواصل مثل: office_id=3 أو office_id=3,5
        raw_office = self.request.query_params.get('office_id') or self.request.query_params.get('office')
        office_ids = []
        if raw_office and raw_office != 'all':
            office_ids = [int(x) for x in str(raw_office).split(',') if x.strip().isdigit()]

        if office_ids:
            from OpenSoftCoreV41.common.models.Branch import Organization as CoreOrg
            core_offices = CoreOrg.objects.filter(id__in=office_ids, company_level=30)
            if core_offices.exists():
                child_dirs = CoreOrg.objects.filter(company_level=40, fk_parent_organization__in=core_offices.values_list('id', flat=True), is_deleted=False)
                child_schools = CoreOrg.objects.filter(company_level=50, fk_parent_organization__in=child_dirs.values_list('id', flat=True), is_deleted=False)
                school_names = list(child_schools.values_list('name_ar', flat=True))
                dir_names = list(child_dirs.values_list('name_ar', flat=True))
                clean_dir_names = [d.replace('إدارة التربية والتعليم - مديرية ', '').replace('إدارة التربية والتعليم - ', '').strip() for d in dir_names]
                qs = qs.filter(
                    Q(registration__student_profile__organization__name_ar__in=school_names) |
                    Q(registration__student_profile__directorate__name_ar__in=clean_dir_names) |
                    Q(registration__student_profile__directorate__name_ar__in=dir_names) |
                    Q(exam__governorate_id__in=office_ids)
                )
            else:
                qs = qs.filter(
                    Q(registration__student_profile__governorate_id__in=office_ids) |
                    Q(exam__governorate_id__in=office_ids)
                )

        raw_directorate = self.request.query_params.get('directorate_id') or self.request.query_params.get('directorate')
        directorate_ids = []
        if raw_directorate and raw_directorate != 'all':
            directorate_ids = [int(x) for x in str(raw_directorate).split(',') if x.strip().isdigit()]

        if directorate_ids:
            from OpenSoftCoreV41.common.models.Branch import Organization as CoreOrg
            core_dirs = CoreOrg.objects.filter(id__in=directorate_ids, company_level=40)
            if core_dirs.exists():
                child_schools = CoreOrg.objects.filter(company_level=50, fk_parent_organization__in=core_dirs.values_list('id', flat=True), is_deleted=False)
                school_names = list(child_schools.values_list('name_ar', flat=True))
                clean_names = [d.name_ar.replace('إدارة التربية والتعليم - مديرية ', '').replace('إدارة التربية والتعليم - ', '').strip() for d in core_dirs]
                dir_names = list(core_dirs.values_list('name_ar', flat=True))
                qs = qs.filter(
                    Q(registration__student_profile__organization__name_ar__in=school_names) |
                    Q(registration__student_profile__directorate__name_ar__in=clean_names) |
                    Q(registration__student_profile__directorate__name_ar__in=dir_names) |
                    Q(exam__directorate_id__in=directorate_ids)
                )
            else:
                qs = qs.filter(
                    Q(registration__student_profile__directorate_id__in=directorate_ids) |
                    Q(exam__directorate_id__in=directorate_ids)
                )

        school_id = self.request.query_params.get('school_id') or self.request.query_params.get('school')
        if school_id and school_id != 'all':
            if str(school_id).isdigit():
                from OpenSoftCoreV41.common.models.Branch import Organization as CoreOrg
                sch_org = CoreOrg.objects.filter(id=int(school_id), company_level=50).first()
                if sch_org:
                    qs = qs.filter(
                        Q(registration__student_profile__organization_id=int(school_id)) |
                        Q(registration__student_profile__organization__name_ar=sch_org.name_ar)
                    )
                else:
                    qs = qs.filter(registration__student_profile__organization_id=int(school_id))
            else:
                qs = qs.filter(registration__student_profile__organization__name_ar__icontains=school_id)

        # School Filters
        stage_val = normalize_stage_value(self.request.query_params.get('stage') or self.request.query_params.get('stage_id'))
        if stage_val is not None:
            qs = qs.filter(
                Q(exam__class_track__level__stage=stage_val) |
                Q(exam__subject__class_subjects__class_track__level__stage=stage_val)
            ).distinct()

        class_track_id = self.request.query_params.get('class_track') or self.request.query_params.get('class_track_id')
        if class_track_id:
            qs = qs.filter(
                Q(exam__subject__class_subjects__class_track_id=class_track_id) |
                Q(exam__class_track_id=class_track_id)
            ).distinct()

        level_id = self.request.query_params.get('level') or self.request.query_params.get('level_id')
        if level_id:
            qs = qs.filter(
                Q(exam__class_track__level_id=level_id) |
                Q(exam__subject__class_subjects__class_track__level_id=level_id)
            ).distinct()

        track_id = self.request.query_params.get('track') or self.request.query_params.get('track_id') or self.request.query_params.get('branch')
        if track_id:
            qs = qs.filter(
                Q(exam__class_track__track_id=track_id) |
                Q(exam__subject__class_subjects__class_track__track_id=track_id)
            ).distinct()

        # University Filters
        college_id = self.request.query_params.get('college') or self.request.query_params.get('fk_college')
        if college_id:
            qs = qs.filter(
                Q(exam__versions__question_orders__question__lesson__unit__semester_subject__fk_specialization__fk_college_id=college_id) |
                Q(exam__subject__semester_subjects__fk_specialization__fk_college_id=college_id)
            )

        dept_id = self.request.query_params.get('department') or self.request.query_params.get('fk_department') or self.request.query_params.get('section')
        if dept_id:
            qs = qs.filter(
                Q(exam__versions__question_orders__question__lesson__unit__semester_subject__fk_specialization__fk_section_id=dept_id) |
                Q(exam__subject__semester_subjects__fk_specialization__fk_section_id=dept_id)
            )

        spec_id = self.request.query_params.get('specialization') or self.request.query_params.get('fk_specialization')
        if spec_id:
            qs = qs.filter(
                Q(exam__versions__question_orders__question__lesson__unit__semester_subject__fk_specialization_id=spec_id) |
                Q(exam__subject__semester_subjects__fk_specialization_id=spec_id)
            )

        sem_sub_id = self.request.query_params.get('semester_subject') or self.request.query_params.get('fk_semester_subject')
        if sem_sub_id:
            qs = qs.filter(
                Q(exam__versions__question_orders__question__lesson__unit__semester_subject_id=sem_sub_id) |
                Q(exam__subject__semester_subjects__id=sem_sub_id)
            )

        # Institute Filters
        inst_field_id = self.request.query_params.get('institute_field')
        if inst_field_id:
            qs = qs.filter(
                Q(exam__versions__question_orders__question__lesson__unit__institute_subject__field_id=inst_field_id) |
                Q(exam__subject__institute_subjects__field_id=inst_field_id)
            )

        inst_system_id = self.request.query_params.get('institute_education_system')
        if inst_system_id:
            qs = qs.filter(
                Q(exam__versions__question_orders__question__lesson__unit__institute_subject__specialization__education_system_id=inst_system_id) |
                Q(exam__subject__institute_subjects__specialization__education_system_id=inst_system_id)
            )

        inst_spec_id = self.request.query_params.get('institute_specialization')
        if inst_spec_id:
            qs = qs.filter(
                Q(exam__versions__question_orders__question__lesson__unit__institute_subject__specialization_id=inst_spec_id) |
                Q(exam__subject__institute_subjects__specialization_id=inst_spec_id)
            )

        inst_sub_id = self.request.query_params.get('institute_subject')
        if inst_sub_id:
            qs = qs.filter(
                Q(exam__versions__question_orders__question__lesson__unit__institute_subject_id=inst_sub_id) |
                Q(exam__subject__institute_subjects__id=inst_sub_id)
            )

        submission_status = self.request.query_params.get('status')
        if submission_status:
            qs = qs.filter(status=submission_status)

        batch_id = self.request.query_params.get('batch') or self.request.query_params.get('batch_id')
        if batch_id:
            qs = qs.filter(batch_id=batch_id)

        search = self.request.query_params.get('search')
        if search:
            qs = qs.filter(
                Q(registration__seatNumber__icontains=search) |
                Q(registration__student__first_name__icontains=search) |
                Q(registration__student__last_name__icontains=search) |
                Q(registration__student__username__icontains=search) |
                Q(registration__student_profile__name_ar__icontains=search) |
                Q(registration__student_profile__academic_number__icontains=search) |
                Q(exam__title__icontains=search) |
                Q(exam__uniqueCode__icontains=search)
            )

        return qs.order_by('-id').distinct()

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        if instance.layout_result and instance.layout_result.get("dispatched_to_control"):
            receipt = instance.layout_result.get("control_receipt_code", "CTL-CONFIRMED")
            return Response({
                "success": False,
                "message": f"لا يمكن حذف هذه الورقة؛ لقد تم قفل درجاتها واعتمادها رسمياً في الكنترول المركزي (إيصال: {receipt})."
            }, status=status.HTTP_403_FORBIDDEN)
        return super().destroy(request, *args, **kwargs)

    def update(self, request, *args, **kwargs):
        instance = self.get_object()
        if instance.layout_result and instance.layout_result.get("dispatched_to_control"):
            receipt = instance.layout_result.get("control_receipt_code", "CTL-CONFIRMED")
            return Response({
                "success": False,
                "message": f"لا يمكن تعديل هذه الورقة؛ لقد تم قفل درجاتها واعتمادها رسمياً في الكنترول المركزي (إيصال: {receipt})."
            }, status=status.HTTP_403_FORBIDDEN)
        return super().update(request, *args, **kwargs)

    def partial_update(self, request, *args, **kwargs):
        instance = self.get_object()
        if instance.layout_result and instance.layout_result.get("dispatched_to_control"):
            receipt = instance.layout_result.get("control_receipt_code", "CTL-CONFIRMED")
            return Response({
                "success": False,
                "message": f"لا يمكن تعديل هذه الورقة؛ لقد تم قفل درجاتها واعتمادها رسمياً في الكنترول المركزي (إيصال: {receipt})."
            }, status=status.HTTP_403_FORBIDDEN)
        return super().partial_update(request, *args, **kwargs)

    @action(detail=False, methods=['get'])
    def stats(self, request):
        """Calculates aggregate OMR processing statistics directly in database."""
        qs = self.get_queryset()
        aggregates = qs.aggregate(
            total=Count('id'),
            completed=Count('id', filter=Q(status=Submission.Status.COMPLETED)),
            needs_review=Count('id', filter=Q(status=Submission.Status.NEEDS_REVIEW)),
            failed=Count('id', filter=Q(status=Submission.Status.FAILED)),
            pending=Count('id', filter=Q(status__in=[Submission.Status.PENDING, Submission.Status.ALIGNING, Submission.Status.OMR_PROCESSING])),
            avg_score=Avg('total_score', filter=Q(status=Submission.Status.COMPLETED))
        )
        return Response({
            "total": aggregates['total'] or 0,
            "completed": aggregates['completed'] or 0,
            "needs_review": aggregates['needs_review'] or 0,
            "failed": aggregates['failed'] or 0,
            "pending": aggregates['pending'] or 0,
            "average_score": round(float(aggregates['avg_score'] or 0), 2)
        })

    @action(detail=False, methods=['post'], url_path='bulk-upload', parser_classes=[MultiPartParser, FormParser])
    def bulk_upload(self, request):
        """
        المسح الضوئي الجماعي الموحّد (Thin Adapter → omr.services.batch_service).
        يستقبل صور فردية، TIFF متعدد الصفحات، PDF متعدد الصفحات، أو ZIP.
        """
        from exams.models.Exam import Exam

        uploaded_files = request.FILES.getlist('files') or request.FILES.getlist('images') or []
        single_file = request.FILES.get('file')
        if single_file and not uploaded_files:
            uploaded_files = [single_file]

        if not uploaded_files:
            return Response(
                {"success": False, "message": "لم يتم العثور على أي ملفات أو صور للمعالجة"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        exam_id = request.data.get('exam_id') or request.data.get('exam')
        exam_obj = None
        if exam_id:
            try:
                exam_obj = Exam.objects.filter(id=int(exam_id), is_deleted=False).first()
            except (ValueError, TypeError):
                pass
        if not exam_obj:
            return Response(
                {"success": False, "message": "يرجى تحديد الاختبار المطلوب قبل بدء معالجة الدفعة"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        want_annotated = str(request.data.get('render_annotated', 'false')).strip().lower() in ('true', '1', 'yes')
        payload = _batch_service.process_batch_uploads(
            uploaded_files=uploaded_files,
            exam_obj=exam_obj,
            template_id=request.data.get('template_id', 'AUTO'),
            dpi=int(request.data.get('dpi', 300)),
            batch_title=request.data.get('title') or request.data.get('name'),
            request_user=request.user,
            request=request,
            render_annotated=want_annotated,
            progress_token=request.data.get('progress_token'),
        )
        http_code = payload.pop('http_status', status.HTTP_200_OK)
        return Response(payload, status=http_code)

    @action(detail=True, methods=['post'])
    def reprocess(self, request, pk=None):
        """
        إعادة معالجة وتصحيح حقيقية للورقة عبر استدعاء محرك OMR مجدداً على الصورة الأصلية.
        """
        import os
        from omr.api import _grade_with_template
        from omr.models.OMRSheetResult import OMRSheetResult
        from omr.models.OMRQuestionResult import OMRQuestionResult

        submission = self.get_object()

        if submission.layout_result and submission.layout_result.get("dispatched_to_control"):
            receipt = submission.layout_result.get("control_receipt_code", "CTL-CONFIRMED")
            return Response({
                "success": False,
                "message": f"لا يمكن إعادة تصحيح هذه الورقة؛ لقد تم اعتمادها وقفلها رسمياً بنظام الكنترول المركزي (إيصال: {receipt})."
            }, status=status.HTTP_403_FORBIDDEN)

        if not submission.original_image or not os.path.exists(submission.original_image.path):
            submission.status = Submission.Status.PENDING
            submission.error_message = ""
            submission.save(update_fields=['status', 'error_message'])
            return Response({
                "success": True,
                "id": submission.id,
                "status": submission.status,
                "message": "تم تحويل الورقة إلى وضع قيد الانتظار (لم يتم العثور على ملف الصورة الأصلية على القرص)"
            })

        try:
            # استخراج مفتاح الحل وأوزان الأسئلة للاختبار من اللقطة المجمدة والمشفرة
            answer_key = {}
            marks_map = {}
            if submission.exam_version:
                answer_key, marks_map = submission.exam_version.get_answer_key_and_weights()

            resolved_exam_id = submission.exam_id or (submission.exam_version.exam_id if submission.exam_version else None)
            # في إعادة التصحيح نستخدم AUTO مع exam_id ليُصحَّح أي ربط قديم خاطئ للقالب تلقائياً
            template_id = "AUTO" if resolved_exam_id else ((submission.layout_result or {}).get("template_id") or "AUTO")
            grading_result = _grade_with_template(
                submission.original_image.path,
                template_id=template_id,
                answer_key=answer_key,
                dpi=300,
                original_filename=os.path.basename(submission.original_image.name),
                marks_map=marks_map,
                exam_id=resolved_exam_id,
            )

            score_val = float(grading_result.get("score", 0.0))
            max_score_val = float(grading_result.get("max_score", len(grading_result.get("questions", []))))
            total_q = grading_result.get("total_questions", len(grading_result.get("questions", [])))
            ambiguous_c = grading_result.get("ambiguous_count", 0)
            avg_conf = float(grading_result.get("overall_confidence") or 0.95)

            new_status = Submission.Status.NEEDS_REVIEW if (ambiguous_c > 0 or avg_conf < 0.82) else Submission.Status.COMPLETED

            submission.mcq_score = score_val
            submission.total_score = score_val
            submission.status = new_status
            submission.overall_confidence = avg_conf
            submission.processing_time_ms = grading_result.get("processing_ms", 0.0)
            submission.omr_result = grading_result.get("questions", [])
            lr = submission.layout_result or {}
            lr["total_correct"] = grading_result.get("total_correct", 0)
            lr["max_score"] = max_score_val
            lr["score_percent"] = round((score_val / max(max_score_val, 1.0)) * 100.0, 1)
            if grading_result.get("template_id"):
                lr["template_id"] = grading_result.get("template_id")
            if grading_result.get("template_name"):
                lr["template_name"] = grading_result.get("template_name")
            submission.layout_result = lr

            # تحديث صورة الفحص والتدقيق المُعلَّقة بعد إعادة التصحيح
            ann_b64 = grading_result.get("annotated_image") or ""
            if ann_b64:
                try:
                    import base64 as _b64
                    from django.core.files.base import ContentFile as _CF
                    raw_b64 = ann_b64.split(",", 1)[1] if "," in ann_b64 else ann_b64
                    submission.aligned_image.save(
                        f"reprocessed_annotated_{submission.id}.png",
                        _CF(_b64.b64decode(raw_b64)),
                        save=False,
                    )
                except Exception:
                    logger.warning("Failed to save reprocessed annotated image for submission %s", submission.id, exc_info=True)

            submission.save()

            # تحديث OMRSheetResult
            sheet_res, _ = OMRSheetResult.objects.get_or_create(submission=submission)
            sheet_res.confidence = avg_conf
            sheet_res.total_questions = total_q
            sheet_res.answered_questions = grading_result.get("total_answered", 0)
            sheet_res.correct_answers = grading_result.get("total_correct", 0)
            sheet_res.wrong_answers = grading_result.get("total_wrong", 0)
            sheet_res.unanswered = grading_result.get("total_empty", 0)
            sheet_res.ambiguous_count = ambiguous_c
            sheet_res.mcq_score = score_val
            sheet_res.mcq_max_score = max_score_val
            sheet_res.save()

            # إعادة حفظ الأسئلة مع الحقول المحصنة
            OMRQuestionResult.objects.filter(sheet_result=sheet_res).delete()
            for q_item in grading_result.get("questions", []):
                q_num = int(q_item.get("question_id") or q_item.get("q") or 1)
                q_weight = float(marks_map.get(str(q_num), q_item.get("max_mark", 1.0)))
                c_choice = q_item.get("candidate_choice") or q_item.get("marked_choice")
                f_choice = q_item.get("final_marked_choice") or q_item.get("marked_choice")
                b_state = q_item.get("bubble_state") or q_item.get("mode", "empty")
                OMRQuestionResult.objects.create(
                    sheet_result=sheet_res,
                    question_number=q_num,
                    marked_choice=f_choice,
                    candidate_choice=c_choice,
                    final_marked_choice=f_choice,
                    original_marked_choice=c_choice,
                    original_bubble_state=b_state,
                    correct_choice=q_item.get("correct_choice") or q_item.get("correct"),
                    is_correct=q_item.get("is_correct"),
                    bubble_state=b_state,
                    choice_confidences=q_item.get("choice_confidences") or {},
                    final_confidence=float(q_item.get("final_confidence") or q_item.get("confidence") or 0.95),
                    decision_confidence=float(q_item.get("decision_confidence", 1.0)),
                    needs_review=bool(q_item.get("needs_review", False)),
                    review_priority=q_item.get("review_priority", "NONE"),
                    assigned_weight=q_weight,
                    marks_awarded=float(q_item.get("marks_awarded", q_weight if q_item.get("is_correct") else 0.0)),
                )

            AuditLog.objects.create(
                user=request.user if request.user.is_authenticated else None,
                action=AuditLog.ActionChoices.UPDATE,
                resource_type='Submission',
                resource_id=str(submission.id),
                description=f"إعادة تصحيح ورقة الإجابة #{submission.id}: النتيجة ({score_val}/{total_q})"
            )

            return Response({
                "success": True,
                "id": submission.id,
                "status": submission.status,
                "score": score_val,
                "max_score": total_q,
                "confidence": avg_conf,
                "message": "تمت إعادة تصحيح الورقة وتحديث الدرجات بنجاح"
            })

        except Exception as e:
            return Response({"success": False, "message": f"فشلت إعادة التصحيح: {e}"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    @action(detail=True, methods=['post'])
    def update_review(self, request, pk=None):
        """
        Human reviewer manual override for MCQ / Essay score.
        Body:
            mcq_score: float (optional)
            essay_score: float (optional)
            total_score: float (optional)
            status: str (default 'completed')
        """
        submission = self.get_object()

        if submission.layout_result and submission.layout_result.get("dispatched_to_control"):
            receipt = submission.layout_result.get("control_receipt_code", "CTL-CONFIRMED")
            return Response({
                "success": False,
                "message": f"لا يمكن تعديل درجات هذه الورقة؛ لقد تم اعتمادها وقفلها رسمياً بنظام الكنترول المركزي (إيصال: {receipt})."
            }, status=status.HTTP_403_FORBIDDEN)

        mcq_score = request.data.get('mcq_score')
        essay_score = request.data.get('essay_score')
        new_status = request.data.get('status', Submission.Status.COMPLETED)

        with transaction.atomic():
            if mcq_score is not None:
                submission.mcq_score = mcq_score
            if essay_score is not None:
                submission.essay_score = essay_score

            # Auto calculate total if not explicitly given
            calc_mcq = float(submission.mcq_score or 0)
            calc_essay = float(submission.essay_score or 0)
            submission.total_score = request.data.get('total_score', calc_mcq + calc_essay)
            submission.status = new_status
            submission.save()

            AuditLog.objects.create(
                user=request.user if request.user.is_authenticated else None,
                action=AuditLog.ActionChoices.UPDATE,
                resource_type='Submission',
                resource_id=str(submission.id),
                description=f"مراجعة واعتماد يدوي لدرجة الورقة #{submission.id}: المجموع ({submission.total_score})"
            )

        return Response({
            "success": True,
            "id": submission.id,
            "status": submission.status,
            "total_score": submission.total_score,
            "message": "تم حفظ نتائج المراجعة البشرية بنجاح"
        })
