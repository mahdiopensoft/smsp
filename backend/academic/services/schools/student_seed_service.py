"""Idempotent seeder for realistic Yemeni students and all student-related records."""
from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any, Dict

from django.utils import timezone
from OpenSoftCoreV41.common.models.Country import Country

from academic.choices.common_choices import IdentifyTypeChoice
from academic.choices.school_choices import StudentSubjectStatusChoice
from academic.models import (
    Guardian,
    SchoolClassDocument,
    Student,
    StudentDocument,
    StudentEnrollment,
    StudentSeatAssignment,
    StudentSpecialCaseRecord,
    StudentSubjectEnrollment,
)
from exams.models.SchoolExamAttendance import SchoolExamAttendance
from exams.models.SchoolExamInfraction import SchoolExamInfraction

MALE_FIRST = [
    'أحمد', 'محمد', 'عبدالله', 'يوسف', 'إبراهيم', 'عمر', 'علي', 'خالد', 'طارق', 'مازن',
    'أسامة', 'بلال', 'زياد', 'مروان', 'حسام', 'وليد', 'فهد', 'نبيل', 'صالح', 'أيمن',
    'عمرو', 'معاذ', 'رامي', 'مصعب', 'أنس', 'هشام', 'سالم', 'يحيى', 'بشار', 'سيف',
]
FEMALE_FIRST = [
    'فاطمة', 'عائشة', 'مريم', 'سارة', 'نور', 'آمنة', 'هدى', 'ريم', 'زينب', 'أمل',
    'بلقيس', 'أروى', 'سلمى', 'لينا', 'رغد', 'إسراء', 'ملاك', 'روان', 'شهد', 'غدير',
    'دعاء', 'ندى', 'ياسمين', 'حنين', 'تسنيم', 'صفاء', 'إيمان', 'خديجة', 'بثينة', 'أسماء',
]
FATHER_NAMES = [
    'محمد', 'علي', 'أحمد', 'صالح', 'حسين', 'عبدالله', 'يحيى', 'إبراهيم', 'ناصر', 'سعيد',
    'منصور', 'عبده', 'قاسم', 'مقبل', 'سالم', 'محسن', 'حمود', 'أمين', 'خالد', 'فؤاد',
]
FAMILY_NAMES = [
    'الشامي', 'المتوكل', 'الحميري', 'الزبيري', 'الأغبري', 'المقطري', 'العنسي', 'الوصابي',
    'الشرعبي', 'الحاشدي', 'البكيلي', 'الأهدل', 'السقاف', 'العولقي', 'اليافعي', 'الحضرمي',
    'العبسي', 'الرياشي', 'الصلاحي', 'الجنيد',
]
GUARDIAN_JOBS = ['مهندس', 'معلم', 'طبيب', 'تاجر', 'موظف حكومي', 'محاسب', 'أعمال حرة', 'محامٍ']


