import math
from collections import Counter, OrderedDict
from django.db import transaction
from django.utils import timezone

from exams.models.ExamPrintEnvelope import ExamPrintEnvelope
from exams.models.PrintSettingsProfile import PrintSettingsProfile
from exams.models.StudentExamRegistration import StudentExamRegistration
from exams.services.exam_registration_service import _natural_sort_key


def get_or_create_default_print_profile(user=None):
    """Returns the system default PrintSettingsProfile, creating one on first use."""
    profile = PrintSettingsProfile.objects.filter(
        exam__isnull=True, is_default=True, is_deleted=False
    ).first()
    if profile:
        return profile

    profile = PrintSettingsProfile.objects.filter(
        exam__isnull=True, is_deleted=False
    ).order_by('id').first()
    if profile:
        profile.is_default = True
        profile.save(update_fields=['is_default'])
        return profile

    return PrintSettingsProfile.objects.create(
        name='إعداد المطبعة السرية الافتراضي (110 ورقة / مظروف)',
        description='الإعداد القياسي الرسمي: سعة 110 ورقة لكل مظروف مع إيقاف الطباعة عند نهاية كل مركز امتحاني وتوليد ملصقات المظاريف وكشوف التسليم.',
        scope_mode=PrintSettingsProfile.ScopeMode.ALL,
        is_default=True,
        packing_strategy=PrintSettingsProfile.PackingStrategy.FIXED_CAPACITY,
        envelope_capacity=110,
        envelope_cover_timing=PrintSettingsProfile.EnvelopeCoverTiming.AFTER_EACH_ENVELOPE,
        center_boundary_mode=PrintSettingsProfile.CenterBoundaryMode.PAUSE_AT_EACH_CENTER,
        remainder_policy=PrintSettingsProfile.RemainderPolicy.SEPARATE_ENVELOPE,
        remainder_merge_threshold=10,
        reserve_mode=PrintSettingsProfile.ReserveMode.FIXED_PER_ENVELOPE,
        reserve_value=2,
        reserve_counted_inside_capacity=False,
        envelope_numbering_mode=PrintSettingsProfile.EnvelopeNumberingMode.PER_CENTER,
        sheet_order=PrintSettingsProfile.SheetOrder.ASCENDING,
        question_paper_layout=PrintSettingsProfile.QuestionPaperLayout.A3_TWO_COL,
        export_dpi=600,
        personalize_question_paper=True,
        show_watermark=True,
        show_question_qr=True,
        omr_sheet_size='A5',
        show_student_photo=True,
        show_attendance_bubbles=True,
        document_bundling_mode=PrintSettingsProfile.DocumentBundlingMode.SEPARATE_STREAMS,
        include_envelope_label=True,
        envelope_label_size='A3_COVER',
        include_separator_sheet=True,
        include_center_manifest=True,
        require_reprint_reason=True,
        mark_reprinted_sheets=True,
        created_by=user,
    )


def resolve_effective_print_profile(exam, profile_id=None, user=None):
    """
    Resolves the active PrintSettingsProfile for an exam in priority order:
    1. Explicit profile_id passed in request
    2. Exam-specific override (exam.print_settings_override)
    3. Default global profile matching exam.creation_mode
    4. System global default profile
    """
    if profile_id:
        p = PrintSettingsProfile.objects.filter(pk=profile_id, is_deleted=False).first()
        if p:
            return p

    override = PrintSettingsProfile.objects.filter(exam=exam, is_deleted=False).first()
    if override:
        return override

    mode = getattr(exam, 'creation_mode', 'bank_generated') or 'bank_generated'
    scoped_default = PrintSettingsProfile.objects.filter(
        exam__isnull=True, scope_mode=mode, is_default=True, is_deleted=False
    ).first()
    if scoped_default:
        return scoped_default

    global_all_default = PrintSettingsProfile.objects.filter(
        exam__isnull=True,
        scope_mode=PrintSettingsProfile.ScopeMode.ALL,
        is_default=True,
        is_deleted=False,
    ).first()
    if global_all_default:
        return global_all_default

    scoped_any = PrintSettingsProfile.objects.filter(
        exam__isnull=True,
        scope_mode__in=[mode, PrintSettingsProfile.ScopeMode.ALL],
        is_deleted=False,
    ).order_by('-is_default', '-id').first()
    if scoped_any:
        return scoped_any

    return get_or_create_default_print_profile(user=user)


