"""Idempotent seeder for Yemeni school references, grading systems, committees & schedules."""
from __future__ import annotations

from datetime import date, time, timedelta
from typing import Any, Dict

from OpenSoftCoreV41.common.models.Branch import Organization
from academic.choices.school_choices import ApprovalStatusChoice, GradeCategoryChoice
from academic.models import (
    AcademicYear,
    Estimate,
    ExamCenter,
    ExamCommittee,
    Religion,
    SchoolDistribution,
    SchoolExamPeriod,
    SchoolMarksDistributionPlan,
    SchoolMarksSystem,
    SchoolResultApproval,
    SchoolSection,
    SchoolTypeOfGrade,
    SpecialCaseType,
    StudentClassification,
    UniversitySemester,
)
from academic.services.schools.curriculum_seed_service import seed_school_curriculum
from exams.models.ExamSchedule import ExamSchedule


def _ensure_current_year() -> AcademicYear:
    year = (
        AcademicYear.objects.filter(id=5, is_deleted=False).first()
        or AcademicYear.objects.filter(is_current=True, is_deleted=False).first()
    )
    if year:
        return year
    year, _ = AcademicYear.objects.update_or_create(
        hijri_year='1447',
        defaults={
            'gregorian_year': '2025-2026',
            'is_active': True, 'is_current': True, 'is_closed': False,
        },
    )
    return year


def _seed_reference_tables() -> Dict[str, Any]:
    religions = {}
    for code, ar, en in [('ISL', 'مسلم', 'Muslim'), ('OTH', 'غير مسلم', 'Non-Muslim')]:
        obj, _ = Religion.objects.update_or_create(
            name_ar=ar,
            defaults={'name_en': en, 'code': code, 'is_active': True, 'is_deleted': False},
        )
        religions[code] = obj

    estimates = {}
    for ar, en, dmin, dmax in [
        ('ممتاز', 'Excellent', 90, 100),
        ('جيد جداً', 'Very Good', 80, 89),
        ('جيد', 'Good', 65, 79),
        ('مقبول', 'Acceptable', 50, 64),
        ('ضعيف', 'Weak', 0, 49),
    ]:
        obj, _ = Estimate.objects.update_or_create(
            name_ar=ar,
            defaults={'name_en': en, 'degree_min': dmin, 'degree_max': dmax, 'is_active': True, 'is_deleted': False},
        )
        estimates[ar] = obj

    classifications = {}
    for name, color, desc in [
        ('منتظم', '#2563EB', 'طالب منتظم في الدوام المدرسي'),
        ('متفوق', '#10B981', 'طالب متفوق دراسياً'),
        ('ذوي الاحتياجات الخاصة', '#8B5CF6', 'طالب من ذوي الاحتياجات الخاصة'),
        ('منازل', '#F59E0B', 'طالب نظام منازل'),
        ('نازح', '#0EA5E9', 'طالب نازح'),
    ]:
        obj, _ = StudentClassification.objects.update_or_create(
            name=name,
            defaults={'color': color, 'description': desc, 'is_active': True, 'is_deleted': False},
        )
        classifications[name] = obj

    special_case_types = {}
    for order, name in [
        (1, 'حالة مرضية طارئة'),
        (2, 'لجنة خاصة (ذوي احتياجات)'),
        (3, 'ظروف أسرية قاهرة'),
        (4, 'تأجيل بعذر طبي معتمد'),
    ]:
        obj, _ = SpecialCaseType.objects.update_or_create(
            name=name,
            defaults={'order': order, 'is_active': True, 'is_deleted': False},
        )
        special_case_types[name] = obj

    semesters = {}
    for order, ar, en, cur in [
        (1, 'الفصل الدراسي الأول', 'First Semester', True),
        (2, 'الفصل الدراسي الثاني', 'Second Semester', False),
    ]:
        obj, _ = UniversitySemester.objects.update_or_create(
            name_ar=ar,
            defaults={'name_en': en, 'order': order, 'is_current': cur, 'is_active': True, 'is_deleted': False},
        )
        semesters[order] = obj

    return {
        'religions': religions,
        'estimates': estimates,
        'classifications': classifications,
        'special_case_types': special_case_types,
        'semesters': semesters,
    }


