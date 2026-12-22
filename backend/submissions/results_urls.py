from django.urls import include, path
from rest_framework.routers import DefaultRouter

from submissions.apis.GradeDispatchBatchMVS import GradeDispatchBatchMVS
from submissions.apis.StudentExamGradeMVS import StudentExamGradeMVS
from submissions.apis.StudentGradeAdjustmentMVS import StudentGradeAdjustmentMVS

router = DefaultRouter()
router.register(r'student-grades', StudentExamGradeMVS, basename='student-exam-grade')
router.register(r'dispatch-batches', GradeDispatchBatchMVS, basename='grade-dispatch-batch')
router.register(r'adjustments', StudentGradeAdjustmentMVS, basename='student-grade-adjustment')

urlpatterns = [
    path('', include(router.urls)),
]