def _split_bucket_into_chunks(items, capacity, remainder_policy, merge_threshold):
    """Deterministically splits a list of student registrations into envelope chunks."""
    n = len(items)
    if n == 0:
        return []
    cap = max(1, int(capacity or 1))
    if n <= cap:
        return [items]

    if remainder_policy == PrintSettingsProfile.RemainderPolicy.BALANCED_SPLIT:
        num_chunks = math.ceil(n / cap)
        base, extra = divmod(n, num_chunks)
        chunks = []
        cursor = 0
        for i in range(num_chunks):
            size = base + (1 if i < extra else 0)
            chunks.append(items[cursor:cursor + size])
            cursor += size
        return chunks

    chunks = [items[i:i + cap] for i in range(0, n, cap)]
    if (
        remainder_policy == PrintSettingsProfile.RemainderPolicy.MERGE_IF_SMALL
        and len(chunks) >= 2
        and len(chunks[-1]) <= max(0, int(merge_threshold or 0))
    ):
        chunks[-2] = chunks[-2] + chunks[-1]
        chunks.pop()
    return chunks


def _compute_reserve_count(students_count, profile, is_last_in_center=False):
    mode = profile.reserve_mode
    val = int(profile.reserve_value or 0)
    if mode == PrintSettingsProfile.ReserveMode.NONE or val <= 0:
        return 0
    if mode == PrintSettingsProfile.ReserveMode.FIXED_PER_ENVELOPE:
        return val
    if mode == PrintSettingsProfile.ReserveMode.PERCENT_PER_ENVELOPE:
        return max(1, math.ceil((students_count * val) / 100.0))
    if mode == PrintSettingsProfile.ReserveMode.FIXED_PER_CENTER:
        return val if is_last_in_center else 0
    return 0


def _reg_sort_key(reg):
    center = reg.exam_center
    profile = reg.student_profile
    committee = reg.committee

    gov_id = (
        (center.governorate_id if center and center.governorate_id else None)
        or (getattr(profile.directorate, 'fk_governorate_id', None) if profile and profile.directorate else None)
        or 0
    )
    dir_id = (
        (center.directorate_id if center and center.directorate_id else None)
        or (profile.directorate_id if profile else None)
        or 0
    )

    if center is not None:
        hall_key = (0, _natural_sort_key(center.code or center.name_ar), center.id)
    else:
        org_name = profile.organization.name_ar if profile and profile.organization else ''
        hall_key = (1, _natural_sort_key(org_name), profile.organization_id if profile and profile.organization_id else 0)

    if committee is not None:
        comm_key = (0, _natural_sort_key(committee.name), committee.id)
    else:
        comm_key = (1, ((1, ''),), 0)

    return (gov_id, dir_id, hall_key, comm_key, _natural_sort_key(reg.seatNumber), reg.id)


def _extract_geo_info(reg):
    center = reg.exam_center
    profile = reg.student_profile
    gov = (
        center.governorate if center and getattr(center, 'governorate', None)
        else (profile.directorate.fk_governorate if profile and profile.directorate and getattr(profile.directorate, 'fk_governorate', None) else None)
    )
    dir_obj = (
        center.directorate if center and getattr(center, 'directorate', None)
        else (profile.directorate if profile and profile.directorate else None)
    )
    org = profile.organization if profile and profile.organization else None
    return gov, dir_obj, center, org


