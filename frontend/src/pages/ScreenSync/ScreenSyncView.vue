<template>
  <div fluid class="pa-0 main-pulse-layout">
    <!-- Main Content Stage -->
    <v-container fluid class="pa-4 pa-md-6 pb-md-4 position-relative sync-container" style="z-index: 1">
      <!-- World-Class Sync Center Masthead -->
      <div class="sync-masthead d-flex align-center justify-space-between flex-wrap gap-4 mb-5">
        <div class="d-flex align-center gap-3">
          <div class="masthead-icon-badge">
            <v-icon icon="mdi-sync" size="24" color="white" />
          </div>
          <div>
            <div class="d-flex align-center flex-wrap gap-2">
              <h1 class="text-h5 font-weight-black masthead-title">
                {{ $t("activePipelinesTitle") }}
              </h1>
              <v-chip
                v-if="isSyncReceiver"
                size="small"
                color="info"
                variant="tonal"
                prepend-icon="mdi-eye-outline"
                class="font-weight-bold"
              >
                {{ $t("receiverReadOnlyBadge") }}
              </v-chip>
            </div>
            <p class="text-caption opacity-65 mb-0 mt-1">
              {{
                sync_groups?.length !== 1
                  ? $t("pipelinesActive", { count: sync_groups?.length })
                  : $t("pipelineActive", { count: sync_groups?.length })
              }}
              <template v-if="!loading?.groups && syncMatrixStats.total > 0">
                • {{ syncMatrixStats.synced }} من {{ syncMatrixStats.total }} شاشة متزامنة
              </template>
              <template v-if="lastRefreshedLabel">
                • آخر تحديث: {{ lastRefreshedLabel }}
              </template>
            </p>
          </div>
        </div>

        <div class="d-flex align-center flex-wrap gap-2">
          <v-btn v-if="!isSyncReceiver && (backgroundEnabled || backgroundJobsSummary.totalVisible > 0)" variant="flat" size="small"
            class="toolbar-btn toolbar-btn-secondary" aria-label="عرض عمليات المزامنة الجارية والسابقة"
            title="عرض ومتابعة عمليات المزامنة الجارية والسابقة" @click="$refs.syncPanel?.togglePanel()">
            <v-icon start icon="mdi-sync" :color="backgroundJobsSummary.activeCount > 0
                ? 'primary'
                : backgroundJobsSummary.failedCount > 0
                  ? 'error'
                  : undefined
              " size="17"></v-icon>
            عمليات المزامنة
            <v-chip v-if="
              backgroundJobsSummary.activeCount +
              backgroundJobsSummary.pausedCount +
              backgroundJobsSummary.failedCount >
              0
            " size="x-small" class="ms-2" :color="backgroundJobsSummary.activeCount > 0
              ? 'primary'
              : backgroundJobsSummary.failedCount > 0
                ? 'error'
                : 'warning'
              " variant="flat">
              {{
                backgroundJobsSummary.activeCount +
                backgroundJobsSummary.pausedCount +
                backgroundJobsSummary.failedCount
              }}
            </v-chip>
          </v-btn>
          <v-btn variant="flat" size="small" class="toolbar-btn toolbar-btn-secondary"
            aria-label="تحديث حالات الشاشات والمجموعات" :loading="loading?.groups" @click="refreshAllGroups">
            <v-icon icon="mdi-refresh" start size="17"></v-icon>
            تحديث الكل
          </v-btn>
          <v-btn variant="flat" size="small" color="primary" class="toolbar-btn toolbar-btn-primary"
            :aria-label="$t('syncNewScreens')" @click="syncAllNewScreens"
            :disabled="loading?.groups && !loading?.sync_screen" :loading="loading?.sync_screen">
            <v-icon icon="mdi-cog-sync-outline" start size="17"></v-icon>
            {{ $t("syncNewScreens") }}
          </v-btn>
          <!-- <v-btn
            variant="flat"
            size="small"
            color="primary"
            class="action-btn-premium group-btn-primary toolbar-btn"
            :aria-label="$t('newPipeline')"
            @click="openCreateGroupDialog"
          >
            <v-icon icon="mdi-plus" start size="16"></v-icon>
            {{ $t("newPipeline") }}
          </v-btn> -->
        </div>
      </div>

      <!-- Global Health Matrix (KPI Cards) -->
      <v-row class="mb-4" dense>
        <v-col
          v-for="(metric, idx) in metricCards"
          :key="metric.key"
          cols="12"
          sm="6"
          md="3"
          class="pa-2"
        >
          <div class="health-matrix-node" :class="metric.colorClass">
            <div class="node-content">
              <div class="d-flex justify-space-between align-center mb-3">
                <div class="d-flex align-center gap-2">
                  <div class="metric-label">
                    {{ metric.label }}
                  </div>
                </div>
                <div class="metric-icon-box" :class="metric.colorClass">
                  <v-icon size="18" :icon="metric.icon" color="white"></v-icon>
                </div>
              </div>

              <div class="d-flex align-end justify-space-between">
                <div>
                  <div v-if="loading?.groups" class="skeleton-bone" style="width: 60px; height: 28px"></div>
                  <template v-else>
                    <div class="metric-value">{{ metric.value }}</div>
                    <div class="metric-subtext mt-1">{{ metric.subtext }}</div>
                  </template>
                </div>
              </div>
            </div>
          </div>
        </v-col>
      </v-row>

      <!-- Unified Live Sync Activity & Background Jobs Strip (Directly below the 4 KPI cards) -->
      <v-row
        v-if="!isSyncReceiver"
        v-show="hasAnyLiveDirectSync || directGroupNotice || backgroundJobsSummary.totalVisible > 0 || backgroundEnabled"
        class="mb-4 mt-0">
        <v-col cols="12" class="py-0">
          <SyncJobsAndSettingsPanel ref="syncPanel" :screens-map="screenNameMap" :direct-groups="activeDirectGroupsList"
            :direct-screens="activeDirectScreensList" :direct-notice="directGroupNotice"
            :stopping-screens="stoppingScreens" :jobs-backend-enabled="!isSyncReceiver && jobsBackendSupported"
            :retry-enabled="retryEnabled"
            @refresh-screens="onSyncActivityFinished" @screens-completed="onSyncScreensCompleted"
            @jobs-summary="backgroundJobsSummary = $event" @active-screen-progress="activeScreenProgress = $event"
            @active-group-progress="activeGroupProgress = $event" @screen-issues="handleBackgroundScreenIssues"
            @stop-group="stopGroupSequence" @stop-screen="stopScreenById"
            @clear-direct-notice="directGroupNotice = null" />
        </v-col>
      </v-row>

      <!-- Logic groups Stage -->
      <v-row>
        <v-col cols="12" class="pb-2">
          <div class="sync-control-bar pa-3 d-flex align-center justify-space-between flex-wrap gap-3">
            <!-- Live Search -->
            <v-text-field ref="searchField" v-model="searchInput" variant="outlined" density="compact"
              :placeholder="$t('searchPlaceholder')" prepend-inner-icon="mdi-magnify" clearable hide-details
              class="search-field flex-grow-1" style="max-width: 380px; min-width: 220px" :loading="loading?.groups"
              @keyup.enter="handleSearch" @keyup.esc="handleClearSearch" @click:clear="handleClearSearch">
              <template #append-inner>
                <kbd v-if="!searchInput" class="search-kbd" title="اضغط / للبحث السريع">/</kbd>
              </template>
            </v-text-field>

            <div class="d-flex align-center flex-wrap gap-2">
              <!-- Global Density Toggle -->
              <v-btn variant="text" size="small" color="grey-darken-2" class="toolbar-btn"
                :prepend-icon="allGroupsCompact ? 'mdi-view-sequential' : 'mdi-view-headline'"
                :aria-label="allGroupsCompact ? 'توسيع جميع المجموعات' : 'ضغط جميع المجموعات'"
                @click="toggleAllCompact">
                {{ allGroupsCompact ? "عرض تفصيلي" : "عرض مضغوط" }}
              </v-btn>

              <!-- Segmented Status Filter Pills -->
              <div class="segmented-filter-group d-flex align-center flex-wrap gap-1">
                <button v-for="tab in statusFilterTabs" :key="tab.key" type="button" class="seg-filter-btn" :class="{
                  'is-active': statusFilter === tab.key,
                  'is-error-tab': tab.key === 'failed',
                }" :aria-pressed="statusFilter === tab.key" @click="statusFilter = tab.key">
                  <span>{{ tab.label }}</span>
                  <span class="seg-count">{{ tab.count }}</span>
                </button>
              </div>
            </div>
          </div>
        </v-col>

        <!-- Skeleton groups Cards (loading state) -->
        <template v-if="loading?.groups">
          <v-col v-for="n in 3" :key="'skel-group-' + n" cols="12" xl="4" lg="6">
            <div class="pipeline-card-glass skeleton-pipeline-card" :style="{ animationDelay: (n - 1) * 100 + 'ms' }">
              <div class="pipeline-header pa-5 d-flex align-center">
                <div class="skeleton-bone" style="
                    width: 34px;
                    height: 34px;
                    border-radius: 10px;
                    margin-left: 12px;
                  "></div>
                <div class="flex-grow-1">
                  <div class="skeleton-bone" style="width: 50%; height: 12px; margin-bottom: 8px"></div>
                  <div class="skeleton-bone" style="width: 30%; height: 8px"></div>
                </div>
              </div>
              <div class="pa-4 d-flex flex-column" style="gap: 8px">
                <div v-for="s in 3" :key="s" class="skeleton-bone"
                  style="width: 100%; height: 44px; border-radius: 12px"></div>
              </div>
              <div class="pipeline-footer pa-4 d-flex justify-end gap-2">
                <div class="skeleton-bone" style="width: 100px; height: 30px; border-radius: 10px"></div>
                <div class="skeleton-bone" style="width: 110px; height: 30px; border-radius: 10px"></div>
              </div>
            </div>
          </v-col>
        </template>
        <v-col v-else v-for="(group, gIdx) in filteredGroups" :key="group?.id" cols="12" xl="4" lg="6">
          <div class="pipeline-card-glass">
            <!-- Pipeline Header -->
            <div class="pipeline-header pa-4 pb-3">
              <div class="d-flex align-center gap-3">
                <div class="pipeline-badge">
                  <v-icon icon="mdi-pipe" size="14" color="white"></v-icon>
                </div>
                <div class="flex-grow-1 overflow-hidden">
                  <div class="d-flex align-center flex-wrap gap-2">
                    <h3 class="text-subtitle-1 font-weight-black leading-none text-truncate">
                      {{ group?.name_ar }}
                    </h3>
                  </div>
                  <div class="d-flex align-center flex-wrap gap-3 mt-1">
                    <span class="text-caption opacity-60 font-weight-medium">
                      <v-icon icon="mdi-monitor" size="12" class="me-1"></v-icon>
                      {{
                        group?.screens?.length !== 1
                          ? $t("screensCount", {
                            count: group?.screens?.length,
                          })
                          : $t("screenCount", {
                            count: group?.screens?.length,
                          })
                      }}
                    </span>
                    <span v-if="groupHealthMap[group?.id]?.total > 0" class="text-caption font-weight-bold" :class="groupHealthMap[group?.id].percent === 100
                      ? 'text-success'
                      : groupHealthMap[group?.id].failed > 0
                        ? 'text-error'
                        : 'text-medium-emphasis'
                      ">
                      {{ groupHealthMap[group?.id].synced }} / {{ groupHealthMap[group?.id].total }}
                      متزامنة ({{ groupHealthMap[group?.id].percent }}%)
                    </span>
                  </div>
                </div>
                <div class="d-flex align-center gap-1 flex-shrink-0">
                  <v-btn icon variant="text" size="x-small" :color="isCompact(group?.id) ? 'primary' : undefined"
                    class="header-action-btn" :class="{ 'opacity-60': !isCompact(group?.id) }"
                    :aria-label="isCompact(group?.id) ? $t('expandView') : $t('compactView')"
                    :title="isCompact(group?.id) ? $t('expandView') : $t('compactView')"
                    @click="toggleCompact(group?.id)">
                    <v-icon :icon="isCompact(group?.id) ? 'mdi-view-sequential' : 'mdi-view-headline'
                      " size="18"></v-icon>
                    <v-tooltip activator="parent" location="top">{{
                      isCompact(group?.id) ? $t("expandView") : $t("compactView")
                    }}</v-tooltip>
                  </v-btn>
                  <v-menu v-if="!isSyncReceiver" location="bottom end" :close-on-content-click="true">
                    <template v-slot:activator="{ props }">
                      <v-btn icon variant="text" size="x-small" v-bind="props" class="opacity-60 header-action-btn"
                        :aria-label="`خيارات مجموعة ${group?.name_ar}`" title="خيارات المجموعة">
                        <v-icon icon="mdi-dots-vertical" size="18"></v-icon>
                      </v-btn>
                    </template>
                    <v-list class="glass-list-premium" density="compact">
                      <v-list-item prepend-icon="mdi-cloud-upload-outline" :title="$t('uploadAllSeq')"
                        :disabled="isGrroupEmpty(group, 'push')"
                        @click="confirmAndRunGroupSequence(group, 'push')"></v-list-item>
                      <v-list-item prepend-icon="mdi-cloud-download-outline" :title="$t('downloadAllSeq')"
                        :disabled="isGrroupEmpty(group, 'pull')"
                        @click="confirmAndRunGroupSequence(group, 'pull')"></v-list-item>
                      <v-divider class="my-1 opacity-10"></v-divider>
                      <v-list-item prepend-icon="mdi-pencil-outline" :title="$t('edit_group')"
                        @click="openEditGroupDialog(group)"></v-list-item>
                    </v-list>
                  </v-menu>
                </div>
              </div>

              <!-- Group Sync Health Progress Bar -->
              <v-progress-linear v-if="groupHealthMap[group?.id]?.total > 0"
                :model-value="groupHealthMap[group?.id].percent" :color="groupHealthMap[group?.id].percent === 100
                  ? 'success'
                  : groupHealthMap[group?.id].failed > 0
                    ? 'error'
                    : 'primary'
                  " height="4" rounded class="mt-3 group-health-bar" />
            </div>

            <!-- Pipeline Body -->
            <div class="pipeline-body pa-4 custom-scrollbar" :class="{ 'is-scrollable': group?.screens?.length > 5 }">
              <!-- Skeleton Loading State -->
              <div v-if="loading[`screens_${group?.id}`]" class="d-flex flex-column" style="gap: 8px">
                <div v-for="n in 3" :key="'skel-' + n" class="skeleton-bone"
                  style="width: 100%; height: 44px; border-radius: 12px"></div>
              </div>
              <div v-if="appliedSearch && isGroupNameOnlyMatch(group)"
                class="text-caption text-primary mb-2 px-1 d-flex align-center gap-1">
                <v-icon icon="mdi-information-outline" size="14" />
                <span>{{ $t("groupNameMatchedHint", { count: group?.screens?.length || 0 }) }}</span>
              </div>
              <draggable v-if="!loading[`screens_${group?.id}`] && !isGrroupEmpty(group)" :list="group?.screens"
                :group="'group-' + group?.id" item-key="screen_id" handle=".node-drag-handle"
                :disabled="isSyncReceiver || !reorderEnabled"
                class="pipeline-nodes-track" @change="onDragChange($event, group)">
                <template #item="{ element, index }">
                  <div v-show="isScreenVisibleInSearch(group, element)" class="logic-node-card" :class="{
                    'is-receiver-node': isSyncReceiver,
                    'is-active': !isSyncReceiver && screenRuntimeMap[element.id]?.isSyncing,
                    'is-success':
                      !screenRuntimeMap[element.id]?.isSyncing &&
                      (element.status === 2 || element.status === 'success'),
                    'is-new-updates':
                      !screenRuntimeMap[element.id]?.isSyncing && element.status === 3,
                    'is-partial':
                      !screenRuntimeMap[element.id]?.isSyncing &&
                      (element.status === 4 || element.status === 5),
                    'is-failed':
                      !screenRuntimeMap[element.id]?.isSyncing && element.status === 99,
                    'is-compact': isCompact(group?.id),
                  }">
                    <!-- Top Row: Drag (when enabled) + Order + Screen Title + Actions/Receiver Date -->
                    <div class="node-top-row d-flex align-center gap-2 w-100">
                      <div v-if="!isSyncReceiver && reorderEnabled" class="node-drag-handle reveal-on-hover" :aria-label="`سحب لإعادة ترتيب ${element?.screen}`">
                        <v-icon size="16" icon="mdi-drag-vertical"></v-icon>
                      </div>
                      <div class="node-id-tag">{{ index + 1 }}</div>

                      <div class="node-title-wrap flex-grow-1 overflow-hidden">
                        <span class="text-body-2 font-weight-bold text-truncate d-block" :title="element?.screen">{{
                          element?.screen }}</span>
                      </div>

                      <div
                        v-if="(isSyncReceiver || isCompact(group?.id) || Boolean(element?.sync_error)) && !screenRuntimeMap[element.id]?.isSyncing"
                        class="node-status-indicator">
                        <v-tooltip location="top" :open-delay="element?.sync_error ? 100 : 250" max-width="360">
                          {{
                            element?.sync_error ||
                            getScreenStatusLabel(element)
                          }}
                          <template #activator="{ props }">
                            <v-icon v-bind="props"
                              :color="element?.sync_error ? 'error' : getStatusColor(element.status)"
                              :icon="element?.sync_error ? 'mdi-alert-circle' : getStatusIcon(element.status)" size="18"
                              :class="{ 'cursor-pointer': Boolean(element?.sync_error) }"
                              @click.stop="element?.sync_error && openErrorDetailDialog(element, group)">
                            </v-icon>
                          </template>
                        </v-tooltip>
                      </div>

                      <!-- Receiver Read-Only Sync Date + Optional Log View -->
                      <div v-if="isSyncReceiver" class="node-actions node-receiver-meta d-flex align-center gap-1 flex-shrink-0">
                        <span
                          class="node-receiver-date-pill"
                          :class="element?.last_synced_at ? 'has-date' : 'no-date'"
                          :title="
                            element?.last_synced_at
                              ? `${$t('syncDateLabel')}: ${formatFullDateTime(element.last_synced_at)}${element?.last_sync_source_system ? ` (${element.last_sync_source_system})` : ''}`
                              : $t('notSyncedYetLabel')
                          "
                        >
                          <v-icon
                            :icon="element?.last_synced_at ? 'mdi-calendar-clock-outline' : 'mdi-clock-outline'"
                            size="13"
                          />
                          <span>{{
                            element?.last_synced_at
                              ? formatLastSynced(element.last_synced_at)
                              : $t("notSyncedYetLabel")
                          }}</span>
                        </span>
                        <v-btn
                          v-if="$perm('view', 'synchronization-logs') || $perm('view', 'sync-logs')"
                          icon
                          variant="text"
                          size="x-small"
                          color="grey-darken-1"
                          class="node-action-btn node-menu-btn"
                          :aria-label="`${$t('viewSyncLog')} ${element?.screen}`"
                          :title="$t('viewSyncLog')"
                          @click.stop="openScreenSyncLog(element)"
                        >
                          <v-icon icon="mdi-history" size="16" />
                        </v-btn>
                      </div>

                      <!-- Sender Actions -->
                      <div v-else class="node-actions d-flex align-center gap-1 flex-shrink-0">
                        <v-btn v-if="screenRuntimeMap[element.id]?.isSyncing" variant="tonal" color="error"
                          size="x-small" class="node-action-btn node-action-labeled"
                          :loading="Boolean(stoppingScreens[element.id])"
                          :aria-label="`إيقاف مزامنة ${element?.screen}`" :title="`إيقاف مزامنة ${element?.screen}`"
                          @click="stopScreenSync(element)">
                          <v-icon icon="mdi-stop" start size="15"></v-icon>
                          إيقاف
                        </v-btn>
                        <template v-else>
                          <v-btn v-if="element?.settings?.can_pull" variant="tonal" color="grey-darken-2" size="x-small"
                            class="node-action-btn node-action-labeled" :aria-label="`سحب ${element?.screen}`"
                            title="سحب" @click="syncScreen(element, 'pull')">
                            <v-icon icon="mdi-cloud-download-outline" start size="15"></v-icon>
                            <span class="d-none d-sm-inline">سحب</span>
                          </v-btn>
                          <v-btn
                            v-if="isScreenRetryable(element) && retryEnabled"
                            variant="tonal"
                            :color="Number(element.status) === 99 ? 'error' : 'warning'"
                            size="x-small"
                            class="node-action-btn node-action-labeled"
                            :aria-label="`${$t('retryFailedAction')} ${element?.screen}`"
                            :title="$t('retryFailedAction')"
                            @click="retryScreenFailed(element, { group })"
                          >
                            <v-icon icon="mdi-refresh" start size="15"></v-icon>
                            <span class="d-none d-sm-inline">{{ $t("retryFailedAction") }}</span>
                          </v-btn>
                          <v-btn v-else-if="element?.status != 2 && !isScreenRetryable(element)" variant="tonal" color="primary" size="x-small"
                            class="node-action-btn node-action-labeled"
                            :aria-label="`${element.status === 5 ? 'استئناف المزامنة' : $t('upload')} ${element?.screen}`"
                            :title="element.status === 5 ? 'استئناف المزامنة' : $t('upload')"
                            @click="syncScreen(element, 'push', { group })">
                            <v-icon icon="mdi-cloud-upload-outline" start size="15"></v-icon>
                            <span class="d-none d-sm-inline">{{
                              element.status === 5 ? "استئناف" : $t("upload")
                            }}</span>
                          </v-btn>

                          <v-menu v-if="hasScreenMenuActions(element)" location="bottom end" :close-on-content-click="true">
                            <template v-slot:activator="{ props }">
                              <v-btn v-bind="props" icon variant="text" size="x-small"
                                class="node-action-btn node-menu-btn"
                                :aria-label="`خيارات إضافية لـ ${element?.screen}`" title="خيارات إضافية">
                                <v-icon icon="mdi-dots-vertical" size="16"></v-icon>
                              </v-btn>
                            </template>
                            <v-list density="compact" class="glass-list-premium">
                              <v-list-item
                                v-if="resyncEnabled"
                                prepend-icon="mdi-sync-circle"
                                :title="$t('fullResync')"
                                @click="confirmFullResync(element, group)"
                              />
                              <v-list-item
                                v-if="retryEnabled && isScreenRetryable(element)"
                                prepend-icon="mdi-refresh-alert"
                                :title="$t('retryFailedAction')"
                                @click="retryScreenFailed(element, { group })"
                              />
                              <v-list-item v-if="element?.sync_error" prepend-icon="mdi-alert-circle-outline"
                                title="عرض تفاصيل الخطأ" class="text-error"
                                @click="openErrorDetailDialog(element, group)" />
                              <v-list-item
                                v-if="$perm('view', 'synchronization-logs') || $perm('view', 'sync-logs')"
                                prepend-icon="mdi-history"
                                :title="$t('viewSyncLog')" @click="openScreenSyncLog(element)" />
                            </v-list>
                          </v-menu>
                        </template>
                      </div>
                    </div>

                    <!-- Bottom Row: Status Dot + Dependency Badge + Last Synced (Expanded View / Active Sync) -->
                    <div v-if="!isCompact(group?.id) || (!isSyncReceiver && screenRuntimeMap[element.id]?.progress)"
                      class="node-sub-row d-flex align-center flex-wrap gap-2 mt-2 w-100">
                      <v-chip v-if="!isSyncReceiver && screenRuntimeMap[element.id]?.progress" size="x-small" color="primary"
                        variant="flat" class="font-weight-bold flex-shrink-0">
                        {{
                          screenRuntimeMap[element.id].progress.total > 0 ||
                            screenRuntimeMap[element.id].progress.percent > 0
                            ? `${screenRuntimeMap[element.id].progress.percent}%`
                            : screenRuntimeMap[element.id].progress.shortLabel || "جاري التنفيذ..."
                        }}
                        <v-tooltip v-if="screenRuntimeMap[element.id].progress.total > 0" activator="parent"
                          location="top">
                          {{ screenRuntimeMap[element.id].progress.processed }} /
                          {{ screenRuntimeMap[element.id].progress.total }} سجل
                        </v-tooltip>
                      </v-chip>
                      <span v-else class="status-dot-pill flex-shrink-0"
                        :class="'tone-' + getStatusColor(element.status)">
                        <span class="status-dot" />
                        <span>{{ getScreenStatusLabel(element) }}</span>
                      </span>

                      <v-chip v-if="
                        !isSyncReceiver &&
                        !screenRuntimeMap[element.id]?.progress &&
                        element.status !== 2 &&
                        screenBlockingMap[`${group?.id}:${element.id}`]?.count > 0
                      " size="x-small" color="warning" variant="tonal" prepend-icon="mdi-lock-clock"
                        class="flex-shrink-0">
                        بانتظار شاشة معتمدة
                        <v-tooltip activator="parent" location="top">
                          يجب إكمال مزامنة الشاشات المعتمدة التالية أولاً:
                          {{ screenBlockingMap[`${group?.id}:${element.id}`].names }}
                        </v-tooltip>
                      </v-chip>

                      <span v-if="!screenRuntimeMap[element.id]?.progress && element?.last_synced_at"
                        class="node-meta-line text-caption opacity-70 d-inline-flex align-center gap-1"
                        :title="formatFullDateTime(element.last_synced_at)">
                        <v-icon icon="mdi-clock-outline" size="12" />
                        <span>{{ $t("syncDateLabel") }}: {{ formatFullDateTime(element.last_synced_at) }}</span>
                      </span>
                      <span
                        v-else-if="isSyncReceiver && !element?.last_synced_at"
                        class="node-meta-line text-caption opacity-50 d-inline-flex align-center gap-1"
                      >
                        <v-icon icon="mdi-clock-outline" size="12" />
                        <span>{{ $t("notSyncedYetLabel") }}</span>
                      </span>
                      <span
                        v-if="isSyncReceiver && element?.last_sync_source_system"
                        class="receiver-meta-chip"
                      >
                        {{ $t("sourceSystemLabel") }}: {{ element.last_sync_source_system }}
                      </span>
                      <span
                        v-if="isSyncReceiver && element?.last_sync_records_count != null && element.last_sync_records_count > 0"
                        class="receiver-meta-chip"
                      >
                        {{ Number(element.last_sync_records_count).toLocaleString() }} سجل
                      </span>
                    </div>

                    <!-- Full-width Progress Bar (Active Sync) -->
                    <v-progress-linear v-if="!isSyncReceiver && screenRuntimeMap[element.id]?.progress"
                      :model-value="screenRuntimeMap[element.id].progress.percent" :indeterminate="screenRuntimeMap[element.id].progress.total === 0 &&
                        screenRuntimeMap[element.id].progress.percent === 0
                        " height="4" rounded class="mt-2 w-100" color="primary"></v-progress-linear>
                  </div>
                </template>
              </draggable>

              <div v-else-if="isGrroupEmpty(group)" class="empty-pipeline-state">
                <div class="empty-icon-container mb-3">
                  <v-icon size="32" class="opacity-25" icon="mdi-connection"></v-icon>
                </div>
                <div class="text-body-2 opacity-35 font-weight-bold mb-1">
                  {{ $t("noScreensAttached") }}
                </div>
              </div>
            </div>

            <!-- Pipeline Footer -->
            <div class="pipeline-footer pa-4 d-flex flex-column gap-2">
              <div v-if="appliedSearch" class="text-caption opacity-70 d-flex align-center gap-1">
                <v-icon icon="mdi-information-outline" size="13" />
                <span>{{ $t("allScreensIncludedHint", { count: group?.screens?.length || 0 }) }}</span>
              </div>
              <!-- Receiver Read-Only Footer -->
              <div v-if="isSyncReceiver" class="d-flex gap-2 flex-grow-1 justify-space-between align-center flex-wrap">
                <div class="text-caption font-weight-medium" :class="groupHealthMap[group?.id]?.pendingPush === 0 && groupHealthMap[group?.id]?.total > 0
                  ? 'text-success'
                  : 'opacity-70'
                  ">
                  <template v-if="groupHealthMap[group?.id]?.total === 0">
                    لا توجد شاشات مرتبطة
                  </template>
                  <template v-else-if="groupHealthMap[group?.id]?.pendingPush === 0">
                    <v-icon icon="mdi-check-circle-outline" size="14" class="me-1" />
                    جميع الشاشات متزامنة
                  </template>
                  <template v-else>
                    <v-icon icon="mdi-eye-outline" size="14" class="me-1" />
                    {{ $t("receiverReadOnlyFooter") }}
                  </template>
                </div>
                <div class="text-caption opacity-75 d-inline-flex align-center gap-1">
                  <v-icon icon="mdi-calendar-clock-outline" size="14" />
                  <template v-if="groupHealthMap[group?.id]?.latestSyncedAt">
                    <span>{{ $t("lastGroupSyncLabel") }}: {{ formatLastSynced(groupHealthMap[group?.id].latestSyncedAt) }}</span>
                  </template>
                  <template v-else>
                    <span>{{ $t("notSyncedYetLabel") }}</span>
                  </template>
                </div>
              </div>
              <!-- Sender Action Footer -->
              <div v-else class="d-flex gap-2 flex-grow-1 justify-space-between align-center flex-wrap">
                <div v-if="
                  !loading[`pull_${group?.id}`] &&
                  !loading[`push_${group?.id}`] &&
                  !activeGroupProgress[group?.id] &&
                  !groupProgress[group?.id]
                " class="text-caption font-weight-medium" :class="groupHealthMap[group?.id]?.pendingPush === 0 && groupHealthMap[group?.id]?.total > 0
                  ? 'text-success'
                  : 'opacity-60'
                  ">
                  <template v-if="groupHealthMap[group?.id]?.total === 0">
                    لا توجد شاشات مرتبطة
                  </template>
                  <template v-else-if="groupHealthMap[group?.id]?.pendingPush === 0">
                    <v-icon icon="mdi-check-circle-outline" size="14" class="me-1" />
                    جميع الشاشات متزامنة
                  </template>
                </div>
                <div class="d-flex gap-2 align-center flex-wrap ms-auto">
                  <template v-if="
                    !loading[`pull_${group?.id}`] &&
                    !loading[`push_${group?.id}`] &&
                    !activeGroupProgress[group?.id] &&
                    !groupProgress[group?.id]
                  ">
                    <v-btn v-if="retryEnabled && getGroupFailedScreens(group).length > 0" variant="tonal" size="small" color="error"
                      class="action-btn-premium px-3" :aria-label="`إعادة محاولة الشاشات الفاشلة في ${group?.name_ar}`"
                      @click="confirmRetryFailedGroupScreens(group)">
                      <v-icon icon="mdi-refresh-alert" start size="16"></v-icon>
                      إعادة الفاشلة ({{ getGroupFailedScreens(group).length }})
                    </v-btn>
                    <v-btn variant="outlined" size="small" color="grey-darken-2" class="action-btn-premium px-4"
                      :loading="loading[`pull_${group?.id}`]" :disabled="isGrroupEmpty(group, 'pull')"
                      :aria-label="`${$t('downloadAll')} - ${group?.name_ar}`"
                      @click="confirmAndRunGroupSequence(group, 'pull')">
                      <v-icon icon="mdi-cloud-download-outline" start size="16"></v-icon>
                      {{ $t("downloadAll") }}
                    </v-btn>
                    <v-btn variant="flat" size="small" color="primary" class="action-btn-premium px-4"
                      :loading="loading[`push_${group?.id}`]" :disabled="isGrroupEmpty(group, 'push')"
                      :aria-label="`${$t('uploadAll')} - ${group?.name_ar}`"
                      @click="confirmAndRunGroupSequence(group, 'push')">
                      <v-icon icon="mdi-cloud-upload-outline" start size="16"></v-icon>
                      {{ $t("uploadAll") }}
                    </v-btn>
                  </template>
                  <template v-else>
                    <div class="d-flex w-100 justify-space-between align-center gap-2">
                      <div class="d-flex align-center gap-2 overflow-hidden">
                        <v-progress-circular indeterminate size="14" width="2" color="primary"></v-progress-circular>
                        <span class="text-caption font-weight-bold text-truncate">
                          {{
                            activeGroupProgress[group?.id]
                              ? "تُزامَن المجموعة (انظر لوحة النشاط أعلى الصفحة)"
                              : groupProgress[group?.id]?.screenName || $t("syncing")
                          }}
                        </span>
                        <span v-if="(activeGroupProgress[group?.id]?.total || groupProgress[group?.id]?.total) > 0"
                          class="text-caption font-weight-bold text-primary flex-shrink-0">
                          ({{ (activeGroupProgress[group?.id] || groupProgress[group?.id]).percent }}%)
                        </span>
                      </div>
                      <v-btn variant="flat" size="x-small" color="error" class="action-btn-premium px-3"
                        :aria-label="`إيقاف مزامنة مجموعة ${group?.name_ar}`" @click="stopGroupSequence(group?.id)">
                        <v-icon icon="mdi-stop" start size="14"></v-icon>
                        {{ $t("stop") }}
                      </v-btn>
                    </div>
                  </template>
                </div>
              </div>
            </div>
          </div>
        </v-col>

        <v-col cols="12" v-if="!loading?.groups && filteredGroups.length === 0">
          <div class="no-pipelines-empty pa-16 text-center">
            <div class="empty-glow"></div>
            <div class="empty-icon-float mb-6">
              <v-icon size="56" class="opacity-15" icon="mdi-pipe-disconnected"></v-icon>
            </div>
            <h3 class="text-h5 font-weight-black mb-2">
              {{
                appliedSearch || statusFilter !== "all"
                  ? $t("noMatchingPipelines")
                  : $t("noActivePipelines")
              }}
            </h3>
            <p class="text-body-2 opacity-50 mb-8 mx-auto" style="max-width: 360px">
              {{
                appliedSearch || statusFilter !== "all"
                  ? $t("adjustSearch")
                  : $t("buildFirstWorkflow")
              }}
            </p>
            <v-btn v-if="!isSyncReceiver && !appliedSearch && statusFilter === 'all'" variant="flat" size="large" color="primary"
              class="action-btn-premium group-btn-primary px-10" @click="openCreateGroupDialog">
              <v-icon icon="mdi-plus" start></v-icon>
              {{ $t("createFirstPipeline") }}
            </v-btn>
            <v-btn v-else-if="appliedSearch || statusFilter !== 'all'" variant="tonal" color="primary" class="action-btn-premium" @click="resetAllFilters">
              <v-icon icon="mdi-filter-off-outline" start></v-icon>
              إعادة ضبط الفلاتر
            </v-btn>
          </div>
        </v-col>
      </v-row>
    </v-container>

    <!-- Bulk Groups Assignment Dialog -->
    <custom-dialog v-model="assignDialog.show" width="520" height="auto" :title="$t('attachScreens')">
      <template v-slot>
        <v-container class="pa-8 py-5">
          <!-- <div class="dialog-header-icon mb-5">
            <v-icon
              :icon="
                assignDialog.mode === 'screen'
                  ? 'mdi-pipe'
                  : 'mdi-monitor-multiple'
              "
              size="24"
              color="white"
            ></v-icon>
          </div> -->
          <!-- <h2 class="">
            {{}}
          </h2> -->
          <!-- Screen Selection (Multi-Add to Group) -->
          <div v-if="assignDialog.mode === 'group'" class="mb-3">
            <auto-list v-model="assignDialog.selectedScreens" name="parent_screen" :label="$t('screens')" hideDetails
              multiple :objects="screens_list"></auto-list>
          </div>

          <div class="d-flex gap-3 mt-7">
            <v-btn variant="tonal" class="flex-grow-1 action-btn-premium" @click="assignDialog.show = false">{{
              $t("syncCancel") }}</v-btn>
            <v-btn variant="flat" color="primary" class="flex-grow-1 action-btn-premium"
              :loading="assignDialog?.loading" @click="confirmAssignment">
              <v-icon icon="mdi-check" start></v-icon>
              {{ $t("syncConfirm") }}
            </v-btn>
          </div>
        </v-container>
      </template>
    </custom-dialog>

    <!-- Create / Edit Group Dialog -->
    <custom-dialog v-model="showAddGroup" width="450" height="auto"
      :title="group_data?.id ? $t('edit_group') : $t('createPipeline')">
      <template v-slot>
        <!-- <div class="dialog-header-icon mb-5">
        <v-icon icon="mdi-plus" size="24" color="white"></v-icon>
      </div> -->
        <v-container class="pa-8 py-5">
          <!-- <h2 class="text-h5 font-weight-black mb-2">Create Pipeline</h2> -->
          <!-- <p class="text-body-2 opacity-50 mb-3">
            {{ $t("designNewWorkflow") }}
          </p> -->

          <v-form ref="group_form">
            <fields :data="group_data" url="screen-sync" :attr="{}"></fields>
          </v-form>

          <div class="d-flex gap-3 mt-7">
            <v-btn variant="tonal" class="flex-grow-1 action-btn-premium" @click="showAddGroup = false">{{
              $t("syncCancel") }}</v-btn>
            <v-btn v-if="!group_data?.id" variant="flat" color="primary" class="flex-grow-1 action-btn-premium"
              :loading="loading?.group_btn" @click="createGroup">
              <v-icon icon="mdi-check" start></v-icon>
              {{ $t("createPipeline") }}
            </v-btn>
            <v-btn v-else variant="flat" color="success" class="flex-grow-1 action-btn-premium"
              :loading="loading?.group_btn" @click="editGroup">
              <v-icon icon="mdi-pencil" start></v-icon>
              {{ $t("edit_group") }}
            </v-btn>
          </div>
          <!-- <v-text-field
            v-model="newGroupName"
            label="Pipeline Name"
            variant="outlined"
            color="primary"
            class="premium-input mb-6"
            placeholder="e.g. Main Sync Flow"
            autofocus
            @keyup.enter="createGroup"
          ></v-text-field> -->
          <!-- <v-btn
            block
            height="48"
            class="action-btn-premium group-btn-primary"
            @click="createGroup"
          >
            <v-icon icon="mdi-check" start></v-icon>
            {{ $t("createPipeline") }}
          </v-btn> -->
        </v-container>
      </template>
    </custom-dialog>

    <!-- Premium Confirmation Dialog -->
    <v-dialog v-model="confirmDialog.show" max-width="400">
      <v-card class="premium-pulse-dialog pa-8 text-center">
        <div class="dialog-header-icon mb-5" :class="confirmDialog.type || 'error'">
          <v-icon color="white" size="28" :icon="confirmDialog.type === 'primary' || confirmDialog.type === 'info'
            ? 'mdi-information-outline'
            : 'mdi-alert-outline'
            "></v-icon>
        </div>
        <h2 class="text-h5 font-weight-black mb-2">
          {{ confirmDialog.title }}
        </h2>
        <p class="text-body-2 opacity-70 mb-6">{{ confirmDialog.message }}</p>

        <div class="d-flex gap-3">
          <v-btn variant="tonal" class="flex-grow-1 action-btn-premium" @click="confirmDialog.show = false">
            {{ $t("syncCancel") }}
          </v-btn>
          <v-btn variant="flat" class="flex-grow-1 action-btn-premium" :color="confirmDialog.type || 'error'"
            :loading="confirmDialog?.loading" @click="confirmDialog.onConfirm()">
            {{ $t("syncConfirm") }}
          </v-btn>
        </div>
      </v-card>
    </v-dialog>
  </div>

  <!-- Copyable Screen Error Detail Dialog -->
  <v-dialog v-model="errorDetailDialog.show" max-width="560">
    <v-card class="premium-pulse-dialog pa-6">
      <div class="d-flex align-center justify-space-between mb-3">
        <div class="d-flex align-center gap-2">
          <v-icon icon="mdi-alert-circle-outline" color="error" size="22" />
          <div>
            <div class="text-subtitle-1 font-weight-bold">تفاصيل خطأ المزامنة</div>
            <div class="text-caption opacity-65">
              {{ errorDetailDialog.screenName }}
              <template v-if="errorDetailDialog.groupName">
                — {{ errorDetailDialog.groupName }}
              </template>
            </div>
          </div>
        </div>
        <v-btn icon variant="text" size="small" aria-label="إغلاق نافذة تفاصيل الخطأ"
          @click="errorDetailDialog.show = false">
          <v-icon icon="mdi-close" />
        </v-btn>
      </div>

      <pre class="error-pre-box pa-3 mb-4">{{ errorDetailDialog.message }}</pre>

      <div class="d-flex justify-end flex-wrap gap-2">
        <v-btn
          v-if="!isSyncReceiver && retryEnabled && errorDetailDialog.screen"
          variant="flat"
          size="small"
          color="error"
          prepend-icon="mdi-refresh"
          @click="(errorDetailDialog.show = false), retryScreenFailed(errorDetailDialog.screen, { group: errorDetailDialog.group })"
        >
          {{ $t("retryFailedAction") }}
        </v-btn>
        <v-btn variant="tonal" size="small" color="primary" prepend-icon="mdi-content-copy" @click="copyErrorDetail">
          نسخ الخطأ
        </v-btn>
        <v-btn
          v-if="($perm('view', 'synchronization-logs') || $perm('view', 'sync-logs')) && errorDetailDialog.screen"
          variant="tonal" size="small"
          color="secondary" prepend-icon="mdi-history"
          @click="(errorDetailDialog.show = false), openScreenSyncLog(errorDetailDialog.screen)">
          {{ $t("viewSyncLog") }}
        </v-btn>
        <v-btn variant="text" size="small" @click="errorDetailDialog.show = false">
          {{ $t("close") || "إغلاق" }}
        </v-btn>
      </div>
    </v-card>
  </v-dialog>

  <!-- Sequence Error Dialog -->
  <v-dialog v-model="errorDialog.show" max-width="480" persistent>
    <div class="premium-pulse-dialog pa-8 text-center">
      <div class="dialog-header-icon error mb-5">
        <v-icon color="white" size="28" icon="mdi-alert-circle-outline"></v-icon>
      </div>
      <h2 class="text-h5 font-weight-black mb-2">
        {{ $t("errorDialog.title") }}
      </h2>
      <p class="text-body-2 opacity-50 mb-4">
        {{ $t("errorDialog.subtitle") }}
      </p>

      <div class="error-detail-box pa-4 mb-6">
        <div class="d-flex align-center gap-2 mb-2">
          <v-icon icon="mdi-monitor" size="16" color="error"></v-icon>
          <span class="text-body-2 font-weight-bold">{{ errorDialog.screenName }}</span>
        </div>
        <div class="text-body-2 opacity-60">
          {{ errorDialog.errorMessage }}
        </div>
        <div class="text-caption opacity-40 mt-2">
          {{
            $t("errorDialog.progress", {
              current: errorDialog.currentIndex,
              total: errorDialog.totalCount,
            })
          }}
        </div>
      </div>

      <div class="d-flex gap-3">
        <v-btn variant="flat" color="error" class="flex-grow-1 action-btn-premium" @click="resolveErrorDialog(false)">
          <v-icon icon="mdi-stop-circle-outline" start></v-icon>
          {{ $t("errorDialog.stop") }}
        </v-btn>
        <v-btn variant="flat" color="primary" class="flex-grow-1 action-btn-premium" @click="resolveErrorDialog(true)">
          <v-icon icon="mdi-play-circle-outline" start></v-icon>
          {{ $t("errorDialog.continue") }}
        </v-btn>
      </div>
    </div>
  </v-dialog>
  <!-- Settings JSON Edit Dialog -->
  <v-dialog v-model="dialog_setting_edit" max-width="900">
    <v-card class="premium-pulse-dialog">
      <div class="pa-4 d-flex align-center justify-space-between border-b-glass">
        <span class="text-subtitle-1 font-weight-bold">
          {{ $t("setting_edit") }}
        </span>
        <v-btn icon variant="text" size="small" color="grey-darken-1" aria-label="إغلاق"
          @click="dialog_setting_edit = false">
          <v-icon icon="mdi-close" size="18" />
        </v-btn>
      </div>

      <v-card-text class="pa-4">
        <json-field v-model="single_group.settings" :label="$t('setting_data')" :indentation="3" auto-grow
          variant="outlined" rows="10" :rules="[jsonRule]" hide-details="auto" class="font-monospace">
        </json-field>
      </v-card-text>
      <v-card-actions class="pa-4">
        <v-spacer></v-spacer>
        <v-btn color="grey-darken-1" variant="text" @click="dialog_setting_edit = false">{{ $t("cancel") }}</v-btn>
        <v-btn color="success" variant="text" :disabled="!isValidJson" @click="saveSettingEdit"
          :loading="loading_save">{{
            $t("save") }}
        </v-btn>
      </v-card-actions>
    </v-card>
  </v-dialog>

  <!-- تاكيد الحذف الشاشة -->
  <!-- <confirm-deletion
    v-model="dialog_delete_group"
    :url="url_groups"
    :delete-item="group_data?.fk_group"
    :delRefresh="true"
    :getData="getGroup"
  /> -->
