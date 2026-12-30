"""Comprehensive automated verification tests for the 14 hardened Academic & School Setup screens.

Runs every case inside rolled-back DB transactions so the live database remains untouched.
"""
from __future__ import annotations

from datetime import date, time, timedelta
from io import BytesIO
import os
from pathlib import Path
import sys

BACKEND_DIR = str(Path(__file__).resolve().parents[2])
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django

django.setup()

from django.apps import apps
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import transaction
import openpyxl
from rest_framework.exceptions import ValidationError as DRFValidationError
from rest_framework.test import APIClient

Governorate = apps.get_model("common", "Governorate")
Directorate = apps.get_model("common", "Directorate")
Organization = apps.get_model("common", "Organization")
from academic.models.common.AcademicYear import AcademicYear
from academic.models.common.Student import Student
from academic.models.schools.ExamCenter import ExamCenter
from academic.models.schools.ExamCommittee import ExamCommittee
from academic.models.schools.SchoolClassSubject import SchoolClassSubject
from academic.models.schools.SchoolClassTrack import SchoolClassTrack
from academic.models.schools.SchoolExamPeriod import SchoolExamPeriod
from academic.models.schools.SchoolLesson import SchoolLesson
from academic.models.schools.SchoolLevel import SchoolLevel
from academic.models.schools.SchoolMarksDistributionPlan import SchoolMarksDistributionPlan
from academic.models.schools.SchoolMarksSystem import SchoolMarksSystem
from academic.models.schools.SchoolSubject import SchoolSubject
from academic.models.schools.SchoolTrack import SchoolTrack
from academic.models.schools.SchoolTypeOfGrade import SchoolTypeOfGrade
from academic.models.schools.SchoolUnit import SchoolUnit
from academic.models.universities.UniversitySemester import UniversitySemester
from academic.serializers.common.AcademicYear import AcademicYearSerializer
from academic.serializers.common.Student import StudentSerializer
from academic.serializers.schools.ExamCenter import ExamCenterSerializer
from academic.serializers.schools.ExamCommittee import ExamCommitteeSerializer
from academic.serializers.schools.SchoolClassSubject import SchoolClassSubjectSerializer
from academic.serializers.schools.SchoolClassTrack import SchoolClassTrackSerializer
from academic.serializers.schools.SchoolExamPeriod import SchoolExamPeriodSerializer
from academic.serializers.schools.SchoolLesson import SchoolLessonSerializer
from academic.serializers.schools.SchoolLevel import SchoolLevelSerializer
from academic.serializers.schools.SchoolMarksDistributionPlan import SchoolMarksDistributionPlanSerializer
from academic.serializers.schools.SchoolMarksSystem import SchoolMarksSystemSerializer
from academic.serializers.schools.SchoolSubject import SchoolSubjectSerializer
from academic.serializers.schools.SchoolTrack import SchoolTrackSerializer
from academic.serializers.schools.SchoolTypeOfGrade import SchoolTypeOfGradeSerializer
from academic.serializers.schools.SchoolUnit import SchoolUnitSerializer
from academic.serializers.universities.UniversitySemester import UniversitySemesterSerializer
from academic.services.schools.class_subject_service import ClassSubjectBulkError, bulk_save_class_subjects
from academic.services.schools.marks_system_service import (
    MarksDistributionValidationError,
    import_type_of_grades_from_excel,
    save_distribution_plans,
)
from academic.services.schools.student_approval_service import apply_student_quick_update


def _get_client():
    User = get_user_model()
    user = User.objects.filter(is_superuser=True, is_active=True).first() or User.objects.filter(is_active=True).first()
    assert user is not None, "No active user found for API tests"
    client = APIClient()
    client.force_authenticate(user=user)
    return client, user