def plan_or_generate_envelopes(exam, profile=None, user=None, dry_run=False, force=False):
    """
    Plans (dry_run=True) or persists (dry_run=False) the full Ministry envelope distribution
    for an approved, seated exam according to the resolved PrintSettingsProfile.
    """
    if profile is None:
        profile = resolve_effective_print_profile(exam, user=user)

    regs = list(
        StudentExamRegistration.objects.filter(
            examVersion__exam=exam,
            is_deleted=False,
        ).select_related(
            'exam_center',
            'exam_center__governorate',
            'exam_center__directorate',
            'committee',
            'student_profile',
            'student_profile__organization',
            'student_profile__directorate',
            'student_profile__directorate__fk_governorate',
            'examVersion',
        ).defer('is_printed', 'printed_at', 'print_batch')
    )

    if not regs:
        return {
            'success': False,
            'message': 'لا يوجد طلاب مسكّنون على هذا الاختبار لتوليد المظاريف. يرجى اعتماد وتسكين الاختبار أولاً.',
            'envelopes': [],
            'summary': {},
        }

    # Check if envelopes already printed when regenerating
    if not dry_run and not force:
        locked_exists = ExamPrintEnvelope.objects.filter(
            exam=exam,
            is_deleted=False,
            status__in=[
                ExamPrintEnvelope.Status.PRINTING,
                ExamPrintEnvelope.Status.PRINTED,
                ExamPrintEnvelope.Status.VERIFIED_SEALED,
                ExamPrintEnvelope.Status.DISPATCHED,
            ],
        ).exists()
        if locked_exists:
            return {
                'success': False,
                'message': 'توجد مظاريف مطبوعة أو مغلفة بالفعل لهذا الاختبار. استخدم خيار إعادة التوليد الإجباري فقط عند الضرورة.',
                'requires_force': True,
            }

    regs.sort(key=_reg_sort_key)

    # Effective per-envelope student capacity
    raw_cap = max(1, int(profile.envelope_capacity or 110))
    if (
        profile.reserve_counted_inside_capacity
        and profile.reserve_mode == PrintSettingsProfile.ReserveMode.FIXED_PER_ENVELOPE
        and int(profile.reserve_value or 0) < raw_cap
    ):
        effective_cap = max(1, raw_cap - int(profile.reserve_value or 0))
    else:
        effective_cap = raw_cap

    # Group strictly by Center (or School fallback)
    center_groups = OrderedDict()
    for reg in regs:
        gov, dir_obj, center, org = _extract_geo_info(reg)
        if center is not None:
            key = ('center', center.id)
        else:
            key = ('org', org.id if org else 0)
        center_groups.setdefault(key, {
            'gov': gov,
            'dir': dir_obj,
            'center': center,
            'org': org,
            'regs': [],
        })['regs'].append(reg)

    # Build raw envelope specs per center
    planned_specs = []
    gov_counters = Counter()
    global_seq = 0
    global_serial_cursor = 0

    center_group_list = list(center_groups.values())
    for cg_idx, cg in enumerate(center_group_list):
        cg_regs = cg['regs']
        strategy = profile.packing_strategy

        if strategy == PrintSettingsProfile.PackingStrategy.BY_COMMITTEE:
            comm_buckets = OrderedDict()
            for r in cg_regs:
                comm_buckets.setdefault(r.committee_id or 0, []).append(r)
            chunks = list(comm_buckets.values())
        elif strategy == PrintSettingsProfile.PackingStrategy.HYBRID:
            comm_buckets = OrderedDict()
            for r in cg_regs:
                comm_buckets.setdefault(r.committee_id or 0, []).append(r)
            chunks = []
            for bucket in comm_buckets.values():
                chunks.extend(
                    _split_bucket_into_chunks(
                        bucket, effective_cap, profile.remainder_policy, profile.remainder_merge_threshold
                    )
                )
        else:
            # FIXED_CAPACITY (e.g. 110 sheets per envelope inside each Exam Center)
            chunks = _split_bucket_into_chunks(
                cg_regs, effective_cap, profile.remainder_policy, profile.remainder_merge_threshold
            )

        total_in_center = len(chunks)
        gov = cg['gov']
        dir_obj = cg['dir']
        center = cg['center']
        org = cg['org']
        center_code_token = center.code if center and center.code else (f"SCH{org.id}" if org else "GEN")

        next_cg = center_group_list[cg_idx + 1] if cg_idx + 1 < len(center_group_list) else None
        is_last_in_directorate = (
            next_cg is None
            or ((next_cg['dir'].id if next_cg['dir'] else 0) != (dir_obj.id if dir_obj else 0))
        )

        for local_idx, chunk in enumerate(chunks, start=1):
            global_seq += 1
            gov_id_key = gov.id if gov else 0
            gov_counters[gov_id_key] += 1

            if profile.envelope_numbering_mode == PrintSettingsProfile.EnvelopeNumberingMode.GLOBAL:
                env_num = global_seq
            elif profile.envelope_numbering_mode == PrintSettingsProfile.EnvelopeNumberingMode.PER_GOVERNORATE:
                env_num = gov_counters[gov_id_key]
            else:
                env_num = local_idx

            is_last_in_center = (local_idx == total_in_center)
            reserve_count = _compute_reserve_count(len(chunk), profile, is_last_in_center=is_last_in_center)

            serial_from = global_serial_cursor + 1
            serial_to = global_serial_cursor + len(chunk)
            global_serial_cursor = serial_to

            models_counter = OrderedDict()
            committees_seen = []
            schools_seen = []
            single_comm_id = chunk[0].committee_id if chunk else None
            all_same_comm = True

            for r in chunk:
                vcode = r.examVersion.versionCode if r.examVersion else '-'
                models_counter[vcode] = models_counter.get(vcode, 0) + 1
                if r.committee_id != single_comm_id:
                    all_same_comm = False
                if r.committee and r.committee.name not in committees_seen:
                    committees_seen.append(r.committee.name)
                if r.student_profile and r.student_profile.organization:
                    sname = r.student_profile.organization.name_ar
                    if sname and sname not in schools_seen:
                        schools_seen.append(sname)

            # Determine pause checkpoint per user's explicit rule (center & envelope pause)
            boundary_mode = profile.center_boundary_mode
            pause_after = False
            pause_reason = ''
            if boundary_mode == PrintSettingsProfile.CenterBoundaryMode.PAUSE_AT_EACH_ENVELOPE:
                pause_after = True
                pause_reason = (
                    'نهاية المركز الامتحاني والمظروف — مراجعة وتغليف قبل المتابعة'
                    if is_last_in_center
                    else 'نهاية المظروف — إيقاف مؤقت للتغليف قبل المظروف التالي'
                )
            elif boundary_mode == PrintSettingsProfile.CenterBoundaryMode.PAUSE_AT_EACH_CENTER and is_last_in_center:
                pause_after = True
                pause_reason = 'نهاية المركز الامتحاني — إيقاف الطباعة وتغليف المركز قبل الانتقال للمركز التالي'
            elif boundary_mode == PrintSettingsProfile.CenterBoundaryMode.PAUSE_AT_EACH_DIRECTORATE and is_last_in_center and is_last_in_directorate:
                pause_after = True
                pause_reason = 'نهاية مكتب المديرية — إيقاف الطباعة قبل الانتقال للمديرية التالية'

            stream = (
                ExamPrintEnvelope.DocumentStream.COMBINED
                if profile.document_bundling_mode == PrintSettingsProfile.DocumentBundlingMode.INTERLEAVED_PER_ENVELOPE
                else ExamPrintEnvelope.DocumentStream.OMR_SHEETS
            )

            env_code = f"ENV-{exam.id}-{center_code_token}-{str(env_num).zfill(2)}"
            planned_specs.append({
                'gov': gov,
                'dir': dir_obj,
                'center': center,
                'org': org,
                'committee_id': single_comm_id if all_same_comm else None,
                'envelope_number': env_num,
                'total_envelopes_in_center': total_in_center,
                'global_sequence': global_seq,
                'envelope_code': env_code,
                'document_stream': stream,
                'seat_from': chunk[0].seatNumber if chunk else '',
                'seat_to': chunk[-1].seatNumber if chunk else '',
                'serial_from': serial_from,
                'serial_to': serial_to,
                'students_count': len(chunk),
                'reserve_count': reserve_count,
                'total_sheets': len(chunk) + reserve_count,
                'models_summary': dict(models_counter),
                'committees_summary': committees_seen,
                'schools_summary': schools_seen,
                'pause_after_print': pause_after,
                'pause_reason': pause_reason,
                'regs': chunk,
            })

    total_students = sum(s['students_count'] for s in planned_specs)
    total_reserve = sum(s['reserve_count'] for s in planned_specs)
    total_pauses = sum(1 for s in planned_specs if s['pause_after_print'])

    summary = {
        'examId': exam.id,
        'examTitle': exam.title,
        'profileId': profile.id,
        'profileName': profile.name,
        'envelopeCapacity': profile.envelope_capacity,
        'packingStrategy': profile.packing_strategy,
        'centerBoundaryMode': profile.center_boundary_mode,
        'envelopeCoverTiming': profile.envelope_cover_timing,
        'sheetOrder': profile.sheet_order,
        'totalEnvelopes': len(planned_specs),
        'totalCenters': len(center_group_list),
        'totalStudents': total_students,
        'totalReserveSheets': total_reserve,
        'totalSheets': total_students + total_reserve,
        'pauseCheckpointsCount': total_pauses,
    }

    if dry_run:
        preview_rows = [
            {
                'envelope_number': s['envelope_number'],
                'total_envelopes_in_center': s['total_envelopes_in_center'],
                'global_sequence': s['global_sequence'],
                'envelope_code': s['envelope_code'],
                'governorateName': s['gov'].name_ar if s['gov'] else 'غير محدد',
                'directorateName': s['dir'].name_ar if s['dir'] else 'غير محدد',
                'examCenterCode': s['center'].code if s['center'] else '',
                'examCenterName': s['center'].name_ar if s['center'] else (s['org'].name_ar if s['org'] else 'غير محدد'),
                'seat_from': s['seat_from'],
                'seat_to': s['seat_to'],
                'serial_from': s['serial_from'],
                'serial_to': s['serial_to'],
                'students_count': s['students_count'],
                'reserve_count': s['reserve_count'],
                'total_sheets': s['total_sheets'],
                'models_summary': s['models_summary'],
                'committees_summary': s['committees_summary'],
                'schools_summary': s['schools_summary'],
                'pause_after_print': s['pause_after_print'],
                'pause_reason': s['pause_reason'],
                'status': ExamPrintEnvelope.Status.PLANNED,
            }
            for s in planned_specs
        ]
        return {
            'success': True,
            'dry_run': True,
            'summary': summary,
            'envelopes': preview_rows,
        }

    # Persist atomically
    with transaction.atomic():
        # Clear old envelopes cleanly
        StudentExamRegistration.objects.filter(
            examVersion__exam=exam, is_deleted=False
        ).update(envelope=None, envelope_serial=None, global_serial=None)
        ExamPrintEnvelope.objects.filter(exam=exam, is_deleted=False).update(is_deleted=True)

        print_order = getattr(exam, 'omr_print_order', None)
        created_envelopes = []
        regs_to_update = []

        for s in planned_specs:
            env = ExamPrintEnvelope.objects.create(
                exam=exam,
                print_order=print_order if print_order and not getattr(print_order, 'is_deleted', False) else None,
                settings_profile=profile,
                governorate=s['gov'],
                directorate=s['dir'],
                exam_center=s['center'],
                committee_id=s['committee_id'],
                organization=s['org'] if s['center'] is None else None,
                envelope_number=s['envelope_number'],
                total_envelopes_in_center=s['total_envelopes_in_center'],
                global_sequence=s['global_sequence'],
                envelope_code=s['envelope_code'],
                document_stream=s['document_stream'],
                seat_from=s['seat_from'],
                seat_to=s['seat_to'],
                serial_from=s['serial_from'],
                serial_to=s['serial_to'],
                students_count=s['students_count'],
                reserve_count=s['reserve_count'],
                total_sheets=s['total_sheets'],
                models_summary=s['models_summary'],
                committees_summary=s['committees_summary'],
                schools_summary=s['schools_summary'],
                pause_after_print=s['pause_after_print'],
                pause_reason=s['pause_reason'],
                status=ExamPrintEnvelope.Status.PLANNED,
            )
            created_envelopes.append(env)

            for local_serial, r in enumerate(s['regs'], start=1):
                r.envelope = env
                r.envelope_serial = local_serial
                r.global_serial = s['serial_from'] + local_serial - 1
                regs_to_update.append(r)

        if regs_to_update:
            StudentExamRegistration.objects.bulk_update(
                regs_to_update,
                ['envelope', 'envelope_serial', 'global_serial'],
                batch_size=1000,
            )

    return {
        'success': True,
        'dry_run': False,
        'message': (
            f"تم توليد واعتماد ({len(created_envelopes)}) مظروفاً عبر ({len(center_group_list)}) مركزاً "
            f"بإجمالي ({total_students}) ورقة أساسية + ({total_reserve}) ورقة احتياط بنجاح."
        ),
        'summary': summary,
        'envelopesCount': len(created_envelopes),
    }


