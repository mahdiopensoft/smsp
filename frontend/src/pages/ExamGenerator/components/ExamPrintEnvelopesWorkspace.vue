<template>
  <div class="exam-envelopes-workspace">
    <!-- Top Visual Workflow Progress Stepper (Always crystal-clear for the user) -->
    <div class="rounded-xl border border-slate-200 bg-slate-50 pa-3 mb-4">
      <div class="d-flex align-center justify-space-between flex-wrap gap-2">
        <div class="d-flex align-center gap-2 flex-wrap">
          <div
            v-for="st in workflowSteps"
            :key="st.value"
            class="step-pill d-flex align-center gap-2 px-3 py-1.5 rounded-lg cursor-pointer"
            :class="{
              'is-active': activeStep === st.value,
              'is-done': st.done && activeStep !== st.value,
            }"
            @click="activeStep = st.value"
          >
            <span class="step-num">{{ st.value }}</span>
            <span class="text-caption font-weight-black">{{ st.label }}</span>
            <v-icon v-if="st.done" size="14" color="success">mdi-check-circle</v-icon>
          </div>
        </div>

        <div class="d-flex align-center gap-2">
          <v-btn
            size="small"
            variant="outlined"
            color="primary"
            rounded="lg"
            class="font-weight-bold"
            prepend-icon="mdi-cog-outline"
            :to="'/exam-print-settings'"
          >
            الإعدادات العامة
          </v-btn>
          <v-btn
            size="small"
            variant="tonal"
            color="secondary"
            rounded="lg"
            icon="mdi-refresh"
            :loading="loading"
            @click="loadAll"
          />
        </div>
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
            <v-select
              v-model="selectedPresetId"
              :items="availableProfiles"
              item-title="name"
              item-value="id"
              density="compact"
              variant="outlined"
              bg-color="white"
              hide-details
              label="تطبيق ملف إعداد محفوظ"
              style="min-width: 240px; max-width: 300px;"
              @update:model-value="applyPresetProfile"
            />
            <v-btn
              v-if="hasExamOverride"
              size="small"
              variant="text"
              color="secondary"
              @click="resetToDefaultProfile"
            >
              إعادة للافتراضي
            </v-btn>
          </div>
        </div>

        <div class="pa-4">
          <v-row dense>
            <v-col cols="12" md="4">
              <v-select
                v-model="settingsForm.packing_strategy"
                :items="[
                  { title: 'سعة ثابتة لكل مظروف داخل المركز', value: 'fixed_capacity' },
                  { title: 'مظروف مستقل لكل لجنة', value: 'by_committee' },
                  { title: 'حسب اللجنة مع التقسيم عند تجاوز السعة', value: 'hybrid' },
                ]"
                item-title="title"
                item-value="value"
                label="معيار تقسيم المظاريف"
                variant="outlined"
                density="compact"
              />
            </v-col>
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
            <v-col cols="12" md="4">
              <v-select
                v-model="settingsForm.center_boundary_mode"
                :items="[
                  { title: '⏸ إيقاف الطباعة عند نهاية كل مركز', value: 'pause_at_each_center' },
                  { title: '⏸ إيقاف الطباعة عند نهاية كل مظروف', value: 'pause_at_each_envelope' },
                  { title: '⏸ إيقاف الطباعة عند نهاية كل مديرية', value: 'pause_at_each_directorate' },
                  { title: '▶ طباعة متتالية مع ورقة فاصلة', value: 'continuous_with_separator' },
                ]"
                item-title="title"
                item-value="value"
                label="سلوك الطباعة بين المراكز والمظاريف"
                variant="outlined"
                density="compact"
              />
            </v-col>

            <v-col cols="12" md="4">
              <v-select
                v-model="settingsForm.envelope_cover_timing"
                :items="[
                  { title: 'بعد نهاية كل مظروف', value: 'after_each_envelope' },
                  { title: 'قبل بداية كل مظروف', value: 'before_each_envelope' },
                  { title: 'في ملف ملصقات مستقل', value: 'separate_file' },
                  { title: 'غلاف داخل التدفق + ملف مستقل', value: 'both' },
                ]"
                item-title="title"
                item-value="value"
                label="توقيت طباعة غلاف/ملصق المظروف"
                variant="outlined"
                density="compact"
              />
            </v-col>
            <v-col cols="12" md="4">
              <v-select
                v-model="settingsForm.remainder_policy"
                :items="[
                  { title: 'مظروف مستقل للباقي', value: 'separate_envelope' },
                  { title: 'دمج الباقي الصغير مع السابق', value: 'merge_if_small' },
                  { title: 'تقسيم متوازن بين مظاريف المركز', value: 'balanced_split' },
                ]"
                item-title="title"
                item-value="value"
                label="سياسة بقايا المظروف الأخير"
                variant="outlined"
                density="compact"
              />
            </v-col>
            <v-col cols="12" md="4">
              <v-select
                v-model="settingsForm.sheet_order"
                :items="[
                  { title: 'تصاعدي (1 ← نهاية المظروف)', value: 'ascending' },
                  { title: 'عكسي (نهاية المظروف ← 1 للمطابع السريعة)', value: 'descending' },
                ]"
                item-title="title"
                item-value="value"
                label="ترتيب خروج الأوراق"
                variant="outlined"
                density="compact"
              />
            </v-col>

            <v-col cols="12" md="3">
              <v-select
                v-model="settingsForm.reserve_mode"
                :items="[
                  { title: 'بدون احتياط', value: 'none' },
                  { title: 'عدد ثابت لكل مظروف', value: 'fixed_per_envelope' },
                  { title: 'نسبة مئوية (%)', value: 'percent_per_envelope' },
                  { title: 'عدد ثابت لكل مركز', value: 'fixed_per_center' },
                ]"
                item-title="title"
                item-value="value"
                label="أوراق الاحتياط"
                variant="outlined"
                density="compact"
              />
            </v-col>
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
            <v-col cols="12" md="3">
              <v-select
                v-model="settingsForm.question_paper_layout"
                :items="[
                  { title: 'A3 عريض (عمودين)', value: 'a3' },
                  { title: 'A4 عمودين', value: 'a4_two_col' },
                  { title: 'A4 قياسي', value: 'a4' },
                ]"
                item-title="title"
                item-value="value"
                label="مقاس ورقة الأسئلة"
                variant="outlined"
                density="compact"
              />
            </v-col>
            <v-col cols="12" md="2">
              <v-select
                v-model="settingsForm.omr_sheet_size"
                :items="['A5', 'A4']"
                label="مقاس OMR"
                variant="outlined"
                density="compact"
              />
            </v-col>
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
            <v-btn
              variant="outlined"
              color="primary"
              rounded="lg"
              class="font-weight-bold"
              prepend-icon="mdi-content-save-outline"
              :loading="savingSettings"
              @click="saveExamSettings"
            >
              حفظ الإعدادات لهذا الاختبار
            </v-btn>
            <v-btn
              variant="flat"
              color="primary"
              rounded="lg"
              class="font-weight-bold text-white"
              append-icon="mdi-arrow-left"
              :loading="savingSettings || generating"
              :disabled="!exam?.is_approved"
              @click="saveAndPreviewEnvelopes"
            >
              حفظ ومعاينة خطة المظاريف
            </v-btn>
          </div>
        </div>
      </div>
    </div>

    <!-- ═══════════════════════════════════════════════════════ -->
    <!-- STEP 2: ENVELOPES PLAN PREVIEW & GENERATION             -->
    <!-- ═══════════════════════════════════════════════════════ -->
    <div v-show="activeStep === 2">
      <!-- KPI Summary Strip -->
      <div
        class="d-grid mb-4 rounded-xl border border-slate-200 overflow-hidden bg-white"
        style="grid-template-columns: repeat(auto-fit, minmax(130px, 1fr));"
      >
        <div class="pa-3 border-e border-slate-200 text-center">
          <div class="text-h6 font-weight-black text-primary">{{ displaySummary.totalEnvelopes || 0 }}</div>
          <div class="text-caption font-weight-bold text-medium-emphasis">إجمالي المظاريف</div>
        </div>
        <div class="pa-3 border-e border-slate-200 text-center">
          <div class="text-h6 font-weight-black text-indigo">{{ displaySummary.totalCenters || 0 }}</div>
          <div class="text-caption font-weight-bold text-medium-emphasis">المراكز الامتحانية</div>
        </div>
        <div class="pa-3 border-e border-slate-200 text-center">
          <div class="text-h6 font-weight-black text-slate-900">{{ displaySummary.totalStudents || 0 }}</div>
          <div class="text-caption font-weight-bold text-medium-emphasis">الأوراق الأساسية</div>
        </div>
        <div class="pa-3 border-e border-slate-200 text-center">
          <div class="text-h6 font-weight-black text-teal-darken-1">{{ displaySummary.totalReserveSheets || 0 }}</div>
          <div class="text-caption font-weight-bold text-medium-emphasis">أوراق الاحتياط</div>
        </div>
        <div class="pa-3 text-center">
          <div class="text-h6 font-weight-black text-amber-darken-3">{{ pauseCheckpointsCount }}</div>
          <div class="text-caption font-weight-bold text-medium-emphasis">نقاط إيقاف الطباعة</div>
        </div>
      </div>

      <!-- Plan Action Toolbar -->
      <div class="d-flex align-center justify-space-between flex-wrap gap-2 mb-4">
        <div class="d-flex align-center gap-2 flex-wrap">
          <v-btn
            variant="tonal"
            color="primary"
            rounded="lg"
            class="font-weight-bold"
            prepend-icon="mdi-eye-outline"
            :loading="previewLoading"
            :disabled="!exam?.is_approved"
            @click="runPreview"
          >
            معاينة التوزيع قبل الحفظ
          </v-btn>
          <v-btn
            variant="flat"
            color="success"
            rounded="lg"
            class="font-weight-bold text-white"
            prepend-icon="mdi-package-variant-closed-plus"
            :loading="generating"
            :disabled="!exam?.is_approved"
            @click="generateEnvelopes(false)"
          >
            {{ envelopes.length ? 'إعادة توليد واعتماد المظاريف' : 'اعتماد وتوليد المظاريف الآن' }}
          </v-btn>
        </div>

        <v-btn
          v-if="envelopes.length"
          variant="flat"
          color="primary"
          rounded="lg"
          class="font-weight-bold text-white"
          append-icon="mdi-arrow-left"
          @click="activeStep = 3"
        >
          الانتقال لتنفيذ الطباعة ({{ envelopes.length }} مظروف)
        </v-btn>
      </div>

      <v-alert v-if="previewMode && previewEnvelopes.length" type="info" variant="tonal" density="compact" class="rounded-xl mb-3 text-caption">
        أنت تشاهد حالياً <strong>معاينة تجريبية</strong> لخطة المظاريف وفق السعة ({{ settingsForm.envelope_capacity }} ورقة/مظروف). اضغط <strong>«اعتماد وتوليد المظاريف الآن»</strong> لتثبيتها وتوليد أرقام التسلسل والـ QR.
      </v-alert>

      <!-- Envelopes Plan Table -->
      <div class="rounded-xl border border-slate-200 overflow-hidden bg-white">
        <v-table density="compact" class="official-env-table bg-transparent">
          <thead>
            <tr>
              <th class="text-center" style="width: 46px;">م</th>
              <th>رمز المظروف</th>
              <th>المركز الامتحاني / اللجان</th>
              <th class="text-center">رقم المظروف</th>
              <th class="text-center">نطاق الجلوس</th>
              <th class="text-center">الأوراق (أساسي + احتياط)</th>
              <th>نقطة التوقف</th>
              <th class="text-center">الحالة</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="env in displayedPlanRows" :key="env.envelope_code">
              <td class="text-center font-mono font-weight-bold">{{ env.global_sequence }}</td>
              <td class="font-mono font-weight-black text-primary">{{ env.envelope_code }}</td>
              <td>
                <div class="font-weight-bold text-body-2">
                  {{ env.examCenterName }}
                  <span v-if="env.examCenterCode" class="text-caption font-mono text-medium-emphasis">({{ env.examCenterCode }})</span>
                </div>
                <div class="text-caption text-medium-emphasis">
                  {{ env.governorateName }} / {{ env.directorateName }}
                  <span v-if="env.committees_summary?.length"> • {{ env.committees_summary.join('، ') }}</span>
                </div>
              </td>
              <td class="text-center font-mono font-weight-bold">
                {{ env.envelope_number }} / {{ env.total_envelopes_in_center }}
              </td>
              <td class="text-center font-mono font-weight-bold">
                {{ env.seat_from }} ← {{ env.seat_to }}
              </td>
              <td class="text-center font-mono">
                <span class="font-weight-black text-slate-900">{{ env.students_count }}</span>
                <span class="text-teal-darken-1 font-weight-bold"> + {{ env.reserve_count }}</span>
                <span class="text-medium-emphasis"> = {{ env.total_sheets }}</span>
              </td>
              <td>
                <v-chip
                  v-if="env.pause_after_print"
                  size="x-small"
                  color="amber-darken-3"
                  variant="tonal"
                  class="font-weight-bold"
                >
                  <v-icon start size="12">mdi-pause-circle-outline</v-icon>
                  إيقاف بعده
                </v-chip>
                <span v-else class="text-caption text-medium-emphasis">متتالي بفاصل</span>
              </td>
              <td class="text-center">
                <v-chip size="x-small" :color="envStatusColor(env.status)" variant="tonal" class="font-weight-bold">
                  {{ env.status_display || 'مُخطّط' }}
                </v-chip>
              </td>
            </tr>
            <tr v-if="!displayedPlanRows.length">
              <td colspan="8" class="text-center pa-8 text-medium-emphasis">
                لم يتم توليد مظاريف بعد — اضغط <strong>«معاينة التوزيع»</strong> أو <strong>«اعتماد وتوليد المظاريف الآن»</strong>.
              </td>
            </tr>
          </tbody>
        </v-table>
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
            <v-btn
              variant="flat"
              color="success"
              rounded="lg"
              class="font-weight-bold text-white"
              prepend-icon="mdi-play-circle-outline"
              :disabled="!envelopes.length"
              @click="startGuidedPrint"
            >
              بدء الطباعة المتتابعة بنقاط التوقف
            </v-btn>
            <v-btn
              variant="tonal"
              color="primary"
              rounded="lg"
              class="font-weight-bold"
              prepend-icon="mdi-label-multiple-outline"
              :disabled="!envelopes.length"
              @click="printAllEnvelopeLabels"
            >
              طباعة جميع ملصقات المظاريف
            </v-btn>
            <v-btn
              variant="outlined"
              color="secondary"
              rounded="lg"
              class="font-weight-bold"
              prepend-icon="mdi-file-document-outline"
              @click="$emit('open-questions-print')"
            >
              ورقة الأسئلة (600 DPI)
            </v-btn>
            <v-btn
              variant="outlined"
              color="teal-darken-1"
              rounded="lg"
              class="font-weight-bold"
              prepend-icon="mdi-checkbox-multiple-marked-outline"
              @click="$emit('open-omr-print')"
            >
              أوراق التظليل (OMR)
            </v-btn>
          </div>
        </div>
      </div>

      <!-- Center-grouped Envelopes Printing Cards -->
      <div v-for="group in envelopesByCenter" :key="group.key" class="rounded-xl border border-slate-200 bg-white overflow-hidden mb-4">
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
            <v-btn
              size="x-small"
              variant="tonal"
              color="indigo"
              class="font-weight-bold"
              prepend-icon="mdi-clipboard-list-outline"
              @click="printCenterManifest(group)"
            >
              كشف تسليم المركز
            </v-btn>
            <v-btn
              size="x-small"
              variant="tonal"
              color="primary"
              class="font-weight-bold"
              prepend-icon="mdi-label-outline"
              @click="printSingleGroupLabels(group)"
            >
              ملصقات المركز
            </v-btn>
          </div>
        </div>

        <v-table density="compact" class="official-env-table bg-transparent">
          <thead>
            <tr>
              <th>رمز المظروف</th>
              <th class="text-center">المظروف</th>
              <th class="text-center">نطاق الجلوس</th>
              <th class="text-center">الأوراق</th>
              <th class="text-center">الحالة</th>
              <th class="text-end">إجراءات الطباعة والتغليف</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="env in group.envelopes" :key="env.id">
              <td class="font-mono font-weight-black text-primary">{{ env.envelope_code }}</td>
              <td class="text-center font-mono">{{ env.envelope_number }} / {{ env.total_envelopes_in_center }}</td>
              <td class="text-center font-mono font-weight-bold">{{ env.seat_from }} ← {{ env.seat_to }}</td>
              <td class="text-center font-mono">{{ env.students_count }} + {{ env.reserve_count }} = <strong>{{ env.total_sheets }}</strong></td>
              <td class="text-center">
                <v-chip size="x-small" :color="envStatusColor(env.status)" variant="flat" class="font-weight-bold">
                  {{ env.status_display }}
                </v-chip>
              </td>
              <td class="text-end">
                <div class="d-inline-flex align-center gap-1 flex-wrap justify-end">
                  <v-btn size="x-small" variant="tonal" color="primary" prepend-icon="mdi-label-outline" @click="printOneLabel(env)">
                    ملصق
                  </v-btn>
                  <v-btn size="x-small" variant="tonal" color="secondary" prepend-icon="mdi-account-details-outline" @click="inspectEnvelopeStudents(env)">
                    الطلاب
                  </v-btn>
                  <v-btn
                    v-if="env.status === 'planned' || env.status === 'printing'"
                    size="x-small"
                    variant="flat"
                    color="success"
                    class="text-white"
                    prepend-icon="mdi-check"
                    @click="confirmPrinted(env)"
                  >
                    تأكيد الطباعة
                  </v-btn>
                  <v-btn
                    v-else-if="env.status === 'printed'"
                    size="x-small"
                    variant="flat"
                    color="indigo"
                    class="text-white"
                    prepend-icon="mdi-seal"
                    @click="confirmSealed(env)"
                  >
                    ختم وتغليف
                  </v-btn>
                  <v-btn
                    size="x-small"
                    variant="text"
                    color="warning"
                    icon="mdi-printer-alert"
                    title="إعادة طباعة تالف"
                    @click="openReprintDialog(env)"
                  />
                </div>
              </td>
            </tr>
          </tbody>
        </v-table>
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
        <v-btn
          variant="flat"
          color="warning"
          rounded="lg"
          class="font-weight-bold text-white"
          prepend-icon="mdi-printer-alert"
          :disabled="!envelopes.length"
          @click="openReprintDialog(envelopes[0])"
        >
          تسجيل وإعادة طباعة ورقة / مظروف تالف
        </v-btn>
      </div>

      <div class="rounded-xl border border-slate-200 overflow-hidden bg-white">
        <v-table density="compact" class="official-env-table bg-transparent">
          <thead>
            <tr>
              <th>المظروف</th>
              <th>رقم الجلوس / الطالب</th>
              <th>الوثيقة</th>
              <th>السبب</th>
              <th>الملاحظة</th>
              <th>الموظف</th>
              <th>التاريخ</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="log in reprintLogs" :key="log.id">
              <td class="font-mono font-weight-bold text-primary">{{ log.envelope_code }}</td>
              <td>
                <span class="font-mono font-weight-bold">{{ log.seat_number }}</span>
                <span v-if="log.student_name && log.student_name !== '-'" class="text-caption text-medium-emphasis ms-1">({{ log.student_name }})</span>
              </td>
              <td>{{ log.document_type_display }}</td>
              <td><v-chip size="x-small" color="warning" variant="tonal" class="font-weight-bold">{{ log.reason_display }}</v-chip></td>
              <td class="text-caption">{{ log.notes || '—' }}</td>
              <td class="text-caption font-weight-bold">{{ log.reprinted_by }}</td>
              <td class="text-caption font-mono">{{ (log.created_at || '').slice(0, 16).replace('T', ' ') }}</td>
            </tr>
            <tr v-if="!reprintLogs.length">
              <td colspan="7" class="text-center pa-8 text-medium-emphasis">
                لا توجد عمليات إعادة طباعة مسجلة حتى الآن — جميع المظاريف سليمة.
              </td>
            </tr>
          </tbody>
        </v-table>
      </div>
    </div>

    <!-- ═══════════════════════════════════════════════════════ -->
    <!-- DIALOG: PAUSE CHECKPOINT (CENTER / ENVELOPE SAFETY)     -->
    <!-- ═══════════════════════════════════════════════════════ -->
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
          <v-btn size="small" variant="tonal" color="primary" prepend-icon="mdi-label-outline" @click="printOneLabel(currentGuidedEnvelope)">
            طباعة ملصق هذا المظروف
          </v-btn>
          <v-btn size="small" variant="tonal" color="success" prepend-icon="mdi-check" @click="confirmPrinted(currentGuidedEnvelope)">
            تأكيد اكتمال الطباعة
          </v-btn>
          <v-btn size="small" variant="tonal" color="indigo" prepend-icon="mdi-seal" @click="confirmSealed(currentGuidedEnvelope)">
            تأكيد التغليف والختم
          </v-btn>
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
        <v-btn
          v-if="guidedIndex + 1 < envelopes.length"
          variant="flat"
          color="primary"
          rounded="lg"
          class="font-weight-bold text-white"
          append-icon="mdi-arrow-left"
          @click="advanceGuidedPrint"
        >
          تأكيد والانتقال للمظروف التالي ({{ guidedIndex + 2 }} / {{ envelopes.length }})
        </v-btn>
        <v-btn
          v-else
          variant="flat"
          color="success"
          rounded="lg"
          class="font-weight-bold text-white"
          prepend-icon="mdi-check-decagram"
          @click="guidedPrintDialog = false"
        >
          اكتملت جميع المظاريف
        </v-btn>
      </template>
    </CustomDialog>

    <!-- DIALOG: INSPECT ENVELOPE STUDENTS -->
    <CustomDialog
      v-model="studentsDialog"
      width="780"
      :title="`محتويات المظروف ${inspectedEnvelope?.envelope_code || ''}`"
      :subTitle="`الترتيب: ${inspectedSheetOrder === 'descending' ? 'عكسي (للآلات السريعة)' : 'تصاعدي'} — ${inspectedStudents.length} طالب`"
    >
      <v-table density="compact" class="official-env-table bg-transparent">
        <thead>
          <tr>
            <th class="text-center">تسلسلي المظروف</th>
            <th class="text-center">تسلسلي عام</th>
            <th class="text-center">رقم الجلوس</th>
            <th>اسم الطالب</th>
            <th class="text-center">النموذج</th>
            <th>اللجنة / المدرسة</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="st in inspectedStudents" :key="st.id">
            <td class="text-center font-mono font-weight-black text-primary">{{ st.envelope_serial }}</td>
            <td class="text-center font-mono text-caption">{{ st.global_serial }}</td>
            <td class="text-center font-mono font-weight-bold">{{ st.seatNumber }}</td>
            <td class="font-weight-bold">{{ st.studentName }}</td>
            <td class="text-center font-mono font-weight-bold text-teal-darken-1">{{ st.versionCode }}</td>
            <td class="text-caption">{{ st.committeeName }} • {{ st.schoolName }}</td>
          </tr>
        </tbody>
      </v-table>
      <template #actions>
        <custom-btn label="إغلاق" variant="outlined" color="secondary" :click="() => studentsDialog = false" />
      </template>
    </CustomDialog>

    <!-- DIALOG: LOG & PRINT DAMAGED REPRINT -->
    <CustomDialog
      v-model="reprintDialog"
      width="540"
      title="إعادة طباعة تالف / مفقود (موثّق أمنياً)"
      subTitle="تسجيل السبب في سجل الرقابة مع إمكانية طباعة النسخة البديلة"
    >
      <v-row dense class="pt-1">
        <v-col cols="12">
          <v-select
            v-model="reprintForm.envelope_id"
            :items="envelopes"
            item-title="envelope_code"
            item-value="id"
            label="المظروف المعني"
            variant="outlined"
            density="compact"
          />
        </v-col>
        <v-col cols="12" md="6">
          <v-select
            v-model="reprintForm.document_type"
            :items="[
              { title: 'ورقة إجابة (OMR)', value: 'omr_sheet' },
              { title: 'ورقة أسئلة', value: 'question_paper' },
              { title: 'ملصق مظروف', value: 'envelope_label' },
              { title: 'مظروف كامل', value: 'full_envelope' },
            ]"
            item-title="title"
            item-value="value"
            label="نوع الوثيقة"
            variant="outlined"
            density="compact"
          />
        </v-col>
        <v-col cols="12" md="6">
          <v-select
            v-model="reprintForm.reason"
            :items="[
              { title: 'انحشار ورق في الطابعة', value: 'paper_jam' },
              { title: 'تلطخ حبر أو ضعف جودة', value: 'ink_smudge' },
              { title: 'تلف أو تمزق أثناء التغليف', value: 'damaged' },
              { title: 'نقص ورقة عند الجرد', value: 'missing' },
              { title: 'تحديث بيانات طالب أو مركز', value: 'data_correction' },
              { title: 'سبب آخر', value: 'other' },
            ]"
            item-title="title"
            item-value="value"
            label="سبب إعادة الطباعة"
            variant="outlined"
            density="compact"
          />
        </v-col>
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
        <v-btn
          variant="flat"
          color="warning"
          rounded="lg"
          class="font-weight-bold text-white"
          :loading="reprintSaving"
          prepend-icon="mdi-printer-alert"
          @click="submitReprint"
        >
          توثيق وإعادة الطباعة
        </v-btn>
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
      // Guided pause print
      guidedPrintDialog: false,
      guidedIndex: 0,
      // Inspect students
      studentsDialog: false,
      inspectedEnvelope: null,
      inspectedSheetOrder: 'ascending',
      inspectedStudents: [],
      // Reprint dialog
      reprintDialog: false,
      reprintSaving: false,
      reprintForm: {
        envelope_id: null,
        document_type: 'omr_sheet',
        reason: 'damaged',
        notes: '',
        copies_count: 1,
      },
    }
  },

  computed: {
    workflowSteps() {
      const hasEnvs = this.envelopes.length > 0
      const anyPrinted = this.envelopes.some(e => ['printed', 'verified_sealed', 'dispatched'].includes(e.status))
      return [
        { value: 1, label: '1. إعدادات الطباعة والمظاريف', done: true },
        { value: 2, label: '2. خطة وتوزيع المظاريف', done: hasEnvs },
        { value: 3, label: '3. الطباعة والملصقات والتوقف', done: anyPrinted },
        { value: 4, label: '4. سجل التالف وإعادة الطباعة', done: false },
      ]
    },

    displayedPlanRows() {
      return this.previewMode ? this.previewEnvelopes : this.envelopes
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
.step-pill {
  background: rgb(var(--v-theme-surface));
  border: 1px solid rgba(148, 163, 184, 0.35);
  transition: all 0.15s ease;
}

.step-pill.is-active {
  background: rgb(var(--v-theme-primary));
  border-color: rgb(var(--v-theme-primary));
  color: #ffffff;
}

.step-pill.is-active .step-num {
  background: rgba(255, 255, 255, 0.25);
  color: #ffffff;
}

.step-pill.is-done {
  border-color: rgba(22, 163, 74, 0.45);
  background: rgba(22, 163, 74, 0.06);
}

.step-num {
  width: 20px;
  height: 20px;
  border-radius: 50%;
  background: rgba(148, 163, 184, 0.2);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 11px;
  font-weight: 900;
  font-family: monospace;
}

.official-env-table th {
  background: rgba(148, 163, 184, 0.08) !important;
  font-size: 0.78rem !important;
  font-weight: 800 !important;
}

.gap-1 { gap: 4px; }
.gap-2 { gap: 8px; }
.gap-3 { gap: 12px; }
</style>
