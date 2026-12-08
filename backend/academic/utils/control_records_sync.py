from datetime import date, datetime
from decimal import Decimal
from django.db import transaction
from academic.choices.school_choices import (
    ApprovalStatusChoice,
    InfractionSanctionTypeChoice,
    InfractionStatusChoice,
    InfractionTypeChoice,
    StudentSubjectStatusChoice,
)
from academic.models.common.Student import Student
from academic.models.schools.SchoolClassSubject import SchoolClassSubject
from academic.models.schools.SchoolResultApproval import SchoolResultApproval
from academic.models.schools.SpecialCaseType import SpecialCaseType
from academic.models.schools.StudentEnrollment import StudentEnrollment
from academic.models.schools.StudentInfractionRecord import StudentInfractionRecord
from academic.models.schools.StudentSeatAssignment import StudentSeatAssignment
from academic.models.schools.StudentSpecialCaseRecord import StudentSpecialCaseRecord
from academic.models.schools.StudentSubjectEnrollment import StudentSubjectEnrollment
from academic.utils.exam_period_sync import resolve_academic_year, resolve_school_exam_period
from academic.utils.school_class_subject_sync import resolve_school_class_subject
from academic.utils.school_level_sync import (
    _clean_optional_str,
    _parse_bool,
    _parse_optional_int,
    normalize_level_name,
)
from OpenSoftCoreV41.common.models.Branch import Organization
from exams.models.ExamSchedule import ExamSchedule
from exams.models.SchoolExamAttendance import SchoolExamAttendance


def _parse_optional_date(value):
    if value is None or value == '':
        return None
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    if isinstance(value, datetime):
        return value.date()
    text = str(value).strip()
    if not text:
        return None
    for fmt in ('%Y-%m-%d', '%Y/%m/%d', '%d-%m-%Y', '%d/%m/%Y'):
        try:
            return datetime.strptime(text[:10], fmt).date()
        except ValueError:
            continue
    return None


def _parse_optional_decimal(value):
    if value is None or value == '':
        return None
    try:
        return Decimal(str(value))
    except Exception:
        return None


def _resolve_enrollment(payload: dict):
    enr_val = payload.get('enrollment') or payload.get('fk_student_class') or payload.get('student_enrollment')
    if isinstance(enr_val, StudentEnrollment):
        return enr_val
    enr_id = _parse_optional_int(enr_val)
    if enr_id is not None:
        found = StudentEnrollment.objects.filter(id=enr_id, is_deleted=False).first()
        if found is not None:
            return found

    enr_cid = _parse_optional_int(payload.get('enrollment_control_id') or payload.get('fk_student_class_control_id'))
    if enr_cid is not None:
        found = StudentEnrollment.objects.filter(control_id=enr_cid, is_deleted=False).first()
        if found is not None:
            return found

    # Fallback by (student, academic_year)
    student_obj = None
    st_cid = _parse_optional_int(payload.get('student_control_id'))
    if st_cid is not None:
        student_obj = Student.objects.filter(control_id=st_cid, is_deleted=False).first()
    if student_obj is None and payload.get('student_academic_number'):
        acc = _parse_optional_int(payload.get('student_academic_number'))
        if acc is not None:
            student_obj = Student.objects.filter(academic_number=acc, is_deleted=False).first()
    if student_obj is None and payload.get('student'):
        sid = _parse_optional_int(payload.get('student'))
        if sid is not None:
            student_obj = Student.objects.filter(id=sid, is_deleted=False).first()

    year_obj = resolve_academic_year(
        academic_year=payload.get('academic_year') or payload.get('fk_year'),
        year_control_id=payload.get('year_control_id'),
        gregorian_year=payload.get('gregorian_year'),
    )
    if student_obj is not None:
        qs = StudentEnrollment.objects.filter(student_id=student_obj.id, is_deleted=False)
        if year_obj is not None:
            match = qs.filter(academic_year_id=year_obj.id).first()
            if match is not None:
                return match
        return qs.order_by('-academic_year_id', '-id').first()
    return None