def test_1_academic_year():
    client, _ = _get_client()
    # Mismatched Hijri <-> Gregorian must fail
    s_bad = AcademicYearSerializer(data={"hijri_year": "1446-1447", "gregorian_year": "2010-2011", "is_current": False})
    assert not s_bad.is_valid(), "Hijri-Gregorian mismatch should fail"

    # Century rollover 1499-00 -> 1499-1500 (~2077-2078) must succeed
    s_roll = AcademicYearSerializer(data={"hijri_year": "1499-00", "gregorian_year": "2077-2078", "is_current": False, "is_closed": False})
    assert s_roll.is_valid(), f"Century rollover should pass: {s_roll.errors}"
    assert s_roll.validated_data["hijri_year"] == "1499-1500"

    # Current + closed must fail
    s_cc = AcademicYearSerializer(data={"hijri_year": "1498-1499", "gregorian_year": "2076-2077", "is_current": True, "is_closed": True})
    assert not s_cc.is_valid(), "is_current & is_closed should fail"

    # Guard: cannot delete current active year via API
    cur = AcademicYear.objects.filter(is_current=True, is_deleted=False).first()
    if cur:
        resp = client.delete(f"/api/academic/academic-years/{cur.id}/")
        assert resp.status_code == 400, f"Deleting current year must return 400, got {resp.status_code}"


def test_2_student_and_quick_update():
    _, user = _get_client()
    govs = list(Governorate.objects.all()[:2])
    assert len(govs) >= 1
    org = Organization.objects.filter(is_deleted=False).first()

    # 2-word Arabic name must fail
    s_short = StudentSerializer(data={"name_ar": "أحمد محمد", "gender": 1, "school": org.id if org else None})
    assert not s_short.is_valid() and "name_ar" in s_short.errors, f"2-word name should fail: {s_short.errors}"

    # Future birthdate, invalid phone, read-only is_approved must be blocked/ignored
    s_bad = StudentSerializer(data={
        "name_ar": "أحمد محمد علي صالح",
        "gender": 1,
        "birthdate": (date.today() + timedelta(days=5)).isoformat(),
        "phone_number": "123",
        "is_approved": True,
    })
    assert not s_bad.is_valid() and "birthdate" in s_bad.errors and "phone_number" in s_bad.errors

    # Valid 4-word Arabic student creates cleanly and ignores is_approved=True
    s_ok = StudentSerializer(data={
        "name_ar": "أحمد محمد علي صالح",
        "name_en": "Ahmed Mohammed Ali",
        "gender": 1,
        "birthdate": "2010-05-01",
        "phone_number": "+967771234567",
        "is_approved": True,
        "governorate": govs[0].id,
    })
    assert s_ok.is_valid(), f"Valid 4-word student failed: {s_ok.errors}"
    stu = s_ok.save()
    assert stu.is_approved is False, "is_approved must be read-only"

    # Quick update rejects 3-word name & bad gender & future doc date
    for bad_payload in (
        {"name_ar": "أحمد محمد علي"},
        {"gender": 9},
        {"phone_number": "abc"},
        {"document_released_date": (date.today() + timedelta(days=2)).isoformat()},
    ):
        failed = False
        try:
            apply_student_quick_update(stu, bad_payload, files={})
        except (DRFValidationError, ValueError):
            failed = True
        assert failed, f"Quick update should reject {bad_payload}"

    # Quick update persists fk_governorate cleanly
    if len(govs) >= 2:
        apply_student_quick_update(stu, {"fk_governorate": govs[1].id, "name_ar": "خالد سعيد حسن ناصر"}, files={})
        stu.refresh_from_db()
        assert stu.governorate_id == govs[1].id and stu.name_ar == "خالد سعيد حسن ناصر"


