from django.db import transaction
from django.utils import timezone
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from exams.models.Exam import Exam
from exams.models.ExamPrintEnvelope import ExamPrintEnvelope
from exams.models.PrintReprintLog import PrintReprintLog
from exams.models.StudentExamRegistration import StudentExamRegistration
from exams.services.envelope_packing_service import (
    plan_or_generate_envelopes,
    resolve_effective_print_profile,
    serialize_envelope,
)


class ExamEnvelopeMVS(viewsets.ViewSet):
    """
    واجهة برمجية موحّدة لمحرك توزيع المظاريف، تتبع الطباعة والتغليف،
    كشوف التسليم، وسجل إعادة الطباعة للتالف (تخدم مسار النماذج الجاهزة وبنك الأسئلة معاً).
    Endpoint: /api/exams/envelopes/
    """
    permission_classes = [permissions.IsAuthenticated]

    def _get_exam(self, exam_id):
        try:
            return Exam.objects.get(pk=exam_id, is_deleted=False)
        except Exam.DoesNotExist:
            return None

    @action(detail=False, methods=['get'], url_path=r'by-exam/(?P<exam_id>\d+)')
    def by_exam(self, request, exam_id=None):
        """Returns all generated envelopes, center summary, and recent reprint logs for an exam."""
        exam = self._get_exam(exam_id)
        if not exam:
            return Response({'success': False, 'message': 'الاختبار غير موجود'}, status=status.HTTP_404_NOT_FOUND)

        envelopes_qs = ExamPrintEnvelope.objects.filter(
            exam=exam, is_deleted=False
        ).select_related(
            'governorate', 'directorate', 'exam_center', 'committee', 'organization', 'settings_profile'
        ).order_by('global_sequence', 'envelope_number')

        center_filter = request.query_params.get('exam_center_id')
        if center_filter and str(center_filter).isdigit():
            envelopes_qs = envelopes_qs.filter(exam_center_id=int(center_filter))

        status_filter = request.query_params.get('status')
        if status_filter and status_filter != 'all':
            envelopes_qs = envelopes_qs.filter(status=status_filter)

        envelopes = [serialize_envelope(e) for e in envelopes_qs]
        effective_profile = resolve_effective_print_profile(exam)

        total_students = sum(e['students_count'] for e in envelopes)
        total_reserve = sum(e['reserve_count'] for e in envelopes)
        printed_count = sum(1 for e in envelopes if e['status'] in ('printed', 'verified_sealed', 'dispatched'))
        sealed_count = sum(1 for e in envelopes if e['status'] in ('verified_sealed', 'dispatched'))
        centers_seen = set((e['exam_center_id'] or e['examCenterName']) for e in envelopes)

        reprints = [
            {
                'id': r.id,
                'envelope_id': r.envelope_id,
                'envelope_code': r.envelope.envelope_code if r.envelope else '-',
                'seat_number': r.registration.seatNumber if r.registration else '-',
                'student_name': (
                    r.registration.student_profile.name_ar
                    if r.registration and r.registration.student_profile else '-'
                ),
                'document_type': r.document_type,
                'document_type_display': r.get_document_type_display(),
                'reason': r.reason,
                'reason_display': r.get_reason_display(),
                'notes': r.notes,
                'copies_count': r.copies_count,
                'reprinted_by': (
                    getattr(r.reprinted_by, 'first_name', '') or getattr(r.reprinted_by, 'username', '')
                    if r.reprinted_by else '-'
                ),
                'created_at': r.created_at.isoformat() if r.created_at else None,
            }
            for r in PrintReprintLog.objects.filter(exam=exam, is_deleted=False)
            .select_related('envelope', 'registration__student_profile', 'reprinted_by')[:50]
        ]

        return Response({
            'success': True,
            'examId': exam.id,
            'examTitle': exam.title,
            'isApproved': exam.is_approved,
            'profile': {
                'id': effective_profile.id,
                'name': effective_profile.name,
                'envelope_capacity': effective_profile.envelope_capacity,
                'packing_strategy': effective_profile.packing_strategy,
                'center_boundary_mode': effective_profile.center_boundary_mode,
                'envelope_cover_timing': effective_profile.envelope_cover_timing,
                'sheet_order': effective_profile.sheet_order,
                'question_paper_layout': effective_profile.question_paper_layout,
                'omr_sheet_size': effective_profile.omr_sheet_size,
                'document_bundling_mode': effective_profile.document_bundling_mode,
                'include_envelope_label': effective_profile.include_envelope_label,
                'include_separator_sheet': effective_profile.include_separator_sheet,
                'include_center_manifest': effective_profile.include_center_manifest,
                'header_line_1': effective_profile.header_line_1,
                'header_line_2': effective_profile.header_line_2,
                'header_line_3': effective_profile.header_line_3,
                'require_reprint_reason': effective_profile.require_reprint_reason,
                'mark_reprinted_sheets': effective_profile.mark_reprinted_sheets,
            },
            'summary': {
                'totalEnvelopes': len(envelopes),
                'totalCenters': len(centers_seen),
                'totalStudents': total_students,
                'totalReserveSheets': total_reserve,
                'totalSheets': total_students + total_reserve,
                'printedEnvelopes': printed_count,
                'sealedEnvelopes': sealed_count,
                'reprintsCount': len(reprints),
            },
            'envelopes': envelopes,
            'reprintLogs': reprints,
        })

    @action(detail=False, methods=['post'], url_path=r'preview/(?P<exam_id>\d+)')
    def preview_plan(self, request, exam_id=None):
        """Dry-run envelope packing preview without persisting."""
        exam = self._get_exam(exam_id)
        if not exam:
            return Response({'success': False, 'message': 'الاختبار غير موجود'}, status=status.HTTP_404_NOT_FOUND)
        profile_id = request.data.get('profile_id')
        profile = resolve_effective_print_profile(exam, profile_id=profile_id, user=request.user)
        res = plan_or_generate_envelopes(exam, profile=profile, user=request.user, dry_run=True)
        code = status.HTTP_200_OK if res.get('success') else status.HTTP_400_BAD_REQUEST
        return Response(res, status=code)

    @action(detail=False, methods=['post'], url_path=r'generate/(?P<exam_id>\d+)')
    def generate(self, request, exam_id=None):
        """Atomically generates and persists envelopes + serial numbers for an exam."""
        exam = self._get_exam(exam_id)
        if not exam:
            return Response({'success': False, 'message': 'الاختبار غير موجود'}, status=status.HTTP_404_NOT_FOUND)
        if not exam.is_approved:
            return Response(
                {'success': False, 'message': 'يجب اعتماد وتسكين الاختبار أولاً قبل توليد المظاريف.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        profile_id = request.data.get('profile_id')
        force = bool(request.data.get('force', False))
        profile = resolve_effective_print_profile(exam, profile_id=profile_id, user=request.user)
        res = plan_or_generate_envelopes(exam, profile=profile, user=request.user, dry_run=False, force=force)
        code = status.HTTP_200_OK if res.get('success') else status.HTTP_400_BAD_REQUEST
        return Response(res, status=code)

    @action(detail=True, methods=['get'], url_path='students')
    def envelope_students(self, request, pk=None):
        """Returns ordered students inside a single envelope (respecting ascending/descending print order)."""
        try:
            env = ExamPrintEnvelope.objects.select_related(
                'exam', 'exam__subject', 'exam_center', 'committee', 'governorate', 'directorate', 'settings_profile'
            ).get(pk=pk, is_deleted=False)
        except ExamPrintEnvelope.DoesNotExist:
            return Response({'success': False, 'message': 'المظروف غير موجود'}, status=status.HTTP_404_NOT_FOUND)

        order_param = request.query_params.get('order')
        sheet_order = order_param or (env.settings_profile.sheet_order if env.settings_profile else 'ascending')
        order_field = '-envelope_serial' if sheet_order == 'descending' else 'envelope_serial'

        regs = StudentExamRegistration.objects.filter(
            envelope=env, is_deleted=False
        ).select_related(
            'student_profile', 'student_profile__organization', 'examVersion', 'committee'
        ).order_by(order_field, 'id')

        students = []
        for r in regs:
            p = r.student_profile
            students.append({
                'id': r.id,
                'envelope_serial': r.envelope_serial,
                'global_serial': r.global_serial,
                'seatNumber': r.seatNumber,
                'secretNumber': r.secretNumber,
                'studentName': p.name_ar if p else '-',
                'academicNumber': p.academic_number if p else '-',
                'studentPhoto': p.student_image.url if p and getattr(p, 'student_image', None) else None,
                'versionId': r.examVersion_id,
                'versionCode': r.examVersion.versionCode if r.examVersion else '-',
                'modelSequence': getattr(r.examVersion, 'sequence_order', 1) if r.examVersion else 1,
                'committeeName': r.committee.name if r.committee else '-',
                'schoolName': p.organization.name_ar if p and p.organization else '-',
                'is_printed': r.is_printed,
            })

        return Response({
            'success': True,
            'envelope': serialize_envelope(env),
            'sheetOrder': sheet_order,
            'students': students,
        })

    @action(detail=True, methods=['post'], url_path='mark-printed')
    def mark_printed(self, request, pk=None):
        """Marks an envelope (questions, OMR, label, or all) as printed and records batch timestamps."""
        try:
            env = ExamPrintEnvelope.objects.get(pk=pk, is_deleted=False)
        except ExamPrintEnvelope.DoesNotExist:
            return Response({'success': False, 'message': 'المظروف غير موجود'}, status=status.HTTP_404_NOT_FOUND)

        doc_stream = request.data.get('document_type', 'all')
        now = timezone.now()
        user = request.user if request.user.is_authenticated else None

        with transaction.atomic():
            if doc_stream in ('all', 'questions', 'combined'):
                env.questions_printed = True
            if doc_stream in ('all', 'omr', 'omr_sheets', 'combined'):
                env.omr_printed = True
            if doc_stream in ('all', 'label', 'envelope_label'):
                env.label_printed = True

            env.print_count = (env.print_count or 0) + 1
            env.printed_at = now
            env.printed_by = user
            if env.status in (ExamPrintEnvelope.Status.PLANNED, ExamPrintEnvelope.Status.PRINTING):
                env.status = ExamPrintEnvelope.Status.PRINTED
            env.save()

            batch_tag = request.data.get('batch_id') or env.envelope_code
            StudentExamRegistration.objects.filter(envelope=env, is_deleted=False).update(
                is_printed=True,
                printed_at=now,
                print_batch=batch_tag,
            )

        return Response({
            'success': True,
            'message': f'تم توثيق طباعة المظروف {env.envelope_code} بنجاح.',
            'envelope': serialize_envelope(env),
        })

    @action(detail=True, methods=['post'], url_path='mark-sealed')
    def mark_sealed(self, request, pk=None):
        """Marks an envelope as verified & sealed (ready for center dispatch)."""
        try:
            env = ExamPrintEnvelope.objects.get(pk=pk, is_deleted=False)
        except ExamPrintEnvelope.DoesNotExist:
            return Response({'success': False, 'message': 'المظروف غير موجود'}, status=status.HTTP_404_NOT_FOUND)

        env.status = ExamPrintEnvelope.Status.VERIFIED_SEALED
        env.sealed_at = timezone.now()
        env.sealed_by = request.user if request.user.is_authenticated else None
        env.save(update_fields=['status', 'sealed_at', 'sealed_by'])
        return Response({
            'success': True,
            'message': f'تم اعتماد تغليف وختم المظروف {env.envelope_code} بنجاح.',
            'envelope': serialize_envelope(env),
        })

    @action(detail=False, methods=['post'], url_path='log-reprint')
    def log_reprint(self, request):
        """Logs an audited reprint for a damaged/missing sheet or envelope."""
        exam_id = request.data.get('exam_id')
        envelope_id = request.data.get('envelope_id')
        registration_id = request.data.get('registration_id')
        document_type = request.data.get('document_type', PrintReprintLog.DocumentType.OMR_SHEET)
        reason = request.data.get('reason', PrintReprintLog.Reason.DAMAGED)
        notes = (request.data.get('notes') or '').strip()
        copies = max(1, int(request.data.get('copies_count') or 1))

        exam = self._get_exam(exam_id)
        if not exam:
            return Response({'success': False, 'message': 'الاختبار غير موجود'}, status=status.HTTP_404_NOT_FOUND)

        effective_profile = resolve_effective_print_profile(exam)
        if effective_profile.require_reprint_reason and reason == PrintReprintLog.Reason.OTHER and not notes:
            return Response(
                {'success': False, 'message': 'يرجى كتابة سبب وملاحظة إعادة الطباعة للتوثيق الأمني.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        log = PrintReprintLog.objects.create(
            exam=exam,
            envelope_id=envelope_id or None,
            registration_id=registration_id or None,
            document_type=document_type,
            reason=reason,
            notes=notes,
            copies_count=copies,
            reprinted_by=request.user if request.user.is_authenticated else None,
        )

        if envelope_id:
            env = ExamPrintEnvelope.objects.filter(pk=envelope_id, is_deleted=False).first()
            if env:
                env.print_count = (env.print_count or 0) + 1
                env.save(update_fields=['print_count'])

        return Response({
            'success': True,
            'message': 'تم توثيق عملية إعادة الطباعة في سجل الرقابة بنجاح.',
            'reprint_id': log.id,
        })