</template>

<script>
import draggable from "vuedraggable";
import SyncJobsAndSettingsPanel from "./SyncJobsAndSettingsPanel.vue";

export default {
  components: {
    draggable,
    SyncJobsAndSettingsPanel,
  },
  data() {
    return {
      loading: {},
      loading_save: false,
      isSyncReceiver: false,
      resyncEnabled: true,
      retryEnabled: true,
      reorderEnabled: false,
      backgroundEnabled: false,
      jobsBackendSupported: null,
      threadBgTasks: {},
      threadBgMonitors: {},
      syncLogsReadable: true,
      backgroundJobsSummary: {
        activeCount: 0,
        pausedCount: 0,
        failedCount: 0,
        totalVisible: 0,
      },
      activeScreenProgress: {},
      activeGroupProgress: {},
      bgScreenIssues: {},
      stoppingScreens: {},
      screenAbortControllers: {},
      directGroupNotice: null,
      directScreenProgress: {},
      directProgressTimer: null,
      activeDirectSyncCount: 0,
      lastLiveScreenIds: new Set(),
      liveProgressSupported: true,
      livePollDelayMs: 1800,
      liveUnchangedTicks: 0,
      liveErrorTicks: 0,
      lastLiveSignature: "",
      visibilityHandler: null,
      beforeUnloadHandler: null,
      syncConfig: {},
      configPromise: null,
      groupProgress: {},
      groupStopRequested: {},
      group_data: {},
      errorDialog: {},
      errorDetailDialog: {
        show: false,
        screenName: "",
        groupName: "",
        message: "",
        screen: null,
        group: null,
      },
      single_group: {},
      dialog_setting_edit: false,

      items: [],
      screens_list: [],
      sync_groups: [],

      url: "sync/screens/",
      url_groups: "sync/groups/",
      searchInput: "",
      appliedSearch: "",
      statusFilter: "all",
      lastRefreshedAt: null,
      refreshClockTick: 0,
      refreshClockTimer: null,
      keydownHandler: null,

      dialog_delete_group: false,

      activityDrawer: false,
      globalSearch: "",
      isSyncingNew: false,
      assignDialog: {
        show: false,
        mode: "screen",
        screen: null,
        group: null,
        selectedGroups: [],
        selectedScreens: [],
      },
      showAddGroup: false,
      openPanels: [],
      expandedGroups: new Set(),
      confirmDialog: {
        show: false,
        title: "",
        message: "",
        targetServer: "",
        environmentLabel: "",
        onConfirm: () => { },
      },
      statusScreen: {
        1: { color: "grey-darken-1", icon: "mdi-sync-off" },
        2: { color: "success", icon: "mdi-sync" },
        3: { color: "warning", icon: "mdi-sync-alert" },
        4: { color: "warning", icon: "mdi-cloud-alert-outline" },
        5: { color: "warning", icon: "mdi-progress-clock" },
        99: { color: "error", icon: "mdi-alert-circle-outline" },
      },
      newGroupName: "",
    };
  },
  created() {
    this.visibilityHandler = () => {
      if (typeof document !== "undefined" && document.hidden) {
        this.pauseDirectProgressPolling();
        return;
      }
      if (
        !this.backgroundEnabled &&
        this.liveProgressSupported &&
        (this.activeDirectSyncCount > 0 ||
          Object.keys(this.directScreenProgress || {}).length > 0)
      ) {
        this.resetLiveBackoff();
        this.checkLiveProgressAndMonitor();
      }
    };
    if (typeof document !== "undefined") {
      document.addEventListener("visibilitychange", this.visibilityHandler);
    }
    this.beforeUnloadHandler = (event) => {
      if (!this.hasAnyLiveDirectSync) return;
      event.preventDefault();
      event.returnValue = "";
    };
    if (typeof window !== "undefined") {
      window.addEventListener("beforeunload", this.beforeUnloadHandler);
    }
    this.keydownHandler = (e) => {
      if (e.ctrlKey || e.metaKey || e.altKey) return;
      const tag = (e.target?.tagName || "").toLowerCase();
      const isEditable =
        tag === "input" || tag === "textarea" || tag === "select" || e.target?.isContentEditable;
      if (e.key === "/" && !isEditable) {
        e.preventDefault();
        const field = this.$refs.searchField;
        const inputEl = field?.$el?.querySelector("input");
        if (inputEl) inputEl.focus();
        else if (typeof field?.focus === "function") field.focus();
      }
    };
    if (typeof window !== "undefined") {
      window.addEventListener("keydown", this.keydownHandler);
      this.refreshClockTimer = setInterval(() => {
        if (typeof document !== "undefined" && document.hidden) return;
        this.refreshClockTick += 1;
      }, 30000);
    }
    this.configPromise = this.loadSyncConfig();
    this.getGroup();
  },
  beforeRouteLeave(_to, _from, next) {
    if (!this.hasAnyLiveDirectSync) {
      next();
      return;
    }
    const ok = window.confirm(
      "توجد عملية مزامنة جارية حالياً. مغادرة الصفحة ستوقف تسلسل ومتابعة المزامنة. هل تريد المغادرة؟"
    );
    next(ok);
  },
  beforeUnmount() {
    this.stopDirectProgressPolling();
    if (typeof document !== "undefined" && this.visibilityHandler) {
      document.removeEventListener("visibilitychange", this.visibilityHandler);
      this.visibilityHandler = null;
    }
    if (typeof window !== "undefined" && this.beforeUnloadHandler) {
      window.removeEventListener("beforeunload", this.beforeUnloadHandler);
      this.beforeUnloadHandler = null;
    }
    if (typeof window !== "undefined" && this.keydownHandler) {
      window.removeEventListener("keydown", this.keydownHandler);
      this.keydownHandler = null;
    }
    if (this.refreshClockTimer) {
      clearInterval(this.refreshClockTimer);
      this.refreshClockTimer = null;
    }
    for (const ctrl of Object.values(this.screenAbortControllers || {})) {
      try {
        ctrl?.abort();
      } catch (_e) {
        // ignore abort errors during unmount
      }
    }
    this.screenAbortControllers = {};
    for (const mon of Object.values(this.threadBgMonitors || {})) {
      try {
        mon?.cancel?.(true);
      } catch (_e) {
        // ignore cleanup errors during unmount
      }
    }
    this.threadBgMonitors = {};
    this.threadBgTasks = {};
  },
  computed: {
    isValidJson() {
      try {
        JSON.parse(this.single_group?.settings);
        return true;
      } catch (e) {
        return false;
      }
    },
    lastRefreshedLabel() {
      void this.refreshClockTick;
      if (!this.lastRefreshedAt) return "";
      const diffSec = Math.max(0, Math.floor((Date.now() - this.lastRefreshedAt) / 1000));
      if (diffSec < 45) return "الآن";
      const diffMin = Math.floor(diffSec / 60);
      if (diffMin < 60) return diffMin === 1 ? "قبل دقيقة" : `قبل ${diffMin} دقائق`;
      const diffHr = Math.floor(diffMin / 60);
      return diffHr === 1 ? "قبل ساعة" : `قبل ${diffHr} ساعات`;
    },
    screenNameMap() {
      const map = {};
      for (const s of this.screens_list || []) {
        if (s?.id && s?.screen) map[s.id] = s.screen;
      }
      for (const g of this.sync_groups || []) {
        for (const s of g?.screens || []) {
          if (s?.id && s?.screen) map[s.id] = s.screen;
        }
      }
      return map;
    },
    screenRuntimeMap() {
      const map = {};
      const activeSet = new Set(["QUEUED", "RUNNING", "PAUSING", "CANCELLING"]);

      for (const [sid, bg] of Object.entries(this.activeScreenProgress || {})) {
        if (!bg) continue;
        const syncing = activeSet.has(bg.status);
        map[sid] = {
          isSyncing: syncing,
          direction: String(bg.direction || "push").toLowerCase(),
          progress: bg,
        };
      }

      for (const [sid, direct] of Object.entries(this.directScreenProgress || {})) {
        if (!direct || map[sid]?.progress) continue;
        map[sid] = {
          isSyncing: true,
          direction: String(direct.direction || "push").toLowerCase(),
          progress: direct,
        };
      }

      for (const [sid, task] of Object.entries(this.threadBgTasks || {})) {
        if (!task || map[sid]?.progress) continue;
        map[sid] = {
          isSyncing: true,
          direction: task.direction || "push",
          progress: {
            percent: 0,
            processed: 0,
            total: 0,
            status: "RUNNING",
            isThreadBg: true,
            shortLabel: "في الخلفية...",
            message: task.message || "جاري التنفيذ في الخلفية...",
          },
        };
      }

      for (const g of this.sync_groups || []) {
        for (const s of g?.screens || []) {
          if (!s?.id) continue;
          const pushLoading = Boolean(s?.push?.loading);
          const pullLoading = Boolean(s?.pull?.loading);
          if (!pushLoading && !pullLoading) continue;
          const existing = map[s.id];
          map[s.id] = {
            isSyncing: true,
            direction: existing?.direction || (pullLoading ? "pull" : "push"),
            progress: existing?.progress || {
              percent: 0,
              processed: 0,
              total: 0,
              status: "RUNNING",
            },
          };
        }
      }

      return map;
    },
    activeDirectGroupsList() {
      const list = [];
      for (const [gid, gp] of Object.entries(this.groupProgress || {})) {
        if (!gp || !(gp.total > 0)) continue;
        const grpObj = (this.sync_groups || []).find((g) => String(g.id) === String(gid));
        const curProg = gp.screenId ? this.screenRuntimeMap?.[gp.screenId]?.progress : null;
        list.push({
          groupId: gid,
          groupName: grpObj?.name_ar || `#${gid}`,
          completed: gp.completed || 0,
          total: gp.total || 0,
          percent: gp.percent || 0,
          screenName: gp.screenName || "",
          currentScreenPercent: curProg ? curProg.percent : null,
        });
      }
      return list;
    },
    activeDirectScreensList() {
      const seen = new Set();
      const list = [];
      for (const [sid, info] of Object.entries(this.directScreenProgress || {})) {
        if (!info || seen.has(String(sid))) continue;
        if (this.activeScreenProgress?.[sid] || this.activeScreenProgress?.[Number(sid)]) continue;
        seen.add(String(sid));
        list.push({
          screen_id: info.screen_id || Number(sid),
          screen_name: info.screen_name || "",
          processed: Number(info.processed || 0),
          total: Number(info.total || 0),
          percent: Math.round(Number(info.percent || 0)),
          direction: info.direction || "push",
        });
      }
      for (const [sid, task] of Object.entries(this.threadBgTasks || {})) {
        if (!task || seen.has(String(sid))) continue;
        if (this.activeScreenProgress?.[sid] || this.activeScreenProgress?.[Number(sid)]) continue;
        seen.add(String(sid));
        list.push({
          screen_id: task.screen_id || Number(sid),
          screen_name: task.screen_name || "",
          processed: 0,
          total: 0,
          percent: 0,
          direction: task.direction || "push",
          isThreadBg: true,
          message: task.message || "جاري التنفيذ في الخلفية...",
        });
      }
      for (const g of this.sync_groups || []) {
        for (const s of g?.screens || []) {
          if (this.activeScreenProgress?.[s.id] || this.activeScreenProgress?.[String(s.id)]) continue;
          if ((s?.push?.loading || s?.pull?.loading) && !seen.has(String(s.id))) {
            seen.add(String(s.id));
            list.push({
              screen_id: s.id,
              screen_name: s.screen || "",
              processed: 0,
              total: 0,
              percent: 0,
              direction: s?.pull?.loading ? "pull" : "push",
            });
          }
        }
      }
      return list;
    },
    hasAnyLiveDirectSync() {
      return this.activeDirectGroupsList.length > 0 || this.activeDirectScreensList.length > 0;
    },
    screenBlockingMap() {
      if (this.isSyncReceiver) return {};
      const map = {};
      for (const group of this.sync_groups || []) {
        const screens = group?.screens || [];
        for (const s of screens) {
          if (!s?.id) continue;
          const blocking = this.resolveBlockingDependencies(s, screens);
          if (blocking.length > 0) {
            map[`${group.id}:${s.id}`] = {
              count: blocking.length,
              names: blocking.map((p) => p.screen).join("، "),
            };
          }
        }
      }
      return map;
    },
    filteredGroups() {
      let groups = this.sync_groups || [];
      const q = (this.appliedSearch || "").trim().toLowerCase();

      if (q) {
        groups = groups.filter(
          (g) =>
            this.groupNameMatches(g, q) ||
            this.groupHasMatchingScreen(g, q)
        );
      }
      if (this.statusFilter && this.statusFilter !== "all") {
        groups = groups.filter((g) =>
          (g?.screens || []).some((s) => this.isScreenVisibleInSearch(g, s))
        );
      }
      return groups;
    },
    activeStatusFilterLabel() {
      const labels = {
        all: this.$t("totalScreens"),
        synced: this.$t("syncedScreens"),
        update: this.$t("needUpdateScreens"),
        unsynced: this.$t("notSyncedScreens"),
        failed: "فاشلة",
      };
      return labels[this.statusFilter] || this.statusFilter;
    },
    syncMatrixStats() {
      const counts = {
        synced: 0,
        update: 0,
        unsynced: 0,
        failed: 0,
        total: 0,
      };
      if (!Array.isArray(this.sync_groups) || this.sync_groups.length === 0) {
        return counts;
      }
      const seen = new Set();
      for (const group of this.sync_groups) {
        for (const s of group?.screens || []) {
          if (!s || s.id == null || seen.has(s.id)) continue;
          seen.add(s.id);
          const status = s.status;
          if (status === 99 || Boolean(s.sync_error)) {
            counts.failed += 1;
          }
          if (status === 2) {
            counts.synced += 1;
          } else if (status === 3 || status === 4) {
            counts.update += 1;
          } else {
            counts.unsynced += 1;
          }
        }
      }
      counts.total = counts.synced + counts.update + counts.unsynced;
      return counts;
    },
    metricCards() {
      const stats = this.syncMatrixStats;
      const pct = (n) => (stats.total > 0 ? `${Math.round((n / stats.total) * 100)}% من الإجمالي` : "—");
      return [
        {
          key: "syncedScreens",
          filterKey: "synced",
          label: this.$t("syncedScreens"),
          value: stats.synced,
          subtext: pct(stats.synced),
          icon: "mdi-sync",
          color: "teal",
          colorClass: "teal",
        },
        {
          key: "needUpdateScreens",
          filterKey: "update",
          label: this.$t("needUpdateScreens"),
          value: stats.update,
          subtext: pct(stats.update),
          icon: "mdi-timer-sand",
          color: "amber",
          colorClass: "amber",
        },
        {
          key: "notSyncedScreens",
          filterKey: "unsynced",
          label: this.$t("notSyncedScreens"),
          value: stats.unsynced,
          subtext: pct(stats.unsynced),
          icon: "mdi-alert-octagon-outline",
          color: "slate",
          colorClass: "slate",
        },
        {
          key: "totalScreens",
          filterKey: "all",
          label: this.$t("totalScreens"),
          value: stats.total,
          subtext: `${this.sync_groups?.length || 0} مجموعات`,
          icon: "mdi-monitor-dashboard",
          color: "indigo",
          colorClass: "indigo",
        },
      ];
    },
    overallSyncPercent() {
      const stats = this.syncMatrixStats;
      if (!stats.total) return 0;
      return Math.round((stats.synced / stats.total) * 100);
    },
    statusFilterTabs() {
      const s = this.syncMatrixStats;
      const tabs = [
        { key: "all", label: "الكل", count: s.total },
        { key: "synced", label: "متزامنة", count: s.synced },
        { key: "update", label: "تحتاج تحديث", count: s.update },
        { key: "unsynced", label: "غير متزامنة", count: s.unsynced },
      ];
      if (s.failed > 0) {
        tabs.push({ key: "failed", label: "فاشلة", count: s.failed });
      }
      return tabs;
    },
    allGroupsCompact() {
      const groups = this.sync_groups || [];
      if (!groups.length) return true;
      return groups.every((g) => !this.expandedGroups.has(g?.id));
    },
    groupHealthMap() {
      const map = {};
      for (const group of this.sync_groups || []) {
        const screens = group?.screens || [];
        const total = screens.length;
        const synced = screens.filter((s) => Number(s?.status) === 2).length;
        const failed = screens.filter(
          (s) => Number(s?.status) === 99 || Boolean(s?.sync_error)
        ).length;
        const pendingPush = screens.filter((s) => Number(s?.status) !== 2).length;
        let latestSyncedAt = null;
        let latestSyncedMs = 0;
        for (const s of screens) {
          if (!s?.last_synced_at) continue;
          const ms = new Date(s.last_synced_at).getTime();
          if (Number.isFinite(ms) && ms > latestSyncedMs) {
            latestSyncedMs = ms;
            latestSyncedAt = s.last_synced_at;
          }
        }
        map[group?.id] = {
          total,
          synced,
          failed,
          pendingPush,
          latestSyncedAt,
          percent: total > 0 ? Math.round((synced / total) * 100) : 0,
        };
      }
      return map;
    },
  },
  watch: {
    searchInput(newVal) {
      this.appliedSearch = newVal || "";
    },
  },
  methods: {
    groupNameMatches(group, q) {
      if (!q) return true;
      return (
        (group?.name_ar || "").toLowerCase().includes(q) ||
        (group?.name_en || "").toLowerCase().includes(q)
      );
    },
    groupHasMatchingScreen(group, q) {
      if (!q) return true;
      return (group?.screens || []).some((s) =>
        (s?.screen || "").toLowerCase().includes(q)
      );
    },
    isGroupNameOnlyMatch(group) {
      const q = (this.appliedSearch || "").trim().toLowerCase();
      if (!q) return false;
      return this.groupNameMatches(group, q) && !this.groupHasMatchingScreen(group, q);
    },
    getScreenStatusLabel(element) {
      if (!element) return "غير متزامنة";
      if (Number(element.status) === 5) return "غير مكتملة (استئناف)";
      const raw = String(element.status_name || "").trim();
      if (raw) return raw;
      const fallbacks = {
        1: "لم تتم المزامنة الأولية",
        2: "تمت المزامنة",
        3: "تحتاج تحديث",
        4: "مزامنة جزئية",
        5: "غير مكتملة (استئناف)",
        99: "فشلت المزامنة",
      };
      return fallbacks[Number(element.status)] || "غير متزامنة";
    },
    toggleAllCompact() {
      if (this.allGroupsCompact) {
        this.expandedGroups = new Set(
          (this.sync_groups || []).map((g) => g?.id).filter(Boolean)
        );
      } else {
        this.expandedGroups = new Set();
      }
    },
    toggleStatusFilter(filterKey) {
      if (!filterKey || filterKey === "all") {
        this.statusFilter = "all";
        return;
      }
      this.statusFilter = this.statusFilter === filterKey ? "all" : filterKey;
    },
    screenMatchesStatusFilter(element) {
      if (!this.statusFilter || this.statusFilter === "all") return true;
      const status = Number(element?.status);
      if (this.statusFilter === "synced") return status === 2;
      if (this.statusFilter === "update") return status === 3 || status === 4;
      if (this.statusFilter === "failed") return status === 99 || Boolean(element?.sync_error);
      if (this.statusFilter === "unsynced") return status !== 2 && status !== 3 && status !== 4;
      return true;
    },
    async refreshAllGroups() {
      await this.getGroup();
      this.$snack("success", { message: "تم تحديث حالات الشاشات والمجموعات" });
    },
    isScreenVisibleInSearch(group, element) {
      if (!this.screenMatchesStatusFilter(element)) return false;
      const q = (this.appliedSearch || "").trim().toLowerCase();
      if (!q) return true;
      if ((element?.screen || "").toLowerCase().includes(q)) return true;
      return this.isGroupNameOnlyMatch(group);
    },
    formatLastSynced(ts) {
      if (!ts) return "";
      const parsed = this.$moment ? this.$moment(ts) : null;
      if (parsed && parsed.isValid()) {
        return parsed.locale("en").format("YYYY-MM-DD HH:mm");
      }
      return String(ts);
    },
    formatFullDateTime(ts) {
      if (!ts) return "";
      const parsed = this.$moment ? this.$moment(ts) : null;
      if (parsed && parsed.isValid()) {
        return parsed.locale("en").format("YYYY-MM-DD HH:mm:ss");
      }
      return String(ts);
    },
    jsonRule(value) {
      if (!value) return this.$t("input_required");
      try {
        JSON.parse(value);
        return true;
      } catch (e) {
        return this.$t("this_json_is_not_true");
      }
    },
    isScreenRetryable(screen) {
      if (!screen) return false;
      const st = Number(screen.status);
      return st === 99 || st === 4 || Boolean(screen.sync_error);
    },
    hasScreenMenuActions(screen) {
      if (this.isSyncReceiver) return false;
      const canViewLogs =
        typeof this.$perm === "function" &&
        (this.$perm("view", "synchronization-logs") || this.$perm("view", "sync-logs"));
      return Boolean(
        this.resyncEnabled ||
        (this.retryEnabled && this.isScreenRetryable(screen)) ||
        screen?.sync_error ||
        canViewLogs
      );
    },
    async getGroup() {
      try {
        this.loading.groups = true;
        const [response] = await Promise.all([
          this.$axios("sync/groups/all/"),
          this.configPromise ? this.configPromise.catch(() => null) : Promise.resolve(null),
        ]);
        const rawGroups = Array.isArray(response.data?.data) ? response.data.data : [];
        this.sync_groups = rawGroups.toSorted((a, b) => a.id - b.id);
        await this.getData();
        this.lastRefreshedAt = Date.now();
        // Only poll direct live-progress on sender systems when background mode is not active
        if (!this.isSyncReceiver && !this.backgroundEnabled && this.liveProgressSupported) {
          this.checkLiveProgressAndMonitor();
        }
      } catch (error) {
        console.log(error);
      } finally {
        this.loading.groups = false;
      }
    },

    async onDragChange(evt, group) {
      if (this.isSyncReceiver || !this.reorderEnabled) return;
      const elm = evt?.moved;
      if (!elm?.element?.id) return;
      const { oldIndex, newIndex, element } = elm;
      const screens = group?.screens;
      const prevOrders = Array.isArray(screens) ? screens.map((s) => s.order) : [];
      try {
        const res = await this.$axios.put(
          `sync/screens/${element.id}/assign-order/`,
          {
            order: newIndex + 1,
            group: group?.id,
          }
        );
        if (res?.data?.success === false) {
          throw new Error(res?.data?.message || "تعذّر حفظ الترتيب");
        }
        if (Array.isArray(screens)) {
          screens.forEach((screen, index) => {
            screen.order = index + 1;
          });
        }
      } catch (error) {
        if (
          Array.isArray(screens) &&
          typeof oldIndex === "number" &&
          typeof newIndex === "number" &&
          newIndex !== oldIndex
        ) {
          const [movedItem] = screens.splice(newIndex, 1);
          if (movedItem) {
            screens.splice(oldIndex, 0, movedItem);
          }
          screens.forEach((screen, index) => {
            if (prevOrders[index] !== undefined) {
              screen.order = prevOrders[index];
            }
          });
        }
        const isHandledHttpError =
          !error?.config?.skipInterceptor &&
          (error?.isAxiosError ||
            error?.response ||
            error?.request ||
            error?.code === "ERR_CANCELED");
        if (!isHandledHttpError) {
          this.$snack("errorData", {
            message:
              error?.message || "تعذّر حفظ الترتيب، تم إرجاع الترتيب السابق",
          });
        }
      }
    },

    async getData(fk_group, { silent = false } = {}) {
      try {
        if (!silent && !this.loading?.groups && fk_group != null) {
          this.loading[`screens_${fk_group}`] = true;
        }
        const response = await this.$axios(this.url + "all/", { skipInterceptor: silent });
        this.items = response.data?.data;
        await this.filter_items(this.items, { preserveState: silent });

        this.screens_list = response.data?.data
          ?.filter((sc) => sc?.screen)
          ?.map((s) => ({ ...s, name: s?.screen }));
      } catch (error) {
        console.log(error);
      } finally {
        if (fk_group != null) {
          this.loading[`screens_${fk_group}`] = false;
        }
      }
    },
    // formate and joins the screens to its own group
    async filter_items(items, { preserveState = false } = {}) {
      if (!Array.isArray(items)) return;
      let result = this.sync_groups?.reduce((acc, obj) => {
        acc[obj?.name_ar] = [];
        return acc;
      }, {});

      items.forEach((screen) => {
        screen.current_groups.forEach((group) => {
          const data = {
            id: screen.id,
            fk_screen: screen.fk_screen,
            fk_parent: screen.fk_parent ?? null,
            status: screen.status,
            last_synced_at: screen.last_synced_at,
            last_sync_source_system: screen.last_sync_source_system ?? null,
            last_sync_records_count: screen.last_sync_records_count ?? null,

            main_model: screen.main_model,
            remote_prefix_url: screen.remote_prefix_url,
            screen: screen.screen,
            status_name: screen.status_name,
            screen_icon: screen.screen_icon,

            group_id: group.id,
            groups: [group.fk_sync_group],
            fk_sync_group: group.fk_sync_group,
            group_name: group.group_name,
            order: group.order,
            settings: group.settings,
            screen_settings: screen.settings || null,
            screens: [],

            settings_edit_loading: false,
          };

          if (!Array?.isArray(result[group.group_name])) {
            result[group.group_name] = [];
          }

          result[group.group_name].push(data);
        });
      });
      for (const key in result) {
        if (
          Object.prototype.hasOwnProperty.call(result, key) &&
          Array.isArray(result[key])
        ) {
          const grpObj = this.sync_groups.find((g) => g?.name_ar == key);
          if (!grpObj) continue;
          const sortedNext = result[key].sort((a, b) => a.order - b.order);
          if (
            preserveState &&
            Array.isArray(grpObj.screens) &&
            grpObj.screens.length === sortedNext.length &&
            grpObj.screens.every((s, i) => s.id === sortedNext[i].id)
          ) {
            // Update in-place so icons & KPI cards refresh live with ZERO flicker and without resetting button loaders
            for (let i = 0; i < sortedNext.length; i++) {
              const cur = grpObj.screens[i];
              const nxt = sortedNext[i];
              const issue = this.bgScreenIssues?.[cur.id];
              cur.status =
                nxt.status !== 2 && issue?.status === "FAILED"
                  ? 99
                  : nxt.status;
              cur.status_name =
                nxt.status !== 2 && issue?.status === "FAILED"
                  ? "فشلت المزامنة"
                  : nxt.status_name;
              cur.last_synced_at = nxt.last_synced_at;
              cur.last_sync_source_system = nxt.last_sync_source_system ?? null;
              cur.last_sync_records_count = nxt.last_sync_records_count ?? null;
              cur.settings = nxt.settings;
              cur.screen_settings = nxt.screen_settings || null;
              cur.order = nxt.order;
              cur.screen = nxt.screen;
              if (nxt.status === 2) {
                cur.sync_error = null;
              } else if (issue?.error) {
                cur.sync_error = issue.error;
              }
            }
          } else {
            grpObj.screens = sortedNext;
          }
        }
      }
    },

    handleBackgroundScreenIssues(issuesMap) {
      this.bgScreenIssues = issuesMap || {};
      for (const group of this.sync_groups || []) {
        for (const screen of group?.screens || []) {
          const iss = this.bgScreenIssues?.[screen.id];
          if (!iss) continue;
          if (screen.status !== 2) {
            screen.sync_error = iss.error || screen.sync_error;
            if (iss.status === "FAILED") {
              screen.status = 99;
              screen.status_name = "فشلت المزامنة";
            }
          }
        }
      }
    },
    refreshSystemNotificationsBell() {
      try {
        const notifStore = this.$pinia?._s?.get("notification");
        if (notifStore && typeof notifStore.fetchSystemNotifications === "function") {
          notifStore.fetchSystemNotifications(1, false, true);
        }
      } catch (_e) {
        // notification store is optional across frontends
      }
    },
    onSyncActivityFinished() {
      this.getData(null, { silent: true });
      this.refreshSystemNotificationsBell();
    },
    async onSyncScreensCompleted(screenIds) {
      await this.refreshScreensDelta(screenIds);
      this.refreshSystemNotificationsBell();
    },
    applyScreenPatch(screenData) {
      if (!screenData?.id || screenData.status == null) return;
      if (Number(screenData.status) === 2 && this.bgScreenIssues?.[screenData.id]) {
        const nextIssues = { ...this.bgScreenIssues };
        delete nextIssues[screenData.id];
        this.bgScreenIssues = nextIssues;
      }
      const issue = this.bgScreenIssues?.[screenData.id];
      const nextStatus =
        screenData.status !== 2 && issue?.status === "FAILED" ? 99 : screenData.status;
      const nextStatusName =
        screenData.status !== 2 && issue?.status === "FAILED"
          ? "فشلت المزامنة"
          : screenData.status_name;

      for (const group of this.sync_groups || []) {
        for (const cur of group?.screens || []) {
          if (String(cur.id) !== String(screenData.id)) continue;
          cur.status = nextStatus;
          cur.status_name = nextStatusName;
          cur.last_synced_at = screenData.last_synced_at;
          if ("last_sync_source_system" in screenData) {
            cur.last_sync_source_system = screenData.last_sync_source_system;
          }
          if ("last_sync_records_count" in screenData) {
            cur.last_sync_records_count = screenData.last_sync_records_count;
          }
          cur.screen = screenData.screen ?? cur.screen;
          if (screenData.status === 2) {
            cur.sync_error = null;
          } else if (issue?.error) {
            cur.sync_error = issue.error;
          }
        }
      }

      const listIdx = (this.screens_list || []).findIndex(
        (s) => String(s.id) === String(screenData.id)
      );
      if (listIdx >= 0) {
        this.screens_list[listIdx] = {
          ...this.screens_list[listIdx],
          status: nextStatus,
          status_name: nextStatusName,
          last_synced_at: screenData.last_synced_at,
          screen: screenData.screen ?? this.screens_list[listIdx].screen,
        };
      }
    },
    async refreshScreensDelta(screenIds = []) {
      const ids = Array.from(new Set((screenIds || []).filter(Boolean)));
      if (ids.length === 0) return;
      if (ids.length > 4) {
        await this.getData(null, { silent: true });
        return;
      }
      const results = await Promise.allSettled(
        ids.map((id) => this.$axios(`${this.url}${id}/`, { skipInterceptor: true }))
      );
      let anyFailed = false;
      for (const r of results) {
        if (r.status === "fulfilled") {
          const payload = r.value?.data?.data ?? r.value?.data;
          if (payload?.id && payload?.status != null) {
            this.applyScreenPatch(payload);
          } else {
            anyFailed = true;
          }
        } else {
          anyFailed = true;
        }
      }
      if (anyFailed) {
        await this.getData(null, { silent: true });
      }
    },
    handleSyncAuth401(error) {
      if (error?.response?.status === 401) {
        window.location.reload();
        return true;
      }
      return false;
    },
    async loadSyncConfig() {
      try {
        const res = await this.$axios("sync/jobs/config/", { skipInterceptor: true });
        const cfg = res?.data?.data || {};
        this.syncConfig = cfg;
        this.isSyncReceiver = Boolean(cfg.is_sync_receiver);
        this.resyncEnabled =
          cfg.resync_enabled !== undefined ? Boolean(cfg.resync_enabled) : true;
        this.retryEnabled =
          cfg.retry_enabled !== undefined ? Boolean(cfg.retry_enabled) : true;
        this.reorderEnabled = cfg.reorder_enabled === true;
        if (this.isSyncReceiver) {
          this.jobsBackendSupported = false;
          this.backgroundEnabled = false;
          this.liveProgressSupported = false;
          this.stopDirectProgressPolling();
        } else {
          this.jobsBackendSupported = true;
          this.backgroundEnabled = Boolean(cfg.background_enabled);
        }
      } catch (err) {
        const status = err?.response?.status;
        this.syncConfig = {};
        this.isSyncReceiver = false;
        this.resyncEnabled = true;
        this.retryEnabled = true;
        this.reorderEnabled = false;
        this.jobsBackendSupported = false;
        this.backgroundEnabled = false;
        if ([403, 404, 405].includes(status)) {
          this.liveProgressSupported = false;
        }
      }
    },
    cleanToastMessage(msg, fallback) {
      const s = msg == null ? "" : String(msg).trim();
      if (!s || s === "None" || s === "null" || s === "undefined") {
        return fallback;
      }
      return s;
    },
    isScreenSyncing(screen, direction = null) {
      if (!screen?.id) return false;
      const runtime = this.screenRuntimeMap?.[screen.id];
      if (!runtime?.isSyncing) return false;
      if (!direction) return true;
      return runtime.direction === direction;
    },
    getScreenProgress(screen) {
      if (!screen?.id) return null;
      return this.screenRuntimeMap?.[screen.id]?.progress || null;
    },
    resetLiveBackoff() {
      this.livePollDelayMs = 1800;
      this.liveUnchangedTicks = 0;
      this.liveErrorTicks = 0;
    },
    computeLiveSignature(map) {
      return Object.entries(map || {})
        .sort(([a], [b]) => String(a).localeCompare(String(b)))
        .map(([id, v]) => `${id}:${v?.processed || 0}:${v?.total || 0}:${v?.percent || 0}`)
        .join("|");
    },
    async checkLiveProgressAndMonitor() {
      if (!this.liveProgressSupported) return;
      if (typeof document !== "undefined" && document.hidden) return;
      try {
        const res = await this.$axios("sync/screens/live-progress/", { skipInterceptor: true });
        const map = res?.data?.data;
        this.liveErrorTicks = 0;
        if (map && typeof map === "object") {
          const nextIds = new Set(Object.keys(map));
          const completedIds = Array.from(this.lastLiveScreenIds).filter((id) => !nextIds.has(id));
          this.directScreenProgress = map;
          this.lastLiveScreenIds = nextIds;

          const sig = this.computeLiveSignature(map);
          if (sig === this.lastLiveSignature && nextIds.size > 0) {
            this.liveUnchangedTicks += 1;
            this.livePollDelayMs = Math.min(
              10000,
              Math.round(1800 * Math.pow(1.5, Math.min(this.liveUnchangedTicks, 4)))
            );
          } else {
            this.lastLiveSignature = sig;
            this.resetLiveBackoff();
          }

          if (completedIds.length > 0) {
            await this.refreshScreensDelta(completedIds);
          }

          if (nextIds.size > 0 || this.activeDirectSyncCount > 0) {
            this.startDirectProgressPolling();
          }
        }
      } catch (err) {
        const status = err?.response?.status;
        if ([403, 404, 405, 500].includes(status)) {
          this.liveProgressSupported = false;
          this.stopDirectProgressPolling();
          return;
        }
        this.liveErrorTicks += 1;
        this.livePollDelayMs = Math.min(
          10000,
          1800 * Math.pow(2, Math.min(this.liveErrorTicks, 3))
        );
      }
    },
    startDirectProgressPolling() {
      if (this.directProgressTimer || !this.liveProgressSupported) return;
      if (typeof document !== "undefined" && document.hidden) return;
      const tick = async () => {
        this.directProgressTimer = null;
        if (typeof document !== "undefined" && document.hidden) return;
        await this.checkLiveProgressAndMonitor();
        const stillLive =
          this.liveProgressSupported &&
          (this.activeDirectSyncCount > 0 ||
            Object.keys(this.directScreenProgress || {}).length > 0);
        if (stillLive && this.liveErrorTicks < 6) {
          this.directProgressTimer = setTimeout(tick, this.livePollDelayMs);
        } else {
          this.resetLiveBackoff();
        }
      };
      this.directProgressTimer = setTimeout(tick, Math.min(1200, this.livePollDelayMs));
    },
    pauseDirectProgressPolling() {
      if (this.directProgressTimer) {
        clearTimeout(this.directProgressTimer);
        this.directProgressTimer = null;
      }
    },
    stopDirectProgressPolling() {
      this.pauseDirectProgressPolling();
      this.directScreenProgress = {};
      this.lastLiveScreenIds = new Set();
      this.lastLiveSignature = "";
      this.resetLiveBackoff();
    },
    stopScreenById(screenId) {
      let target = null;
      for (const g of this.sync_groups || []) {
        const found = (g?.screens || []).find((s) => String(s.id) === String(screenId));
        if (found) {
          target = found;
          break;
        }
      }
      if (!target) {
        target = {
          id: screenId,
          screen: this.screenNameMap?.[screenId] || `شاشة #${screenId}`,
        };
      }
      this.stopScreenSync(target);
    },
    stopGroupSequence(groupId) {
      if (!groupId) return;
      const bgGroup = this.activeGroupProgress?.[groupId];
      if (bgGroup?.pipelineId) {
        this.$refs.syncPanel?.cancelPipelineById(bgGroup.pipelineId);
        return;
      }
      const gp = this.groupProgress?.[groupId];
      if (!gp) return;

      this.groupStopRequested = { ...this.groupStopRequested, [groupId]: true };
      const curScreenId = gp.screenId;
      if (curScreenId && this.threadBgMonitors?.[curScreenId]) {
        this.threadBgMonitors[curScreenId].cancel();
      }
      if (curScreenId && this.screenAbortControllers?.[curScreenId]) {
        try {
          this.screenAbortControllers[curScreenId].abort();
        } catch (_e) {
          // ignore
        }
        delete this.screenAbortControllers[curScreenId];
      }
    },
    getScreenSubject(screen) {
      const s =
        screen?.settings?.subject || screen?.screen_settings?.subject || "";
      return String(s || "").trim();
    },
    getScreenDependsOn(screen) {
      const ssgSettings =
        screen?.settings && typeof screen.settings === "object"
          ? screen.settings
          : null;
      const scSettings =
        screen?.screen_settings && typeof screen.screen_settings === "object"
          ? screen.screen_settings
          : null;
      let raw = null;
      if (
        ssgSettings &&
        Object.prototype.hasOwnProperty.call(ssgSettings, "depends_on")
      ) {
        raw = ssgSettings.depends_on;
      } else if (
        scSettings &&
        Object.prototype.hasOwnProperty.call(scSettings, "depends_on")
      ) {
        raw = scSettings.depends_on;
      }
      if (!raw) return [];
      const list = Array.isArray(raw)
        ? raw
        : typeof raw === "string"
          ? [raw]
          : [];
      const selfSubj = this.getScreenSubject(screen);
      const seen = new Set();
      const cleaned = [];
      for (const item of list) {
        const subj = String(item || "").trim();
        if (!subj || (selfSubj && subj === selfSubj) || seen.has(subj)) continue;
        seen.add(subj);
        cleaned.push(subj);
      }
      return cleaned;
    },
    resolveBlockingDependencies(screen, groupScreens) {
      if (!screen || !Array.isArray(groupScreens) || !groupScreens.length) {
        return [];
      }
      const directDeps = this.getScreenDependsOn(screen);
      if (!directDeps.length) return [];

      const bySubject = new Map();
      const sortedScreens = [...groupScreens].sort(
        (a, b) =>
          Number(a?.order || 0) - Number(b?.order || 0) ||
          Number(a?.id || 0) - Number(b?.id || 0)
      );
      for (const s of sortedScreens) {
        const subj = this.getScreenSubject(s);
        if (subj && !bySubject.has(subj)) {
          bySubject.set(subj, s);
        }
      }

      const selfSubj = this.getScreenSubject(screen);
      const visited = new Set(selfSubj ? [selfSubj] : []);
      const resolved = [];

      const visit = (subj) => {
        const node = bySubject.get(subj);
        if (!node) return;
        visited.add(subj);
        for (const dep of this.getScreenDependsOn(node)) {
          if (!bySubject.has(dep) || visited.has(dep)) continue;
          visit(dep);
        }
        resolved.push(node);
      };

      const orderedDirect = directDeps
        .filter((d) => bySubject.has(d) && d !== selfSubj)
        .sort(
          (a, b) =>
            Number(bySubject.get(a)?.order || 0) -
            Number(bySubject.get(b)?.order || 0)
        );
      for (const d of orderedDirect) {
        if (!visited.has(d)) visit(d);
      }

      // Match backend BLOCKING_DEPENDENCY_STATUSES: NO_SYNC (1), SYNC_CHANGE (3), INITIAL_IN_PROGRESS (5)
      const blockingStatuses = new Set([1, 3, 5]);
      return resolved.filter(
        (s) =>
          s &&
          String(s.id) !== String(screen.id) &&
          !s.fk_parent &&
          blockingStatuses.has(Number(s.status))
      );
    },
    orderScreensTopologically(screens) {
      if (!Array.isArray(screens) || screens.length <= 1) return screens || [];
      const bySubject = new Map();
      const rankOf = (s) => Number(s?.order || 0) * 1e6 + Number(s?.id || 0);
      const sorted = [...screens].sort((a, b) => rankOf(a) - rankOf(b));
      for (const s of sorted) {
        const subj = this.getScreenSubject(s);
        if (subj && !bySubject.has(subj)) bySubject.set(subj, s);
      }
      const inDegree = new Map();
      const dependents = new Map();
      for (const subj of bySubject.keys()) {
        inDegree.set(subj, 0);
        dependents.set(subj, []);
      }
      for (const [subj, s] of bySubject.entries()) {
        for (const dep of this.getScreenDependsOn(s)) {
          if (bySubject.has(dep) && dep !== subj) {
            dependents.get(dep).push(subj);
            inDegree.set(subj, (inDegree.get(subj) || 0) + 1);
          }
        }
      }
      const ready = [...bySubject.keys()].filter((k) => inDegree.get(k) === 0);
      const emitted = new Set();
      const ordered = [];
      while (ready.length) {
        ready.sort((a, b) => rankOf(bySubject.get(a)) - rankOf(bySubject.get(b)));
        const cur = ready.shift();
        if (emitted.has(cur)) continue;
        emitted.add(cur);
        ordered.push(bySubject.get(cur));
        for (const child of dependents.get(cur) || []) {
          const deg = (inDegree.get(child) || 0) - 1;
          inDegree.set(child, deg);
          if (deg === 0) ready.push(child);
        }
      }
      for (const s of sorted) {
        const subj = this.getScreenSubject(s);
        if (!subj || !emitted.has(subj)) {
          ordered.push(s);
        }
      }
      return ordered;
    },
    getBlockingPredecessors(screen, group = null) {
      if (!screen) return [];
      const targetGroup =
        group ||
        (this.sync_groups || []).find((g) => String(g.id) === String(screen.fk_sync_group));
      if (!targetGroup?.screens?.length) return [];
      return this.resolveBlockingDependencies(screen, targetGroup.screens);
    },
    canReadSyncLogs() {
      return Boolean(
        this.syncLogsReadable &&
        typeof this.$perm === "function" &&
        (this.$perm("view", "synchronization-logs") || this.$perm("view", "sync-logs"))
      );
    },
    async fetchLatestSyncLogs(limit = 10) {
      if (!this.canReadSyncLogs()) return null;
      try {
        const res = await this.$axios("sync/logs/", {
          params: { page: 1, page_size: limit, sort_by: "-id" },
          skipInterceptor: true,
        });
        const payload = res?.data?.data ?? res?.data;
        if (Array.isArray(payload?.results)) return payload.results;
        if (Array.isArray(payload)) return payload;
        return [];
      } catch (err) {
        if ([403, 404].includes(err?.response?.status)) {
          this.syncLogsReadable = false;
        }
        return null;
      }
    },
    findMatchingSyncLog(logs, task) {
      if (!Array.isArray(logs) || !logs.length || !task) return null;
      const subject = String(task.subject || "").trim();
      const baseId = task.baselineLogId != null ? Number(task.baselineLogId) : null;
      const minTs = (task.startedAtMs || Date.now()) - 15000;
      return (
        logs.find((log) => {
          if (!log) return false;
          if (subject && String(log.subject || "").trim() !== subject) return false;
          if (baseId != null) {
            return Number(log.id) > baseId;
          }
          const startedTs = log.started_at ? new Date(log.started_at).getTime() : 0;
          return startedTs >= minTs;
        }) || null
      );
    },
    formatFriendlySyncError(rawMsg) {
      const msg = String(rawMsg || "").trim();
      if (!msg) return "تعذّر إتمام المزامنة — راجع سجل المزامنة للتفاصيل";
      if (
        msg.includes("WinError 10061") ||
        msg.includes("Connection refused") ||
        msg.includes("NewConnectionError") ||
        msg.includes("Failed to establish a new connection")
      ) {
        const hostMatch = msg.match(/host=['"]?([^'",)]+)['"]?,\s*port=(\d+)/i);
        const target = hostMatch ? ` (${hostMatch[1]}:${hostMatch[2]})` : "";
        return `تعذّر الاتصال بالسيرفر المستهدف${target} — تأكد من تشغيل الخدمة المستقبلة`;
      }
      return msg.length > 220 ? `${msg.slice(0, 220)}…` : msg;
    },
    removeThreadBgTask(screenId) {
      if (this.threadBgMonitors?.[screenId]) {
        delete this.threadBgMonitors[screenId];
      }
      if (this.threadBgTasks?.[screenId]) {
        const next = { ...this.threadBgTasks };
        delete next[screenId];
        this.threadBgTasks = next;
      }
    },
    waitForThreadBackgroundPush(
      screen,
      {
        baselineLogId = null,
        baselineLastSyncedAt = null,
        baselineStatus = null,
        silentToast = false,
        alreadyRunning = false,
      } = {}
    ) {
      const sid = screen.id;
      const subject = String(screen?.settings?.subject || "").trim();
      const startedAtMs = Date.now();
      const task = {
        screen_id: sid,
        screen_name: screen?.screen || `شاشة #${sid}`,
        groupId: screen?.fk_sync_group,
        subject,
        direction: "push",
        message: alreadyRunning
          ? "المزامنة قيد التنفيذ بالفعل في الخلفية..."
          : "جاري التنفيذ في الخلفية...",
        startedAtMs,
        baselineLogId,
        baselineLastSyncedAt,
        baselineStatus,
        seenPendingLog: false,
      };
      this.threadBgTasks = { ...this.threadBgTasks, [sid]: task };

      return new Promise((resolve) => {
        let timer = null;
        let settled = false;
        let pollCount = 0;

        const finish = (outcome) => {
          if (settled) return;
          settled = true;
          if (timer) {
            clearTimeout(timer);
            timer = null;
          }
          this.removeThreadBgTask(sid);
          resolve(outcome);
        };

        this.threadBgMonitors[sid] = {
          cancel: (silent = false) => {
            finish({
              ok: false,
              stopGroup: true,
              stoppedByUser: true,
              errMsg: silent ? "" : "تم إيقاف متابعة المزامنة في الواجهة",
            });
          },
        };

        const poll = async () => {
          if (settled) return;
          if (typeof document !== "undefined" && document.hidden) {
            timer = setTimeout(poll, 3000);
            return;
          }
          pollCount += 1;
          const elapsed = Date.now() - startedAtMs;

          const [screenRes, logs] = await Promise.all([
            this.$axios(`${this.url}${sid}/`, { skipInterceptor: true }).catch(() => null),
            this.canReadSyncLogs() ? this.fetchLatestSyncLogs(10) : Promise.resolve(null),
          ]);
          if (settled) return;

          const latestScreen = screenRes?.data?.data ?? screenRes?.data ?? null;
          const matchedLog = this.findMatchingSyncLog(logs, task);

          if (matchedLog) {
            const logStatus = Number(matchedLog.status);
            if (logStatus === 1 && !matchedLog.completed_at) {
              task.seenPendingLog = true;
              this.threadBgTasks = {
                ...this.threadBgTasks,
                [sid]: {
                  ...task,
                  message: "جاري إرسال الدفعات إلى السيرفر المستهدف...",
                },
              };
            } else {
              if (latestScreen?.id) this.applyScreenPatch(latestScreen);
              this.refreshSystemNotificationsBell();
              const created = Number(matchedLog.records_created || 0);
              const updated = Number(matchedLog.records_updated || 0);
              const failed = Number(matchedLog.records_failed || 0);
              const total = Number(matchedLog.records_total || 0);
              const friendlyErr = this.formatFriendlySyncError(matchedLog.error_message);
              const isOfflineErr =
                String(matchedLog.error_message || "").includes("WinError 10061") ||
                String(matchedLog.error_message || "").includes("NewConnectionError") ||
                String(matchedLog.error_message || "").includes("Connection refused");

              if (logStatus === 4 || (failed > 0 && created + updated === 0)) {
                screen.sync_error = friendlyErr;
                if (latestScreen?.status !== 4) {
                  screen.status = 99;
                  screen.status_name = "فشلت المزامنة";
                }
                this.directGroupNotice = {
                  type: "error",
                  title: `فشلت مزامنة (${screen.screen})`,
                  detail: friendlyErr,
                };
                if (!silentToast) {
                  this.$snack("errorData", { message: `${screen.screen}: ${friendlyErr}` });
                }
                finish({ ok: false, stopGroup: isOfflineErr, errMsg: friendlyErr });
                return;
              }

              if (logStatus === 3 || failed > 0) {
                const partialMsg = `مزامنة جزئية: نجح ${created + updated} وفشل ${failed}${matchedLog.error_message ? ` — ${friendlyErr}` : ""
                  }`;
                screen.sync_error = friendlyErr;
                this.directGroupNotice = {
                  type: "warning",
                  title: `${screen.screen}: ${partialMsg}`,
                  detail: "",
                };
                if (!silentToast) {
                  this.$snack("warning", { message: `${screen.screen}: ${partialMsg}` });
                }
                finish({ ok: false, stopGroup: false, errMsg: partialMsg });
                return;
              }

              if (
                total === 0 &&
                latestScreen &&
                Number(latestScreen.status) !== 2 &&
                latestScreen.last_synced_at === baselineLastSyncedAt
              ) {
                const noQueueMsg =
                  "لا توجد عناصر معلّقة في طابور المزامنة؛ استخدم (إعادة مزامنة كاملة) لدفع كافة السجلات";
                screen.sync_error = noQueueMsg;
                this.directGroupNotice = {
                  type: "warning",
                  title: `${screen.screen}: لم تُدفع سجلات جديدة`,
                  detail: noQueueMsg,
                };
                if (!silentToast) {
                  this.$snack("warning", { message: `${screen.screen}: ${noQueueMsg}` });
                }
                finish({ ok: false, stopGroup: false, errMsg: noQueueMsg });
                return;
              }

              screen.sync_error = null;
              const okMsg =
                created + updated > 0
                  ? `${screen.screen}: تمت المزامنة بنجاح (جديد: ${created}، محدّث: ${updated})`
                  : `${screen.screen}: تمت المزامنة بنجاح`;
              if (!silentToast) {
                this.$snack("success", { message: okMsg });
              }
              finish({ ok: true, stopGroup: false });
              return;
            }
          } else if (
            latestScreen?.id &&
            (latestScreen.last_synced_at !== baselineLastSyncedAt ||
              (latestScreen.status !== baselineStatus &&
                [2, 4].includes(Number(latestScreen.status))))
          ) {
            this.applyScreenPatch(latestScreen);
            this.refreshSystemNotificationsBell();
            if (!silentToast) {
              this.$snack("success", {
                message: `${screen.screen}: ${latestScreen.status_name || "تمت المزامنة بنجاح"}`,
              });
            }
            finish({ ok: true, stopGroup: false });
            return;
          }

          const maxWaitMs = this.canReadSyncLogs() && !task.seenPendingLog ? 14000 : 120000;
          if (elapsed >= maxWaitMs) {
            if (latestScreen?.id) this.applyScreenPatch(latestScreen);
            const timeoutMsg =
              this.canReadSyncLogs() && !task.seenPendingLog
                ? "لم يُسجّل بدء عملية مزامنة في السجل — تأكد من مزامنة الشاشات المعتمدة في المجموعة أو راجع السجل"
                : "لا تزال العملية قيد التشغيل في السيرفر — يمكنك تحديث الحالة لاحقاً أو مراجعة سجل المزامنة";
            this.directGroupNotice = {
              type: "warning",
              title: `${screen.screen}: تعذّر تأكيد نتيجة المزامنة في الخلفية`,
              detail: timeoutMsg,
            };
            if (!silentToast) {
              this.$snack("warning", { message: `${screen.screen}: ${timeoutMsg}` });
            }
            finish({ ok: false, stopGroup: false, errMsg: timeoutMsg });
            return;
          }

          const nextDelay = Math.min(5000, 1800 + pollCount * 400);
          timer = setTimeout(poll, nextDelay);
        };

        timer = setTimeout(poll, 1600);
      });
    },
    async stopScreenSync(screen) {
      if (!screen?.id || this.stoppingScreens[screen.id]) return;
      this.stoppingScreens = { ...this.stoppingScreens, [screen.id]: true };
      try {
        const bg = this.activeScreenProgress?.[screen.id];
        if (bg?.jobId) {
          const res = await this.$axios.post(
            `sync/jobs/${bg.jobId}/cancel/`,
            {},
            { skipInterceptor: true }
          );
          this.$snack("success", {
            message: this.cleanToastMessage(res?.data?.message, "تم إرسال أمر إيقاف المزامنة"),
          });
          this.$refs.syncPanel?.fetchJobs({ includeRecent: false });
          return;
        }
        if (bg?.pipelineId) {
          const res = await this.$axios.post(
            `sync/pipelines/${bg.pipelineId}/cancel/`,
            {},
            { skipInterceptor: true }
          );
          this.$snack("success", {
            message: this.cleanToastMessage(res?.data?.message, "تم إرسال أمر إيقاف المزامنة"),
          });
          this.$refs.syncPanel?.fetchJobs({ includeRecent: false });
          return;
        }
        // Thread-backed background monitor: stop frontend tracking cleanly
        if (this.threadBgMonitors?.[screen.id]) {
          this.threadBgMonitors[screen.id].cancel();
          for (const [gid, gp] of Object.entries(this.groupProgress || {})) {
            if (gp && String(gp.screenId) === String(screen.id)) {
              this.groupStopRequested = { ...this.groupStopRequested, [gid]: true };
            }
          }
          this.$snack("warning", {
            message: `${screen?.screen}: تم إيقاف المتابعة في الواجهة (قد تستمر العملية الجارية في السيرفر حتى تكتمل)`,
          });
          return;
        }
        // Direct-mode fallback: abort in-flight request cleanly
        const ctrl = this.screenAbortControllers?.[screen.id];
        if (ctrl) {
          ctrl.abort();
          delete this.screenAbortControllers[screen.id];
        }
        // Only flag the specific group sequence if this screen is currently part of that running group sequence
        for (const [gid, gp] of Object.entries(this.groupProgress || {})) {
          if (gp && String(gp.screenId) === String(screen.id)) {
            this.groupStopRequested = { ...this.groupStopRequested, [gid]: true };
          }
        }
        this.$snack("success", { message: `${screen?.screen}: تم إيقاف المزامنة` });
      } catch (error) {
        if (this.handleSyncAuth401(error)) return;
        const msg = this.cleanToastMessage(
          error?.response?.data?.message,
          "تعذّر إيقاف المزامنة"
        );
        this.$snack("errorData", { message: msg });
      } finally {
        this.stoppingScreens = { ...this.stoppingScreens, [screen.id]: false };
      }
    },
    async resyncScreen(screen, { group = null, silentToast = false } = {}) {
      return this.syncScreen(screen, "push", { fullResync: true, group, silentToast });
    },
    async retryScreenFailed(screen, { group = null, silentToast = false } = {}) {
      return this.syncScreen(screen, "push", { retryFailed: true, group, silentToast });
    },
    async syncScreen(
      screen,
      method,
      { silentToast = false, fullResync = false, retryFailed = false, group = null } = {}
    ) {
      if (this.isSyncReceiver) {
        return { ok: false, stopGroup: false };
      }
      if (fullResync && !this.resyncEnabled) {
        if (!silentToast) {
          this.$snack("errorData", {
            message: "إعادة المزامنة الكاملة غير مفعّلة حالياً في إعدادات النظام.",
          });
        }
        return { ok: false, stopGroup: false };
      }
      if (retryFailed && !this.retryEnabled) {
        if (!silentToast) {
          this.$snack("errorData", {
            message: "إعادة محاولة المزامنة غير مفعّلة حالياً في إعدادات النظام.",
          });
        }
        return { ok: false, stopGroup: false };
      }
      if (this.isScreenSyncing(screen)) {
        return { ok: false, stopGroup: false };
      }
      if (method === "push" && !retryFailed) {
        const blocking = this.getBlockingPredecessors(screen, group);
        if (blocking.length > 0) {
          const depNames = blocking.map((p) => p.screen).join("، ");
          const depMsg = `يجب إكمال مزامنة الشاشات المعتمدة التالية أولاً: ${depNames}`;
          screen.sync_error = depMsg;
          if (!silentToast) {
            this.$snack("warning", { message: `${screen?.screen}: ${depMsg}` });
          }
          return { ok: false, stopGroup: false, errMsg: depMsg };
        }
      }
      const baselineLastSyncedAt = screen?.last_synced_at ?? null;
      const baselineStatus = screen?.status ?? null;
      let baselineLogId = null;
      if (method === "push" && this.canReadSyncLogs()) {
        const recent = await this.fetchLatestSyncLogs(3);
        if (Array.isArray(recent) && recent.length > 0 && recent[0]?.id != null) {
          baselineLogId = Number(recent[0].id);
        }
      }
      this.activeDirectSyncCount += 1;
      if (!this.backgroundEnabled && this.liveProgressSupported) {
        this.resetLiveBackoff();
        this.startDirectProgressPolling();
      }
      const abortCtrl = typeof AbortController !== "undefined" ? new AbortController() : null;
      if (abortCtrl && screen?.id) {
        this.screenAbortControllers[screen.id] = abortCtrl;
      }
      try {
        if (!screen[method]) {
          screen[method] = {};
        }
        screen[method].loading = true;
        screen.sync_error = null;
        const reqOptions = {
          skipInterceptor: true,
          ...(abortCtrl ? { signal: abortCtrl.signal } : {}),
        };
        let res;
        if (fullResync) {
          res = await this.$axios.post(
            `sync/screens/${screen.id}/resync/`,
            {
              group: screen.fk_sync_group,
              mode: "auto",
              ...(silentToast ? { silent_notify: true } : {}),
            },
            reqOptions
          );
        } else if (retryFailed) {
          res = await this.$axios.post(
            `sync/screens/${screen.id}/retry-failed/`,
            {
              group: screen.fk_sync_group,
              mode: "auto",
              ...(silentToast ? { silent_notify: true } : {}),
            },
            reqOptions
          );
        } else {
          res = await this.$axios(`sync/screens/${screen.id}/${method}-by-id/`, {
            params: {
              group: screen.fk_sync_group,
              mode: "auto",
              ...(silentToast ? { silent_notify: "1" } : {}),
            },
            ...reqOptions,
          });
        }
        const res_data = res?.data?.data;
        if (res?.status === 202) {
          this.$refs.syncPanel?.trackNewJob(res_data);
          if (!silentToast) {
            this.$snack("success", {
              message: this.cleanToastMessage(
                res?.data?.message,
                `${screen?.screen}: تم بدء المزامنة في الخلفية`
              ),
            });
          }
          return { ok: true, stopGroup: false };
        }
        const isThreadBackground =
          res?.status === 200 &&
          (res_data?.background === true ||
            res_data?.started === true ||
            res_data?.already_running === true);
        if (isThreadBackground) {
          if (!silentToast) {
            const startMsg = this.cleanToastMessage(
              res?.data?.message,
              "بدأت المزامنة في الخلفية"
            );
            this.$snack("success", { message: `${screen?.screen}: ${startMsg} — جاري المتابعة...` });
          }
          return await this.waitForThreadBackgroundPush(screen, {
            baselineLogId,
            baselineLastSyncedAt,
            baselineStatus,
            silentToast,
            alreadyRunning: Boolean(res_data?.already_running),
          });
        }
        if (method == "push" && res_data?.screen_id && res_data?.sync_status != null) {
          this.updateScreensStatus(res_data?.screen_id, res_data, screen.fk_sync_group);
        }
        this.refreshScreensDelta([screen.id]);
        if (!silentToast) {
          this.refreshSystemNotificationsBell();
          const fallbackMsg = `${screen?.screen}${res_data?.sync_status_display ? ` (${res_data.sync_status_display})` : ": تمت المزامنة بنجاح"
            }`;
          this.$snack("success", {
            message: this.cleanToastMessage(res?.data?.message, fallbackMsg),
          });
        }
        return { ok: true, stopGroup: false };
      } catch (error) {
        if (error?.code === "ERR_CANCELED" || error?.name === "CanceledError") {
          this.refreshScreensDelta([screen.id]);
          return { ok: false, stopGroup: true, stoppedByUser: true, errMsg: "تم إيقاف المزامنة" };
        }
        if (this.handleSyncAuth401(error)) {
          return { ok: false, stopGroup: true };
        }
        const httpStatus = error?.response?.status;
        const err = error?.response?.data;
        const errCode = String(err?.code || err?.errors?.error_code || "");
        const errMsg = this.cleanToastMessage(
          err?.message || err?.detail || error?.message,
          "تعذّر إتمام المزامنة — تحقق من اتصال السيرفر المستقبِل"
        );

        const isTargetOffline =
          !error?.response ||
          [502, 503, 504].includes(httpStatus) ||
          errCode.startsWith("REMOTE_PORT") ||
          errCode.startsWith("REMOTE_DNS") ||
          errCode === "REMOTE_UNAVAILABLE";

        if (httpStatus === 409) {
          this.$refs.syncPanel?.fetchJobs({ includeRecent: true });
          this.checkLiveProgressAndMonitor();
          if (!silentToast) {
            this.$snack("errorData", { message: errMsg });
          }
          return { ok: false, stopGroup: false, errMsg };
        }

        if (httpStatus === 403) {
          if (errCode === "RESYNC_DISABLED") this.resyncEnabled = false;
          if (errCode === "RETRY_DISABLED") this.retryEnabled = false;
          if (errCode === "SYNC_RECEIVER_READ_ONLY") this.isSyncReceiver = true;
          if (!silentToast) {
            this.$snack("errorData", { message: errMsg });
          }
          return { ok: false, stopGroup: true, errMsg };
        }

        screen.sync_error = errMsg;
        if (method == "push" && screen.status !== 4) {
          screen.status_name = "فشلت المزامنة";
          screen.status = 99;
        }
        this.refreshScreensDelta([screen.id]);
        if (!silentToast) {
          this.$snack("errorData", { message: `${screen?.screen}: ${errMsg}` });
        }
        return { ok: false, stopGroup: isTargetOffline, errMsg };
      } finally {
        if (screen?.id && this.screenAbortControllers?.[screen.id]) {
          delete this.screenAbortControllers[screen.id];
        }
        screen[method].loading = false;
        this.activeDirectSyncCount = Math.max(0, this.activeDirectSyncCount - 1);
        if (
          this.directScreenProgress?.[screen.id] ||
          this.directScreenProgress?.[String(screen.id)]
        ) {
          const next = { ...this.directScreenProgress };
          delete next[screen.id];
          delete next[String(screen.id)];
          this.directScreenProgress = next;
        }
        if (
          this.activeDirectSyncCount === 0 &&
          Object.keys(this.directScreenProgress || {}).length === 0
        ) {
          this.stopDirectProgressPolling();
        }
      }
    },
    async runGroupInBackground(group, direction = "PUSH", { onlyFailed = false } = {}) {
      if (this.isSyncReceiver || !group?.id) return;
      if (onlyFailed && !this.retryEnabled) return;
      this.confirmDialog.show = false;
      this.directGroupNotice = null;
      const isPull = String(direction || "").toUpperCase() === "PULL";
      const targets = (
        onlyFailed
          ? this.getGroupFailedScreens(group)
          : (group.screens || []).filter((s) => (isPull ? s?.settings?.can_pull : s?.status != 2))
      )
        .map((s) => s.id)
        .filter(Boolean);

      try {
        this.loading[`${direction.toLowerCase()}_${group?.id}`] = true;
        const res = await this.$axios.post(
          `sync/groups/${group.id}/run-background/`,
          {
            direction,
            stop_on_error: false,
            ...(onlyFailed ? { retry_failed: true } : {}),
            ...(targets.length > 0 ? { screen_ids: targets } : {}),
          },
          { skipInterceptor: true }
        );
        const pipe = res?.data?.data;
        if (pipe && pipe.id) {
          this.$refs.syncPanel?.trackNewPipeline(pipe);
        }
        this.$snack("success", {
          message: this.cleanToastMessage(
            res?.data?.message,
            "تم بدء مزامنة المجموعة في الخلفية"
          ),
        });
      } catch (error) {
        if (this.handleSyncAuth401(error)) return;
        const httpStatus = error?.response?.status;
        if (httpStatus === 409) {
          this.$refs.syncPanel?.fetchJobs({ includeRecent: false });
        }
        const msg = this.cleanToastMessage(
          error?.response?.data?.message,
          "خدمة الخلفية غير متاحة حالياً"
        );
        this.$snack("errorData", { message: msg });
      } finally {
        this.loading[`${direction.toLowerCase()}_${group?.id}`] = false;
      }
    },
    updateScreensStatus(fk_screen, new_data, groupId = null) {
      for (const group of this.sync_groups) {
        if (groupId && group?.id != groupId) continue;
        const screens = group?.screens;

        if (!screens) continue;
        let screen = screens?.find((s) => s?.id == fk_screen);
        if (screen) {
          screen.status = new_data?.sync_status;
          screen.status_name = new_data?.sync_status_display;
          screen.sync_error = null;
        }
      }
    },

    getGroupFailedScreens(group) {
      return (group?.screens || []).filter(
        (s) =>
          s &&
          (Number(s.status) === 99 ||
            Number(s.status) === 4 ||
            Boolean(s.sync_error))
      );
    },
    confirmRetryFailedGroupScreens(group) {
      if (this.isSyncReceiver || !this.retryEnabled) return;
      const failedScreens = this.getGroupFailedScreens(group);
      if (!failedScreens.length) return;
      const targetInfo = this.getGroupTargetInfo(group);
      this.openConfirm(
        "إعادة محاولة الشاشات الفاشلة",
        `سيتم إعادة رفع ${failedScreens.length} شاشة متعثرة أو جزئية في مجموعة (${group?.name_ar || ""}). هل تريد المتابعة؟`,
        () => {
          if (this.backgroundEnabled) {
            this.runGroupInBackground(group, "PUSH", { onlyFailed: true });
          } else {
            this.runGroupSequence(group, "push", { onlyFailed: true });
          }
        },
        "error",
        targetInfo
      );
    },
    async runGroupSequence(group, method, { onlyFailed = false } = {}) {
      if (this.isSyncReceiver) return;
      if (onlyFailed && !this.retryEnabled) return;
      const failedNames = [];
      let succeededCount = 0;
      let stoppedReason = null;
      let stoppedByUser = false;
      const gid = group?.id;
      if (!gid) return;
      this.groupStopRequested = { ...this.groupStopRequested, [gid]: false };
      try {
        this.confirmDialog.show = false;
        this.directGroupNotice = null;
        this.loading[`${method}_${gid}`] = true;
        const rawTargets = onlyFailed
          ? this.getGroupFailedScreens(group)
          : (group.screens || []).filter((s) =>
            method == "pull" ? s?.settings?.can_pull : s?.status != 2
          );
        const targets =
          method === "push" && !onlyFailed
            ? this.orderScreensTopologically(rawTargets)
            : rawTargets;
        const total = targets.length;
        let doneCount = 0;
        for (let idx = 0; idx < total; idx++) {
          if (this.groupStopRequested?.[gid]) {
            stoppedByUser = true;
            stoppedReason = "تم إيقاف المزامنة بواسطة المستخدم";
            break;
          }
          const screen = targets[idx];
          this.groupProgress[gid] = {
            completed: doneCount,
            current: idx + 1,
            total,
            screenId: screen?.id || null,
            screenName: screen?.screen || "",
            percent: total > 0 ? Math.round((doneCount / total) * 100) : 0,
          };
          const outcome = onlyFailed
            ? await this.retryScreenFailed(screen, { silentToast: true, group })
            : await this.syncScreen(screen, method, { silentToast: true, group });
          doneCount += 1;
          if (outcome?.ok) {
            succeededCount += 1;
          } else if (!outcome?.stoppedByUser) {
            failedNames.push(screen?.screen || `شاشة #${screen?.id}`);
          }
          this.groupProgress[gid] = {
            completed: doneCount,
            current: idx + 1,
            total,
            screenId: screen?.id || null,
            screenName: screen?.screen || "",
            percent: total > 0 ? Math.round((doneCount / total) * 100) : 100,
          };
          if (outcome?.stoppedByUser || this.groupStopRequested?.[gid]) {
            stoppedByUser = true;
            stoppedReason = "تم إيقاف المزامنة بواسطة المستخدم";
            break;
          }
          // Only halt on target-server-offline; single-screen data/partial errors NEVER stop the rest!
          if (outcome?.stopGroup) {
            stoppedReason = outcome?.errMsg || "توقف الاتصال بالسيرفر المستقبِل";
            break;
          }
        }
        if (stoppedReason || failedNames.length > 0) {
          this.directGroupNotice = {
            type: stoppedReason && !stoppedByUser ? "error" : "warning",
            title: stoppedReason
              ? `${group?.name_ar}: ${stoppedReason}`
              : `${group?.name_ar}: تمت مزامنة ${succeededCount} شاشة وتعذّر ${failedNames.length} شاشة`,
            detail:
              failedNames.length > 0
                ? `الشاشات المتعثرة: ${failedNames.slice(0, 5).join("، ")}${failedNames.length > 5 ? "…" : ""}`
                : "",
          };
        } else if (succeededCount > 0) {
          this.$snack("success", {
            message: `${group?.name_ar}: تمت مزامنة ${succeededCount} شاشة بنجاح`,
          });
        }
      } catch (error) {
        console.log(error);
      } finally {
        this.loading[`${method}_${gid}`] = false;
        delete this.groupProgress[gid];
        const nextStops = { ...this.groupStopRequested };
        delete nextStops[gid];
        this.groupStopRequested = nextStops;
      }
    },

    getGroupTargetInfo(group) {
      const targetServer =
        group?.server_url ||
        this.syncConfig?.remote_url ||
        this.syncConfig?.target_url ||
        this.$t("defaultServerEnv");
      const apiBase = this.setting?.url || "";
      let environmentLabel = "";
      if (apiBase) {
        const isLocal = /localhost|127\.0\.0\.1/i.test(apiBase);
        environmentLabel = isLocal
          ? `تطوير محلي (${apiBase})`
          : `سيرفر إنتاج / بعيد (${apiBase})`;
      }
      return { targetServer, environmentLabel };
    },

    confirmAndRunGroupSequence(group, type = "push") {
      const title =
        type === "push"
          ? this.$t("uploadAllConfirmTitle")
          : this.$t("downloadAllConfirmTitle");
      const message =
        type === "push"
          ? this.$t("uploadAllConfirmMsg", {
            count: group.screens?.filter((s) => s?.status != 2)?.length || 0,
          })
          : this.$t("downloadAllConfirmMsg", {
            count: group.screens?.filter((s) => s?.settings?.can_pull)?.length || 0,
          });
      const targetInfo = this.getGroupTargetInfo(group);

      this.openConfirm(
        title,
        message,
        () => {
          if (this.backgroundEnabled) {
            this.runGroupInBackground(group, type.toUpperCase());
          } else {
            this.runGroupSequence(group, type);
          }
        },
        "primary",
        targetInfo
      );
    },

    confirmFullResync(screen, group) {
      if (this.isSyncReceiver || !this.resyncEnabled || !screen?.id) return;
      const targetInfo = this.getGroupTargetInfo(group);
      this.openConfirm(
        this.$t("fullResyncConfirmTitle"),
        this.$t("fullResyncConfirmMsg", { screen: screen?.screen || "" }),
        () => {
          this.confirmDialog.show = false;
          this.resyncScreen(screen, { group });
        },
        "primary",
        targetInfo
      );
    },

    openScreenSyncLog(screen) {
      if (!screen) return;
      const subject =
        screen?.settings?.subject ||
        (screen?.main_model ? String(screen.main_model).split(".").pop() : "") ||
        screen?.screen ||
        "";
      const query = {
        subject,
        screen_name: screen?.screen || "",
      };
      if (this.$router?.hasRoute("synchronization-logs")) {
        this.$navigateTo({
          name: "synchronization-logs",
          ar: "سجل المزامنة",
          en: "Synchronization Logs",
          query,
        });
        return;
      }
      const matchedRoute = this.$router
        ?.getRoutes()
        ?.find(
          (r) =>
            r.name === "synchronization-logs" ||
            String(r.path || "").endsWith("/synchronization-logs") ||
            String(r.path || "") === "/synchronization-logs"
        );
      if (matchedRoute?.name) {
        this.$navigateTo({
          name: matchedRoute.name,
          ar: "سجل المزامنة",
          en: "Synchronization Logs",
          query,
        });
      } else {
        this.$router?.push({ path: "/sync/synchronization-logs", query });
      }
    },

    async syncAllNewScreens() {
      try {
        this.loading.sync_screen = true;
        await this.$axios(this.url + "regester-screen/");
        await this.getGroup();
      } catch (error) {
        console.log(error);
      } finally {
        this.loading.sync_screen = false;
        this.loading.groups = false;
      }
    },

    async onDragChange(evt, group) {
      if (this.isSyncReceiver || !this.reorderEnabled) return;
      const elm = evt?.moved;
      if (!elm?.element?.id) return;
      const { oldIndex, newIndex, element } = elm;
      const screens = group?.screens;
      const prevOrders = Array.isArray(screens) ? screens.map((s) => s.order) : [];
      try {
        const res = await this.$axios.put(
          `sync/screens/${element.id}/assign-order/`,
          {
            order: newIndex + 1,
            group: group?.id,
          }
        );
        if (res?.data?.success === false) {
          throw new Error(res?.data?.message || "تعذّر حفظ الترتيب");
        }
        if (Array.isArray(screens)) {
          screens.forEach((screen, index) => {
            screen.order = index + 1;
          });
        }
      } catch (error) {
        if (
          Array.isArray(screens) &&
          typeof oldIndex === "number" &&
          typeof newIndex === "number" &&
          newIndex !== oldIndex
        ) {
          const [movedItem] = screens.splice(newIndex, 1);
          if (movedItem) {
            screens.splice(oldIndex, 0, movedItem);
          }
          screens.forEach((screen, index) => {
            if (prevOrders[index] !== undefined) {
              screen.order = prevOrders[index];
            }
          });
        }
        const isHandledHttpError =
          !error?.config?.skipInterceptor &&
          (error?.isAxiosError ||
            error?.response ||
            error?.request ||
            error?.code === "ERR_CANCELED");
        if (!isHandledHttpError) {
          this.$snack("errorData", {
            message:
              error?.message || "تعذّر حفظ الترتيب، تم إرجاع الترتيب السابق",
          });
        }
      }
    },
    // async OpenDialogSettingEdit(id, screen, method) {
    //   if (!screen[method]) {
    //     screen[method] = {};
    //   }
    //   screen[method].loading = true;
    //   if (id) {
    //     const res = await this.$axios(`sync/screen-group/${id}`);
    //     if (res) {
    //       this.single_group = {
    //         ...res.data.data,
    //         settings: JSON.stringify(res.data.data.settings, null, 2),
    //       };

    //       this.dialog_setting_edit = true;
    //     }
    //   } else {
    //     this.alert("errorData", { message: "error in response" + res });
    //   }
    //   screen[method].loading = false;
    // },

    async saveSettingEdit() {
      if (!this.single_group?.id) return;
      try {
        this.loading_save = true;
        const res = await this.$axios.put(`sync/screen-group/${this.single_group.id}/`, {
          ...this.single_group,
          settings: JSON.parse(this.single_group?.settings),
        });
        if (
          res.success === true ||
          res?.data?.success == true ||
          res?.data?.data?.success == true
        ) {
          this.$snack("success", { message: this.$t("saved_successfully") });
          this.dialog_setting_edit = false;
        } else {
          this.$snack("errorData", {
            message: res?.data?.message || "تعذّر حفظ الإعدادات",
          });
        }
      } catch (e) {
        if (
          e?.config?.skipInterceptor ||
          (!e?.isAxiosError && !e?.response && !e?.request && e?.code !== "ERR_CANCELED")
        ) {
          this.$snack("errorData", { message: e?.message || "تعذّر حفظ الإعدادات" });
        }
      } finally {
        this.loading_save = false;
      }
    },

    getStatusColor(status) {
      if (status == 2) return "success";
      if (status == 3 || status == 4 || status == 5) return "warning";
      if (status == 99) return "error";
      return "grey-darken-1";
    },
    getStatusIcon(status) {
      if (status == 3) return "mdi-timer-sand";
      if (status == 2) return "mdi-check-circle";
      if (status == 4) return "mdi-cloud-alert-outline";
      if (status == 5) return "mdi-progress-clock";
      if (status == 99) return "mdi-alert-circle";
      return "mdi-clock-outline";
    },

    openConfirm(title, message, onConfirm, type = "error", meta = {}) {
      this.confirmDialog = {
        show: true,
        title,
        message,
        targetServer: meta?.targetServer || "",
        environmentLabel: meta?.environmentLabel || "",
        onConfirm,
        type,
      };
    },
    isCompact(groupId) {
      return !this.expandedGroups.has(groupId);
    },
    toggleCompact(groupId) {
      const next = new Set(this.expandedGroups);
      if (next.has(groupId)) next.delete(groupId);
      else next.add(groupId);
      this.expandedGroups = next;
    },

    getHealthColor(rate) {
      if (rate > 90) return "#10b981";
      if (rate > 70) return "#f59e0b";
      return "#ef4444";
    },

    // getGroupFailedCount(group) {
    //   return group?.screens?.filter((s) => s.status === "failed").length;
    // },

    showBulkScreenDialog(group) {
      this.assignDialog = {
        show: true,
        mode: "group",
        group,
        selectedScreens: [],
        selectedGroups: [group.id],
      };
    },
    async confirmAssignment() {
      try {
        this.assignDialog.loading = true;
        await this.$axios.post("sync/screens/assign-screens-to-group/", {
          screens: this.assignDialog?.selectedScreens,
          group: this.assignDialog?.group?.id,
        });
        this.getData(this.assignDialog?.group?.id);
        this.assignDialog.show = false;
      } catch (error) {
        console.log(error);
        this.assignDialog.loading = false;
      }
    },
    async createGroup() {
      try {
        if (await this.$validate(this.$refs["group_form"])) {
          this.loading.group_btn = true;
          const { screens, ...payload } = this.group_data || {};
          await this.$axios?.post(this.url_groups, payload);
          this.$snack("added");
          this.getGroup();
          this.showAddGroup = false;
        }
      } catch (error) {
        console.log(error);
      } finally {
        this.loading.group_btn = false;
      }
    },
    async editGroup() {
      try {
        if (await this.$validate(this.$refs["group_form"])) {
          this.loading.group_btn = true;
          const { screens, ...payload } = this.group_data || {};
          await this.$axios?.put(
            this.url_groups + this.group_data?.id + "/",
            payload
          );
          this.$snack("update");
          this.getGroup();
          this.showAddGroup = false;
        }
      } catch (error) {
        console.log(error);
      } finally {
        this.loading.group_btn = false;
      }
    },
    openCreateGroupDialog() {
      this.group_data = {};
      this.showAddGroup = true;
    },
    openEditGroupDialog(group) {
      const { screens, ...groupCopy } = group || {};
      this.group_data = this.$cloneDeep ? this.$cloneDeep(groupCopy) : { ...groupCopy };
      this.showAddGroup = true;
    },
    confirmDeleteGroup(group) {
      this.openConfirm(
        this.$t("removeGroupConfirm"),
        this.$t("removeGroupMsg", {
          pipeline: group?.name_ar,
        }),
        () => this.removeGroup(group?.id)
      );
    },
    async removeGroup(groupId) {
      try {
        this.confirmDialog.loading = true;
        await this.$axios.delete(`sync/screens/${groupId}/delete-group/`);
        this.$snack("success");
        await this.getGroup();
        this.confirmDialog.show = false;
      } catch (error) {
        console.log(error);
      } finally {
        this.confirmDialog.loading = false;
      }
    },

    openErrorDetailDialog(screen, group = null) {
      if (!screen?.sync_error) return;
      this.errorDetailDialog = {
        show: true,
        screenName: screen?.screen || `شاشة #${screen?.id || ""}`,
        groupName: group?.name_ar || "",
        message: String(screen.sync_error),
        screen,
        group,
      };
    },
    async copyErrorDetail() {
      const text = this.errorDetailDialog?.message || "";
      if (!text) return;
      try {
        if (navigator?.clipboard?.writeText) {
          await navigator.clipboard.writeText(text);
          this.$snack("success", { message: "تم نسخ تفاصيل الخطأ" });
          return;
        }
      } catch (_e) {
        // fallback below
      }
      this.$snack("warning", { message: "تعذّر النسخ التلقائي — يمكنك التحديد والنسخ يدوياً" });
    },
    confirmRemoveScreenFromGroup(screen, group) {
      if (!screen?.group_id) return;
      this.openConfirm(
        this.$t("removeScreenConfirm"),
        this.$t("removeScreenMsg", {
          screen: screen?.screen || "",
          pipeline: group?.name_ar || "",
        }),
        () => this.removeScreenFromGroup(screen.group_id),
        "error"
      );
    },
    async removeScreenFromGroup(groupId) {
      try {
        this.confirmDialog.loading = true;
        const res = await this.$axios.delete(
          `sync/screens/${groupId}/disengagement-from-group/`
        );
        this.$snack("success", { message: res?.data?.message });
        await this.getData();
        this.confirmDialog.show = false;
      } catch (error) {
        console.log(error);
      } finally {
        this.confirmDialog.loading = false;
      }
    },

    async handleSearch() {
      this.loading.groups = true;
      this.appliedSearch = this.searchInput;

      this.loading.groups = false;
    },
    handleClearSearch() {
      this.searchInput = "";
      this.appliedSearch = "";
      this.loading.groups = false;
    },
    resetAllFilters() {
      this.handleClearSearch();
      this.statusFilter = "all";
    },
    getLogIcon(type) {
      const icons = {
        success: "mdi-check-circle",
        error: "mdi-alert-circle",
        upload: "mdi-cloud-upload",
        download: "mdi-cloud-download",
        info: "mdi-information",
      };
      return icons[type] || "mdi-text-box-outline";
    },
    formatTime(ts) {
      if (!ts) return "";
      return new Date(ts).toLocaleTimeString([], {
        hour: "2-digit",
        minute: "2-digit",
        second: "2-digit",
      });
    },

    isGrroupEmpty(group, method = false) {
      if (method) {
        return (
          group?.screens?.length === 0 ||
          !group?.screens?.find((s) =>
            method == "pull" ? s?.settings?.can_pull : s?.status != 2
          )
        );
      }
      return group?.screens?.length === 0;
    },
  },
};
</script>

