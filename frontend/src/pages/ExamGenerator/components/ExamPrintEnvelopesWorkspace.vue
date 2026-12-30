<template>
  <div class="exam-envelopes-workspace">
    <!-- Unified Exam Identity + 4-Stage Workstation Cockpit -->
    <div class="merged-workstation-card mb-5">
      <!-- Top Exam Identity Strip -->
      <div class="workstation-hero-bar">
        <div class="hero-title-wrap">
          <back-to v-if="showBack" class="rounded-xl flex-shrink-0" @click="$emit('close')" />
          <div class="hero-icon-badge d-none d-sm-flex">
            <v-icon size="22" color="primary">mdi-printer-pos-outline</v-icon>
          </div>
          <div class="hero-title-copy">
            <h2 class="workstation-exam-title text-truncate">{{ exam?.title || 'ورشة الطباعة والمظاريف' }}</h2>
          </div>
        </div>

        <div class="d-flex align-center gap-2 flex-wrap">
          <small class="hero-meta-pill is-subject">
            <v-icon size="14">mdi-book-open-variant-outline</v-icon>
            {{ examSubjectLabel }}
          </small>
          <small class="hero-meta-pill" :class="exam?.is_approved ? 'is-approved' : 'is-draft'">
            <v-icon size="14">{{ exam?.is_approved ? 'mdi-check-decagram' : 'mdi-clock-outline' }}</v-icon>
            {{ exam?.is_approved ? `معتمد ومسكّن (${examStudentsCount} طالب)` : 'بانتظار الاعتماد' }}
          </small>
          <small class="hero-meta-pill is-models font-mono">
            <v-icon size="14">mdi-layers-outline</v-icon>
            {{ examVersionsCount }} نموذج
          </small>
        </div>
      </div>

      <!-- Integrated 4-Stage Sequential Stepper -->
      <div class="workflow-steps-grid">
        <div
          v-for="st in workflowSteps"
          :key="st.value"
          role="button"
          tabindex="0"
          class="workflow-step-card"
          :title="st.subtitle"
          :class="{
            'is-active': activeStep === st.value,
            'is-done': st.done && activeStep !== st.value,
          }"
          @click="switchWorkflowStep(st.value)"
          @keydown.enter.prevent="switchWorkflowStep(st.value)"
          @keydown.space.prevent="switchWorkflowStep(st.value)"
        >
          <div class="step-card-top">
            <div class="step-title-group">
              <span class="step-index-badge">
                <v-icon v-if="st.done && activeStep !== st.value" size="13">mdi-check</v-icon>
                <span v-else>{{ st.value }}</span>
              </span>
              <v-icon size="17" class="step-card-icon">{{ st.icon }}</v-icon>
              <h4 class="step-card-title">{{ st.label }}</h4>
            </div>
            <small v-if="st.badge" class="step-mini-badge font-mono">{{ st.badge }}</small>
          </div>
          <small class="step-card-subtitle">{{ st.subtitle }}</small>
        </div>
      </div>
    </div>

    <!-- Alert if exam not yet approved -->
    <v-alert v-if="exam && !exam.is_approved" type="warning" variant="tonal" class="rounded-xl mb-4" icon="mdi-alert-outline">
      <div class="font-weight-bold">الاختبار لا يزال مسوّدة غير معتمدة</div>
      <div class="text-caption">يجب اعتماد الاختبار وتسكين الطلاب أولاً قبل توليد المظاريف والطباعة الرسمية.</div>
    </v-alert>
    <v-alert v-if="governance?.lock_reason" :type="governance.is_immutable ? 'error' : 'info'" variant="tonal" density="compact" class="rounded-xl mb-4" :icon="governance.is_immutable ? 'mdi-lock-alert-outline' : 'mdi-shield-lock-outline'">
      <span class="text-body-2 font-weight-medium">{{ governance.lock_reason }}</span>
    </v-alert>

    <div v-if="activeStep === null && loading" class="rounded-2xl border bg-surface pa-4 mb-4 overflow-hidden">
      <v-skeleton-loader type="table-heading, table-row-divider@5" class="bg-transparent" />
    </div>

    <!-- STEP 1: DYNAMIC PRINT & ENVELOPE SETTINGS FOR THIS EXAM -->
    <div v-show="activeStep === 1">
      <div class="preset-step-shell">
        <div class="preset-section-body">
          <!-- Scope-Filtered Preset Selector (<auto-list> — No Wrapping Card Box) -->
          <v-row v-if="scopedProfiles.length" dense align="center">
            <auto-list
              v-model="selectedPresetId"
              name="LocalTextOption"
              :objects="presetProfileOptions"
              cols="6"
              label="قالب إعداد الطباعة والمظاريف"
              icon="printer-settings"
              :add="false"
              :clearable="false"
              :disabled="isSettingsLocked"
              @update:model-value="applyPresetProfile"
            />
            <v-col v-if="hasExamOverride && !isSettingsLocked" cols="auto" class="mb-4">
              <custom-btn
                type="cancel_filter"
                label="إعادة للافتراضي العام"
                variant="outlined"
                color="secondary"
                :loading="savingSettings"
                :click="resetToDefaultProfile"
              />
            </v-col>
          </v-row>

          <v-alert
            v-else
            type="info"
            variant="tonal"
            class="rounded-xl mb-2"
            icon="mdi-information-outline"
          >
            لا توجد قوالب إعدادات مطابقة لنطاق هذا الاختبار حالياً. يرجى إنشاء قالب من شاشة إعدادات الطباعة والمظاريف.
          </v-alert>

          <!-- Read-Only Summary of Selected Preset -->
          <div class="selected-preset-summary">
            <div class="selected-preset-header">
              <div class="d-flex align-center gap-2 flex-wrap">
                <v-icon size="18" color="primary">mdi-eye-check-outline</v-icon>
                <h5 class="selected-preset-title">
                  مواصفات الإعداد المختار (للقراءة فقط):
                  <span class="selected-preset-name">{{ selectedPresetName }}</span>
                </h5>
                <v-chip
                  v-if="selectedPresetProfile?.is_default"
                  size="x-small"
                  color="success"
                  variant="tonal"
                  class="font-weight-medium"
                >
                  افتراضي
                </v-chip>
                <v-chip
                  v-if="selectedPresetProfile?.scope_mode"
                  size="x-small"
                  color="info"
                  variant="tonal"
                  class="font-weight-medium"
                >
                  {{ selectedPresetProfile.scope_mode_display || selectedPresetProfile.scope_mode }}
                </v-chip>
              </div>
              <custom-btn
                type="show"
                :label="isSettingsLocked ? 'الإعداد مقفل بعد الطباعة' : 'اعتماد هذا الإعداد للاختبار'"
                :icon="isSettingsLocked ? 'mdi-lock-outline' : 'mdi-content-save-outline'"
                :variant="isSettingsLocked ? 'tonal' : 'outlined'"
                :color="isSettingsLocked ? 'secondary' : 'primary'"
                class="font-weight-bold"
                :loading="savingSettings"
                :disabled="isSettingsLocked || !selectedPresetId"
                :click="saveExamSettings"
              />
            </div>

            <div class="preset-specs-grid">
              <div
                v-for="spec in selectedPresetSpecs"
                :key="spec.label"
                class="preset-spec-cell"
              >
                <div class="preset-spec-icon">
                  <v-icon size="17" color="primary">{{ spec.icon }}</v-icon>
                </div>
                <div class="preset-spec-copy">
                  <small class="preset-spec-label">{{ spec.label }}</small>
                  <p class="preset-spec-value">{{ spec.value }}</p>
                </div>
              </div>
            </div>
          </div>

          <div class="preset-actions-footer">
            <custom-btn
              type="show"
              label="الانتقال لخطة المظاريف"
              icon="mdi-arrow-left"
              variant="flat"
              color="primary"
              class="font-weight-bold"
              :click="goToPlanStep"
            />
          </div>
        </div>
      </div>
    </div>

    <!-- ═══════════════════════════════════════════════════════ -->
    <!-- STEP 2: ENVELOPES PLAN & GENERATION                     -->
    <!-- ═══════════════════════════════════════════════════════ -->
    <div v-show="activeStep === 2">
      <!-- Sleek 5-Card Horizontal KPI Summary Row -->
      <div class="envelope-kpi-grid mb-4">
        <div class="envelope-kpi-card">
          <div class="kpi-icon-box kpi-primary">
            <v-icon size="20">mdi-package-variant-closed</v-icon>
          </div>
          <div>
            <div class="kpi-value text-primary">{{ summary.totalEnvelopes || 0 }}</div>
            <div class="kpi-label">إجمالي المظاريف</div>
          </div>
        </div>

        <div class="envelope-kpi-card">
          <div class="kpi-icon-box kpi-indigo">
            <v-icon size="20">mdi-office-building-marker-outline</v-icon>
          </div>
          <div>
            <div class="kpi-value text-indigo">{{ summary.totalCenters || 0 }}</div>
            <div class="kpi-label">المراكز الامتحانية</div>
          </div>
        </div>

        <div class="envelope-kpi-card">
          <div class="kpi-icon-box kpi-slate">
            <v-icon size="20">mdi-file-document-multiple-outline</v-icon>
          </div>
          <div>
            <div class="kpi-value text-high-emphasis">{{ summary.totalStudents || 0 }}</div>
            <div class="kpi-label">الأوراق الأساسية</div>
          </div>
        </div>

        <div class="envelope-kpi-card">
          <div class="kpi-icon-box kpi-teal">
            <v-icon size="20">mdi-plus-box-multiple-outline</v-icon>
          </div>
          <div>
            <div class="kpi-value text-teal-darken-1">{{ summary.totalReserveSheets || 0 }}</div>
            <div class="kpi-label">أوراق الاحتياط</div>
          </div>
        </div>

        <div class="envelope-kpi-card">
          <div class="kpi-icon-box kpi-amber">
            <v-icon size="20">mdi-pause-octagon-outline</v-icon>
          </div>
          <div>
            <div class="kpi-value text-amber-darken-3">{{ pauseCheckpointsCount }}</div>
            <div class="kpi-label">نقاط إيقاف الطباعة</div>
          </div>
        </div>
      </div>

      <!-- Unified Custom Data Table for Envelopes Plan (Centers Overview) -->
      <div class="main-card rounded-2xl overflow-hidden">
        <custom-data-table
          ref="planTable"
          :headers="planHeaders"
          :items="planTableItems"
          :getData="getPlanTableData"
          :customLoading="loading"
          :pagination="true"
          :numbering="true"
          :hasFilter="false"
          :search="true"
          :log="false"
          :restore="false"
          :showSelect="false"
          :actions="true"
          :editItem="false"
          :actionList="(item) => getPlanRowActionList(item)"
          class="bg-transparent"
        >
          <template #header-actions>
            <custom-btn
              type="add"
              :label="isRegenLocked ? (hasEnvelopes ? 'إعادة التوليد مقفلة بعد الطباعة' : 'توليد المظاريف مقفل') : (hasEnvelopes ? 'إعادة توليد واعتماد المظاريف' : 'اعتماد وتوليد المظاريف الآن')"
              :icon="isRegenLocked ? 'mdi-lock-outline' : 'mdi-package-variant-closed-plus'"
              :color="isRegenLocked ? 'secondary' : 'success'"
              class="font-weight-bold"
              :loading="generating"
              :disabled="!exam?.is_approved || isRegenLocked"
              :click="() => generateEnvelopes(false)"
            />
          </template>
          <template v-slot:item-slot="{ item, key, index }">
            <template v-if="key === 'numbering'">
              <div class="d-flex justify-center align-center">
                <span class="font-mono font-weight-bold text-caption text-medium-emphasis">{{ ((planPagination?.current_page || 1) - 1) * (planPagination?.page_size || 10) + (index ?? 0) + 1 }}</span>
              </div>
            </template>
            <template v-else-if="key === 'examCenterName'">
              <div>
                <div class="text-body-2">
                  <span class="font-weight-medium text-high-emphasis">{{ item.examCenterName }}</span>
                  <span v-if="item.examCenterCode" class="text-caption font-mono text-medium-emphasis ms-1">({{ item.examCenterCode }})</span>
                </div>
                <div class="text-caption text-medium-emphasis">
                  {{ item.governorateName }} / {{ item.directorateName }}
                  <span v-if="item.committees_summary?.length"> • {{ item.committees_summary.join('، ') }}</span>
                </div>
              </div>
            </template>
            <template v-else-if="key === 'envelopes_count'">
              <v-chip size="x-small" color="primary" variant="tonal" class="font-mono font-weight-medium">
                {{ item.envelopes_count || 1 }} مظروف
              </v-chip>
            </template>
            <template v-else-if="key === 'seat_range'">
              <span class="seat-range-inline font-mono font-weight-bold">
                <bdi dir="ltr">{{ item.seat_from }}</bdi>
                <v-icon size="13">mdi-arrow-left</v-icon>
                <bdi dir="ltr">{{ item.seat_to }}</bdi>
              </span>
            </template>
            <template v-else-if="key === 'total_sheets'">
              <span class="font-mono">
                <strong class="text-high-emphasis">{{ item.students_count }}</strong>
                <span class="text-teal-darken-1 font-weight-bold"> + {{ item.reserve_count }}</span>
                <span class="text-medium-emphasis"> = {{ item.total_sheets }}</span>
              </span>
            </template>
            <template v-else-if="key === 'pause_after_print'">
              <v-chip v-if="item.pause_after_print" size="x-small" color="warning" variant="tonal" class="font-weight-medium">
                <v-icon start size="12">mdi-pause-circle-outline</v-icon>
                إيقاف بعد المركز{{ item.pause_count > 1 ? ` (${item.pause_count})` : '' }}
              </v-chip>
              <span v-else class="text-caption text-medium-emphasis">متتالي بفاصل</span>
            </template>
            <template v-else-if="key === 'status'">
              <v-chip size="x-small" :color="envStatusColor(item.status)" variant="tonal" class="font-weight-medium">
                {{ item.status_display || 'مُخطّط' }}
              </v-chip>
            </template>
          </template>
        </custom-data-table>
      </div>

      <div v-if="summary.totalEnvelopes || envelopes.length" class="d-flex align-center justify-end mt-4">
        <custom-btn
          type="add"
          :label="`الانتقال لمرحلة الطباعة (${summary.totalCenters || envelopes.length} مركز • ${summary.totalEnvelopes || 0} مظروف)`"
          icon="mdi-arrow-left"
          color="primary"
          class="font-weight-bold"
          :click="() => switchWorkflowStep(3)"
        />
      </div>
    </div>

    <!-- ═══════════════════════════════════════════════════════ -->
    <!-- STEP 3: NATIONWIDE SCALABLE PRINTING & 3-TRACK TRACKING -->
    <!-- ═══════════════════════════════════════════════════════ -->
    <div v-show="activeStep === 3">
      <!-- Nationwide Cascading Geographic & Status Filters -->
      <filter-fields label="خيارات تصفية المراكز الامتحانية والمظاريف" class="main-card border-0 pa-4 rounded-2xl mb-4">
        <v-row dense class="align-center">
          <auto-list v-model="filterGovId" name="LocalTextOption" :objects="governorateFilterOptions" cols="3" label="المحافظة" icon="map-marker-radius-outline" :add="false" hide-details="auto" @update:model-value="onGovernorateFilterChange" />
          <auto-list v-model="filterDirId" name="LocalTextOption" :objects="directorateFilterOptions" cols="3" label="المديرية" icon="map-marker-outline" :add="false" hide-details="auto" @update:model-value="onDirectorateFilterChange" />
          <auto-list v-model="filterCenterId" name="LocalTextOption" :objects="centerFilterOptions" cols="3" label="المركز الامتحاني" icon="office-building-marker-outline" :add="false" hide-details="auto" @update:model-value="onCenterFilterChange" />
          <auto-list v-model="filterStatus" name="LocalTextOption" :objects="statusFilterOptions" cols="3" label="حالة الطباعة" icon="filter-variant" :add="false" hide-details="auto" @update:model-value="onStatusFilterChange" />
          <v-col cols="12" class="d-flex align-center justify-end gap-2 pt-2">
            <custom-btn type="filter" label="فلترة" color="primary" class="px-6" :click="applyStage3Filters" />
            <custom-btn type="cancel_filter" icon="filter-off" label="الغاء فلترة" variant="tonal" color="error" :disabled="!hasActiveStage3Filters" :click="resetStage3Filters" />
          </v-col>
        </v-row>
      </filter-fields>

      <!-- Focused Envelopes Drilldown Context Bar (only visible when filtered into Envelopes view) -->
      <div
        v-if="selectedCenterSummary"
        class="rounded-xl border border-primary bg-surface pa-3 mb-4 d-flex align-center justify-space-between flex-wrap gap-3"
      >
        <div class="d-flex align-center gap-2 flex-wrap">
          <v-icon color="primary" size="20">mdi-office-building-marker-outline</v-icon>
          <span class="text-body-2 font-weight-medium text-high-emphasis">
            مظاريف المركز: {{ selectedCenterSummary.name }}
            <span v-if="selectedCenterSummary.code" class="text-caption font-mono text-primary">({{ selectedCenterSummary.code }})</span>
          </span>
          <v-chip label size="small" color="primary" variant="tonal" class="font-mono">
            المظاريف: {{ selectedCenterSummary.total }}
          </v-chip>
          <v-chip label size="small" color="success" variant="tonal" class="font-mono">
            مكتمل / مختوم: {{ selectedCenterSummary.printed }}
          </v-chip>
          <v-chip label size="small" color="secondary" variant="tonal" class="font-mono">
            المتبقي: {{ selectedCenterSummary.remaining }}
          </v-chip>
        </div>
        <custom-btn
          type="show"
          label="العودة لعرض المراكز"
          icon="mdi-arrow-right"
          variant="outlined"
          color="secondary"
          :click="resetStage3Filters"
        />
      </div>
      <div
        v-else-if="stage3LoadedMode === 'envelopes'"
        class="rounded-xl border border-primary bg-surface pa-3 mb-4 d-flex align-center justify-space-between flex-wrap gap-3"
      >
        <div class="d-flex align-center gap-2 flex-wrap">
          <v-icon color="primary" size="20">mdi-package-variant-closed</v-icon>
          <span class="text-body-2 font-weight-medium text-high-emphasis">
            عرض المظاريف حسب الفلترة
          </span>
          <v-chip label size="small" color="primary" variant="tonal" class="font-mono">
            {{ stage3Pagination?.count || stage3Envelopes.length }} مظروف
          </v-chip>
        </div>
        <custom-btn
          type="show"
          label="العودة لعرض المراكز"
          icon="mdi-arrow-right"
          variant="outlined"
          color="secondary"
          :click="resetStage3Filters"
        />
      </div>

      <!-- ONE Single Nationwide Server-Paginated Unified Custom Data Table (Centers by default -> Envelopes when filtered) -->
      <div class="main-card rounded-2xl overflow-hidden">
        <custom-data-table
          ref="stage3Table"
          :headers="stage3Headers"
          :items="stage3TableItems"
          :getData="fetchStage3Envelopes"
          :customLoading="stage3Loading"
          :pagination="true"
          :numbering="true"
          :hasFilter="false"
          :search="true"
          :log="false"
          :restore="false"
          :showSelect="false"
          :actions="true"
          :editItem="false"
          :actionList="(item) => getStage3RowActionList(item)"
          class="bg-transparent"
        >
          <template #header-actions>
            <ActivePrintJobsStrip ref="activeJobsStripRef" :exam-id="exam?.id" @open-job="openExistingDirectPrintJob" />
            <Stage3PrintActionsMenu
              :scope-label="activeScopeLabel"
              :disabled="!(summary.totalEnvelopes || stage3Envelopes.length)"
              :show-center-manifest="Boolean(filterCenterId)"
              @direct-print="openFilteredDirectPrint"
              @guided-print="startGuidedPrint"
              @print-covers="() => printFilteredEnvelopeLabels('A3_COVER')"
              @print-answer-envelopes="() => printFilteredEnvelopeLabels('ANSWER_ENV')"
              @print-center-manifest="printSelectedCenterManifest"
            />
          </template>
          <template v-slot:item-slot="{ item, key, index }">
            <template v-if="key === 'numbering'">
              <div class="d-flex justify-center align-center">
                <span class="font-mono font-weight-bold text-caption text-medium-emphasis">{{ ((stage3Pagination?.current_page || 1) - 1) * (stage3Pagination?.page_size || 10) + (index ?? 0) + 1 }}</span>
              </div>
            </template>

            <template v-else-if="key === 'envelope_code'">
              <button
                type="button"
                class="envelope-code-link font-mono font-weight-black text-primary"
                title="اضغط لاستعراض طلاب المظروف"
                @click="inspectEnvelopeStudents(item)"
              >
                {{ item.envelope_code }}
              </button>
              <div v-if="item.pause_after_print" class="text-caption text-amber-darken-3 font-weight-medium" style="font-size: 0.68rem !important;">
                <v-icon size="11" color="amber-darken-3">mdi-pause-circle-outline</v-icon>
                نقطة توقف
              </div>
            </template>

            <template v-else-if="key === 'examCenterName'">
              <div>
                <div class="text-body-2 text-high-emphasis">
                  <span class="font-weight-medium">{{ item.examCenterName }}</span>
                  <span v-if="item.examCenterCode" class="text-caption font-mono text-medium-emphasis ms-1">({{ item.examCenterCode }})</span>
                </div>
                <div class="text-caption text-medium-emphasis">
                  {{ item.governorateName }} / {{ item.directorateName }}
                  <span v-if="item.committees_summary?.length"> • {{ item.committees_summary.join('، ') }}</span>
                </div>
              </div>
            </template>

            <template v-else-if="key === 'envelopes_count'">
              <v-chip size="x-small" color="primary" variant="tonal" class="font-mono font-weight-medium">
                {{ item.envelopes_count || 1 }} مظروف
              </v-chip>
            </template>

            <template v-else-if="key === 'envelope_number'">
              <span class="font-mono font-weight-bold">{{ item.envelope_number }} / {{ item.total_envelopes_in_center }}</span>
            </template>

            <template v-else-if="key === 'seat_range'">
              <span class="seat-range-inline font-mono font-weight-bold">
                <bdi dir="ltr">{{ item.seat_from }}</bdi>
                <v-icon size="13">mdi-arrow-left</v-icon>
                <bdi dir="ltr">{{ item.seat_to }}</bdi>
              </span>
            </template>

            <template v-else-if="key === 'total_sheets'">
              <span class="font-mono">
                <strong class="text-high-emphasis">{{ item.students_count }}</strong>
                <span class="text-teal-darken-1 font-weight-bold"> + {{ item.reserve_count }}</span>
                <span class="text-medium-emphasis"> = {{ item.total_sheets }}</span>
              </span>
            </template>

            <template v-else-if="key === 'center_tracks'">
              <div class="d-flex align-center justify-center gap-1 flex-wrap">
                <span class="track-pill is-static font-mono" :class="item.questions_printed ? 'is-done' : 'is-pending'">
                  <v-icon size="13">{{ item.questions_printed ? 'mdi-check-circle' : 'mdi-file-document-outline' }}</v-icon>
                  أسئلة {{ item.questions_printed_count || 0 }}/{{ item.envelopes_count || 1 }}
                </span>
                <span class="track-pill is-static font-mono" :class="item.omr_printed ? 'is-done' : 'is-pending'">
                  <v-icon size="13">{{ item.omr_printed ? 'mdi-check-circle' : 'mdi-checkbox-marked-circle-outline' }}</v-icon>
                  OMR {{ item.omr_printed_count || 0 }}/{{ item.envelopes_count || 1 }}
                </span>
                <span class="track-pill is-static font-mono" :class="item.label_printed ? 'is-done' : 'is-pending'">
                  <v-icon size="13">{{ item.label_printed ? 'mdi-check-circle' : 'mdi-file-document-outline' }}</v-icon>
                  غلاف {{ item.label_printed_count || 0 }}/{{ item.envelopes_count || 1 }}
                </span>
              </div>
            </template>

            <!-- Interactive 3-Track Verification Pills (Click any pill to print/confirm that track!) -->
            <template v-else-if="key === 'tracks'">
              <div class="d-flex align-center justify-center gap-1 flex-wrap">
                <button
                  type="button"
                  class="track-pill"
                  :class="item.questions_printed ? 'is-done' : 'is-pending'"
                  title="طباعة وتوثيق أوراق الأسئلة لهذا المظروف"
                  @click="openPacketDialog(item, 'questions')"
                >
                  <v-icon size="13">{{ item.questions_printed ? 'mdi-check-circle' : 'mdi-file-document-outline' }}</v-icon>
                  أسئلة
                </button>
                <button
                  type="button"
                  class="track-pill"
                  :class="item.omr_printed ? 'is-done' : 'is-pending'"
                  title="طباعة وتوثيق أوراق التظليل (OMR) لهذا المظروف"
                  @click="openPacketDialog(item, 'omr_sheets')"
                >
                  <v-icon size="13">{{ item.omr_printed ? 'mdi-check-circle' : 'mdi-checkbox-marked-circle-outline' }}</v-icon>
                  OMR
                </button>
                <button
                  type="button"
                  class="track-pill"
                  :class="item.label_printed ? 'is-done' : 'is-pending'"
                  title="طباعة وتوثيق غلاف المظروف (A3) أو مظروف الإجابة"
                  @click="printOneLabelAndConfirm(item)"
                >
                  <v-icon size="13">{{ item.label_printed ? 'mdi-check-circle' : 'mdi-file-document-outline' }}</v-icon>
                  غلاف A3
                </button>
              </div>
            </template>

            <template v-else-if="key === 'status'">
              <v-chip size="x-small" :color="envStatusColor(item.status)" variant="tonal" class="font-weight-medium">
                {{ item.status_display }}
              </v-chip>
            </template>
          </template>
        </custom-data-table>
      </div>
    </div>

    <!-- ═══════════════════════════════════════════════════════ -->
    <!-- STEP 4: REPRINT AUDIT LOG & DAMAGED SHEET REPRINT       -->
    <!-- ═══════════════════════════════════════════════════════ -->
    <div v-show="activeStep === 4">
      <div class="d-flex align-center justify-space-between mb-3 flex-wrap gap-2">
        <div class="text-subtitle-1 font-weight-black d-flex align-center gap-2">
          <v-icon color="warning" size="20">mdi-shield-alert-outline</v-icon>
          سجل الرقابة وإعادة طباعة الأوراق التالفة ({{ reprintLogs.length }})
        </div>
        <custom-btn
          type="add"
          label="تسجيل وإعادة طباعة ورقة / مظروف تالف"
          icon="mdi-printer-alert"
          color="warning"
          class="font-weight-bold"
          :disabled="!(summary.totalEnvelopes || stage3Envelopes.length || envelopes.length)"
          :click="() => openReprintDialog(null)"
        />
      </div>

      <div class="main-card rounded-2xl overflow-hidden">
        <custom-data-table
          :headers="reprintHeaders"
          :items="reprintTableItems"
          :getData="getReprintTableData"
          :hasFilter="false"
          :log="false"
          :restore="false"
          :showSelect="false"
          :actions="false"
          class="bg-transparent"
        >
          <template v-slot:item-slot="{ item, key, index }">
            <template v-if="key === 'numbering'">
              <span class="font-mono text-caption text-medium-emphasis">{{ index + 1 }}</span>
            </template>
            <template v-else-if="key === 'envelope_code'">
              <span class="font-mono font-weight-bold text-primary">{{ item.envelope_code }}</span>
            </template>
            <template v-else-if="key === 'seat_number'">
              <span class="font-mono font-weight-bold">{{ item.seat_number }}</span>
              <span v-if="item.student_name && item.student_name !== '-'" class="text-caption text-medium-emphasis ms-1">({{ item.student_name }})</span>
            </template>
            <template v-else-if="key === 'reason_display'">
              <v-chip size="x-small" color="warning" variant="tonal" class="font-weight-medium">{{ item.reason_display }}</v-chip>
            </template>
            <template v-else-if="key === 'created_at'">
              <span class="text-caption font-mono">{{ (item.created_at || '').slice(0, 16).replace('T', ' ') }}</span>
            </template>
            <template v-else>{{ item[key] || '—' }}</template>
          </template>
        </custom-data-table>
      </div>
    </div>

    <!-- ═══════════════════════════════════════════════════════ -->
    <!-- DIALOG: PER-ENVELOPE PACKET PRINT (QUESTIONS & OMR)     -->
    <!-- ═══════════════════════════════════════════════════════ -->
    <EnvelopePacketPrintDialog
      v-model="packetDialogOpen"
      :exam="exam"
      :envelope="packetEnvelope"
      :packet-type="packetType"
      :sheet-order="settingsForm.sheet_order"
      :default-question-layout="settingsForm.question_paper_layout === 'a4' ? 'a4' : 'a3'"
      :default-omr-layout="settingsForm.omr_sheet_size === 'A4' ? 'full_a4' : 'compact_a5'"
      @track-confirmed="onPacketTrackConfirmed"
      @request-reprint="onPacketRequestReprint"
      @open-direct-print="onOpenDirectPrintFromPacket"
    />

    <DirectCenterPrintDialog
      ref="directPrintDialogRef"
      v-model="directPrintDialogOpen"
      :exam="examWithGovernance"
      :job-scope="directPrintScope"
      :center-item="directPrintCenterItem"
      :envelope="directPrintEnvelope"
      :scope-filters="directPrintFilters"
      :initial-track="directPrintInitialTrack"
      :initial-job-id="directPrintInitialJobId"
      @open-printers="printersDialogOpen = true"
      @job-updated="onDirectJobUpdated"
      @job-confirmed="onDirectJobConfirmed"
    />

    <PrinterDevicesDialog
      v-model="printersDialogOpen"
      @printers-updated="() => $refs.directPrintDialogRef?.reloadPrinters?.()"
    />

    <confirm-dialog v-model="forceRegenConfirm" type="warning" color="warning" title="تأكيد إعادة توليد المظاريف" message="توجد مظاريف قيد التجهيز لم تُؤكّد طباعتها بعد. هل تريد إعادة توليد المظاريف بشكل إجباري؟" text_right="نعم، أعد التوليد" text_left="إلغاء" :confirmBtn="() => generateEnvelopes(true)" />

    <!-- DIALOG: OFFICIAL MINISTERIAL LABELS, SEPARATORS & CENTER MANIFEST -->
    <EnvelopeOfficialDocsDialog
      v-model="officialDocsDialog"
      :mode="officialDocsMode"
      :envelopes="officialDocsEnvelopes"
      :meta="printMeta"
      :label-size="officialDocsLabelSizeOverride || 'A3_COVER'"
      :include-separators="settingsForm.include_separator_sheet"
      :is-reprint="officialDocsIsReprint"
      :center-name="officialDocsCenterName"
      :center-code="officialDocsCenterCode"
      @label-confirmed="onOfficialLabelConfirmed"
    />

    <!-- DIALOG: GUIDED SEQUENTIAL PRINTING & PACKAGING WORKFLOW -->
    <CustomDialog
      v-model="guidedPrintDialog"
      width="880"
      height="76vh"
      :title="`الطباعة المتتابعة للمظاريف${currentGuidedEnvelope ? ' — ' + currentGuidedEnvelope.envelope_code : ''}`"
      :subTitle="currentGuidedEnvelope ? `${currentGuidedEnvelope.examCenterName || ''} • المظروف ${guidedIndex + 1} من ${guidedList.length}` : 'سير الطباعة والتغليف خطوة بخطوة'"
    >
      <div v-if="currentGuidedEnvelope" class="guided-shell pa-2">
        <!-- 1. Calm 4-Cell Envelope & Center Overview -->
        <div class="guided-overview-grid mb-4">
          <div class="guided-stat-card">
            <span class="guided-stat-label">تسلسل المظروف بالمركز</span>
            <strong class="guided-stat-value font-mono">
              {{ currentGuidedEnvelope.envelope_number }} <span class="guided-stat-sub">/ {{ currentGuidedEnvelope.total_envelopes_in_center }}</span>
            </strong>
          </div>

          <div class="guided-stat-card">
            <span class="guided-stat-label">نطاق أرقام الجلوس</span>
            <strong class="guided-stat-value seat-range-inline font-mono">
              <bdi dir="ltr">{{ currentGuidedEnvelope.seat_from }}</bdi>
              <v-icon size="13">mdi-arrow-left</v-icon>
              <bdi dir="ltr">{{ currentGuidedEnvelope.seat_to }}</bdi>
            </strong>
          </div>

          <div class="guided-stat-card">
            <span class="guided-stat-label">إجمالي الأوراق</span>
            <strong class="guided-stat-value font-mono">
              {{ currentGuidedEnvelope.total_sheets }} ورقة
              <span class="guided-stat-sub">({{ currentGuidedEnvelope.students_count }} + {{ currentGuidedEnvelope.reserve_count }} احتياط)</span>
            </strong>
          </div>

          <div class="guided-stat-card">
            <span class="guided-stat-label">إنجاز المركز</span>
            <strong class="guided-stat-value font-mono">
              {{ guidedCenterStats.printed }} <span class="guided-stat-sub">/ {{ guidedCenterStats.total }} مكتمل</span>
            </strong>
          </div>
        </div>

        <!-- 2. Clear Sequential 3-Track Print Steps -->
        <div class="guided-steps-box mb-4">
          <div class="guided-section-head">
            <span class="font-weight-bold text-body-2">خطوات طباعة المظروف</span>
            <span class="text-caption text-medium-emphasis">اتبع الترتيب التالي ثم اعتمد التغليف</span>
          </div>

          <div class="guided-step-row" :class="{ 'is-complete': currentGuidedEnvelope.questions_printed }">
            <div class="guided-step-info">
              <span class="guided-step-num font-mono" :class="{ 'is-complete': currentGuidedEnvelope.questions_printed }">
                <v-icon v-if="currentGuidedEnvelope.questions_printed" size="15">mdi-check</v-icon>
                <span v-else>1</span>
              </span>
              <div>
                <div class="guided-step-title">أوراق الأسئلة</div>
                <div class="guided-step-desc">معاينة وطباعة نماذج أسئلة طلاب هذا المظروف</div>
              </div>
            </div>
            <div class="guided-step-actions">
              <v-chip
                size="x-small"
                :color="currentGuidedEnvelope.questions_printed ? 'success' : 'secondary'"
                variant="tonal"
                class="guided-status-chip font-weight-medium"
              >
                {{ currentGuidedEnvelope.questions_printed ? 'تمت الطباعة' : 'بانتظار الطباعة' }}
              </v-chip>
              <custom-btn
                type="show"
                width="145"
                :label="currentGuidedEnvelope.questions_printed ? 'إعادة الطباعة' : 'طباعة الأسئلة'"
                icon="mdi-printer-outline"
                :color="currentGuidedEnvelope.questions_printed ? 'success' : 'primary'"
                :variant="currentGuidedEnvelope.questions_printed ? 'tonal' : 'flat'"
                :click="() => openPacketDialog(currentGuidedEnvelope, 'questions')"
              />
            </div>
          </div>

          <div class="guided-step-row" :class="{ 'is-complete': currentGuidedEnvelope.omr_printed }">
            <div class="guided-step-info">
              <span class="guided-step-num font-mono" :class="{ 'is-complete': currentGuidedEnvelope.omr_printed }">
                <v-icon v-if="currentGuidedEnvelope.omr_printed" size="15">mdi-check</v-icon>
                <span v-else>2</span>
              </span>
              <div>
                <div class="guided-step-title">أوراق التظليل (OMR)</div>
                <div class="guided-step-desc">طباعة أوراق الإجابة بالباركود وبيانات طلاب المظروف</div>
              </div>
            </div>
            <div class="guided-step-actions">
              <v-chip
                size="x-small"
                :color="currentGuidedEnvelope.omr_printed ? 'success' : 'secondary'"
                variant="tonal"
                class="guided-status-chip font-weight-medium"
              >
                {{ currentGuidedEnvelope.omr_printed ? 'تمت الطباعة' : 'بانتظار الطباعة' }}
              </v-chip>
              <custom-btn
                type="show"
                width="145"
                :label="currentGuidedEnvelope.omr_printed ? 'إعادة الطباعة' : 'طباعة OMR'"
                icon="mdi-checkbox-marked-circle-outline"
                :color="currentGuidedEnvelope.omr_printed ? 'success' : 'primary'"
                :variant="currentGuidedEnvelope.omr_printed ? 'tonal' : 'flat'"
                :click="() => openPacketDialog(currentGuidedEnvelope, 'omr_sheets')"
              />
            </div>
          </div>

          <div class="guided-step-row" :class="{ 'is-complete': currentGuidedEnvelope.label_printed }">
            <div class="guided-step-info">
              <span class="guided-step-num font-mono" :class="{ 'is-complete': currentGuidedEnvelope.label_printed }">
                <v-icon v-if="currentGuidedEnvelope.label_printed" size="15">mdi-check</v-icon>
                <span v-else>3</span>
              </span>
              <div>
                <div class="guided-step-title">غلاف المظروف الرسمي (A3)</div>
                <div class="guided-step-desc">طباعة وتوثيق الغلاف الخارجي ورمز QR الخاص بالمظروف</div>
              </div>
            </div>
            <div class="guided-step-actions">
              <v-chip
                size="x-small"
                :color="currentGuidedEnvelope.label_printed ? 'success' : 'secondary'"
                variant="tonal"
                class="guided-status-chip font-weight-medium"
              >
                {{ currentGuidedEnvelope.label_printed ? 'تمت الطباعة' : 'بانتظار الطباعة' }}
              </v-chip>
              <custom-btn
                type="show"
                width="145"
                :label="currentGuidedEnvelope.label_printed ? 'إعادة الطباعة' : 'طباعة الغلاف'"
                icon="mdi-file-document-outline"
                :color="currentGuidedEnvelope.label_printed ? 'success' : 'primary'"
                :variant="currentGuidedEnvelope.label_printed ? 'tonal' : 'flat'"
                :click="() => printOneLabelAndConfirm(currentGuidedEnvelope)"
              />
            </div>
          </div>
        </div>

        <!-- 3. Final Verification & Seal Strip -->
        <div
          class="guided-seal-strip"
          :class="{ 'is-sealed': currentGuidedEnvelope.status === 'verified_sealed' }"
        >
          <div class="d-flex align-center gap-3">
            <div class="guided-seal-icon" :class="{ 'is-sealed': currentGuidedEnvelope.status === 'verified_sealed' }">
              <v-icon size="20">{{ currentGuidedEnvelope.status === 'verified_sealed' ? 'mdi-seal' : 'mdi-shield-check-outline' }}</v-icon>
            </div>
            <div>
              <div class="guided-step-title">4. المراجعة النهائية واعتماد التغليف والختم</div>
              <div class="guided-step-desc">
                يُفعّل الاعتماد بعد اكتمال طباعة المسارات الثلاثة ومطابقة محتوى المظروف
              </div>
            </div>
          </div>
          <custom-btn
            type="show"
            :label="currentGuidedEnvelope.status === 'verified_sealed' ? 'تم التغليف والختم ✓' : 'اعتماد التغليف والختم'"
            icon="mdi-check-decagram-outline"
            :color="currentGuidedEnvelope.status === 'verified_sealed' ? 'success' : 'primary'"
            :variant="currentGuidedEnvelope.status === 'verified_sealed' ? 'tonal' : 'flat'"
            :disabled="currentGuidedEnvelope.status === 'verified_sealed' || !(currentGuidedEnvelope.questions_printed && currentGuidedEnvelope.omr_printed && currentGuidedEnvelope.label_printed)"
            :click="() => confirmSealed(currentGuidedEnvelope)"
          />
        </div>

        <!-- Subtle Pause Checkpoint Note -->
        <div v-if="currentGuidedEnvelope.pause_after_print" class="guided-pause-note mt-3">
          <v-icon size="16" color="secondary">mdi-pause-circle-outline</v-icon>
          <span><strong>نقطة توقف:</strong> {{ currentGuidedEnvelope.pause_reason }}</span>
        </div>
      </div>

      <template #actions>
        <div class="d-flex align-center justify-space-between w-100 flex-wrap gap-2">
          <div class="d-flex align-center gap-2">
            <custom-btn
              type="show"
              label="إيقاف وإغلاق"
              variant="outlined"
              color="secondary"
              :click="() => guidedPrintDialog = false"
            />
            <custom-btn
              type="prev"
              label="المظروف السابق"
              variant="tonal"
              color="secondary"
              :disabled="guidedIndex <= 0"
              :click="prevGuidedPrint"
            />
          </div>

          <custom-btn
            v-if="guidedIndex + 1 < guidedList.length"
            type="add"
            :label="`المظروف التالي (${guidedIndex + 2} / ${guidedList.length})`"
            icon="mdi-arrow-left"
            color="primary"
            class="font-weight-bold"
            :click="advanceGuidedPrint"
          />
          <custom-btn
            v-else
            type="add"
            label="إنهاء القائمة"
            icon="mdi-check-all"
            color="success"
            class="font-weight-bold"
            :click="() => guidedPrintDialog = false"
          />
        </div>
      </template>
    </CustomDialog>

    <!-- DIALOG: INSPECT ENVELOPE STUDENTS -->
    <CustomDialog
      v-model="studentsDialog"
      width="1120"
      height="70vh"
      :title="`محتويات المظروف ${inspectedEnvelope?.envelope_code || ''}`"
      :subTitle="inspectedStudentsSubTitle"
    >
      <div class="d-flex align-center justify-space-between flex-wrap gap-2 mb-3">
        <div class="d-flex align-center gap-2">
          <v-chip size="small" color="primary" variant="tonal" class="font-weight-medium font-mono">
            <span class="seat-range-inline">
              <span>نطاق الجلوس:</span>
              <bdi dir="ltr">{{ inspectedEnvelope?.seat_from }}</bdi>
              <v-icon size="13">mdi-arrow-left</v-icon>
              <bdi dir="ltr">{{ inspectedEnvelope?.seat_to }}</bdi>
            </span>
          </v-chip>
          <v-chip size="small" color="info" variant="tonal" class="font-weight-medium font-mono">
            احتياط: +{{ inspectedEnvelope?.reserve_count || 0 }}
          </v-chip>
        </div>
        <custom-btn
          type="show"
          :label="inspectedSheetOrder === 'descending' ? 'عرض بالترتيب التصاعدي' : 'عرض بالترتيب العكسي'"
          icon="mdi-sort-variant"
          variant="tonal"
          color="secondary"
          :loading="inspectedLoading"
          :click="toggleInspectedOrder"
        />
      </div>

      <custom-data-table
        ref="inspectedStudentsTable"
        :key="`inspected-${inspectedEnvelope?.id || 0}-${inspectedOpenSeq}`"
        :headers="inspectedStudentsHeaders"
        :items="inspectedStudentsTableItems"
        :getData="fetchInspectedStudents"
        :customLoading="inspectedLoading"
        :pagination="true"
        :numbering="true"
        :hasFilter="false"
        :log="false"
        :restore="false"
        :showSelect="false"
        :actions="false"
        class="bg-transparent"
      >
        <template v-slot:item-slot="{ item, key, index }">
          <template v-if="key === 'numbering'">
            <div class="d-flex justify-center align-center">
              <span class="font-mono font-weight-bold text-caption text-medium-emphasis">{{ ((inspectedPagination?.current_page || 1) - 1) * (inspectedPagination?.page_size || 10) + (index ?? 0) + 1 }}</span>
            </div>
          </template>
          <template v-else-if="key === 'envelope_serial'">
            <span class="font-mono font-weight-black text-primary">{{ item.envelope_serial }}</span>
          </template>
          <template v-else-if="key === 'seatNumber'">
            <span class="font-mono font-weight-bold">{{ item.seatNumber }}</span>
          </template>
          <template v-else-if="key === 'versionCode'">
            <span class="font-mono font-weight-bold text-teal-darken-1">{{ item.versionCode }}</span>
          </template>
          <template v-else>{{ item[key] }}</template>
        </template>
      </custom-data-table>

      <template #actions>
        <custom-btn label="إغلاق" variant="outlined" color="secondary" :click="() => studentsDialog = false" />
      </template>
    </CustomDialog>

    <!-- DIALOG: LOG & PRINT DAMAGED REPRINT -->
    <CustomDialog
      v-model="reprintDialog"
      width="560"
      title="إعادة طباعة تالف / مفقود (موثّق أمنياً)"
      subTitle="تسجيل السبب في سجل الرقابة مع إمكانية طباعة النسخة البديلة"
    >
      <v-row dense class="pt-1">
        <auto-list
          v-model="reprintForm.envelope_id"
          name="LocalTextOption"
          :objects="envelopeSelectOptions"
          cols="12"
          label="المظروف المعني"
          icon="package-variant-closed"
          :add="false"
        />
        <auto-list
          v-model="reprintForm.document_type"
          name="LocalTextOption"
          :objects="reprintDocTypeOptions"
          cols="6"
          label="نوع الوثيقة"
          icon="file-document-outline"
          :add="false"
        />
        <auto-list
          v-model="reprintForm.reason"
          name="LocalTextOption"
          :objects="reprintReasonOptions"
          cols="6"
          label="سبب إعادة الطباعة"
          icon="alert-circle-outline"
          :add="false"
        />
        <v-col cols="12">
          <v-textarea
            v-model="reprintForm.notes"
            label="ملاحظات وتفاصيل (رقم الجلوس إن كانت ورقة فردية)"
            rows="2"
            :maxlength="1000"
            :counter="1000"
            :rules="[$max_length(1000)]"
            variant="outlined"
            density="compact"
            hide-details="auto"
          />
        </v-col>
      </v-row>
      <template #actions>
        <custom-btn label="إلغاء" variant="outlined" color="secondary" :click="() => reprintDialog = false" />
        <custom-btn
          type="add"
          label="توثيق وإعادة الطباعة"
          icon="mdi-printer-alert"
          color="warning"
          class="font-weight-bold"
          :loading="reprintSaving"
          :click="submitReprint"
        />
      </template>
    </CustomDialog>
  </div>
