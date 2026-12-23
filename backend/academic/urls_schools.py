from rest_framework.routers import DefaultRouter

from academic.apis.schools.SchoolStageMVS import SchoolStageMVS
from academic.apis.schools.SchoolLevelMVS import SchoolLevelMVS
from academic.apis.schools.SchoolTrackMVS import SchoolTrackMVS
from academic.apis.schools.SchoolClassTrackMVS import SchoolClassTrackMVS
from academic.apis.schools.SchoolClassSubjectMVS import SchoolClassSubjectMVS
from academic.apis.schools.SchoolSubjectMVS import SchoolSubjectMVS
from academic.apis.schools.SchoolUnitMVS import SchoolUnitMVS
from academic.apis.schools.SchoolLessonMVS import SchoolLessonMVS
from academic.apis.schools.SchoolExamPeriodMVS import SchoolExamPeriodMVS
from academic.apis.schools.SchoolLearningOutcomeMVS import SchoolLearningOutcomeMVS
from academic.apis.schools.ExamCenterMVS import ExamCenterMVS
from academic.apis.schools.ExamCommitteeMVS import ExamCommitteeMVS
from academic.apis.schools.StudentEnrollmentMVS import StudentEnrollmentMVS
from academic.apis.schools.StudentSeatAssignmentMVS import StudentSeatAssignmentMVS
from academic.apis.schools.StudentSubjectEnrollmentMVS import StudentSubjectEnrollmentMVS
from academic.apis.schools.SpecialCaseTypeMVS import SpecialCaseTypeMVS
from academic.apis.schools.StudentSpecialCaseRecordMVS import StudentSpecialCaseRecordMVS
from academic.apis.schools.SchoolResultApprovalMVS import SchoolResultApprovalMVS
from academic.apis.schools.SchoolTypeOfGradeMVS import SchoolTypeOfGradeMVS
from academic.apis.schools.SchoolMarksSystemMVS import SchoolMarksSystemMVS
from academic.apis.schools.SchoolMarksDistributionPlanMVS import SchoolMarksDistributionPlanMVS
from academic.apis.schools.EstimateMVS import EstimateMVS
from academic.apis.schools.SchoolSectionMVS import SchoolSectionMVS
from academic.apis.schools.SchoolDistributionMVS import SchoolDistributionMVS
from academic.apis.schools.SchoolClassDocumentMVS import SchoolClassDocumentMVS

router_schools = DefaultRouter()

# مسارات الهيكل المدرسي (School Hierarchy)
router_schools.register(r'educational-stages', SchoolStageMVS, basename='educational-stage')
router_schools.register(r'levels', SchoolLevelMVS, basename='level')
router_schools.register(r'tracks', SchoolTrackMVS, basename='track')
router_schools.register(r'class-tracks', SchoolClassTrackMVS, basename='class-track')
router_schools.register(r'class-subjects', SchoolClassSubjectMVS, basename='class-subject')

# مسارات المدارس المستقلة (Independent School Content)
router_schools.register(r'school-subjects', SchoolSubjectMVS, basename='school-subject')
router_schools.register(r'school-units', SchoolUnitMVS, basename='school-unit')
router_schools.register(r'school-lessons', SchoolLessonMVS, basename='school-lesson')
router_schools.register(r'school-exam-periods', SchoolExamPeriodMVS, basename='school-exam-period')
router_schools.register(r'school-learning-outcomes', SchoolLearningOutcomeMVS, basename='school-learning-outcome')

# المراكز الامتحانية واللجان والقيود وأرقام الجلوس (Control Parity)
router_schools.register(r'exam-centers', ExamCenterMVS, basename='exam-center')
router_schools.register(r'exam-committees', ExamCommitteeMVS, basename='exam-committee')
router_schools.register(r'student-enrollments', StudentEnrollmentMVS, basename='student-enrollment')
router_schools.register(r'student-seat-assignments', StudentSeatAssignmentMVS, basename='student-seat-assignment')
router_schools.register(r'student-subject-enrollments', StudentSubjectEnrollmentMVS, basename='student-subject-enrollment')
router_schools.register(r'special-case-types', SpecialCaseTypeMVS, basename='special-case-type')
router_schools.register(r'student-special-cases', StudentSpecialCaseRecordMVS, basename='student-special-case')
router_schools.register(r'result-approvals', SchoolResultApprovalMVS, basename='result-approval')

# أنواع وأنظمة وتوزيع الدرجات المدرسية (Control Parity + Gate Sync Aliases)
router_schools.register(r'school-type-of-grades', SchoolTypeOfGradeMVS, basename='school-type-of-grade')
router_schools.register(r'school-marks-systems', SchoolMarksSystemMVS, basename='school-marks-system')
router_schools.register(r'school-marks-distribution-plans', SchoolMarksDistributionPlanMVS, basename='school-marks-distribution-plan')
router_schools.register(r'grade-types', SchoolTypeOfGradeMVS, basename='grade-type')
router_schools.register(r'marks-systems', SchoolMarksSystemMVS, basename='marks-system')
router_schools.register(r'marks-distribution-plans', SchoolMarksDistributionPlanMVS, basename='marks-distribution-plan')

# المراجع والتوزيعات المدرسية الإضافية (Control Gate Sync Parity)
router_schools.register(r'estimates', EstimateMVS, basename='estimate')
router_schools.register(r'sections', SchoolSectionMVS, basename='section')
router_schools.register(r'school-sections', SchoolSectionMVS, basename='school-section')
router_schools.register(r'school-distributions', SchoolDistributionMVS, basename='school-distribution')
router_schools.register(r'school-class-documents', SchoolClassDocumentMVS, basename='school-class-document')