def _seed_grading_systems() -> Dict[str, Any]:
    grade_types = {}
    for code, order, ar, en, cat in [
        ('COL', '1', 'محصلة أعمال السنة', 'Coursework', GradeCategoryChoice.COLLECTOR),
        ('FIN', '2', 'الامتحان النهائي', 'Final Exam', GradeCategoryChoice.FINAL_EXAM),
        ('ACT', '3', 'الأنشطة العملية والتطبيقية', 'Practical Activities', GradeCategoryChoice.ADDITIONAL),
    ]:
        obj, _ = SchoolTypeOfGrade.objects.update_or_create(
            name_ar=ar,
            defaults={'name_en': en, 'code': code, 'order': order, 'category': cat, 'is_active': True, 'is_deleted': False},
        )
        grade_types[code] = obj

    systems = {}
    specs = [
        ('SYS_100_30_70', 'نظام 100 درجة (30 محصلة + 70 نهائي)', 2, 100, 50, True, [('COL', 30, 0, 'S1-COL', '1'), ('FIN', 70, 21, 'S1-FIN', '2')]),
        ('SYS_100_20_80', 'نظام 100 درجة (20 محصلة + 80 نهائي)', 2, 100, 50, True, [('COL', 20, 0, 'S2-COL', '1'), ('FIN', 80, 24, 'S2-FIN', '2')]),
        ('SYS_50_10_40', 'نظام 50 درجة (10 محصلة + 40 نهائي)', 2, 50, 25, False, [('COL', 10, 0, 'S3-COL', '1'), ('FIN', 40, 12, 'S3-FIN', '2')]),
    ]
    plans_count = 0
    for key, name, num, max_g, min_g, dbl, plans in specs:
        ms, _ = SchoolMarksSystem.objects.update_or_create(
            name=name,
            defaults={
                'num_number': num, 'max_grade': max_g, 'min_grade': min_g,
                'requires_double_entry': dbl, 'is_active': True, 'is_deleted': False,
            },
        )
        systems[key] = ms
        for gt_code, grade, fail_g, p_code, p_order in plans:
            SchoolMarksDistributionPlan.objects.update_or_create(
                fk_marks_system=ms,
                fk_type_of_grade=grade_types[gt_code],
                defaults={'grade': grade, 'fail_grade': fail_g, 'code': p_code, 'order': p_order, 'is_deleted': False},
            )
            plans_count += 1
    return {'grade_types': grade_types, 'marks_systems': systems, 'plans_count': plans_count}


def seed_academic_setup() -> Dict[str, Any]:
    """Seed all school reference tables, grading systems, curriculum, periods, committees & schedules."""
    year = _ensure_current_year()
    refs = _seed_reference_tables()
    grading = _seed_grading_systems()
    curr = seed_school_curriculum(refs['semesters'], grading['marks_systems'])

    periods = {}
    for code, order, ar, en, t_start, t_end in [
        ('1', 1, 'الفترة الأولى', 'First Period', time(8, 0), time(11, 0)),
        ('2', 2, 'الفترة الثانية', 'Second Period', time(11, 30), time(14, 0)),
    ]:
        p, _ = SchoolExamPeriod.objects.update_or_create(
            academic_year=year,
            code=code,
            defaults={
                'order': order, 'name_ar': ar, 'name_en': en,
                'start_at': t_start, 'end_at': t_end, 'is_active': True, 'is_deleted': False,
            },
        )
        periods[code] = p

    centers = list(ExamCenter.objects.filter(academic_year=year, is_deleted=False).order_by('id'))
    if not centers:
        for idx, org in enumerate(Organization.objects.filter(company_level=50, is_deleted=False).order_by('id')[:2], start=1):
            c, _ = ExamCenter.objects.update_or_create(
                code=f"70{idx}",
                academic_year=year,
                defaults={
                    'name_ar': f"مركز {org.name_ar} الامتحاني", 'organization': org,
                    'governorate': org.fk_governorate, 'directorate': org.fk_directorate,
                    'students_capacity': 120, 'committees_num': 3, 'is_active': True, 'is_deleted': False,
                },
            )
            centers.append(c)

    committees = []
    for center in centers:
        for num in range(1, 4):
            com, _ = ExamCommittee.objects.update_or_create(
                exam_center=center,
                name=f"لجنة {num}",
                defaults={'academic_year': year, 'num_students': 20, 'is_deleted': False},
            )
            committees.append(com)

    target_schools = list(
        Organization.objects.filter(company_level=50, is_deleted=False, id__in=[39, 40, 41, 42, 43, 44]).order_by('id')
    ) or list(Organization.objects.filter(company_level=50, is_deleted=False).order_by('id')[:6])

    for idx, org in enumerate(target_schools):
        if centers:
            SchoolDistribution.objects.update_or_create(
                academic_year=year,
                exam_center=centers[idx % len(centers)],
                organization=org,
                defaults={'students_count': 10, 'is_deleted': False},
            )
        SchoolResultApproval.objects.update_or_create(
            organization=org,
            academic_year=year,
            defaults={
                'school_status': ApprovalStatusChoice.APPROVED,
                'directorate_status': ApprovalStatusChoice.APPROVED,
                'governorate_status': ApprovalStatusChoice.PENDING,
                'ministry_status': ApprovalStatusChoice.PENDING,
                'is_final_approved': False, 'is_deleted': False,
            },
        )

    schedules = []
    start_date = date(2026, 6, 6)
    day_offset = 0
    for ct_key in ('G09_GEN', 'G12_SCI', 'G12_LIT'):
        for (k_ct, _sc), cs in curr['class_subjects'].items():
            if k_ct != ct_key:
                continue
            exam_dt = start_date + timedelta(days=day_offset)
            day_offset += 1
            sched, _ = ExamSchedule.objects.update_or_create(
                class_subject=cs,
                academic_year=year,
                defaults={
                    'name': f"اختبار {cs.school_subject.name_ar} — {cs.class_track}",
                    'date': exam_dt, 'exam_date_label': exam_dt.isoformat(),
                    'duration': 180, 'school_exam_period': periods['1'],
                    'school_subject': cs.school_subject, 'isActive': True, 'is_deleted': False,
                },
            )
            schedules.append(sched)

    sections = list(SchoolSection.objects.filter(is_deleted=False).order_by('order', 'id'))
    return {
        'year': year, 'periods': periods, 'centers': centers, 'committees': committees,
        'target_schools': target_schools, 'schedules': schedules, 'sections': sections,
        **refs, **grading, **curr,
    }