</template>

<script>
import { examsService } from '@/services/examsService'
import EnvelopePacketPrintDialog from './EnvelopePacketPrintDialog.vue'
import EnvelopeOfficialDocsDialog from './EnvelopeOfficialDocsDialog.vue'
import DirectCenterPrintDialog from './DirectCenterPrintDialog.vue'
import ActivePrintJobsStrip from './ActivePrintJobsStrip.vue'
import Stage3PrintActionsMenu from './Stage3PrintActionsMenu.vue'
import PrinterDevicesDialog from './print_settings/PrinterDevicesDialog.vue'

export default {
  name: 'ExamPrintEnvelopesWorkspace',

  components: { EnvelopePacketPrintDialog, EnvelopeOfficialDocsDialog, DirectCenterPrintDialog, ActivePrintJobsStrip, Stage3PrintActionsMenu, PrinterDevicesDialog },

  props: {
    exam: { type: Object, required: true },
    showBack: { type: Boolean, default: false },
  },

  emits: ['close', 'open-questions-print', 'open-omr-print', 'envelopes-updated'],

  data() {
    return {
      loading: true,
      stage3Loading: false,
      savingSettings: false,
      generating: false,
      activeStep: null,
      hasExamOverride: false,
      availableProfiles: [],
      selectedPresetId: null,
      settingsForm: {
        packing_strategy: 'fixed_capacity',
        envelope_capacity: 110,
        center_boundary_mode: 'pause_at_each_center',
        envelope_cover_timing: 'after_each_envelope',
        remainder_policy: 'separate_envelope',
        remainder_merge_threshold: 10,
        reserve_mode: 'none',
        reserve_value: 0,
        reserve_counted_inside_capacity: false,
        envelope_numbering_mode: 'per_center',
        sheet_order: 'ascending',
        question_paper_layout: 'a3',
        omr_sheet_size: 'A4',
        include_envelope_label: true,
        envelope_label_size: 'A3_COVER',
        include_separator_sheet: true,
        include_center_manifest: true,
        header_line_1: 'الجمهورية اليمنية',
        header_line_2: 'وزارة التربية والتعليم والبحث العلمي',
        header_line_3: 'اللجنة العليا للاختبارات — لجنة المطبعة السرية المركزية',
      },
      summary: {}, governance: {}, printStatus: null,
      geoFacets: { governorates: [], directorates: [], centers: [] },
      // Step 2 server-paginated state (Centers Overview)
      envelopes: [],
      planPagination: { count: 0, num_pages: 1, current_page: 1, page_size: 10 },
      // Step 3 nationwide server-paginated & filtered state (Centers by default -> Envelopes when filtered)
      stage3Envelopes: [],
      stage3LoadedMode: 'centers',
      stage3ShowEnvelopes: false,
      stage3Pagination: { count: 0, num_pages: 1, current_page: 1, page_size: 10 },
      reprintEnvelopePool: [],
      filterGovId: null,
      filterDirId: null,
      filterCenterId: null,
      filterStatus: 'all',
      filterSearch: '',
      // Step 4 reprints
      reprintLogs: [],
      // Packet Print & Direct Print Dialogs
      packetDialogOpen: false,
      packetEnvelope: null,
      packetType: 'omr_sheets',
      directPrintDialogOpen: false,
      printersDialogOpen: false,
      forceRegenConfirm: false,
      directPrintScope: 'exam_center',
      directPrintCenterItem: null,
      directPrintEnvelope: null,
      directPrintFilters: {},
      directPrintInitialTrack: 'questions',
      directPrintInitialJobId: null,
      // Official Ministerial Documents Dialog (Labels, Separators, Center Manifest)
      officialDocsDialog: false,
      officialDocsMode: 'single_label',
      officialDocsLabelSizeOverride: '',
      officialDocsEnvelopes: [],
      officialDocsIsReprint: false,
      officialDocsCenterName: '',
      officialDocsCenterCode: '',
      // Guided Pause Checkpoint Dialog
      guidedPrintDialog: false,
      guidedList: [],
      guidedIndex: 0,
      // Inspect Students Dialog (server-paginated)
      studentsDialog: false,
      inspectedLoading: false,
      inspectedEnvelope: null,
      inspectedSheetOrder: 'ascending',
      inspectedStudents: [],
      inspectedPagination: { count: 0, num_pages: 1, current_page: 1, page_size: 10 },
      inspectedSearch: '',
      inspectedOpenSeq: 0,
      inspectedRequestSeq: 0,
      // Reprint Dialog
      reprintDialog: false,
      reprintSaving: false,
      reprintForm: {
        envelope_id: null,
        document_type: 'omr_sheet',
        reason: 'damaged',
        notes: '',
        copies_count: 1,
      },
      // Unified auto-list option arrays ({ text, value })
      packingStrategyOptions: [
        { text: 'سعة ثابتة لكل مظروف داخل المركز', value: 'fixed_capacity' },
        { text: 'مظروف مستقل لكل لجنة', value: 'by_committee' },
        { text: 'حسب اللجنة مع التقسيم عند تجاوز السعة', value: 'hybrid' },
      ],
      centerBoundaryOptions: [
        { text: 'إيقاف الطباعة عند نهاية كل مركز', value: 'pause_at_each_center' },
        { text: 'إيقاف الطباعة عند نهاية كل مظروف', value: 'pause_at_each_envelope' },
        { text: 'إيقاف الطباعة عند نهاية كل مديرية', value: 'pause_at_each_directorate' },
        { text: 'طباعة متتالية مع ورقة فاصلة', value: 'continuous_with_separator' },
      ],
      coverTimingOptions: [
        { text: 'بعد نهاية كل مظروف', value: 'after_each_envelope' },
        { text: 'قبل بداية كل مظروف', value: 'before_each_envelope' },
        { text: 'في ملف ملصقات مستقل', value: 'separate_file' },
        { text: 'غلاف داخل التدفق + ملف مستقل', value: 'both' },
      ],
      remainderOptions: [
        { text: 'مظروف مستقل للباقي', value: 'separate_envelope' },
        { text: 'دمج الباقي الصغير مع السابق', value: 'merge_if_small' },
        { text: 'تقسيم متوازن بين مظاريف المركز', value: 'balanced_split' },
      ],
      sheetOrderOptions: [
        { text: 'تصاعدي (1 ← نهاية المظروف — طابعة عادية)', value: 'ascending' },
        { text: 'عكسي (نهاية المظروف ← 1 — طابعة Face-Up)', value: 'descending' },
      ],
      reserveModeOptions: [
        { text: 'بدون احتياط (0)', value: 'none' },
        { text: 'عدد ثابت لكل مظروف', value: 'fixed_per_envelope' },
        { text: 'نسبة مئوية (%)', value: 'percent_per_envelope' },
        { text: 'عدد ثابت لكل مركز', value: 'fixed_per_center' },
      ],
      questionLayoutOptions: [
        { text: 'A3 عريض (عمودين)', value: 'a3' },
        { text: 'A4 عمودين', value: 'a4_two_col' },
        { text: 'A4 قياسي', value: 'a4' },
      ],
      omrSizeOptions: [
        { text: 'A4 أفقي (الافتراضي)', value: 'A4' },
        { text: 'A5 أفقي', value: 'A5' },
      ],
      statusFilterOptions: [
        { text: 'جميع الحالات', value: 'all' },
        { text: 'عرض جميع المظاريف', value: 'all_envelopes' },
        { text: 'غير مكتمل (ناقص مسار)', value: 'incomplete' },
        { text: 'مُخطّط وجاهز للطباعة', value: 'planned' },
        { text: 'قيد الطباعة (مسار جزئي)', value: 'printing' },
        { text: 'مطبوع بالكامل (3/3)', value: 'printed' },
        { text: 'مُغلف ومختوم', value: 'verified_sealed' },
      ],
      reprintDocTypeOptions: [
        { text: 'ورقة إجابة (OMR)', value: 'omr_sheet' },
        { text: 'ورقة أسئلة', value: 'question_paper' },
        { text: 'ملصق مظروف', value: 'envelope_label' },
        { text: 'مظروف كامل', value: 'full_envelope' },
      ],
      reprintReasonOptions: [
        { text: 'انحشار ورق في الطابعة', value: 'paper_jam' },
        { text: 'تلطخ حبر أو ضعف جودة', value: 'ink_smudge' },
        { text: 'تلف أو تمزق أثناء التغليف', value: 'damaged' },
        { text: 'نقص ورقة عند الجرد', value: 'missing' },
        { text: 'تحديث بيانات طالب أو مركز', value: 'data_correction' },
        { text: 'سبب آخر', value: 'other' },
      ],
      // Unified custom-data-table headers
      planHeaders: [
        { title: 'المركز الامتحاني / اللجان', key: 'examCenterName', sortable: false },
        { title: 'عدد المظاريف', key: 'envelopes_count', align: 'center', sortable: false },
        { title: 'نطاق الجلوس', key: 'seat_range', align: 'center', sortable: false },
        { title: 'الأوراق (أساسي + احتياط)', key: 'total_sheets', align: 'center', sortable: false },
        { title: 'نقطة التوقف', key: 'pause_after_print', align: 'center', sortable: false },
        { title: 'الحالة', key: 'status', align: 'center', sortable: false },
      ],
      stage3CenterHeaders: [
        { title: 'المركز الامتحاني / المحافظة', key: 'examCenterName', sortable: false },
        { title: 'المظاريف', key: 'envelopes_count', align: 'center', sortable: false },
        { title: 'نطاق الجلوس', key: 'seat_range', align: 'center', sortable: false },
        { title: 'الأوراق', key: 'total_sheets', align: 'center', sortable: false },
        { title: 'تقدم طباعة المركز (أسئلة / OMR / ليبل)', key: 'center_tracks', align: 'center', sortable: false },
        { title: 'الحالة', key: 'status', align: 'center', sortable: false },
      ],
      stage3EnvelopeHeaders: [
        { title: 'رمز المظروف', key: 'envelope_code', sortable: false },
        { title: 'المركز الامتحاني / المحافظة', key: 'examCenterName', sortable: false },
        { title: 'المظروف', key: 'envelope_number', align: 'center', sortable: false },
        { title: 'نطاق الجلوس', key: 'seat_range', align: 'center', sortable: false },
        { title: 'الأوراق', key: 'total_sheets', align: 'center', sortable: false },
        { title: 'مسارات الطباعة (أسئلة / OMR / ليبل)', key: 'tracks', align: 'center', sortable: false },
        { title: 'الحالة', key: 'status', align: 'center', sortable: false },
      ],
      reprintHeaders: [
        { title: 'المظروف', key: 'envelope_code', sortable: false },
        { title: 'رقم الجلوس / الطالب', key: 'seat_number', sortable: false },
        { title: 'الوثيقة', key: 'document_type_display', sortable: false },
        { title: 'السبب', key: 'reason_display', align: 'center', sortable: false },
        { title: 'ملاحظة', key: 'notes', sortable: false },
        { title: 'الموظف', key: 'reprinted_by', sortable: false },
        { title: 'التاريخ', key: 'created_at', align: 'center', sortable: false },
      ],
      inspectedStudentsHeaders: [
        { title: 'تسلسلي المظروف', key: 'envelope_serial', align: 'center', sortable: false },
        { title: 'تسلسلي عام', key: 'global_serial', align: 'center', sortable: false },
        { title: 'رقم الجلوس', key: 'seatNumber', align: 'center', sortable: false },
        { title: 'اسم الطالب', key: 'studentName', sortable: false },
        { title: 'النموذج', key: 'versionCode', align: 'center', sortable: false },
        { title: 'اللجنة', key: 'committeeName', sortable: false },
        { title: 'المدرسة', key: 'schoolName', sortable: false },
      ],
    }
  },

  computed: {
    scopedProfiles() {
      const examScope = this.exam?.creation_mode || 'bank_generated'
      return (this.availableProfiles || []).filter(p => {
        const sc = p.scope_mode || 'all'
        return sc === 'all' || sc === examScope
      })
    },

    presetProfileOptions() {
      return this.scopedProfiles.map(p => ({
        text: `${p.name}${p.is_default ? ' (افتراضي)' : ''}`,
        value: p.id,
      }))
    },

    selectedPresetProfile() {
      if (!this.selectedPresetId) return null
      return this.scopedProfiles.find(p => Number(p.id) === Number(this.selectedPresetId)) || null
    },

    selectedPresetName() {
      return this.selectedPresetProfile?.name || this.settingsForm?.name || 'الإعداد الافتراضي'
    },

    selectedPresetSpecs() {
      const p = this.selectedPresetProfile || this.settingsForm || {}
      const reserveModeText = p.reserve_mode_display || this.findOptionLabel(this.reserveModeOptions, p.reserve_mode)
      const reserveSummary =
        p.reserve_mode === 'none'
          ? reserveModeText
          : `${reserveModeText} (${p.reserve_value || 0}${p.reserve_mode === 'percent_per_envelope' ? '%' : ' ورقة'})`

      return [
        {
          label: 'معيار تقسيم المظاريف',
          value: p.packing_strategy_display || this.findOptionLabel(this.packingStrategyOptions, p.packing_strategy),
          icon: 'mdi-package-variant-closed',
        },
        {
          label: 'سعة المظروف',
          value: `${p.envelope_capacity || 110} ورقة`,
          icon: 'mdi-counter',
        },
        {
          label: 'نمط التوقف في الطباعة',
          value: p.center_boundary_mode_display || this.boundaryLabel(p.center_boundary_mode),
          icon: 'mdi-pause-circle-outline',
        },
        {
          label: 'سياسة بقايا المظروف الأخير',
          value: p.remainder_policy_display || this.findOptionLabel(this.remainderOptions, p.remainder_policy),
          icon: 'mdi-scale-balance',
        },
        {
          label: 'ترتيب خروج الأوراق',
          value: p.sheet_order_display || this.findOptionLabel(this.sheetOrderOptions, p.sheet_order),
          icon: 'mdi-sort-variant',
        },
        {
          label: 'أوراق الاحتياط',
          value: reserveSummary,
          icon: 'mdi-plus-box-multiple-outline',
        },
        {
          label: 'مقاس ورقة الأسئلة',
          value: p.question_paper_layout_display || this.findOptionLabel(this.questionLayoutOptions, p.question_paper_layout),
          icon: 'mdi-file-document-outline',
        },
        {
          label: 'مقاس ورقة التظليل (OMR)',
          value: p.omr_sheet_size || 'A5',
          icon: 'mdi-crop-landscape',
        },
        {
          label: 'فواصل المراكز',
          value: p.include_separator_sheet ? 'مفعّلة (ورقة فاصلة بين المراكز)' : 'غير مفعّلة',
          icon: 'mdi-file-delimited-outline',
        },
      ]
    },

    governorateFilterOptions() {
      return [
        { text: 'جميع المحافظات', value: null },
        ...(this.geoFacets.governorates || []).map(g => ({ text: g.name, value: g.id })),
      ]
    },

    directorateFilterOptions() {
      let list = this.geoFacets.directorates || []
      if (this.filterGovId) {
        list = list.filter(d => d.governorate_id === this.filterGovId)
      }
      return [
        { text: 'جميع المديريات', value: null },
        ...list.map(d => ({ text: d.name, value: d.id })),
      ]
    },

    centerFilterOptions() {
      let list = this.geoFacets.centers || []
      if (this.filterGovId) {
        list = list.filter(c => c.governorate_id === this.filterGovId)
      }
      if (this.filterDirId) {
        list = list.filter(c => c.directorate_id === this.filterDirId)
      }
      return [
        { text: 'جميع المراكز الامتحانية', value: null },
        ...list.map(c => ({ text: c.code ? `${c.name} (${c.code})` : c.name, value: c.id })),
      ]
    },

    hasActiveStage3Filters() {
      return Boolean(this.filterGovId || this.filterDirId || this.filterCenterId || (this.filterStatus && this.filterStatus !== 'all') || (this.filterSearch && this.filterSearch.trim()))
    },

    desiredStage3ViewMode() {
      return (this.stage3ShowEnvelopes || this.filterStatus === 'all_envelopes') ? 'envelopes' : 'centers'
    },

    envelopeSelectOptions() {
      const merged = new Map()
      const pool = [...(this.reprintEnvelopePool || []), ...(this.stage3Envelopes || [])]
      for (const e of pool) {
        if (e?.id && !e.is_center_row && typeof e.id === 'number' && !merged.has(e.id)) {
          merged.set(e.id, { text: `${e.envelope_code} — ${e.examCenterName}`, value: e.id })
        }
      }
      return Array.from(merged.values())
    },

    examSubjectLabel() {
      return this.exam?.subjectName || this.exam?.subject_name || 'عام'
    },

    examStudentsCount() {
      return this.exam?.studentsCount ?? this.exam?.students_count ?? this.summary?.totalStudents ?? 0
    },

    examVersionsCount() {
      return this.exam?.versionsCount ?? this.exam?.versions_count ?? (this.exam?.versionsList || this.exam?.versions || []).length
    },

    workflowSteps() {
      const envCount = Number(this.summary?.totalEnvelopes || this.envelopes.length || 0)
      const hasEnvs = envCount > 0
      const printedCount = Number(this.summary?.printedEnvelopes || 0)
      const centersCount = Number(this.summary?.totalCenters || 0)
      const reprintsCount = Number(this.summary?.reprintsCount ?? this.reprintLogs.length ?? 0)

      return [
        {
          value: 1,
          label: 'إعدادات الطباعة والمظاريف',
          subtitle: `سعة ${this.settingsForm.envelope_capacity || 110} ورقة • ${this.hasExamOverride ? 'إعداد مخصّص' : 'الافتراضي'}`,
          icon: 'mdi-tune-variant',
          badge: `${this.settingsForm.envelope_capacity || 110}/مظروف`,
          done: true,
        },
        {
          value: 2,
          label: 'خطة وتوزيع المظاريف',
          subtitle: hasEnvs ? `${envCount} مظروف على ${centersCount} مركز` : 'معاينة واعتماد التوزيع',
          icon: 'mdi-package-variant-closed',
          badge: hasEnvs ? `${envCount} مظروف` : 'بانتظار التوليد',
          done: hasEnvs,
        },
        {
          value: 3,
          label: 'الطباعة والملصقات والتوقف',
          subtitle: hasEnvs ? `مكتمل ${printedCount} من ${envCount} مظروف` : 'أسئلة + OMR + ملصقات QR',
          icon: 'mdi-printer-pos-outline',
          badge: hasEnvs ? `${printedCount}/${envCount}` : null,
          done: hasEnvs && printedCount === envCount,
        },
        {
          value: 4,
          label: 'سجل التالف وإعادة الطباعة',
          subtitle: reprintsCount ? `${reprintsCount} عملية موثّقة أمنياً` : 'لا توجد أوراق تالفة مسجلة',
          icon: 'mdi-shield-alert-outline',
          badge: reprintsCount ? `${reprintsCount}` : null,
          done: false,
        },
      ]
    },

    planTableItems() {
      return {
        results: this.envelopes || [],
        pagination: this.planPagination,
      }
    },

    stage3Headers() {
      const list = this.stage3LoadedMode === 'centers'
        ? this.stage3CenterHeaders
        : this.stage3EnvelopeHeaders
      return list.map(h => ({ ...h }))
    },

    stage3TableItems() {
      return {
        results: this.stage3Envelopes || [],
        pagination: this.stage3Pagination,
      }
    },

    reprintTableItems() {
      const rows = this.reprintLogs || []
      return {
        results: rows,
        pagination: { count: rows.length, num_pages: 1, current_page: 1, page_size: Math.max(10, rows.length) },
      }
    },

    inspectedStudentsTableItems() {
      return {
        results: this.inspectedStudents || [],
        pagination: this.inspectedPagination,
      }
    },

    inspectedStudentsSubTitle() {
      const center = this.inspectedEnvelope?.examCenterName || ''
      const orderLabel = this.inspectedSheetOrder === 'descending' ? 'عكسي (للآلات السريعة)' : 'تصاعدي'
      const matchingCount = Number(
        this.inspectedPagination?.count ?? this.inspectedEnvelope?.students_count ?? this.inspectedStudents.length ?? 0
      )
      const totalEnvCount = this.inspectedEnvelope?.students_count
      const countText = (this.inspectedSearch && totalEnvCount != null && matchingCount !== Number(totalEnvCount))
        ? `${matchingCount} من ${totalEnvCount} طالب`
        : `${matchingCount} طالب`
      return `${center} — الترتيب: ${orderLabel} — ${countText}`
    },

    pauseCheckpointsCount() {
      return Number(this.summary?.pauseCheckpointsCount ?? 0)
    },

    activeScopeLabel() {
      if (this.filterCenterId) return 'للمركز'
      if (this.filterDirId) return 'للمديرية'
      if (this.filterGovId) return 'للمحافظة'
      return '(الكل)'
    },

    currentGuidedEnvelope() {
      return this.guidedList[this.guidedIndex] || null
    },

    guidedCenterStats() {
      const cur = this.currentGuidedEnvelope
      if (!cur) return { total: 0, printed: 0, remaining: 0 }
      const centerKey = this.getSiteFilterKey(cur) || cur.examCenterName
      const allKnown = (this.guidedList || []).filter(e => !e.is_center_row)
      const sameCenter = allKnown.filter(
        e => (this.getSiteFilterKey(e) || e.examCenterName) === centerKey,
      )
      const total = Math.max(Number(cur.total_envelopes_in_center || 0), sameCenter.length)
      const printed = sameCenter.filter(
        e => e.status === 'printed' || e.status === 'verified_sealed' || (e.questions_printed && e.omr_printed && e.label_printed),
      ).length
      const remaining = Math.max(0, total - printed)
      return { total, printed, remaining }
    },

    selectedCenterSummary() {
      if (!this.filterCenterId || this.stage3LoadedMode !== 'envelopes') return null
      const meta = (this.geoFacets.centers || []).find(c => String(c.id) === String(this.filterCenterId))
      const rows = (this.stage3Envelopes || []).filter(e => !e.is_center_row)
      const firstRow = rows[0] || null
      const total = Math.max(
        Number(this.stage3Pagination?.count || 0),
        Number(firstRow?.total_envelopes_in_center || 0),
        rows.length,
      )
      const printed = rows.filter(
        e => e.status === 'printed' || e.status === 'verified_sealed' || (e.questions_printed && e.omr_printed && e.label_printed),
      ).length
      return {
        id: this.filterCenterId,
        name: meta?.name || firstRow?.examCenterName || 'المركز المحدد',
        code: meta?.code || firstRow?.examCenterCode || '',
        total,
        printed,
        remaining: Math.max(0, total - printed),
      }
    },

    examWithGovernance() { return this.exam ? { ...this.exam, print_status: this.printStatus || this.exam.print_status } : this.exam },
    hasEnvelopes() { return Number(this.summary?.totalEnvelopes || this.envelopes.length || 0) > 0 },
    isSettingsLocked() {
      return (
        this.governance?.can_change_print_settings === false
        || Boolean(this.governance?.is_immutable)
        || Boolean(this.governance?.is_running)
        || Number(this.summary?.printedEnvelopes || 0) > 0
        || Number(this.summary?.printingEnvelopes || 0) > 0
        || Number(this.summary?.questionsPrintedEnvelopes || 0) > 0
        || Number(this.summary?.omrPrintedEnvelopes || 0) > 0
        || Number(this.summary?.labelPrintedEnvelopes || 0) > 0
      )
    },
    isRegenLocked() {
      if (!this.hasEnvelopes) {
        return this.governance?.can_generate_envelopes === false || Boolean(this.governance?.is_immutable)
      }
      return this.governance?.can_regenerate_envelopes === false || Number(this.summary?.printedEnvelopes || 0) > 0
    },
    printMeta() {
      return {
        examTitle: this.exam?.title || '',
        subjectName: this.exam?.subjectName || this.exam?.subject_name || '',
        classTrackName: this.exam?.classTrackName || '',
        yearName: this.exam?.yearName || this.exam?.year_name || '',
        headerLine1: this.settingsForm.header_line_1,
        headerLine2: this.settingsForm.header_line_2,
        headerLine3: this.settingsForm.header_line_3,
      }
    },
  },

  watch: {
    'exam.id': {
      immediate: true,
      handler(newId) {
        if (newId) this.loadAll()
      },
    },
  },

  methods: {
    getPlanRowActionList(item) {
      if (!item?.id) return []
      return [
        { title_ar: 'عرض المظاريف للطباعة', title_en: 'View Center Envelopes For Print', click: () => this.openCenterEnvelopes(item) },
      ]
    },

    getStage3RowActionList(item) {
      if (!item?.id) return []
      if (item.is_center_row) {
        const centerReprint = Number(item.printed_envelopes_count || 0) > 0 || ['printed', 'verified_sealed', 'dispatched'].includes(item.status)
        const lockedCenter = Boolean(this.governance?.is_immutable) || Number(item.post_receipt_envelopes_count || 0) > 0
        return [
          ...(!lockedCenter ? [{ title_ar: centerReprint ? `إعادة طباعة المركز بالكامل (بسبب موثّق • ${item.total_sheets || 0} ورقة)` : `طباعة المركز بالكامل — مباشر / PDF سريع (${item.total_sheets || 0} ورقة)`, title_en: 'Direct Print Full Center', click: () => this.openCenterDirectPrint(item, 'questions') }] : []),
          { title_ar: `عرض مظاريف المركز (${item.envelopes_count || 1})`, title_en: 'View Center Envelopes', click: () => this.openCenterEnvelopes(item) },
          { title_ar: 'طباعة أغلفة أسئلة المركز (A3)', title_en: 'Print Center Question Covers', click: () => this.printCenterLabels(item, 'A3_COVER') },
          { title_ar: 'طباعة مظاريف إجابة المركز', title_en: 'Print Center Answer Envelopes', click: () => this.printCenterLabels(item, 'ANSWER_ENV') },
          { title_ar: 'الطباعة المتتابعة للمركز', title_en: 'Guided Print Center', click: () => this.startGuidedPrintForCenter(item) },
          { title_ar: 'كشف تسليم المركز', title_en: 'Center Manifest', click: () => this.printCenterManifestForEnvelope(item) },
        ]
      }
      const list = [
        { title_ar: 'إرسال مباشر للطابعة / PDF سريع (XObject)', title_en: 'Direct Print Envelope', click: () => this.openEnvelopeDirectPrint(item, 'questions') },
        { title_ar: `طباعة أوراق الأسئلة للمظروف${item.questions_printed ? ' ✓' : ''}`, title_en: 'Print Questions', click: () => this.openPacketDialog(item, 'questions') },
        { title_ar: `طباعة أوراق OMR للمظروف${item.omr_printed ? ' ✓' : ''}`, title_en: 'Print OMR', click: () => this.openPacketDialog(item, 'omr_sheets') },
        { title_ar: `طباعة ليبل المظروف وتأكيده${item.label_printed ? ' ✓' : ''}`, title_en: 'Print Label', click: () => this.printOneLabelAndConfirm(item) },
        { title_ar: `استعراض طلاب المظروف (${item.students_count || 0})`, title_en: 'Inspect Students', click: () => this.inspectEnvelopeStudents(item) },
        { title_ar: 'كشف تسليم المركز', title_en: 'Center Manifest', click: () => this.printCenterManifestForEnvelope(item) },
      ]
      if (!['verified_sealed', 'dispatched', 'received_for_grading', 'scanning', 'scanned', 'grading', 'graded', 'grading_approved'].includes(item.status)) {
        list.push({ title_ar: 'اعتماد التغليف والختم', title_en: 'Mark Sealed', click: () => this.confirmSealed(item) })
      }
      list.push({ title_ar: 'إعادة طباعة تالف / مفقود', title_en: 'Log Reprint', click: () => this.openReprintDialog(item) })
      return list
    },

    switchWorkflowStep(stepNum) {
      this.activeStep = stepNum
      if (stepNum === 2 && this.exam?.id && (this.summary?.totalEnvelopes || 0) > 0) {
        this.getPlanTableData({ params: { page: this.planPagination.current_page || 1, page_size: this.planPagination.page_size || 10 } })
      } else if (stepNum === 3 && this.exam?.id && (this.summary?.totalEnvelopes || 0) > 0) {
        this.fetchStage3Envelopes({ params: { page: this.stage3Pagination.current_page || 1, page_size: this.stage3Pagination.page_size || 10 } })
      }
    },

    async getPlanTableData(tableArg = null) {
      if (!this.exam?.id) return this.planTableItems
      const p = tableArg?.params || {}
      const page = p.page || this.planPagination.current_page || 1
      const pageSize = p.page_size || p.perPage || this.planPagination.page_size || 10
      const search = (p.search || '').trim()
      if (this.loading && !search && Number(page) === 1) return this.planTableItems
      try {
        const res = await examsService.getExamEnvelopes(this.exam.id, {
          page,
          page_size: pageSize,
          hasPagination: true,
          view_mode: 'centers',
          ...(search ? { search } : {}),
        })
        if (res?.success) {
          this.envelopes = res.results || res.centers || []
          if (res.pagination) this.planPagination = res.pagination
          if (res.summary) this.summary = res.summary
          if (res.governance) { this.governance = res.governance; this.printStatus = res.printStatus || null }
          if (res.filters) this.geoFacets = res.filters
        }
      } catch (err) {
        console.error('Failed paginating plan centers:', err)
      }
      return this.planTableItems
    },

    async fetchStage3Envelopes(tableArg = null) {
      if (!this.exam?.id) return this.stage3TableItems
      const p = tableArg?.params || {}
      if (Object.prototype.hasOwnProperty.call(p, 'search')) {
        this.filterSearch = (p.search || '').trim()
      } else if (this.$refs.stage3Table?.params && Object.prototype.hasOwnProperty.call(this.$refs.stage3Table.params, 'search')) {
        this.filterSearch = (this.$refs.stage3Table.params.search || '').trim()
      }

      const viewMode = this.desiredStage3ViewMode
      const modeChanged = viewMode !== this.stage3LoadedMode
      if (modeChanged) {
        this.stage3Envelopes = []
      }

      let page = p.page || this.stage3Pagination.current_page || 1
      if (this.loading && !this.hasActiveStage3Filters && !this.filterSearch && Number(page) === 1) {
        return this.stage3TableItems
      }
      if (modeChanged) {
        page = 1
        if (this.$refs.stage3Table?.params) {
          this.$refs.stage3Table.params.page = 1
        }
      }
      const pageSize = p.page_size || p.perPage || this.stage3Pagination.page_size || 10

      this.stage3Loading = true
      try {
        const query = {
          page,
          page_size: pageSize,
          hasPagination: true,
          view_mode: viewMode,
        }
        if (this.filterGovId) query.governorate_id = this.filterGovId
        if (this.filterDirId) query.directorate_id = this.filterDirId
        if (this.filterCenterId) query.exam_center_id = this.filterCenterId
        if (this.filterStatus && this.filterStatus !== 'all' && this.filterStatus !== 'all_envelopes') {
          query.status = this.filterStatus
        }
        if (this.filterSearch && this.filterSearch.trim()) query.search = this.filterSearch.trim()

        const res = await examsService.getExamEnvelopes(this.exam.id, query)
        if (res?.success) {
          const rows = res.results || (viewMode === 'centers' ? res.centers : res.envelopes) || []
          this.stage3LoadedMode = res.viewMode || viewMode
          this.stage3Envelopes = rows
          if (this.stage3LoadedMode === 'envelopes' && rows.length) {
            this.reprintEnvelopePool = rows
          }
          if (res.pagination) {
            this.stage3Pagination = res.pagination
            if (
              this.$refs.stage3Table?.params &&
              res.pagination.current_page &&
              this.$refs.stage3Table.params.page !== res.pagination.current_page
            ) {
              this.$refs.stage3Table.params.page = res.pagination.current_page
            }
          }
          if (res.summary) this.summary = res.summary
          if (res.governance) { this.governance = res.governance; this.printStatus = res.printStatus || null }
          if (res.filters) this.geoFacets = res.filters
          if (res.reprintLogs) this.reprintLogs = res.reprintLogs
        }
      } catch (err) {
        console.error('Failed loading Stage 3 rows:', err)
      } finally {
        this.stage3Loading = false
      }
      return this.stage3TableItems
    },

    onGovernorateFilterChange() { this.filterDirId = null; this.filterCenterId = null; this.stage3ShowEnvelopes = false },
    onDirectorateFilterChange() { this.filterCenterId = null; this.stage3ShowEnvelopes = false },
    onCenterFilterChange() { this.stage3ShowEnvelopes = false },
    onStatusFilterChange() { this.stage3ShowEnvelopes = this.filterStatus === 'all_envelopes' },

    applyStage3Filters() {
      this.stage3Pagination = { ...this.stage3Pagination, current_page: 1 }
      if (this.$refs.stage3Table?.params) this.$refs.stage3Table.params.page = 1
      this.fetchStage3Envelopes({ params: { page: 1, page_size: this.stage3Pagination.page_size || 10, search: this.filterSearch } })
    },

    resetStage3Filters() {
      this.filterGovId = null
      this.filterDirId = null
      this.filterCenterId = null
      this.filterStatus = 'all'
      this.filterSearch = ''
      this.stage3ShowEnvelopes = false
      if (this.$refs.stage3Table?.params) {
        this.$refs.stage3Table.params.search = ''
        this.$refs.stage3Table.params.page = 1
      }
      this.applyStage3Filters()
    },

    getSiteFilterKey(item) {
      if (!item) return null
      if (item.site_key !== undefined && item.site_key !== null) return item.site_key
      if (item.exam_center_id) return item.exam_center_id
      if (item.organization_id) return `org:${item.organization_id}`
      return null
    },

    openCenterEnvelopes(item) {
      const siteKey = this.getSiteFilterKey(item)
      this.filterGovId = item?.governorate_id || null
      this.filterDirId = item?.directorate_id || null
      this.filterCenterId = siteKey
      this.filterStatus = siteKey ? 'all' : 'all_envelopes'
      this.filterSearch = ''
      this.stage3ShowEnvelopes = true
      if (this.$refs.stage3Table?.params) {
        this.$refs.stage3Table.params.search = ''
        this.$refs.stage3Table.params.page = 1
      }
      this.activeStep = 3
      this.applyStage3Filters()
    },

    async getReprintTableData() {
      return this.reprintTableItems
    },

    findOptionLabel(options, value, fallback = '—') {
      const found = (options || []).find(o => o.value === value)
      return found?.text || value || fallback
    },

    formatQuestionLayoutShort(layout) {
      if (layout === 'a3') return 'A3'
      if (layout === 'a4_two_col') return 'A4 عمودين'
      if (layout === 'a4') return 'A4'
      return (layout || 'A3').toUpperCase()
    },

    boundaryLabel(mode) {
      const m = {
        pause_at_each_center: 'إيقاف عند نهاية كل مركز امتحاني',
        pause_at_each_envelope: 'إيقاف عند نهاية كل مظروف',
        pause_at_each_directorate: 'إيقاف عند نهاية كل مديرية',
        continuous_with_separator: 'طباعة متتالية مع ورقة فاصلة',
      }
      return m[mode] || mode
    },

    envStatusColor(st) {
      return { planned: 'primary', printing: 'warning', printed: 'success', verified_sealed: 'info', dispatched: 'primary' }[st] || 'secondary'
    },

    syncEnvelopeInLists(updatedEnv) {
      if (!updatedEnv?.id) return
      const updateArr = (arr) => {
        const idx = arr.findIndex(e => e.id === updatedEnv.id)
        if (idx >= 0) arr.splice(idx, 1, updatedEnv)
      }
      updateArr(this.reprintEnvelopePool)
      if (this.stage3LoadedMode === 'envelopes') {
        updateArr(this.stage3Envelopes)
      }
      updateArr(this.guidedList)
      if (this.packetEnvelope?.id === updatedEnv.id) {
        this.packetEnvelope = updatedEnv
      }
      if (this.inspectedEnvelope?.id === updatedEnv.id) {
        this.inspectedEnvelope = updatedEnv
      }
      updateArr(this.officialDocsEnvelopes)
    },

    async refreshSummaryOnly() {
      if (!this.exam?.id) return
      const viewMode = this.desiredStage3ViewMode
      try {
        const res = await examsService.getExamEnvelopes(this.exam.id, {
          page: this.stage3Pagination.current_page || 1,
          page_size: this.stage3Pagination.page_size || 10,
          hasPagination: true,
          view_mode: viewMode,
          ...(this.filterGovId ? { governorate_id: this.filterGovId } : {}),
          ...(this.filterDirId ? { directorate_id: this.filterDirId } : {}),
          ...(this.filterCenterId ? { exam_center_id: this.filterCenterId } : {}),
          ...(this.filterStatus && this.filterStatus !== 'all' && this.filterStatus !== 'all_envelopes' ? { status: this.filterStatus } : {}),
          ...(this.filterSearch && this.filterSearch.trim() ? { search: this.filterSearch.trim() } : {}),
        })
        if (res?.success) {
          this.stage3LoadedMode = res.viewMode || viewMode
          this.stage3Envelopes = res.results || (viewMode === 'centers' ? res.centers : res.envelopes) || []
          if (this.stage3LoadedMode === 'envelopes' && this.stage3Envelopes.length) {
            this.reprintEnvelopePool = this.stage3Envelopes
          }
          if (res.pagination) this.stage3Pagination = res.pagination
          if (res.summary) this.summary = res.summary
          if (res.governance) { this.governance = res.governance; this.printStatus = res.printStatus || null }
          if (res.filters) this.geoFacets = res.filters
          if (res.reprintLogs) this.reprintLogs = res.reprintLogs
        }
      } catch (err) {
        console.error('Failed refreshing summary:', err)
      }
    },

    async loadAll() {
      if (!this.exam?.id) return
      this.loading = true
      this.activeStep = null
      try {
        const [setRes, envRes] = await Promise.all([
          examsService.getExamPrintSettings(this.exam.id),
          examsService.getExamEnvelopes(this.exam.id, { page: 1, page_size: 10, hasPagination: true, view_mode: 'centers' }),
        ])
        if (setRes?.effective) {
          this.settingsForm = { ...this.settingsForm, ...setRes.effective }
          this.hasExamOverride = Boolean(setRes.has_override)
          this.availableProfiles = setRes.profiles || []
          const preferredId = setRes.effective.source_profile || setRes.effective.id
          const match = this.scopedProfiles.find(p => Number(p.id) === Number(preferredId))
          if (match) this.selectedPresetId = match.id
          else if (this.scopedProfiles.length) this.applyPresetProfile(this.scopedProfiles[0].id)
          else this.selectedPresetId = null
        }
        if (envRes?.success) {
          const rows = envRes.results || envRes.centers || []
          this.envelopes = rows
          this.stage3LoadedMode = 'centers'
          this.stage3ShowEnvelopes = false
          this.stage3Envelopes = [...rows]
          this.reprintEnvelopePool = []
          this.filterGovId = null
          this.filterDirId = null
          this.filterCenterId = null
          this.filterStatus = 'all'
          this.filterSearch = ''
          if (envRes.pagination) {
            this.planPagination = { ...envRes.pagination }
            this.stage3Pagination = { ...envRes.pagination }
          }
          this.summary = envRes.summary || {}; this.governance = envRes.governance || {}; this.printStatus = envRes.printStatus || null
          this.geoFacets = envRes.filters || { governorates: [], directorates: [], centers: [] }
          this.reprintLogs = envRes.reprintLogs || []
          this.activeStep = (this.summary?.totalEnvelopes || rows.length) ? 3 : 1
        } else {
          this.activeStep = 1
        }
      } catch (err) {
        console.error('Failed loading exam envelopes workspace:', err)
        this.activeStep = 1
      } finally {
        this.loading = false
      }
    },

    applyPresetProfile(profileId) {
      if (this.isSettingsLocked) return
      const prof = this.scopedProfiles.find(p => Number(p.id) === Number(profileId))
      if (prof) {
        this.selectedPresetId = prof.id
        this.settingsForm = { ...this.settingsForm, ...prof, source_profile: prof.id }
      }
    },

    async saveExamSettings() {
      if (!this.exam?.id || this.isSettingsLocked) return
      this.savingSettings = true
      try {
        const res = await examsService.saveExamPrintSettings(this.exam.id, this.settingsForm)
        if (res?.effective) {
          this.settingsForm = { ...this.settingsForm, ...res.effective }
          this.hasExamOverride = Boolean(res.has_override)
          this.selectedPresetId = res.effective.source_profile || this.selectedPresetId || res.effective.id
        }
        if (this.$alert) this.$alert('success', { message: res?.message || 'تم حفظ إعدادات الطباعة لهذا الاختبار.' })
      } catch (err) {
        const msg = err?.response?.data?.message || 'فشل حفظ إعدادات الطباعة'
        if (this.$alert) this.$alert('errorData', { message: msg })
      } finally {
        this.savingSettings = false
      }
    },

    async resetToDefaultProfile() {
      if (!this.exam?.id || this.isSettingsLocked) return
      this.savingSettings = true
      try {
        const res = await examsService.saveExamPrintSettings(this.exam.id, { reset_to_default: true })
        if (res?.effective) {
          this.settingsForm = { ...this.settingsForm, ...res.effective }
          this.hasExamOverride = false
          this.selectedPresetId = res.effective.source_profile || res.effective.id
        }
        if (this.$alert) this.$alert('success', { message: 'تمت العودة للإعداد الافتراضي العام.' })
      } finally {
        this.savingSettings = false
      }
    },

    goToPlanStep() {
      this.activeStep = 2
    },

    async generateEnvelopes(force = false) {
      if (!this.exam?.id) return
      this.generating = true
      try {
        const res = await examsService.generateExamEnvelopes(this.exam.id, { force })
        if (res?.success) {
          await this.loadAll()
          this.activeStep = 3
          this.$emit('envelopes-updated', res)
          if (this.$alert) this.$alert('success', { message: res.message })
        }
      } catch (err) {
        if (err?.response?.data?.requires_force && !force) {
          this.forceRegenConfirm = true
          return
        } else {
          const msg = err?.response?.data?.message || 'تعذر توليد المظاريف'
          if (this.$alert) this.$alert('errorData', { message: msg })
        }
      } finally {
        this.generating = false
      }
    },

    // ─── Per-Envelope Packet Printing (Questions & OMR) ───
    openPacketDialog(env, type = 'omr_sheets') {
      if (!env?.id) return
      this.packetEnvelope = env
      this.packetType = type
      this.packetDialogOpen = true
    },

    openCenterDirectPrint(centerItem, track = 'questions') {
      this.directPrintInitialJobId = null; this.directPrintScope = 'exam_center'
      this.directPrintCenterItem = centerItem; this.directPrintEnvelope = null
      this.directPrintFilters = {}; this.directPrintInitialTrack = track; this.directPrintDialogOpen = true
    },

    openEnvelopeDirectPrint(env, track = 'questions') {
      this.directPrintInitialJobId = null; this.directPrintScope = 'single_envelope'
      this.directPrintEnvelope = env; this.directPrintCenterItem = null
      this.directPrintFilters = {}; this.directPrintInitialTrack = track; this.directPrintDialogOpen = true
    },

    openFilteredDirectPrint() {
      this.directPrintInitialJobId = null; this.directPrintScope = 'filtered_batch'
      this.directPrintCenterItem = null; this.directPrintEnvelope = null; this.directPrintInitialTrack = 'questions'
      this.directPrintFilters = { governorate_id: this.filterGovId || null, directorate_id: this.filterDirId || null, exam_center_id: this.filterCenterId || null, status_filter: this.filterStatus || 'all' }
      this.directPrintDialogOpen = true
    },

    openExistingDirectPrintJob(jobId) { this.directPrintInitialJobId = jobId; this.directPrintDialogOpen = true },
    onDirectJobUpdated() { this.$refs.activeJobsStripRef?.reload?.(); this.refreshSummaryOnly() },

    onOpenDirectPrintFromPacket({ envelope, track }) {
      this.packetDialogOpen = false
      this.openEnvelopeDirectPrint(envelope, track || 'questions')
    },

    async onDirectJobConfirmed({ envelopes }) {
      if (Array.isArray(envelopes)) envelopes.forEach((e) => this.syncEnvelopeInLists(e))
      this.$refs.activeJobsStripRef?.reload?.()
      await this.refreshSummaryOnly()
      this.$emit('envelopes-updated', { envelopes })
    },

    async onPacketTrackConfirmed({ envelope, message }) {
      if (envelope) {
        this.syncEnvelopeInLists(envelope)
      }
      if (this.$alert) this.$alert('success', { message: message || 'تم توثيق مسار الطباعة بنجاح.' })
      await this.refreshSummaryOnly()
      this.$emit('envelopes-updated', { envelope })
    },

    onPacketRequestReprint({ envelope, documentType }) {
      this.packetDialogOpen = false
      this.openReprintDialog(envelope, documentType || 'omr_sheet')
    },

    async fetchEnvelopesListForScope(scopeOverrides = {}) {
      if (!this.exam?.id) return []
      const query = {
        page: 1,
        page_size: 500,
        hasPagination: true,
        view_mode: 'envelopes',
      }
      const hasProp = (k) => Object.prototype.hasOwnProperty.call(scopeOverrides, k)
      const govId = hasProp('governorate_id') ? scopeOverrides.governorate_id : this.filterGovId
      const dirId = hasProp('directorate_id') ? scopeOverrides.directorate_id : this.filterDirId
      const centerId = hasProp('exam_center_id') ? scopeOverrides.exam_center_id : this.filterCenterId
      const st = hasProp('status') ? scopeOverrides.status : this.filterStatus
      const q = hasProp('search') ? scopeOverrides.search : this.filterSearch

      if (govId) query.governorate_id = govId
      if (dirId) query.directorate_id = dirId
      if (centerId) query.exam_center_id = centerId
      if (st && st !== 'all' && st !== 'all_envelopes') query.status = st
      if (q && String(q).trim()) query.search = String(q).trim()

      const res = await examsService.getExamEnvelopes(this.exam.id, query)
      const rows = res?.results || res?.envelopes || []
      if (rows.length && !this.reprintEnvelopePool.length) {
        this.reprintEnvelopePool = rows
      }
      return rows
    },

    async launchGuidedPrintFromTargets(targets) {
      if (!targets?.length) return
      this.guidedList = targets
      const firstPending = this.guidedList.findIndex(e => e.status === 'planned' || e.status === 'printing')
      this.guidedIndex = firstPending >= 0 ? firstPending : 0
      this.guidedPrintDialog = true
    },

    // ─── Guided Printing With Pause Checkpoints (Full Filtered Scope: Gov / Dir / Center / All) ───
    async startGuidedPrint() {
      try {
        const targets = await this.fetchEnvelopesListForScope()
        await this.launchGuidedPrintFromTargets(targets)
      } catch (err) {
        if (this.$alert) this.$alert('errorData', { message: err.message || 'تعذر تجهيز الطباعة المتتابعة' })
      }
    },

    async startGuidedPrintForCenter(centerItem) {
      const siteKey = this.getSiteFilterKey(centerItem)
      if (!siteKey) return
      try {
        const targets = await this.fetchEnvelopesListForScope({
          governorate_id: null,
          directorate_id: null,
          exam_center_id: siteKey,
          status: 'all',
          search: '',
        })
        await this.launchGuidedPrintFromTargets(targets)
      } catch (err) {
        if (this.$alert) this.$alert('errorData', { message: err.message || 'تعذر تجهيز الطباعة المتتابعة للمركز' })
      }
    },

    advanceGuidedPrint() {
      if (this.guidedIndex + 1 < this.guidedList.length) {
        this.guidedIndex += 1
      }
    },

    prevGuidedPrint() {
      if (this.guidedIndex > 0) {
        this.guidedIndex -= 1
      }
    },

    // ─── Official Ministerial Documents (Labels, Separators, Center Manifest) ───
    openOfficialDocsDialog({ mode, envelopes, isReprint = false, centerName = '', centerCode = '' }) {
      if (!envelopes?.length) return
      this.officialDocsMode = mode
      this.officialDocsEnvelopes = [...envelopes]
      this.officialDocsIsReprint = isReprint
      this.officialDocsCenterName = centerName
      this.officialDocsCenterCode = centerCode
      this.officialDocsDialog = true
    },

    printOneLabel(env, isReprint = false) {
      if (!env) return
      this.officialDocsLabelSizeOverride = 'A3_COVER'
      this.openOfficialDocsDialog({
        mode: 'single_label',
        envelopes: [env],
        isReprint,
      })
    },

    printOneLabelAndConfirm(env) {
      if (!env) return
      this.officialDocsLabelSizeOverride = 'A3_COVER'
      this.openOfficialDocsDialog({
        mode: 'single_label',
        envelopes: [env],
        isReprint: false,
      })
    },

    async onOfficialLabelConfirmed({ envelope, message }) {
      if (envelope) {
        this.syncEnvelopeInLists(envelope)
      }
      if (this.$alert) this.$alert('success', { message: message || 'تم توثيق طباعة غلاف المظروف.' })
      await this.refreshSummaryOnly()
      this.$emit('envelopes-updated', { envelope })
    },

    async printFilteredEnvelopeLabels(forcedSize = '') {
      try {
        const targets = await this.fetchEnvelopesListForScope()
        if (!targets.length) return
        this.officialDocsLabelSizeOverride = typeof forcedSize === 'string' ? forcedSize : ''
        this.openOfficialDocsDialog({
          mode: 'batch_labels',
          envelopes: targets,
          isReprint: false,
        })
      } catch (err) {
        if (this.$alert) this.$alert('errorData', { message: err.message || 'تعذر تجهيز أغلفة المظاريف' })
      }
    },

    async printCenterLabels(centerItem, forcedSize = '') {
      const siteKey = this.getSiteFilterKey(centerItem)
      if (!siteKey) return
      try {
        const targets = await this.fetchEnvelopesListForScope({
          governorate_id: null,
          directorate_id: null,
          exam_center_id: siteKey,
          status: 'all',
          search: '',
        })
        if (!targets.length) return
        this.officialDocsLabelSizeOverride = typeof forcedSize === 'string' ? forcedSize : ''
        this.openOfficialDocsDialog({
          mode: 'batch_labels',
          envelopes: targets,
          isReprint: false,
        })
      } catch (err) {
        if (this.$alert) this.$alert('errorData', { message: err.message || 'تعذر تجهيز أغلفة مظاريف المركز' })
      }
    },

    async printSelectedCenterManifest() {
      if (!this.filterCenterId) return
      try {
        const centerEnvs = await this.fetchEnvelopesListForScope({
          governorate_id: null,
          directorate_id: null,
          exam_center_id: this.filterCenterId,
          status: 'all',
          search: '',
        })
        if (!centerEnvs.length) return
        const first = centerEnvs[0]
        this.openOfficialDocsDialog({
          mode: 'center_manifest',
          envelopes: centerEnvs,
          centerName: first.examCenterName,
          centerCode: first.examCenterCode,
        })
      } catch (err) {
        if (this.$alert) this.$alert('errorData', { message: err.message || 'تعذر تجهيز كشف تسليم المركز' })
      }
    },

    async printCenterManifestForEnvelope(item) {
      if (!item) return
      try {
        const siteKey = this.getSiteFilterKey(item)
        let centerEnvs = item.is_center_row ? [] : [item]
        if (siteKey) {
          const rows = await this.fetchEnvelopesListForScope({
            governorate_id: null,
            directorate_id: null,
            exam_center_id: siteKey,
            status: 'all',
            search: '',
          })
          if (rows.length) centerEnvs = rows
        }
        if (!centerEnvs.length) return
        this.openOfficialDocsDialog({
          mode: 'center_manifest',
          envelopes: centerEnvs,
          centerName: item.examCenterName,
          centerCode: item.examCenterCode,
        })
      } catch (err) {
        if (this.$alert) this.$alert('errorData', { message: err.message || 'تعذر تجهيز كشف تسليم المركز' })
      }
    },

    // ─── Inspect Envelope Students (Backend-Paginated) ───
    inspectEnvelopeStudents(env, customOrder = null) {
      if (!env?.id) return
      const orderParam = customOrder || this.settingsForm.sheet_order || 'ascending'
      const totalCount = Number(env.students_count || 0)
      this.inspectedEnvelope = env
      this.inspectedSheetOrder = orderParam
      this.inspectedStudents = []
      this.inspectedSearch = ''
      this.inspectedPagination = {
        count: totalCount,
        num_pages: Math.max(1, Math.ceil(totalCount / 10)),
        current_page: 1,
        page_size: 10,
      }
      this.inspectedOpenSeq += 1
      this.studentsDialog = true
    },

    async fetchInspectedStudents(tableArg = null) {
      if (!this.inspectedEnvelope?.id) {
        return this.inspectedStudentsTableItems
      }
      const p = tableArg?.params || {}
      const hasSearchProp = Object.prototype.hasOwnProperty.call(p, 'search')
      const rawSearch = hasSearchProp
        ? (p.search || '').trim()
        : ((this.$refs.inspectedStudentsTable?.params?.search || this.inspectedSearch || '').trim())
      const searchChanged = rawSearch !== this.inspectedSearch
      this.inspectedSearch = rawSearch

      let page = Number(p.page || this.inspectedPagination.current_page || 1)
      if (searchChanged) {
        page = 1
        if (this.$refs.inspectedStudentsTable?.params) {
          this.$refs.inspectedStudentsTable.params.page = 1
        }
      }
      const pageSize = Number(p.page_size || p.perPage || this.inspectedPagination.page_size || 10)
      const orderParam = this.inspectedSheetOrder || this.settingsForm.sheet_order || 'ascending'

      const requestSeq = ++this.inspectedRequestSeq
      this.inspectedLoading = true
      try {
        const res = await examsService.getEnvelopeStudents(this.inspectedEnvelope.id, {
          order: orderParam,
          page,
          page_size: pageSize,
          hasPagination: true,
          ...(rawSearch ? { search: rawSearch } : {}),
        })
        if (requestSeq !== this.inspectedRequestSeq) {
          return this.inspectedStudentsTableItems
        }
        if (res?.envelope) {
          this.inspectedEnvelope = res.envelope
        }
        this.inspectedSheetOrder = res.sheetOrder || orderParam
        this.inspectedStudents = res.results || res.students || []
        if (res?.pagination) {
          this.inspectedPagination = res.pagination
          if (
            this.$refs.inspectedStudentsTable?.params &&
            res.pagination.current_page &&
            this.$refs.inspectedStudentsTable.params.page !== res.pagination.current_page
          ) {
            this.$refs.inspectedStudentsTable.params.page = res.pagination.current_page
          }
        }
      } catch (err) {
        if (requestSeq === this.inspectedRequestSeq) {
          console.error(err)
          if (this.$alert) this.$alert('errorData', { message: 'تعذر جلب طلاب المظروف' })
        }
      } finally {
        if (requestSeq === this.inspectedRequestSeq) {
          this.inspectedLoading = false
        }
      }
      return this.inspectedStudentsTableItems
    },

    async toggleInspectedOrder() {
      if (!this.inspectedEnvelope?.id) return
      const nextOrder = this.inspectedSheetOrder === 'descending' ? 'ascending' : 'descending'
      this.inspectedSheetOrder = nextOrder
      if (this.$refs.inspectedStudentsTable?.params) {
        this.$refs.inspectedStudentsTable.params.page = 1
      }
      await this.fetchInspectedStudents({
        params: {
          page: 1,
          page_size: this.inspectedPagination.page_size || 10,
          search: this.inspectedSearch,
        },
      })
    },

    // ─── Seal & Verify (Enforces All 3 Tracks) ───
    async confirmSealed(env) {
      if (!env?.id) return
      try {
        const res = await examsService.markEnvelopeSealed(env.id)
        if (res?.envelope) {
          this.syncEnvelopeInLists(res.envelope)
        }
        if (this.$alert) this.$alert('success', { message: res?.message || 'تم اعتماد التغليف والختم.' })
        await this.refreshSummaryOnly()
      } catch (err) {
        const msg = err?.response?.data?.message || 'تعذر اعتماد التغليف والختم — تأكد من اكتمال المسارات الثلاثة (الأسئلة، OMR، الليبل).'
        if (this.$alert) this.$alert('errorData', { message: msg })
      }
    },

    // ─── Damaged / Missing Sheet Reprint Log ───
    async openReprintDialog(env = null, docType = 'omr_sheet') {
      if (!this.reprintEnvelopePool.length && this.exam?.id) {
        try {
          this.reprintEnvelopePool = await this.fetchEnvelopesListForScope({
            governorate_id: null,
            directorate_id: null,
            exam_center_id: null,
            status: 'all',
            search: '',
          })
        } catch (err) {
          console.warn('Failed loading envelopes pool for reprint:', err)
        }
      }
      const validEnv = (env && !env.is_center_row && typeof env.id === 'number')
        ? env
        : (this.reprintEnvelopePool[0] || null)
      this.reprintForm = {
        envelope_id: validEnv?.id || null,
        document_type: docType,
        reason: 'damaged',
        notes: '',
        copies_count: 1,
      }
      this.reprintDialog = true
    },

    async submitReprint() {
      this.reprintSaving = true
      try {
        const res = await examsService.logExamReprint({
          exam_id: this.exam.id,
          ...this.reprintForm,
        })
        this.reprintDialog = false
        const targetEnv = [...this.reprintEnvelopePool, ...this.stage3Envelopes].find(
          e => e?.id === this.reprintForm.envelope_id && !e.is_center_row,
        )
        await this.refreshSummaryOnly()
        this.activeStep = 4
        if (this.$alert) this.$alert('success', { message: res?.message || 'تم توثيق إعادة الطباعة.' })
        if (targetEnv && (this.reprintForm.document_type === 'envelope_label' || this.reprintForm.document_type === 'full_envelope')) {
          await this.printOneLabel(targetEnv, this.settingsForm.mark_reprinted_sheets)
        }
      } catch (err) {
        const msg = err?.response?.data?.message || 'تعذر تسجيل إعادة الطباعة'
        if (this.$alert) this.$alert('errorData', { message: msg })
      } finally {
        this.reprintSaving = false
      }
    },
  },
}
</script>