<style scoped>
/* ═══════════════════════════════════════
   BASE LAYOUT
   ═══════════════════════════════════════ */

.main-pulse-layout {
  min-height: 100%;
  font-family: var(--font-family-sans, "Tajawal", sans-serif);
  overflow-x: hidden;
  background: transparent;
}

/* ═══════════════════════════════════════
   PAGE HEADER & SEARCH
   ═══════════════════════════════════════ */

.page-title {
  letter-spacing: -0.5px;
}

.search-field :deep(.v-field) {
  border-radius: 8px !important;
  background: rgba(var(--v-theme-on-surface), 0.03) !important;
  border: 1px solid rgba(var(--v-theme-on-surface), 0.09) !important;
  transition: background-color 0.16s ease, border-color 0.16s ease;
}

.search-field :deep(.v-field:hover) {
  background: rgba(var(--v-theme-on-surface), 0.045) !important;
}

.search-field :deep(.v-field--focused) {
  background: rgb(var(--v-theme-surface)) !important;
  border-color: rgb(var(--v-theme-primary)) !important;
  box-shadow: 0 0 0 3px rgba(var(--v-theme-primary), 0.1) !important;
}

.search-kbd {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 20px;
  height: 20px;
  padding: 0 5px;
  border-radius: 5px;
  font-family: inherit;
  font-size: 11px;
  font-weight: 700;
  color: rgba(var(--v-theme-on-surface), 0.48);
  background: rgba(var(--v-theme-on-surface), 0.06);
  border: 1px solid rgba(var(--v-theme-on-surface), 0.12);
  pointer-events: none;
}

