<template>
  <div class="sync-jobs-panel">
    <div class="sr-only" role="status" aria-live="polite">{{ liveAnnouncement }}</div>

    <!-- Slim Active / Recent Background Jobs Strip -->
    <v-card
      v-if="hasVisibleJobs || showRecentPanel"
      class="jobs-bar-card mb-3 pa-3"
      variant="outlined"
      rounded="lg"
    >
      <div class="d-flex align-center justify-space-between gap-2 mb-2 flex-wrap">
        <div class="d-flex align-center gap-2 flex-wrap">
          <v-icon
            :icon="hasActiveWork ? 'mdi-sync' : failedCount > 0 ? 'mdi-alert-circle-outline' : 'mdi-check-circle-outline'"
            :color="hasActiveWork ? 'primary' : failedCount > 0 ? 'error' : 'teal'"
            size="18"
            :class="{ 'jobs-spin': hasActiveWork }"
          />
          <span class="text-body-2 font-weight-bold">
            {{ hasActiveWork ? "جاري المزامنة بالخلفية" : "حالة المزامنة بالخلفية" }}
          </span>
          <v-chip v-if="activeCount > 0" size="x-small" color="primary" variant="flat">
            {{ activeCount }} يعمل
          </v-chip>
          <v-chip v-if="pausedCount > 0" size="x-small" color="amber-darken-2" variant="tonal">
            {{ pausedCount }} متوقف
          </v-chip>
          <v-chip v-if="failedCount > 0" size="x-small" color="error" variant="tonal">
            {{ failedCount }} فشل
          </v-chip>
          <span v-if="hasActiveWork" class="text-caption opacity-60">
            تستمر تلقائياً حتى لو حدّثت الصفحة
          </span>
        </div>

        <div class="d-flex align-center gap-1">
          <v-btn
            icon
            size="x-small"
            variant="text"
            color="primary"
            :loading="loadingJobs"
            aria-label="تحديث"
            @click="fetchJobs({ includeRecent: showRecentPanel })"
          >
            <v-icon icon="mdi-refresh" size="16" />
            <v-tooltip activator="parent" location="top">تحديث</v-tooltip>
          </v-btn>
          <v-btn
            v-if="hasDismissibleItems"
            size="x-small"
            variant="text"
            color="grey"
            @click="dismissCompleted"
          >
            مسح المنتهية
          </v-btn>
          <v-btn
            v-if="!hasActiveWork"
            icon
            size="x-small"
            variant="text"
            color="grey"
            aria-label="إغلاق"
            @click="showRecentPanel = false"
          >
            <v-icon icon="mdi-close" size="16" />
          </v-btn>
        </div>
      </div>

      <div
        v-if="!hasVisibleJobs && !loadingJobs"
        class="text-caption opacity-60 py-1 text-center"
      >
        لا توجد مهام خلفية حالياً
      </div>

      <!-- Pipelines (Compact Rows with Live Child Screen Progress & Non-Blocking Issue Chips) -->
      <div
        v-for="pipe in visiblePipelines"
        :key="'pipe-' + pipe.id"
        class="job-row mb-2 px-3 py-2"
      >
        <div class="d-flex align-center justify-space-between gap-2 flex-wrap">
          <div class="d-flex align-center gap-2 flex-wrap">
            <v-chip size="x-small" color="deep-purple" variant="tonal">
              {{ isPullJob(pipe) ? "سحب مجموعة" : "دفع مجموعة" }}
            </v-chip>
            <span class="text-body-2 font-weight-bold">
              {{ pipe.group_name || `#${pipe.fk_sync_group}` }}
            </span>
            <v-chip size="x-small" :color="jobStatusColor(pipe.status)" variant="flat">
              {{ jobStatusLabel(pipe.status) }}
            </v-chip>
            <span class="text-caption opacity-80">
              <strong>{{ pipe.completed_screens }}</strong> / <strong>{{ pipe.total_screens }}</strong> شاشة
              <template v-if="pipe.failed_screens > 0">
                • <span class="text-error font-weight-bold">{{ pipe.failed_screens }} فشل</span>
              </template>
            </span>
            <v-chip
              v-if="pipe.active_child_job && isActiveStatus(pipe.status)"
              size="x-small"
              color="primary"
              variant="tonal"
              class="font-weight-bold"
            >
              الحالية: {{ resolveChildScreenName(pipe.active_child_job) }}
              <template v-if="pipe.active_child_job.total_records > 0">
                ({{ Math.round(pipe.active_child_job.progress_percent || 0) }}% •
                {{ formatNum(pipe.active_child_job.processed_records) }}/{{ formatNum(pipe.active_child_job.total_records) }})
              </template>
              <template v-else-if="pipe.active_child_job.progress_percent > 0">
                ({{ Math.round(pipe.active_child_job.progress_percent) }}%)
              </template>
            </v-chip>
          </div>

          <div class="d-flex align-center gap-1">
            <span class="text-caption font-weight-bold text-primary me-1">
              {{ effectivePipelinePercent(pipe) }}%
            </span>
            <v-btn
              v-if="isPausable(pipe.status)"
              icon
              size="x-small"
              variant="tonal"
              color="amber-darken-2"
              :loading="isActionLoading(pipe.id, 'pause')"
              :disabled="isRowBusy(pipe.id) && !isActionLoading(pipe.id, 'pause')"
              @click="controlPipeline(pipe, 'pause')"
            >
              <v-icon icon="mdi-pause" size="15" />
              <v-tooltip activator="parent" location="top">إيقاف مؤقت</v-tooltip>
            </v-btn>
            <v-btn
              v-if="isResumable(pipe.status)"
              icon
              size="x-small"
              variant="tonal"
              color="teal"
              :loading="isActionLoading(pipe.id, 'resume')"
              :disabled="isRowBusy(pipe.id) && !isActionLoading(pipe.id, 'resume')"
              @click="controlPipeline(pipe, 'resume')"
            >
              <v-icon icon="mdi-play" size="15" />
              <v-tooltip activator="parent" location="top">استئناف</v-tooltip>
            </v-btn>
            <v-btn
              v-if="isCancellable(pipe.status)"
              icon
              size="x-small"
              variant="tonal"
              color="error"
              :loading="isActionLoading(pipe.id, 'cancel')"
              :disabled="isRowBusy(pipe.id) && !isActionLoading(pipe.id, 'cancel')"
              @click="controlPipeline(pipe, 'cancel')"
            >
              <v-icon icon="mdi-stop" size="15" />
              <v-tooltip activator="parent" location="top">إلغاء</v-tooltip>
            </v-btn>
            <v-btn
              v-if="!isActiveStatus(pipe.status)"
              icon
              size="x-small"
              variant="text"
              color="grey"
              :loading="isActionLoading(pipe.id, 'dismiss')"
              :disabled="isRowBusy(pipe.id) && !isActionLoading(pipe.id, 'dismiss')"
              @click="dismissItem(pipe, true)"
            >
              <v-icon icon="mdi-close" size="15" />
              <v-tooltip activator="parent" location="top">إخفاء</v-tooltip>
            </v-btn>
          </div>
        </div>

        <progress
          class="sync-native-progress mt-2"
          :class="'tone-' + jobStatusColor(pipe.status)"
          :value="pipe.total_screens > 0 ? effectivePipelinePercent(pipe) : undefined"
          max="100"
          :aria-label="pipe.group_name || 'تقدم المجموعة'"
        />

        <!-- Compact non-blocking failed/partial screen chips (hover for exact reason) -->
        <div
          v-if="getPipelineIssues(pipe).length > 0"
          class="d-flex align-center gap-1 flex-wrap mt-2"
        >
          <v-chip
            v-for="(issue, iIdx) in getPipelineIssues(pipe).slice(0, 6)"
            :key="'iss-' + pipe.id + '-' + iIdx"
            size="x-small"
            :color="issue.status === 'PARTIAL' ? 'amber-darken-2' : 'error'"
            variant="tonal"
          >
            <v-icon
              :icon="issue.status === 'PARTIAL' ? 'mdi-alert-outline' : 'mdi-alert-circle-outline'"
              size="12"
              start
            />
            {{ issue.screen_name }}
            <template v-if="issue.failed_count > 0"> ({{ issue.failed_count }})</template>
            <v-tooltip v-if="issue.error" activator="parent" location="top" max-width="380">
              {{ cleanErrorText(issue.error) }}
            </v-tooltip>
          </v-chip>
          <span
            v-if="getPipelineIssues(pipe).length > 6"
            class="text-caption opacity-70"
          >
            +{{ getPipelineIssues(pipe).length - 6 }} شاشات أخرى
          </span>
        </div>
        <div
          v-else-if="pipe.last_error"
          class="job-error-line mt-1 text-caption text-error text-truncate"
          :title="pipe.last_error"
        >
          <v-icon icon="mdi-alert-circle-outline" size="14" class="me-1" />
          {{ cleanErrorText(pipe.last_error) }}
        </div>
      </div>

      <!-- Standalone Screen Jobs (skip duplicates already shown inside an active visible Pipeline) -->
      <div
        v-for="job in visibleStandaloneJobs"
        :key="'job-' + job.id"
        class="job-row mb-2 px-3 py-2"
      >
        <div class="d-flex align-center justify-space-between gap-2 flex-wrap">
          <div class="d-flex align-center gap-2 flex-wrap">
            <v-chip
              size="x-small"
              :color="isPullJob(job) ? 'secondary' : 'primary'"
              variant="tonal"
            >
              {{ isPullJob(job) ? "سحب" : "دفع" }}
            </v-chip>
            <span class="text-body-2 font-weight-bold">
              {{ resolveScreenName(job) }}
            </span>
            <v-chip size="x-small" :color="jobStatusColor(job.status)" variant="flat">
              {{ jobStatusLabel(job.status) }}
            </v-chip>
            <span class="text-caption opacity-70">
              {{ formatNum(job.processed_records) }}
              <template v-if="job.total_records > 0">
                / {{ formatNum(job.total_records) }} سجل
              </template>
              <template v-if="job.failed_count > 0">
                • <span class="text-error font-weight-bold">{{ formatNum(job.failed_count) }} فشل</span>
              </template>
            </span>
          </div>

          <div class="d-flex align-center gap-1">
            <span v-if="isDeterminateJob(job)" class="text-caption font-weight-bold text-primary me-1">
              {{ Math.round(job.progress_percent || 0) }}%
            </span>
            <v-btn
              v-if="isPausable(job.status)"
              icon
              size="x-small"
              variant="tonal"
              color="amber-darken-2"
              :loading="isActionLoading(job.id, 'pause')"
              :disabled="isRowBusy(job.id) && !isActionLoading(job.id, 'pause')"
              @click="controlJob(job, 'pause')"
            >
              <v-icon icon="mdi-pause" size="15" />
              <v-tooltip activator="parent" location="top">إيقاف مؤقت</v-tooltip>
            </v-btn>
            <v-btn
              v-if="isResumable(job.status)"
              icon
              size="x-small"
              variant="tonal"
              color="teal"
              :loading="isActionLoading(job.id, 'resume')"
              :disabled="isRowBusy(job.id) && !isActionLoading(job.id, 'resume')"
              @click="controlJob(job, 'resume')"
            >
              <v-icon icon="mdi-play" size="15" />
              <v-tooltip activator="parent" location="top">استئناف</v-tooltip>
            </v-btn>
            <v-btn
              v-if="isRetryFailedEligible(job)"
              icon
              size="x-small"
              variant="tonal"
              color="deep-orange"
              :loading="isActionLoading(job.id, 'retry-failed')"
              :disabled="isRowBusy(job.id) && !isActionLoading(job.id, 'retry-failed')"
              @click="controlJob(job, 'retry-failed')"
            >
              <v-icon icon="mdi-restart-alert" size="15" />
              <v-tooltip activator="parent" location="top">
                إعادة الفاشلة ({{ job.failed_count }})
              </v-tooltip>
            </v-btn>
            <v-btn
              v-if="isCancellable(job.status)"
              icon
              size="x-small"
              variant="tonal"
              color="error"
              :loading="isActionLoading(job.id, 'cancel')"
              :disabled="isRowBusy(job.id) && !isActionLoading(job.id, 'cancel')"
              @click="controlJob(job, 'cancel')"
            >
              <v-icon icon="mdi-stop" size="15" />
              <v-tooltip activator="parent" location="top">إلغاء</v-tooltip>
            </v-btn>
            <v-btn
              v-if="!isActiveStatus(job.status)"
              icon
              size="x-small"
              variant="text"
              color="grey"
              :loading="isActionLoading(job.id, 'dismiss')"
              :disabled="isRowBusy(job.id) && !isActionLoading(job.id, 'dismiss')"
              @click="dismissItem(job, false)"
            >
              <v-icon icon="mdi-close" size="15" />
              <v-tooltip activator="parent" location="top">إخفاء</v-tooltip>
            </v-btn>
          </div>
        </div>

        <progress
          class="sync-native-progress mt-2"
          :class="'tone-' + jobStatusColor(job.status)"
          :value="isDeterminateJob(job) ? job.progress_percent : undefined"
          max="100"
          :aria-label="resolveScreenName(job)"
        />

        <div
          v-if="job.last_error"
          class="job-error-line mt-1 text-caption text-error text-truncate"
          :title="job.last_error"
        >
          <v-icon icon="mdi-alert-circle-outline" size="14" class="me-1" />
          {{ cleanErrorText(job.last_error) }}
        </div>
      </div>
    </v-card>
  </div>