def _resolve_class_subject_from_payload(payload: dict):
    cs_val = payload.get('class_subject') or payload.get('fk_class_subject')
    if isinstance(cs_val, SchoolClassSubject):
        return cs_val
    cs_id = _parse_optional_int(cs_val)
    if cs_id is not None:
        found = SchoolClassSubject.objects.filter(id=cs_id, is_deleted=False).first()
        if found is not None:
            return found
    found, _ = resolve_school_class_subject(
        control_id=payload.get('class_subject_control_id') or payload.get('fk_class_subject_control_id') or cs_id,
        class_track_control_id=payload.get('class_track_control_id'),
        class_track_key=payload.get('class_track_key'),
        level_control_id=payload.get('level_control_id'),
        level_code=payload.get('level_code'),
        level_name_ar=payload.get('level_name_ar'),
        track_control_id=payload.get('track_control_id'),
        track_code=payload.get('track_code'),
        track_name_ar=payload.get('track_name_ar'),
        subject_control_id=payload.get('subject_control_id'),
        subject_code=payload.get('subject_code'),
        subject_name_ar=payload.get('subject_name_ar'),
        key=payload.get('class_subject_key'),
        include_inactive=True,
    )
    return found


def upsert_exam_schedule(payload: dict):
    """Idempotent upsert for exams.ExamSchedule from Control MinisterialExamSchedule payloads."""
    if not isinstance(payload, dict):
        raise ValueError("payload must be a dictionary")

    control_id = _parse_optional_int(payload.get('control_id'))
    year_obj = resolve_academic_year(
        academic_year=payload.get('academic_year') if payload.get('academic_year') is not None else payload.get('fk_year'),
        year_control_id=payload.get('year_control_id'),
        gregorian_year=payload.get('gregorian_year'),
    )
    period_obj = None
    raw_period = payload.get('school_exam_period') or payload.get('fk_exam_period')
    if raw_period is not None:
        pid = _parse_optional_int(raw_period)
        if pid:
            from academic.models.schools.SchoolExamPeriod import SchoolExamPeriod
            period_obj = SchoolExamPeriod.objects.filter(id=pid, is_deleted=False).first()
    if period_obj is None and (
        payload.get('exam_period_control_id')
        or payload.get('exam_period_code')
        or payload.get('period')
        or raw_period is not None
    ):
        period_obj, _ = resolve_school_exam_period(
            control_id=payload.get('exam_period_control_id') or _parse_optional_int(raw_period),
            academic_year=year_obj,
            code=payload.get('exam_period_code') or payload.get('period'),
        )

    class_subject_obj = _resolve_class_subject_from_payload(payload)
    raw_date = payload.get('date') if payload.get('date') is not None else payload.get('exam_date')
    parsed_date = _parse_optional_date(raw_date)
    date_label = _clean_optional_str(payload.get('exam_date_label') or raw_date, max_len=30)

    qs = ExamSchedule.objects.filter(is_deleted=False)
    instance = None
    matched_by = None
    if control_id is not None:
        instance = qs.filter(control_id=control_id).first()
        if instance is not None:
            matched_by = 'control_id'
    if instance is None and class_subject_obj is not None and year_obj is not None:
        instance = qs.filter(class_subject_id=class_subject_obj.id, academic_year_id=year_obj.id).first()
        if instance is not None:
            matched_by = 'class_subject_year'

    name = _clean_optional_str(payload.get('name'), max_len=255)
    duration = _parse_optional_int(payload.get('duration'))
    is_active = _parse_bool(payload.get('isActive') if 'isActive' in payload else payload.get('is_active'), default=True)

    with transaction.atomic():
        if instance is None:
            instance = ExamSchedule(
                name=name or '',
                date=parsed_date,
                exam_date_label=date_label,
                duration=duration,
                isActive=is_active,
                academic_year=year_obj,
                school_exam_period=period_obj,
                class_subject=class_subject_obj,
                school_subject=class_subject_obj.school_subject if class_subject_obj else None,
                control_id=control_id,
            )
            instance.full_clean()
            instance.save()
            return instance, True, matched_by

        changed = False
        if control_id is not None and instance.control_id != control_id:
            instance.control_id = control_id
            changed = True
        if year_obj is not None and instance.academic_year_id != year_obj.id:
            instance.academic_year = year_obj
            changed = True
        if period_obj is not None and instance.school_exam_period_id != period_obj.id:
            instance.school_exam_period = period_obj
            changed = True
        if class_subject_obj is not None and instance.class_subject_id != class_subject_obj.id:
            instance.class_subject = class_subject_obj
            instance.school_subject = class_subject_obj.school_subject
            changed = True
        if parsed_date is not None and instance.date != parsed_date:
            instance.date = parsed_date
            changed = True
        if date_label and instance.exam_date_label != date_label:
            instance.exam_date_label = date_label
            changed = True
        if name and instance.name != name:
            instance.name = name
            changed = True
        if duration is not None and instance.duration != duration:
            instance.duration = duration
            changed = True
        if ('isActive' in payload or 'is_active' in payload) and instance.isActive != is_active:
            instance.isActive = is_active
            changed = True

        if changed:
            instance.full_clean()
            instance.save()
        return instance, False, matched_by