/* ═══════════════════════════════════════
   HEALTH MATRIX (METRIC CARDS)
   ═══════════════════════════════════════ */

.health-matrix-node {
  position: relative;
  background: rgb(var(--v-theme-surface));
  border: 1px solid rgba(var(--v-theme-on-surface), 0.09);
  border-radius: 12px;
  padding: 16px 18px;
  overflow: hidden;
  transition: border-color 0.16s ease, background-color 0.16s ease;
}

.metric-label {
  font-size: 0.9rem;
  font-weight: 700;
  color: rgba(var(--v-theme-on-surface), 0.78);
  letter-spacing: 0;
  line-height: 1.35;
}

.metric-subtext {
  font-size: 0.78rem;
  font-weight: 600;
  color: rgba(var(--v-theme-on-surface), 0.58);
  line-height: 1.3;
  font-variant-numeric: tabular-nums;
}

.health-matrix-node.is-clickable {
  cursor: pointer;
}

.health-matrix-node.is-clickable:focus-visible {
  outline: 2px solid rgb(var(--v-theme-primary));
  outline-offset: 2px;
}

.health-matrix-node.is-filter-active {
  border-color: rgb(var(--v-theme-primary));
  background: rgba(var(--v-theme-primary), 0.03);
}

.health-matrix-node:hover {
  border-color: rgba(var(--v-theme-on-surface), 0.2);
}

