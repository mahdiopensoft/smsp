// <!-- added by samer -->

import { createRouter, createWebHistory } from "vue-router/auto";

import shared from "external-components";
import { state } from "../store/state";
import LogIn from "@/pages/UserManagment/LogIn/LogIn.vue";
import index from "../pages/index.vue";
import DashBoard from "../pages/DashBoard/DashBoard.vue";
import settings from "../../settings";

const routes = [
  {
    path: settings.multiple_company ? "/:company/login" : "/login",
    name: "Login",
    component: LogIn,
    meta: { quest: true, title: "تسجيل الدخول" },
  },
  {
    path: "/sso-login",
    name: "SSOLogin",
    component: shared.SSOLoginPage,
    meta: { quest: true, title: "تسجيل الدخول - المنصة الموحدة" },
  },

  {
    path: "/sso/callback",
    name: "SSOCallback",
    component: shared.SSOCallback,
    meta: { quest: true, title: "جاري المعالجة..." },
  },
  {
    path: "/auth/callback",
    name: "AuthCallback",
    component: shared.AuthCallback,
    meta: { quest: true, title: "جاري التحقق..." },
  },
  {
    path: "/auth/error",
    name: "AuthError",
    component: shared.AuthError,
    meta: { quest: true, title: "خطأ في المصادقة" },
  },
  {
    path: "/logout-success",
    name: "LogoutSuccess",
    component: shared.LogoutSuccess,
    meta: { quest: true, title: "تم تسجيل الخروج" },
  },
  {
    path: "/system-selector",
    name: "SystemSelector",
    component: shared.SystemSelector,
    meta: { requiresAuth: true, title: "اختيار الانظمة", requiresSSO: true },
  },
  {
    path: "/index",
    name: "Index",
    component: shared.SystemSelector,
    meta: { requiresAuth: true, title: "عرض الانظمة" },
  },
];

