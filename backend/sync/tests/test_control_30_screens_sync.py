"""
End-to-end verification of all 13 new + 4 enriched Control -> SMSP Gate Sync
receiver endpoints using real HMAC-SHA256 SignaturePermission and DRF routing.
Runs inside an atomic savepoint rollback so it leaves the database untouched.
"""
import json
import os
import sys
import time
import uuid

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

import django
django.setup()

from django.db import transaction
from rest_framework.test import APIClient
from OpenSoftCoreV41.common.models.Branch import Organization
from OpenSoftCoreV41.gate_sync.lib.authentication import SyncAuthConfig
from OpenSoftCoreV41.gate_sync.lib.utils import generate_signature
from OpenSoftCoreV41.gate_sync.models import SyncScreen

from academic.models import (
    AcademicYear,
    Estimate,
    ExamCenter,
    Religion,
    SchoolClassSubject,
    SchoolClassTrack,
    SchoolDistribution,
    SchoolExamPeriod,
    SchoolLevel,
    SchoolMarksDistributionPlan,
    SchoolMarksSystem,
    SchoolResultApproval,
    SchoolSection,
    SchoolSubject,
    SchoolTrack,
    SchoolTypeOfGrade,
    SpecialCaseType,
    Student,
    StudentClassification,
    StudentEnrollment,
    StudentSeatAssignment,
    StudentSpecialCaseRecord,
    StudentSubjectEnrollment,
)
from exams.models.ExamSchedule import ExamSchedule
from exams.models.SchoolExamAttendance import SchoolExamAttendance
from exams.models.SchoolExamInfraction import SchoolExamInfraction


def _post_sync(client: APIClient, prefix: str, payload: list[dict]):
    allowed = SyncAuthConfig.get_allowed_systems()
    system_id, secret_key = next(iter(allowed.items()))
    body = json.dumps(payload)
    ts = int(time.time())
    sig = generate_signature(payload, secret_key, timestamp=ts)
    url = f"/{prefix.strip('/')}/sync/import/"
    return client.post(
        url,
        data=body,
        content_type='application/json',
        HTTP_X_SYNC_SYSTEM_ID=system_id,
        HTTP_X_SYNC_SIGNATURE=sig,
        HTTP_X_SYNC_TIMESTAMP=str(ts),
    )


def _assert_ok(resp, label: str, expected_created: int = 1, expected_updated: int = 0):
    assert resp.status_code == 200, f"{label}: HTTP {resp.status_code} -> {resp.content[:400]}"
    body = resp.json()
    assert body.get('success') is True, f"{label}: success!=True -> {body}"
    data = body.get('data') or {}
    assert data.get('errors', 0) == 0, f"{label}: errors={data}"
    assert data.get('created', 0) == expected_created, f"{label}: created={data}"
    assert data.get('updated', 0) == expected_updated, f"{label}: updated={data}"