def seed_students_and_related(ctx: Dict[str, Any], total_students: int = 60) -> Dict[str, int]:
    """Seed students, guardians, documents, enrollments, seats, subjects, attendance, cases & infractions."""
    year = ctx['year']
    schools = ctx['target_schools']
    centers = ctx['centers']
    committees = ctx['committees']
    sections = ctx['sections']
    class_tracks = ctx['class_tracks']
    class_subjects = ctx['class_subjects']
    schedules = ctx['schedules']
    religions = ctx['religions']
    estimates = ctx['estimates']
    classifications = ctx['classifications']
    special_case_types = ctx['special_case_types']

    yemen = Country.objects.filter(is_deleted=False).order_by('id').first()
    class_docs = list(SchoolClassDocument.objects.filter(is_deleted=False).order_by('order', 'id'))
    track_keys = ['G09_GEN', 'G12_SCI', 'G12_LIT']
    estimate_list = [
        estimates['ممتاز'],
        estimates['جيد جداً'],
        estimates['جيد'],
        estimates['مقبول'],
    ]
    cls_regular = classifications['منتظم']
    cls_honor = classifications['متفوق']
    cls_special = classifications['ذوي الاحتياجات الخاصة']

    sched_by_cs_id = {s.class_subject_id: s for s in schedules if s.class_subject_id}
    male_schools = [s for s in schools if 'بنات' not in (s.name_ar or '')] or schools
    female_schools = [s for s in schools if 'بنات' in (s.name_ar or '') or 'الأهلية' in (s.name_ar or '')] or schools

    counts = {
        'guardians': 0,
        'students': 0,
        'documents': 0,
        'enrollments': 0,
        'seats': 0,
        'subject_enrollments': 0,
        'attendances': 0,
        'special_cases': 0,
        'infractions': 0,
    }

    created_enrollments = []
    created_sse = []

    for idx in range(total_students):
        is_male = idx < (total_students // 2)
        first = MALE_FIRST[idx % len(MALE_FIRST)] if is_male else FEMALE_FIRST[idx % len(FEMALE_FIRST)]
        father = FATHER_NAMES[idx % len(FATHER_NAMES)]
        grand = FATHER_NAMES[(idx + 7) % len(FATHER_NAMES)]
        family = FAMILY_NAMES[idx % len(FAMILY_NAMES)]

        guardian_name = f"{father} {grand} {family}"
        guardian_phone = f"77{1000000 + idx:07d}"
        guardian_id_num = f"0101{200000 + idx:06d}"

        guardian, _ = Guardian.objects.update_or_create(
            identity_number=guardian_id_num,
            defaults={
                'name': guardian_name,
                'identity_type': IdentifyTypeChoice.ID_CARD,
                'phone_number': guardian_phone,
                'home_number': f"01{400000 + idx:06d}",
                'job': GUARDIAN_JOBS[idx % len(GUARDIAN_JOBS)],
                'address': f"صنعاء — حي السبعين — شارع {idx + 1}",
                'is_deleted': False,
            },
        )
        counts['guardians'] += 1

        school_pool = male_schools if is_male else female_schools
        org = school_pool[idx % len(school_pool)]
        ct_key = track_keys[idx % len(track_keys)]
        ct = class_tracks[ct_key]
        center = centers[0] if (is_male and centers) else (centers[-1] if centers else None)
        center_comms = [c for c in committees if center and c.exam_center_id == center.id] or committees
        committee = center_comms[idx % len(center_comms)] if center_comms else None
        section = sections[idx % len(sections)] if sections else None

        acad_num = 14470001 + idx
        student_name = f"{first} {father} {grand} {family}"
        birth_yr = 2011 if ct_key == 'G09_GEN' else 2008
        student, _ = Student.objects.update_or_create(
            academic_number=acad_num,
            defaults={
                'student_id': f"YE-1447-{idx + 1:04d}",
                'name_ar': student_name,
                'name_en': f"Student {idx + 1:03d}",
                'gender': Student.GenderChoices.MALE if is_male else Student.GenderChoices.FEMALE,
                'birthdate': date(birth_yr, (idx % 12) + 1, (idx % 27) + 1),
                'birth_place': 'أمانة العاصمة — صنعاء',
                'religion': religions['ISL'].name_ar,
                'religion_fk': religions['ISL'],
                'guardian': guardian,
                'parent_name': guardian_name,
                'parent_relation': 'الأب',
                'address': guardian.address,
                'phone_number': f"73{2000000 + idx:07d}",
                'home_number': guardian.home_number,
                'country': yemen,
                'nationality': yemen,
                'governorate': org.fk_governorate,
                'directorate': org.fk_directorate,
                'organization': org,
                'exam_center': center,
                'registration_date': year,
                'class_track': ct,
                'is_active': True,
                'is_approved': True,
                'approved_at': timezone.now(),
                'is_deleted': False,
            },
        )
        cls_list = [cls_regular]
        if idx % 5 == 0:
            cls_list.append(cls_honor)
        if idx in (3, 18, 42):
            cls_list.append(cls_special)
        student.classifications.set(cls_list)
        counts['students'] += 1

        # Student documents (linked to 07_school_sections_and_documents)
        for doc_idx, cdoc in enumerate(class_docs):
            StudentDocument.objects.update_or_create(
                student=student,
                class_document=cdoc,
                defaults={
                    'acquired': doc_idx < 3 or (idx % 2 == 0),
                    'issuer': 'مصلحة الأحوال المدنية — أمانة العاصمة' if doc_idx == 0 else org.name_ar,
                    'released_date': date(2025, 9, 10),
                    'is_deleted': False,
                },
            )
            counts['documents'] += 1

        # Annual Enrollment
        enrollment, _ = StudentEnrollment.objects.update_or_create(
            student=student,
            academic_year=year,
            defaults={
                'organization': org,
                'class_track': ct,
                'section': section,
                'estimate': estimate_list[idx % len(estimate_list)],
                'status': True,
                'is_approved': True,
                'study_mode': StudentEnrollment.StudyMode.CONTINUOUS,
                'eligibility_status': StudentEnrollment.EligibilityStatus.PENDING,
                'progress_status': StudentEnrollment.ProgressStatus.REGULAR,
                'is_deleted': False,
            },
        )
        created_enrollments.append((enrollment, ct_key))
        counts['enrollments'] += 1

        # Seat Assignment (Round 1)
        seat, _ = StudentSeatAssignment.objects.update_or_create(
            enrollment=enrollment,
            exam_round=StudentSeatAssignment.ExamRound.FIRST_ROUND,
            is_retake=False,
            defaults={
                'student': student,
                'academic_year': year,
                'exam_center': center,
                'committee': committee,
                'seat_number': str(50001 + idx),
                'secret_number': f"SEC-1447-{idx + 1:04d}",
                'psn': f"PSN{100001 + idx}",
                'issue_date': date(2026, 5, 15),
                'is_approved': True,
                'is_withheld': False,
                'control_source_model': StudentSeatAssignment.SourceModel.SEAT,
                'is_deleted': False,
            },
        )
        counts['seats'] += 1

        # Subject Enrollments & Exam Attendance
        for (k_ct, _sc), cs in class_subjects.items():
            if k_ct != ct_key:
                continue
            sse, _ = StudentSubjectEnrollment.objects.update_or_create(
                enrollment=enrollment,
                class_subject=cs,
                is_retake=False,
                defaults={
                    'student': student,
                    'academic_year': year,
                    'estimate': estimate_list[idx % len(estimate_list)],
                    'status': StudentSubjectStatusChoice.REGULAR,
                    'is_pass': True,
                    'control_source_model': StudentSubjectEnrollment.SourceModel.STUDENT_SUBJECT,
                    'is_deleted': False,
                },
            )
            created_sse.append(sse)
            counts['subject_enrollments'] += 1

            sched = sched_by_cs_id.get(cs.id)
            if sched:
                is_present = not (idx % 20 == 19)
                SchoolExamAttendance.objects.update_or_create(
                    seat_assignment=seat,
                    exam_schedule=sched,
                    defaults={
                        'student': student,
                        'academic_year': year,
                        'is_attendance': is_present,
                        'notes': None if is_present else 'غائب بعذر مسجل',
                        'is_deleted': False,
                    },
                )
                counts['attendances'] += 1

    # Sample Special Cases (3 students)
    sct_values = list(special_case_types.values())
    for i, (enr, _ctk) in enumerate(created_enrollments[:3]):
        StudentSpecialCaseRecord.objects.update_or_create(
            enrollment=enr,
            case_type=sct_values[i % len(sct_values)],
            class_subject=None,
            defaults={
                'student': enr.student,
                'academic_year': year,
                'case_date': date(2026, 6, 5),
                'approved_by': 'لجنة النظام والمراقبة — أمانة العاصمة',
                'notes': 'تم اعتماد الحالة الخاصة بموجب محضر رسمي.',
                'is_deleted': False,
            },
        )
        counts['special_cases'] += 1

    # Sample Exam Infractions (2 records)
    for i, sse in enumerate(created_sse[:2]):
        SchoolExamInfraction.objects.update_or_create(
            student_subject_enrollment=sse,
            decision_number=f"DEC-1447-00{i + 1}",
            defaults={
                'student': sse.student,
                'academic_year': year,
                'type': SchoolExamInfraction.InfractionType.PHONE_USE if i == 0 else SchoolExamInfraction.InfractionType.DISORDER,
                'description': 'ضبط مخالفة داخل اللجنة الامتحانية وتوثيقها بمحضر رسمي.',
                'status': SchoolExamInfraction.InfractionStatus.APPROVED,
                'decision_date': date(2026, 6, 12),
                'sanction_type': SchoolExamInfraction.SanctionType.WRITTEN_WARNING,
                'deducted_marks': Decimal('0.00'),
                'is_enforced': True,
                'enforced_at': timezone.make_aware(datetime(2026, 6, 12, 13, 30, 0)),
                'is_deleted': False,
            },
        )
        counts['infractions'] += 1

    return counts