var routes_paths = {
  path: "/",
  name: "home",
  component: index,
  props: {
    name_ar: "الرئيسية",
    name_en: "home",
  },
  children: [
    {
      path: "",
      name: "dash-board",
      component: DashBoard,
      meta: { requiresAuth: true },
    },
    {
      path: "screen",
      name: "screen",
      redirect: { name: "dash-board" },
      meta: { requiresAuth: true },
    },
    {
      path: "screen-view",
      name: "screen-view",
      component: shared.ScreenView,

      meta: { requiresAuth: true },
    },
    {
      path: "omr-submissions/:id",
      name: "omr-submission-detail-path",
      component: () => import("../pages/OMRSystem/OMRSubmissionDetailView.vue"),
      meta: { requiresAuth: true, title: "تفاصيل تصحيح ورقة الإجابة" },
      props: true,
    },
    {
      path: "omr-submission-detail/:id",
      name: "omr-submission-detail-alias",
      component: () => import("../pages/OMRSystem/OMRSubmissionDetailView.vue"),
      meta: { requiresAuth: true, title: "تفاصيل تصحيح ورقة الإجابة" },
      props: true,
    },
    {
      path: "omr-submission-detail",
      name: "omr-submission-detail-query",
      component: () => import("../pages/OMRSystem/OMRSubmissionDetailView.vue"),
      meta: { requiresAuth: true, title: "تفاصيل تصحيح ورقة الإجابة" },
      props: true,
    },
    {
      path: "instructions",
      name: "instructions",
      component: shared.InstructionsView,
      meta: { requiresAuth: true },
    },
    // الشاشات غير المسجلة في جدول screen أو التي لم تُضف بعد:
    {
      path: "omr-scan-archive",
      name: "omr-scan-archive-direct",
      component: () => import("../pages/OMRSystem/OMRScanArchiveView.vue"),
      meta: { requiresAuth: true, title: "مركز السحب والأرشفة والتنظيم" },
    },
    {
      path: "omr-archive-grading",
      name: "omr-archive-grading-direct",
      component: () => import("../pages/OMRSystem/OMRArchiveGradingView.vue"),
      meta: { requiresAuth: true, title: "التصحيح الآلي من الأرشيف" },
    },
    {
      path: "omr-archive-review",
      name: "omr-archive-review-direct",
      component: () => import("../pages/OMRSystem/OMRArchiveReviewView.vue"),
      meta: { requiresAuth: true, title: "المراجعة والتدقيق (الأرشيف)" },
    },
    {
      path: "omr-scanner",
      name: "omr-scanner-direct",
      component: () => import("../pages/OMRSystem/OMRScanningView.vue"),
      meta: { requiresAuth: true, title: "المسح والتصحيح الآلي" },
    },
    {
      path: "omr-scoring-policy",
      name: "omr-scoring-policy-direct",
      component: () => import("../pages/OMRSystem/OMRScoringPolicyView.vue"),
      meta: { requiresAuth: true, title: "سياسات التصحيح واحتساب الدرجات" },
    },
    {
      path: "omr-telemetry",
      name: "omr-telemetry-direct",
      component: () => import("../pages/OMRSystem/components/OMRTelemetryMonitor.vue"),
      meta: { requiresAuth: true, title: "مراقبة الأداء والعتاد والذكاء الاصطناعي" },
    },
    {
      path: "omr-external-calibrator",
      name: "omr-external-calibrator-direct",
      component: () => import("../pages/OMRSystem/components/ExternalSheetCalibratorPanel.vue"),
      meta: { requiresAuth: true, title: "معايرة أوراق الوزارة الخارجية" },
    },
    {
      path: "omr-model-arena",
      name: "omr-model-arena-direct",
      component: () => import("../pages/OMRSystem/components/OMRModelArenaView.vue"),
      meta: { requiresAuth: true, title: "مختبر مقارنة النماذج الخام (YOLOv8 vs CNN)" },
    },
    {
      path: "omr-remark-auditor",
      name: "omr-remark-auditor-direct",
      component: () => import("../pages/OMRSystem/components/OMRRemarkAuditorView.vue"),
      meta: { requiresAuth: true, title: "مدقّق Remark والمجلد الصناعي" },
    },
    {
      path: "reports-rejected-questions",
      name: "reports-rejected-questions",
      component: () => import("../pages/Reports/RejectedQuestionsReportView.vue"),
      meta: { requiresAuth: true, title: "تقرير الأسئلة المرفوضة" },
    },
    {
      path: "control-gate-sync",
      name: "control-gate-sync",
      component: () => import("../pages/SystemAdmin/Schools/Sync/ControlGateSyncView.vue"),
      meta: { requiresAuth: true, title: "المزامنة الشبكية المباشرة مع الكنترول" },
    },
    {
      path: "school-objectives",
      name: "school-objectives",
      component: () => import("../pages/SystemAdmin/Schools/LearningOutcomes/LearningOutcomesView.vue"),
      meta: { requiresAuth: true, title: "أهداف الوحدات والدروس (التعليم العام والصم والبكم)" },
    },
    {
      path: "learning-outcomes",
      name: "learning-outcomes",
      component: () => import("../pages/SystemAdmin/Schools/LearningOutcomes/LearningOutcomesView.vue"),
      meta: { requiresAuth: true, title: "أهداف الوحدات والدروس (التعليم العام والصم والبكم)" },
    },
    {
      path: "/:pathMatch(.*)*",
      name: "NotFound",
      component: DashBoard,
    },
  ],
};

const router = createRouter({
  history: createWebHistory(),
  routes: [...routes, routes_paths],
});

shared.routers(router);

// Workaround without modifying Core (shared-project-v4/src/router/index.js:17):
// Core only sets `state.current_system` when it is falsy, so cross-system
// redirects (e.g. question-bank-import [sys 1] -> exams-models [sys 3]) leave
// SideBar stuck on the previous system.
router.afterEach((to) => {
  const targetSys = to?.meta?.system;
  if (targetSys && state.current_system !== targetSys) {
    state.current_system = targetSys;
  }
});

export default router;
