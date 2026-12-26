from decimal import Decimal
from django.db.models import Avg, Count, Q
from django.http import HttpResponse
from rest_framework import status
from rest_framework.decorators import action
from rest_framework.response import Response
from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS

from academic.choices.school_choices import StudentSubjectStatusChoice
from academic.models.schools.SchoolMarksDistributionPlan import SchoolMarksDistributionPlan
from exams.models.Exam import Exam
from exams.models.StudentExamRegistration import StudentExamRegistration
from submissions.models.StudentExamGrade import StudentExamGrade
from submissions.models.Submission import Submission
from submissions.serializers.StudentExamGrade import (
    GradeDispatchBatchSerializer,
    StudentExamGradeSerializer,
    StudentGradeAdjustmentLogSerializer,
)
from submissions.services.grade_adjustment_service import (
    adjust_student_grade,
    build_grade_inspection_payload,
    build_posting_preview_page,
    export_grades_to_csv_bytes,
)
from submissions.services.grade_posting_service import (
    GradeLedgerError,
    approve_and_lock_exam_grades,
    check_exam_posting_readiness,
    dispatch_exam_grades_to_control,
    get_exam_final_distribution_plans,
    post_exam_grades,
    resolve_exam_class_subject,
)
from utils.report_filters import apply_safe_sort, parse_int_param

_GRADE_SORT_MAP = {
    'seat_number': 'seat_number', 'student_name': 'student__name_ar',
    'exam_title': 'exam__title', 'final_grade': 'final_grade',
    'secret_number': 'secret_number', 'is_pass': 'is_pass', 'created_at': 'created_at',
}


def _error_response(exc: GradeLedgerError, http_status=status.HTTP_400_BAD_REQUEST):
    return Response(
        {'detail': exc.message, 'message': exc.message, 'code': exc.code, 'details': exc.details},
        status=http_status,
    )