def upsert_student_subject_enrollment(payload: dict):
    """Idempotent upsert for StudentSubjectEnrollment (MinisterialStudentSubject / RetakeStudentSubject)."""
    if not isinstance(payload, dict):
        raise ValueError("payload must be a dictionary")

    control_id = _parse_optional_int(payload.get('control_id'))
    is_retake = _parse_bool(payload.get('is_retake'), default=False)
    source_model = payload.get('control_source_model') or (
        StudentSubjectEnrollment.SourceModel.RETAKE_STUDENT_SUBJECT
        if is_retake
        else StudentSubjectEnrollment.SourceModel.STUDENT_SUBJECT
    )
    if source_model == StudentSubjectEnrollment.SourceModel.RETAKE_STUDENT_SUBJECT:
        is_retake = True

    enrollment_obj = _resolve_enrollment(payload)
    class_subject_obj = _resolve_class_subject_from_payload(payload)
    if enrollment_obj is None:
        raise ValueError("تعذر مطابقة قيد الطالب (enrollment) لسجل مادة الطالب")
    if class_subject_obj is None:
        raise ValueError("تعذر مطابقة مادة مسار الصف (class_subject) لسجل مادة الطالب")

    status_val = StudentSubjectStatusChoice.normalize(payload.get('status'))
    is_pass = _parse_bool(payload.get('is_pass'), default=None) if 'is_pass' in payload and payload.get('is_pass') is not None else None
    notes = payload.get('notes')

    qs = StudentSubjectEnrollment.objects.filter(is_deleted=False)
    instance = None
    matched_by = None
    if control_id is not None:
        instance = qs.filter(control_source_model=source_model, control_id=control_id).first()
        if instance is not None:
            matched_by = 'control_id'
    if instance is None:
        instance = qs.filter(
            enrollment_id=enrollment_obj.id,
            class_subject_id=class_subject_obj.id,
            is_retake=is_retake,
        ).first()
        if instance is not None:
            matched_by = 'enrollment_class_subject'

    with transaction.atomic():
        if instance is None:
            instance = StudentSubjectEnrollment(
                enrollment=enrollment_obj,
                student=enrollment_obj.student,
                class_subject=class_subject_obj,
                academic_year=enrollment_obj.academic_year,
                status=status_val,
                is_retake=is_retake,
                is_pass=is_pass,
                notes=notes,
                control_source_model=source_model,
                control_id=control_id,
            )
            instance.full_clean()
            instance.save()
            return instance, True, matched_by

        changed = False
        if control_id is not None and instance.control_id != control_id:
            instance.control_id = control_id
            changed = True
        if instance.status != status_val:
            instance.status = status_val
            changed = True
        if 'is_pass' in payload and instance.is_pass != is_pass:
            instance.is_pass = is_pass
            changed = True
        if 'notes' in payload and instance.notes != notes:
            instance.notes = notes
            changed = True

        if changed:
            instance.full_clean()
            instance.save()
        return instance, False, matched_by


