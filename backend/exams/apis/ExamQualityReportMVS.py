from django.db.models import Q
from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS
from rest_framework.decorators import action
from rest_framework.response import Response

from exams.models.Exam import Exam
from exams.models.StudentExamRegistration import StudentExamRegistration
from exams.serializers.StudentExamRegistration import StudentExamRegistrationSerializer
from exams.utils.attendance import apply_attendance_filter, resolve_attendance_meta
from omr.services.exam_linking_filters import apply_hierarchy_filters, apply_subject_filter
from submissions.models.Submission import Submission
from utils.report_pagination import paginate_records, paginated_report_response

_SORT_MAP = {
    'studentName': 'student_profile__name_ar',
    'studentCode': 'seatNumber',
    'examTitle': 'examVersion__exam__title',
    'versionLabel': 'examVersion__versionCode',
    'isPresent': 'isPresent',
    'created_at': 'created_at',
}


def _apply_quality_filters(qs, request):
    qp = request.query_params
    inst_type = (qp.get('institution_type') or '').strip().lower()
    if inst_type and inst_type != 'all':
        qs = qs.filter(examVersion__exam__institution_type=inst_type)

    # Filter Exams first (prevents M2M Cartesian duplication & timeouts on registrations)
    exam_qs = Exam.objects.filter(is_deleted=False)
    if inst_type and inst_type != 'all':
        exam_qs = exam_qs.filter(institution_type=inst_type)

    norm_qp = {
        'stage': qp.get('stageId') or qp.get('stage'),
        'class_track': qp.get('classTrackId') or qp.get('class_track'),
        'level': qp.get('levelId') or qp.get('level'),
        'track': qp.get('branchId') or qp.get('branch') or qp.get('track'),
        'college': qp.get('college') or qp.get('fk_college'),
        'department': qp.get('department') or qp.get('fk_department') or qp.get('section'),
        'semester_subject': qp.get('semester_subject') or qp.get('fk_semester_subject'),
    }
    if inst_type == 'institute':
        norm_qp.update({
            'institute_field': qp.get('field') or qp.get('institute_field'),
            'institute_education_system': qp.get('education_system') or qp.get('institute_education_system'),
            'institute_specialization': qp.get('specialization') or qp.get('institute_specialization'),
            'institute_subject': qp.get('institute_subject') or qp.get('subjectId') or qp.get('subject'),
        })
    else:
        norm_qp['specialization'] = qp.get('specialization') or qp.get('fk_specialization')

    has_exam_filter = any(v not in (None, '', 'all') for v in norm_qp.values())
    subject_id = qp.get('subjectId') or qp.get('subject')
    if has_exam_filter:
        exam_qs = apply_hierarchy_filters(exam_qs, norm_qp)
    if inst_type != 'institute' and subject_id and str(subject_id).strip() != 'all':
        has_exam_filter = True
        exam_qs = apply_subject_filter(exam_qs, subject_id, inst_type or None)
    if has_exam_filter:
        exam_ids = list(exam_qs.values_list('id', flat=True).distinct())
        qs = qs.filter(examVersion__exam_id__in=exam_ids)

    exam_id = qp.get('examId') or qp.get('exam')
    if exam_id and str(exam_id).strip() != 'all':
        if not str(exam_id).strip().isdigit():
            return qs.none()
        qs = qs.filter(examVersion__exam_id=int(str(exam_id).strip()))

    is_present_raw = qp.get('is_present')
    if is_present_raw not in (None, '', 'all'):
        scanned_ids = set(
            Submission.objects.filter(is_deleted=False, registration_id__isnull=False)
            .values_list('registration_id', flat=True).distinct()
        )
        qs = apply_attendance_filter(qs, is_present_raw, scanned_reg_ids=scanned_ids)

    search = (qp.get('search') or '').strip()
    if search:
        qs = qs.filter(
            Q(seatNumber__icontains=search)
            | Q(student__first_name__icontains=search)
            | Q(student__last_name__icontains=search)
            | Q(student__username__icontains=search)
            | Q(student_profile__name_ar__icontains=search)
            | Q(examVersion__exam__title__icontains=search)
        )
    return qs