.sync-container {
  width: 100%;
}

.sync-masthead {
  padding-bottom: 4px;
}

.masthead-icon-badge {
  width: 42px;
  height: 42px;
  border-radius: 10px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: rgb(var(--v-theme-primary));
  flex-shrink: 0;
}

.masthead-title {
  letter-spacing: -0.3px;
  line-height: 1.25;
}

.toolbar-btn {
  height: 36px !important;
  padding-inline: 14px !important;
  border-radius: 8px !important;
  font-size: 13px !important;
  font-weight: 700 !important;
  letter-spacing: 0 !important;
  transition: border-color 0.15s ease, background-color 0.15s ease, color 0.15s ease !important;
}

.toolbar-btn-secondary {
  background: rgb(var(--v-theme-surface)) !important;
  color: rgba(var(--v-theme-on-surface), 0.84) !important;
  border: 1px solid rgba(var(--v-theme-on-surface), 0.14) !important;
  box-shadow: none !important;
}

.toolbar-btn-secondary:hover {
  border-color: rgba(var(--v-theme-on-surface), 0.28) !important;
  color: rgb(var(--v-theme-on-surface)) !important;
  background: rgba(var(--v-theme-on-surface), 0.03) !important;
}

.toolbar-btn-primary {
  background: rgb(var(--v-theme-primary)) !important;
  color: #ffffff !important;
  box-shadow: none !important;
}