<style scoped>
.main-card {
  background: rgb(var(--v-theme-surface)) !important;
  border: 1px solid rgba(var(--v-border-color), 0.14);
  box-shadow: 0 4px 14px rgba(0, 0, 0, 0.03);
}

.merged-workstation-card {
  background: rgb(var(--v-theme-surface));
  border: 1px solid rgba(var(--v-border-color), 0.14);
  border-radius: 20px;
  box-shadow: 0 8px 28px rgba(15, 23, 42, 0.05);
  overflow: hidden;
}

.workstation-hero-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 14px;
  padding: 16px 20px;
  background: linear-gradient(135deg, rgba(var(--v-theme-primary), 0.07) 0%, rgba(var(--v-theme-primary), 0.015) 100%);
  border-bottom: 1px solid rgba(var(--v-border-color), 0.12);
}

.hero-title-wrap {
  display: flex;
  align-items: center;
  gap: 12px;
  flex: 1 1 auto;
  min-width: 0;
}

.hero-title-copy {
  flex: 1 1 auto;
  min-width: 0;
}

.hero-icon-badge {
  width: 42px;
  height: 42px;
  border-radius: 13px;
  background: rgba(var(--v-theme-primary), 0.12);
  border: 1px solid rgba(var(--v-theme-primary), 0.18);
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.workstation-exam-title {
  font-size: 1.15rem;
  font-weight: 800;
  color: rgb(var(--v-theme-on-surface));
  line-height: 1.3;
  margin: 0;
}

.hero-meta-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 5px 12px;
  border-radius: 999px;
  font-size: 0.76rem;
  font-weight: 700;
  border: 1px solid transparent;
  white-space: nowrap;
}