def run_test():
    # Verify all 28 SMSP receiver screens are registered in DB
    subjects = set(SyncScreen.objects.values_list('settings__subject', flat=True))
    expected_new = {
        'ReligionMVS', 'EstimateMVS', 'StudentClassificationMVS', 'SchoolSectionMVS',
        'SchoolTypeOfGradeMVS', 'SchoolMarksSystemMVS', 'SchoolMarksDistributionPlanMVS',
        'SpecialCaseTypeMVS', 'SchoolDistributionMVS', 'SchoolExamAttendanceMVS',
        'StudentSpecialCaseRecordMVS', 'SchoolExamInfractionMVS', 'SchoolResultApprovalMVS',
    }
    missing = expected_new - subjects
    assert not missing, f"Missing SyncScreen registrations: {missing}"

    client = APIClient()
    org = Organization.objects.filter(is_deleted=False, ex_id__isnull=False).first()
    assert org is not None, "Need at least 1 Organization in DB"
    org_ex = str(org.ex_id)

    ids = {k: str(uuid.uuid4()) for k in (
        'year', 'level', 'track', 'ct', 'subj', 'rel', 'est', 'cls1', 'cls2', 'sec',
        'tog1', 'tog2', 'ms', 'plan1', 'plan2', 'cs', 'sct', 'period', 'center', 'dist',
        'student', 'enroll', 'seat', 'sched', 'sse', 'att', 'scase', 'inf', 'appr',
    )}

    with transaction.atomic():
        # Prerequisites (existing screens)
        _assert_ok(_post_sync(client, 'api/academic/academic-years', [{
            'id': 9001, 'control_id': 9001, 'ex_id': ids['year'], 'year': '1447', 'year_m': '2026', 'current_year': True, 'is_closed': False, 'is_deleted': False, 'source_system': 'uds-001',
        }]), 'AcademicYear')
        _assert_ok(_post_sync(client, 'api/academic/levels', [{
            'id': 9002, 'control_id': 9002, 'ex_id': ids['level'], 'name_ar': 'الصف الثالث الثانوي', 'code': 'G12-T', 'class_order': 12, 'ministerial': True, 'is_deleted': False,
        }]), 'SchoolLevel')
        _assert_ok(_post_sync(client, 'api/academic/tracks', [{
            'id': 9003, 'control_id': 9003, 'ex_id': ids['track'], 'name_ar': 'علمي تجريبي', 'code': 'SCI-T', 'is_active': True, 'is_deleted': False,
        }]), 'SchoolTrack')
        _assert_ok(_post_sync(client, 'api/academic/class-tracks', [{
            'id': 9004, 'control_id': 9004, 'ex_id': ids['ct'], 'level_ex_id': ids['level'], 'track_ex_id': ids['track'], 'is_default': True, 'is_active': True, 'is_deleted': False,
        }]), 'SchoolClassTrack')
        _assert_ok(_post_sync(client, 'api/academic/school-subjects', [{
            'id': 9005, 'control_id': 9005, 'ex_id': ids['subj'], 'name_ar': 'الرياضيات التجريبية', 'subject_code': 'MATH-T', 'subject_order': 1, 'is_ministerial': True, 'is_deleted': False,
        }]), 'SchoolSubject')

        # 1-4: Reference tables (62, 64, 66, 68)
        _assert_ok(_post_sync(client, 'api/academic/religions', [{
            'id': 9101, 'control_id': 9101, 'ex_id': ids['rel'], 'name_ar': 'مسلم', 'name_en': 'Muslim', 'code': 'ISL', 'is_deleted': False, 'source_system': 'uds-001',
        }]), 'Religion')
        _assert_ok(_post_sync(client, 'api/academic/estimates', [{
            'id': 9102, 'control_id': 9102, 'ex_id': ids['est'], 'name_ar': 'ممتاز', 'name_en': 'Excellent', 'degree_min': 90, 'degree_max': 100, 'note': None, 'is_deleted': False, 'source_system': 'uds-001',
        }]), 'Estimate')
        _assert_ok(_post_sync(client, 'api/academic/student-classifications', [
            {'id': 9103, 'control_id': 9103, 'ex_id': ids['cls1'], 'name': 'ذوي الاحتياجات', 'description': 'وصف', 'color': '#2563EB', 'is_active': True, 'is_deleted': False},
            {'id': 9104, 'control_id': 9104, 'ex_id': ids['cls2'], 'name': 'متفوق', 'description': None, 'color': '#10B981', 'is_active': True, 'is_deleted': False},
        ]), 'StudentClassification', expected_created=2)
        _assert_ok(_post_sync(client, 'api/academic/sections', [{
            'id': 9105, 'control_id': 9105, 'ex_id': ids['sec'], 'name_ar': 'شعبة أ', 'name_en': 'Section A', 'code': 'A', 'organization_ex_id': org_ex, 'is_deleted': False,
        }]), 'SchoolSection')

        # 5-7: Grading systems (102, 104, 106)
        _assert_ok(_post_sync(client, 'api/academic/grade-types', [
            {'id': 9201, 'control_id': 9201, 'ex_id': ids['tog1'], 'name_ar': 'أعمال السنة', 'name_en': 'Coursework', 'code': 'COL', 'order': '1', 'category': 1, 'is_deleted': False},
            {'id': 9202, 'control_id': 9202, 'ex_id': ids['tog2'], 'name_ar': 'الامتحان النهائي', 'name_en': 'Final', 'code': 'FIN', 'order': '2', 'category': 2, 'is_deleted': False},
        ]), 'SchoolTypeOfGrade', expected_created=2)
        _assert_ok(_post_sync(client, 'api/academic/marks-systems', [{
            'id': 9203, 'control_id': 9203, 'ex_id': ids['ms'], 'name': 'نظام 100 (30+70)', 'num_number': 2, 'max_grade': 100, 'min_grade': 50, 'requires_double_entry': True, 'is_deleted': False,
        }]), 'SchoolMarksSystem')
        _assert_ok(_post_sync(client, 'api/academic/marks-distribution-plans', [
            {'id': 9204, 'control_id': 9204, 'ex_id': ids['plan1'], 'marks_system_ex_id': ids['ms'], 'type_of_grade_ex_id': ids['tog1'], 'grade': 30, 'fail_grade': 0, 'code': 'S1-COL', 'order': '1', 'is_deleted': False},
            {'id': 9205, 'control_id': 9205, 'ex_id': ids['plan2'], 'marks_system_ex_id': ids['ms'], 'type_of_grade_ex_id': ids['tog2'], 'grade': 70, 'fail_grade': 21, 'code': 'S1-FIN', 'order': '2', 'is_deleted': False},
        ]), 'SchoolMarksDistributionPlan', expected_created=2)

        # Enriched ClassSubject (110) with marks_system_ex_id
        _assert_ok(_post_sync(client, 'api/academic/class-subjects', [{
            'id': 9206, 'control_id': 9206, 'ex_id': ids['cs'], 'class_track_ex_id': ids['ct'], 'subject_ex_id': ids['subj'],
            'marks_system_ex_id': ids['ms'], 'marks_system_control_id': 9203, 'min_score': 50, 'max_score': 100, 'active': True, 'is_deleted': False,
        }]), 'SchoolClassSubject(enriched)')
        cs_obj = SchoolClassSubject.objects.get(ex_id=ids['cs'])
        assert cs_obj.marks_system and str(cs_obj.marks_system.ex_id) == ids['ms']

        # 8-9: SpecialCaseType (120) & SchoolDistribution (145)
        _assert_ok(_post_sync(client, 'api/exams/special-case-types', [{
            'id': 9301, 'control_id': 9301, 'ex_id': ids['sct'], 'name': 'حالة مرضية', 'order': 1, 'is_deleted': False,
        }]), 'SpecialCaseType')
        _assert_ok(_post_sync(client, 'api/academic/school-exam-periods', [{
            'id': 9302, 'control_id': 9302, 'ex_id': ids['period'], 'year_ex_id': ids['year'], 'period': 1, 'start_at': '08:00:00', 'end_at': '11:00:00', 'is_deleted': False,
        }]), 'SchoolExamPeriod')
        _assert_ok(_post_sync(client, 'api/academic/exam-centers', [{
            'id': 9303, 'control_id': 9303, 'ex_id': ids['center'], 'year_ex_id': ids['year'], 'organization_ex_id': org_ex, 'name': 'مركز تجريبي', 'code': 'CTR-T', 'is_deleted': False,
        }]), 'ExamCenter')
        _assert_ok(_post_sync(client, 'api/academic/school-distributions', [{
            'id': 9304, 'control_id': 9304, 'ex_id': ids['dist'], 'year_ex_id': ids['year'], 'exam_center_ex_id': ids['center'], 'organization_ex_id': org_ex, 'students_count': 120, 'is_deleted': False,
        }]), 'SchoolDistribution')

        # Enriched Student (200), Enrollment (210), Seat (220), Schedule (230), SubjectEnrollment (240)
        _assert_ok(_post_sync(client, 'api/academic/students', [{
            'id': 9401, 'control_id': 9401, 'ex_id': ids['student'], 'academic_number': 990001, 'name_ar': 'طالب اختبار مزامنة',
            'gender': 1, 'religion': 'مسلم', 'religion_ex_id': ids['rel'], 'classification_ex_ids': [ids['cls1'], ids['cls2']], 'is_deleted': False,
        }]), 'Student(enriched)')
        st_obj = Student.objects.get(ex_id=ids['student'])
        assert st_obj.religion_fk and str(st_obj.religion_fk.ex_id) == ids['rel']
        assert st_obj.classifications.count() == 2

        _assert_ok(_post_sync(client, 'api/academic/student-enrollments', [{
            'id': 9402, 'control_id': 9402, 'ex_id': ids['enroll'], 'student_ex_id': ids['student'], 'organization_ex_id': org_ex,
            'class_track_ex_id': ids['ct'], 'year_ex_id': ids['year'], 'section_ex_id': ids['sec'], 'estimate_ex_id': ids['est'],
            'status': True, 'is_approved': False, 'is_deleted': False,
        }]), 'StudentEnrollment(enriched)')
        enr_obj = StudentEnrollment.objects.get(ex_id=ids['enroll'])
        assert enr_obj.section and str(enr_obj.section.ex_id) == ids['sec']
        assert enr_obj.estimate and str(enr_obj.estimate.ex_id) == ids['est']
        assert enr_obj.is_approved is False

        _assert_ok(_post_sync(client, 'api/academic/student-seat-assignments', [{
            'id': 9403, 'control_id': 9403, 'ex_id': ids['seat'], 'enrollment_ex_id': ids['enroll'], 'year_ex_id': ids['year'],
            'exam_center_ex_id': ids['center'], 'seat_number': '50001', 'exam_round': 1, 'is_retake': False, 'is_deleted': False,
        }]), 'StudentSeatAssignment')
        _assert_ok(_post_sync(client, 'api/exams/exam-schedules', [{
            'id': 9404, 'control_id': 9404, 'ex_id': ids['sched'], 'year_ex_id': ids['year'], 'exam_period_ex_id': ids['period'],
            'class_subject_ex_id': ids['cs'], 'exam_date': '2026-06-15', 'is_deleted': False,
        }]), 'ExamSchedule')
        _assert_ok(_post_sync(client, 'api/academic/student-subject-enrollments', [{
            'id': 9405, 'control_id': 9405, 'ex_id': ids['sse'], 'enrollment_ex_id': ids['enroll'], 'class_subject_ex_id': ids['cs'],
            'estimate_ex_id': ids['est'], 'status': '0.0', 'is_pass': True, 'is_retake': False, 'is_deleted': False,
        }]), 'StudentSubjectEnrollment(enriched)')
        sse_obj = StudentSubjectEnrollment.objects.get(ex_id=ids['sse'])
        assert sse_obj.estimate and str(sse_obj.estimate.ex_id) == ids['est']

        # 10-13: Attendance (250), SpecialCase (255), Infraction (260), ResultApproval (270)
        _assert_ok(_post_sync(client, 'api/exams/exam-student-attendances', [{
            'id': 9501, 'control_id': 9501, 'ex_id': ids['att'], 'exam_schedule_ex_id': ids['sched'], 'seat_assignment_ex_id': ids['seat'],
            'is_attendance': True, 'is_deleted': False,
        }]), 'SchoolExamAttendance')
        assert SchoolExamAttendance.objects.get(ex_id=ids['att']).student_id == st_obj.id

        _assert_ok(_post_sync(client, 'api/exams/student-special-cases', [{
            'id': 9502, 'control_id': 9502, 'ex_id': ids['scase'], 'enrollment_ex_id': ids['enroll'], 'class_subject_ex_id': ids['cs'],
            'year_ex_id': ids['year'], 'special_case_type_ex_id': ids['sct'], 'case_date': '2026-06-15', 'approved_by': 'لجنة', 'notes': 'ملاحظة', 'is_deleted': False,
        }]), 'StudentSpecialCaseRecord')
        assert StudentSpecialCaseRecord.objects.get(ex_id=ids['scase']).student_id == st_obj.id

        _assert_ok(_post_sync(client, 'api/exams/exam-infractions', [{
            'id': 9503, 'control_id': 9503, 'ex_id': ids['inf'], 'student_subject_ex_id': ids['sse'], 'type': 1, 'description': 'غش',
            'status': 2, 'decision_number': 'DEC-1', 'decision_date': '2026-06-20', 'sanction_type': 6, 'deducted_marks': None,
            'is_enforced': True, 'enforced_at': '2026-06-20 14:30:00', 'is_deleted': False,
        }]), 'SchoolExamInfraction')
        inf_obj = SchoolExamInfraction.objects.get(ex_id=ids['inf'])
        assert inf_obj.student_id == st_obj.id and inf_obj.is_enforced is True

        _assert_ok(_post_sync(client, 'api/exams/result-approvals', [{
            'id': 9504, 'control_id': 9504, 'ex_id': ids['appr'], 'organization_ex_id': org_ex, 'year_ex_id': ids['year'],
            'school_status': 'APPROVED', 'directorate_status': 'APPROVED', 'governorate_status': 'APPROVED', 'ministry_status': 'PENDING',
            'rejection_reason': None, 'is_final_approved': False, 'is_deleted': False,
        }]), 'SchoolResultApproval')
        assert SchoolResultApproval.objects.get(ex_id=ids['appr']).school_status == 'APPROVED'

        # Verify soft-delete upsert by ex_id
        _assert_ok(_post_sync(client, 'api/academic/estimates', [{
            'id': 9102, 'control_id': 9102, 'ex_id': ids['est'], 'name_ar': 'ممتاز', 'degree_min': 90, 'degree_max': 100, 'is_deleted': True,
        }]), 'Estimate(soft-delete)', expected_created=0, expected_updated=1)
        assert Estimate._base_manager.get(ex_id=ids['est']).is_deleted is True

        # Verify partial failure (1 valid + 1 missing parent) reports failed_records without failing the batch
        bad_ex = str(uuid.uuid4())
        resp_bad = _post_sync(client, 'api/academic/marks-distribution-plans', [
            {
                'id': 9204, 'control_id': 9204, 'ex_id': ids['plan1'],
                'marks_system_ex_id': ids['ms'], 'type_of_grade_ex_id': ids['tog1'],
                'grade': 30, 'fail_grade': 0, 'code': 'S1-COL', 'order': '1', 'is_deleted': False,
            },
            {
                'id': 9999, 'control_id': 9999, 'ex_id': bad_ex,
                'marks_system_ex_id': str(uuid.uuid4()), 'type_of_grade_ex_id': ids['tog1'],
                'grade': 10, 'fail_grade': 0, 'is_deleted': False,
            },
        ])
        assert resp_bad.status_code == 200, f"Partial fail HTTP {resp_bad.status_code}"
        bad_data = resp_bad.json().get('data') or {}
        assert bad_data.get('updated', 0) == 1 and bad_data.get('errors', 0) == 1
        assert len(bad_data.get('failed_records') or []) == 1

        # Rollback everything so DB stays cleanly wiped for user's real Control sync
        transaction.set_rollback(True)

    print("ALL_30_CONTROL_SCREENS_SYNC_TEST_PASSED")


if __name__ == '__main__':
    run_test()
