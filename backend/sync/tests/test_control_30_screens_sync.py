"""
End-to-end verification of the 18 active Control -> SMSP Gate Sync receiver endpoints
using real HMAC-SHA256 SignaturePermission and DRF routing.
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
    SchoolClassSubject,
    SchoolMarksSystem,
    Student,
    StudentEnrollment,
    StudentSubjectEnrollment,
)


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
    # Verify exact 18 active SMSP receiver screens are registered in DB
    subjects = set(SyncScreen.objects.values_list('settings__subject', flat=True))
    expected_active = {
        'OrganizationMVS', 'AcademicYearMVS', 'SchoolLevelMVS', 'SchoolTrackMVS',
        'SchoolClassTrackMVS', 'SchoolSubjectMVS', 'SchoolTypeOfGradeMVS',
        'SchoolMarksSystemMVS', 'SchoolMarksDistributionPlanMVS',
        'SchoolClassSubjectMVS', 'SchoolExamPeriodMVS', 'ExamCenterMVS',
        'ExamCommitteeMVS', 'StudentMVS', 'StudentEnrollmentMVS',
        'StudentSeatAssignmentMVS', 'ExamScheduleMVS', 'StudentSubjectEnrollmentMVS',
    }
    assert subjects == expected_active, f"Unexpected SyncScreen set: extra={subjects - expected_active}, missing={expected_active - subjects}"

    client = APIClient()
    org = Organization.objects.filter(is_deleted=False, ex_id__isnull=False).first()
    assert org is not None, "Need at least 1 Organization in DB"
    org_ex = str(org.ex_id)

    ids = {k: str(uuid.uuid4()) for k in (
        'year', 'level', 'track', 'ct', 'subj', 'tog1', 'tog2', 'ms',
        'plan1', 'plan2', 'cs', 'period', 'center', 'comm',
        'student', 'enroll', 'seat', 'sched', 'sse',
    )}

    with transaction.atomic():
        _assert_ok(_post_sync(client, 'api/academic/academic-years', [{
            'id': 9001, 'control_id': 9001, 'ex_id': ids['year'], 'year': '1499', 'year_m': '2099', 'current_year': False, 'is_closed': False, 'is_deleted': False, 'source_system': 'uds-001',
        }]), 'AcademicYear')
        _assert_ok(_post_sync(client, 'api/academic/levels', [{
            'id': 9002, 'control_id': 9002, 'ex_id': ids['level'], 'name_ar': 'الصف التجريبي 9002', 'code': 'G902-T', 'class_order': 902, 'ministerial': True, 'is_deleted': False,
        }]), 'SchoolLevel')
        _assert_ok(_post_sync(client, 'api/academic/tracks', [{
            'id': 9003, 'control_id': 9003, 'ex_id': ids['track'], 'name_ar': 'مسار تجريبي 9003', 'code': 'TRK903-T', 'is_active': True, 'is_deleted': False,
        }]), 'SchoolTrack')
        _assert_ok(_post_sync(client, 'api/academic/class-tracks', [{
            'id': 9004, 'control_id': 9004, 'ex_id': ids['ct'], 'level_ex_id': ids['level'], 'track_ex_id': ids['track'], 'is_default': True, 'is_active': True, 'is_deleted': False,
        }]), 'SchoolClassTrack')
        _assert_ok(_post_sync(client, 'api/academic/school-subjects', [{
            'id': 9005, 'control_id': 9005, 'ex_id': ids['subj'], 'name_ar': 'الرياضيات التجريبية 9005', 'subject_code': 'MATH9005-T', 'subject_order': 9005, 'is_ministerial': True, 'is_deleted': False,
        }]), 'SchoolSubject')

        # Grading systems (102, 104, 106)
        _assert_ok(_post_sync(client, 'api/academic/grade-types', [
            {'id': 9201, 'control_id': 9201, 'ex_id': ids['tog1'], 'name_ar': 'أعمال السنة تجريبي 9201', 'name_en': 'Coursework T9201', 'code': 'COL9201', 'order': '91', 'category': 1, 'is_deleted': False},
            {'id': 9202, 'control_id': 9202, 'ex_id': ids['tog2'], 'name_ar': 'الامتحان النهائي تجريبي 9202', 'name_en': 'Final T9202', 'code': 'FIN9202', 'order': '92', 'category': 2, 'is_deleted': False},
        ]), 'SchoolTypeOfGrade', expected_created=2)
        _assert_ok(_post_sync(client, 'api/academic/marks-systems', [{
            'id': 9203, 'control_id': 9203, 'ex_id': ids['ms'], 'name': 'نظام تجريبي 9203 (30+70)', 'num_number': 2, 'max_grade': 100, 'min_grade': 50, 'requires_double_entry': True, 'is_deleted': False,
        }]), 'SchoolMarksSystem')
        _assert_ok(_post_sync(client, 'api/academic/marks-distribution-plans', [
            {'id': 9204, 'control_id': 9204, 'ex_id': ids['plan1'], 'marks_system_ex_id': ids['ms'], 'type_of_grade_ex_id': ids['tog1'], 'grade': 30, 'fail_grade': 0, 'code': 'S1-COL', 'order': '1', 'is_deleted': False},
            {'id': 9205, 'control_id': 9205, 'ex_id': ids['plan2'], 'marks_system_ex_id': ids['ms'], 'type_of_grade_ex_id': ids['tog2'], 'grade': 70, 'fail_grade': 21, 'code': 'S1-FIN', 'order': '2', 'is_deleted': False},
        ]), 'SchoolMarksDistributionPlan', expected_created=2)

        # ClassSubject (110) with marks_system_ex_id
        _assert_ok(_post_sync(client, 'api/academic/class-subjects', [{
            'id': 9206, 'control_id': 9206, 'ex_id': ids['cs'], 'class_track_ex_id': ids['ct'], 'subject_ex_id': ids['subj'],
            'marks_system_ex_id': ids['ms'], 'marks_system_control_id': 9203, 'min_score': 50, 'max_score': 100, 'active': True, 'is_deleted': False,
        }]), 'SchoolClassSubject')
        cs_obj = SchoolClassSubject.objects.get(ex_id=ids['cs'])
        assert cs_obj.marks_system and str(cs_obj.marks_system.ex_id) == ids['ms']

        _assert_ok(_post_sync(client, 'api/academic/school-exam-periods', [{
            'id': 9302, 'control_id': 9302, 'ex_id': ids['period'], 'year_ex_id': ids['year'], 'period': 1, 'start_at': '08:00:00', 'end_at': '11:00:00', 'is_deleted': False,
        }]), 'SchoolExamPeriod')
        _assert_ok(_post_sync(client, 'api/academic/exam-centers', [{
            'id': 9303, 'control_id': 9303, 'ex_id': ids['center'], 'year_ex_id': ids['year'], 'organization_ex_id': org_ex, 'name': 'مركز تجريبي', 'code': 'CTR-T', 'is_deleted': False,
        }]), 'ExamCenter')
        _assert_ok(_post_sync(client, 'api/academic/exam-committees', [{
            'id': 9304, 'control_id': 9304, 'ex_id': ids['comm'], 'year_ex_id': ids['year'], 'exam_center_ex_id': ids['center'], 'name': 'لجنة 1', 'num_students': 25, 'is_deleted': False,
        }]), 'ExamCommittee')

        # Student, Enrollment, Seat, Schedule, SubjectEnrollment (ignores optional removed Control fields gracefully)
        _assert_ok(_post_sync(client, 'api/academic/students', [{
            'id': 9401, 'control_id': 9401, 'ex_id': ids['student'], 'academic_number': 990001, 'name_ar': 'طالب اختبار مزامنة',
            'gender': 1, 'religion': 'مسلم', 'religion_ex_id': str(uuid.uuid4()), 'classification_ex_ids': [str(uuid.uuid4())], 'is_deleted': False,
        }]), 'Student')
        st_obj = Student.objects.get(ex_id=ids['student'])
        assert st_obj.religion == 'مسلم'

        _assert_ok(_post_sync(client, 'api/academic/student-enrollments', [{
            'id': 9402, 'control_id': 9402, 'ex_id': ids['enroll'], 'student_ex_id': ids['student'], 'organization_ex_id': org_ex,
            'class_track_ex_id': ids['ct'], 'year_ex_id': ids['year'], 'section_ex_id': str(uuid.uuid4()), 'estimate_ex_id': str(uuid.uuid4()),
            'status': True, 'is_approved': False, 'is_deleted': False,
        }]), 'StudentEnrollment')
        enr_obj = StudentEnrollment.objects.get(ex_id=ids['enroll'])
        assert enr_obj.is_approved is False

        _assert_ok(_post_sync(client, 'api/academic/student-seat-assignments', [{
            'id': 9403, 'control_id': 9403, 'ex_id': ids['seat'], 'enrollment_ex_id': ids['enroll'], 'year_ex_id': ids['year'],
            'exam_center_ex_id': ids['center'], 'committee_ex_id': ids['comm'], 'seat_number': '50001', 'exam_round': 1, 'is_retake': False, 'is_deleted': False,
        }]), 'StudentSeatAssignment')
        _assert_ok(_post_sync(client, 'api/exams/exam-schedules', [{
            'id': 9404, 'control_id': 9404, 'ex_id': ids['sched'], 'year_ex_id': ids['year'], 'exam_period_ex_id': ids['period'],
            'class_subject_ex_id': ids['cs'], 'exam_date': '2026-06-15', 'is_deleted': False,
        }]), 'ExamSchedule')
        _assert_ok(_post_sync(client, 'api/academic/student-subject-enrollments', [{
            'id': 9405, 'control_id': 9405, 'ex_id': ids['sse'], 'enrollment_ex_id': ids['enroll'], 'class_subject_ex_id': ids['cs'],
            'estimate_ex_id': str(uuid.uuid4()), 'status': '0.0', 'is_pass': True, 'is_retake': False, 'is_deleted': False,
        }]), 'StudentSubjectEnrollment')
        assert StudentSubjectEnrollment.objects.filter(ex_id=ids['sse']).exists()

        # Verify soft-delete upsert by ex_id
        _assert_ok(_post_sync(client, 'api/academic/marks-systems', [{
            'id': 9203, 'control_id': 9203, 'ex_id': ids['ms'], 'name': 'نظام 100 (30+70)', 'num_number': 2, 'max_grade': 100, 'min_grade': 50, 'is_deleted': True,
        }]), 'SchoolMarksSystem(soft-delete)', expected_created=0, expected_updated=1)
        assert SchoolMarksSystem._base_manager.get(ex_id=ids['ms']).is_deleted is True

        # Verify partial failure reports failed_records without failing the batch
        resp_bad = _post_sync(client, 'api/academic/marks-distribution-plans', [
            {
                'id': 9204, 'control_id': 9204, 'ex_id': ids['plan1'],
                'marks_system_ex_id': ids['ms'], 'type_of_grade_ex_id': ids['tog1'],
                'grade': 30, 'fail_grade': 0, 'code': 'S1-COL', 'order': '1', 'is_deleted': False,
            },
            {
                'id': 9999, 'control_id': 9999, 'ex_id': str(uuid.uuid4()),
                'marks_system_ex_id': str(uuid.uuid4()), 'type_of_grade_ex_id': ids['tog1'],
                'grade': 10, 'fail_grade': 0, 'is_deleted': False,
            },
        ])
        assert resp_bad.status_code == 200, f"Partial fail HTTP {resp_bad.status_code}"
        bad_data = resp_bad.json().get('data') or {}
        assert bad_data.get('updated', 0) == 1 and bad_data.get('errors', 0) == 1
        assert len(bad_data.get('failed_records') or []) == 1

        transaction.set_rollback(True)

    print("ALL_18_CONTROL_SCREENS_SYNC_TEST_PASSED")


if __name__ == '__main__':
    run_test()
