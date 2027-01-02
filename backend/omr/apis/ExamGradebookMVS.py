"""
ExamGradebookMVS.py — شاشة كشف الدرجات والرصد والترحيل لنظام الكنترول
======================================================================
Endpoint: /api/omr/gradebook/
يعرض فقط المراكز المعتمدة بالكامل بعد المراجعة والتدقيق، ويوفر الترحيل الرسمي
وإلغاء الترحيل الموثق (GradeDispatchBatch) والتصدير السري/الكامل والتحليل الإحصائي.
"""

from OpenSoftCoreV41.common.models.Branch import Organization as CoreOrg
from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS
from django.db.models import Count, Q
from rest_framework import permissions, status
from rest_framework.decorators import action
from rest_framework.response import Response

from exams.models.Exam import Exam
from exams.models.ExamPrintEnvelope import ExamPrintEnvelope
from exams.models.StudentExamRegistration import StudentExamRegistration
from exams.serializers.Exam import ExamSerializer
from omr.services.exam_linking_filters import apply_exam_linking_filters, resolve_subject_filter
from omr.services.gradebook_dispatch_service import dispatch_approved_grades, rollback_dispatch_batch
from omr.services.gradebook_export_service import build_psychometrics_payload
from omr.services.gradebook_helpers import (
    calculate_grade_letter,
    is_submission_dispatched,
    parse_int_list,
    resolve_exam_max_score,
)
from omr.services.gradebook_queries import (
    build_dispatch_receipts_list,
    build_exam_gradebook_centers,
    build_gradebook_roster_payload,
)
from omr.services.review_approval_service import gradebook_submission_q
from omr.utils.center_helpers import (
    build_registration_center_q,
    parse_center_filters,
)
from submissions.models.Submission import Submission

_calculate_grade_letter = calculate_grade_letter