.hero-meta-pill.is-subject {
  background: rgba(var(--v-theme-primary), 0.1);
  color: rgb(var(--v-theme-primary));
  border-color: rgba(var(--v-theme-primary), 0.18);
}

.hero-meta-pill.is-approved {
  background: rgba(22, 163, 74, 0.12);
  color: #15803d;
  border-color: rgba(22, 163, 74, 0.25);
}

.hero-meta-pill.is-draft {
  background: rgba(217, 119, 6, 0.12);
  color: #b45309;
  border-color: rgba(217, 119, 6, 0.25);
}

.hero-meta-pill.is-models {
  background: rgba(79, 70, 229, 0.1);
  color: #4338ca;
  border-color: rgba(79, 70, 229, 0.2);
}

.preset-step-shell {
  background: rgb(var(--v-theme-surface));
  border: 1px solid rgba(var(--v-border-color), 0.14);
  border-radius: 18px;
  box-shadow: 0 6px 24px rgba(15, 23, 42, 0.04);
  overflow: hidden;
  margin-bottom: 18px;
}

.preset-section-body {
  padding: 20px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.selected-preset-summary {
  background: rgba(var(--v-theme-on-surface), 0.015);
  border: 1px solid rgba(var(--v-border-color), 0.14);
  border-radius: 16px;
  overflow: hidden;
}

.selected-preset-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 10px;
  padding: 12px 18px;
  background: rgba(var(--v-theme-primary), 0.03);
  border-bottom: 1px solid rgba(var(--v-border-color), 0.12);
}