def upsert_special_case_type(payload: dict):
    """Idempotent upsert for SpecialCaseType."""
    if not isinstance(payload, dict):
        raise ValueError("payload must be a dictionary")

    control_id = _parse_optional_int(payload.get('control_id'))
    name = _clean_optional_str(payload.get('name') or payload.get('name_ar'), max_len=150)
    order = _parse_optional_int(payload.get('order')) or 0
    is_active = _parse_bool(payload.get('is_active') if 'is_active' in payload else payload.get('active'), default=True)

    qs = SpecialCaseType.objects.filter(is_deleted=False)
    instance = None
    matched_by = None
    if control_id is not None:
        instance = qs.filter(control_id=control_id).first()
        if instance is not None:
            matched_by = 'control_id'
    if instance is None and name:
        instance = qs.filter(name__iexact=name).first()
        if instance is not None:
            matched_by = 'name'
        else:
            norm = normalize_level_name(name)
            for cand in qs.only('id', 'name'):
                if normalize_level_name(cand.name) == norm:
                    instance = cand
                    matched_by = 'name'
                    break

    with transaction.atomic():
        if instance is None:
            if not name:
                raise ValueError("name مطلوب لإنشاء نوع الحالة الخاصة")
            instance = SpecialCaseType(name=name, order=order, is_active=is_active, control_id=control_id)
            instance.full_clean()
            instance.save()
            return instance, True, matched_by

        changed = False
        if control_id is not None and instance.control_id != control_id:
            instance.control_id = control_id
            changed = True
        if name and instance.name != name:
            instance.name = name
            changed = True
        if 'order' in payload and instance.order != order:
            instance.order = order
            changed = True
        if ('is_active' in payload or 'active' in payload) and instance.is_active != is_active:
            instance.is_active = is_active
            changed = True

        if changed:
            instance.full_clean()
            instance.save()
        return instance, False, matched_by


def upsert_student_special_case(payload: dict):
    """Idempotent upsert for StudentSpecialCaseRecord."""
    if not isinstance(payload, dict):
        raise ValueError("payload must be a dictionary")

    control_id = _parse_optional_int(payload.get('control_id'))
    enrollment_obj = _resolve_enrollment(payload)
    if enrollment_obj is None:
        raise ValueError("تعذر مطابقة قيد الطالب (enrollment) للحالة الخاصة")

    case_type_obj = None
    ct_val = payload.get('case_type') or payload.get('fk_case_type')
    if isinstance(ct_val, SpecialCaseType):
        case_type_obj = ct_val
    elif ct_val is not None:
        ct_id = _parse_optional_int(ct_val)
        if ct_id:
            case_type_obj = SpecialCaseType.objects.filter(id=ct_id, is_deleted=False).first()
    if case_type_obj is None and (payload.get('case_type_control_id') or payload.get('case_type_name') or payload.get('case_type_payload')):
        ct_payload = payload.get('case_type_payload') or {
            'control_id': payload.get('case_type_control_id'),
            'name': payload.get('case_type_name'),
        }
        case_type_obj, _, _ = upsert_special_case_type(ct_payload)
    if case_type_obj is None:
        raise ValueError("تعذر مطابقة نوع الحالة الخاصة (case_type)")

    class_subject_obj = None
    if any(payload.get(k) is not None for k in ('class_subject', 'fk_class_subject', 'class_subject_control_id', 'class_subject_key', 'subject_code')):
        class_subject_obj = _resolve_class_subject_from_payload(payload)

    case_date = _parse_optional_date(payload.get('case_date'))
    approved_by = _clean_optional_str(payload.get('approved_by'), max_len=150)
    action_status = _parse_optional_decimal(payload.get('action_status'))
    notes = payload.get('notes')

    qs = StudentSpecialCaseRecord.objects.filter(is_deleted=False)
    instance = None
    matched_by = None
    if control_id is not None:
        instance = qs.filter(control_id=control_id).first()
        if instance is not None:
            matched_by = 'control_id'
    if instance is None:
        if class_subject_obj is not None:
            instance = qs.filter(
                enrollment_id=enrollment_obj.id,
                case_type_id=case_type_obj.id,
                class_subject_id=class_subject_obj.id,
            ).first()
        else:
            instance = qs.filter(
                enrollment_id=enrollment_obj.id,
                case_type_id=case_type_obj.id,
                class_subject__isnull=True,
            ).first()
        if instance is not None:
            matched_by = 'enrollment_case_type'

    with transaction.atomic():
        if instance is None:
            instance = StudentSpecialCaseRecord(
                enrollment=enrollment_obj,
                student=enrollment_obj.student,
                academic_year=enrollment_obj.academic_year,
                class_subject=class_subject_obj,
                case_type=case_type_obj,
                case_date=case_date,
                approved_by=approved_by,
                action_status=action_status,
                notes=notes,
                control_id=control_id,
            )
            instance.full_clean()
            instance.save()
            return instance, True, matched_by

        changed = False
        if control_id is not None and instance.control_id != control_id:
            instance.control_id = control_id
            changed = True
        if class_subject_obj is not None and instance.class_subject_id != class_subject_obj.id:
            instance.class_subject = class_subject_obj
            changed = True
        if case_date is not None and instance.case_date != case_date:
            instance.case_date = case_date
            changed = True
        if approved_by is not None and instance.approved_by != approved_by:
            instance.approved_by = approved_by
            changed = True
        if action_status is not None and instance.action_status != action_status:
            instance.action_status = action_status
            changed = True
        if 'notes' in payload and instance.notes != notes:
            instance.notes = notes
            changed = True

        if changed:
            instance.full_clean()
            instance.save()
        return instance, False, matched_by