class ExamGradebookMVS(AllMVS):
    """سجل درجات الاختبارات والترحيل الرسمي لنظام الكنترول المركزي."""
    from omr.permissions import IsControlOfficer
    permission_classes = [permissions.IsAuthenticated, IsControlOfficer]
    queryset = Exam.objects.all()
    serializer_class = ExamSerializer

    @staticmethod
    def _resolve_subject_filter(subj_val, institution_type=None):
        univ_ids, school_ids, exact_names, text_names = resolve_subject_filter(subj_val, institution_type)
        return list(set(univ_ids + school_ids)), list(set(exact_names + text_names))

    @action(detail=False, methods=['get'], url_path='scope-options')
    def scope_options(self, request):
        """خيارات تصفية متدرّجة (المحافظة ← المديرية ← المركز ← الاختبار) للمراكز المعتمدة فقط."""
        from omr.services.archive_grading_queries import list_grading_scope_options

        return Response(
            list_grading_scope_options(
                governorate_id=request.query_params.get('governorate_id'),
                directorate_id=request.query_params.get('directorate_id'),
                center_id=request.query_params.get('center_id'),
                allowed_statuses=(ExamPrintEnvelope.Status.REVIEW_APPROVED,),
            )
        )

    def list(self, request):
        """قائمة الاختبارات مع مؤشرات حقيقية للمراكز المعتمدة والترحيل ونسبة النجاح (بلا N+1)."""
        qs = Exam.objects.filter(is_deleted=False).select_related(
            'subject', 'school_subject', 'year', 'governorate', 'directorate', 'examSchedule'
        ).order_by('-created_at')
        qs, _, _ = apply_exam_linking_filters(qs, request)
        approved_only = str(request.query_params.get('approved_only') or '').lower() in ('1', 'true', 'yes')
        if approved_only:
            approved_exam_ids = list(
                ExamPrintEnvelope.objects.filter(
                    is_deleted=False,
                    status=ExamPrintEnvelope.Status.REVIEW_APPROVED,
                    center_review_approved_at__isnull=False,
                ).values_list('exam_id', flat=True).distinct()
            )
            qs = qs.filter(id__in=approved_exam_ids)
        exams = list(qs[:100])
        exam_ids = [e.id for e in exams]

        reg_counts = dict(
            StudentExamRegistration.objects.filter(examVersion__exam_id__in=exam_ids, is_deleted=False)
            .values('examVersion__exam_id').annotate(cnt=Count('id')).values_list('examVersion__exam_id', 'cnt')
        )
        printed_counts = dict(
            StudentExamRegistration.objects.filter(examVersion__exam_id__in=exam_ids, is_deleted=False, is_printed=True)
            .values('examVersion__exam_id').annotate(cnt=Count('id')).values_list('examVersion__exam_id', 'cnt')
        )
        schools_counts = dict(
            StudentExamRegistration.objects.filter(examVersion__exam_id__in=exam_ids, is_deleted=False, exam_center_id__isnull=False)
            .values('examVersion__exam_id').annotate(cnt=Count('exam_center_id', distinct=True)).values_list('examVersion__exam_id', 'cnt')
        )
        env_totals = dict(
            ExamPrintEnvelope.objects.filter(exam_id__in=exam_ids, is_deleted=False)
            .values('exam_id').annotate(cnt=Count('id')).values_list('exam_id', 'cnt')
        )
        approved_env_counts = dict(
            ExamPrintEnvelope.objects.filter(
                exam_id__in=exam_ids, is_deleted=False,
                status=ExamPrintEnvelope.Status.REVIEW_APPROVED,
                center_review_approved_at__isnull=False,
            ).values('exam_id').annotate(cnt=Count('id')).values_list('exam_id', 'cnt')
        )
        approved_center_counts = dict(
            ExamPrintEnvelope.objects.filter(
                exam_id__in=exam_ids, is_deleted=False,
                status=ExamPrintEnvelope.Status.REVIEW_APPROVED,
                center_review_approved_at__isnull=False,
                exam_center_id__isnull=False,
            ).values('exam_id').annotate(cnt=Count('exam_center_id', distinct=True)).values_list('exam_id', 'cnt')
        )
        approved_reg_counts = dict(
            StudentExamRegistration.objects.filter(
                examVersion__exam_id__in=exam_ids, is_deleted=False,
                envelope__status=ExamPrintEnvelope.Status.REVIEW_APPROVED,
                envelope__center_review_approved_at__isnull=False,
            ).values('examVersion__exam_id').annotate(cnt=Count('id')).values_list('examVersion__exam_id', 'cnt')
        )

        sub_by_exam: dict[int, list[Submission]] = {}
        for s in (
            Submission.objects.filter(exam_id__in=exam_ids, is_deleted=False)
            .filter(gradebook_submission_q())
            .only('id', 'exam_id', 'status', 'total_score', 'layout_result')
        ):
            sub_by_exam.setdefault(s.exam_id, []).append(s)

        gov_to_office_map = {
            o.fk_governorate_id: o.id
            for o in CoreOrg.objects.filter(company_level=30, fk_governorate__isnull=False, is_deleted=False)
        }

        exams_list = []
        for exam in exams:
            total_reg = int(reg_counts.get(exam.id, 0))
            approved_reg = int(approved_reg_counts.get(exam.id, 0))
            subs = sub_by_exam.get(exam.id, [])
            completed_subs = len(subs)
            dispatched_cnt = sum(1 for s in subs if is_submission_dispatched(s))
            exam_max = resolve_exam_max_score(exam, subs)
            scores = [float(s.total_score or 0.0) for s in subs]
            avg_val = round(sum(scores) / len(scores), 2) if scores else 0.0
            passed_cnt = sum(1 for v in scores if v >= exam_max * 0.5)
            pass_rate = round((passed_cnt / len(scores)) * 100.0, 1) if scores else 0.0
            prn_cnt = int(printed_counts.get(exam.id, 0))
            app_centers = int(approved_center_counts.get(exam.id, 0))
            app_envs = int(approved_env_counts.get(exam.id, 0))
            tot_envs = int(env_totals.get(exam.id, 0))

            if completed_subs == 0:
                disp_status = 'none'
            elif dispatched_cnt >= completed_subs:
                disp_status = 'dispatched'
            elif dispatched_cnt > 0:
                disp_status = 'partial'
            else:
                disp_status = 'none'

            exams_list.append({
                'id': exam.id,
                'title': exam.title,
                'uniqueCode': exam.uniqueCode,
                'exam_date': exam.examSchedule.date.strftime('%Y-%m-%d') if (exam.examSchedule and exam.examSchedule.date) else '',
                'institution_type': exam.institution_type,
                'institution_type_display': 'مدرسي' if exam.institution_type == 'school' else ('جامعي' if exam.institution_type == 'university' else 'معاهد'),
                'subject_name': getattr(exam.subject, 'name_ar', str(exam.subject)) if exam.subject else 'غير محدد',
                'year_name': exam.year.gregorian_year if (exam.year and hasattr(exam.year, 'gregorian_year')) else (str(exam.year) if exam.year else 'العام الحالي'),
                'office_id': gov_to_office_map.get(exam.governorate_id) or exam.governorate_id,
                'governorate_id': exam.governorate_id,
                'governorate_name': getattr(exam.governorate, 'name_ar', str(exam.governorate)) if exam.governorate else '',
                'directorate_id': exam.directorate_id,
                'directorate_name': getattr(exam.directorate, 'name_ar', str(exam.directorate)) if exam.directorate else '',
                'schools_count': int(schools_counts.get(exam.id, 0)),
                'approved_centers_count': app_centers,
                'approved_envelopes_count': app_envs,
                'envelopes_total': tot_envs,
                'max_score': exam_max,
                'total_registered': total_reg,
                'total_students': total_reg,
                'approved_registered': approved_reg,
                'total_submissions': completed_subs,
                'completed_count': completed_subs,
                'needs_review_count': 0,
                'absent_count': max(0, approved_reg - completed_subs) if app_envs > 0 else 0,
                'completion_rate': round((completed_subs / max(1, approved_reg)) * 100, 1) if approved_reg > 0 else 0.0,
                'printed_count': prn_cnt,
                'printed_rate': round((prn_cnt / max(1, total_reg)) * 100, 1) if total_reg > 0 else 0.0,
                'print_status': 'printed' if (prn_cnt > 0 and prn_cnt == total_reg) else ('partial' if prn_cnt > 0 else 'none'),
                'dispatched_count': dispatched_cnt,
                'dispatch_status': disp_status,
                'average_score': avg_val,
                'highest_score': round(max(scores), 2) if scores else 0.0,
                'lowest_score': round(min(scores), 2) if scores else 0.0,
                'pass_rate': pass_rate,
                'created_at': exam.created_at.strftime('%Y-%m-%d %H:%M') if exam.created_at else '',
            })

        return Response({'success': True, 'count': len(exams_list), 'results': exams_list})

    @action(detail=False, methods=['get'], url_path='by-office')
    def by_office(self, request):
        """تجميع إحصائيات الرصد والكنترول حسب مكاتب المحافظات (SQL GROUP BY — آمن مع 250k+ طالب)."""
        from omr.services.hierarchy_aggregation_service import aggregate_by_office

        search = request.query_params.get('search', '').strip()
        office_id = request.query_params.get('office_id') or request.query_params.get('office')
        off_ids = [int(x) for x in str(office_id).split(',') if x.strip().isdigit()] if (office_id and office_id != 'all') else []
        subj_filter = request.query_params.get('subject') or request.query_params.get('subject_id')
        results = aggregate_by_office(
            CoreOrg=CoreOrg,
            search=search,
            off_ids=off_ids,
            subj_filter=subj_filter,
            resolve_subject_fn=self._resolve_subject_filter,
            include_verification=False,
        )
        return Response({"success": True, "count": len(results), "results": results})

    @action(detail=False, methods=['get'], url_path='by-directorate')
    def by_directorate(self, request):
        """تجميع إحصائيات الرصد والكنترول حسب المديريات (SQL GROUP BY — آمن مع 250k+ طالب)."""
        from omr.services.hierarchy_aggregation_service import aggregate_by_directorate

        search = request.query_params.get('search', '').strip()
        office_id = request.query_params.get('office_id') or request.query_params.get('office') or request.query_params.get('governorate') or request.query_params.get('governorate_id')
        directorate_id = request.query_params.get('directorate_id') or request.query_params.get('directorate')
        off_ids = [int(x) for x in str(office_id).split(',') if x.strip().isdigit()] if (office_id and office_id != 'all') else []
        dir_ids = [int(x) for x in str(directorate_id).split(',') if x.strip().isdigit()] if (directorate_id and directorate_id != 'all') else []
        subj_filter = request.query_params.get('subject') or request.query_params.get('subject_id')
        results = aggregate_by_directorate(
            CoreOrg=CoreOrg,
            search=search,
            off_ids=off_ids,
            dir_ids=dir_ids,
            subj_filter=subj_filter,
            resolve_subject_fn=self._resolve_subject_filter,
            include_verification=False,
        )
        return Response({"success": True, "count": len(results), "results": results})

    @action(detail=False, methods=['get'], url_path='by-school')
    def by_school(self, request):
        """تجميع إحصائيات الرصد والكنترول حسب المراكز الامتحانية الفعلية (ExamCenter)."""
        from omr.services.center_aggregation_service import (
            aggregate_gradebook_by_center,
            filter_regs_by_hierarchy,
        )
        base_qs = StudentExamRegistration.objects.filter(
            is_deleted=False,
            examVersion__exam__is_deleted=False,
        )
        regs_qs, _ = filter_regs_by_hierarchy(
            base_qs,
            request,
            CoreOrg,
            apply_institution_filter=True,
            apply_subject_fn=self._resolve_subject_filter,
        )
        results = aggregate_gradebook_by_center(regs_qs, CoreOrg)
        return Response({"success": True, "count": len(results), "results": results})

    @action(detail=False, methods=['get'], url_path='subjects')
    def available_subjects(self, request):
        """
        قائمة المواد الدراسية المعتمدة بالاختبارات المصدرة لفلترة شاشات الطباعة والرصد،
        مع دعم التصفية الدقيقة حسب نوع المؤسسة (مدرسي / جامعي / معاهد) والمحافظات والمديريات.
        """
        from exams.models.Exam import Exam
        institution_type = request.query_params.get('institution_type')
        office_id = request.query_params.get('office_id')
        directorate_id = request.query_params.get('directorate_id')
        school_id = request.query_params.get('school_id')

        exams_qs = Exam.objects.filter(is_deleted=False, subject__isnull=False)

        if institution_type and institution_type != 'all':
            exams_qs = exams_qs.filter(institution_type=institution_type)

        from OpenSoftCoreV41.common.models.Branch import Organization as CoreOrg
        from exams.models.StudentExamRegistration import StudentExamRegistration

        center_ids, center_tokens = parse_center_filters(request)
        if center_ids or center_tokens:
            center_exam_ids = StudentExamRegistration.objects.filter(
                is_deleted=False
            ).filter(
                build_registration_center_q(center_ids, center_tokens)
            ).values_list('examVersion__exam_id', flat=True)
            exams_qs = exams_qs.filter(id__in=center_exam_ids)

        if directorate_id and directorate_id != 'all':
            dir_ids = [int(x) for x in str(directorate_id).split(',') if x.strip().isdigit()]
            if dir_ids:
                core_dirs = CoreOrg.objects.filter(id__in=dir_ids, company_level=40)
                child_schools = CoreOrg.objects.filter(company_level=50, fk_parent_organization__in=core_dirs.values_list('id', flat=True), is_deleted=False)
                school_names = list(child_schools.values_list('name_ar', flat=True))
                reg_exam_ids = StudentExamRegistration.objects.filter(
                    is_deleted=False,
                    student_profile__organization__name_ar__in=school_names
                ).values_list('examVersion__exam_id', flat=True)
                exams_qs = exams_qs.filter(Q(directorate_id__in=dir_ids) | Q(id__in=reg_exam_ids))
        elif office_id and office_id != 'all':
            off_ids = [int(x) for x in str(office_id).split(',') if x.strip().isdigit()]
            if off_ids:
                core_offices = CoreOrg.objects.filter(id__in=off_ids, company_level=30)
                child_dirs = CoreOrg.objects.filter(company_level=40, fk_parent_organization__in=core_offices.values_list('id', flat=True), is_deleted=False)
                child_schools = CoreOrg.objects.filter(company_level=50, fk_parent_organization__in=child_dirs.values_list('id', flat=True), is_deleted=False)
                school_names = list(child_schools.values_list('name_ar', flat=True))
                reg_exam_ids = StudentExamRegistration.objects.filter(
                    is_deleted=False,
                    student_profile__organization__name_ar__in=school_names
                ).values_list('examVersion__exam_id', flat=True)
                exams_qs = exams_qs.filter(Q(governorate_id__in=off_ids) | Q(id__in=reg_exam_ids))

        if school_id and school_id != 'all':
            sch_ids = [int(x) for x in str(school_id).split(',') if x.strip().isdigit()]
            if sch_ids:
                reg_exam_ids = StudentExamRegistration.objects.filter(
                    is_deleted=False,
                    student_profile__organization_id__in=sch_ids
                ).values_list('examVersion__exam_id', flat=True)
                exams_qs = exams_qs.filter(id__in=reg_exam_ids)

        subjects_qs = exams_qs.values(
            'subject_id', 'subject__name_ar', 'subject__name_en'
        ).distinct()

        results = []
        seen_ids = set()
        for s in subjects_qs:
            sid = s['subject_id']
            name_ar = s['subject__name_ar'] or ''
            name_en = s['subject__name_en'] or ''
            if not name_ar and not name_en:
                continue
            if sid not in seen_ids:
                results.append({
                    "id": sid,
                    "name": name_ar or name_en,
                    "name_ar": name_ar,
                    "name_en": name_en
                })
                seen_ids.add(sid)

            # Cross-reference with SchoolSubject and UniversitySubject by name so frontend filter IDs resolve cleanly
            if name_ar:
                try:
                    from academic.models.schools.SchoolSubject import SchoolSubject
                    for ss in SchoolSubject.objects.filter(name_ar=name_ar, is_deleted=False):
                        if ss.id not in seen_ids:
                            results.append({
                                "id": ss.id,
                                "name": ss.name_ar,
                                "name_ar": ss.name_ar,
                                "name_en": getattr(ss, 'name_en', '')
                            })
                            seen_ids.add(ss.id)
                except Exception as exc:
                    import logging
                    logging.getLogger('omr.gradebook').warning('SchoolSubject lookup failed for %s: %s', name_ar, exc)
                try:
                    from academic.models.universities.UniversitySubject import UniversitySubject
                    for us in UniversitySubject.objects.filter(name_ar=name_ar, is_deleted=False):
                        if us.id not in seen_ids:
                            results.append({
                                "id": us.id,
                                "name": us.name_ar,
                                "name_ar": us.name_ar,
                                "name_en": getattr(us, 'name_en', '')
                            })
                            seen_ids.add(us.id)
                except Exception as exc:
                    import logging
                    logging.getLogger('omr.gradebook').warning('UniversitySubject lookup failed for %s: %s', name_ar, exc)

        return Response({"success": True, "results": results})


    def retrieve(self, request, pk=None):
        """كشف درجات الطلاب للمراكز المعتمدة فقط (Server-side Pagination + غياب حقيقي)."""
        exam = Exam.objects.select_related('subject', 'year', 'governorate', 'directorate').filter(pk=pk, is_deleted=False).first()
        if not exam:
            return Response({'success': False, 'message': 'الاختبار غير موجود'}, status=status.HTTP_404_NOT_FOUND)
        return Response(build_gradebook_roster_payload(exam, request.query_params))

    @action(detail=True, methods=['get'], url_path='centers')
    def centers(self, request, pk=None):
        """قائمة مراكز الاختبار مع جاهزية الاعتماد للرصد وحالة الترحيل."""
        exam = Exam.objects.select_related('governorate', 'directorate').filter(pk=pk, is_deleted=False).first()
        if not exam:
            return Response({'success': False, 'message': 'الاختبار غير موجود'}, status=status.HTTP_404_NOT_FOUND)
        center_ids = parse_int_list(request.query_params.get('center_id') or request.query_params.get('center_ids'))
        return Response(build_exam_gradebook_centers(exam, center_ids=center_ids))

    @action(detail=True, methods=['get'], url_path='receipts')
    def receipts(self, request, pk=None):
        """سجل دفعات وإيصالات الترحيل الرسمية للكنترول (GradeDispatchBatch)."""
        exam = Exam.objects.filter(pk=pk, is_deleted=False).first()
        if not exam:
            return Response({'success': False, 'message': 'الاختبار غير موجود'}, status=status.HTTP_404_NOT_FOUND)
        return Response(build_dispatch_receipts_list(exam))

    @action(detail=True, methods=['post'], url_path='dispatch-to-control')
    def dispatch_to_control(self, request, pk=None):
        """ترحيل الدرجات المعتمدة رسمياً للكنترول مع إيصال متسلسل وبصمة SHA-256."""
        exam = Exam.objects.filter(pk=pk, is_deleted=False).first()
        if not exam:
            return Response({'success': False, 'message': 'الاختبار غير موجود'}, status=status.HTTP_404_NOT_FOUND)
        code, payload = dispatch_approved_grades(exam, request.data or {}, user=request.user)
        return Response(payload, status=code)

    @action(detail=True, methods=['post'], url_path='rollback-dispatch')
    def rollback_dispatch(self, request, pk=None):
        """إلغاء ترحيل إيصال أو مركز محدد مع سبب إلزامي وتوثيق كامل."""
        exam = Exam.objects.filter(pk=pk, is_deleted=False).first()
        if not exam:
            return Response({'success': False, 'message': 'الاختبار غير موجود'}, status=status.HTTP_404_NOT_FOUND)
        code, payload = rollback_dispatch_batch(exam, request.data or {}, user=request.user)
        return Response(payload, status=code)

    @action(detail=True, methods=['get'], url_path='export-control-sheet')
    def export_control_sheet(self, request, pk=None):
        """تم إيقاف تصدير كشوف الدرجات من شاشة التصحيح — التصدير محصور بنظام الرصد الرسمي والكنترول."""
        return Response(
            {
                'success': False,
                'code': 'EXPORT_LOCKED_TO_RESULTS_SYSTEM',
                'message': 'تم إيقاف تصدير وطباعة كشوف الدرجات من شاشة التصحيح لحماية السرية؛ يتم استلامها وتصديرها حصراً من نظام رصد الدرجات الرسمي والكنترول.',
            },
            status=status.HTTP_403_FORBIDDEN,
        )

    @action(detail=True, methods=['get'], url_path='psychometrics')
    def psychometrics(self, request, pk=None):
        """التحليل الإحصائي والسيكومتري للمراكز المعتمدة فقط."""
        exam = Exam.objects.filter(pk=pk, is_deleted=False).first()
        if not exam:
            return Response({'success': False, 'message': 'الاختبار غير موجود'}, status=status.HTTP_404_NOT_FOUND)
        return Response(build_psychometrics_payload(exam, request.query_params))
