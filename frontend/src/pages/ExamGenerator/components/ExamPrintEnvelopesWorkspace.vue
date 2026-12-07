<template>
  <div class="exam-envelopes-workspace">
    <!-- Official 4-Stage Interactive Workflow Stepper -->
    <div class="workflow-stepper-shell rounded-2xl border border-slate-200 bg-white pa-3 mb-5">
      <div class="d-flex align-center justify-space-between flex-wrap gap-2 pb-3 mb-3 border-b border-slate-200 px-1">
        <div class="d-flex align-center gap-2">
          <v-icon size="18" color="primary">mdi-timeline-check-outline</v-icon>
          <span class="text-subtitle-2 font-weight-black text-slate-800">مراحل التجهيز والمظاريف والطباعة السرية</span>
        </div>
        <div class="d-flex align-center gap-2">
          <custom-btn
            type="show"
            label="الإعدادات العامة"
            icon="mdi-cog-outline"
            variant="outlined"
            color="primary"
            size="small"
            class="font-weight-bold"
            :click="() => $router.push('/exam-print-settings')"
          />
          <custom-btn
            type="show"
            label="تحديث"
            icon="mdi-refresh"
            variant="tonal"
            color="secondary"
            size="small"
            :loading="loading"
            :click="loadAll"
          />
        </div>
      </div>

      <div class="workflow-steps-grid">
        <button
          v-for="(st, idx) in workflowSteps"
          :key="st.value"
          type="button"
          class="workflow-step-card"
          :class="{
            'is-active': activeStep === st.value,
            'is-done': st.done && activeStep !== st.value,
          }"
          @click="activeStep = st.value"
        >
          <div class="d-flex align-center justify-space-between w-100 mb-1.5">
            <div class="d-flex align-center gap-2">
              <span class="step-index-badge">
                <v-icon v-if="st.done && activeStep !== st.value" size="14">mdi-check</v-icon>
                <span v-else>{{ st.value }}</span>
              </span>
              <v-icon size="17" class="step-card-icon">{{ st.icon }}</v-icon>
            </div>
            <v-chip
              v-if="st.badge"
              size="x-small"
              :color="activeStep === st.value ? 'primary' : (st.done ? 'success' : 'secondary')"
              :variant="activeStep === st.value ? 'flat' : 'tonal'"
              class="font-weight-bold font-mono"
            >
              {{ st.badge }}
            </v-chip>
          </div>
          <div class="step-card-title">{{ st.label }}</div>
          <div class="step-card-sub">{{ st.subtitle }}</div>
          <v-icon v-if="idx < workflowSteps.length - 1" size="16" class="step-connector-arrow d-none d-lg-inline-flex">
            mdi-chevron-left
          </v-icon>
        </button>
      </div>
    </div>

    <!-- Alert if exam not yet approved -->
    <v-alert
      v-if="exam && !exam.is_approved"
      type="warning"
      variant="tonal"
      class="rounded-xl mb-4"
      icon="mdi-alert-outline"
    >
      <div class="font-weight-bold">الاختبار لا يزال مسوّدة غير معتمدة</div>
      <div class="text-caption">
        يجب اعتماد الاختبار وتسكين الطلاب أولاً قبل توليد المظاريف والطباعة الرسمية.
      </div>
    </v-alert>

    <!-- ═══════════════════════════════════════════════════════ -->
    <!-- STEP 1: DYNAMIC PRINT & ENVELOPE SETTINGS FOR THIS EXAM -->
    <!-- ═══════════════════════════════════════════════════════ -->
    <div v-show="activeStep === 1">
      <div class="rounded-xl border border-slate-200 bg-white overflow-hidden mb-4">
        <div class="px-4 py-3 bg-slate-50 border-b border-slate-200 d-flex align-center justify-space-between flex-wrap gap-2">
          <div class="d-flex align-center gap-2">
            <v-icon color="primary" size="18">mdi-tune-variant</v-icon>
            <span class="text-subtitle-2 font-weight-black">
              إعدادات الطباعة والمظاريف المطبّقة على هذا الاختبار
            </span>
            <v-chip
              size="x-small"
              :color="hasExamOverride ? 'indigo' : 'success'"
              variant="tonal"
              class="font-weight-bold"
            >
              {{ hasExamOverride ? 'إعداد مخصّص لهذا الاختبار' : 'الإعداد الافتراضي العام' }}
            </v-chip>
          </div>
          <div class="d-flex align-center gap-2 flex-wrap">
            <div style="min-width: 240px; max-width: 300px;">
              <auto-list
                v-model="selectedPresetId"
                name="LocalTextOption"
                :objects="presetProfileOptions"
                cols="12"
                class="pa-0"
                label="تطبيق ملف إعداد محفوظ"
                icon="printer-settings"
                :add="false"
                @update:model-value="applyPresetProfile"
              />
            </div>
            <custom-btn
              v-if="hasExamOverride"
              type="cancel_filter"
              label="إعادة للافتراضي"
              variant="text"
              color="secondary"
              :click="resetToDefaultProfile"
            />
          </div>
        </div>

        <div class="pa-4">
          <v-row dense>
            <auto-list
              v-model="settingsForm.packing_strategy"
              name="LocalTextOption"
              :objects="packingStrategyOptions"
              cols="4"
              label="معيار تقسيم المظاريف"
              icon="package-variant-closed"
              :add="false"
            />
            <v-col cols="12" md="4">
              <v-text-field
                v-model.number="settingsForm.envelope_capacity"
                type="number"
                min="1"
                max="1000"
                label="سعة المظروف (مثلاً 110 ورقة)"
                variant="outlined"
                density="compact"
              />
            </v-col>
            <auto-list
              v-model="settingsForm.center_boundary_mode"
              name="LocalTextOption"
              :objects="centerBoundaryOptions"
              cols="4"
              label="سلوك الطباعة بين المراكز والمظاريف"
              icon="pause-circle-outline"
              :add="false"
            />

            <auto-list
              v-model="settingsForm.envelope_cover_timing"
              name="LocalTextOption"
              :objects="coverTimingOptions"
              cols="4"
              label="توقيت طباعة غلاف/ملصق المظروف"
              icon="label-outline"
              :add="false"
            />
            <auto-list
              v-model="settingsForm.remainder_policy"
              name="LocalTextOption"
              :objects="remainderOptions"
              cols="4"
              label="سياسة بقايا المظروف الأخير"
              icon="scale-balance"
              :add="false"
            />
            <auto-list
              v-model="settingsForm.sheet_order"
              name="LocalTextOption"
              :objects="sheetOrderOptions"
              cols="4"
              label="ترتيب خروج الأوراق"
              icon="sort-variant"
              :add="false"
            />

            <auto-list
              v-model="settingsForm.reserve_mode"
              name="LocalTextOption"
              :objects="reserveModeOptions"
              cols="3"
              label="أوراق الاحتياط"
              icon="plus-box-multiple-outline"
              :add="false"
            />
            <v-col cols="12" md="2" v-if="settingsForm.reserve_mode !== 'none'">
              <v-text-field
                v-model.number="settingsForm.reserve_value"
                type="number"
                min="0"
                max="200"
                label="العدد / %"
                variant="outlined"
                density="compact"
              />
            </v-col>
            <auto-list
              v-model="settingsForm.question_paper_layout"
              name="LocalTextOption"
              :objects="questionLayoutOptions"
              cols="3"
              label="مقاس ورقة الأسئلة"
              icon="file-document-outline"
              :add="false"
            />
            <auto-list
              v-model="settingsForm.omr_sheet_size"
              name="LocalTextOption"
              :objects="omrSizeOptions"
              cols="2"
              label="مقاس OMR"
              icon="crop-landscape"
              :add="false"
            />
            <v-col cols="12" md="2" class="d-flex align-center">
              <v-switch
                v-model="settingsForm.include_separator_sheet"
                label="فواصل المراكز"
                color="primary"
                density="compact"
                hide-details
              />
            </v-col>
          </v-row>

          <div class="d-flex align-center justify-end gap-2 mt-2 pt-3 border-t border-slate-200 flex-wrap">
            <custom-btn
              type="show"
              label="حفظ الإعدادات لهذا الاختبار"
              icon="mdi-content-save-outline"
              variant="outlined"
              color="primary"
              class="font-weight-bold"
              :loading="savingSettings"
              :click="saveExamSettings"
            />
            <custom-btn
              type="add"
              label="حفظ ومعاينة خطة المظاريف"
              icon="mdi-arrow-left"
              color="primary"
              class="font-weight-bold"
              :loading="savingSettings || generating"
              :disabled="!exam?.is_approved"
              :click="saveAndPreviewEnvelopes"
            />
          </div>
        </div>
      </div>
    </div>

    <!-- ═══════════════════════════════════════════════════════ -->
    <!-- STEP 2: ENVELOPES PLAN PREVIEW & GENERATION             -->
    <!-- ═══════════════════════════════════════════════════════ -->
    <div v-show="activeStep === 2">
      <!-- Sleek 5-Card Horizontal KPI Summary Row -->
      <div class="envelope-kpi-grid mb-4">
        <div class="envelope-kpi-card">
          <div class="kpi-icon-box kpi-primary">
            <v-icon size="20">mdi-package-variant-closed</v-icon>
          </div>
          <div>
            <div class="kpi-value text-primary">{{ displaySummary.totalEnvelopes || 0 }}</div>
            <div class="kpi-label">إجمالي المظاريف</div>
          </div>
        </div>

        <div class="envelope-kpi-card">
          <div class="kpi-icon-box kpi-indigo">
            <v-icon size="20">mdi-office-building-marker-outline</v-icon>
          </div>
          <div>
            <div class="kpi-value text-indigo">{{ displaySummary.totalCenters || 0 }}</div>
            <div class="kpi-label">المراكز الامتحانية</div>
          </div>
        </div>

        <div class="envelope-kpi-card">
          <div class="kpi-icon-box kpi-slate">
            <v-icon size="20">mdi-file-document-multiple-outline</v-icon>
          </div>
          <div>
            <div class="kpi-value text-slate-900">{{ displaySummary.totalStudents || 0 }}</div>
            <div class="kpi-label">الأوراق الأساسية</div>
          </div>
        </div>

        <div class="envelope-kpi-card">
          <div class="kpi-icon-box kpi-teal">
            <v-icon size="20">mdi-plus-box-multiple-outline</v-icon>
          </div>
          <div>
            <div class="kpi-value text-teal-darken-1">{{ displaySummary.totalReserveSheets || 0 }}</div>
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

      <!-- Plan Action Toolbar (Unified custom-btn) -->
      <div class="d-flex align-center justify-space-between flex-wrap gap-2 mb-4">
        <div class="d-flex align-center gap-2 flex-wrap">
          <custom-btn
            type="show"
            label="معاينة التوزيع قبل الحفظ"
            icon="mdi-eye-outline"
            variant="tonal"
            color="primary"
            class="font-weight-bold"
            :loading="previewLoading"
            :disabled="!exam?.is_approved"
            :click="runPreview"
          />
          <custom-btn
            type="add"
            :label="envelopes.length ? 'إعادة توليد واعتماد المظاريف' : 'اعتماد وتوليد المظاريف الآن'"
            icon="mdi-package-variant-closed-plus"
            color="success"
            class="font-weight-bold"
            :loading="generating"
            :disabled="!exam?.is_approved"
            :click="() => generateEnvelopes(false)"
          />
        </div>

        <custom-btn
          v-if="envelopes.length"
          type="add"
          :label="`الانتقال لتنفيذ الطباعة (${envelopes.length} مظروف)`"
          icon="mdi-arrow-left"
          color="primary"
          class="font-weight-bold"
          :click="() => activeStep = 3"
        />
      </div>

      <v-alert v-if="previewMode && previewEnvelopes.length" type="info" variant="tonal" density="compact" class="rounded-xl mb-3 text-caption">
        أنت تشاهد حالياً <strong>معاينة تجريبية</strong> لخطة المظاريف وفق السعة ({{ settingsForm.envelope_capacity }} ورقة/مظروف). اضغط <strong>«اعتماد وتوليد المظاريف الآن»</strong> لتثبيتها وتوليد أرقام التسلسل والـ QR.
      </v-alert>

      <!-- Unified Custom Data Table for Envelopes Plan -->
      <div class="main-card rounded-2xl overflow-hidden">
        <custom-data-table
          :headers="planHeaders"
          :items="planTableItems"
          :getData="getPlanTableData"
          :customLoading="loading || previewLoading"
          :hasFilter="false"
          :log="false"
          :restore="false"
          :showSelect="false"
          :actions="false"
          class="bg-transparent"
        >
          <template v-slot:item-slot="{ item, key }">
            <template v-if="key === 'envelope_code'">
              <span class="font-mono font-weight-black text-primary">{{ item.envelope_code }}</span>
            </template>
            <template v-else-if="key === 'examCenterName'">
              <div>
                <div class="font-weight-bold text-body-2">
                  {{ item.examCenterName }}
                  <span v-if="item.examCenterCode" class="text-caption font-mono text-medium-emphasis">({{ item.examCenterCode }})</span>
                </div>
                <div class="text-caption text-medium-emphasis">
                  {{ item.governorateName }} / {{ item.directorateName }}
                  <span v-if="item.committees_summary?.length"> • {{ item.committees_summary.join('، ') }}</span>
                </div>
              </div>
            </template>
            <template v-else-if="key === 'envelope_number'">
              <span class="font-mono font-weight-bold">{{ item.envelope_number }} / {{ item.total_envelopes_in_center }}</span>
            </template>
            <template v-else-if="key === 'seat_range'">
              <span class="font-mono font-weight-bold">{{ item.seat_from }} ← {{ item.seat_to }}</span>
            </template>
            <template v-else-if="key === 'total_sheets'">
              <span class="font-mono">
                <strong class="text-slate-900">{{ item.students_count }}</strong>
                <span class="text-teal-darken-1 font-weight-bold"> + {{ item.reserve_count }}</span>
                <span class="text-medium-emphasis"> = {{ item.total_sheets }}</span>
              </span>
            </template>
            <template v-else-if="key === 'pause_after_print'">
              <v-chip v-if="item.pause_after_print" size="x-small" color="amber-darken-3" variant="tonal" class="font-weight-bold">
                <v-icon start size="12">mdi-pause-circle-outline</v-icon>
                إيقاف بعده
              </v-chip>
              <span v-else class="text-caption text-medium-emphasis">متتالي بفاصل</span>
            </template>
            <template v-else-if="key === 'status'">
              <v-chip size="x-small" :color="envStatusColor(item.status)" variant="tonal" class="font-weight-bold">
                {{ item.status_display || 'مُخطّط' }}
              </v-chip>
            </template>
            <template v-else>{{ item[key] }}</template>
          </template>
        </custom-data-table>
      </div>
    </div>

    <!-- ═══════════════════════════════════════════════════════ -->
    <!-- STEP 3: GUIDED PRINTING WITH CENTER/ENVELOPE PAUSES     -->
    <!-- ═══════════════════════════════════════════════════════ -->
    <div v-show="activeStep === 3">
      <div class="rounded-xl border border-slate-200 bg-white pa-4 mb-4">
        <div class="d-flex align-center justify-space-between flex-wrap gap-3">
          <div>
            <div class="text-subtitle-1 font-weight-black d-flex align-center gap-2">
              <v-icon color="success" size="20">mdi-printer-pos-outline</v-icon>
              تنفيذ الطباعة السرية للمظاريف والمراكز
            </div>
            <div class="text-caption text-medium-emphasis mt-0.5">
              وضع التوقف المعتمد:
              <strong class="text-primary">{{ boundaryLabel(settingsForm.center_boundary_mode) }}</strong>
              • الترتيب: <strong>{{ settingsForm.sheet_order === 'descending' ? 'عكسي (للآلات السريعة)' : 'تصاعدي' }}</strong>
            </div>
          </div>

          <div class="d-flex align-center gap-2 flex-wrap">
            <custom-btn
              type="add"
              label="بدء الطباعة المتتابعة بنقاط التوقف"
              icon="mdi-play-circle-outline"
              color="success"
              class="font-weight-bold"
              :disabled="!envelopes.length"
              :click="startGuidedPrint"
            />
            <custom-btn
              type="show"
              label="طباعة جميع ملصقات المظاريف"
              icon="mdi-label-multiple-outline"
              variant="tonal"
              color="primary"
              class="font-weight-bold"
              :disabled="!envelopes.length"
              :click="printAllEnvelopeLabels"
            />
            <custom-btn
              type="show"
              label="ورقة الأسئلة (600 DPI)"
              icon="mdi-file-document-outline"
              variant="outlined"
              color="secondary"
              class="font-weight-bold"
              :click="() => $emit('open-questions-print')"
            />
            <custom-btn
              type="show"
              label="أوراق التظليل (OMR)"
              icon="mdi-checkbox-multiple-marked-outline"
              variant="outlined"
              color="teal-darken-1"
              class="font-weight-bold"
              :click="() => $emit('open-omr-print')"
            />
          </div>
        </div>
      </div>

      <!-- Center-grouped Envelopes Printing Cards -->
      <div v-for="group in envelopesByCenter" :key="group.key" class="main-card rounded-2xl overflow-hidden mb-4">
        <div class="px-4 py-3 bg-slate-50 border-b border-slate-200 d-flex align-center justify-space-between flex-wrap gap-2">
          <div class="d-flex align-center gap-2 flex-wrap">
            <v-icon color="indigo" size="19">mdi-office-building-marker-outline</v-icon>
            <span class="text-subtitle-2 font-weight-black text-slate-900">
              {{ group.centerName }}
              <span v-if="group.centerCode" class="font-mono text-primary">({{ group.centerCode }})</span>
            </span>
            <v-chip size="x-small" color="primary" variant="tonal" class="font-weight-bold">
              {{ group.envelopes.length }} مظروف
            </v-chip>
            <v-chip size="x-small" color="secondary" variant="tonal" class="font-weight-bold">
              {{ group.totalSheets }} ورقة
            </v-chip>
          </div>
          <div class="d-flex align-center gap-2 flex-wrap">
            <custom-btn
              type="show"
              label="كشف تسليم المركز"
              icon="mdi-clipboard-list-outline"
              variant="tonal"
              color="indigo"
              size="small"
              class="font-weight-bold"
              :click="() => printCenterManifest(group)"
            />
            <custom-btn
              type="show"
              label="ملصقات المركز"
              icon="mdi-label-outline"
              variant="tonal"
              color="primary"
              size="small"
              class="font-weight-bold"
              :click="() => printSingleGroupLabels(group)"
            />
          </div>
        </div>

        <custom-data-table
          :headers="centerEnvHeaders"
          :items="buildGroupTableItems(group)"
          :getData="async () => buildGroupTableItems(group)"
          :hasFilter="false"
          :log="false"
          :restore="false"
          :showSelect="false"
          class="bg-transparent"
          :actionList="(env) => [
            { title_ar: 'طباعة ملصق المظروف', title_en: 'Print Label', click: () => printOneLabel(env) },
            { title_ar: 'استعراض طلاب المظروف', title_en: 'View Students', click: () => inspectEnvelopeStudents(env) },
            ...(env.status === 'planned' || env.status === 'printing'
              ? [{ title_ar: 'تأكيد اكتمال الطباعة', title_en: 'Mark Printed', click: () => confirmPrinted(env) }]
              : env.status === 'printed'
                ? [{ title_ar: 'اعتماد التغليف والختم', title_en: 'Mark Sealed', click: () => confirmSealed(env) }]
                : []),
            { title_ar: 'إعادة طباعة تالف / مفقود', title_en: 'Log Reprint', click: () => openReprintDialog(env) },
          ]"
        >
          <template v-slot:item-slot="{ item, key }">
            <template v-if="key === 'envelope_code'">
              <span class="font-mono font-weight-black text-primary">{{ item.envelope_code }}</span>
            </template>
            <template v-else-if="key === 'envelope_number'">
              <span class="font-mono">{{ item.envelope_number }} / {{ item.total_envelopes_in_center }}</span>
            </template>
            <template v-else-if="key === 'seat_range'">
              <span class="font-mono font-weight-bold">{{ item.seat_from }} ← {{ item.seat_to }}</span>
            </template>
            <template v-else-if="key === 'total_sheets'">
              <span class="font-mono">{{ item.students_count }} + {{ item.reserve_count }} = <strong>{{ item.total_sheets }}</strong></span>
            </template>
            <template v-else-if="key === 'status'">
              <v-chip size="x-small" :color="envStatusColor(item.status)" variant="flat" class="font-weight-bold">
                {{ item.status_display }}
              </v-chip>
            </template>
            <template v-else>{{ item[key] }}</template>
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
          :disabled="!envelopes.length"
          :click="() => openReprintDialog(envelopes[0])"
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
          <template v-slot:item-slot="{ item, key }">
            <template v-if="key === 'envelope_code'">
              <span class="font-mono font-weight-bold text-primary">{{ item.envelope_code }}</span>
            </template>
            <template v-else-if="key === 'seat_number'">
              <span class="font-mono font-weight-bold">{{ item.seat_number }}</span>
              <span v-if="item.student_name && item.student_name !== '-'" class="text-caption text-medium-emphasis ms-1">({{ item.student_name }})</span>
            </template>
            <template v-else-if="key === 'reason_display'">
              <v-chip size="x-small" color="warning" variant="tonal" class="font-weight-bold">{{ item.reason_display }}</v-chip>
            </template>
            <template v-else-if="key === 'created_at'">
              <span class="text-caption font-mono">{{ (item.created_at || '').slice(0, 16).replace('T', ' ') }}</span>
            </template>
            <template v-else>{{ item[key] || '—' }}</template>
          </template>
        </custom-data-table>
      </div>
    </div>

    <!-- DIALOG: PAUSE CHECKPOINT (CENTER / ENVELOPE SAFETY) -->
    <CustomDialog
      v-model="guidedPrintDialog"
      width="560"
      title="توقف أمان الطباعة — مراجعة وتغليف"
      subTitle="نظام الإيقاف التلقائي بين المراكز والمظاريف لمنع الاختلاط"
    >
      <div v-if="currentGuidedEnvelope" class="py-2">
        <v-alert type="warning" variant="tonal" class="rounded-xl mb-3" icon="mdi-pause-octagon-outline">
          <div class="font-weight-black mb-1">
            المظروف الحالي: {{ currentGuidedEnvelope.envelope_code }}
            ({{ currentGuidedEnvelope.envelope_number }} / {{ currentGuidedEnvelope.total_envelopes_in_center }})
          </div>
          <div class="text-caption">
            المركز: <strong>{{ currentGuidedEnvelope.examCenterName }}</strong>
            • الجلوس: <strong class="font-mono">{{ currentGuidedEnvelope.seat_from }} ← {{ currentGuidedEnvelope.seat_to }}</strong>
            • الإجمالي: <strong>{{ currentGuidedEnvelope.total_sheets }}</strong> ورقة
          </div>
        </v-alert>

        <div class="d-flex gap-2 flex-wrap mb-3">
          <custom-btn type="show" label="طباعة ملصق هذا المظروف" icon="mdi-label-outline" variant="tonal" color="primary" :click="() => printOneLabel(currentGuidedEnvelope)" />
          <custom-btn type="add" label="تأكيد اكتمال الطباعة" icon="mdi-check" variant="tonal" color="success" :click="() => confirmPrinted(currentGuidedEnvelope)" />
          <custom-btn type="show" label="تأكيد التغليف والختم" icon="mdi-seal" variant="tonal" color="indigo" :click="() => confirmSealed(currentGuidedEnvelope)" />
        </div>

        <v-alert
          v-if="currentGuidedEnvelope.pause_after_print"
          type="info"
          variant="tonal"
          density="compact"
          class="rounded-xl text-caption"
        >
          <strong>نقطة التوقف:</strong> {{ currentGuidedEnvelope.pause_reason }}
        </v-alert>
      </div>

      <template #actions>
        <custom-btn label="إيقاف هنا" variant="outlined" color="secondary" :click="() => guidedPrintDialog = false" />
        <custom-btn
          v-if="guidedIndex + 1 < envelopes.length"
          type="add"
          :label="`تأكيد والانتقال للمظروف التالي (${guidedIndex + 2} / ${envelopes.length})`"
          icon="mdi-arrow-left"
          color="primary"
          class="font-weight-bold"
          :click="advanceGuidedPrint"
        />
        <custom-btn
          v-else
          type="add"
          label="اكتملت جميع المظاريف"
          icon="mdi-check-decagram"
          color="success"
          class="font-weight-bold"
          :click="() => guidedPrintDialog = false"
        />
      </template>
    </CustomDialog>

    <!-- DIALOG: INSPECT ENVELOPE STUDENTS -->
    <CustomDialog
      v-model="studentsDialog"
      width="820"
      :title="`محتويات المظروف ${inspectedEnvelope?.envelope_code || ''}`"
      :subTitle="`الترتيب: ${inspectedSheetOrder === 'descending' ? 'عكسي (للآلات السريعة)' : 'تصاعدي'} — ${inspectedStudents.length} طالب`"
    >
      <custom-data-table
        :headers="inspectedStudentsHeaders"
        :items="inspectedStudentsTableItems"
        :getData="async () => inspectedStudentsTableItems"
        :hasFilter="false"
        :log="false"
        :restore="false"
        :showSelect="false"
        :actions="false"
        class="bg-transparent"
      >
        <template v-slot:item-slot="{ item, key }">
          <template v-if="key === 'envelope_serial'">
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
            variant="outlined"
            density="compact"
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
import { printEnvelopeLabels, printCenterDeliveryManifest } from '../utils/envelopePrintDocuments'