def test_3_levels_tracks_classtracks_subjects():
    # SchoolLevel
    assert not SchoolLevelSerializer(data={"name_ar": "12345", "order": 990}).is_valid()
    assert not SchoolLevelSerializer(data={"name_ar": "صف اختباري مؤقت", "code": "BAD CODE", "order": 990}).is_valid()
    assert not SchoolLevelSerializer(data={"name_ar": "صف اختباري مؤقت", "name_en": "عربي", "order": 990}).is_valid()
    assert not SchoolLevelSerializer(data={"name_ar": "صف اختباري مؤقت", "note": "س" * 251, "order": 990}).is_valid()
    s_lvl = SchoolLevelSerializer(data={"name_ar": "صف اختباري تجريبي", "code": "LVL-T99", "order": 991, "is_active": True})
    assert s_lvl.is_valid(), s_lvl.errors
    lvl = s_lvl.save()

    # SchoolTrack
    assert not SchoolTrackSerializer(data={"name_ar": "123", "code": "TRK-99"}).is_valid()
    assert not SchoolTrackSerializer(data={"name_ar": "مسار تجريبي", "code": "TRK 99"}).is_valid()
    s_trk = SchoolTrackSerializer(data={"name_ar": "مسار تجريبي جديد", "name_en": "", "code": "TRK-T99", "is_active": True})
    assert s_trk.is_valid(), s_trk.errors
    trk = s_trk.save()
    assert trk.name_en is None

    # SchoolClassTrack: default + inactive blocked
    s_ct_bad = SchoolClassTrackSerializer(data={"level": lvl.id, "track": trk.id, "is_default": True, "is_active": False})
    assert not s_ct_bad.is_valid() and "is_default" in s_ct_bad.errors
    s_ct_ok = SchoolClassTrackSerializer(data={"level": lvl.id, "track": trk.id, "is_default": True, "is_active": True})
    assert s_ct_ok.is_valid(), s_ct_ok.errors
    ct = s_ct_ok.save()

    # SchoolSubject
    assert not SchoolSubjectSerializer(data={"name_ar": "999", "subject_code": "SUB-99"}).is_valid()
    assert not SchoolSubjectSerializer(data={"name_ar": "مادة تجريبية", "subject_code": "X" * 21}).is_valid()
    assert not SchoolSubjectSerializer(data={"name_ar": "مادة تجريبية", "subject_order": 0}).is_valid()
    s_sub = SchoolSubjectSerializer(data={"name_ar": "مادة تجريبية خاصة", "subject_code": "SUB-T99", "subject_order": 991})
    assert s_sub.is_valid(), s_sub.errors
    sub = s_sub.save()
    return ct, sub