def upsert_student_infraction(payload: dict):
    """Idempotent upsert for StudentInfractionRecord (control.MinisterialExamInfraction)."""
    if not isinstance(payload, dict):
        raise ValueError("payload must be a dictionary")

    control_id = _parse_optional_int(payload.get('control_id'))
    student_subject_obj = None
    ss_val = payload.get('student_subject') or payload.get('fk_student_subject')
    if isinstance(ss_val, StudentSubjectEnrollment):
        student_subject_obj = ss_val
    elif ss_val is not None:
        ssid = _parse_optional_int(ss_val)
        if ssid:
            student_subject_obj = StudentSubjectEnrollment.objects.filter(id=ssid, is_deleted=False).first()
    if student_subject_obj is None and payload.get('student_subject_control_id'):
        scid = _parse_optional_int(payload.get('student_subject_control_id'))
        if scid:
            student_subject_obj = StudentSubjectEnrollment.objects.filter(control_id=scid, is_deleted=False).first()

    enrollment_obj = student_subject_obj.enrollment if student_subject_obj else _resolve_enrollment(payload)
    if enrollment_obj is None:
        raise ValueError("تعذر مطابقة قيد الطالب (enrollment) للمخالفة")

    class_subject_obj = (
        student_subject_obj.class_subject
        if student_subject_obj
        else _resolve_class_subject_from_payload(payload)
    )

    inf_type = _parse_optional_int(payload.get('infraction_type'))
    if inf_type not in InfractionTypeChoice.values:
        inf_type = InfractionTypeChoice.OTHER

    sanction_type = _parse_optional_int(payload.get('sanction_type'))
    if sanction_type not in InfractionSanctionTypeChoice.values:
        sanction_type = None

    status_val = _parse_optional_int(payload.get('status'))
    if status_val not in InfractionStatusChoice.values:
        status_val = InfractionStatusChoice.PENDING

    is_enforced = _parse_bool(payload.get('is_enforced'), default=False)
    decision_number = _clean_optional_str(payload.get('decision_number'), max_len=100)
    decision_date = _parse_optional_date(payload.get('decision_date'))
    deducted_marks = _parse_optional_decimal(payload.get('deducted_marks'))
    description = payload.get('description')

    qs = StudentInfractionRecord.objects.filter(is_deleted=False)
    instance = None
    matched_by = None
    if control_id is not None:
        instance = qs.filter(control_id=control_id).first()
        if instance is not None:
            matched_by = 'control_id'
    if instance is None and decision_number:
        instance = qs.filter(enrollment_id=enrollment_obj.id, decision_number__iexact=decision_number).first()
        if instance is not None:
            matched_by = 'decision_number'

    with transaction.atomic():
        if instance is None:
            instance = StudentInfractionRecord(
                enrollment=enrollment_obj,
                student=enrollment_obj.student,
                academic_year=enrollment_obj.academic_year,
                student_subject=student_subject_obj,
                class_subject=class_subject_obj,
                infraction_type=inf_type,
                sanction_type=sanction_type,
                status=status_val,
                is_enforced=is_enforced,
                decision_number=decision_number,
                decision_date=decision_date,
                deducted_marks=deducted_marks,
                description=description,
                control_id=control_id,
            )
            instance.full_clean()
            instance.save()
            return instance, True, matched_by

        changed = False
        for attr, val in (
            ('control_id', control_id),
            ('student_subject', student_subject_obj),
            ('class_subject', class_subject_obj),
            ('infraction_type', inf_type),
            ('sanction_type', sanction_type),
            ('status', status_val),
            ('decision_number', decision_number),
            ('decision_date', decision_date),
            ('deducted_marks', deducted_marks),
        ):
            if val is not None and getattr(instance, attr) != val:
                setattr(instance, attr, val)
                changed = True
        if 'is_enforced' in payload and instance.is_enforced != is_enforced:
            instance.is_enforced = is_enforced
            changed = True
        if 'description' in payload and instance.description != description:
            instance.description = description
            changed = True

        if changed:
            instance.full_clean()
            instance.save()
        return instance, False, matched_by