export default {
  name: 'ExamPrintEnvelopesWorkspace',

  props: {
    exam: { type: Object, required: true },
  },

  emits: ['open-questions-print', 'open-omr-print', 'envelopes-updated'],

  data() {
    return {
      loading: false,
      savingSettings: false,
      previewLoading: false,
      generating: false,
      activeStep: 2,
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
        reserve_mode: 'fixed_per_envelope',
        reserve_value: 2,
        reserve_counted_inside_capacity: false,
        envelope_numbering_mode: 'per_center',
        sheet_order: 'ascending',
        question_paper_layout: 'a3',
        omr_sheet_size: 'A5',
        include_envelope_label: true,
        envelope_label_size: 'A5',
        include_separator_sheet: true,
        include_center_manifest: true,
        header_line_1: 'الجمهورية اليمنية',
        header_line_2: 'وزارة التربية والتعليم والبحث العلمي',
        header_line_3: 'اللجنة العليا للاختبارات — لجنة المطبعة السرية المركزية',
      },
      summary: {},
      envelopes: [],
      reprintLogs: [],
      previewMode: false,
      previewEnvelopes: [],
      previewSummary: {},
      guidedPrintDialog: false,
      guidedIndex: 0,
      studentsDialog: false,
      inspectedEnvelope: null,
      inspectedSheetOrder: 'ascending',
      inspectedStudents: [],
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
        { text: 'تصاعدي (1 ← نهاية المظروف)', value: 'ascending' },
        { text: 'عكسي (نهاية المظروف ← 1 للمطابع السريعة)', value: 'descending' },
      ],
      reserveModeOptions: [
        { text: 'بدون احتياط', value: 'none' },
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
        { text: 'A5 أفقي', value: 'A5' },
        { text: 'A4 عمودي', value: 'A4' },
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
        { title: 'رمز المظروف', key: 'envelope_code', sortable: false },
        { title: 'المركز الامتحاني / اللجان', key: 'examCenterName', sortable: false },
        { title: 'رقم المظروف', key: 'envelope_number', align: 'center', sortable: false },
        { title: 'نطاق الجلوس', key: 'seat_range', align: 'center', sortable: false },
        { title: 'الأوراق (أساسي + احتياط)', key: 'total_sheets', align: 'center', sortable: false },
        { title: 'نقطة التوقف', key: 'pause_after_print', align: 'center', sortable: false },
        { title: 'الحالة', key: 'status', align: 'center', sortable: false },
      ],
      centerEnvHeaders: [
        { title: 'رمز المظروف', key: 'envelope_code', sortable: false },
        { title: 'المظروف', key: 'envelope_number', align: 'center', sortable: false },
        { title: 'نطاق الجلوس', key: 'seat_range', align: 'center', sortable: false },
        { title: 'الأوراق', key: 'total_sheets', align: 'center', sortable: false },
        { title: 'الحالة', key: 'status', align: 'center', sortable: false },
      ],
      reprintHeaders: [
        { title: 'المظروف', key: 'envelope_code', sortable: false },
        { title: 'رقم الجلوس / الطالب', key: 'seat_number', sortable: false },
        { title: 'الوثيقة', key: 'document_type_display', sortable: false },
        { title: 'السبب', key: 'reason_display', align: 'center', sortable: false },
        { title: 'الملاحظة', key: 'notes', sortable: false },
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
    presetProfileOptions() {
      return (this.availableProfiles || []).map(p => ({ text: p.name, value: p.id }))
    },

    envelopeSelectOptions() {
      return (this.envelopes || []).map(e => ({
        text: `${e.envelope_code} — ${e.examCenterName}`,
        value: e.id,
      }))
    },

    workflowSteps() {
      const envCount = this.envelopes.length
      const hasEnvs = envCount > 0
      const printedCount = this.envelopes.filter(e => ['printed', 'verified_sealed', 'dispatched'].includes(e.status)).length
      const anyPrinted = printedCount > 0
      const centersCount = this.displaySummary?.totalCenters || this.envelopesByCenter.length || 0
      const reprintsCount = this.reprintLogs.length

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
          subtitle: hasEnvs ? `طُبع ${printedCount} من ${envCount} مظروف` : 'طباعة متتابعة + ملصقات QR',
          icon: 'mdi-printer-pos-outline',
          badge: hasEnvs ? `${printedCount}/${envCount}` : null,
          done: anyPrinted && printedCount === envCount,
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

    displayedPlanRows() {
      return this.previewMode ? this.previewEnvelopes : this.envelopes
    },

    planTableItems() {
      const rows = this.displayedPlanRows || []
      return {
        results: rows,
        pagination: { count: rows.length, num_pages: 1, current_page: 1, page_size: Math.max(10, rows.length) },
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
      const rows = this.inspectedStudents || []
      return {
        results: rows,
        pagination: { count: rows.length, num_pages: 1, current_page: 1, page_size: Math.max(10, rows.length) },
      }
    },

    displaySummary() {
      return this.previewMode ? this.previewSummary : this.summary
    },

    pauseCheckpointsCount() {
      return this.displayedPlanRows.filter(e => e.pause_after_print).length
    },

    envelopesByCenter() {
      const map = new Map()
      for (const env of this.envelopes) {
        const key = `${env.exam_center_id || 'org'}-${env.examCenterName}`
        if (!map.has(key)) {
          map.set(key, {
            key,
            centerCode: env.examCenterCode || '',
            centerName: env.examCenterName || 'غير محدد',
            envelopes: [],
            totalSheets: 0,
          })
        }
        const g = map.get(key)
        g.envelopes.push(env)
        g.totalSheets += Number(env.total_sheets || 0)
      }
      return Array.from(map.values())
    },

    currentGuidedEnvelope() {
      return this.envelopes[this.guidedIndex] || null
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
    buildGroupTableItems(group) {
      const rows = group?.envelopes || []
      return {
        results: rows,
        pagination: { count: rows.length, num_pages: 1, current_page: 1, page_size: Math.max(10, rows.length) },
      }
    },

    async getPlanTableData() {
      return this.planTableItems
    },

    async getReprintTableData() {
      return this.reprintTableItems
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
      return {
        planned: 'primary',
        printing: 'amber-darken-2',
        printed: 'success',
        verified_sealed: 'indigo',
        dispatched: 'teal-darken-1',
      }[st] || 'secondary'
    },

    async loadAll() {
      if (!this.exam?.id) return
      this.loading = true
      this.previewMode = false
      try {
        const [setRes, envRes] = await Promise.all([
          examsService.getExamPrintSettings(this.exam.id),
          examsService.getExamEnvelopes(this.exam.id),
        ])
        if (setRes?.effective) {
          this.settingsForm = { ...this.settingsForm, ...setRes.effective }
          this.hasExamOverride = Boolean(setRes.has_override)
          this.availableProfiles = setRes.profiles || []
          this.selectedPresetId = setRes.effective.source_profile || setRes.effective.id
        }
        if (envRes?.success) {
          this.envelopes = envRes.envelopes || []
          this.summary = envRes.summary || {}
          this.reprintLogs = envRes.reprintLogs || []
          this.activeStep = this.envelopes.length ? 3 : 1
        }
      } catch (err) {
        console.error('Failed loading exam envelopes workspace:', err)
      } finally {
        this.loading = false
      }
    },

    applyPresetProfile(profileId) {
      const prof = this.availableProfiles.find(p => p.id === profileId)
      if (prof) {
        this.settingsForm = { ...this.settingsForm, ...prof, source_profile: prof.id }
      }
    },

    async saveExamSettings() {
      if (!this.exam?.id) return
      this.savingSettings = true
      try {
        const res = await examsService.saveExamPrintSettings(this.exam.id, this.settingsForm)
        if (res?.effective) {
          this.settingsForm = { ...this.settingsForm, ...res.effective }
          this.hasExamOverride = Boolean(res.has_override)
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
      if (!this.exam?.id) return
      this.savingSettings = true
      try {
        const res = await examsService.saveExamPrintSettings(this.exam.id, { reset_to_default: true })
        if (res?.effective) {
          this.settingsForm = { ...this.settingsForm, ...res.effective }
          this.hasExamOverride = false
        }
        if (this.$alert) this.$alert('success', { message: 'تمت العودة للإعداد الافتراضي العام.' })
      } finally {
        this.savingSettings = false
      }
    },

    async saveAndPreviewEnvelopes() {
      await this.saveExamSettings()
      this.activeStep = 2
      await this.runPreview()
    },

    async runPreview() {
      if (!this.exam?.id) return
      this.previewLoading = true
      try {
        const res = await examsService.previewExamEnvelopes(this.exam.id)
        if (res?.success) {
          this.previewMode = true
          this.previewEnvelopes = res.envelopes || []
          this.previewSummary = res.summary || {}
        }
      } catch (err) {
        const msg = err?.response?.data?.message || 'تعذر معاينة خطة المظاريف'
        if (this.$alert) this.$alert('errorData', { message: msg })
      } finally {
        this.previewLoading = false
      }
    },

    async generateEnvelopes(force = false) {
      if (!this.exam?.id) return
      this.generating = true
      try {
        const res = await examsService.generateExamEnvelopes(this.exam.id, { force })
        if (res?.success) {
          this.previewMode = false
          await this.loadAll()
          this.activeStep = 3
          this.$emit('envelopes-updated', res)
          if (this.$alert) this.$alert('success', { message: res.message })
        }
      } catch (err) {
        if (err?.response?.data?.requires_force && !force) {
          if (window.confirm('توجد مظاريف مطبوعة مسبقاً. هل تريد إعادة توليد المظاريف بشكل إجباري؟')) {
            return this.generateEnvelopes(true)
          }
        } else {
          const msg = err?.response?.data?.message || 'تعذر توليد المظاريف'
          if (this.$alert) this.$alert('errorData', { message: msg })
        }
      } finally {
        this.generating = false
      }
    },

    startGuidedPrint() {
      if (!this.envelopes.length) return
      const firstPending = this.envelopes.findIndex(e => e.status === 'planned' || e.status === 'printing')
      this.guidedIndex = firstPending >= 0 ? firstPending : 0
      this.guidedPrintDialog = true
    },

    advanceGuidedPrint() {
      if (this.guidedIndex + 1 < this.envelopes.length) {
        this.guidedIndex += 1
      }
    },

    async printOneLabel(env, isReprint = false) {
      try {
        await printEnvelopeLabels([env], this.printMeta, {
          labelSize: this.settingsForm.envelope_label_size,
          isReprint,
          includeSeparators: false,
        })
      } catch (err) {
        if (this.$alert) this.$alert('errorData', { message: err.message })
      }
    },

    async printSingleGroupLabels(group) {
      try {
        await printEnvelopeLabels(group.envelopes, this.printMeta, {
          labelSize: this.settingsForm.envelope_label_size,
          includeSeparators: this.settingsForm.include_separator_sheet,
        })
      } catch (err) {
        if (this.$alert) this.$alert('errorData', { message: err.message })
      }
    },

    async printAllEnvelopeLabels() {
      try {
        await printEnvelopeLabels(this.envelopes, this.printMeta, {
          labelSize: this.settingsForm.envelope_label_size,
          includeSeparators: this.settingsForm.include_separator_sheet,
        })
      } catch (err) {
        if (this.$alert) this.$alert('errorData', { message: err.message })
      }
    },

    async printCenterManifest(group) {
      try {
        await printCenterDeliveryManifest(group.centerName, group.centerCode, group.envelopes, this.printMeta)
      } catch (err) {
        if (this.$alert) this.$alert('errorData', { message: err.message })
      }
    },

    async inspectEnvelopeStudents(env) {
      try {
        const res = await examsService.getEnvelopeStudents(env.id)
        this.inspectedEnvelope = env
        this.inspectedSheetOrder = res.sheetOrder || 'ascending'
        this.inspectedStudents = res.students || []
        this.studentsDialog = true
      } catch (err) {
        console.error(err)
      }
    },

    async confirmPrinted(env) {
      try {
        const res = await examsService.markEnvelopePrinted(env.id, { document_type: 'all' })
        if (res?.envelope) {
          const idx = this.envelopes.findIndex(e => e.id === env.id)
          if (idx >= 0) this.envelopes.splice(idx, 1, res.envelope)
        }
        if (this.$alert) this.$alert('success', { message: res?.message || 'تم توثيق الطباعة.' })
      } catch (err) {
        console.error(err)
      }
    },

    async confirmSealed(env) {
      try {
        const res = await examsService.markEnvelopeSealed(env.id)
        if (res?.envelope) {
          const idx = this.envelopes.findIndex(e => e.id === env.id)
          if (idx >= 0) this.envelopes.splice(idx, 1, res.envelope)
        }
        if (this.$alert) this.$alert('success', { message: res?.message || 'تم اعتماد التغليف والختم.' })
      } catch (err) {
        console.error(err)
      }
    },

    openReprintDialog(env) {
      this.reprintForm = {
        envelope_id: env?.id || null,
        document_type: 'omr_sheet',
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
        const targetEnv = this.envelopes.find(e => e.id === this.reprintForm.envelope_id)
        await this.loadAll()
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

.workflow-stepper-shell {
  box-shadow: 0 4px 16px rgba(15, 23, 42, 0.04);
}

.workflow-steps-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 10px;
}

.workflow-step-card {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  text-align: right;
  padding: 12px 14px;
  border-radius: 12px;
  border: 1.5px solid rgba(148, 163, 184, 0.28);
  background: #f8fafc;
  color: #334155;
  cursor: pointer;
  transition: all 0.18s ease;
}

.workflow-step-card:hover {
  border-color: rgba(var(--v-theme-primary), 0.45);
  background: #ffffff;
  transform: translateY(-1px);
}

.workflow-step-card.is-active {
  background: rgba(var(--v-theme-primary), 0.06);
  border-color: rgb(var(--v-theme-primary));
  box-shadow: 0 4px 14px rgba(var(--v-theme-primary), 0.12);
}

.workflow-step-card.is-done {
  background: #ffffff;
  border-color: rgba(22, 163, 74, 0.35);
}

.step-index-badge {
  width: 24px;
  height: 24px;
  border-radius: 8px;
  background: #e2e8f0;
  color: #334155;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 0.76rem;
  font-weight: 900;
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  transition: all 0.18s ease;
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
  color: #64748b;
}

.workflow-step-card.is-active .step-card-icon {
  color: rgb(var(--v-theme-primary));
}

.workflow-step-card.is-done .step-card-icon {
  color: #16a34a;
}

.step-card-title {
  font-size: 0.84rem;
  font-weight: 900;
  color: #0f172a;
  line-height: 1.35;
}

.workflow-step-card.is-active .step-card-title {
  color: rgb(var(--v-theme-primary));
}

.step-card-sub {
  font-size: 0.72rem;
  font-weight: 600;
  color: #64748b;
  margin-top: 3px;
  line-height: 1.35;
}

.step-connector-arrow {
  position: absolute;
  left: -13px;
  top: 50%;
  transform: translateY(-50%);
  color: #94a3b8;
  z-index: 2;
  background: #ffffff;
  border-radius: 50%;
}

@media (max-width: 960px) {
  .workflow-steps-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 560px) {
  .workflow-steps-grid {
    grid-template-columns: 1fr;
  }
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
  background: #ffffff;
  border: 1px solid rgba(148, 163, 184, 0.28);
  box-shadow: 0 2px 8px rgba(15, 23, 42, 0.03);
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

@media (max-width: 1100px) {
  .envelope-kpi-grid {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}

@media (max-width: 640px) {
  .envelope-kpi-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

.gap-1 { gap: 4px; }
.gap-2 { gap: 8px; }
.gap-3 { gap: 12px; }
</style>
