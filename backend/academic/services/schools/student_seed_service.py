"""Idempotent seeder for realistic Yemeni students and all student-related records."""
from __future__ import annotations

from datetime import date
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
    StudentSubjectEnrollment,
)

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
    """Seed students, guardians, documents, enrollments, seats & subject enrollments."""
    year = ctx['year']
    schools = ctx['target_schools']
    centers = ctx['centers']
    committees = ctx['committees']
    class_tracks = ctx['class_tracks']
    class_subjects = ctx['class_subjects']

    yemen = Country.objects.filter(is_deleted=False).order_by('id').first()
    class_docs = list(SchoolClassDocument.objects.filter(is_deleted=False).order_by('order', 'id'))
    track_keys = ['G09_GEN', 'G12_SCI', 'G12_LIT']

    male_schools = [s for s in schools if 'بنات' not in (s.name_ar or '')] or schools
    female_schools = [s for s in schools if 'بنات' in (s.name_ar or '') or 'الأهلية' in (s.name_ar or '')] or schools

    counts = {
        'guardians': 0,
        'students': 0,
        'documents': 0,
        'enrollments': 0,
        'seats': 0,
        'subject_enrollments': 0,
    }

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
                'religion': 'مسلم',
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
                'status': True,
                'is_approved': True,
                'study_mode': StudentEnrollment.StudyMode.CONTINUOUS,
                'eligibility_status': StudentEnrollment.EligibilityStatus.PENDING,
                'progress_status': StudentEnrollment.ProgressStatus.REGULAR,
                'is_deleted': False,
            },
        )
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

        # Subject Enrollments
        for (k_ct, _sc), cs in class_subjects.items():
            if k_ct != ct_key:
                continue
            StudentSubjectEnrollment.objects.update_or_create(
                enrollment=enrollment,
                class_subject=cs,
                is_retake=False,
                defaults={
                    'student': student,
                    'academic_year': year,
                    'status': StudentSubjectStatusChoice.REGULAR,
                    'is_pass': True,
                    'control_source_model': StudentSubjectEnrollment.SourceModel.STUDENT_SUBJECT,
                    'is_deleted': False,
                },
            )
            counts['subject_enrollments'] += 1

    return counts