def upsert_school_exam_attendance(payload: dict):
    """Idempotent upsert for exams.SchoolExamAttendance (control.ExamStudentAttendance)."""
    if not isinstance(payload, dict):
        raise ValueError("payload must be a dictionary")

    control_id = _parse_optional_int(payload.get('control_id'))
    seat_obj = None
    seat_val = payload.get('seat_assignment') or payload.get('fk_seat_number')
    if isinstance(seat_val, StudentSeatAssignment):
        seat_obj = seat_val
    elif seat_val is not None:
        sid = _parse_optional_int(seat_val)
        if sid:
            seat_obj = StudentSeatAssignment.objects.filter(id=sid, is_deleted=False).first()
    if seat_obj is None and payload.get('seat_control_id'):
        scid = _parse_optional_int(payload.get('seat_control_id'))
        if scid:
            seat_obj = StudentSeatAssignment.objects.filter(control_id=scid, is_deleted=False).first()
    if seat_obj is None and payload.get('seat_number'):
        qs_seat = StudentSeatAssignment.objects.filter(seat_number=str(payload.get('seat_number')).strip(), is_deleted=False)
        year_obj = resolve_academic_year(academic_year=payload.get('academic_year') or payload.get('fk_year'))
        if year_obj is not None:
            qs_seat = qs_seat.filter(academic_year_id=year_obj.id)
        seat_obj = qs_seat.first()

    sched_obj = None
    sched_val = payload.get('exam_schedule') or payload.get('fk_exam_schedule')
    if isinstance(sched_val, ExamSchedule):
        sched_obj = sched_val
    elif sched_val is not None:
        shid = _parse_optional_int(sched_val)
        if shid:
            sched_obj = ExamSchedule.objects.filter(id=shid, is_deleted=False).first()
    if sched_obj is None and payload.get('exam_schedule_control_id'):
        shcid = _parse_optional_int(payload.get('exam_schedule_control_id'))
        if shcid:
            sched_obj = ExamSchedule.objects.filter(control_id=shcid, is_deleted=False).first()

    if seat_obj is None or sched_obj is None:
        raise ValueError("تعذر مطابقة رقم الجلوس أو جدول الامتحان لسجل الحضور")

    is_attendance = _parse_bool(payload.get('is_attendance'), default=False)
    notes = _clean_optional_str(payload.get('notes'), max_len=255)

    qs = SchoolExamAttendance.objects.filter(is_deleted=False)
    instance = None
    matched_by = None
    if control_id is not None:
        instance = qs.filter(control_id=control_id).first()
        if instance is not None:
            matched_by = 'control_id'
    if instance is None:
        instance = qs.filter(seat_assignment_id=seat_obj.id, exam_schedule_id=sched_obj.id).first()
        if instance is not None:
            matched_by = 'seat_schedule'

    with transaction.atomic():
        if instance is None:
            instance = SchoolExamAttendance(
                seat_assignment=seat_obj,
                exam_schedule=sched_obj,
                student=seat_obj.student,
                academic_year=seat_obj.academic_year or sched_obj.academic_year,
                is_attendance=is_attendance,
                notes=notes,
                control_id=control_id,
            )
            instance.full_clean()
            instance.save()
            return instance, True, matched_by

        changed = False
        if control_id is not None and instance.control_id != control_id:
            instance.control_id = control_id
            changed = True
        if instance.is_attendance != is_attendance:
            instance.is_attendance = is_attendance
            changed = True
        if 'notes' in payload and instance.notes != notes:
            instance.notes = notes
            changed = True

        if changed:
            instance.full_clean()
            instance.save()
        return instance, False, matched_by


