from rest_framework.routers import DefaultRouter

from academic.apis.common.CurriculumReportMVS import CurriculumReportMVS
from academic.apis.common.AlignmentMatrixReportMVS import AlignmentMatrixReportMVS
from academic.apis.common.AcademicYearMVS import AcademicYearMVS
from academic.apis.common.SubjectMVS import SubjectMVS
from academic.apis.common.UnitMVS import UnitMVS
from academic.apis.common.LessonMVS import LessonMVS
from academic.apis.common.LearningOutcomeMVS import LearningOutcomeMVS
from academic.apis.common.ExamPeriodMVS import ExamPeriodMVS
from academic.apis.common.StudentMVS import StudentMVS
from academic.apis.common.StudentsReportMVS import StudentsReportMVS
from academic.apis.common.ReligionMVS import ReligionMVS
from academic.apis.common.StudentClassificationMVS import StudentClassificationMVS
from academic.apis.common.GuardianMVS import GuardianMVS
from academic.apis.common.ControlGateSyncMVS import ControlGateSyncMVS

router_common = DefaultRouter()

# تقارير المناهج والمواءمة المشتركة (Curriculum & Matrix Reports)
router_common.register(r'curriculum-report', CurriculumReportMVS, basename='curriculum-report')
router_common.register(r'alignment-matrix-report', AlignmentMatrixReportMVS, basename='alignment-matrix-report')

# الكيانات الأكاديمية العامة (Core Academics)
router_common.register(r'academic-years', AcademicYearMVS, basename='academic-year')
router_common.register(r'subjects', SubjectMVS, basename='subject')
router_common.register(r'units', UnitMVS, basename='unit')
router_common.register(r'lessons', LessonMVS, basename='lesson')
router_common.register(r'learning-outcomes', LearningOutcomeMVS, basename='learning-outcome')
router_common.register(r'exam-periods', ExamPeriodMVS, basename='exam-period')

# الطلاب والبيانات المرجعية للطلاب (Students & Student Metadata)
router_common.register(r'students', StudentMVS, basename='student')
router_common.register(r'students-report', StudentsReportMVS, basename='students-report')
router_common.register(r'religions', ReligionMVS, basename='religion')
router_common.register(r'student-classifications', StudentClassificationMVS, basename='student-classification')
router_common.register(r'guardians', GuardianMVS, basename='guardian')
router_common.register(r'control-gate-sync', ControlGateSyncMVS, basename='control-gate-sync')
