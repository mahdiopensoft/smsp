from django.urls import path, include
from rest_framework.routers import DefaultRouter

from omr.apis.OMRSheetResultMVS import OMRSheetResultMVS
from omr.apis.OMRQuestionResultMVS import OMRQuestionResultMVS
from omr.apis.OMRResultsReportMVS import OMRResultsReportMVS
from omr.apis.OMRReviewQuestionsReportMVS import OMRReviewQuestionsReportMVS
from omr.apis.OMRHumanReviewMVS import OMRHumanReviewMVS
from omr.apis.OMRFullExtractionMVS import OMRFullExtractionMVS
from omr.apis.OMRScannerLabMVS import OMRScannerLabMVS
from omr.apis.OMRBubbleSheetsMVS import OMRBubbleSheetsMVS
from omr.apis.OMRTemplatesMVS import OMRTemplatesMVS
from omr.apis.ExamLinkingMVS import ExamLinkingMVS
from omr.apis.ExamGradebookMVS import ExamGradebookMVS
from omr.apis.OMRPrintRegistryMVS import OMRPrintRegistryMVS
from omr.apis.OMRPrintOrderMVS import OMRPrintOrderMVS
from omr.apis.OMRVerificationMVS import OMRVerificationMVS
from omr.apis.OMREnvelopeDiscrepancyAPI import envelope_discrepancy_api
from omr.apis.ScanArchiveMVS import ScanArchiveMVS
from omr.apis.ArchiveGradingMVS import ArchiveGradingMVS
from omr.apis.ArchiveReviewMVS import ArchiveReviewMVS
from omr.apis.GradingJobMVS import GradingJobMVS

from omr.api import (
    grade_sheet, get_result, get_annotated_image, detect_template_api,
    batch_scan_api, get_ai_metrics_api, get_telemetry_api, reset_telemetry_api,
    compare_models_arena_api, hotfolder_status_api, hotfolder_config_api,
    hotfolder_scan_now_api, remark_audit_api, scoring_policy_api, ai_device_api,
    batch_progress_api,
)

router = DefaultRouter()

# 0. شاشة سجل درجات الاختبارات والترحيل لنظام الكنترول (Exam Gradebook & Control Dispatch)
router.register(r'gradebook', ExamGradebookMVS, basename='gradebook')

# Dedicated Screen MVS Endpoints
# 1. شاشة المراجعة البشرية والتدقيق (Human Review Screen)
router.register(r'human-review', OMRHumanReviewMVS, basename='human-review')

# 2. شاشة الاستخراج الكامل (OMR Full Extraction Screen)
router.register(r'omr-extraction', OMRFullExtractionMVS, basename='omr-extraction')

# 3. شاشة المختبر والمسح (OMR Scanner Lab Screen)
router.register(r'omr-scanner', OMRScannerLabMVS, basename='omr-scanner')

# 4. شاشة أوراق الإجابة ومكتبة القوالب (OMR Bubble Sheets CAD Screen)
router.register(r'omr-bubble-sheets', OMRBubbleSheetsMVS, basename='omr-bubble-sheets')

# 5. شاشة تصميم القوالب الهندسية (OMR Templates Designer Screen)
router.register(r'omr-templates', OMRTemplatesMVS, basename='omr-templates')

# 6. شاشة ربط الاختبارات والتصحيح الضوئي (Exams OMR Linking Screen)
router.register(r'exam-linking', ExamLinkingMVS, basename='exam-linking')

# 6.1 مركز السحب والأرشفة والتنظيم (Scan-Only Archive & Quarantine Screen)
router.register(r'scan-archive', ScanArchiveMVS, basename='scan-archive')

# 6.2 التصحيح الآلي من الأرشيف (Archive-Backed OMR Grading Screen)
router.register(r'archive-grading', ArchiveGradingMVS, basename='archive-grading')

# 6.3 المراجعة والتدقيق من الأرشيف (Archive Review & Audit Screen — approved envelopes only)
router.register(r'archive-review', ArchiveReviewMVS, basename='archive-review')

# 6.4 طابور مهام التصحيح المستمرة في الخلفية (Celery/Background Grading Jobs)
router.register(r'grading-jobs', GradingJobMVS, basename='grading-jobs')

# 7. شاشة سجل الطباعة (Print Registry Screen)
router.register(r'print-registry', OMRPrintRegistryMVS, basename='print-registry')

# 7.1 أوامر واعتماد وجدولة الطباعة (Official Print Orders Workflow)
router.register(r'print-orders', OMRPrintOrderMVS, basename='print-orders')

# 8. شاشة المطابقة والتحقق (Verification Screen)
router.register(r'verification', OMRVerificationMVS, basename='verification')

# Standard Tables
router.register(r'omr-sheet-results', OMRSheetResultMVS, basename='omr-sheet-result')
router.register(r'omr-question-results', OMRQuestionResultMVS, basename='omr-question-result')
router.register(r'omr-results-report', OMRResultsReportMVS, basename='omr-results-report')
router.register(r'omr-review-questions-report', OMRReviewQuestionsReportMVS, basename='omr-review-questions-report')

urlpatterns = [
    # ─── Direct OpenCV/SVG OMR Engine Endpoints ──────────────────────────────
    path('detect-template/', detect_template_api, name='omr-detect-template'),
    path('ai-metrics/', get_ai_metrics_api, name='omr-ai-metrics'),
    path('telemetry/', get_telemetry_api, name='omr-telemetry'),
    path('telemetry/reset/', reset_telemetry_api, name='omr-telemetry-reset'),
    path('model-arena/', compare_models_arena_api, name='omr-model-arena'),
    path('hotfolder/status/', hotfolder_status_api, name='omr-hotfolder-status'),
    path('hotfolder/config/', hotfolder_config_api, name='omr-hotfolder-config'),
    path('hotfolder/scan-now/', hotfolder_scan_now_api, name='omr-hotfolder-scan-now'),
    path('remark-audit/', remark_audit_api, name='omr-remark-audit'),
    path('scoring-policy/', scoring_policy_api, name='omr-scoring-policy'),
    path('ai-device/', ai_device_api, name='omr-ai-device'),
    path('batch-progress/<str:token>/', batch_progress_api, name='omr-batch-progress'),
    path('envelope-discrepancy/', envelope_discrepancy_api, name='omr-envelope-discrepancy'),
    path('grade/', grade_sheet, name='omr-grade'),
    path('batch-scan/', batch_scan_api, name='omr-batch-scan'),
    path('results/<str:result_id>/', get_result, name='omr-result'),
    path('annotated/<str:result_id>/', get_annotated_image, name='omr-annotated'),
    path('', include(router.urls)),
]
