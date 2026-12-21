from OpenSoftCoreV41.utils.helpers.exceptions import ValidationException
from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS
from OpenSoftCoreV41.utils.model_view_set.query_set import QuerySetForOrderingAndSearchMVS
from OpenSoftCoreV41.utils.services.ordering import ModelQuerySetForOrderingAndSearchMVS
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework import status
from django.db import transaction
from django.db.models import Count, Q

from academic.choices.school_choices import normalize_stage_value
from exams.models.Exam import Exam
from exams.models.ExamVersion import ExamVersion
from exams.models.StudentExamRegistration import StudentExamRegistration
from exams.serializers.Exam import ExamSerializer

class ExamArchiveMVS(AllMVS):
    """
    Dedicated ModelViewSet for Archived Exams View.
    Endpoint: /api/exams/exam-archive/
    Used by: ExamArchiveView.vue
    """
    queryset = Exam.objects.select_related(
        'subject',
        'school_subject',
        'class_subject',
        'class_subject__school_subject',
        'year', 
        'examSchedule',
        'examGenerationSetting',
        'governorate',
        'directorate',
        'region',
        'country',
        'class_track',
        'class_track__level',
        'approved_by',
    ).prefetch_related(
        'versions__question_orders',
        'target_scopes__governorate',
        'target_scopes__directorate',
        'target_scopes__region',
        'target_scopes__organization'
    ).annotate(
        annotated_students_count=Count('versions__registered_students', filter=Q(versions__registered_students__is_deleted=False), distinct=True),
        annotated_versions_count=Count('versions', filter=Q(versions__is_deleted=False), distinct=True)
    ).distinct().order_by('-created_at')
    
    serializer_class = ExamSerializer
    filterset_fields = {
        'year': ['exact'],
        'institution_type': ['exact'],
        'creation_mode': ['exact'],
        'examSchedule': ['exact'],
    }

    def get_queryset(self):
        params = self.request.query_params
        search = (params.get('search') or '').strip()
        if search:
            # Bypass AllMVS automatic SearchUtils (which triggers SQL errors on annotated/distinct Exam querysets)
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

        inst_type = params.get('institution_type')
        if inst_type and inst_type != 'all':
            qs = qs.filter(institution_type=inst_type)

        creation_mode = self.request.query_params.get('creation_mode')
        if creation_mode and creation_mode != 'all':
            qs = qs.filter(creation_mode=creation_mode)

        is_approved_param = self.request.query_params.get('is_approved')
        if is_approved_param is not None and is_approved_param != '':
            if str(is_approved_param).lower() in ('true', '1', 'yes'):
                qs = qs.filter(is_approved=True)
            elif str(is_approved_param).lower() in ('false', '0', 'no'):
                qs = qs.filter(is_approved=False)

        ready_for_print = self.request.query_params.get('ready_for_print')
        if ready_for_print and str(ready_for_print).lower() in ('true', '1', 'yes'):
            from exams.models.ExamDistribution import ExamDistribution
            distributed_exam_ids = ExamDistribution.objects.filter(
                is_deleted=False
            ).exclude(
                status=ExamDistribution.Status.CANCELLED
            ).values_list('exam_id', flat=True).distinct()
            qs = qs.filter(
                is_approved=True
            ).filter(
                Q(creation_mode='imported_models') | Q(id__in=distributed_exam_ids)
            )

        subject_id = self.request.query_params.get('subject') or self.request.query_params.get('subject_id') or self.request.query_params.get('institute_subject')
        if subject_id:
            from academic.models.schools.SchoolSubject import SchoolSubject
            from academic.models.schools.SchoolClassSubject import SchoolClassSubject
            from exams.models.ExamQuestionOrder import ExamQuestionOrder
            matched_univ_ids = list(
                SchoolClassSubject.objects.filter(
                    school_subject_id=subject_id,
                    is_deleted=False,
                    subject_id__isnull=False,
                ).values_list('subject_id', flat=True).distinct()
            )
            q_exam_ids = list(
                ExamQuestionOrder.objects.filter(is_deleted=False).filter(
                    Q(question__school_lesson__unit__school_subject_id=subject_id) |
                    Q(question__school_lesson__unit__class_subject__school_subject_id=subject_id) |
                    Q(question__school_lesson__school_subject_id=subject_id) |
                    Q(question__lesson__unit__semester_subject__fk_subject_id=subject_id) |
                    Q(question__lesson__subject_id=subject_id)
                ).values_list('examVersion__exam_id', flat=True).distinct()
            )
            subj_q = (
                Q(school_subject_id=subject_id) |
                Q(class_subject__school_subject_id=subject_id) |
                Q(subject_id=subject_id)
            )
            if matched_univ_ids:
                subj_q |= Q(subject_id__in=matched_univ_ids)
            if q_exam_ids:
                subj_q |= Q(id__in=q_exam_ids)
            ss = SchoolSubject.objects.filter(id=subject_id).first()
            if ss and ss.name_ar:
                subj_q |= Q(subject__name_ar=ss.name_ar)
            qs = qs.filter(subj_q)

        # University Filters
        college_id = self.request.query_params.get('college') or self.request.query_params.get('fk_college')
        if college_id:
            qs = qs.filter(
                Q(versions__question_orders__question__lesson__unit__semester_subject__fk_specialization__fk_college_id=college_id) |
                Q(subject__semester_subjects__fk_specialization__fk_college_id=college_id)
            )

        dept_id = self.request.query_params.get('department') or self.request.query_params.get('fk_department') or self.request.query_params.get('section')
        if dept_id:
            qs = qs.filter(
                Q(versions__question_orders__question__lesson__unit__semester_subject__fk_specialization__fk_section_id=dept_id) |
                Q(subject__semester_subjects__fk_specialization__fk_section_id=dept_id)
            )

        spec_id = self.request.query_params.get('specialization') or self.request.query_params.get('fk_specialization')
        if spec_id:
            qs = qs.filter(
                Q(versions__question_orders__question__lesson__unit__semester_subject__fk_specialization_id=spec_id) |
                Q(subject__semester_subjects__fk_specialization_id=spec_id)
            )

        sem_sub_id = self.request.query_params.get('semester_subject') or self.request.query_params.get('fk_semester_subject')
        if sem_sub_id:
            qs = qs.filter(
                Q(versions__question_orders__question__lesson__unit__semester_subject_id=sem_sub_id) |
                Q(subject__semester_subjects__id=sem_sub_id)
            )

        # School Filters
        stage_val = normalize_stage_value(self.request.query_params.get('stage') or self.request.query_params.get('stage_id'))
        if stage_val is not None:
            qs = qs.filter(
                Q(class_track__level__stage=stage_val) |
                Q(subject__class_subjects__class_track__level__stage=stage_val)
            ).distinct()

        class_track_id = self.request.query_params.get('class_track') or self.request.query_params.get('class_track_id')
        if class_track_id:
            qs = qs.filter(
                Q(subject__class_subjects__class_track_id=class_track_id) |
                Q(class_track_id=class_track_id)
            ).distinct()

        year_id = self.request.query_params.get('year') or self.request.query_params.get('year_id')
        if year_id:
            qs = qs.filter(year_id=year_id)

        if search:
            search_q = (
                Q(title__icontains=search) |
                Q(uniqueCode__icontains=search) |
                Q(subject__name_ar__icontains=search) |
                Q(school_subject__name_ar__icontains=search) |
                Q(class_subject__school_subject__name_ar__icontains=search)
            )
            clean_id = search.lstrip('#')
            if clean_id.isdigit():
                search_q |= Q(id=int(clean_id))
            qs = qs.filter(search_q)

        if not params.get('sort_by'):
            qs = qs.order_by('-created_at')
        return qs.distinct()

    @action(detail=False, methods=['get'])
    def stats(self, request):
        """Returns statistics for Exam Archive cards (scoped by creation_mode when passed)."""
        cm = request.query_params.get('creation_mode')
        exam_qs = Exam.objects.filter(is_deleted=False)
        ver_qs = ExamVersion.objects.filter(is_deleted=False)
        reg_qs = StudentExamRegistration.objects.filter(is_deleted=False)
        if cm and cm != 'all':
            exam_qs = exam_qs.filter(creation_mode=cm)
            ver_qs = ver_qs.filter(exam__creation_mode=cm)
            reg_qs = reg_qs.filter(examVersion__exam__creation_mode=cm)

        return Response({
            "totalExams": exam_qs.count(),
            "totalModels": ver_qs.count(),
            "registeredStudents": reg_qs.count(),
        })

    @action(detail=True, methods=['get'])
    def dashboard(self, request, pk=None):
        """
        Returns full detailed dashboard payload for a specific archived exam.
        """
        try:
            exam = Exam.objects.select_related('subject', 'year', 'class_track', 'examGenerationSetting', 'governorate', 'directorate').get(pk=pk, is_deleted=False)
        except Exam.DoesNotExist:
            return Response({"success": False, "message": "الاختبار غير موجود"}, status=status.HTTP_404_NOT_FOUND)

        versions = ExamVersion.objects.filter(exam=exam, is_deleted=False).order_by('sequence_order', 'versionCode', 'id')
        versions_list = [
            {
                "id": v.id,
                "versionCode": v.versionCode,
                "sequence_order": getattr(v, 'sequence_order', 1),
                "display_label": getattr(v, 'display_label', None) or v.versionCode,
                "key_status": getattr(v, 'key_status', 'DRAFT'),
            }
            for v in versions
        ]

        first_v = versions.first()
        questions_count = first_v.question_orders.filter(is_deleted=False).count() if first_v else 0
        students_count = StudentExamRegistration.objects.filter(examVersion__exam=exam, is_deleted=False).count()

        # Class track info
        class_track_info = None
        if exam.class_track:
            class_track_info = {
                "id": exam.class_track.id,
                "name": str(exam.class_track),
            }

        # Geographic scope info
        scope_info = {
            "target_scope_level": exam.target_scope_level,
            "governorate": exam.governorate.name_ar if exam.governorate else None,
            "directorate": exam.directorate.name_ar if exam.directorate else None,
        }

        # Generation setting info
        setting_info = None
        if exam.examGenerationSetting:
            s = exam.examGenerationSetting
            setting_info = {
                "easyPercentage": s.easyPercentage,
                "mediumPercentage": s.mediumPercentage,
                "hardPercentage": s.hardPercentage,
            }

        return Response({
            "id": exam.id,
            "title": exam.title,
            "uniqueCode": exam.uniqueCode,
            "subjectName": exam.subject.name_ar if exam.subject else 'عام',
            "yearName": str(exam.year) if exam.year else '-',
            "createdAt": exam.created_at.strftime('%Y-%m-%d') if exam.created_at else '',
            "versionsCount": len(versions_list),
            "versionsList": versions_list,
            "questionsCount": questions_count,
            "studentsCount": students_count,
            "isApproved": exam.is_approved,
            "approvedAt": exam.approved_at.isoformat() if exam.approved_at else None,
            "approvedByName": (f"{getattr(exam.approved_by, 'first_name', '') or ''} {getattr(exam.approved_by, 'last_name', '') or ''}".strip() or getattr(exam.approved_by, 'username', str(exam.approved_by))) if exam.approved_by else None,
            "classTrack": class_track_info,
            "scope": scope_info,
            "setting": setting_info,
        })

    @action(detail=True, methods=['post'], url_path='approve')
    def approve(self, request, pk=None):
        """
        Officially approve the exam AND seat/distribute students cyclically across its models,
        freezing SHA-256 answer keys and locking questions atomically.
        Rule: Approval NEVER completes without seated students (for both bank_generated and imported_models).
        """
        try:
            exam = Exam.objects.get(pk=pk, is_deleted=False)
        except Exam.DoesNotExist:
            return Response({"success": False, "message": "الاختبار غير موجود"}, status=status.HTTP_404_NOT_FOUND)

        existing_students_count = StudentExamRegistration.objects.filter(
            examVersion__exam=exam, is_deleted=False
        ).count()

        if exam.is_approved and existing_students_count > 0:
            return Response({
                "success": True,
                "message": f"الاختبار معتمد مسبقاً ومُسكّن عليه ({existing_students_count}) طالب.",
                "is_approved": True,
                "studentsCount": existing_students_count,
            })

        from django.db import transaction
        from django.utils import timezone
        from bank.models.Question import Question
        from exams.services.exam_registration_service import (
            get_eligible_students_queryset,
            register_students_for_exam,
        )

        active_versions = list(
            ExamVersion.objects.filter(exam=exam, is_deleted=False).order_by('sequence_order', 'versionCode', 'id')
        )
        if not active_versions:
            return Response({
                "success": False,
                "message": "لا يمكن اعتماد الاختبار لعدم وجود أي نموذج نشط بداخله.",
            }, status=status.HTTP_400_BAD_REQUEST)

        eligible_count = get_eligible_students_queryset(exam).count()
        if existing_students_count == 0 and eligible_count == 0:
            ct_label = ""
            if exam.class_track_id and getattr(exam, "class_track", None):
                lvl = getattr(exam.class_track.level, "name_ar", "") if getattr(exam.class_track, "level", None) else ""
                trk = getattr(exam.class_track.track, "name_ar", "") if getattr(exam.class_track, "track", None) else ""
                ct_label = f" ({' - '.join(filter(None, [lvl, trk]))})" if (lvl or trk) else ""
            return Response({
                "success": False,
                "message": (
                    f"لا يمكن اعتماد الاختبار دون تسكين طلاب: لا يوجد طلاب نشطون مطابقون للصف/المسار{ct_label} "
                    f"والنطاق الجغرافي المحدد. يرجى التأكد من توفر وتفعيل بيانات الطلاب أولاً."
                ),
            }, status=status.HTTP_400_BAD_REQUEST)

        user = request.user if request.user and request.user.is_authenticated else None

        with transaction.atomic():
            if not exam.is_approved:
                exam.is_approved = True
                exam.approved_at = timezone.now()
                exam.approved_by = user
                exam.save(update_fields=['is_approved', 'approved_at', 'approved_by'])

            # Always freeze cryptographic SHA-256 answer keys & lock questions on approval
            frozen_count = 0
            for v in active_versions:
                if not v.content_hash:
                    v.content_hash = v.compute_content_hash()
                    v.save(update_fields=['content_hash'])
                v.freeze_key(user=user, force=True)
                frozen_count += 1

            Question.objects.filter(
                exam_appearances__examVersion__exam=exam,
                is_deleted=False
            ).update(is_locked=True)

            # Unified rule: seat & distribute students cyclically across all models for EVERY exam type
            registered_count = register_students_for_exam(exam, user=user)
            if registered_count == 0:
                raise ValueError("تعذر تسكين أي طالب على نماذج الاختبار؛ تم التراجع عن الاعتماد.")

        msg = (
            f"تم اعتماد الاختبار وتسكين ({registered_count}) طالب بالتناوب على ({frozen_count}) نموذجاً "
            f"وتجميد مفاتيح الإجابة بـ SHA-256 وقفل الأسئلة بنجاح."
        )
        user_name = (f"{getattr(user, 'first_name', '') or ''} {getattr(user, 'last_name', '') or ''}".strip() or getattr(user, 'username', str(user))) if user else None
        return Response({
            "success": True,
            "message": msg,
            "is_approved": True,
            "approved_at": exam.approved_at.isoformat() if exam.approved_at else None,
            "approved_by_name": user_name,
            "frozenModelsCount": frozen_count,
            "studentsCount": registered_count,
        })

    @action(detail=True, methods=['get'], url_path='load-for-edit')
    def load_for_edit(self, request, pk=None):
        """Proxy to ExamCreateMVS.load_for_edit to provide unified access."""
        from exams.apis.ExamCreateMVS import ExamCreateMVS
        view = ExamCreateMVS()
        view.request = request
        return view.load_for_edit(request, pk=pk)

    @action(detail=True, methods=['post'], url_path='unapprove')
    def unapprove(self, request, pk=None):
        """
        Revert exam approval back to draft state.
        Deletes student registrations and unfreezes answer keys.
        """
        try:
            exam = Exam.objects.get(pk=pk, is_deleted=False)
        except Exam.DoesNotExist:
            return Response({"success": False, "message": "الاختبار غير موجود"}, status=status.HTTP_404_NOT_FOUND)

        force = bool(request.data.get('force', False))

        # بوابة الأمان العكسية: منع إلغاء الاعتماد نهائياً فقط إذا تم تصحيح أوراق طلاب فعلياً
        from omr.models.OMRSheetResult import OMRSheetResult
        if OMRSheetResult.objects.filter(submission__exam=exam, is_deleted=False).exists():
            return Response({
                "success": False,
                "can_force": False,
                "message": "لا يمكن إلغاء اعتماد الاختبار بعد البدء في المسح والتصحيح الضوئي لأوراق الإجابة."
            }, status=status.HTTP_400_BAD_REQUEST)

        from exams.models.ExamDistribution import ExamDistribution
        has_active_dist = ExamDistribution.objects.filter(
            exam=exam, is_deleted=False
        ).exclude(status=ExamDistribution.Status.CANCELLED).exists()
        if has_active_dist and not force:
            return Response({
                "success": False,
                "can_force": True,
                "message": "توجد مهمة توزيع نشطة على هذا الاختبار. هل تقبل إلغاء الاعتماد وإلغاء التوزيع المرتبط به؟"
            }, status=status.HTTP_400_BAD_REQUEST)

        from omr.models.OMRPrintOrder import OMRPrintOrder
        has_active_print = OMRPrintOrder.objects.filter(
            exam=exam, is_deleted=False
        ).exclude(status=OMRPrintOrder.Status.CANCELLED).exists()

        from exams.models.ExamPrintEnvelope import ExamPrintEnvelope
        printed_envelopes_qs = ExamPrintEnvelope.objects.filter(
            exam=exam, is_deleted=False
        ).filter(
            Q(status__in=['printing', 'printed', 'verified_sealed', 'dispatched'])
            | Q(questions_printed=True)
            | Q(omr_printed=True)
            | Q(label_printed=True)
        )
        printed_envelopes_count = printed_envelopes_qs.count()

        if (printed_envelopes_count > 0 or has_active_print) and not force:
            return Response({
                "success": False,
                "can_force": True,
                "printedEnvelopesCount": printed_envelopes_count,
                "message": (
                    f"بدأت الطباعة بالفعل على هذا الاختبار ({printed_envelopes_count} مظروف مطبوع/قيد الطباعة). "
                    "إذا قبلت إلغاء الاعتماد سيتم إلغاء المظاريف والتسكين المرتبطين به وإعادته لمسودة. هل تؤكد القبول؟"
                ),
            }, status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            if force:
                ExamDistribution.objects.filter(exam=exam, is_deleted=False).exclude(
                    status=ExamDistribution.Status.CANCELLED
                ).update(status=ExamDistribution.Status.CANCELLED)
                OMRPrintOrder.objects.filter(exam=exam, is_deleted=False).exclude(
                    status=OMRPrintOrder.Status.CANCELLED
                ).update(status=OMRPrintOrder.Status.CANCELLED)

            exam.is_approved = False
            exam.approved_at = None
            exam.approved_by = None
            exam.save(update_fields=['is_approved', 'approved_at', 'approved_by'])

            # Soft-delete envelopes since registrations are cleared
            ExamPrintEnvelope.objects.filter(exam=exam, is_deleted=False).update(is_deleted=True)

            # Delete registrations
            StudentExamRegistration.objects.filter(examVersion__exam=exam).delete()

            # Unfreeze keys
            for v in exam.versions.filter(is_deleted=False):
                if hasattr(v, 'unfreeze_key'):
                    v.unfreeze_key()
                elif v.key_status == v.KeyStatus.FROZEN:
                    v.key_status = v.KeyStatus.DRAFT
                    v.answer_key_snapshot = None
                    v.answer_key_hash = None
                    v.key_frozen_at = None
                    v.key_frozen_by = None
                    v.save(update_fields=['key_status', 'answer_key_snapshot', 'answer_key_hash', 'key_frozen_at', 'key_frozen_by'])

        return Response({
            "success": True,
            "message": "تم إلغاء اعتماد الاختبار وإعادته لمسودة بنجاح.",
            "is_approved": False,
            "studentsCount": 0,
        })

    @action(detail=True, methods=['delete'], url_path='safe-delete')
    def safe_delete(self, request, pk=None):
        """
        حذف منطقي آمن للاختبار من الأرشيف مع بوابات حماية وزارية:
        1. يمنع حذف الاختبار المعتمد مباشرة (يجب إلغاء الاعتماد أولاً).
        2. يمنع حذف أي اختبار عليه أوراق مصحّحة (OMR) أو مظاريف مطبوعة/مختومة أو توزيع/طباعة نشطة.
        3. ينظف النماذج والمظاريف غير المطبوعة ويجعل is_deleted=True بشكل ذري.
        """
        try:
            exam = Exam.objects.get(pk=pk, is_deleted=False)
        except Exam.DoesNotExist:
            return Response({"success": False, "message": "الاختبار غير موجود أو تم حذفه مسبقاً."}, status=status.HTTP_404_NOT_FOUND)

        if exam.is_approved:
            return Response({
                "success": False,
                "requires_unapprove": True,
                "message": "لا يمكن حذف اختبار معتمد رسمياً مباشرةً؛ يرجى «إلغاء الاعتماد (إعادة لمسودة)» أولاً ثم حذفه."
            }, status=status.HTTP_400_BAD_REQUEST)

        from exams.models.ExamDistribution import ExamDistribution
        if ExamDistribution.objects.filter(exam=exam, is_deleted=False).exclude(status=ExamDistribution.Status.CANCELLED).exists():
            return Response({
                "success": False,
                "message": "لا يمكن حذف الاختبار لوجود مهمة توزيع نشطة عليه؛ يرجى إلغاء التوزيع أولاً."
            }, status=status.HTTP_400_BAD_REQUEST)

        from omr.models.OMRPrintOrder import OMRPrintOrder
        if OMRPrintOrder.objects.filter(exam=exam, is_deleted=False).exclude(status=OMRPrintOrder.Status.CANCELLED).exists():
            return Response({
                "success": False,
                "message": "لا يمكن حذف الاختبار لوجود أمر طباعة نشط عليه؛ يرجى إلغاء أمر الطباعة أولاً."
            }, status=status.HTTP_400_BAD_REQUEST)

        from omr.models.OMRSheetResult import OMRSheetResult
        if OMRSheetResult.objects.filter(submission__exam=exam, is_deleted=False).exists():
            return Response({
                "success": False,
                "message": "لا يمكن حذف الاختبار لوجود أوراق إجابة مصحّحة أو مسح ضوئي (OMR) مرتبط به."
            }, status=status.HTTP_400_BAD_REQUEST)

        from exams.models.ExamPrintEnvelope import ExamPrintEnvelope
        has_printed_envelopes = ExamPrintEnvelope.objects.filter(
            exam=exam, is_deleted=False
        ).filter(
            Q(status__in=['printing', 'printed', 'verified_sealed', 'dispatched'])
            | Q(questions_printed=True)
            | Q(omr_printed=True)
            | Q(label_printed=True)
        ).exists()
        if has_printed_envelopes:
            return Response({
                "success": False,
                "message": "لا يمكن حذف الاختبار لوجود مظاريف مطبوعة أو مختومة مسجلة عليه."
            }, status=status.HTTP_400_BAD_REQUEST)

        exam_title = exam.title
        with transaction.atomic():
            ExamPrintEnvelope.objects.filter(exam=exam, is_deleted=False).update(is_deleted=True)
            StudentExamRegistration.objects.filter(examVersion__exam=exam).delete()
            exam.versions.filter(is_deleted=False).update(is_deleted=True)
            exam.is_deleted = True
            exam.save(update_fields=['is_deleted'])

        return Response({
            "success": True,
            "message": f"تم حذف الاختبار «{exam_title}» وجميع نماذجه بنجاح.",
            "deletedExamId": int(pk),
        })

    @staticmethod
    def _serialize_registered_student(reg):
        profile = reg.student_profile
        center = getattr(reg, 'exam_center', None)
        committee = getattr(reg, 'committee', None)
        gov_name = (
            center.governorate.name_ar
            if center and getattr(center, 'governorate', None)
            else (
                profile.directorate.fk_governorate.name_ar
                if profile and profile.directorate and getattr(profile.directorate, 'fk_governorate', None)
                else '-'
            )
        )
        dir_name = (
            center.directorate.name_ar
            if center and getattr(center, 'directorate', None)
            else (profile.directorate.name_ar if profile and profile.directorate else '-')
        )
        return {
            "id": reg.id,
            "seatNumber": reg.seatNumber,
            "secretNumber": reg.secretNumber,
            "isPresent": reg.isPresent,
            "versionCode": reg.examVersion.versionCode if reg.examVersion else '-',
            "versionId": reg.examVersion_id,
            "studentName": profile.name_ar if profile else (str(reg.student) if reg.student else '-'),
            "academicNumber": profile.academic_number if profile else '-',
            "examCenterId": reg.exam_center_id,
            "examCenterName": center.name_ar if center else '-',
            "examCenterCode": center.code if center else '',
            "committeeName": committee.name if committee else '-',
            "schoolName": profile.organization.name_ar if profile and profile.organization else '-',
            "directorateName": dir_name,
            "governorateName": gov_name,
            "gender": profile.get_gender_display() if profile else '-',
        }

    @action(detail=True, methods=['get'], url_path='registered-students')
    def registered_students(self, request, pk=None):
        """
        Returns registered students for a specific exam with full backend pagination,
        search, version filtering, and hierarchical geographic/center breakdown.
        """
        try:
            exam = Exam.objects.get(pk=pk, is_deleted=False)
        except Exam.DoesNotExist:
            return Response({"success": False, "message": "الاختبار غير موجود"}, status=status.HTTP_404_NOT_FOUND)

        registrations = StudentExamRegistration.objects.filter(
            examVersion__exam=exam,
            is_deleted=False
        ).select_related(
            'student_profile',
            'student_profile__organization',
            'student_profile__directorate',
            'student_profile__directorate__fk_governorate',
            'student_profile__class_track',
            'exam_center',
            'exam_center__governorate',
            'exam_center__directorate',
            'committee',
            'examVersion'
        ).defer('is_printed', 'printed_at', 'print_batch')

        # 1. Filter by Version
        version = request.query_params.get('version') or request.query_params.get('versionCode')
        if version and version != 'all':
            registrations = registrations.filter(examVersion__versionCode=version)

        # 2. Search Filter
        search = request.query_params.get('search')
        if search and search.strip():
            s = search.strip()
            registrations = registrations.filter(
                Q(seatNumber__icontains=s) |
                Q(secretNumber__icontains=s) |
                Q(student_profile__name_ar__icontains=s) |
                Q(student_profile__name_en__icontains=s) |
                Q(student_profile__academic_number__icontains=s) |
                Q(exam_center__name_ar__icontains=s) |
                Q(exam_center__code__icontains=s) |
                Q(committee__name__icontains=s) |
                Q(student_profile__organization__name_ar__icontains=s) |
                Q(student_profile__directorate__name_ar__icontains=s) |
                Q(student_profile__directorate__fk_governorate__name_ar__icontains=s)
            )

        # 3. Sorting / Ordering (Default: Exam Center -> Committee -> School -> Seat Number)
        default_order = (
            'exam_center__code',
            'committee__name',
            'student_profile__organization__name_ar',
            'seatNumber',
        )
        sort_by = request.query_params.get('sort_by')
        if sort_by:
            if sort_by.endswith('__display'):
                sort_by = sort_by[:-9]
            sort_map = {
                'studentName': 'student_profile__name_ar',
                '-studentName': '-student_profile__name_ar',
                'academicNumber': 'student_profile__academic_number',
                '-academicNumber': '-student_profile__academic_number',
                'seatNumber': 'seatNumber',
                '-seatNumber': '-seatNumber',
                'secretNumber': 'secretNumber',
                '-secretNumber': '-secretNumber',
                'versionCode': 'examVersion__versionCode',
                '-versionCode': '-examVersion__versionCode',
                'examCenterName': 'exam_center__name_ar',
                '-examCenterName': '-exam_center__name_ar',
                'committeeName': 'committee__name',
                '-committeeName': '-committee__name',
                'schoolName': 'student_profile__organization__name_ar',
                '-schoolName': '-student_profile__organization__name_ar',
                'directorateName': 'student_profile__directorate__name_ar',
                '-directorateName': '-student_profile__directorate__name_ar',
                'governorateName': 'student_profile__directorate__fk_governorate__name_ar',
                '-governorateName': '-student_profile__directorate__fk_governorate__name_ar',
            }
            order_field = sort_map.get(sort_by, sort_by)
            try:
                registrations = registrations.order_by(order_field)
            except Exception:
                registrations = registrations.order_by(*default_order)
        else:
            registrations = registrations.order_by(*default_order)

        total_students_count = registrations.count()
        unique_centers_count = (
            registrations.filter(exam_center__isnull=False)
            .values('exam_center_id').distinct().count()
        )
        unique_committees_count = (
            registrations.filter(committee__isnull=False)
            .values('committee_id').distinct().count()
        )
        unique_schools_count = (
            registrations.filter(student_profile__organization__isnull=False)
            .values('student_profile__organization_id').distinct().count()
        )
        unique_directorates_count = (
            registrations.filter(student_profile__directorate__isnull=False)
            .values('student_profile__directorate_id').distinct().count()
        )
        unique_governorates_count = (
            registrations.filter(student_profile__directorate__fk_governorate__isnull=False)
            .values('student_profile__directorate__fk_governorate_id').distinct().count()
        )

        # Hierarchical breakdown: Governorate -> Directorate -> ExamCenter -> School
        breakdown_qs = (
            registrations.values(
                'student_profile__directorate__fk_governorate__name_ar',
                'student_profile__directorate__name_ar',
                'exam_center__code',
                'exam_center__name_ar',
                'student_profile__organization__name_ar',
            )
            .annotate(
                studentsCount=Count('id'),
                modelsCount=Count('examVersion_id', distinct=True),
            )
            .order_by(
                'student_profile__directorate__fk_governorate__name_ar',
                'student_profile__directorate__name_ar',
                'exam_center__code',
                'student_profile__organization__name_ar',
            )[:100]
        )
        geographic_breakdown = [
            {
                "governorateName": row['student_profile__directorate__fk_governorate__name_ar'] or 'غير محدد',
                "directorateName": row['student_profile__directorate__name_ar'] or 'غير محدد',
                "examCenterCode": row['exam_center__code'] or '',
                "examCenterName": row['exam_center__name_ar'] or '—',
                "schoolName": row['student_profile__organization__name_ar'] or 'غير محدد',
                "studentsCount": row['studentsCount'],
                "modelsCount": row['modelsCount'],
            }
            for row in breakdown_qs
        ]

        # Parse pagination parameters
        try:
            page_num = int(request.query_params.get('page', 1) or 1)
        except (ValueError, TypeError):
            page_num = 1
        try:
            page_size = int(request.query_params.get('page_size', request.query_params.get('perPage', 10)) or 10)
        except (ValueError, TypeError):
            page_size = 10

        page_size = max(1, min(page_size, 100))
        page_num = max(1, page_num)

        extra_meta = {
            'examId': exam.id,
            'examTitle': exam.title,
            'totalStudents': total_students_count,
            'uniqueCentersCount': unique_centers_count,
            'uniqueCommitteesCount': unique_committees_count,
            'uniqueSchoolsCount': unique_schools_count,
            'uniqueDirectoratesCount': unique_directorates_count,
            'uniqueGovernoratesCount': unique_governorates_count,
            'geographicBreakdown': geographic_breakdown,
        }

        # 4. Backend Pagination
        page = self.paginate_queryset(registrations)
        if page is not None:
            students_data = [self._serialize_registered_student(reg) for reg in page]
            resp = self.get_paginated_response(students_data)
            if isinstance(resp.data, dict):
                resp.data.update(extra_meta)
                resp.data['students'] = students_data
                if 'pagination' not in resp.data:
                    num_pages = (total_students_count // page_size) + (1 if total_students_count % page_size else 0)
                    resp.data['pagination'] = {
                        'count': total_students_count,
                        'num_pages': max(1, num_pages),
                        'current_page': page_num,
                        'page_size': page_size,
                        'per_page': page_size,
                        'total': total_students_count,
                    }
            return resp

        # Fallback slicing: Ensure we NEVER return unpaginated datasets
        start = (page_num - 1) * page_size
        end = start + page_size
        students_data = [self._serialize_registered_student(reg) for reg in registrations[start:end]]

        num_pages = (total_students_count // page_size) + (1 if total_students_count % page_size else 0)
        return Response({
            "success": True,
            "results": students_data,
            "students": students_data,
            "count": total_students_count,
            "pagination": {
                "count": total_students_count,
                "num_pages": max(1, num_pages),
                "current_page": page_num,
                "page_size": page_size,
                "per_page": page_size,
                "total": total_students_count,
            },
            **extra_meta,
        })