.selected-preset-title {
  margin: 0;
  font-size: 0.85rem !important;
  font-weight: 700 !important;
  color: rgb(var(--v-theme-on-surface));
}

.selected-preset-name {
  color: rgb(var(--v-theme-primary));
  font-weight: 800 !important;
}

.selected-preset-hint {
  font-size: 0.75rem;
  color: rgba(var(--v-theme-on-surface), 0.58);
}

.preset-specs-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
  padding: 16px;
}

.preset-spec-cell {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 14px;
  border-radius: 12px;
  background: rgb(var(--v-theme-surface));
  border: 1px solid rgba(var(--v-border-color), 0.12);
  min-width: 0;
}

.preset-spec-icon {
  width: 36px;
  height: 36px;
  border-radius: 10px;
  background: rgba(var(--v-theme-primary), 0.09);
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.preset-spec-copy {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.preset-spec-label {
  font-size: 0.73rem;
  color: rgba(var(--v-theme-on-surface), 0.58);
  font-weight: 600;
}

.preset-spec-value {
  margin: 0;
  font-size: 0.84rem;
  font-weight: 700;
  color: rgb(var(--v-theme-on-surface));
  line-height: 1.4;
}

.preset-actions-footer {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  flex-wrap: wrap;
  gap: 10px;
  padding-top: 14px;
  border-top: 1px solid rgba(var(--v-border-color), 0.12);
}

@media (max-width: 960px) {
  .preset-specs-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 600px) {
  .preset-specs-grid {
    grid-template-columns: 1fr;
  }
}

.workflow-steps-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
  padding: 14px 16px;
  background: rgb(var(--v-theme-surface));
}

.workflow-step-card {
  position: relative;
  width: 100%;
  min-width: 0;
  overflow: hidden;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 6px;
  text-align: right;
  padding: 12px 14px;
  border-radius: 14px;
  border: 1px solid rgba(var(--v-border-color), 0.15);
  background: rgba(var(--v-theme-on-surface), 0.02);
  color: rgb(var(--v-theme-on-surface));
  cursor: pointer;
  user-select: none;
  transition: transform 0.18s ease, border-color 0.18s ease, box-shadow 0.18s ease, background-color 0.18s ease;
}

.workflow-step-card:hover {
  transform: translateY(-1px);
  border-color: rgba(var(--v-theme-primary), 0.42);
  background: rgb(var(--v-theme-surface));
  box-shadow: 0 4px 14px rgba(15, 23, 42, 0.06);
}

.workflow-step-card.is-active {
  background: linear-gradient(135deg, rgba(var(--v-theme-primary), 0.09) 0%, rgba(var(--v-theme-primary), 0.03) 100%);
  border-color: rgb(var(--v-theme-primary));
  box-shadow: 0 6px 18px -4px rgba(var(--v-theme-primary), 0.24);
}

.workflow-step-card.is-active::after {
  content: '';
  position: absolute;
  bottom: 0;
  left: 16px;
  right: 16px;
  height: 3px;
  border-radius: 3px 3px 0 0;
  background: rgb(var(--v-theme-primary));
}

.workflow-step-card.is-done {
  background: rgb(var(--v-theme-surface));
  border-color: rgba(22, 163, 74, 0.34);
}

.step-card-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  width: 100%;
  min-width: 0;
}

