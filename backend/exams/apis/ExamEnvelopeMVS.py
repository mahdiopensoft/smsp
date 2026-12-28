from collections import OrderedDict
import math
from django.db import transaction
from django.db.models import Count, Q, Sum
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import action
from rest_framework.response import Response
from OpenSoftCoreV41.utils.model_view_set.__all__ import AllMVS

from exams.models.Exam import Exam
from exams.models.ExamPrintEnvelope import ExamPrintEnvelope
from exams.models.PrintReprintLog import PrintReprintLog
from exams.models.StudentExamRegistration import StudentExamRegistration
from exams.services.envelope_packing_service import (
    plan_or_generate_envelopes,
    resolve_effective_print_profile,
    serialize_envelope,
)


class ExamEnvelopeMVS(AllMVS):
    """واجهة برمجية لمحرك توزيع المظاريف والطباعة وكشوف التسليم (/api/exams/envelopes/)."""
    queryset = ExamPrintEnvelope.objects.all()

    def _get_exam(self, exam_id):
        try:
            return Exam.objects.get(pk=exam_id, is_deleted=False)
        except Exam.DoesNotExist:
            return None

    def _paginate_queryset(
        self,
        queryset,
        request,
        default_page_size=15,
        max_page_size=200,
        unpaginated_limit=None,
    ):
        """
        Shared server-side pagination helper across envelope endpoints.
        Only slices as paginated when `hasPagination`, `page`, `page_size`, or `perPage` is passed,
        preserving unpaginated callers (e.g., full-envelope packet print dialogs).
        """
        is_sequence = isinstance(queryset, (list, tuple))
        filtered_count = len(queryset) if is_sequence else queryset.count()
        qp = request.query_params
        has_pagination = str(qp.get('hasPagination', '')).lower() in ('true', '1', 'yes') or bool(
            qp.get('page') or qp.get('page_size') or qp.get('perPage')
        )

        if has_pagination:
            try:
                page = max(1, int(qp.get('page') or 1))
            except (TypeError, ValueError):
                page = 1
            try:
                raw_size = qp.get('page_size') or qp.get('perPage') or default_page_size
                page_size = min(max_page_size, max(1, int(raw_size)))
            except (TypeError, ValueError):
                page_size = default_page_size
            num_pages = max(1, math.ceil(filtered_count / page_size))
            page = min(page, num_pages)
            start = (page - 1) * page_size
            page_qs = list(queryset[start:start + page_size])
            pagination = {
                'count': filtered_count,
                'num_pages': num_pages,
                'current_page': page,
                'page_size': page_size,
            }
            return page_qs, pagination, True

        rows = list(queryset[:unpaginated_limit] if unpaginated_limit is not None else queryset)
        pagination = {
            'count': filtered_count,
            'num_pages': 1,
            'current_page': 1,
            'page_size': max(10, len(rows)),
        }
        return rows, pagination, False

    def _build_geo_facets(self, base_qs):
        """Returns distinct governorates, directorates, and centers present in this exam's envelopes."""
        gov_rows = (
            base_qs.exclude(governorate_id__isnull=True)
            .values('governorate_id', 'governorate__name_ar')
            .distinct()
            .order_by('governorate__name_ar')
        )
        governorates = [
            {'id': r['governorate_id'], 'name': r['governorate__name_ar'] or f"محافظة #{r['governorate_id']}"}
            for r in gov_rows
        ]

        dir_rows = (
            base_qs.exclude(directorate_id__isnull=True)
            .values('directorate_id', 'directorate__name_ar', 'governorate_id')
            .distinct()
            .order_by('directorate__name_ar')
        )
        directorates = [
            {
                'id': r['directorate_id'],
                'name': r['directorate__name_ar'] or f"مديرية #{r['directorate_id']}",
                'governorate_id': r['governorate_id'],
            }
            for r in dir_rows
        ]

        center_rows = (
            base_qs.exclude(exam_center_id__isnull=True)
            .values('exam_center_id', 'exam_center__name_ar', 'exam_center__code', 'governorate_id', 'directorate_id')
            .distinct()
            .order_by('exam_center__code', 'exam_center__name_ar')
        )
        centers = [
            {
                'id': r['exam_center_id'],
                'name': r['exam_center__name_ar'] or f"مركز #{r['exam_center_id']}",
                'code': r['exam_center__code'] or '',
                'governorate_id': r['governorate_id'],
                'directorate_id': r['directorate_id'],
            }
            for r in center_rows
        ]

        org_rows = (
            base_qs.filter(exam_center_id__isnull=True, organization_id__isnull=False)
            .values('organization_id', 'organization__name_ar', 'governorate_id', 'directorate_id')
            .distinct()
            .order_by('organization__name_ar')
        )
        for r in org_rows:
            centers.append({
                'id': f"org:{r['organization_id']}",
                'name': r['organization__name_ar'] or f"جهة #{r['organization_id']}",
                'code': f"SCH{r['organization_id']}",
                'governorate_id': r['governorate_id'],
                'directorate_id': r['directorate_id'],
            })

        return {
            'governorates': governorates,
            'directorates': directorates,
            'centers': centers,
        }

    def _build_center_rows(self, queryset):
        """
        Aggregates envelopes by exam site (ExamCenter or Organization fallback)
        preserving natural print sequence order (`global_sequence`, `envelope_number`).
        """
        rows = queryset.values(
            'id',
            'exam_id',
            'exam_center_id',
            'exam_center__name_ar',
            'exam_center__code',
            'organization_id',
            'organization__name_ar',
            'governorate_id',
            'governorate__name_ar',
            'directorate_id',
            'directorate__name_ar',
            'envelope_number',
            'global_sequence',
            'envelope_code',
            'seat_from',
            'seat_to',
            'serial_from',
            'serial_to',
            'students_count',
            'reserve_count',
            'total_sheets',
            'committees_summary',
            'schools_summary',
            'pause_after_print',
            'status',
            'questions_printed',
            'omr_printed',
            'label_printed',
        )
        centers_map = OrderedDict()
        seen_env_ids = set()

        for r in rows:
            env_id = r['id']
            if env_id in seen_env_ids:
                continue
            seen_env_ids.add(env_id)

            if r['exam_center_id']:
                site_id = f"center:{r['exam_center_id']}"
                site_key = r['exam_center_id']
                site_name = r['exam_center__name_ar'] or f"مركز #{r['exam_center_id']}"
                site_code = r['exam_center__code'] or ''
            elif r['organization_id']:
                site_id = f"org:{r['organization_id']}"
                site_key = site_id
                site_name = r['organization__name_ar'] or f"جهة #{r['organization_id']}"
                site_code = f"SCH{r['organization_id']}"
            else:
                site_id = f"unassigned:{r['governorate_id'] or 0}:{r['directorate_id'] or 0}"
                site_key = None
                site_name = 'غير محدد'
                site_code = ''

            entry = centers_map.get(site_id)
            if entry is None:
                entry = {
                    'id': site_id,
                    'site_key': site_key,
                    'is_center_row': True,
                    'exam_id': r['exam_id'],
                    'exam_center_id': r['exam_center_id'],
                    'organization_id': r['organization_id'],
                    'examCenterCode': site_code,
                    'examCenterName': site_name,
                    'governorate_id': r['governorate_id'],
                    'governorateName': r['governorate__name_ar'] or 'غير محدد',
                    'directorate_id': r['directorate_id'],
                    'directorateName': r['directorate__name_ar'] or 'غير محدد',
                    'envelopes_count': 0,
                    'students_count': 0,
                    'reserve_count': 0,
                    'total_sheets': 0,
                    'seat_from': r['seat_from'] or '',
                    'seat_to': r['seat_to'] or '',
                    'serial_from': r['serial_from'],
                    'serial_to': r['serial_to'],
                    'pause_count': 0,
                    'pause_after_print': False,
                    'questions_printed_count': 0,
                    'omr_printed_count': 0,
                    'label_printed_count': 0,
                    'printed_envelopes_count': 0,
                    'sealed_envelopes_count': 0,
                    'dispatched_envelopes_count': 0,
                    'printing_envelopes_count': 0,
                    'committees_summary': [],
                    'schools_summary': [],
                    '_committees_set': set(),
                    '_schools_set': set(),
                    'first_envelope_id': env_id,
                    'first_envelope_code': r['envelope_code'],
                }
                centers_map[site_id] = entry

            entry['envelopes_count'] += 1
            entry['students_count'] += int(r['students_count'] or 0)
            entry['reserve_count'] += int(r['reserve_count'] or 0)
            entry['total_sheets'] += int(r['total_sheets'] or 0)
            if not entry['seat_from'] and r['seat_from']:
                entry['seat_from'] = r['seat_from']
            if r['seat_to']:
                entry['seat_to'] = r['seat_to']
            if r['serial_to'] is not None:
                entry['serial_to'] = r['serial_to']
            if r['pause_after_print']:
                entry['pause_count'] += 1
                entry['pause_after_print'] = True
            if r['questions_printed']:
                entry['questions_printed_count'] += 1
            if r['omr_printed']:
                entry['omr_printed_count'] += 1
            if r['label_printed']:
                entry['label_printed_count'] += 1

            st = r['status']
            if st == ExamPrintEnvelope.Status.DISPATCHED:
                entry['dispatched_envelopes_count'] += 1
                entry['sealed_envelopes_count'] += 1
                entry['printed_envelopes_count'] += 1
            elif st == ExamPrintEnvelope.Status.VERIFIED_SEALED:
                entry['sealed_envelopes_count'] += 1
                entry['printed_envelopes_count'] += 1
            elif st == ExamPrintEnvelope.Status.PRINTED or (
                r['questions_printed'] and r['omr_printed'] and r['label_printed']
            ):
                entry['printed_envelopes_count'] += 1
            elif st == ExamPrintEnvelope.Status.PRINTING or (
                r['questions_printed'] or r['omr_printed'] or r['label_printed']
            ):
                entry['printing_envelopes_count'] += 1

            for c_name in (r['committees_summary'] or []):
                if c_name and c_name not in entry['_committees_set']:
                    entry['_committees_set'].add(c_name)
                    entry['committees_summary'].append(c_name)
            for s_name in (r['schools_summary'] or []):
                if s_name and s_name not in entry['_schools_set']:
                    entry['_schools_set'].add(s_name)
                    entry['schools_summary'].append(s_name)

        status_labels = dict(ExamPrintEnvelope.Status.choices)
        result = []
        for entry in centers_map.values():
            entry.pop('_committees_set', None)
            entry.pop('_schools_set', None)
            n = max(1, entry['envelopes_count'])
            entry['questions_printed'] = entry['questions_printed_count'] >= n
            entry['omr_printed'] = entry['omr_printed_count'] >= n
            entry['label_printed'] = entry['label_printed_count'] >= n

            if entry['dispatched_envelopes_count'] >= n:
                agg_status = ExamPrintEnvelope.Status.DISPATCHED
            elif entry['sealed_envelopes_count'] >= n:
                agg_status = ExamPrintEnvelope.Status.VERIFIED_SEALED
            elif entry['printed_envelopes_count'] >= n:
                agg_status = ExamPrintEnvelope.Status.PRINTED
            elif (
                entry['printing_envelopes_count'] > 0
                or entry['printed_envelopes_count'] > 0
                or entry['questions_printed_count'] > 0
                or entry['omr_printed_count'] > 0
                or entry['label_printed_count'] > 0
            ):
                agg_status = ExamPrintEnvelope.Status.PRINTING
            else:
                agg_status = ExamPrintEnvelope.Status.PLANNED

            entry['status'] = agg_status
            entry['status_display'] = status_labels.get(agg_status, agg_status)
            result.append(entry)
        return result

    @action(detail=False, methods=['get'], url_path=r'by-exam/(?P<exam_id>\d+)')
    def by_exam(self, request, exam_id=None):
        """
        Returns envelopes for an exam with nationwide-ready server filtering
        (governorate, directorate, exam_center, status, search by code/center/seat),
        optional server pagination, cascading geo facets, aggregate summary, and reprint logs.
        """
        exam = self._get_exam(exam_id)
        if not exam:
            return Response({'success': False, 'message': 'الاختبار غير موجود'}, status=status.HTTP_404_NOT_FOUND)

        base_qs = ExamPrintEnvelope.objects.filter(
            exam=exam, is_deleted=False
        ).select_related(
            'governorate', 'directorate', 'exam_center', 'committee', 'organization', 'settings_profile'
        ).order_by('global_sequence', 'envelope_number')

        # Global aggregate summary across ALL envelopes of this exam (fast SQL)
        agg = base_qs.aggregate(
            total_envelopes=Count('id'),
            total_students=Sum('students_count'),
            total_reserve=Sum('reserve_count'),
            total_sheets=Sum('total_sheets'),
            printed_envelopes=Count('id', filter=Q(status__in=['printed', 'verified_sealed', 'dispatched'])),
            printing_envelopes=Count('id', filter=Q(status='printing')),
            sealed_envelopes=Count('id', filter=Q(status__in=['verified_sealed', 'dispatched'])),
            questions_printed_count=Count('id', filter=Q(questions_printed=True)),
            omr_printed_count=Count('id', filter=Q(omr_printed=True)),
            label_printed_count=Count('id', filter=Q(label_printed=True)),
            pause_checkpoints_count=Count('id', filter=Q(pause_after_print=True)),
            distinct_centers=Count('exam_center_id', distinct=True),
            distinct_orgs=Count('organization_id', filter=Q(exam_center_id__isnull=True), distinct=True),
        )
        total_centers = (agg['distinct_centers'] or 0) + (agg['distinct_orgs'] or 0)
        geo_facets = self._build_geo_facets(base_qs)

        # Apply Geographic, Status, and Search Filters
        filtered_qs = base_qs

        gov_filter = request.query_params.get('governorate_id')
        if gov_filter and str(gov_filter).isdigit():
            filtered_qs = filtered_qs.filter(governorate_id=int(gov_filter))

        dir_filter = request.query_params.get('directorate_id')
        if dir_filter and str(dir_filter).isdigit():
            filtered_qs = filtered_qs.filter(directorate_id=int(dir_filter))

        center_filter = request.query_params.get('exam_center_id')
        if center_filter:
            c_str = str(center_filter).strip()
            if c_str.isdigit():
                filtered_qs = filtered_qs.filter(exam_center_id=int(c_str))
            elif c_str.startswith('org:') and c_str[4:].isdigit():
                filtered_qs = filtered_qs.filter(exam_center_id__isnull=True, organization_id=int(c_str[4:]))

        status_filter = request.query_params.get('status')
        if status_filter and status_filter not in ('all', 'all_envelopes'):
            if status_filter == 'incomplete':
                filtered_qs = filtered_qs.filter(
                    Q(questions_printed=False) | Q(omr_printed=False) | Q(label_printed=False)
                )
            else:
                filtered_qs = filtered_qs.filter(status=status_filter)

        search_q = (request.query_params.get('search') or '').strip()
        if search_q:
            filtered_qs = filtered_qs.filter(
                Q(envelope_code__icontains=search_q)
                | Q(exam_center__name_ar__icontains=search_q)
                | Q(exam_center__code__icontains=search_q)
                | Q(organization__name_ar__icontains=search_q)
                | Q(governorate__name_ar__icontains=search_q)
                | Q(directorate__name_ar__icontains=search_q)
                | Q(seat_from__icontains=search_q)
                | Q(seat_to__icontains=search_q)
                | Q(student_registrations__seatNumber__icontains=search_q)
            ).distinct()

        view_mode = (request.query_params.get('view_mode') or 'envelopes').strip().lower()
        if view_mode == 'centers':
            center_rows = self._build_center_rows(filtered_qs)
            page_rows, pagination, _ = self._paginate_queryset(
                center_rows,
                request,
                default_page_size=15,
                max_page_size=200,
                unpaginated_limit=500,
            )
            results_payload = page_rows
            centers_payload = page_rows
            envelopes_payload = []
        else:
            page_rows, pagination, _ = self._paginate_queryset(
                filtered_qs,
                request,
                default_page_size=15,
                max_page_size=200,
                unpaginated_limit=500,
            )
            envelopes = [serialize_envelope(e) for e in page_rows]
            results_payload = envelopes
            envelopes_payload = envelopes
            centers_payload = []

        effective_profile = resolve_effective_print_profile(exam)

        reprints_qs = PrintReprintLog.objects.filter(exam=exam, is_deleted=False).select_related(
            'envelope', 'registration__student_profile', 'reprinted_by'
        )
        reprints_total = reprints_qs.count()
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
            for r in reprints_qs[:100]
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
                'totalEnvelopes': agg['total_envelopes'] or 0,
                'totalCenters': total_centers,
                'totalStudents': agg['total_students'] or 0,
                'totalReserveSheets': agg['total_reserve'] or 0,
                'totalSheets': agg['total_sheets'] or 0,
                'printedEnvelopes': agg['printed_envelopes'] or 0,
                'printingEnvelopes': agg['printing_envelopes'] or 0,
                'sealedEnvelopes': agg['sealed_envelopes'] or 0,
                'questionsPrintedEnvelopes': agg['questions_printed_count'] or 0,
                'omrPrintedEnvelopes': agg['omr_printed_count'] or 0,
                'labelPrintedEnvelopes': agg['label_printed_count'] or 0,
                'pauseCheckpointsCount': agg['pause_checkpoints_count'] or 0,
                'reprintsCount': reprints_total,
            },
            'viewMode': view_mode,
            'filters': geo_facets,
            'pagination': pagination,
            'results': results_payload,
            'envelopes': envelopes_payload,
            'centers': centers_payload,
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
        """
        Returns ordered students inside a single envelope (respecting ascending/descending print order)
        with complete metadata for inspection or per-student OMR & Question Paper packet printing.
        Supports server-side search & pagination when pagination query params are provided.
        """
        try:
            env = ExamPrintEnvelope.objects.select_related(
                'exam', 'exam__subject', 'exam__year', 'exam__class_track',
                'exam_center', 'committee', 'governorate', 'directorate', 'organization', 'settings_profile'
            ).get(pk=pk, is_deleted=False)
        except ExamPrintEnvelope.DoesNotExist:
            return Response({'success': False, 'message': 'المظروف غير موجود'}, status=status.HTTP_404_NOT_FOUND)

        order_param = request.query_params.get('order')
        sheet_order = order_param or (env.settings_profile.sheet_order if env.settings_profile else 'ascending')
        order_field = '-envelope_serial' if sheet_order == 'descending' else 'envelope_serial'

        regs = StudentExamRegistration.objects.filter(
            envelope=env, is_deleted=False
        ).select_related(
            'student_profile',
            'student_profile__organization',
            'student_profile__directorate',
            'examVersion',
            'committee',
            'exam_center',
        ).order_by(order_field, 'id')

        search_q = (request.query_params.get('search') or '').strip()
        if search_q:
            q_filter = (
                Q(seatNumber__icontains=search_q)
                | Q(secretNumber__icontains=search_q)
                | Q(student_profile__name_ar__icontains=search_q)
                | Q(student_profile__academic_number__icontains=search_q)
                | Q(examVersion__versionCode__icontains=search_q)
                | Q(committee__name__icontains=search_q)
                | Q(student_profile__organization__name_ar__icontains=search_q)
            )
            if search_q.isdigit() and len(search_q) <= 9:
                num_val = int(search_q)
                if 0 <= num_val <= 2_147_483_647:
                    q_filter |= Q(envelope_serial=num_val) | Q(global_serial=num_val)
            regs = regs.filter(q_filter)

        page_regs, pagination, _ = self._paginate_queryset(
            regs,
            request,
            default_page_size=10,
            max_page_size=200,
            unpaginated_limit=None,
        )

        exam = env.exam
        env_center_name = (
            env.exam_center.name_ar if env.exam_center
            else (env.organization.name_ar if env.organization else '-')
        )
        env_center_code = (
            env.exam_center.code if env.exam_center and env.exam_center.code
            else (str(env.organization_id) if env.organization_id else '')
        )
        env_gov_name = env.governorate.name_ar if env.governorate else '-'
        env_dir_name = env.directorate.name_ar if env.directorate else '-'
        exam_code_base = exam.uniqueCode or str(exam.id)

        students = []
        for r in page_regs:
            p = r.student_profile
            v_code = r.examVersion.versionCode if r.examVersion else 'A'
            seat = str(r.seatNumber or '').strip()
            secret = str(r.secretNumber or '').strip()
            center_name = (r.exam_center.name_ar if r.exam_center else None) or env_center_name
            center_code = (r.exam_center.code if r.exam_center and r.exam_center.code else None) or env_center_code
            students.append({
                'id': r.id,
                'envelope_serial': r.envelope_serial,
                'global_serial': r.global_serial,
                'seatNumber': seat,
                'secretNumber': secret,
                'studentName': p.name_ar if p else '-',
                'academicNumber': p.academic_number if p else '-',
                'studentPhoto': p.student_image.url if p and getattr(p, 'student_image', None) else None,
                'versionId': r.examVersion_id,
                'versionCode': v_code,
                'modelSequence': getattr(r.examVersion, 'sequence_order', 1) if r.examVersion else 1,
                'committeeName': r.committee.name if r.committee else '-',
                'schoolName': p.organization.name_ar if p and p.organization else '-',
                'examCenterName': center_name,
                'examCenterCode': center_code,
                'governorateName': env_gov_name,
                'directorateName': env_dir_name,
                'envelopeNumber': env.envelope_number,
                'totalEnvelopesInCenter': env.total_envelopes_in_center,
                'envelopeCode': env.envelope_code,
                'barcodeValue': f"EXAM_{exam.id}_VER_{v_code}_SEAT_{seat}",
                'qrValue': f"{exam_code_base}|{v_code}|{seat}",
                'is_printed': r.is_printed,
            })

        return Response({
            'success': True,
            'envelope': serialize_envelope(env),
            'sheetOrder': sheet_order,
            'results': students,
            'students': students,
            'pagination': pagination,
        })

    @action(detail=True, methods=['post'], url_path='vector-pdf')
    def vector_pdf(self, request, pk=None):
        """
        Render envelope HTML/CSS into a fast, crisp Vector PDF via server-side Playwright/Chromium.
        Returns application/pdf bytes directly (cached by SHA-256 hash).
        """
        from urllib.parse import quote
        from django.http import HttpResponse
        from exams.services.envelope_vector_pdf import render_html_to_vector_pdf

        if not ExamPrintEnvelope.objects.filter(pk=pk, is_deleted=False).exists():
            return Response({'success': False, 'message': 'المظروف غير موجود'}, status=status.HTTP_404_NOT_FOUND)

        body_html = request.data.get('html') or ''
        templates = request.data.get('templates')
        roster = request.data.get('roster')
        extra_css = request.data.get('extra_css') or ''
        title = request.data.get('title') or f'envelope_{pk}'
        filename = (request.data.get('filename') or f'envelope_{pk}.pdf').strip()
        if not filename.lower().endswith('.pdf'):
            filename += '.pdf'
        width_mm = request.data.get('width_mm')
        height_mm = request.data.get('height_mm')
        try:
            w_val = float(width_mm) if width_mm else None
            h_val = float(height_mm) if height_mm else None
        except (ValueError, TypeError):
            w_val = h_val = None

        try:
            if templates and roster:
                from exams.services.envelope_template_stamper import assemble_envelope_html_from_templates
                body_html = assemble_envelope_html_from_templates(
                    templates=templates,
                    roster=roster,
                    report_start_html=request.data.get('report_start_html') or '',
                    report_end_html=request.data.get('report_end_html') or '',
                )
            pdf_bytes = render_html_to_vector_pdf(
                body_html=body_html,
                extra_css=extra_css,
                title=title,
                width_mm=w_val,
                height_mm=h_val,
            )
        except ValueError as exc:
            return Response({'success': False, 'message': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        except RuntimeError as exc:
            return Response({'success': False, 'message': str(exc)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)

        resp = HttpResponse(pdf_bytes, content_type='application/pdf')
        encoded_name = quote(filename)
        resp['Content-Disposition'] = f"inline; filename=\"envelope_{pk}.pdf\"; filename*=UTF-8''{encoded_name}"
        resp['X-PDF-Engine'] = 'playwright-vector'
        return resp

    @action(detail=True, methods=['post'], url_path='mark-printed')
    def mark_printed(self, request, pk=None):
        """
        Records explicit operator confirmation for one or all 3 print tracks
        (questions, omr_sheets, label). Envelope transitions to PRINTED only
        when all 3 tracks are confirmed (or document_type='all').
        """
        try:
            env = ExamPrintEnvelope.objects.get(pk=pk, is_deleted=False)
        except ExamPrintEnvelope.DoesNotExist:
            return Response({'success': False, 'message': 'المظروف غير موجود'}, status=status.HTTP_404_NOT_FOUND)

        doc_stream = (request.data.get('document_type') or 'all').strip().lower()
        now = timezone.now()
        user = request.user if request.user.is_authenticated else None

        stream_labels = {
            'questions': 'أوراق الأسئلة',
            'omr': 'أوراق التظليل (OMR)',
            'omr_sheets': 'أوراق التظليل (OMR)',
            'label': 'ملصق غلاف المظروف',
            'envelope_label': 'ملصق غلاف المظروف',
            'all': 'جميع مسارات المظروف (الأسئلة + OMR + الليبل)',
            'combined': 'أوراق الأسئلة وأوراق التظليل (OMR)',
        }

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

            all_tracks_done = env.questions_printed and env.omr_printed and env.label_printed
            protected_statuses = (
                ExamPrintEnvelope.Status.VERIFIED_SEALED,
                ExamPrintEnvelope.Status.DISPATCHED,
                ExamPrintEnvelope.Status.RECEIVED_FOR_GRADING,
                ExamPrintEnvelope.Status.SCANNING,
                ExamPrintEnvelope.Status.SCANNED,
            )
            if env.status not in protected_statuses:
                env.status = ExamPrintEnvelope.Status.PRINTED if all_tracks_done else ExamPrintEnvelope.Status.PRINTING
            env.save()

            if env.omr_printed or env.questions_printed:
                batch_tag = request.data.get('batch_id') or env.envelope_code
                StudentExamRegistration.objects.filter(envelope=env, is_deleted=False).update(
                    is_printed=True,
                    printed_at=now,
                    print_batch=batch_tag,
                )

        from omr.services.envelope_receipt_service import sync_print_order_from_envelopes
        order_sync = sync_print_order_from_envelopes(env.exam)

        lbl = stream_labels.get(doc_stream, 'المظروف')
        return Response({
            'success': True,
            'message': f'تم تأكيد وتوثيق طباعة {lbl} للمظروف {env.envelope_code} بنجاح.',
            'allTracksCompleted': env.questions_printed and env.omr_printed and env.label_printed,
            'printOrderSync': order_sync,
            'envelope': serialize_envelope(env),
        })

    @action(detail=True, methods=['post'], url_path='mark-sealed')
    def mark_sealed(self, request, pk=None):
        """
        Marks an envelope as verified & sealed (ready for center dispatch).
        Enforces 3-track verification (questions + OMR + label) unless force=True.
        """
        try:
            env = ExamPrintEnvelope.objects.get(pk=pk, is_deleted=False)
        except ExamPrintEnvelope.DoesNotExist:
            return Response({'success': False, 'message': 'المظروف غير موجود'}, status=status.HTTP_404_NOT_FOUND)

        force = bool(request.data.get('force', False))
        missing = []
        if not env.questions_printed:
            missing.append('أوراق الأسئلة')
        if not env.omr_printed:
            missing.append('أوراق التظليل (OMR)')
        if not env.label_printed:
            missing.append('ملصق غلاف المظروف')

        if missing and not force:
            return Response(
                {
                    'success': False,
                    'missingTracks': missing,
                    'message': f"لا يمكن اعتماد التغليف والختم للمظروف {env.envelope_code} قبل تأكيد طباعة: {'، '.join(missing)}.",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        env.status = ExamPrintEnvelope.Status.VERIFIED_SEALED
        env.sealed_at = timezone.now()
        env.sealed_by = request.user if request.user.is_authenticated else None
        env.save(update_fields=['status', 'sealed_at', 'sealed_by'])
        from omr.services.envelope_receipt_service import sync_print_order_from_envelopes
        order_sync = sync_print_order_from_envelopes(env.exam)
        return Response({
            'success': True,
            'message': f'تم اعتماد تغليف وختم المظروف {env.envelope_code} بنجاح.',
            'printOrderSync': order_sync,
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
