<template>
  <div class="sync-jobs-panel">
    <div class="sr-only" role="status" aria-live="polite">{{ liveAnnouncement }}</div>

    <!-- Dismissible Direct Sync Summary Notice (after failure / partial / user stop) -->
    <v-alert
      v-if="directNotice && !hasDirectActive"
      :type="directNotice.type || 'warning'"
      variant="tonal"
      density="compact"
      closable
      rounded="lg"
      class="mb-3"
      @click:close="$emit('clear-direct-notice')"
    >
      <div class="d-flex align-center justify-space-between gap-2 flex-wrap">
        <span class="text-body-2 font-weight-bold">{{ directNotice.title }}</span>
        <span v-if="directNotice.detail" class="text-caption opacity-80">
          {{ directNotice.detail }}
        </span>
      </div>
    </v-alert>

    <!-- Unified Active & Recent Sync Activity Strip (Direct + Background) -->
    <v-card
      v-if="hasDirectActive || hasVisibleJobs || showRecentPanel"
      class="jobs-bar-card mb-3"
      :class="{ 'is-active-panel': anyWorkActive, 'is-collapsed': panelCollapsed }"
      variant="outlined"
      rounded="lg"
    >
      <div
        class="jobs-panel-header d-flex align-center justify-space-between gap-2 flex-wrap"
        :class="{ 'is-clickable': hasDirectActive || hasVisibleJobs }"
        @click="togglePanelCollapse"
      >
        <div class="d-flex align-center gap-2 flex-wrap">
          <v-icon
            :icon="
              anyWorkActive
                ? 'mdi-sync'
                : failedCount > 0
                ? 'mdi-alert-circle-outline'
                : pausedCount > 0
                ? 'mdi-pause-circle-outline'
                : 'mdi-check-circle-outline'
            "
            :color="
              anyWorkActive
                ? 'primary'
                : failedCount > 0
                ? 'error'
                : pausedCount > 0
                ? 'warning'
                : 'success'
            "
            size="18"
            :class="{ 'jobs-spin': anyWorkActive }"
          />
          <span class="panel-title-text">
            {{ anyWorkActive ? "جاري المزامنة الآن" : "نشاط المزامنة" }}
          </span>
          <v-chip
            v-if="totalActiveIndicatorCount > 0"
            size="x-small"
            color="primary"
            variant="flat"
          >
            {{ totalActiveIndicatorCount }} يعمل
          </v-chip>
          <v-chip
            v-if="pausedCount > 0"
            size="x-small"
            color="warning"
            variant="tonal"
          >
            {{ pausedCount }} متوقف
          </v-chip>
          <v-chip v-if="failedCount > 0" size="x-small" color="error" variant="tonal">
            {{ failedCount }} فشل
          </v-chip>
          <span v-if="hasActiveWork && !panelCollapsed" class="panel-hint-text">
            تستمر تلقائياً في الخلفية
          </span>
          <span v-else-if="hasDirectActive && !panelCollapsed" class="panel-hint-text">
            مزامنة مباشرة
          </span>
        </div>

        <div class="d-flex align-center gap-1" @click.stop>
          <v-btn
            v-if="hasVisibleJobs || showRecentPanel"
            icon
            size="x-small"
            variant="text"
            color="primary"
            class="panel-action-btn"
            :loading="loadingJobs"
            aria-label="تحديث مهام المزامنة"
            title="تحديث"
            @click="manualRefresh"
          >
            <v-icon icon="mdi-refresh" size="16" />
          </v-btn>
          <v-btn
            v-if="hasDismissibleItems"
            size="x-small"
            variant="text"
            color="grey-darken-1"
            class="panel-text-btn"
            aria-label="مسح المهام المنتهية"
            @click="dismissCompleted"
          >
            مسح المنتهية
          </v-btn>
          <v-btn
            v-if="hasDirectActive || hasVisibleJobs"
            size="x-small"
            variant="text"
            color="grey-darken-1"
            class="panel-text-btn"
            :aria-label="panelCollapsed ? 'توسيع نشاط المزامنة' : 'طي نشاط المزامنة'"
            @click="panelCollapsed = !panelCollapsed"
          >
            <v-icon
              :icon="panelCollapsed ? 'mdi-chevron-down' : 'mdi-chevron-up'"
              size="16"
              start
            />
            {{ panelCollapsed ? "عرض" : "طي" }}
          </v-btn>
          <v-btn
            v-if="showRecentPanel && !anyWorkActive"
            icon
            size="x-small"
            variant="text"
            color="grey"
            class="panel-action-btn"
            aria-label="إغلاق لوحة المزامنة"
            title="إغلاق"
            @click="showRecentPanel = false"
          >
            <v-icon icon="mdi-close" size="16" />
          </v-btn>
        </div>
      </div>

      <div
        v-show="!panelCollapsed"
        class="jobs-list-body"
        :class="{ 'is-idle-scroll': !anyWorkActive }"
      >
        <div
          v-if="!hasDirectActive && !hasVisibleJobs && !loadingJobs"
          class="text-caption opacity-60 py-2 text-center"
        >
          لا توجد عمليات مزامنة حالياً
        </div>

      <!-- Direct Sequential Groups (Unified View) -->
      <div
        v-for="grp in directGroups"
        :key="'direct-grp-' + grp.groupId"
        class="job-row mb-2 px-3 py-2"
      >
        <div class="d-flex align-center justify-space-between gap-2 flex-wrap">
          <div class="d-flex align-center gap-2 flex-wrap">
            <v-chip size="x-small" color="grey-darken-1" variant="tonal">مجموعة</v-chip>
            <span class="text-body-2 font-weight-bold">{{ grp.groupName }}</span>
            <span class="text-caption opacity-80">
              تمت مزامنة <strong>{{ grp.completed }}</strong> من <strong>{{ grp.total }}</strong> شاشة
            </span>
            <v-chip v-if="grp.screenName" size="x-small" color="primary" variant="tonal">
              الحالية: {{ grp.screenName }}
              <template v-if="grp.currentScreenPercent != null">
                ({{ grp.currentScreenPercent }}%)
              </template>
            </v-chip>
          </div>
          <div class="d-flex align-center gap-2">
            <v-btn
              variant="tonal"
              size="x-small"
              color="error"
              class="panel-action-btn"
              :aria-label="`إيقاف مزامنة مجموعة ${grp.groupName}`"
              @click="$emit('stop-group', grp.groupId)"
            >
              <v-icon icon="mdi-stop" start size="14" />
              إيقاف
            </v-btn>
          </div>
        </div>
        <div
          class="pro-progress-track mt-2"
          role="progressbar"
          :aria-valuenow="getDisplayPercent('dgrp:' + grp.groupId, grp.percent, true)"
          aria-valuemin="0"
          aria-valuemax="100"
          :aria-label="`تقدّم مجموعة ${grp.groupName}`"
        >
          <div
            class="pro-progress-fill tone-primary is-animated"
            :style="{ width: `${getDisplayPercent('dgrp:' + grp.groupId, grp.percent, true)}%` }"
          />
        </div>
        <div class="pro-metrics-row mt-2 d-flex align-center justify-space-between flex-wrap gap-2">
          <div class="d-flex align-center flex-wrap gap-3">
            <span class="metric-pill">
              <v-icon icon="mdi-check-circle-outline" size="13" color="success" />
              مكتمل: <strong>{{ grp.completed }}</strong> / {{ grp.total }}
            </span>
            <span v-if="grp.total > grp.completed" class="metric-pill">
              <v-icon icon="mdi-clock-outline" size="13" color="primary" />
              متبقي: <strong>{{ Math.max(0, grp.total - grp.completed) }}</strong> شاشة
            </span>
          </div>
          <span class="pro-percent-badge tone-primary">
            {{ getDisplayPercent('dgrp:' + grp.groupId, grp.percent, true) }}%
          </span>
        </div>
      </div>

      <!-- Direct Active Screens (Unified View) -->
      <div
        v-for="item in directScreens"
        :key="'direct-scr-' + item.screen_id"
        class="job-row mb-2 px-3 py-2"
      >
        <div class="d-flex align-center justify-space-between gap-2 flex-wrap">
          <div class="d-flex align-center gap-2 flex-wrap">
            <v-chip
              size="x-small"
              color="grey-darken-1"
              variant="tonal"
            >
              {{ item.direction === "pull" ? "سحب" : "رفع" }}
            </v-chip>
            <span class="text-body-2 font-weight-bold">
              {{ screensMap[item.screen_id] || item.screen_name || `شاشة #${item.screen_id}` }}
            </span>
            <span v-if="!(item.total > 0)" class="text-caption opacity-70">
              {{ item.message || "جاري تجهيز البيانات..." }}
            </span>
          </div>
          <div class="d-flex align-center gap-2">
            <v-chip v-if="item.isThreadBg && !(item.total > 0)" size="x-small" color="primary" variant="tonal">
              خلفية
            </v-chip>
            <v-btn
              variant="tonal"
              size="x-small"
              color="error"
              class="panel-action-btn"
              :loading="Boolean(stoppingScreens[item.screen_id])"
              :aria-label="`إيقاف مزامنة ${screensMap[item.screen_id] || item.screen_name || item.screen_id}`"
              @click="$emit('stop-screen', item.screen_id)"
            >
              <v-icon icon="mdi-stop" start size="14" />
              {{ item.isThreadBg ? "إيقاف المتابعة" : "إيقاف" }}
            </v-btn>
          </div>
        </div>
        <div
          class="pro-progress-track mt-2"
          role="progressbar"
          :aria-valuenow="getDisplayPercent('dscr:' + item.screen_id, item.percent, true)"
          aria-valuemin="0"
          aria-valuemax="100"
          :aria-label="screensMap[item.screen_id] || item.screen_name || `تقدّم شاشة #${item.screen_id}`"
        >
          <div
            class="pro-progress-fill tone-primary is-animated"
            :style="{ width: `${getDisplayPercent('dscr:' + item.screen_id, item.percent, true)}%` }"
          />
        </div>
        <div class="pro-metrics-row mt-2 d-flex align-center justify-space-between flex-wrap gap-2">
          <div class="d-flex align-center flex-wrap gap-3">
            <span v-if="item.total > 0" class="metric-pill">
              <v-icon icon="mdi-database-outline" size="13" color="primary" />
              تم: <strong>{{ formatNum(item.processed) }}</strong> / {{ formatNum(item.total) }} سجل
            </span>
            <span v-if="item.total > item.processed" class="metric-pill">
              متبقي: <strong>{{ formatNum(item.total - item.processed) }}</strong>
            </span>
            <span v-if="!(item.total > 0)" class="metric-pill">
              <v-icon icon="mdi-sync" size="13" color="primary" />
              جاري المزامنة...
            </span>
          </div>
          <span class="pro-percent-badge tone-primary">
            {{ getDisplayPercent('dscr:' + item.screen_id, item.percent, true) }}%
          </span>
        </div>
      </div>

      <!-- Background Pipelines -->
      <div
        v-for="pipe in visiblePipelines"
        :key="'pipe-' + pipe.id"
        class="job-row mb-2"
        :class="[
          isProgressVisible(pipe.status)
            ? 'is-active-row px-3 py-2'
            : 'is-terminal-row px-3 py-2 tone-' + jobStatusColor(pipe.status),
        ]"
      >
        <div class="d-flex align-center justify-space-between gap-2 flex-wrap">
          <div class="d-flex align-center gap-2 flex-wrap job-main-info">
            <template v-if="!isProgressVisible(pipe.status)">
              <v-tooltip
                v-if="pipe.last_error"
                location="top"
                open-delay="100"
                max-width="420"
              >
                <template #activator="{ props }">
                  <v-icon
                    v-bind="props"
                    :icon="jobStatusIcon(pipe.status)"
                    :color="jobStatusColor(pipe.status)"
                    size="18"
                    class="cursor-help"
                    tabindex="0"
                    aria-label="عرض سبب الخطأ"
                  />
                </template>
                <span class="error-tooltip-text">{{ formatErrorTooltip(pipe.last_error) }}</span>
              </v-tooltip>
              <v-icon
                v-else
                :icon="jobStatusIcon(pipe.status)"
                :color="jobStatusColor(pipe.status)"
                size="18"
              />
              <span class="job-name-text">
                {{ pipe.group_name || `#${pipe.fk_sync_group}` }}
              </span>
              <span class="job-meta-divider">—</span>
              <span
                class="job-meta-inline"
                :class="{ 'text-error': pipe.status === 'FAILED' }"
              >
                {{ formatPipelineSummary(pipe) }}
              </span>
            </template>
            <template v-else>
              <v-chip size="x-small" color="grey-darken-1" variant="tonal">
                {{ isPullJob(pipe) ? "سحب مجموعة" : "رفع مجموعة" }}
              </v-chip>
              <span class="job-name-text">
                {{ pipe.group_name || `#${pipe.fk_sync_group}` }}
              </span>
              <v-chip
                size="x-small"
                :color="jobStatusColor(pipe.status)"
                variant="flat"
              >
                {{ jobStatusLabel(pipe.status) }}
              </v-chip>
              <span class="job-meta-inline">
                <strong>{{ pipe.completed_screens }}</strong> / {{ pipe.total_screens }} شاشة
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
            </template>
          </div>

          <div class="d-flex align-center gap-1 job-actions-group">
            <v-tooltip
              v-if="isProgressVisible(pipe.status) && pipe.last_error && getPipelineIssues(pipe).length === 0"
              location="top"
              open-delay="100"
              max-width="420"
            >
              <template #activator="{ props }">
                <v-btn
                  v-bind="props"
                  icon
                  size="x-small"
                  variant="text"
                  color="error"
                  class="panel-error-icon-btn"
                  aria-label="عرض سبب الخطأ"
                >
                  <v-icon icon="mdi-alert-circle" size="18" />
                </v-btn>
              </template>
              <span class="error-tooltip-text">{{ formatErrorTooltip(pipe.last_error) }}</span>
            </v-tooltip>
            <v-btn
              v-if="isPausable(pipe.status)"
              size="x-small"
              variant="tonal"
              color="warning"
              class="panel-labeled-btn"
              :loading="isActionLoading(pipe.id, 'pause')"
              :disabled="isRowBusy(pipe.id) && !isActionLoading(pipe.id, 'pause')"
              aria-label="إيقاف مؤقت لمجموعة المزامنة"
              @click="controlPipeline(pipe, 'pause')"
            >
              <v-icon icon="mdi-pause" size="14" start />
              إيقاف مؤقت
            </v-btn>
            <v-btn
              v-if="pipe.status === 'PAUSED' || (retryEnabled && isResumable(pipe.status))"
              size="x-small"
              variant="tonal"
              color="primary"
              class="panel-labeled-btn"
              :loading="isActionLoading(pipe.id, 'resume')"
              :disabled="isRowBusy(pipe.id) && !isActionLoading(pipe.id, 'resume')"
              :aria-label="pipe.status === 'PAUSED' ? 'استئناف مجموعة المزامنة' : 'إعادة محاولة مجموعة المزامنة'"
              @click="controlPipeline(pipe, 'resume')"
            >
              <v-icon :icon="pipe.status === 'PAUSED' ? 'mdi-play' : 'mdi-refresh'" size="14" start />
              {{ pipe.status === "PAUSED" ? "استئناف" : "إعادة المحاولة" }}
            </v-btn>
            <v-btn
              v-if="isCancellable(pipe.status)"
              size="x-small"
              variant="tonal"
              color="error"
              class="panel-labeled-btn"
              :loading="isActionLoading(pipe.id, 'cancel')"
              :disabled="isRowBusy(pipe.id) && !isActionLoading(pipe.id, 'cancel')"
              aria-label="إلغاء مجموعة المزامنة"
              @click="controlPipeline(pipe, 'cancel')"
            >
              <v-icon icon="mdi-stop" size="14" start />
              إلغاء
            </v-btn>
            <v-btn
              v-if="!isActiveStatus(pipe.status)"
              icon
              size="x-small"
              variant="text"
              color="grey"
              class="panel-dismiss-btn"
              aria-label="إخفاء من القائمة"
              title="إخفاء"
              @click="dismissItem(pipe, true)"
            >
              <v-icon icon="mdi-close" size="15" />
            </v-btn>
          </div>
        </div>

        <template v-if="isProgressVisible(pipe.status)">
          <div
            class="pro-progress-track mt-2"
            role="progressbar"
            :aria-valuenow="getDisplayPercent('pipe:' + pipe.id, effectivePipelinePercent(pipe), isActiveStatus(pipe.status), pipe.status)"
            aria-valuemin="0"
            aria-valuemax="100"
            :aria-label="pipe.group_name || 'تقدّم المجموعة'"
          >
            <div
              class="pro-progress-fill"
              :class="[
                'tone-' + jobStatusColor(pipe.status),
                { 'is-animated': isActiveStatus(pipe.status) },
              ]"
              :style="{
                width: `${getDisplayPercent('pipe:' + pipe.id, effectivePipelinePercent(pipe), isActiveStatus(pipe.status), pipe.status)}%`,
              }"
            />
          </div>
          <div class="pro-metrics-row mt-2 d-flex align-center justify-space-between flex-wrap gap-2">
            <div class="d-flex align-center flex-wrap gap-3">
              <span class="metric-pill">
                <v-icon icon="mdi-check-circle-outline" size="13" color="success" />
                شاشات: <strong>{{ pipe.completed_screens }}</strong> / {{ pipe.total_screens }}
              </span>
              <span
                v-if="getPipelineMetrics(pipe).remaining > 0 && isActiveStatus(pipe.status)"
                class="metric-pill"
              >
                متبقي: <strong>{{ getPipelineMetrics(pipe).remaining }}</strong> شاشة
              </span>
              <span v-if="getPipelineMetrics(pipe).elapsedLabel" class="metric-pill">
                <v-icon icon="mdi-timer-outline" size="13" />
                الوقت: <strong>{{ getPipelineMetrics(pipe).elapsedLabel }}</strong>
              </span>
              <span
                v-if="getPipelineMetrics(pipe).etaLabel && isActiveStatus(pipe.status)"
                class="metric-pill text-primary"
              >
                <v-icon icon="mdi-hourglass" size="13" color="primary" />
                المتبقي ≈ <strong>{{ getPipelineMetrics(pipe).etaLabel }}</strong>
              </span>
            </div>
            <span class="pro-percent-badge" :class="'tone-' + jobStatusColor(pipe.status)">
              {{ getDisplayPercent('pipe:' + pipe.id, effectivePipelinePercent(pipe), isActiveStatus(pipe.status), pipe.status) }}%
            </span>
          </div>
        </template>

        <!-- Compact non-blocking failed/partial screen chips -->
        <div
          v-if="getPipelineIssues(pipe).length > 0"
          class="d-flex align-center gap-1 flex-wrap mt-2"
        >
          <v-chip
            v-for="(issue, iIdx) in getPipelineIssues(pipe).slice(0, 6)"
            :key="'iss-' + pipe.id + '-' + iIdx"
            size="x-small"
            :color="issue.status === 'PARTIAL' ? 'warning' : 'error'"
            variant="tonal"
            :title="cleanErrorText(issue.error)"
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
      </div>

      <!-- Standalone Background Screen Jobs -->
      <div
        v-for="job in visibleStandaloneJobs"
        :key="'job-' + job.id"
        class="job-row mb-2"
        :class="[
          isProgressVisible(job.status)
            ? 'is-active-row px-3 py-2'
            : 'is-terminal-row px-3 py-2 tone-' + jobStatusColor(job.status),
        ]"
      >
        <div class="d-flex align-center justify-space-between gap-2 flex-wrap">
          <div class="d-flex align-center gap-2 flex-wrap job-main-info">
            <template v-if="!isProgressVisible(job.status)">
              <v-tooltip
                v-if="job.last_error"
                location="top"
                open-delay="100"
                max-width="420"
              >
                <template #activator="{ props }">
                  <v-icon
                    v-bind="props"
                    :icon="jobStatusIcon(job.status)"
                    :color="jobStatusColor(job.status)"
                    size="18"
                    class="cursor-help"
                    tabindex="0"
                    aria-label="عرض سبب الخطأ"
                  />
                </template>
                <span class="error-tooltip-text">{{ formatErrorTooltip(job.last_error) }}</span>
              </v-tooltip>
              <v-icon
                v-else
                :icon="jobStatusIcon(job.status)"
                :color="jobStatusColor(job.status)"
                size="18"
              />
              <span class="job-name-text">
                {{ resolveScreenName(job) }}
              </span>
              <span class="job-meta-divider">—</span>
              <span
                class="job-meta-inline"
                :class="{ 'text-error': job.status === 'FAILED' }"
              >
                {{ formatJobSummary(job) }}
              </span>
            </template>
            <template v-else>
              <v-chip
                size="x-small"
                color="grey-darken-1"
                variant="tonal"
              >
                {{ isPullJob(job) ? "سحب" : "رفع" }}
              </v-chip>
              <span class="job-name-text">
                {{ resolveScreenName(job) }}
              </span>
              <v-chip
                size="x-small"
                :color="jobStatusColor(job.status)"
                variant="flat"
              >
                {{ jobStatusLabel(job.status) }}
              </v-chip>
            </template>
          </div>

          <div class="d-flex align-center gap-1 job-actions-group">
            <v-tooltip
              v-if="isProgressVisible(job.status) && job.last_error"
              location="top"
              open-delay="100"
              max-width="420"
            >
              <template #activator="{ props }">
                <v-btn
                  v-bind="props"
                  icon
                  size="x-small"
                  variant="text"
                  color="error"
                  class="panel-error-icon-btn"
                  aria-label="عرض سبب الخطأ"
                >
                  <v-icon icon="mdi-alert-circle" size="18" />
                </v-btn>
              </template>
              <span class="error-tooltip-text">{{ formatErrorTooltip(job.last_error) }}</span>
            </v-tooltip>
            <v-btn
              v-if="isPausable(job.status)"
              size="x-small"
              variant="tonal"
              color="warning"
              class="panel-labeled-btn"
              :loading="isActionLoading(job.id, 'pause')"
              :disabled="isRowBusy(job.id) && !isActionLoading(job.id, 'pause')"
              aria-label="إيقاف مؤقت للمهمة"
              @click="controlJob(job, 'pause')"
            >
              <v-icon icon="mdi-pause" size="14" start />
              إيقاف مؤقت
            </v-btn>
            <v-btn
              v-if="job.status === 'PAUSED'"
              size="x-small"
              variant="tonal"
              color="primary"
              class="panel-labeled-btn"
              :loading="isActionLoading(job.id, 'resume')"
              :disabled="isRowBusy(job.id) && !isActionLoading(job.id, 'resume')"
              aria-label="استئناف المهمة"
              @click="controlJob(job, 'resume')"
            >
              <v-icon icon="mdi-play" size="14" start />
              استئناف
            </v-btn>
            <v-btn
              v-else-if="retryEnabled && isRetryFailedEligible(job)"
              size="x-small"
              variant="tonal"
              color="error"
              class="panel-labeled-btn"
              :loading="isActionLoading(job.id, 'retry-failed')"
              :disabled="isRowBusy(job.id) && !isActionLoading(job.id, 'retry-failed')"
              :aria-label="`إعادة محاولة السجلات الفاشلة (${job.failed_count})`"
              @click="controlJob(job, 'retry-failed')"
            >
              <v-icon icon="mdi-refresh" size="14" start />
              إعادة المحاولة
            </v-btn>
            <v-btn
              v-else-if="retryEnabled && isResumable(job.status)"
              size="x-small"
              variant="tonal"
              color="primary"
              class="panel-labeled-btn"
              :loading="isActionLoading(job.id, 'resume')"
              :disabled="isRowBusy(job.id) && !isActionLoading(job.id, 'resume')"
              aria-label="إعادة محاولة المهمة"
              @click="controlJob(job, 'resume')"
            >
              <v-icon icon="mdi-refresh" size="14" start />
              إعادة المحاولة
            </v-btn>
            <v-btn
              v-if="isCancellable(job.status)"
              size="x-small"
              variant="tonal"
              color="error"
              class="panel-labeled-btn"
              :loading="isActionLoading(job.id, 'cancel')"
              :disabled="isRowBusy(job.id) && !isActionLoading(job.id, 'cancel')"
              aria-label="إلغاء المهمة"
              @click="controlJob(job, 'cancel')"
            >
              <v-icon icon="mdi-stop" size="14" start />
              إلغاء
            </v-btn>
            <v-btn
              v-if="!isActiveStatus(job.status)"
              icon
              size="x-small"
              variant="text"
              color="grey"
              class="panel-dismiss-btn"
              aria-label="إخفاء من القائمة"
              title="إخفاء"
              @click="dismissItem(job, false)"
            >
              <v-icon icon="mdi-close" size="15" />
            </v-btn>
          </div>
        </div>

        <template v-if="isProgressVisible(job.status)">
          <div
            class="pro-progress-track mt-2"
            role="progressbar"
            :aria-valuenow="getDisplayPercent('job:' + job.id, Math.round(job.progress_percent || 0), isActiveStatus(job.status), job.status)"
            aria-valuemin="0"
            aria-valuemax="100"
            :aria-label="resolveScreenName(job)"
          >
            <div
              class="pro-progress-fill"
              :class="[
                'tone-' + jobStatusColor(job.status),
                { 'is-animated': isActiveStatus(job.status) },
              ]"
              :style="{
                width: `${getDisplayPercent('job:' + job.id, Math.round(job.progress_percent || 0), isActiveStatus(job.status), job.status)}%`,
              }"
            />
          </div>
          <div class="pro-metrics-row mt-2 d-flex align-center justify-space-between flex-wrap gap-2">
            <div class="d-flex align-center flex-wrap gap-3">
              <span v-if="job.total_records > 0" class="metric-pill">
                <v-icon icon="mdi-database-outline" size="13" color="primary" />
                <strong>{{ formatNum(job.processed_records) }}</strong> / {{ formatNum(job.total_records) }} سجل
              </span>
              <span v-if="job.failed_count > 0" class="metric-pill text-error font-weight-bold">
                <v-icon icon="mdi-alert-circle-outline" size="13" color="error" />
                {{ formatNum(job.failed_count) }} فشل
              </span>
              <span
                v-if="getJobMetrics(job).remaining > 0 && isActiveStatus(job.status)"
                class="metric-pill"
              >
                متبقي: <strong>{{ formatNum(getJobMetrics(job).remaining) }}</strong>
              </span>
              <span v-if="getJobMetrics(job).elapsedLabel" class="metric-pill">
                <v-icon icon="mdi-timer-outline" size="13" />
                الوقت: <strong>{{ getJobMetrics(job).elapsedLabel }}</strong>
              </span>
              <span
                v-if="getJobMetrics(job).speedLabel && isActiveStatus(job.status)"
                class="metric-pill"
              >
                <v-icon icon="mdi-speedometer" size="13" color="primary" />
                <strong>{{ getJobMetrics(job).speedLabel }}</strong>
              </span>
              <span
                v-if="getJobMetrics(job).etaLabel && isActiveStatus(job.status)"
                class="metric-pill text-primary"
              >
                <v-icon icon="mdi-clock-fast" size="13" color="primary" />
                المتبقي ≈ <strong>{{ getJobMetrics(job).etaLabel }}</strong>
              </span>
            </div>
            <span
              class="pro-percent-badge"
              :class="'tone-' + jobStatusColor(job.status)"
            >
              {{ getDisplayPercent('job:' + job.id, Math.round(job.progress_percent || 0), isActiveStatus(job.status), job.status) }}%
            </span>
          </div>
        </template>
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
const BASE_POLL_MS = 2000;
const MAX_POLL_MS = 12000;