.toolbar-btn-primary:hover {
  filter: brightness(0.95);
}

.sync-control-bar {
  background: rgb(var(--v-theme-surface));
  border: 1px solid rgba(var(--v-theme-on-surface), 0.09);
  border-radius: 12px;
}

.segmented-filter-group {
  background: rgba(var(--v-theme-on-surface), 0.045);
  border: 1px solid rgba(var(--v-theme-on-surface), 0.06);
  border-radius: 8px;
  padding: 3px;
}

.seg-filter-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 5px 11px;
  border-radius: 6px;
  border: none;
  background: transparent;
  color: rgba(var(--v-theme-on-surface), 0.76);
  font-size: 13px;
  font-weight: 700;
  cursor: pointer;
  transition: background-color 0.15s ease, color 0.15s ease;
}

.seg-filter-btn:hover {
  color: rgb(var(--v-theme-on-surface));
  background: rgba(var(--v-theme-on-surface), 0.05);
}

.seg-filter-btn.is-active {
  background: rgb(var(--v-theme-surface));
  color: rgb(var(--v-theme-primary));
  box-shadow: 0 1px 4px rgba(0, 0, 0, 0.08);
}

.seg-filter-btn.is-error-tab.is-active {
  color: #ef4444;
}

.seg-count {
  font-family: inherit;
  font-variant-numeric: tabular-nums;
  font-size: 11px;
  padding: 1px 6px;
  border-radius: 999px;
  background: rgba(var(--v-theme-on-surface), 0.08);
}

