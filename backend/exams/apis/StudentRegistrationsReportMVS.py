from django.db.models import Q
from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS

from exams.models.StudentExamRegistration import StudentExamRegistration
from exams.serializers.StudentExamRegistration import StudentExamRegistrationSerializer
from exams.utils.attendance import apply_attendance_filter, resolve_attendance_meta
from submissions.models.Submission import Submission
from utils.report_filters import apply_safe_sort, exam_subject_display, parse_bool_param, parse_int_param
from utils.report_pagination import paginate_records, paginated_report_response

_SORT_MAP = {
    'studentName': 'student_profile__name_ar',
    'academicNumber': 'student_profile__academic_number',
    'seatNumber': 'seatNumber',
    'secretNumber': 'secretNumber',
    'examTitle': 'examVersion__exam__title',
    'versionCode': 'examVersion__versionCode',
    'subject': 'examVersion__exam__school_subject__name_ar',
    'isPresent': 'isPresent',
    'isPrinted': 'is_printed',
    'printedAt': 'printed_at',
}


class StudentRegistrationsReportMVS(AllMVS):
    """
    تقرير تسجيلات الطلاب في الاختبارات
    Endpoint: /api/exams/student-registrations-report/
    Used by: StudentRegistrationsReportView.vue
    """
    queryset = StudentExamRegistration.objects.filter(is_deleted=False).select_related(
        'student', 'student_profile', 'examVersion', 'examVersion__exam',
        'examVersion__exam__subject', 'examVersion__exam__school_subject',
    ).order_by('-created_at')
    serializer_class = StudentExamRegistrationSerializer

    def list(self, request, *args, **kwargs):
        # Bypass Core AllMVS.get_queryset() so DTO sort_by/search work accurately
        qs = self.queryset.all()
        qp = request.query_params

        inst_type = (qp.get('institution_type') or '').strip().lower()
        if inst_type and inst_type != 'all':
            qs = qs.filter(examVersion__exam__institution_type=inst_type)

        exam_id, ok = parse_int_param(qp.get('exam'))
        if not ok:
            return paginated_report_response([], {'count': 0, 'total': 0, 'num_pages': 1, 'current_page': 1, 'page_size': 20})
        if exam_id is not None:
            qs = qs.filter(examVersion__exam_id=exam_id)

        version_id, ok = parse_int_param(qp.get('version'))
        if not ok:
            return paginated_report_response([], {'count': 0, 'total': 0, 'num_pages': 1, 'current_page': 1, 'page_size': 20})
        if version_id is not None:
            qs = qs.filter(examVersion_id=version_id)

        is_present_raw = qp.get('is_present')
        if is_present_raw not in (None, '', 'all'):
            scanned_ids = set(
                Submission.objects.filter(is_deleted=False, registration_id__isnull=False)
                .values_list('registration_id', flat=True).distinct()
            )
            qs = apply_attendance_filter(qs, is_present_raw, scanned_reg_ids=scanned_ids)

        is_printed = parse_bool_param(qp.get('is_printed'))
        if is_printed is not None:
            qs = qs.filter(is_printed=is_printed)

        search = (qp.get('search') or '').strip()
        if search:
            qs = qs.filter(
                Q(seatNumber__icontains=search)
                | Q(secretNumber__icontains=search)
                | Q(student__first_name__icontains=search)
                | Q(student__last_name__icontains=search)
                | Q(student__username__icontains=search)
                | Q(student_profile__name_ar__icontains=search)
                | Q(student_profile__academic_number__icontains=search)
            )

        qs = apply_safe_sort(qs, request, _SORT_MAP)
        paginated_qs, pagination_meta = paginate_records(qs, request, default_size=20)
        page_reg_ids = [r.id for r in paginated_qs]
        scanned_reg_ids = set(
            Submission.objects.filter(is_deleted=False, registration_id__in=page_reg_ids)
            .values_list('registration_id', flat=True)
        ) if page_reg_ids else set()

        results = []
        for reg in paginated_qs:
            student_name = ''
            academic_number = ''
            if reg.student_profile:
                student_name = reg.student_profile.name_ar or reg.student_profile.name_en or ''
                academic_number = getattr(reg.student_profile, 'academic_number', '') or ''
            elif reg.student:
                student_name = f"{reg.student.first_name or ''} {reg.student.last_name or ''}".strip() or reg.student.username or ''

            exam_title = ''
            version_code = ''
            subject_name = ''
            if reg.examVersion:
                version_code = reg.examVersion.versionCode or ''
                if reg.examVersion.exam:
                    exam_title = reg.examVersion.exam.title or ''
                    subject_name = exam_subject_display(reg.examVersion.exam)

            att_status, att_label, att_color = resolve_attendance_meta(
                reg.isPresent, is_printed=reg.is_printed, has_submission=reg.id in scanned_reg_ids
            )
            results.append({
                'id': reg.id,
                'studentName': student_name,
                'academicNumber': academic_number,
                'seatNumber': reg.seatNumber or '',
                'secretNumber': reg.secretNumber or '',
                'examTitle': exam_title,
                'versionCode': version_code,
                'subject': subject_name,
                'isPresent': reg.isPresent,
                'attendanceStatus': att_status,
                'attendanceLabel': att_label,
                'attendanceColor': att_color,
                'isPrinted': reg.is_printed,
                'printedAt': reg.printed_at.strftime('%Y-%m-%d %H:%M') if reg.printed_at else '',
            })

        return paginated_report_response(results, pagination_meta)