export default {
  name: "SyncJobsAndSettingsPanel",
  props: {
    screensMap: {
      type: Object,
      default: () => ({}),
    },
    directGroups: {
      type: Array,
      default: () => [],
    },
    directScreens: {
      type: Array,
      default: () => [],
    },
    directNotice: {
      type: Object,
      default: null,
    },
    stoppingScreens: {
      type: Object,
      default: () => ({}),
    },
    jobsBackendEnabled: {
      type: Boolean,
      default: null,
    },
    retryEnabled: {
      type: Boolean,
      default: true,
    },
  },
  emits: [
    "refresh-screens",
    "screens-completed",
    "jobs-summary",
    "active-screen-progress",
    "active-group-progress",
    "screen-issues",
    "stop-group",
    "stop-screen",
    "clear-direct-notice",
  ],
  data() {
    return {
      jobs: [],
      pipelines: [],
      loadingJobs: false,
      actionLoading: {},
      pollTimer: null,
      pollTick: 0,
      pollDelayMs: BASE_POLL_MS,
      unchangedTicks: 0,
      consecutiveErrors: 0,
      lastPollSignature: "",
      jobsEndpointUnavailable: false,
      showRecentPanel: false,
      panelCollapsed: false,
      dismissedIds: new Set(),
      previouslyActiveIds: new Set(),
      recentWatchedIds: new Set(),
      lastPipelineCompleted: {},
      liveAnnouncement: "",
      visibilityHandler: null,
      nowMs: Date.now(),
      clockTimer: null,
      smoothTimer: null,
      smoothPercents: {},
      restartedKeys: new Set(),
    };
  },
  computed: {
    hasDirectActive() {
      return (this.directGroups?.length || 0) > 0 || (this.directScreens?.length || 0) > 0;
    },
    visiblePipelines() {
      const candidates = this.pipelines
        .filter((p) => p.status !== "COMPLETED")
        .filter((p) => !this.dismissedIds.has("pipe:" + p.id))
        .filter(
          (p) =>
            this.showRecentPanel ||
            ACTIVE_STATUSES.has(p.status) ||
            p.status === "PAUSED" ||
            this.recentWatchedIds.has("pipe:" + p.id)
        );
      const seen = new Set();
      const deduped = [];
      for (const p of candidates) {
        const key = `${p.fk_sync_group || p.id}:${String(p.direction || "").toUpperCase()}`;
        if (seen.has(key)) continue;
        seen.add(key);
        deduped.push(p);
      }
      return deduped.slice(0, 3);
    },
    visiblePipelineIdSet() {
      return new Set(this.visiblePipelines.map((p) => p.id));
    },
    visibleJobs() {
      return this.jobs
        .filter((j) => j.status !== "COMPLETED")
        .filter((j) => !this.dismissedIds.has(j.id))
        .filter(
          (j) =>
            this.showRecentPanel ||
            ACTIVE_STATUSES.has(j.status) ||
            j.status === "PAUSED" ||
            this.recentWatchedIds.has(j.id)
        );
    },
    visibleStandaloneJobs() {
      const candidates = this.visibleJobs.filter(
        (j) => !j.fk_pipeline || !this.visiblePipelineIdSet.has(j.fk_pipeline)
      );
      const seen = new Set();
      const deduped = [];
      for (const j of candidates) {
        const key = `${j.fk_sync_screen || j.id}:${String(j.direction || "").toUpperCase()}`;
        if (seen.has(key)) continue;
        seen.add(key);
        deduped.push(j);
      }
      return deduped.slice(0, 6);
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
    totalActiveIndicatorCount() {
      return (
        this.activeCount +
        (this.directGroups?.length || 0) +
        (this.directGroups?.length ? 0 : this.directScreens?.length || 0)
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
        this.visiblePipelines.filter(
          (p) => p.status === "FAILED" || Number(p.failed_screens || 0) > 0
        ).length
      );
    },
    hasActiveWork() {
      return (
        this.jobs.some((j) => ACTIVE_STATUSES.has(j.status)) ||
        this.pipelines.some((p) => ACTIVE_STATUSES.has(p.status))
      );
    },
    anyWorkActive() {
      return this.hasActiveWork || this.hasDirectActive;
    },
  },
  watch: {
    anyWorkActive: {
      immediate: true,
      handler(active) {
        if (active) {
          this.panelCollapsed = false;
          this.startLiveClock();
        } else {
          this.stopLiveClock();
        }
      },
    },
    jobsBackendEnabled(val) {
      if (val === true) {
        this.jobsEndpointUnavailable = false;
        this.fetchJobs({ includeRecent: false });
      } else if (val === false) {
        this.jobsEndpointUnavailable = true;
        this.stopPolling();
      }
    },
  },
  mounted() {
    this.visibilityHandler = () => {
      if (typeof document !== "undefined" && document.hidden) {
        this.stopPolling();
        return;
      }
      if (
        this.jobsBackendEnabled !== false &&
        !this.jobsEndpointUnavailable &&
        (this.hasActiveWork || this.showRecentPanel)
      ) {
        this.resetBackoff();
        this.fetchJobs({ includeRecent: this.showRecentPanel });
      }
    };
    if (typeof document !== "undefined") {
      document.addEventListener("visibilitychange", this.visibilityHandler);
    }
    if (this.jobsBackendEnabled === true) {
      this.fetchJobs({ includeRecent: false });
    }
  },
  beforeUnmount() {
    this.stopPolling();
    this.stopLiveClock();
    if (typeof document !== "undefined" && this.visibilityHandler) {
      document.removeEventListener("visibilitychange", this.visibilityHandler);
      this.visibilityHandler = null;
    }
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
    startLiveClock() {
      if (!this.clockTimer) {
        this.nowMs = Date.now();
        this.clockTimer = setInterval(() => {
          if (typeof document !== "undefined" && document.hidden) return;
          this.nowMs = Date.now();
        }, 1000);
      }
      if (!this.smoothTimer) {
        this.tickSmoothPercents();
        this.smoothTimer = setInterval(() => {
          if (typeof document !== "undefined" && document.hidden) return;
          this.tickSmoothPercents();
        }, 300);
      }
    },
    stopLiveClock() {
      if (this.clockTimer) {
        clearInterval(this.clockTimer);
        this.clockTimer = null;
      }
      if (this.smoothTimer) {
        clearInterval(this.smoothTimer);
        this.smoothTimer = null;
      }
    },
    prefersReducedMotion() {
      return (
        typeof window !== "undefined" &&
        typeof window.matchMedia === "function" &&
        window.matchMedia("(prefers-reduced-motion: reduce)").matches
      );
    },
    collectActiveProgressTargets() {
      const targets = {};
      for (const grp of this.directGroups || []) {
        targets["dgrp:" + grp.groupId] = {
          real: Math.max(0, Math.min(100, Number(grp.percent || 0))),
          active: true,
        };
      }
      for (const item of this.directScreens || []) {
        targets["dscr:" + item.screen_id] = {
          real: Math.max(0, Math.min(100, Number(item.percent || 0))),
          active: true,
        };
      }
      for (const p of this.visiblePipelines || []) {
        const key = "pipe:" + p.id;
        const active = this.isActiveStatus(p.status);
        let real = this.effectivePipelinePercent(p);
        if (active && (real >= 100 || this.restartedKeys.has(key))) {
          if (real > 0 && real < 100) {
            this.restartedKeys.delete(key);
          } else {
            real = 0;
          }
        } else if (!active) {
          this.restartedKeys.delete(key);
        }
        targets[key] = {
          real,
          active,
          status: p.status,
        };
      }
      for (const j of this.visibleStandaloneJobs || []) {
        const key = "job:" + j.id;
        const active = this.isActiveStatus(j.status);
        let real = Math.max(0, Math.min(100, Math.round(Number(j.progress_percent || 0))));
        if (active && (real >= 100 || this.restartedKeys.has(key))) {
          if (real > 0 && real < 100) {
            this.restartedKeys.delete(key);
          } else {
            real = 0;
          }
        } else if (!active) {
          this.restartedKeys.delete(key);
        }
        targets[key] = {
          real,
          active,
          status: j.status,
        };
      }
      return targets;
    },
    tickSmoothPercents() {
      const targets = this.collectActiveProgressTargets();
      const next = { ...this.smoothPercents };
      let changed = false;

      for (const [key, info] of Object.entries(targets)) {
        const cur = typeof next[key] === "number" ? next[key] : Math.max(info.real, info.active ? 1 : 0);
        if (!info.active) {
          const finalVal = info.status === "COMPLETED" ? 100 : info.real;
          if (cur !== finalVal) {
            next[key] = finalVal;
            changed = true;
          }
          continue;
        }
        // Real progress is ahead: smoothly catch up toward real%
        if (info.real > cur) {
          const inc = Math.max(1, Math.ceil((info.real - cur) * 0.35));
          next[key] = Math.min(99, cur + inc);
          changed = true;
        } else {
          // Excel-style ease-out counter: Math.max(1, Math.ceil(remaining * 0.12)) every 300ms
          const maxCap = info.real > 0 ? Math.min(95, Math.max(92, info.real + 15)) : 92;
          if (cur < maxCap) {
            const remaining = maxCap - cur;
            const inc = Math.max(1, Math.ceil(remaining * 0.12));
            next[key] = Math.min(maxCap, cur + inc);
            changed = true;
          }
        }
      }

      // Clean up stale keys
      for (const key of Object.keys(next)) {
        if (!targets[key]) {
          delete next[key];
          changed = true;
        }
      }

      if (changed) {
        this.smoothPercents = next;
      }
    },
    getDisplayPercent(key, realPercent, isActive, status = "") {
      const clampedReal = Math.max(0, Math.min(100, Math.round(Number(realPercent || 0))));
      if (status === "COMPLETED") return 100;
      if (!isActive || this.prefersReducedMotion()) {
        return isActive && clampedReal >= 100 ? 0 : clampedReal;
      }
      const effectiveReal = clampedReal >= 100 || this.restartedKeys.has(key) ? 0 : clampedReal;
      const val = this.smoothPercents?.[key];
      if (typeof val === "number") {
        return Math.min(99, Math.max(effectiveReal, Math.round(val)));
      }
      return Math.max(1, effectiveReal);
    },
    formatDurationAr(totalSec) {
      const sec = Math.max(0, Math.round(Number(totalSec || 0)));
      if (sec < 60) return `${sec} ث`;
      const mins = Math.floor(sec / 60);
      const remSec = sec % 60;
      if (mins < 60) return remSec > 0 ? `${mins} د ${remSec} ث` : `${mins} د`;
      const hrs = Math.floor(mins / 60);
      const remMin = mins % 60;
      return remMin > 0 ? `${hrs} س ${remMin} د` : `${hrs} س`;
    },
    computeElapsedSeconds(item) {
      const startRaw = item?.started_at || item?.created_at;
      if (!startRaw) return 0;
      const startMs = new Date(startRaw).getTime();
      if (!Number.isFinite(startMs)) return 0;
      const endMs = item?.completed_at ? new Date(item.completed_at).getTime() : this.nowMs;
      if (!Number.isFinite(endMs) || endMs < startMs) return 0;
      return Math.max(0, (endMs - startMs) / 1000);
    },
    getJobMetrics(job) {
      const processed = Number(job?.processed_records || 0);
      const total = Number(job?.total_records || 0);
      const remaining = total > processed ? total - processed : 0;
      const elapsedSec = this.computeElapsedSeconds(job);
      const elapsedLabel = elapsedSec >= 1 ? this.formatDurationAr(elapsedSec) : "";
      let speedLabel = "";
      let etaLabel = "";
      if (processed > 0 && elapsedSec >= 1.5) {
        const rate = processed / elapsedSec;
        if (rate >= 0.5) {
          speedLabel = `${rate >= 10 ? Math.round(rate) : rate.toFixed(1)} سجل/ث`;
        }
        if (remaining > 0 && rate > 0) {
          etaLabel = this.formatDurationAr(remaining / rate);
        }
      }
      return { remaining, elapsedLabel, speedLabel, etaLabel };
    },
    getPipelineMetrics(pipe) {
      const total = Number(pipe?.total_screens || 0);
      const done = Number(pipe?.completed_screens || 0) + Number(pipe?.failed_screens || 0);
      const remaining = total > done ? total - done : 0;
      const elapsedSec = this.computeElapsedSeconds(pipe);
      const elapsedLabel = elapsedSec >= 1 ? this.formatDurationAr(elapsedSec) : "";
      let etaLabel = "";
      const pct = this.effectivePipelinePercent(pipe);
      if (pct >= 5 && pct < 100 && elapsedSec >= 2) {
        const estTotal = elapsedSec / (pct / 100);
        const remSec = Math.max(1, estTotal - elapsedSec);
        etaLabel = this.formatDurationAr(remSec);
      }
      return { remaining, elapsedLabel, etaLabel };
    },
    isPullJob(job) {
      return String(job?.direction || "").toUpperCase() === "PULL";
    },
    isActiveStatus(status) {
      return ACTIVE_STATUSES.has(status);
    },
    isProgressVisible(status) {
      return ACTIVE_STATUSES.has(status) || status === "PAUSED";
    },
    togglePanelCollapse() {
      if (this.hasDirectActive || this.hasVisibleJobs) {
        this.panelCollapsed = !this.panelCollapsed;
      }
    },
    formatJobSummary(job) {
      const verb = this.isPullJob(job) ? "سحب" : "رفع";
      const total = Number(job?.total_records || 0);
      const processed = Number(job?.processed_records || 0);
      const failed = Number(job?.failed_count || 0);
      const explicitOk = Number(job?.created_count || 0) + Number(job?.updated_count || 0);
      const succeeded = explicitOk > 0 ? explicitOk : Math.max(0, processed - failed);
      const countText = (n) => (n === 1 ? "سجل واحد" : `${this.formatNum(n)} سجل`);

      switch (job?.status) {
        case "COMPLETED":
          if (succeeded > 0) return `تم ${verb} ${countText(succeeded)}`;
          if (total > 0) return `تم ${verb} ${countText(total)}`;
          return "اكتملت المزامنة";
        case "PARTIAL":
          return `تم ${verb} ${countText(succeeded)} • تعذّر ${this.formatNum(failed)}`;
        case "FAILED":
          if (failed > 0) return `فشل ${verb} ${countText(failed)}`;
          if (total > 0) return `فشل ${verb} (${countText(total)})`;
          return `فشل ${verb} الشاشة`;
        case "CANCELLED":
          return "تم إلغاء العملية";
        default:
          return this.jobStatusLabel(job?.status);
      }
    },
    formatPipelineSummary(pipe) {
      const verb = this.isPullJob(pipe) ? "سحب" : "رفع";
      const completed = Number(pipe?.completed_screens || 0);
      const failed = Number(pipe?.failed_screens || 0);
      const total = Number(pipe?.total_screens || 0);

      switch (pipe?.status) {
        case "COMPLETED":
          return total > 0 ? `تم ${verb} ${total} شاشة` : "اكتملت مزامنة المجموعة";
        case "PARTIAL":
          return `اكتملت ${completed} من ${total} شاشة • تعذّر ${failed}`;
        case "FAILED":
          return total > 0
            ? `فشل ${verb} المجموعة (${completed} / ${total} شاشة)`
            : `فشل ${verb} المجموعة`;
        case "CANCELLED":
          return "تم إلغاء مزامنة المجموعة";
        default:
          return this.jobStatusLabel(pipe?.status);
      }
    },
    jobStatusIcon(status) {
      switch (status) {
        case "COMPLETED":
          return "mdi-check-circle-outline";
        case "PARTIAL":
          return "mdi-alert-outline";
        case "FAILED":
          return "mdi-alert-circle-outline";
        case "CANCELLED":
          return "mdi-cancel";
        default:
          return "mdi-sync";
      }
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
        const childPct = Math.max(
          0,
          Math.min(100, Number(pipe.active_child_job.progress_percent || 0))
        );
        frac = childPct / 100;
      }
      return Math.min(100, Math.round(((done + frac) / total) * 100));
    },
    getPipelineIssues(pipe) {
      const issues = pipe?.metadata?.screen_issues;
      return Array.isArray(issues) ? issues : [];
    },
    formatErrorTooltip(msg) {
      const s = String(msg || "").trim();
      if (s.includes("WinError 10061") || s.includes("Celery/RabbitMQ")) {
        return "خدمة الخلفية غير متاحة حالياً";
      }
      return s;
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
        case "RUNNING":
          return "primary";
        case "PAUSING":
        case "PAUSED":
        case "PARTIAL":
          return "warning";
        case "CANCELLING":
        case "FAILED":
          return "error";
        case "COMPLETED":
          return "success";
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
    computeStateSignature(jobs, pipes) {
      const jSig = (jobs || [])
        .map((j) => `${j.id}:${j.status}:${j.processed_records || 0}:${j.progress_percent || 0}`)
        .join("|");
      const pSig = (pipes || [])
        .map(
          (p) =>
            `${p.id}:${p.status}:${p.completed_screens || 0}:${p.failed_screens || 0}:${p.active_child_job?.screen_id || ""}:${p.active_child_job?.progress_percent || 0}`
        )
        .join("|");
      return `${jSig}#${pSig}`;
    },
    resetBackoff() {
      this.pollDelayMs = BASE_POLL_MS;
      this.unchangedTicks = 0;
      this.consecutiveErrors = 0;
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
            pipelineId: p.id,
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
      this.resetBackoff();
      this.fetchJobs({ includeRecent: true });
    },
    manualRefresh() {
      if (this.jobsBackendEnabled === false) {
        this.$emit("refresh-screens");
        return;
      }
      this.jobsEndpointUnavailable = false;
      this.resetBackoff();
      this.fetchJobs({ includeRecent: this.showRecentPanel });
    },
    async cancelPipelineById(pipelineId) {
      const pipe = this.pipelines.find((p) => String(p.id) === String(pipelineId)) || {
        id: pipelineId,
      };
      await this.controlPipeline(pipe, "cancel");
    },
    async fetchJobs({ includeRecent = false } = {}) {
      if (this.loadingJobs || this.jobsEndpointUnavailable || this.jobsBackendEnabled === false) return;
      if (typeof document !== "undefined" && document.hidden && !includeRecent) return;

      try {
        this.loadingJobs = true;
        this.pollTick += 1;

        const jobParams = includeRecent ? { limit: 15 } : { active: "true" };
        const hasActiveJobs = this.jobs.some((j) => ACTIVE_STATUSES.has(j.status));
        const hasActivePipes = this.pipelines.some((p) => ACTIVE_STATUSES.has(p.status));

        // While only pipelines are active (and no standalone active jobs), poll pipelines every tick and check standalone jobs every 4th tick
        const shouldFetchJobs =
          includeRecent ||
          this.pollTick === 1 ||
          hasActiveJobs ||
          !hasActivePipes ||
          this.pollTick % 4 === 0;
        const shouldFetchPipes =
          includeRecent ||
          this.pollTick === 1 ||
          hasActivePipes ||
          !hasActiveJobs ||
          this.pollTick % 4 === 0;

        const [jobsResult, pipesResult] = await Promise.allSettled([
          shouldFetchJobs
            ? this.$axios("sync/jobs/", { params: jobParams, skipInterceptor: true })
            : Promise.resolve({ skipped: true, data: this.jobs }),
          shouldFetchPipes
            ? this.$axios("sync/pipelines/", { params: jobParams, skipInterceptor: true })
            : Promise.resolve({ skipped: true, data: this.pipelines }),
        ]);

        const jobsFailed = jobsResult.status === "rejected";
        const pipesFailed = pipesResult.status === "rejected";

        // Stop polling permanently if backend doesn't support sync/jobs endpoints (404/403)
        const jobsErrStatus = jobsFailed ? jobsResult.reason?.response?.status : null;
        const pipesErrStatus = pipesFailed ? pipesResult.reason?.response?.status : null;
        if (
          [404, 403].includes(jobsErrStatus) &&
          [404, 403].includes(pipesErrStatus)
        ) {
          this.jobsEndpointUnavailable = true;
          this.stopPolling();
          return;
        }

        if (jobsFailed && pipesFailed) {
          this.consecutiveErrors += 1;
          this.pollDelayMs = Math.min(
            MAX_POLL_MS,
            BASE_POLL_MS * Math.pow(2, Math.min(this.consecutiveErrors, 3))
          );
          if (this.hasActiveWork && this.consecutiveErrors < 6) {
            this.startPolling();
          }
          return;
        }

        this.consecutiveErrors = 0;

        const fetchedJobs =
          jobsResult.status === "fulfilled"
            ? jobsResult.value.skipped
              ? this.jobs
              : this.extractList(jobsResult.value)
            : this.jobs;
        const fetchedPipes =
          pipesResult.status === "fulfilled"
            ? pipesResult.value.skipped
              ? this.pipelines
              : this.extractList(pipesResult.value)
            : this.pipelines;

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
              ? this.$axios("sync/jobs/", { params: { limit: 15 }, skipInterceptor: true }).catch(
                  () => null
                )
              : Promise.resolve(null),
            missingPipe
              ? this.$axios("sync/pipelines/", { params: { limit: 8 }, skipInterceptor: true }).catch(
                  () => null
                )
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

        if (!includeRecent && this.recentWatchedIds.size > 0) {
          const nextJobIds = new Set(nextJobs.map((j) => j.id));
          for (const oldJ of this.jobs) {
            if (
              this.recentWatchedIds.has(oldJ.id) &&
              !nextJobIds.has(oldJ.id) &&
              !this.dismissedIds.has(oldJ.id)
            ) {
              nextJobs.push(oldJ);
            }
          }
          const nextPipeIds = new Set(nextPipes.map((p) => p.id));
          for (const oldP of this.pipelines) {
            const pk = "pipe:" + oldP.id;
            if (
              this.recentWatchedIds.has(pk) &&
              !nextPipeIds.has(oldP.id) &&
              !this.dismissedIds.has(pk)
            ) {
              nextPipes.push(oldP);
            }
          }
        }

        const nextSig = this.computeStateSignature(nextJobs, nextPipes);
        if (nextSig === this.lastPollSignature) {
          this.unchangedTicks += 1;
          this.pollDelayMs = Math.min(6000, Math.round(BASE_POLL_MS * Math.pow(1.4, Math.min(this.unchangedTicks, 3))));
        } else {
          this.lastPollSignature = nextSig;
          this.resetBackoff();
        }

        this.jobs = nextJobs;
        this.pipelines = nextPipes;

        let anyPipelineProgress = false;
        const completedScreenIds = new Set();
        const nextActive = new Set();

        for (const j of this.jobs) {
          if (ACTIVE_STATUSES.has(j.status)) {
            nextActive.add(j.id);
            this.recentWatchedIds.add(j.id);
          } else if (this.previouslyActiveIds.has(j.id)) {
            if (j.fk_sync_screen) completedScreenIds.add(j.fk_sync_screen);
            if (j.status === "COMPLETED") {
              this.recentWatchedIds.delete(j.id);
            } else {
              this.recentWatchedIds.add(j.id);
            }
            this.liveAnnouncement = `${this.resolveScreenName(j)}: ${this.jobStatusLabel(j.status)}`;
          }
        }
        for (const p of this.pipelines) {
          const pk = "pipe:" + p.id;
          const prevDone = this.lastPipelineCompleted[p.id];
          const curDone = Number(p.completed_screens || 0) + Number(p.failed_screens || 0);
          if (prevDone !== undefined && curDone > prevDone) {
            anyPipelineProgress = true;
          }
          this.lastPipelineCompleted[p.id] = curDone;
          if (ACTIVE_STATUSES.has(p.status)) {
            nextActive.add(pk);
            this.recentWatchedIds.add(pk);
          } else if (this.previouslyActiveIds.has(pk)) {
            anyPipelineProgress = true;
            if (p.status === "COMPLETED") {
              this.recentWatchedIds.delete(pk);
            } else {
              this.recentWatchedIds.add(pk);
            }
            this.liveAnnouncement = `${p.group_name || ""}: ${this.jobStatusLabel(p.status)}`;
          }
        }
        this.previouslyActiveIds = nextActive;

        this.emitSummary();

        if (anyPipelineProgress) {
          this.$emit("refresh-screens");
        } else if (completedScreenIds.size > 0) {
          this.$emit("screens-completed", Array.from(completedScreenIds));
        }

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
        this.resetBackoff();
        this.fetchJobs({ includeRecent: true });
        return;
      }
      this.dismissedIds.delete(job.id);
      const idx = this.jobs.findIndex((j) => j.id === job.id);
      if (idx >= 0) this.jobs.splice(idx, 1, job);
      else this.jobs.unshift(job);
      this.previouslyActiveIds.add(job.id);
      this.recentWatchedIds.add(job.id);
      this.resetBackoff();
      this.emitSummary();
      this.startPolling();
    },
    trackNewPipeline(pipe) {
      if (!pipe || !pipe.id) {
        this.resetBackoff();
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
      this.resetBackoff();
      this.emitSummary();
      this.startPolling();
    },
    startPolling() {
      if (this.pollTimer || this.jobsEndpointUnavailable) return;
      if (typeof document !== "undefined" && document.hidden) return;
      this.pollTimer = setTimeout(async () => {
        this.pollTimer = null;
        if (!this.hasActiveWork) return;
        if (typeof document !== "undefined" && document.hidden) return;
        await this.fetchJobs({ includeRecent: false });
        if (this.hasActiveWork) {
          this.startPolling();
        }
      }, this.pollDelayMs);
    },
    stopPolling() {
      if (this.pollTimer) {
        clearTimeout(this.pollTimer);
        this.pollTimer = null;
      }
    },
    dismissItem(item, isPipeline) {
      const key = isPipeline ? "pipe:" + item.id : item.id;
      this.dismissedIds.add(key);
      this.recentWatchedIds.delete(key);
      if (!this.hasVisibleJobs) {
        this.showRecentPanel = false;
      }
      this.emitSummary();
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
        this.resetBackoff();
        const updated = res?.data?.data;
        if (actionName === "resume" || actionName === "retry-failed") {
          const targetKey = "job:" + (updated?.id || job.id);
          this.restartedKeys.add(targetKey);
          this.smoothPercents = { ...this.smoothPercents, [targetKey]: 1 };
        }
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
        this.resetBackoff();
        const updated = res?.data?.data;
        if (actionName === "resume") {
          const targetKey = "pipe:" + (updated?.id || pipe.id);
          this.restartedKeys.add(targetKey);
          this.smoothPercents = { ...this.smoothPercents, [targetKey]: 1 };
        }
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
  font-family: var(--font-family-sans, "Tajawal", sans-serif);
  border-color: rgba(var(--v-border-color), 0.16);
  background: rgb(var(--v-theme-surface));
  overflow: hidden;
  transition: border-color 0.2s ease;
}

.jobs-bar-card.is-active-panel {
  border-color: rgba(var(--v-theme-primary), 0.32);
}

.jobs-panel-header {
  padding: 10px 14px;
  background: rgba(var(--v-theme-on-surface), 0.02);
  border-bottom: 1px solid rgba(var(--v-border-color), 0.1);
}

.jobs-bar-card.is-collapsed .jobs-panel-header {
  border-bottom: none;
}

.jobs-panel-header.is-clickable {
  cursor: pointer;
  user-select: none;
}

.panel-title-text {
  font-size: 0.875rem;
  font-weight: 700;
  color: rgb(var(--v-theme-on-surface));
}

.panel-hint-text {
  font-size: 0.75rem;
  color: rgba(var(--v-theme-on-surface), 0.56);
}

.jobs-list-body {
  padding: 10px 12px 4px;
}

.jobs-list-body.is-idle-scroll {
  max-height: 260px;
  overflow-y: auto;
}

.job-row {
  border-radius: 10px;
  border: 1px solid rgba(var(--v-border-color), 0.12);
  background: rgba(var(--v-theme-on-surface), 0.015);
  transition: background-color 0.16s ease, border-color 0.16s ease;
}

.job-row.is-active-row {
  border-color: rgba(var(--v-theme-primary), 0.2);
  background: rgba(var(--v-theme-primary), 0.025);
}

.job-row.is-terminal-row {
  border-inline-start-width: 3px;
  background: rgb(var(--v-theme-surface));
}

.job-row.is-terminal-row:hover {
  background: rgba(var(--v-theme-on-surface), 0.025);
}

.job-row.is-terminal-row.tone-error {
  border-inline-start-color: rgb(var(--v-theme-error));
}

.job-row.is-terminal-row.tone-success,
.job-row.is-terminal-row.tone-teal {
  border-inline-start-color: #16a34a;
}

.job-row.is-terminal-row.tone-warning,
.job-row.is-terminal-row.tone-amber-darken-2 {
  border-inline-start-color: #d97706;
}

.job-row.is-terminal-row.tone-grey {
  border-inline-start-color: #64748b;
}

.job-main-info {
  min-width: 0;
  flex: 1 1 auto;
}

.job-name-text {
  font-size: 0.86rem;
  font-weight: 700;
  color: rgb(var(--v-theme-on-surface));
}

.job-meta-divider {
  color: rgba(var(--v-theme-on-surface), 0.3);
  font-size: 0.78rem;
}

.job-meta-inline {
  font-size: 0.78rem;
  color: rgba(var(--v-theme-on-surface), 0.68);
  font-variant-numeric: tabular-nums;
}

.cursor-help {
  cursor: help;
}

.job-actions-group {
  flex-shrink: 0;
}

.job-error-line {
  max-width: 100%;
  opacity: 0.92;
  padding-inline-start: 24px;
}

.panel-error-icon-btn {
  min-width: 28px !important;
  min-height: 28px !important;
}

.error-tooltip-text {
  white-space: pre-wrap;
  word-break: break-word;
  line-height: 1.5;
  display: block;
}

.panel-text-btn {
  font-size: 0.76rem !important;
  font-weight: 600 !important;
  letter-spacing: 0 !important;
}

.panel-labeled-btn {
  font-size: 0.75rem !important;
  font-weight: 700 !important;
  letter-spacing: 0 !important;
  padding-inline: 10px !important;
  height: 28px !important;
  border-radius: 8px !important;
}

.panel-dismiss-btn {
  min-width: 28px !important;
  min-height: 28px !important;
}

.panel-action-btn {
  min-width: 30px !important;
  min-height: 30px !important;
}

@media (pointer: coarse) {
  .panel-action-btn,
  .panel-dismiss-btn {
    min-width: 36px !important;
    min-height: 36px !important;
  }
  .panel-labeled-btn {
    height: 34px !important;
  }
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

/* Professional Progress Bar + Metrics */
.pro-progress-track {
  position: relative;
  width: 100%;
  height: 9px;
  border-radius: 999px;
  background: rgba(var(--v-theme-on-surface), 0.1);
  overflow: hidden;
  box-shadow: inset 0 1px 2px rgba(0, 0, 0, 0.08);
}

.pro-progress-fill {
  position: relative;
  height: 100%;
  border-radius: 999px;
  background: rgb(var(--v-theme-primary));
  transition: width 0.35s cubic-bezier(0.4, 0, 0.2, 1);
  min-width: 4px;
}

.pro-progress-fill.tone-success,
.pro-progress-fill.tone-teal {
  background: #16a34a;
}

.pro-progress-fill.tone-error {
  background: #dc2626;
}

.pro-progress-fill.tone-amber-darken-2,
.pro-progress-fill.tone-warning {
  background: #d97706;
}

.pro-progress-fill.tone-grey {
  background: #64748b;
}

.pro-progress-fill.is-animated::after {
  content: "";
  position: absolute;
  inset: 0;
  background: linear-gradient(
    90deg,
    transparent 0%,
    rgba(255, 255, 255, 0.35) 50%,
    transparent 100%
  );
  animation: pro-bar-shimmer 1.8s ease-in-out infinite;
}

.pro-progress-fill.is-indeterminate {
  width: 34% !important;
  animation: pro-bar-indeterminate 1.45s ease-in-out infinite alternate;
}

@keyframes pro-bar-shimmer {
  0% {
    transform: translateX(100%);
  }
  100% {
    transform: translateX(-100%);
  }
}

@keyframes pro-bar-indeterminate {
  from {
    margin-inline-start: 0%;
  }
  to {
    margin-inline-start: 66%;
  }
}

.pro-metrics-row {
  font-family: var(--font-family-sans, "Tajawal", sans-serif);
  font-size: 12px;
  color: rgba(var(--v-theme-on-surface), 0.72);
  font-variant-numeric: tabular-nums;
}

.metric-pill {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}

.pro-percent-badge {
  font-weight: 800;
  font-size: 12px;
  padding: 2px 8px;
  border-radius: 999px;
  background: rgba(var(--v-theme-primary), 0.12);
  color: rgb(var(--v-theme-primary));
  font-variant-numeric: tabular-nums;
}

.pro-percent-badge.tone-success,
.pro-percent-badge.tone-teal {
  background: rgba(22, 163, 74, 0.12);
  color: #15803d;
}

.pro-percent-badge.tone-error {
  background: rgba(239, 68, 68, 0.14);
  color: #dc2626;
}

.pro-percent-badge.tone-amber-darken-2,
.pro-percent-badge.tone-warning {
  background: rgba(245, 158, 11, 0.15);
  color: #b45309;
}

.gap-1 {
  gap: 0.25rem;
}
.gap-2 {
  gap: 0.5rem;
}
.gap-3 {
  gap: 0.75rem;
}

@media (prefers-reduced-motion: reduce) {
  .jobs-spin,
  .pro-progress-fill.is-animated::after,
  .pro-progress-fill.is-indeterminate {
    animation: none !important;
  }
  .pro-progress-fill {
    transition: none !important;
  }
}
</style>