.step-title-group {
  display: flex;
  align-items: center;
  gap: 8px;
  flex: 1 1 auto;
  min-width: 0;
}

.step-index-badge {
  width: 24px;
  height: 24px;
  flex-shrink: 0;
  border-radius: 8px;
  background: rgba(var(--v-theme-on-surface), 0.08);
  color: rgba(var(--v-theme-on-surface), 0.72);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 0.76rem;
  font-weight: 700;
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  transition: background-color 0.16s ease, color 0.16s ease;
}

.workflow-step-card.is-active .step-index-badge {
  background: rgb(var(--v-theme-primary));
  color: #ffffff;
}

.workflow-step-card.is-done .step-index-badge {
  background: #16a34a;
  color: #ffffff;
}

.step-card-icon {
  color: rgba(var(--v-theme-on-surface), 0.56);
  flex-shrink: 0;
}

.workflow-step-card.is-active .step-card-icon {
  color: rgb(var(--v-theme-primary));
}

.workflow-step-card.is-done .step-card-icon {
  color: #16a34a;
}

.step-card-title {
  margin: 0;
  font-size: 0.86rem !important;
  font-weight: 700 !important;
  color: rgb(var(--v-theme-on-surface));
  line-height: 1.35;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  min-width: 0;
}

.workflow-step-card.is-active .step-card-title {
  color: rgb(var(--v-theme-primary));
}