def upsert_school_result_approval(payload: dict):
    """Idempotent upsert for SchoolResultApproval (control.ResultApproval)."""
    if not isinstance(payload, dict):
        raise ValueError("payload must be a dictionary")

    control_id = _parse_optional_int(payload.get('control_id'))
    org_obj = None
    org_val = payload.get('organization') or payload.get('fk_school')
    if isinstance(org_val, Organization):
        org_obj = org_val
    elif org_val is not None:
        oid = _parse_optional_int(org_val)
        if oid:
            org_obj = Organization.objects.filter(id=oid, is_deleted=False).first()
    if org_obj is None and payload.get('organization_ex_id'):
        try:
            org_obj = Organization.objects.filter(
                ex_id=str(payload.get('organization_ex_id')).strip(),
                is_deleted=False,
            ).first()
        except Exception:
            org_obj = None
    if org_obj is None and payload.get('organization_branch_no'):
        org_obj = Organization.objects.filter(
            branch_no__iexact=str(payload.get('organization_branch_no')).strip(),
            is_deleted=False,
        ).first()
    if org_obj is None and payload.get('organization_control_id'):
        ocid = _parse_optional_int(payload.get('organization_control_id'))
        if ocid and hasattr(Organization, 'control_id'):
            org_obj = Organization.objects.filter(control_id=ocid, is_deleted=False).first()
    if org_obj is None and payload.get('organization_ministry_code') and hasattr(Organization, 'ministry_code'):
        org_obj = Organization.objects.filter(
            ministry_code=str(payload.get('organization_ministry_code')).strip(),
            is_deleted=False,
        ).first()

    year_obj = resolve_academic_year(
        academic_year=payload.get('academic_year') if payload.get('academic_year') is not None else payload.get('fk_year'),
        year_control_id=payload.get('year_control_id'),
        gregorian_year=payload.get('gregorian_year'),
    )
    if org_obj is None or year_obj is None:
        raise ValueError("تعذر مطابقة المدرسة أو السنة الدراسية لسجل الاعتماد")

    def _norm_approval(val, current=ApprovalStatusChoice.PENDING):
        if not val:
            return current
        up = str(val).strip().upper()
        return up if up in ApprovalStatusChoice.values else current

    qs = SchoolResultApproval.objects.filter(is_deleted=False)
    instance = None
    matched_by = None
    if control_id is not None:
        instance = qs.filter(control_id=control_id).first()
        if instance is not None:
            matched_by = 'control_id'
    if instance is None:
        instance = qs.filter(organization_id=org_obj.id, academic_year_id=year_obj.id).first()
        if instance is not None:
            matched_by = 'org_year'

    school_st = _norm_approval(payload.get('school_status'))
    dir_st = _norm_approval(payload.get('directorate_status'))
    gov_st = _norm_approval(payload.get('governorate_status'))
    min_st = _norm_approval(payload.get('ministry_status'))
    is_final = _parse_bool(payload.get('is_final_approved'), default=False)
    rejection_reason = payload.get('rejection_reason')

    with transaction.atomic():
        if instance is None:
            instance = SchoolResultApproval(
                organization=org_obj,
                academic_year=year_obj,
                school_status=school_st,
                directorate_status=dir_st,
                governorate_status=gov_st,
                ministry_status=min_st,
                rejection_reason=rejection_reason,
                is_final_approved=is_final,
                control_id=control_id,
            )
            instance.full_clean()
            instance.save()
            return instance, True, matched_by

        changed = False
        for attr, val in (
            ('control_id', control_id),
            ('school_status', school_st),
            ('directorate_status', dir_st),
            ('governorate_status', gov_st),
            ('ministry_status', min_st),
        ):
            if val is not None and getattr(instance, attr) != val:
                setattr(instance, attr, val)
                changed = True
        if 'rejection_reason' in payload and instance.rejection_reason != rejection_reason:
            instance.rejection_reason = rejection_reason
            changed = True
        if 'is_final_approved' in payload and instance.is_final_approved != is_final:
            instance.is_final_approved = is_final
            changed = True

        if changed:
            instance.full_clean()
            instance.save()
        return instance, False, matched_by