</template>

<script>
const ACTIVE_STATUSES = new Set(["QUEUED", "RUNNING", "PAUSING", "CANCELLING"]);
const PAUSABLE_STATUSES = new Set(["QUEUED", "RUNNING"]);
const RESUMABLE_STATUSES = new Set(["PAUSED", "FAILED", "PARTIAL"]);
const TERMINAL_STATUSES = new Set(["COMPLETED", "PARTIAL", "FAILED", "CANCELLED"]);

export default {
  name: "SyncJobsAndSettingsPanel",
  props: {
    screensMap: {
      type: Object,
      default: () => ({}),
    },
  },
  emits: [
    "refresh-screens",
    "jobs-summary",
    "active-screen-progress",
    "active-group-progress",
    "screen-issues",
  ],
  data() {
    return {
      jobs: [],
      pipelines: [],
      loadingJobs: false,
      actionLoading: {},
      pollTimer: null,
      pollTick: 0,
      showRecentPanel: false,
      dismissedIds: new Set(),
      previouslyActiveIds: new Set(),
      recentWatchedIds: new Set(),
      lastPipelineCompleted: {},
      liveAnnouncement: "",
    };
  },
  computed: {
    visiblePipelines() {
      return this.pipelines
        .filter((p) => !this.dismissedIds.has("pipe:" + p.id))
        .filter(
          (p) =>
            this.showRecentPanel ||
            ACTIVE_STATUSES.has(p.status) ||
            p.status === "PAUSED" ||
            this.recentWatchedIds.has("pipe:" + p.id)
        )
        .slice(0, 3);
    },
    visiblePipelineIdSet() {
      return new Set(this.visiblePipelines.map((p) => p.id));
    },
    visibleJobs() {
      return this.jobs
        .filter((j) => !this.dismissedIds.has(j.id))
        .filter(
          (j) =>
            this.showRecentPanel ||
            ACTIVE_STATUSES.has(j.status) ||
            j.status === "PAUSED" ||
            this.recentWatchedIds.has(j.id)
        )
        .slice(0, 8);
    },
    visibleStandaloneJobs() {
      return this.visibleJobs
        .filter((j) => !j.fk_pipeline || !this.visiblePipelineIdSet.has(j.fk_pipeline))
        .slice(0, 6);
    },
    hasVisibleJobs() {
      return this.visibleStandaloneJobs.length > 0 || this.visiblePipelines.length > 0;
    },
    hasDismissibleItems() {
      return (
        this.visibleStandaloneJobs.some((j) => !ACTIVE_STATUSES.has(j.status)) ||
        this.visiblePipelines.some((p) => !ACTIVE_STATUSES.has(p.status))
      );
    },
    activeCount() {
      return (
        this.visibleStandaloneJobs.filter((j) => ACTIVE_STATUSES.has(j.status)).length +
        this.visiblePipelines.filter((p) => ACTIVE_STATUSES.has(p.status)).length
      );
    },
    pausedCount() {
      return (
        this.visibleStandaloneJobs.filter((j) => j.status === "PAUSED").length +
        this.visiblePipelines.filter((p) => p.status === "PAUSED").length
      );
    },
    failedCount() {
      return (
        this.visibleStandaloneJobs.filter((j) => j.status === "FAILED").length +
        this.visiblePipelines.filter((p) => p.status === "FAILED" || Number(p.failed_screens || 0) > 0).length
      );
    },
    hasActiveWork() {
      return (
        this.jobs.some((j) => ACTIVE_STATUSES.has(j.status)) ||
        this.pipelines.some((p) => ACTIVE_STATUSES.has(p.status))
      );
    },
  },
  mounted() {
    this.fetchJobs({ includeRecent: false });
  },
  beforeUnmount() {
    this.stopPolling();
  },
  methods: {
    notify(type, message) {
      const cleaned =
        message && String(message).trim() !== "" && String(message).trim() !== "None"
          ? String(message)
          : "تم التنفيذ";
      if (typeof this.$snack === "function") {
        this.$snack(type === "error" ? "errorData" : type, { message: cleaned });
      }
    },
    isActionLoading(id, actionName) {
      return Boolean(this.actionLoading[`${id}:${actionName}`]);
    },
    isRowBusy(id) {
      const prefix = `${id}:`;
      return Object.keys(this.actionLoading).some(
        (k) => k.startsWith(prefix) && Boolean(this.actionLoading[k])
      );
    },
    setActionLoading(id, actionName, val) {
      const key = `${id}:${actionName}`;
      this.actionLoading = { ...this.actionLoading, [key]: val };
    },
    formatNum(val) {
      return Number(val || 0).toLocaleString();
    },
    isPullJob(job) {
      return String(job?.direction || "").toUpperCase() === "PULL";
    },
    isActiveStatus(status) {
      return ACTIVE_STATUSES.has(status);
    },
    isPausable(status) {
      return PAUSABLE_STATUSES.has(status);
    },
    isResumable(status) {
      return RESUMABLE_STATUSES.has(status);
    },
    isCancellable(status) {
      return ACTIVE_STATUSES.has(status) || status === "PAUSED";
    },
    isRetryFailedEligible(job) {
      return TERMINAL_STATUSES.has(job.status) && Number(job.failed_count || 0) > 0;
    },
    isDeterminateJob(job) {
      return Number(job.total_records || 0) > 0 || TERMINAL_STATUSES.has(job.status);
    },
    resolveScreenName(job) {
      const fromMap = this.screensMap?.[job?.fk_sync_screen];
      if (fromMap) return fromMap;
      const apiName = String(job?.screen_name || "").trim();
      if (apiName && !/^Screen #\d+$/i.test(apiName)) return apiName;
      return `شاشة #${job?.fk_sync_screen || ""}`;
    },
    resolveChildScreenName(child) {
      if (!child) return "";
      const fromMap = this.screensMap?.[child.screen_id];
      if (fromMap) return fromMap;
      const apiName = String(child.screen_name || "").trim();
      if (apiName && !/^Screen #\d+$/i.test(apiName)) return apiName;
      return `شاشة #${child.screen_id || ""}`;
    },
    effectivePipelinePercent(pipe) {
      const total = Number(pipe?.total_screens || 0);
      if (total <= 0) return Math.round(pipe?.progress_percent || 0);
      const done = Number(pipe?.completed_screens || 0) + Number(pipe?.failed_screens || 0);
      let frac = 0;
      if (this.isActiveStatus(pipe?.status) && pipe?.active_child_job) {
        const childPct = Math.max(0, Math.min(100, Number(pipe.active_child_job.progress_percent || 0)));
        frac = childPct / 100;
      }
      return Math.min(100, Math.round(((done + frac) / total) * 100));
    },
    getPipelineIssues(pipe) {
      const issues = pipe?.metadata?.screen_issues;
      return Array.isArray(issues) ? issues : [];
    },
    cleanErrorText(msg) {
      const s = String(msg || "");
      if (s.includes("WinError 10061") || s.includes("Celery/RabbitMQ")) {
        return "خدمة الخلفية غير متاحة حالياً";
      }
      return s.length > 160 ? s.slice(0, 160) + "…" : s;
    },
    jobStatusColor(status) {
      switch (status) {
        case "QUEUED":
          return "info";
        case "RUNNING":
          return "primary";
        case "PAUSING":
        case "PAUSED":
          return "amber-darken-2";
        case "CANCELLING":
          return "deep-orange";
        case "COMPLETED":
          return "teal";
        case "PARTIAL":
          return "warning";
        case "FAILED":
          return "error";
        case "CANCELLED":
          return "grey";
        default:
          return "primary";
      }
    },
    jobStatusLabel(status) {
      const map = {
        QUEUED: "انتظار",
        RUNNING: "يعمل",
        PAUSING: "إيقاف...",
        PAUSED: "متوقف",
        CANCELLING: "إلغاء...",
        COMPLETED: "مكتمل",
        PARTIAL: "مكتمل جزئياً",
        FAILED: "فشل",
        CANCELLED: "ملغى",
      };
      return map[status] || status;
    },
    extractList(resp) {
      const payload = resp?.data?.data ?? resp?.data;
      if (Array.isArray(payload)) return payload;
      if (Array.isArray(payload?.results)) return payload.results;
      return [];
    },
    emitSummary() {
      this.$emit("jobs-summary", {
        activeCount: this.activeCount,
        pausedCount: this.pausedCount,
        failedCount: this.failedCount,
        totalVisible: this.visibleStandaloneJobs.length + this.visiblePipelines.length,
      });

      const progressByScreen = {};
      for (const j of this.jobs) {
        if (ACTIVE_STATUSES.has(j.status) || j.status === "PAUSED") {
          progressByScreen[j.fk_sync_screen] = {
            jobId: j.id,
            pipelineId: j.fk_pipeline || null,
            percent: Math.round(j.progress_percent || 0),
            status: j.status,
            direction: String(j.direction || "push").toLowerCase(),
            processed: j.processed_records || 0,
            total: j.total_records || 0,
          };
        }
      }
      for (const p of this.pipelines) {
        if (ACTIVE_STATUSES.has(p.status) && p.active_child_job?.screen_id) {
          const c = p.active_child_job;
          progressByScreen[c.screen_id] = {
            jobId: c.id,
            pipelineId: p.id,
            percent: Math.round(c.progress_percent || 0),
            status: c.status || "RUNNING",
            direction: String(p.direction || "push").toLowerCase(),
            processed: c.processed_records || 0,
            total: c.total_records || 0,
          };
        }
      }
      this.$emit("active-screen-progress", progressByScreen);

      const progressByGroup = {};
      for (const p of this.pipelines) {
        if (ACTIVE_STATUSES.has(p.status) || p.status === "PAUSED") {
          progressByGroup[p.fk_sync_group] = {
            completed: Number(p.completed_screens || 0),
            total: Number(p.total_screens || 0),
            failed: Number(p.failed_screens || 0),
            percent: this.effectivePipelinePercent(p),
            status: p.status,
            screenName: p.active_child_job ? this.resolveChildScreenName(p.active_child_job) : "",
          };
        }
      }
      this.$emit("active-group-progress", progressByGroup);

      // Map screen-level failures/partials so rows show a clean inline status + tooltip
      const screenIssues = {};
      for (const p of this.visiblePipelines) {
        for (const iss of this.getPipelineIssues(p)) {
          if (iss?.screen_id) {
            screenIssues[iss.screen_id] = {
              status: iss.status,
              error: this.cleanErrorText(iss.error || ""),
              failed_count: Number(iss.failed_count || 0),
            };
          }
        }
      }
      for (const j of this.visibleStandaloneJobs) {
        if ((j.status === "FAILED" || j.status === "PARTIAL") && j.fk_sync_screen) {
          screenIssues[j.fk_sync_screen] = {
            status: j.status,
            error: this.cleanErrorText(j.last_error || ""),
            failed_count: Number(j.failed_count || 0),
          };
        }
      }
      this.$emit("screen-issues", screenIssues);
    },
    togglePanel() {
      if (this.showRecentPanel && !this.hasActiveWork) {
        this.showRecentPanel = false;
        return;
      }
      this.dismissedIds = new Set();
      this.showRecentPanel = true;
      this.fetchJobs({ includeRecent: true });
    },
    async fetchJobs({ includeRecent = false } = {}) {
      if (this.loadingJobs) return;
      try {
        this.loadingJobs = true;
        const jobParams = includeRecent ? { limit: 15 } : { active: "true" };
        const [jobsRes, pipesRes] = await Promise.all([
          this.$axios("sync/jobs/", { params: jobParams, skipInterceptor: true }).catch(() => null),
          this.$axios("sync/pipelines/", { params: jobParams, skipInterceptor: true }).catch(() => null),
        ]);

        const fetchedJobs = jobsRes ? this.extractList(jobsRes) : [];
        const fetchedPipes = pipesRes ? this.extractList(pipesRes) : [];

        // If any previously active job or pipeline just completed/failed, fetch final record so it stays visible!
        let nextJobs = fetchedJobs;
        let nextPipes = fetchedPipes;

        if (!includeRecent && this.previouslyActiveIds.size > 0) {
          const activeJobIds = new Set(fetchedJobs.map((j) => j.id));
          const activePipeIds = new Set(fetchedPipes.map((p) => "pipe:" + p.id));

          const missingJob = Array.from(this.previouslyActiveIds).some(
            (id) => !String(id).startsWith("pipe:") && !activeJobIds.has(id)
          );
          const missingPipe = Array.from(this.previouslyActiveIds).some(
            (id) => String(id).startsWith("pipe:") && !activePipeIds.has(id)
          );

          const [recentJobsRes, recentPipesRes] = await Promise.all([
            missingJob
              ? this.$axios("sync/jobs/", { params: { limit: 15 }, skipInterceptor: true }).catch(() => null)
              : Promise.resolve(null),
            missingPipe
              ? this.$axios("sync/pipelines/", { params: { limit: 8 }, skipInterceptor: true }).catch(() => null)
              : Promise.resolve(null),
          ]);

          if (recentJobsRes) {
            const byId = new Map();
            fetchedJobs.forEach((j) => byId.set(j.id, j));
            this.extractList(recentJobsRes).forEach((j) => {
              if (this.previouslyActiveIds.has(j.id) || this.recentWatchedIds.has(j.id)) {
                byId.set(j.id, j);
              }
            });
            nextJobs = Array.from(byId.values());
          }
          if (recentPipesRes) {
            const byId = new Map();
            fetchedPipes.forEach((p) => byId.set(p.id, p));
            this.extractList(recentPipesRes).forEach((p) => {
              const pk = "pipe:" + p.id;
              if (this.previouslyActiveIds.has(pk) || this.recentWatchedIds.has(pk)) {
                byId.set(p.id, p);
              }
            });
            nextPipes = Array.from(byId.values());
          }
        }

        // Preserve any previously watched completed/failed items until dismissed
        if (!includeRecent && this.recentWatchedIds.size > 0) {
          const nextJobIds = new Set(nextJobs.map((j) => j.id));
          for (const oldJ of this.jobs) {
            if (this.recentWatchedIds.has(oldJ.id) && !nextJobIds.has(oldJ.id) && !this.dismissedIds.has(oldJ.id)) {
              nextJobs.push(oldJ);
            }
          }
          const nextPipeIds = new Set(nextPipes.map((p) => p.id));
          for (const oldP of this.pipelines) {
            const pk = "pipe:" + oldP.id;
            if (this.recentWatchedIds.has(pk) && !nextPipeIds.has(oldP.id) && !this.dismissedIds.has(pk)) {
              nextPipes.push(oldP);
            }
          }
        }

        this.jobs = nextJobs;
        this.pipelines = nextPipes;

        let anyJustFinished = false;
        const nextActive = new Set();
        for (const j of this.jobs) {
          if (ACTIVE_STATUSES.has(j.status)) {
            nextActive.add(j.id);
            this.recentWatchedIds.add(j.id);
          } else if (this.previouslyActiveIds.has(j.id)) {
            anyJustFinished = true;
            this.recentWatchedIds.add(j.id);
            this.liveAnnouncement = `${this.resolveScreenName(j)}: ${this.jobStatusLabel(j.status)}`;
          }
        }
        for (const p of this.pipelines) {
          const pk = "pipe:" + p.id;
          const prevDone = this.lastPipelineCompleted[p.id];
          const curDone = Number(p.completed_screens || 0) + Number(p.failed_screens || 0);
          if (prevDone !== undefined && curDone > prevDone) {
            anyJustFinished = true;
          }
          this.lastPipelineCompleted[p.id] = curDone;
          if (ACTIVE_STATUSES.has(p.status)) {
            nextActive.add(pk);
            this.recentWatchedIds.add(pk);
          } else if (this.previouslyActiveIds.has(pk)) {
            anyJustFinished = true;
            this.recentWatchedIds.add(pk);
            this.liveAnnouncement = `${p.group_name || ""}: ${this.jobStatusLabel(p.status)}`;
          }
        }
        this.previouslyActiveIds = nextActive;

        if (anyJustFinished) {
          this.$emit("refresh-screens");
        }
        this.emitSummary();

        if (this.hasActiveWork) {
          this.startPolling();
        } else {
          this.stopPolling();
        }
      } finally {
        this.loadingJobs = false;
      }
    },
    trackNewJob(job) {
      if (!job || !job.id) {
        this.fetchJobs({ includeRecent: true });
        return;
      }
      this.dismissedIds.delete(job.id);
      const idx = this.jobs.findIndex((j) => j.id === job.id);
      if (idx >= 0) this.jobs.splice(idx, 1, job);
      else this.jobs.unshift(job);
      this.previouslyActiveIds.add(job.id);
      this.recentWatchedIds.add(job.id);
      this.emitSummary();
      this.startPolling();
    },
    trackNewPipeline(pipe) {
      if (!pipe || !pipe.id) {
        this.fetchJobs({ includeRecent: true });
        return;
      }
      const pk = "pipe:" + pipe.id;
      this.dismissedIds.delete(pk);
      const idx = this.pipelines.findIndex((p) => p.id === pipe.id);
      if (idx >= 0) this.pipelines.splice(idx, 1, pipe);
      else this.pipelines.unshift(pipe);
      this.previouslyActiveIds.add(pk);
      this.recentWatchedIds.add(pk);
      this.emitSummary();
      this.startPolling();
    },
    startPolling() {
      if (this.pollTimer) return;
      this.pollTimer = setTimeout(async () => {
        this.pollTimer = null;
        if (!this.hasActiveWork) return;
        await this.fetchJobs({ includeRecent: false });
        if (this.hasActiveWork) {
          this.startPolling();
        }
      }, 1500);
    },
    stopPolling() {
      if (this.pollTimer) {
        clearTimeout(this.pollTimer);
        this.pollTimer = null;
      }
    },
    async dismissItem(item, isPipeline) {
      this.setActionLoading(item.id, "dismiss", true);
      try {
        const key = isPipeline ? "pipe:" + item.id : item.id;
        this.dismissedIds.add(key);
        this.recentWatchedIds.delete(key);
        if (item.status === "FAILED" || item.status === "PARTIAL") {
          const endpoint = isPipeline
            ? `sync/pipelines/${item.id}/cancel/`
            : `sync/jobs/${item.id}/cancel/`;
          await this.$axios.post(endpoint, {}, { skipInterceptor: true }).catch(() => null);
        }
        if (!this.hasVisibleJobs) {
          this.showRecentPanel = false;
        }
        this.emitSummary();
      } finally {
        this.setActionLoading(item.id, "dismiss", false);
      }
    },
    dismissCompleted() {
      this.jobs.forEach((j) => {
        if (!ACTIVE_STATUSES.has(j.status)) {
          this.dismissedIds.add(j.id);
          this.recentWatchedIds.delete(j.id);
        }
      });
      this.pipelines.forEach((p) => {
        if (!ACTIVE_STATUSES.has(p.status)) {
          const pk = "pipe:" + p.id;
          this.dismissedIds.add(pk);
          this.recentWatchedIds.delete(pk);
        }
      });
      this.showRecentPanel = false;
      this.emitSummary();
    },
    async controlJob(job, actionName) {
      try {
        this.setActionLoading(job.id, actionName, true);
        const res = await this.$axios.post(
          `sync/jobs/${job.id}/${actionName}/`,
          {},
          { skipInterceptor: true }
        );
        this.notify("success", res?.data?.message || "تم التنفيذ");
        const updated = res?.data?.data;
        if (updated && updated.id) {
          this.trackNewJob(updated);
        }
        await this.fetchJobs({ includeRecent: this.showRecentPanel });
      } catch (error) {
        const msg = error?.response?.data?.message || "تعذّر تنفيذ الأمر";
        this.notify("error", msg);
      } finally {
        this.setActionLoading(job.id, actionName, false);
      }
    },
    async controlPipeline(pipe, actionName) {
      try {
        this.setActionLoading(pipe.id, actionName, true);
        const res = await this.$axios.post(
          `sync/pipelines/${pipe.id}/${actionName}/`,
          {},
          { skipInterceptor: true }
        );
        this.notify("success", res?.data?.message || "تم التنفيذ");
        const updated = res?.data?.data;
        if (updated && updated.id) {
          this.trackNewPipeline(updated);
        }
        await this.fetchJobs({ includeRecent: this.showRecentPanel });
      } catch (error) {
        const msg = error?.response?.data?.message || "تعذّر تنفيذ الأمر";
        this.notify("error", msg);
      } finally {
        this.setActionLoading(pipe.id, actionName, false);
      }
    },
  },
};
</script>

<style scoped>
.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  padding: 0;
  margin: -1px;
  overflow: hidden;
  clip: rect(0, 0, 0, 0);
  white-space: nowrap;
  border: 0;
}

.jobs-bar-card {
  border-color: rgba(var(--v-theme-primary), 0.22);
  background: rgba(var(--v-theme-surface), 0.94);
}

.job-row {
  border-radius: 10px;
  border: 1px solid rgba(var(--v-border-color), 0.12);
  background: rgba(var(--v-theme-on-surface), 0.02);
}

.job-error-line {
  max-width: 100%;
  opacity: 0.9;
}

.jobs-spin {
  animation: sync-panel-spin 1.6s linear infinite;
}

@keyframes sync-panel-spin {
  from {
    transform: rotate(0deg);
  }
  to {
    transform: rotate(360deg);
  }
}

/* Native <progress> styling per Modern Web Guidance */
.sync-native-progress {
  appearance: none;
  border: 0 solid;
  overflow: clip;
  width: 100%;
  height: 6px;
  border-radius: 1e5px;
  background: rgba(var(--v-theme-on-surface), 0.12);
  container-type: inline-size;
  --progress-bar-fill: rgb(var(--v-theme-primary));
  --progress-bar-indeterminate-size: 32%;
  --progress-bar-indeterminate-animation-duration: 1.5s;
}

.sync-native-progress.tone-teal {
  --progress-bar-fill: #0d9488;
}

.sync-native-progress.tone-error {
  --progress-bar-fill: #ef4444;
}

.sync-native-progress.tone-amber-darken-2,
.sync-native-progress.tone-warning {
  --progress-bar-fill: #f59e0b;
}

.sync-native-progress.tone-grey {
  --progress-bar-fill: #64748b;
}

.sync-native-progress::-webkit-progress-bar {
  background: transparent;
}

.sync-native-progress::-webkit-progress-value {
  background: var(--progress-bar-fill);
  border-radius: 1e5px;
  transition: inline-size 0.3s;
  animation: var(--progress-bar-animation, revert-rule);
}

.sync-native-progress::-moz-progress-bar {
  background: var(--progress-bar-fill);
  border-radius: 1e5px;
  transition: inline-size 0.3s;
  animation: var(--progress-bar-animation, revert-rule);
}

.sync-native-progress:indeterminate {
  --progress-bar-animation: sync-indeterminate-bar var(--progress-bar-indeterminate-animation-duration)
    ease-in-out infinite alternate;
}

@keyframes sync-indeterminate-bar {
  from {
    width: var(--progress-bar-indeterminate-size);
    margin-inline-start: 0%;
  }
  to {
    width: var(--progress-bar-indeterminate-size);
    margin-inline-start: calc(100% - var(--progress-bar-indeterminate-size));
  }
}

.gap-1 {
  gap: 0.25rem;
}
.gap-2 {
  gap: 0.5rem;
}
</style>