.step-mini-badge {
  font-size: 0.7rem;
  font-weight: 700;
  padding: 2px 8px;
  border-radius: 999px;
  background: rgba(var(--v-theme-on-surface), 0.06);
  color: rgba(var(--v-theme-on-surface), 0.68);
  white-space: nowrap;
  flex-shrink: 0;
}

.workflow-step-card.is-active .step-mini-badge {
  background: rgba(var(--v-theme-primary), 0.14);
  color: rgb(var(--v-theme-primary));
}

.workflow-step-card.is-done .step-mini-badge {
  background: rgba(22, 163, 74, 0.12);
  color: #15803d;
}

.step-card-subtitle {
  display: block;
  font-size: 0.74rem;
  font-weight: 400;
  color: rgba(var(--v-theme-on-surface), 0.6);
  line-height: 1.4;
  padding-inline-start: 32px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.envelope-kpi-grid {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 10px;
}

.envelope-kpi-card {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 14px;
  border-radius: 12px;
  background: rgb(var(--v-theme-surface));
  border: 1px solid rgba(var(--v-border-color), 0.16);
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.04);
}

.kpi-icon-box {
  width: 38px;
  height: 38px;
  border-radius: 10px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.kpi-primary { background: rgba(var(--v-theme-primary), 0.1); color: rgb(var(--v-theme-primary)); }
.kpi-indigo { background: rgba(63, 81, 181, 0.1); color: #3949ab; }
.kpi-slate { background: rgba(51, 65, 85, 0.09); color: #334155; }
.kpi-teal { background: rgba(0, 137, 123, 0.1); color: #00897b; }
.kpi-amber { background: rgba(245, 158, 11, 0.12); color: #d97706; }

.kpi-value {
  font-size: 1.25rem;
  font-weight: 900;
  line-height: 1.15;
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
}

.kpi-label {
  font-size: 0.72rem;
  font-weight: 700;
  color: #64748b;
  margin-top: 2px;
}

/* Stage 3 Track Summary Strip */
.track-summary-grid {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 10px;
}

.track-summary-pill {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 8px 12px;
  border-radius: 10px;
  background: rgb(var(--v-theme-surface));
  border: 1px solid rgba(var(--v-border-color), 0.16);
}

.guided-shell {
  display: flex;
  flex-direction: column;
}

.guided-overview-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 10px;
}

.guided-stat-card {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 12px 14px;
  border-radius: 12px;
  background: rgb(var(--v-theme-surface));
  border: 1px solid rgba(var(--v-border-color), 0.14);
}

.guided-stat-label {
  font-size: 0.72rem;
  font-weight: 700;
  color: rgba(var(--v-theme-on-surface), 0.56);
}

.guided-stat-value {
  font-size: 0.96rem;
  font-weight: 800;
  color: rgb(var(--v-theme-on-surface));
}

.guided-stat-sub {
  font-size: 0.75rem;
  font-weight: 600;
  color: rgba(var(--v-theme-on-surface), 0.55);
}

.guided-steps-box {
  border-radius: 14px;
  border: 1px solid rgba(var(--v-border-color), 0.14);
  background: rgb(var(--v-theme-surface));
  overflow: hidden;
}

.guided-section-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 12px 16px;
  background: rgba(var(--v-theme-on-surface), 0.02);
  border-bottom: 1px solid rgba(var(--v-border-color), 0.12);
}

.guided-step-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px;
  padding: 13px 16px;
  transition: background-color 0.15s ease;
}

.guided-step-row + .guided-step-row {
  border-top: 1px solid rgba(var(--v-border-color), 0.1);
}

.guided-step-row.is-complete {
  background: rgba(22, 163, 74, 0.035);
}

.guided-step-info {
  display: flex;
  align-items: center;
  gap: 12px;
  min-width: 0;
}

.guided-step-num {
  width: 28px;
  height: 28px;
  border-radius: 8px;
  flex-shrink: 0;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 0.8rem;
  font-weight: 800;
  background: rgba(var(--v-theme-primary), 0.1);
  color: rgb(var(--v-theme-primary));
}

.guided-step-num.is-complete {
  background: #16a34a;
  color: #ffffff;
}

.guided-step-title {
  font-size: 0.88rem;
  font-weight: 800;
  color: rgb(var(--v-theme-on-surface));
}

.guided-step-desc {
  font-size: 0.75rem;
  color: rgba(var(--v-theme-on-surface), 0.58);
  margin-top: 1px;
}

.guided-step-actions {
  display: flex;
  align-items: center;
  gap: 10px;
}

.guided-status-chip {
  min-width: 90px;
  justify-content: center;
}

.guided-seal-strip {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px;
  padding: 14px 16px;
  border-radius: 14px;
  background: rgba(var(--v-theme-on-surface), 0.02);
  border: 1px solid rgba(var(--v-border-color), 0.16);
}

.guided-seal-strip.is-sealed {
  background: rgba(22, 163, 74, 0.05);
  border-color: rgba(22, 163, 74, 0.35);
}

.guided-seal-icon {
  width: 38px;
  height: 38px;
  border-radius: 10px;
  flex-shrink: 0;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  background: rgba(var(--v-theme-primary), 0.1);
  color: rgb(var(--v-theme-primary));
}

.guided-seal-icon.is-sealed {
  background: rgba(22, 163, 74, 0.14);
  color: #15803d;
}

.guided-pause-note {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 9px 14px;
  border-radius: 10px;
  background: rgba(var(--v-theme-on-surface), 0.03);
  border: 1px solid rgba(var(--v-border-color), 0.12);
  font-size: 0.77rem;
  color: rgba(var(--v-theme-on-surface), 0.72);
}

@media (max-width: 780px) {
  .guided-overview-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

/* Clickable Envelope Code Link */
.envelope-code-link {
  background: transparent;
  border: none;
  padding: 2px 4px;
  border-radius: 6px;
  cursor: pointer;
  transition: background-color 0.15s ease;
  text-decoration: underline;
  text-decoration-style: dotted;
  text-underline-offset: 3px;
}

.envelope-code-link:hover {
  background: rgba(var(--v-theme-primary), 0.09);
  text-decoration-style: solid;
}

/* Interactive 3-Track Pills Inside Table Rows */
.track-pill {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 3px 8px;
  border-radius: 999px;
  font-size: 0.72rem;
  font-weight: 800;
  cursor: pointer;
  border: 1px solid transparent;
  transition: all 0.15s ease;
}

.track-pill.is-pending { background: rgba(var(--v-theme-on-surface), 0.06); color: rgba(var(--v-theme-on-surface), 0.72); border-color: rgba(var(--v-border-color), 0.24); }
.track-pill.is-pending:hover { background: rgba(var(--v-theme-primary), 0.12); color: rgb(var(--v-theme-primary)); border-color: rgba(var(--v-theme-primary), 0.45); }
.track-pill.is-done { background: rgba(var(--v-theme-success), 0.16); color: rgb(var(--v-theme-success)); border-color: rgba(var(--v-theme-success), 0.36); }
.track-pill.is-done:hover { background: rgba(var(--v-theme-success), 0.24); }
.track-pill.is-static { cursor: default; }
.track-pill.is-static:hover { opacity: 0.95; }
@media (max-width: 1100px) { .envelope-kpi-grid, .track-summary-grid { grid-template-columns: repeat(3, minmax(0, 1fr)); } }
@media (max-width: 1140px) { .workflow-steps-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
@media (max-width: 640px) { .envelope-kpi-grid, .track-summary-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
@media (max-width: 560px) { .workflow-steps-grid { grid-template-columns: 1fr; } }
.seat-range-inline { display: inline-flex; align-items: center; gap: 5px; direction: rtl; unicode-bidi: isolate; }
.gap-1 { gap: 4px; } .gap-2 { gap: 8px; } .gap-3 { gap: 12px; }
</style>