class ExamQualityReportMVS(AllMVS):
    """
    Dedicated ModelViewSet for Exam Quality and Exam Papers Report Screen.
    Endpoint: /api/exams/exam-quality-report/
    Used by: ExamPapersReportView.vue
    """
    queryset = StudentExamRegistration.objects.filter(is_deleted=False).select_related(
        'student',
        'student_profile',
        'examVersion',
        'examVersion__exam',
        'examVersion__exam__subject',
        'examVersion__exam__school_subject',
        'examVersion__exam__class_track__level',
        'examVersion__exam__class_track__track',
        'examVersion__exam__governorate',
    ).prefetch_related(
        'examVersion__question_orders__question'
    ).order_by('-created_at')

    serializer_class = StudentExamRegistrationSerializer

    def list(self, request, *args, **kwargs):
        """
        Returns structured student papers report with joined relations and metrics.
        """
        # Use base queryset directly so Core AllMVS doesn't reject DTO sort/search keys (e.g. studentCode)
        qs = _apply_quality_filters(self.queryset.all(), request)

        sort_by = (request.query_params.get('sort_by') or '').strip()
        if sort_by:
            desc = sort_by.startswith('-')
            key = sort_by.lstrip('-')
            if key in _SORT_MAP:
                qs = qs.order_by(f"{'-' if desc else ''}{_SORT_MAP[key]}", '-id')

        paginated_qs, pagination_meta = paginate_records(qs, request, default_size=20)
        page_reg_ids = [r.id for r in paginated_qs]
        scanned_reg_ids = set(
            Submission.objects.filter(is_deleted=False, registration_id__in=page_reg_ids)
            .values_list('registration_id', flat=True)
        ) if page_reg_ids else set()

        papers = []
        for reg in paginated_qs:
            exam = getattr(reg.examVersion, 'exam', None)
            student = reg.student
            version = reg.examVersion

            # Question counts and marks
            orders = version.question_orders.filter(is_deleted=False) if version else []
            questions_count = len(orders)
            total_marks = sum(getattr(o.question, 'defaultMark', 1) or 1 for o in orders)

            subj_obj = (exam.school_subject or exam.subject) if (exam and exam.institution_type == 'school') else (exam.subject if exam else None)
            subject_name = (subj_obj.name_ar or subj_obj.name_en) if subj_obj else "مادة عامة"
            student_name = f"{student.first_name} {student.last_name}".strip() if student and (student.first_name or student.last_name) else (student.username if student else "طالب")
            if reg.student_profile and reg.student_profile.name_ar:
                student_name = reg.student_profile.name_ar

            gov_name = exam.governorate.name if exam and exam.governorate and hasattr(exam.governorate, 'name') else ""

            level_name = ""
            branch_name = ""
            if exam and getattr(exam, 'class_track', None):
                ct = exam.class_track
                level_name = ct.level.name_ar if ct.level else ""
                branch_name = ct.track.name_ar if ct.track else ""
            if not level_name and orders and len(orders) > 0:
                first_q = orders[0].question
                if first_q and first_q.lesson and first_q.lesson.unit:
                    cs = getattr(first_q.lesson.unit, 'class_subject', None)
                    ss = getattr(first_q.lesson.unit, 'semester_subject', None)
                    if cs and cs.class_track:
                        level_name = cs.class_track.level.name_ar if cs.class_track.level else level_name
                        branch_name = cs.class_track.track.name_ar if cs.class_track.track else branch_name
                    elif ss:
                        if ss.fk_specialization:
                            branch_name = ss.fk_specialization.name_ar or branch_name
                        level_name = f"المستوى {ss.level}" if ss.level else level_name

            track_label = f"{level_name} - {branch_name}" if (level_name and branch_name) else (level_name or branch_name)
            academic_info = f"{subject_name} | {track_label}" if track_label else subject_name

            att_status, att_label, att_color = resolve_attendance_meta(
                reg.isPresent, is_printed=reg.is_printed, has_submission=reg.id in scanned_reg_ids
            )
            papers.append({
                "id": reg.id,
                "examId": exam.id if exam else None,
                "examTitle": exam.title if exam else "اختبار عام",
                "examCode": exam.uniqueCode if exam else "",
                "subjectName": subject_name,
                "levelName": level_name or "الصف / المستوى",
                "branchName": branch_name or "القسم / التخصص",
                "academicInfo": academic_info,
                "versionLabel": version.versionCode if version else "A",
                "studentName": student_name,
                "studentCode": reg.seatNumber or (student.username if student else ""),
                "institutionType": getattr(exam, 'institution_type', 'school') if exam else 'school',
                "barcodeHash": f"EXM-{exam.id if exam else 0}-STD-{student.id if student else 0}-V{version.versionCode if version else 'A'}",
                "governorateName": gov_name,
                "totalQuestions": questions_count,
                "totalMarks": total_marks,
                "isPresent": reg.isPresent,
                "attendanceStatus": att_status,
                "attendanceLabel": att_label,
                "attendanceColor": att_color,
            })

        return paginated_report_response(papers, pagination_meta)

    @action(detail=False, methods=['get'])
    def stats(self, request):
        """Aggregate summary metrics for exam papers quality."""
        base_qs = _apply_quality_filters(StudentExamRegistration.objects.filter(is_deleted=False), request)
        return Response({
            "totalPapers": base_qs.count(),
            "presentStudents": base_qs.filter(isPresent=True).count(),
            "absentStudents": base_qs.filter(isPresent=False).count(),
        })