def test_4_grade_types_mark_systems_class_subjects(ct, sub):
    client, _ = _get_client()
    # SchoolTypeOfGrade
    assert not SchoolTypeOfGradeSerializer(data={"name_ar": "درجة تجريبية", "order": "abc"}).is_valid()
    assert not SchoolTypeOfGradeSerializer(data={"name_ar": "درجة تجريبية", "code": "BAD CODE"}).is_valid()
    s_gt1 = SchoolTypeOfGradeSerializer(data={"name_ar": "بند تجريبي أول", "code": "GT-T1", "order": "1", "category": 1})
    s_gt2 = SchoolTypeOfGradeSerializer(data={"name_ar": "بند تجريبي ثاني", "code": "GT-T2", "order": "2", "category": 2})
    assert s_gt1.is_valid() and s_gt2.is_valid(), (s_gt1.errors, s_gt2.errors)
    gt1, gt2 = s_gt1.save(), s_gt2.save()

    # Excel import rejects unknown category instead of silent coercion
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["code", "name_ar", "category", "order"])
    ws.append(["GT-BADCAT", "بند تصنيف خاطئ", "not_a_category", "1"])
    buf = BytesIO()
    wb.save(buf)
    buf.seek(0)
    f = SimpleUploadedFile("bad_cat.xlsx", buf.read(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    res = import_type_of_grades_from_excel(f)
    assert res["errors_count"] == 1 and res["created_count"] == 0, f"Invalid category must fail row: {res}"

    # SchoolMarksSystem + DistributionPlan
    assert not SchoolMarksSystemSerializer(data={"name": "نظام فاشل", "max_grade": 50, "min_grade": 50, "num_number": 1}).is_valid()
    s_ms = SchoolMarksSystemSerializer(data={"name": "نظام تجريبي مئة", "max_grade": 100, "min_grade": 50, "num_number": 2})
    assert s_ms.is_valid(), s_ms.errors
    ms = s_ms.save()

    # Float in save_distribution_plans must be rejected
    float_failed = False
    try:
        save_distribution_plans(ms, [
            {"fk_type_of_grade": gt1.id, "grade": 30.5, "fail_grade": 15, "code": "P1", "order": "1"},
            {"fk_type_of_grade": gt2.id, "grade": 70, "fail_grade": 35, "code": "P2", "order": "2"},
        ])
    except MarksDistributionValidationError:
        float_failed = True
    assert float_failed, "Float grade in distribution plan should fail"

    # Valid save
    saved_plans = save_distribution_plans(ms, [
        {"fk_type_of_grade": gt1.id, "grade": 30, "fail_grade": 15, "code": "P1", "order": "1"},
        {"fk_type_of_grade": gt2.id, "grade": 70, "fail_grade": 35, "code": "P2", "order": "2"},
    ])
    assert len(saved_plans) == 2

    # Editing SchoolMarksSystem with existing plans MUST BE ALLOWED with a warning!
    upd = client.patch(f"/api/academic/school-marks-systems/{ms.id}/", {"max_grade": 120}, format="json")
    assert upd.status_code == 200, f"Edit with existing plans must be allowed (200), got {upd.status_code}: {upd.data}"
    assert upd.data.get("warning"), f"Expected warning on edit with plans: {upd.data}"

    # Single-record plan serializer validation
    assert not SchoolMarksDistributionPlanSerializer(data={"fk_marks_system": ms.id, "fk_type_of_grade": gt1.id, "grade": 20, "fail_grade": 25}).is_valid()

    # SchoolClassSubject serializer & bulk_save
    assert not SchoolClassSubjectSerializer(data={"class_track": ct.id, "school_subject": sub.id, "min_score": 50, "max_score": 50}).is_valid()
    for bad_item in (
        {"is_assigned": True, "school_subject_id": sub.id, "min_score": 50, "max_score": 50, "priority_weight": 1},
        {"is_assigned": True, "school_subject_id": sub.id, "min_score": 20, "max_score": 50, "priority_weight": 0},
        {"is_assigned": True, "school_subject_id": sub.id, "min_score": 20, "max_score": 501, "priority_weight": 1},
        {"is_assigned": True, "school_subject_id": sub.id, "min_score": 20, "max_score": 50, "note": "ن" * 251},
        {"is_assigned": True, "school_subject_id": sub.id, "min_score": 20, "max_score": 50, "marks_system_id": 99999999},
    ):
        failed = False
        try:
            bulk_save_class_subjects(ct, [bad_item])
        except ClassSubjectBulkError:
            failed = True
        assert failed, f"bulk_save must reject {bad_item}"

    bulk_save_class_subjects(ct, [{"is_assigned": True, "school_subject_id": sub.id, "min_score": 49, "max_score": 100, "priority_weight": 2}])
    cs = SchoolClassSubject.objects.get(class_track=ct, school_subject=sub, is_deleted=False)
    return cs


def test_5_semesters_units_lessons_periods_centers(ct, sub, cs):
    # UniversitySemester: current + inactive blocked; atomic swap succeeds
    assert not UniversitySemesterSerializer(data={"name_ar": "فصل تجريبي معطل", "is_current": True, "is_active": False}).is_valid()
    s_sem = UniversitySemesterSerializer(data={"name_ar": "فصل اختباري تجريبي", "is_current": True, "is_active": True})
    assert s_sem.is_valid(), s_sem.errors
    sem = s_sem.save()
    assert UniversitySemester.objects.filter(is_current=True, is_deleted=False).count() == 1

    # SchoolUnit: orphan blocked, name_en="" normalized to None with zero 500, scoped order starts at 1
    assert not SchoolUnitSerializer(data={"name_ar": "وحدة يتيمة بدون مادة"}).is_valid()
    u1_s = SchoolUnitSerializer(data={"class_track": ct.id, "school_subject": sub.id, "semester": sem.id, "name_ar": "الوحدة التجريبية الأولى", "name_en": ""})
    assert u1_s.is_valid(), u1_s.errors
    u1 = u1_s.save()
    assert u1.order == 1 and u1.name_en is None, f"Expected scoped order=1 & name_en=None, got {u1.order}, {u1.name_en!r}"

    u2_s = SchoolUnitSerializer(data={"class_track": ct.id, "school_subject": sub.id, "semester": sem.id, "name_ar": "الوحدة التجريبية الثانية", "name_en": ""})
    assert u2_s.is_valid(), u2_s.errors
    u2 = u2_s.save()
    assert u2.order == 2 and u2.name_en is None

    # SchoolLesson: subject mismatch blocked, duplicate (unit, name_ar) blocked
    other_sub = SchoolSubject.objects.filter(is_deleted=False).exclude(id=sub.id).first()
    if other_sub:
        assert not SchoolLessonSerializer(data={"unit": u1.id, "school_subject": other_sub.id, "name_ar": "درس غير متطابق"}).is_valid()
    l1_s = SchoolLessonSerializer(data={"unit": u1.id, "name_ar": "الدرس التجريبي الأول", "name_en": ""})
    assert l1_s.is_valid(), l1_s.errors
    l1 = l1_s.save()
    assert l1.school_subject_id == sub.id and l1.name_en is None
    assert not SchoolLessonSerializer(data={"unit": u1.id, "name_ar": "الدرس التجريبي الأول"}).is_valid()

    # SchoolExamPeriod: duration < 15m, start >= end, overlap, chronological order
    yr = AcademicYear.objects.create(hijri_year="1495-1496", gregorian_year="2073-2074", is_current=False, is_closed=False)
    assert not SchoolExamPeriodSerializer(data={"academic_year": yr.id, "period": 1, "start_at": "08:00", "end_at": "08:10"}).is_valid()
    assert not SchoolExamPeriodSerializer(data={"academic_year": yr.id, "period": 1, "start_at": "10:00", "end_at": "09:00"}).is_valid()
    p1_s = SchoolExamPeriodSerializer(data={"academic_year": yr.id, "period": 1, "start_at": "08:00", "end_at": "10:00"})
    assert p1_s.is_valid(), p1_s.errors
    p1 = p1_s.save()
    assert not SchoolExamPeriodSerializer(data={"academic_year": yr.id, "period": 2, "start_at": "09:30", "end_at": "11:30"}).is_valid()
    assert not SchoolExamPeriodSerializer(data={"academic_year": yr.id, "period": 2, "start_at": "06:00", "end_at": "07:30"}).is_valid()
    assert not SchoolExamPeriodSerializer(instance=p1, data={"academic_year": None}, partial=True).is_valid()

    # ExamCenter & ExamCommittee
    org = Organization.objects.filter(is_deleted=False).first()
    assert org is not None
    assert not ExamCenterSerializer(data={"code": "CTR-T1", "organization": org.id, "academic_year": yr.id, "students_capacity": -5}).is_valid()
    assert not ExamCenterSerializer(data={"code": "CTR-T1", "organization": org.id, "academic_year": yr.id, "use_reserve_capacity": True, "reserve_capacity": 0}).is_valid()
    assert not ExamCenterSerializer(data={"code": "CTR T1", "organization": org.id, "academic_year": yr.id}).is_valid()
    assert not ExamCenterSerializer(data={"code": "CTR-T1", "organization": org.id, "academic_year": yr.id, "manager_name": "مدير 123"}).is_valid()

    ec_s = ExamCenterSerializer(data={
        "code": "CTR-T99",
        "name_ar": "مركز اختباري تجريبي",
        "organization": org.id,
        "academic_year": yr.id,
        "manager_name": "محمد أحمد علي",
        "students_capacity": 300,
        "reserve_capacity": 50,
        "use_reserve_capacity": True,
        "committees_num": 10,
    })
    assert ec_s.is_valid(), ec_s.errors
    ec = ec_s.save()

    assert not ExamCommitteeSerializer(data={"exam_center": ec.id, "name": "   ", "num_students": 20}).is_valid()
    assert not ExamCommitteeSerializer(data={"exam_center": ec.id, "name": "لجنة 1", "num_students": -1}).is_valid()
    assert not ExamCommitteeSerializer(data={"exam_center": ec.id, "name": "لجنة 1", "num_students": 5001}).is_valid()
    cm_s = ExamCommitteeSerializer(data={"exam_center": ec.id, "name": "لجنة تجريبية 1", "num_students": 25})
    assert cm_s.is_valid(), cm_s.errors
    cm_s.save()
    assert not ExamCommitteeSerializer(data={"exam_center": ec.id, "name": "لجنة تجريبية 1", "num_students": 25}).is_valid()


def main():
    with transaction.atomic():
        test_1_academic_year()
        print("PASS 1/5: AcademicYear validation")
        test_2_student_and_quick_update()
        print("PASS 2/5: Student & QuickUpdate validation")
        ct, sub = test_3_levels_tracks_classtracks_subjects()
        print("PASS 3/5: Levels, Tracks, ClassTracks, Subjects validation")
        cs = test_4_grade_types_mark_systems_class_subjects(ct, sub)
        print("PASS 4/5: GradeTypes, MarkSystems (edit+warning), DistributionPlans, ClassSubjects validation")
        test_5_semesters_units_lessons_periods_centers(ct, sub, cs)
        print("PASS 5/5: Semesters, Units, Lessons, ExamPeriods, ExamCenters, ExamCommittees validation")
        transaction.set_rollback(True)
    print("ALL 14-SCREEN VALIDATION TESTS PASSED (rolled back cleanly).")


if __name__ == "__main__":
    main()
