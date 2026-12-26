from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework import status
from django.db import transaction
from django.db.models import Q
from omr.services.exam_linking_filters import (
    apply_hierarchy_filters,
    apply_subject_filter,
    get_geo_params,
    resolve_directorate_scope,
    resolve_governorate_scope,
)
from omr.models.OMRSheetResult import OMRSheetResult
from omr.models.OMRQuestionResult import OMRQuestionResult
from omr.serializers.OMRSheetResult import OMRSheetResultSerializer
from OpenSoftCoreV41.common.models.Branch import Organization as CoreOrg

class OMRHumanReviewMVS(AllMVS):
    """
    Dedicated ModelViewSet for OMR Human Review Screen.
    Endpoint: /api/omr/human-review/
    Used by: OMRHumanReviewView.vue
    """
    queryset = OMRSheetResult.objects.filter(is_deleted=False).select_related(
        'submission__exam__subject',
        'submission__registration__student',
        'submission__registration__student_profile'
    ).prefetch_related('questions')
    serializer_class = OMRSheetResultSerializer
    enable_actions = ['all', 'select', 'list', 'second_list', 'retrieve', 'filter', 'filter_paginate']

    def get_queryset(self):
        qs = super().get_queryset()

        inst_type = self.request.query_params.get('institution_type')
        if inst_type and inst_type != 'all':
            qs = qs.filter(submission__exam__institution_type=inst_type)

        qp = self.request.query_params
        qs = apply_hierarchy_filters(qs, qp, prefix='submission__exam__')
        subject_id = qp.get('subject') or qp.get('subject_id')
        if subject_id and str(subject_id).strip() != 'all':
            qs = apply_subject_filter(qs, subject_id, inst_type, prefix='submission__exam__')

        exam_id = qp.get('exam') or qp.get('exam_id')
        if exam_id:
            qs = qs.filter(submission__exam_id=exam_id)

        school_id, directorate_id, dir_is_org, office_id, gov_is_org = get_geo_params(self.request)
        if school_id and school_id != 'all':
            sch_ids = [int(x) for x in str(school_id).split(',') if x.strip().isdigit()]
            sch_names = [x.strip() for x in str(school_id).split(',') if not x.strip().isdigit() and x.strip()]
            q_sch = Q()
            if sch_ids:
                q_sch |= Q(submission__registration__student_profile__organization_id__in=sch_ids)
                core_names = list(CoreOrg.objects.filter(id__in=sch_ids, company_level=50).values_list('name_ar', flat=True))
                if core_names:
                    q_sch |= Q(submission__registration__student_profile__organization__name_ar__in=core_names)
            if sch_names:
                q_sch |= Q(submission__registration__student_profile__organization__name_ar__in=sch_names)
            qs = qs.filter(q_sch)
        elif directorate_id and directorate_id != 'all':
            dir_names, child_schools, fk_dir_ids, _ = resolve_directorate_scope(directorate_id, is_org_id=dir_is_org)
            reg_q = Q()
            if dir_names:
                reg_q |= Q(submission__registration__student_profile__directorate__name_ar__in=dir_names)
            if child_schools:
                reg_q |= Q(submission__registration__student_profile__organization__name_ar__in=child_schools)
            if fk_dir_ids:
                reg_q |= Q(submission__registration__student_profile__directorate_id__in=fk_dir_ids) | Q(submission__registration__student_profile__organization__fk_directorate_id__in=fk_dir_ids)
            qs = qs.filter(reg_q if reg_q.children else Q(pk__in=[]))
        elif office_id and office_id != 'all':
            gov_names, child_schools, gov_ids = resolve_governorate_scope(office_id, is_org_id=gov_is_org)
            reg_q = Q()
            if gov_names:
                reg_q |= Q(submission__registration__student_profile__directorate__fk_governorate__name_ar__in=gov_names)
            if child_schools:
                reg_q |= Q(submission__registration__student_profile__organization__name_ar__in=child_schools)
            if gov_ids:
                reg_q |= Q(submission__registration__student_profile__directorate__fk_governorate_id__in=gov_ids) | Q(submission__registration__student_profile__organization__fk_governorate_id__in=gov_ids)
            qs = qs.filter(reg_q if reg_q.children else Q(pk__in=[]))
        qs = qs.distinct()

        # ── Status and Metric Filters ──
        review_status = self.request.query_params.get('status')
        if review_status:
            if review_status == 'pending':
                qs = qs.filter(Q(status='needs_review') | Q(confidence__lt=0.85) | Q(ambiguous_count__gt=0))
            elif review_status == 'verified':
                qs = qs.filter(status='verified')

        metric_filter = self.request.query_params.get('metric_filter') or self.request.query_params.get('filter')
        if metric_filter and metric_filter != 'all':
            if metric_filter == 'pending':
                qs = qs.filter(Q(status='needs_review') | Q(confidence__lt=0.85) | Q(ambiguous_count__gt=0))
            elif metric_filter == 'verified':
                qs = qs.filter(status='verified')
            elif metric_filter == 'ambiguous':
                qs = qs.filter(ambiguous_count__gt=0)
            elif metric_filter == 'perfect':
                qs = qs.filter(confidence__gte=0.85, ambiguous_count=0, answered_questions__gt=0)
            elif metric_filter == 'low_score':
                qs = qs.filter(mcq_score__lt=50)
            elif metric_filter == 'zero':
                qs = qs.filter(answered_questions=0)

        search = self.request.query_params.get('search')
        if search:
            qs = qs.filter(
                Q(submission__registration__seatNumber__icontains=search) |
                Q(submission__registration__student__first_name__icontains=search) |
                Q(submission__registration__student__last_name__icontains=search) |
                Q(submission__registration__student_profile__name_ar__icontains=search) |
                Q(submission__exam__title__icontains=search) |
                Q(id__icontains=search)
            )

        return qs.order_by('confidence', '-created_at').distinct()

    @action(detail=False, methods=['get'])
    def stats(self, request):
        """Statistics of sheets requiring human review."""
        base_qs = self.get_queryset()
        total_count = base_qs.count()
        pending_review = base_qs.filter(Q(status='needs_review') | Q(confidence__lt=0.85) | Q(ambiguous_count__gt=0)).count()
        ambiguous_total = base_qs.filter(ambiguous_count__gt=0).count()
        completed = base_qs.filter(status='verified').count()
        perfect_total = base_qs.filter(confidence__gte=0.85, ambiguous_count=0, answered_questions__gt=0).count()
        zero_total = base_qs.filter(answered_questions=0).count()

        return Response({
            "totalSheets": total_count,
            "pendingReview": pending_review,
            "verifiedSheets": completed,
            "ambiguousSheets": ambiguous_total,
            "perfectSheets": perfect_total,
            "zeroSheets": zero_total,
        })

    @action(detail=True, methods=['post'], url_path='approve-review')
    def approve_review(self, request, pk=None):
        """Mark sheet review as completed after human audit."""
        sheet = self.get_object()

        # ── فحص قفل الكنترول المركزي ─────────────────────────────────────
        if hasattr(sheet, 'submission') and sheet.submission:
            lr = sheet.submission.layout_result or {}
            if lr.get("dispatched_to_control") is True or lr.get("dispatched_to_control") == "true":
                return Response({
                    "success": False,
                    "message": "لا يمكن اعتماد المراجعة: درجات هذا الاختبار مقفلة ومرحلة رسمياً إلى نظام الكنترول المركزي. يتطلب التعديل إلغاء الترحيل أولاً."
                }, status=status.HTTP_403_FORBIDDEN)

        sheet.status = 'verified'
        sheet.confidence = max(sheet.confidence, 0.95)
        sheet.save(update_fields=['status', 'confidence'])

        if hasattr(sheet, 'submission') and sheet.submission:
            from submissions.models.Submission import Submission
            sheet.submission.status = Submission.Status.COMPLETED
            sheet.submission.save(update_fields=['status'])

        return Response({
            "success": True,
            "message": "تم اعتماد مراجعة ورقة الإجابة بنجاح",
            "data": self.get_serializer(sheet).data
        })

    @action(detail=True, methods=['post'], url_path='override-question')
    def override_question(self, request, pk=None):
        """Manual human override of a specific question's detected bubble with audit logging and atomic locking."""
        q_num = request.data.get('question_number')
        choice = None
        for k in ['marked_choice', 'new_choice', 'choice']:
            if k in request.data:
                choice = request.data[k]
                break

        if q_num is None:
            return Response({"success": False, "message": "يجب تحديد رقم السؤال"}, status=status.HTTP_400_BAD_REQUEST)

        choice_str = str(choice).strip().upper() if (choice is not None and str(choice).strip()) else None

        from omr.models.OMRReviewAuditLog import OMRReviewAuditLog
        from omr.providers.opencv_omr import normalize_choice

        try:
            with transaction.atomic():
                # Gate 6: قفل تنافسي صريح لمنع التعديل المتزامن
                sheet = OMRSheetResult.objects.select_for_update().get(pk=pk)

                # ── فحص قفل الكنترول المركزي ─────────────────────────────────────
                if hasattr(sheet, 'submission') and sheet.submission:
                    lr = sheet.submission.layout_result or {}
                    if lr.get("dispatched_to_control") is True or str(lr.get("dispatched_to_control")).lower() == "true":
                        return Response({
                            "success": False,
                            "message": "تم رفض التعديل: درجات هذا الاختبار مقفلة ومرحلة رسمياً لنظام الكنترول المركزي. يجب إلغاء الترحيل أولاً بطلب من إدارة الكنترول."
                        }, status=status.HTTP_403_FORBIDDEN)

                q_res = OMRQuestionResult.objects.select_for_update().get(sheet_result=sheet, question_number=q_num)

                # حفظ لقطة السؤال قبل التعديل
                before_snapshot = {
                    "marked_choice": q_res.marked_choice,
                    "candidate_choice": q_res.candidate_choice,
                    "final_marked_choice": q_res.final_marked_choice,
                    "bubble_state": q_res.bubble_state,
                    "is_correct": q_res.is_correct,
                    "marks_awarded": float(q_res.marks_awarded or 0.0),
                    "needs_review": q_res.needs_review,
                    "assigned_weight": float(q_res.assigned_weight or 1.0),
                }

                # تحديث القرار البشري مع الحفاظ على الأصل
                q_res.marked_choice = choice_str or ""
                q_res.final_marked_choice = choice_str
                is_right = (normalize_choice(choice_str) == normalize_choice(q_res.correct_choice)) if (q_res.correct_choice and choice_str) else False
                q_res.is_correct = is_right
                q_res.bubble_state = OMRQuestionResult.BubbleState.FILLED if choice_str else OMRQuestionResult.BubbleState.EMPTY
                q_res.final_confidence = 1.0
                q_res.decision_confidence = 1.0
                q_res.needs_review = False
                q_res.review_priority = "NONE"

                # احتساب الدرجة بالاعتماد على assigned_weight الحقيقي وليس المتوسط
                q_weight = float(q_res.assigned_weight or 1.0)
                q_res.marks_awarded = q_weight if is_right else 0.0
                q_res.save()

                # حفظ لقطة السؤال بعد التعديل
                after_snapshot = {
                    "marked_choice": q_res.marked_choice,
                    "candidate_choice": q_res.candidate_choice,
                    "final_marked_choice": q_res.final_marked_choice,
                    "bubble_state": q_res.bubble_state,
                    "is_correct": q_res.is_correct,
                    "marks_awarded": float(q_res.marks_awarded),
                    "needs_review": q_res.needs_review,
                    "assigned_weight": q_weight,
                }

                # توثيق التدقيق الجنائي في OMRReviewAuditLog
                reason_code = request.data.get('reason_code', OMRReviewAuditLog.ReasonCode.OTHER)
                reason_text = request.data.get('reason_text', '')
                reviewer_user = request.user if (request.user and request.user.is_authenticated) else None
                ip_addr = request.META.get('REMOTE_ADDR')

                OMRReviewAuditLog.objects.create(
                    sheet_result=sheet,
                    question_result=q_res,
                    reviewer=reviewer_user,
                    reason_code=reason_code,
                    reason_text=reason_text,
                    before_snapshot=before_snapshot,
                    after_snapshot=after_snapshot,
                    ip_address=ip_addr,
                )

                # إعادة احتساب إحصائيات الورقة ودرجة التسليم
                all_q = list(OMRQuestionResult.objects.filter(sheet_result=sheet))
                sheet.correct_answers = sum(1 for q in all_q if q.is_correct)
                sheet.wrong_answers = sum(1 for q in all_q if q.is_correct is False and q.final_marked_choice)
                sheet.unanswered = sum(1 for q in all_q if not q.final_marked_choice)
                sheet.ambiguous_count = sum(1 for q in all_q if q.needs_review)

                computed_score = sum(float(q.marks_awarded or 0.0) for q in all_q)
                sheet.mcq_score = round(max(0.0, computed_score), 2)
                sheet.save()

                if hasattr(sheet, 'submission') and sheet.submission:
                    from submissions.models.Submission import Submission
                    sub = sheet.submission
                    sub.mcq_score = sheet.mcq_score
                    essay_sc = float(sub.essay_score or 0.0)
                    sub.total_score = round(float(sheet.mcq_score) + essay_sc, 2)
                    lr = sub.layout_result or {}
                    lr["total_correct"] = sheet.correct_answers
                    max_sc = float(sheet.mcq_max_score or sheet.total_questions or 100)
                    lr["score_percent"] = round((float(sub.total_score) / max(1.0, max_sc)) * 100.0, 1)
                    sub.layout_result = lr
                    if sheet.ambiguous_count == 0 and not sub.error_message:
                        sub.status = Submission.Status.REVIEWED
                    sub.save(update_fields=['mcq_score', 'total_score', 'layout_result', 'status'])

            return Response({
                "success": True,
                "message": f"تم تعديل إجابة السؤال {q_num} وتوثيق التدقيق بنجاح",
                "data": self.get_serializer(sheet).data
            })
        except OMRQuestionResult.DoesNotExist:
            return Response({"success": False, "message": "السؤال غير موجود"}, status=status.HTTP_404_NOT_FOUND)
        except OMRSheetResult.DoesNotExist:
            return Response({"success": False, "message": "ورقة الإجابة غير موجودة"}, status=status.HTTP_404_NOT_FOUND)