class StudentExamGradeMVS(AllMVS):
    """Official ministerial student final-exam grades ledger & lifecycle workflow endpoints."""

    queryset = (
        StudentExamGrade.objects.select_related(
            'exam', 'academic_year', 'student', 'registration', 'submission',
            'class_subject__class_track', 'distribution_plan__fk_type_of_grade',
            'distribution_plan__fk_marks_system', 'exam_center', 'dispatch_batch',
            'posted_by', 'approved_by',
        )
        .filter(is_deleted=False)
        .annotate(_adjustments_count=Count('adjustments', filter=Q(adjustments__is_deleted=False)))
        .order_by('-id')
    )
    serializer_class = StudentExamGradeSerializer
    enable_actions = ['all', 'select', 'list', 'second_list', 'retrieve', 'filter', 'filter_paginate']
    filterset_fields = {
        'exam': ['exact'],
        'academic_year': ['exact'],
        'class_subject': ['exact'],
        'exam_center': ['exact'],
        'lifecycle_status': ['exact'],
        'subject_status': ['exact'],
        'is_pass': ['exact'],
        'is_locked': ['exact'],
        'dispatch_batch': ['exact'],
    }

    def _apply_filters(self, qs):
        params = self.request.query_params
        for raw, field in ((params.get('exam') or params.get('exam_id'), 'exam_id'), (params.get('academic_year') or params.get('year_id'), 'academic_year_id'), (params.get('exam_center') or params.get('exam_center_id'), 'exam_center_id')):
            val, ok = parse_int_param(raw)
            if not ok:
                return qs.none()
            if val is not None:
                qs = qs.filter(**{field: val})
        lc, st, is_pass = params.get('lifecycle_status'), params.get('subject_status'), params.get('is_pass')
        if lc and lc not in ('all', 'null'):
            qs = qs.filter(lifecycle_status=lc)
        if st and st not in ('all', 'null'):
            qs = qs.filter(subject_status=st)
        if is_pass in ('true', 'false', '1', '0'):
            qs = qs.filter(is_pass=is_pass in ('true', '1'))
        search = (params.get('search') or params.get('txt_search') or '').strip()
        if search:
            qs = qs.filter(Q(seat_number__icontains=search) | Q(secret_number__icontains=search) | Q(student__name_ar__icontains=search) | Q(student__academic_number__icontains=search) | Q(exam__title__icontains=search) | Q(dispatch_batch__receipt_code__icontains=search))
        return qs

    def get_queryset(self):
        return self._apply_filters(super().get_queryset())

    def list(self, request, *args, **kwargs):
        # Bypass Core AllMVS.get_queryset() so DTO sort_by (student_name/exam_title) works cleanly
        qs = apply_safe_sort(self._apply_filters(self.queryset.all()), request, _GRADE_SORT_MAP, tie_breaker='-id')
        page = self.paginate_queryset(qs)
        if page is not None:
            return self.get_paginated_response(self.get_serializer(page, many=True).data)
        return Response(self.get_serializer(qs, many=True).data)

    @action(detail=False, methods=['get'], url_path='eligible-exams')
    def eligible_exams(self, request):
        """List ministerial school exams with optional pagination & search for AutoList."""
        qs = (
            Exam.objects.select_related('year', 'class_track', 'school_subject', 'class_subject__marks_system')
            .filter(institution_type='school', is_deleted=False)
            .order_by('-id')
        )
        search = (request.query_params.get('search') or request.query_params.get('txt_search') or '').strip()
        if search:
            qs = qs.filter(
                Q(title__icontains=search)
                | Q(uniqueCode__icontains=search)
                | Q(school_subject__name_ar__icontains=search)
            )

        paginate_flag = str(request.query_params.get('paginate', '')).lower() in ('true', '1') or bool(request.query_params.get('page'))
        paged_exams = self.paginate_queryset(qs) if paginate_flag else None
        exams = list(paged_exams) if paged_exams is not None else list(qs[:120])
        exam_ids = [e.id for e in exams]
        reg_counts = dict(
            StudentExamRegistration.objects.filter(examVersion__exam_id__in=exam_ids, is_deleted=False)
            .values_list('examVersion__exam_id')
            .annotate(c=Count('id'))
        )
        sub_done = dict(
            Submission.objects.filter(
                exam_id__in=exam_ids,
                is_deleted=False,
                status__in=[Submission.Status.COMPLETED, Submission.Status.REVIEWED],
            )
            .values_list('exam_id')
            .annotate(c=Count('id'))
        )
        grade_stats = {
            row['exam_id']: row
            for row in StudentExamGrade.objects.filter(exam_id__in=exam_ids, is_deleted=False)
            .values('exam_id')
            .annotate(
                posted=Count('id'),
                approved=Count('id', filter=Q(lifecycle_status=StudentExamGrade.LifecycleStatus.APPROVED)),
                dispatched=Count('id', filter=Q(lifecycle_status=StudentExamGrade.LifecycleStatus.DISPATCHED)),
                reopened=Count('id', filter=Q(lifecycle_status=StudentExamGrade.LifecycleStatus.REOPENED)),
            )
        }

        items = []
        for exam in exams:
            cs = resolve_exam_class_subject(exam)
            plans = get_exam_final_distribution_plans(exam)
            exam_max = Decimal(str(exam.total_marks or 0)).quantize(Decimal('0.01'))
            gs = grade_stats.get(exam.id, {})
            subj_name = exam.resolved_subject_name or '—'
            reg_cnt = reg_counts.get(exam.id, 0)
            items.append({
                'id': exam.id,
                'title': exam.title,
                'uniqueCode': exam.uniqueCode,
                'subject_name': subj_name,
                'display_label': f"{exam.title} — {subj_name} ({float(exam_max):g} درجة | مسكّنون: {reg_cnt})",
                'name': f"{exam.title} — {subj_name} ({float(exam_max):g} درجة | مسكّنون: {reg_cnt})",
                'class_track_name': str(exam.class_track) if exam.class_track_id else '—',
                'year_id': exam.year_id,
                'year_name': str(exam.year) if exam.year_id else '—',
                'total_marks': float(exam_max),
                'marks_system_id': cs.marks_system_id if cs else None,
                'marks_system_name': cs.marks_system.name if (cs and cs.marks_system_id) else None,
                'registered_count': reg_cnt,
                'completed_submissions': sub_done.get(exam.id, 0),
                'posted_count': gs.get('posted', 0),
                'approved_count': gs.get('approved', 0),
                'dispatched_count': gs.get('dispatched', 0),
                'reopened_count': gs.get('reopened', 0),
                'eligible_plans': [
                    {
                        'id': p.id,
                        'name_ar': p.fk_type_of_grade.name_ar,
                        'marks_system_id': p.fk_marks_system_id,
                        'marks_system_name': p.fk_marks_system.name,
                        'grade': float(p.grade),
                        'fail_grade': float(p.fail_grade),
                        'exact_match': Decimal(str(p.grade)).quantize(Decimal('0.01')) == exam_max,
                        'label': f"{p.fk_type_of_grade.name_ar} — {p.fk_marks_system.name} (عظمى {p.grade} / صغرى {p.fail_grade})",
                    }
                    for p in plans
                ],
            })
        if paged_exams is not None:
            return self.get_paginated_response(items)
        return Response({'results': items, 'count': len(items)})

    @action(detail=False, methods=['get'], url_path='distribution-plans')
    def distribution_plans(self, request):
        """Return eligible FINAL_EXAM distribution plans for a given exam_id (used by AutoList)."""
        exam_id = request.query_params.get('exam_id') or request.query_params.get('exam')
        exam = Exam.objects.filter(id=exam_id, is_deleted=False).first() if exam_id else None
        if not exam:
            return Response({'results': [], 'count': 0})
        exam_max = Decimal(str(exam.total_marks or 0)).quantize(Decimal('0.01'))
        plans = get_exam_final_distribution_plans(exam)
        items = [
            {
                'id': p.id,
                'name': f"{p.fk_type_of_grade.name_ar} — {p.fk_marks_system.name} (عظمى {p.grade} / صغرى {p.fail_grade})",
                'label': f"{p.fk_type_of_grade.name_ar} — {p.fk_marks_system.name} (عظمى {p.grade} / صغرى {p.fail_grade})",
                'grade': float(p.grade),
                'fail_grade': float(p.fail_grade),
                'exact_match': Decimal(str(p.grade)).quantize(Decimal('0.01')) == exam_max,
            }
            for p in plans
        ]
        return Response({'results': items, 'count': len(items)})

    @action(detail=False, methods=['get'], url_path='readiness')
    def readiness(self, request):
        exam_id = request.query_params.get('exam_id')
        plan_id = request.query_params.get('distribution_plan_id')
        exam = Exam.objects.filter(id=exam_id, is_deleted=False).first() if exam_id else None
        if not exam:
            return Response({'detail': 'يرجى اختيار اختبار مدرسي صالح.'}, status=status.HTTP_400_BAD_REQUEST)
        plan = (
            SchoolMarksDistributionPlan.objects.select_related('fk_type_of_grade', 'fk_marks_system')
            .filter(id=plan_id, is_deleted=False)
            .first()
            if plan_id
            else None
        )
        try:
            return Response(check_exam_posting_readiness(exam, plan))
        except GradeLedgerError as exc:
            return _error_response(exc)

    @action(detail=False, methods=['get'], url_path='posting-preview')
    def posting_preview(self, request):
        """Return posted StudentExamGrade rows if posted, else live pre-posting student preview."""
        params = request.query_params
        exam_id = params.get('exam_id') or params.get('exam')
        exam = Exam.objects.filter(id=exam_id, is_deleted=False).first() if exam_id else None
        if not exam:
            return Response({'results': [], 'count': 0, 'is_preview': True})

        search = (params.get('search') or params.get('txt_search') or '').strip()
        page = int(params.get('page') or 1)
        per_page = int(params.get('page_size') or params.get('perPage') or 10)

        if StudentExamGrade.objects.filter(exam=exam, is_deleted=False).exists():
            qs = self.get_queryset().filter(exam=exam)
            if search:
                qs = qs.filter(
                    Q(seat_number__icontains=search)
                    | Q(secret_number__icontains=search)
                    | Q(student__name_ar__icontains=search)
                )
            page_objs = self.paginate_queryset(qs)
            if page_objs is not None:
                return self.get_paginated_response(StudentExamGradeSerializer(page_objs, many=True).data)
            return Response({
                'results': StudentExamGradeSerializer(qs, many=True).data,
                'count': qs.count(),
                'is_preview': False,
            })

        plan_id = params.get('distribution_plan_id')
        plan = (
            SchoolMarksDistributionPlan.objects.filter(id=plan_id, is_deleted=False).first()
            if plan_id
            else None
        )
        include_absent = str(params.get('include_absent', 'true')).lower() not in ('false', '0')
        return Response(
            build_posting_preview_page(
                exam,
                plan,
                include_absent=include_absent,
                search=search,
                page=page,
                per_page=per_page,
            )
        )

    @action(detail=False, methods=['post'], url_path='post-exam')
    def post_exam(self, request):
        exam = Exam.objects.filter(id=request.data.get('exam_id'), is_deleted=False).first()
        plan = (
            SchoolMarksDistributionPlan.objects.select_related('fk_type_of_grade', 'fk_marks_system')
            .filter(id=request.data.get('distribution_plan_id'), is_deleted=False)
            .first()
        )
        if not exam or not plan:
            return Response(
                {'detail': 'يرجى تحديد الاختبار وبند توزيع الامتحان النهائي أولاً.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        include_absent = bool(request.data.get('include_absent', True))
        try:
            result = post_exam_grades(exam, plan, user=request.user, include_absent=include_absent)
            return Response({'message': f"تم رصد ({result['posted_total']}) درجة رسمية بنجاح.", **result})
        except GradeLedgerError as exc:
            return _error_response(exc)

    @action(detail=False, methods=['post'], url_path='approve-exam')
    def approve_exam(self, request):
        exam = Exam.objects.filter(id=request.data.get('exam_id'), is_deleted=False).first()
        if not exam:
            return Response({'detail': 'يرجى اختيار الاختبار أولاً.'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            result = approve_and_lock_exam_grades(exam, user=request.user)
            return Response({'message': f"تم اعتماد وقفل ({result['approved_count']}) درجة رسمية.", **result})
        except GradeLedgerError as exc:
            return _error_response(exc)

    @action(detail=False, methods=['post'], url_path='dispatch-exam')
    def dispatch_exam(self, request):
        exam = Exam.objects.filter(id=request.data.get('exam_id'), is_deleted=False).first()
        if not exam:
            return Response({'detail': 'يرجى اختيار الاختبار أولاً.'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            batch = dispatch_exam_grades_to_control(exam, user=request.user, notes=request.data.get('notes', ''))
            return Response({
                'message': f"تم ترحيل ({batch.students_count}) درجة إلى الكنترول برقم إيصال {batch.receipt_code}.",
                'batch': GradeDispatchBatchSerializer(batch).data,
            })
        except GradeLedgerError as exc:
            return _error_response(exc)

    @action(detail=True, methods=['post'], url_path='adjust')
    def adjust(self, request, pk=None):
        grade = self.get_object()
        try:
            log = adjust_student_grade(
                grade,
                new_grade=request.data.get('new_grade', grade.final_grade),
                new_status=request.data.get('new_status', grade.subject_status),
                adjustment_type=request.data.get('adjustment_type', 'GRIEVANCE'),
                decree_reference=request.data.get('decree_reference', ''),
                reason=request.data.get('reason', ''),
                user=request.user,
            )
            grade.refresh_from_db()
            return Response({
                'message': 'تم توثيق التظلم وتعديل الدرجة الرسمية بنجاح.',
                'grade': StudentExamGradeSerializer(grade).data,
                'adjustment': StudentGradeAdjustmentLogSerializer(log).data,
            })
        except GradeLedgerError as exc:
            return _error_response(exc)

    @action(detail=True, methods=['get'], url_path='inspection')
    def inspection(self, request, pk=None):
        grade = self.get_object()
        payload = build_grade_inspection_payload(grade, request=request)
        logs = grade.adjustments.select_related('changed_by').filter(is_deleted=False).order_by('-created_at')
        payload['grade'] = StudentExamGradeSerializer(grade).data
        payload['adjustments'] = StudentGradeAdjustmentLogSerializer(logs, many=True).data
        payload['status_choices'] = [
            {'id': str(val), 'name': str(lbl)} for val, lbl in StudentSubjectStatusChoice.choices
        ]
        return Response(payload)

    @action(detail=False, methods=['get'], url_path='summary')
    def summary(self, request):
        qs = self.get_queryset()
        agg = qs.aggregate(
            total=Count('id'),
            posted=Count('id', filter=Q(lifecycle_status=StudentExamGrade.LifecycleStatus.POSTED)),
            approved=Count('id', filter=Q(lifecycle_status=StudentExamGrade.LifecycleStatus.APPROVED)),
            dispatched=Count('id', filter=Q(lifecycle_status=StudentExamGrade.LifecycleStatus.DISPATCHED)),
            reopened=Count('id', filter=Q(lifecycle_status=StudentExamGrade.LifecycleStatus.REOPENED)),
            passed=Count('id', filter=Q(is_pass=True)),
            present=Count('id', filter=Q(subject_status=StudentSubjectStatusChoice.REGULAR)),
            avg_grade=Avg('final_grade', filter=Q(subject_status=StudentSubjectStatusChoice.REGULAR)),
        )
        total = agg['total'] or 0
        present = agg['present'] or 0
        passed = agg['passed'] or 0
        return Response({
            **agg,
            'absent': total - present,
            'failed': total - passed,
            'pass_rate': round((passed / present) * 100, 1) if present else 0.0,
            'avg_grade': round(float(agg['avg_grade'] or 0), 2),
        })

    @action(detail=False, methods=['get'], url_path='export-csv')
    def export_csv(self, request):
        content = export_grades_to_csv_bytes(self.get_queryset())
        resp = HttpResponse(content, content_type='text/csv; charset=utf-8')
        resp['Content-Disposition'] = 'attachment; filename="official_student_grades.csv"'
        return resp