def serialize_envelope(env):
    """Consistent serializer dict for ExamPrintEnvelope across all screens."""
    center = env.exam_center
    org = env.organization
    return {
        'id': env.id,
        'exam_id': env.exam_id,
        'envelope_number': env.envelope_number,
        'total_envelopes_in_center': env.total_envelopes_in_center,
        'global_sequence': env.global_sequence,
        'envelope_code': env.envelope_code,
        'document_stream': env.document_stream,
        'governorate_id': env.governorate_id,
        'governorateName': env.governorate.name_ar if env.governorate else 'غير محدد',
        'directorate_id': env.directorate_id,
        'directorateName': env.directorate.name_ar if env.directorate else 'غير محدد',
        'exam_center_id': env.exam_center_id,
        'examCenterCode': center.code if center else '',
        'examCenterName': center.name_ar if center else (org.name_ar if org else 'غير محدد'),
        'committee_id': env.committee_id,
        'committeeName': env.committee.name if env.committee else '',
        'seat_from': env.seat_from,
        'seat_to': env.seat_to,
        'serial_from': env.serial_from,
        'serial_to': env.serial_to,
        'students_count': env.students_count,
        'reserve_count': env.reserve_count,
        'total_sheets': env.total_sheets,
        'models_summary': env.models_summary or {},
        'committees_summary': env.committees_summary or [],
        'schools_summary': env.schools_summary or [],
        'pause_after_print': env.pause_after_print,
        'pause_reason': env.pause_reason,
        'status': env.status,
        'status_display': env.get_status_display(),
        'print_count': env.print_count,
        'questions_printed': env.questions_printed,
        'omr_printed': env.omr_printed,
        'label_printed': env.label_printed,
        'printed_at': env.printed_at.isoformat() if env.printed_at else None,
        'sealed_at': env.sealed_at.isoformat() if env.sealed_at else None,
    }