.seg-filter-btn.is-active .seg-count {
  background: rgba(var(--v-theme-primary), 0.12);
}

.seg-filter-btn.is-error-tab.is-active .seg-count {
  background: rgba(239, 68, 68, 0.12);
}

.server-pill {
  font-family: inherit;
  font-size: 10px !important;
  direction: ltr;
}

.group-health-bar {
  border-radius: 999px !important;
  opacity: 0.9;
}

.metric-value {
  font-family: inherit;
  font-variant-numeric: tabular-nums;
  font-size: 2rem;
  font-weight: 800;
  line-height: 1.15;
  color: rgb(var(--v-theme-on-surface));
}

.metric-icon-box {
  width: 40px;
  height: 40px;
  border-radius: 12px;
  display: flex;
  align-items: center;
  justify-content: center;
}

.metric-icon-box.indigo {
  background: linear-gradient(135deg, #5a8dee 0%, #80a8f2 100%);
  box-shadow: 0 4px 14px rgba(99, 163, 241, 0.3);
}

.metric-icon-box.teal {
  background: linear-gradient(135deg, #14b8a6 0%, #2dd4bf 100%);
  box-shadow: 0 4px 14px rgba(20, 184, 166, 0.3);
}

.metric-icon-box.amber {
  background: linear-gradient(135deg, #f59e0b 0%, #fbbf24 100%);
  box-shadow: 0 4px 14px rgba(245, 158, 11, 0.3);
}

.metric-icon-box.slate {
  background: linear-gradient(135deg, #64748b 0%, #94a3b8 100%);
  box-shadow: 0 4px 14px rgba(100, 116, 139, 0.3);
}

/* ═══════════════════════════════════════
   PIPELINE CARDS
   ═══════════════════════════════════════ */

.pipeline-card-glass {
  background: rgb(var(--v-theme-surface));
  border: 1px solid rgba(var(--v-theme-on-surface), 0.09);
  border-radius: 12px;
  height: 100%;
  display: flex;
  flex-direction: column;
  transition: border-color 0.16s ease;
}

.pipeline-card-glass:hover {
  border-color: rgba(var(--v-theme-on-surface), 0.18);
}

.pipeline-header {
  border-bottom: 1px solid rgba(var(--v-theme-on-surface), 0.06);
}

.pipeline-badge {
  width: 34px;
  height: 34px;
  border-radius: 10px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: linear-gradient(135deg, #5a8dee 0%, #80a8f2 100%);
  box-shadow: 0 3px 10px rgba(99, 102, 241, 0.25);
  flex-shrink: 0;
}

.group-add-btn {
  border-color: rgba(var(--v-theme-on-surface), 0.16) !important;
}

.failed-count-badge {
  color: #ef4444;
}

.header-action-btn {
  transition: opacity 0.2s ease;
}

.header-action-btn:hover {
  opacity: 0.9 !important;
}

.pipeline-body {
  transition: max-height 0.3s ease;
  flex-grow: 1;
}

.pipeline-body.is-scrollable {
  max-height: 390px;
  overflow-y: auto;
}

/* ═══════════════════════════════════════
   LOGIC NODE CARDS (SCREEN ITEMS)
   ═══════════════════════════════════════ */

.logic-node-card {
  background: rgb(var(--v-theme-surface));
  border: 1px solid rgba(var(--v-theme-on-surface), 0.08);
  border-radius: 8px;
  padding: 10px 12px;
  margin-bottom: 8px;
  display: flex;
  flex-direction: column;
  transition: background-color 0.15s ease, border-color 0.15s ease;
}

.logic-node-card:hover {
  background: rgba(var(--v-theme-on-surface), 0.025);
  border-color: rgba(var(--v-theme-on-surface), 0.15);
}

.logic-node-card.is-compact {
  padding: 8px 10px;
  margin-bottom: 6px;
  border-radius: 8px;
}

.reveal-on-hover {
  opacity: 0.22;
  transition: opacity 0.15s ease;
}

.logic-node-card:hover .reveal-on-hover,
.logic-node-card:focus-within .reveal-on-hover {
  opacity: 0.9;
}

@media (pointer: coarse) {
  .reveal-on-hover {
    opacity: 0.85;
  }
}

.status-dot-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  font-weight: 600;
  color: rgba(var(--v-theme-on-surface), 0.72);
}

.status-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: #94a3b8;
  flex-shrink: 0;
}

.status-dot-pill.tone-success {
  color: #15803d;
}

.status-dot-pill.tone-success .status-dot {
  background: #16a34a;
}

.status-dot-pill.tone-warning {
  color: #b45309;
}

.status-dot-pill.tone-warning .status-dot {
  background: #d97706;
}

.status-dot-pill.tone-error {
  color: #dc2626;
}

.status-dot-pill.tone-error .status-dot {
  background: #dc2626;
}

.logic-node-card.is-compact .node-health-progress,
.logic-node-card.is-compact .node-sub-row,
.logic-node-card.is-compact .node-error-strip,
.logic-node-card.is-compact .type-chip-enhanced,
.logic-node-card.is-compact .node-meta-line {
  display: none;
}

.node-sub-row {
  padding-inline-start: 52px;
}

.logic-node-card.is-receiver-node .node-sub-row {
  padding-inline-start: 30px;
}

.node-receiver-date-pill {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 3px 9px;
  border-radius: 999px;
  font-size: 11px;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
  border: 1px solid rgba(var(--v-theme-on-surface), 0.1);
}

.node-receiver-date-pill.has-date {
  background: rgba(var(--v-theme-primary), 0.08);
  border-color: rgba(var(--v-theme-primary), 0.22);
  color: rgb(var(--v-theme-primary));
}

.node-receiver-date-pill.no-date {
  background: rgba(var(--v-theme-on-surface), 0.04);
  color: rgba(var(--v-theme-on-surface), 0.56);
}

.receiver-meta-chip {
  display: inline-flex;
  align-items: center;
  padding: 2px 8px;
  border-radius: 6px;
  font-size: 11px;
  font-weight: 600;
  background: rgba(var(--v-theme-on-surface), 0.05);
  color: rgba(var(--v-theme-on-surface), 0.72);
}

.node-error-strip {
  margin-inline-start: 52px;
  width: calc(100% - 52px) !important;
  background: rgba(239, 68, 68, 0.07);
  border: 1px solid rgba(239, 68, 68, 0.2);
  border-radius: 8px;
  line-height: 1.4;
}

.node-error-text {
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  word-break: break-word;
}

.logic-node-card.is-active {
  border-color: rgba(var(--v-theme-primary), 0.42);
  background: rgba(var(--v-theme-primary), 0.03);
}

.logic-node-card.is-success {
  border-color: rgba(var(--v-theme-on-surface), 0.08);
}

.logic-node-card.is-failed {
  border-inline-start: 3px solid rgb(var(--v-theme-error));
  background: rgba(239, 68, 68, 0.02);
}

.logic-node-card.is-partial {
  border-color: rgba(var(--v-theme-on-surface), 0.09);
}

.logic-node-card.is-new-updates {
  border-color: rgba(var(--v-theme-on-surface), 0.09);
}

.node-drag-handle {
  cursor: grab;
  width: 20px;
  padding: 2px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border-radius: 6px;
  flex-shrink: 0;
  transition: background 0.2s ease;
}

.node-drag-handle:hover {
  background: rgba(var(--v-theme-on-surface), 0.06);
}

.node-drag-handle:active {
  cursor: grabbing;
}

.node-id-tag {
  font-family: inherit;
  font-variant-numeric: tabular-nums;
  font-size: 11px;
  font-weight: 700;
  color: rgba(var(--v-theme-on-surface), 0.62);
  background: rgba(var(--v-theme-on-surface), 0.06);
  width: 22px;
  height: 22px;
  border-radius: 6px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.node-health-progress {
  opacity: 0.7;
  border-radius: 4px !important;
}

/* Type Chips */
.type-chip-enhanced {
  font-size: 11px !important;
  height: 22px !important;
  font-weight: 700;
  letter-spacing: 0 !important;
  border: 1px solid rgba(var(--v-theme-on-surface), 0.08) !important;
  padding: 0 9px !important;
}

.type-dot {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  margin-right: 4px;
  flex-shrink: 0;
}

.type-dot.upload {
  background: #8b5cf6;
}

.type-dot.request {
  background: #3b82f6;
}

/* Node Actions */
.node-action-btn {
  opacity: 0.85;
  transition: opacity 0.15s ease, background-color 0.15s ease !important;
  min-width: 30px !important;
  min-height: 30px !important;
}

.node-action-btn:hover {
  opacity: 1 !important;
}

.node-action-labeled {
  width: auto !important;
  padding-inline: 8px !important;
  font-weight: 600;
}

.node-menu-btn {
  width: 30px !important;
  height: 30px !important;
}

.node-meta-line {
  font-size: 11px;
  line-height: 1.3;
}

@media (pointer: coarse) {

  .node-action-btn,
  .node-menu-btn {
    min-width: 36px !important;
    min-height: 36px !important;
  }
}

.node-status-indicator {
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.spin-animation {
  animation: spin 1s linear infinite;
}

@keyframes spin {
  from {
    transform: rotate(0deg);
  }

  to {
    transform: rotate(360deg);
  }
}

/* ═══════════════════════════════════════
   SKELETON LOADING
   ═══════════════════════════════════════ */

.skeleton-pipeline-card {
  pointer-events: none;
}

.skeleton-bone {
  background: rgba(var(--v-theme-on-surface), 0.06);
  border-radius: 8px;
  position: relative;
  overflow: hidden;
}

.skeleton-bone::after {
  content: "";
  position: absolute;
  top: 0;
  left: -100%;
  width: 100%;
  height: 100%;
  background: linear-gradient(90deg,
      transparent 0%,
      rgba(var(--v-theme-on-surface), 0.06) 50%,
      transparent 100%);
  animation: skeleton-shimmer 1.6s ease-in-out infinite;
}

@keyframes skeleton-shimmer {
  0% {
    left: -100%;
  }

  100% {
    left: 100%;
  }
}

/* ═══════════════════════════════════════
   PIPELINE FOOTER
   ═══════════════════════════════════════ */

.pipeline-footer {
  border-top: 1px solid rgba(var(--v-theme-on-surface), 0.06);
}

/* ═══════════════════════════════════════
   EMPTY STATES
   ═══════════════════════════════════════ */

.empty-pipeline-state {
  padding: 48px 20px;
  text-align: center;
  border: 2px dashed rgba(var(--v-theme-on-surface), 0.08);
  border-radius: 16px;
  transition: border-color 0.3s ease;
}

.empty-pipeline-state:hover {
  border-color: rgba(var(--v-theme-on-surface), 0.15);
}

.empty-icon-container {
  width: 64px;
  height: 64px;
  border-radius: 20px;
  background: rgba(var(--v-theme-on-surface), 0.04);
  display: flex;
  align-items: center;
  justify-content: center;
  margin: 0 auto;
}

.no-pipelines-empty {
  background: rgba(var(--v-theme-on-surface), 0.02);
  border: 2px dashed rgba(var(--v-theme-on-surface), 0.06);
  border-radius: 28px;
  position: relative;
  overflow: hidden;
}

.empty-glow {
  position: absolute;
  top: 50%;
  left: 50%;
  transform: translate(-50%, -50%);
  width: 300px;
  height: 300px;
  background: radial-gradient(circle, rgba(99, 102, 241, 0.06) 0%, transparent 70%);
  pointer-events: none;
}

.empty-icon-float {
  display: inline-flex;
}

/* ═══════════════════════════════════════
   BUTTONS & INPUTS
   ═══════════════════════════════════════ */

.action-btn-premium {
  text-transform: none;
  font-weight: 700;
  letter-spacing: 0;
  border-radius: 8px;
  transition: background-color 0.15s ease, border-color 0.15s ease, opacity 0.15s ease;
}

.group-btn-primary {
  /* background: linear-gradient(135deg, #6366f1 0%, #4f46e5 100%) !important;
  color: white !important; */
  box-shadow: 0 4px 14px rgba(99, 163, 241, 0.3);
}

.group-btn-primary:hover {
  box-shadow: 0 6px 20px rgba(99, 163, 241, 0.3) !important;
}

.premium-input :deep(.v-field) {
  border-radius: 14px !important;
  background: rgba(var(--v-theme-on-surface), 0.03) !important;
}

.premium-input :deep(.v-field:hover) {
  background: rgba(var(--v-theme-on-surface), 0.05) !important;
}

/* ═══════════════════════════════════════
   SECTION DECOR
   ═══════════════════════════════════════ */

.section-accent {
  width: 4px;
  height: 40px;
  background: linear-gradient(to bottom, #5a8dee, rgba(99, 102, 241, 0.2));
  border-radius: 4px;
  /* background: linear-gradient(to bottom, #6366f1, rgba(99, 102, 241, 0.2)); */
}

.border-t-glass {
  border-top: 1px solid rgba(var(--v-theme-on-surface), 0.06);
}

.border-b-glass {
  border-bottom: 1px solid rgba(var(--v-theme-on-surface), 0.06);
}

/* ═══════════════════════════════════════
   DIALOGS
   ═══════════════════════════════════════ */

.premium-pulse-dialog {
  background: rgb(var(--v-theme-surface));
  border: 1px solid rgba(var(--v-theme-on-surface), 0.1);
  border-radius: 12px !important;
  box-shadow: 0 20px 50px rgba(0, 0, 0, 0.14);
}

.dialog-header-icon {
  width: 52px;
  height: 52px;
  border-radius: 16px;
  background: linear-gradient(135deg, #6366f1 0%, #818cf8 100%);
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 4px 14px rgba(99, 163, 241, 0.3);
}

.dialog-header-icon.error {
  background: linear-gradient(135deg, #ef4444 0%, #f87171 100%);
  box-shadow: 0 4px 14px rgba(239, 68, 68, 0.3);
}

.dialog-header-icon.primary {
  background: linear-gradient(135deg, #5a8dee 0%, #80a8f2 100%);
  box-shadow: 0 4px 14px rgba(99, 163, 241, 0.3);
}

.glass-list-premium {
  background: rgb(var(--v-theme-surface)) !important;
  border: 1px solid rgba(var(--v-theme-on-surface), 0.08);
  border-radius: 14px;
  box-shadow: 0 10px 30px rgba(0, 0, 0, 0.1);
}

/* ═══════════════════════════════════════
   SCROLLBAR
   ═══════════════════════════════════════ */

.custom-scrollbar::-webkit-scrollbar {
  width: 4px;
}

.custom-scrollbar::-webkit-scrollbar-track {
  background: transparent;
}

.custom-scrollbar::-webkit-scrollbar-thumb {
  background: rgba(var(--v-theme-on-surface), 0.12);
  border-radius: 10px;
}

.custom-scrollbar::-webkit-scrollbar-thumb:hover {
  background: rgba(var(--v-theme-on-surface), 0.2);
}

.confirm-target-box {
  background: rgba(var(--v-theme-primary), 0.06);
  border: 1px solid rgba(var(--v-theme-primary), 0.2);
  border-radius: 12px;
}

.error-pre-box {
  background: rgba(239, 68, 68, 0.06);
  border: 1px solid rgba(239, 68, 68, 0.22);
  border-radius: 10px;
  font-family: inherit;
  font-size: 12px;
  line-height: 1.5;
  white-space: pre-wrap;
  word-break: break-word;
  max-height: 260px;
  overflow-y: auto;
  user-select: text;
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

  .main-pulse-layout,
  .health-matrix-node,
  .pipeline-card-glass,
  .logic-node-card,
  .node-drag-handle,
  .metric-icon-box,
  .header-action-btn,
  .pipeline-body,
  .action-btn-premium,
  .spin-animation,
  .skeleton-bone::after {
    animation: none !important;
    transition: none !important;
  }
}
</style>
