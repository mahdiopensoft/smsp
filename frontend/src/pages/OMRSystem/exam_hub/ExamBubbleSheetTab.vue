<template>
  <div class="exam-bubble-sheet-tab">
    <!-- Sheet Controls Bar (تصميم موحد، مدمج وهادئ بسطرين فقط يمنع التكدس والتشتت) -->
    <div class="main-card rounded-2xl pa-3 mb-3 border bg-white">
      <!-- Row 1: Setup Configuration & Primary Actions -->
      <div class="d-flex align-center justify-space-between flex-wrap gap-2 pb-3 border-b">
        <div class="d-flex align-center gap-2 flex-wrap flex-grow-1">
          <!-- Target Selection Mode -->
          <v-btn-toggle
            v-model="sheetGenerationMode"
            mandatory
            density="compact"
            color="primary"
            variant="outlined"
            rounded="lg"
          >
            <v-btn value="all_students" class="font-weight-bold px-3" prepend-icon="mdi-account-group">
              الدفعة كاملة
            </v-btn>
            <v-btn value="student" class="font-weight-bold px-3" prepend-icon="mdi-account">
              طالب محدد
            </v-btn>
            <v-btn value="blank" class="font-weight-bold px-3" prepend-icon="mdi-file-outline">
              نموذج عام
            </v-btn>
          </v-btn-toggle>

          <!-- Model Filter AutoList when all_students is active -->
          <div v-if="sheetGenerationMode === 'all_students'" style="min-width: 170px; max-width: 210px;">
            <auto-list
              v-model="filterStreamModelCode"
              name="ExamHubModel"
              :objects="modelFilterSelectOptions"
              cols="12"
              class="pa-0"
              label="تصفية النموذج"
              icon="layers-outline"
              :add="false"
              :clearable="false"
            />
          </div>

          <!-- School/Institute/College Filter AutoList (Active in all_students and student modes) -->
          <div v-if="sheetGenerationMode !== 'blank' && schoolFilterOptions.length > 1" style="min-width: 190px; max-width: 240px;">
            <auto-list
              v-model="filterSchoolName"
              name="ExamHubSchool"
              :objects="schoolFilterOptions"
              cols="12"
              class="pa-0"
              :label="institutionLabels.entityFilter"
              :icon="institutionLabels.icon.replace('mdi-', '')"
              :add="false"
            />
          </div>

          <!-- Student Picker AutoList -->
          <div v-if="sheetGenerationMode === 'student'" style="min-width: 240px; max-width: 360px;" class="flex-grow-1">
            <auto-list
              v-model="selectedStudentId"
              name="ExamHubStudent"
              :objects="studentSelectOptions"
              cols="12"
              class="pa-0"
              :add="false"
            />
          </div>

          <!-- Blank Model Picker AutoList -->
          <div v-else-if="sheetGenerationMode === 'blank'" style="min-width: 170px; max-width: 210px;">
            <auto-list
              v-model="selectedBlankVersionCode"
              name="ExamHubModel"
              :objects="blankVersionSelectOptions"
              cols="12"
              class="pa-0"
              label="اختيار النموذج"
              :add="false"
              :clearable="false"
            />
          </div>

          <!-- Layout Mode Toggle (A5 vs A4) -->
          <v-btn-toggle
            v-model="selectedSheetLayout"
            mandatory
            density="compact"
            color="primary"
            variant="outlined"
            rounded="lg"
          >
            <v-btn value="compact_a5" class="px-3" prepend-icon="mdi-card-outline">
              A5 الوزارية
            </v-btn>
            <v-btn value="full_a4" class="px-3" prepend-icon="mdi-file-document-outline">
              A4 الشاملة
            </v-btn>
          </v-btn-toggle>
        </div>

        <!-- Live Header Adjustments Toggle Button -->
        <div class="d-flex align-center gap-2">
          <custom-btn
            type="show"
            label="تعديل بيانات الترويسة"
            icon="mdi-pencil-ruler"
            color="primary"
            variant="tonal"
            class="font-weight-bold px-3"
            :click="() => { showAdjustmentsPanel = !showAdjustmentsPanel }"
          />
        </div>
      </div>

      <!-- Collapsible Live Adjustments Panel -->
      <v-expand-transition>
        <div v-if="showAdjustmentsPanel" class="my-3">
          <filter-fields label="تعديل بيانات الترويسة فورياً (تنعكس التعديلات لحظياً على كافة أوراق الطلاب قبل نقلها للطباعة)" class="main-card border-0 pa-4 rounded-2xl">
            <template #fields>
              <custom-text-field
                v-model="customCenterName"
                cols="4"
                label="اسم المركز الامتحاني / المدرسة" :max-length="100" :counter="100" :rules="[$max_length(100)]"
                icon="school-outline"
                :placeholder="activeExam?.directorate || 'المركز الامتحاني الرئيسي'"
              />
              <custom-text-field
                v-model="customDirectorate"
                cols="4"
                label="المديرية"
                icon="map-marker-outline"
                :placeholder="activeExam?.directorate || 'السبعين'"
              />
              <custom-text-field
                v-model="customGovernorate"
                cols="4"
                label="المحافظة"
                icon="map-marker-radius-outline"
                :placeholder="activeExam?.governorate || 'أمانة العاصمة'"
              />
              <custom-text-field
                v-model="customStageTitle"
                cols="6"
                label="عنوان الاختبار والمرحلة" :max-length="100" :counter="100" :rules="[$max_length(100)]"
                icon="text-box-outline"
                :placeholder="activeExam?.title || 'اختبار الشهادة العامة'"
              />
              <custom-text-field
                v-model="customExamYear"
                cols="3"
                label="العام الدراسي"
                icon="calendar-range"
                :placeholder="activeExam?.year_name || '2026'"
              />
              <v-col cols="12" md="3" class="d-flex align-center py-2">
                <custom-btn
                  type="cancel_filter"
                  :click="resetHeaderOverrides"
                  variant="tonal"
                  color="error"
                  label="استعادة البيانات الأصلية"
                  icon="mdi-restore"
                  class="font-weight-bold w-100"
                />
              </v-col>
            </template>
          </filter-fields>
        </div>
      </v-expand-transition>

      <!-- Row 2: Preview Navigation, Pagination & Zoom Controls -->
      <div class="d-flex align-center justify-space-between flex-wrap gap-2 pt-2 text-caption">
        <!-- Right side: Nav Controls & Quick Student Navigator -->
        <div v-if="sheetGenerationMode === 'all_students' && filteredStreamStudents.length > 0" class="d-flex align-center gap-2 flex-wrap">
          <div class="d-flex align-center gap-1">
            <custom-btn
              type="show"
              :isIcon="true"
              label="الورقة الأولى"
              icon="mdi-page-first"
              color="primary"
              variant="tonal"
              :disabled="currentPage <= 1"
              title="الورقة الأولى"
              :click="() => { currentPage = 1 }"
            />
            <custom-btn
              type="show"
              :isIcon="true"
              label="الورقة السابقة"
              icon="mdi-chevron-right"
              color="primary"
              variant="tonal"
              :disabled="currentPage <= 1"
              title="الورقة السابقة"
              :click="() => { currentPage-- }"
            />

            <!-- Current Page Badge -->
            <div class="px-2 py-0.5 bg-grey-lighten-4 border rounded font-mono font-weight-black d-flex align-center gap-1">
              <span class="text-medium-emphasis">ورقة</span>
              <span class="text-primary">{{ currentPage }}</span>
              <span class="text-medium-emphasis">من</span>
              <span>{{ totalPages }}</span>
            </div>

            <custom-btn
              type="show"
              :isIcon="true"
              label="الورقة التالية"
              icon="mdi-chevron-left"
              color="primary"
              variant="tonal"
              :disabled="currentPage >= totalPages"
              title="الورقة التالية"
              :click="() => { currentPage++ }"
            />
            <custom-btn
              type="show"
              :isIcon="true"
              label="الورقة الأخيرة"
              icon="mdi-page-last"
              color="primary"
              variant="tonal"
              :disabled="currentPage >= totalPages"
              title="الورقة الأخيرة"
              :click="() => { currentPage = totalPages }"
            />
          </div>

          <!-- Jump to Student Direct AutoList -->
          <div style="min-width: 200px; max-width: 260px;">
            <auto-list
              v-model="jumpToStudentIndex"
              name="ExamHubStudent"
              :objects="studentJumpOptions"
              cols="12"
              class="pa-0"
              label="انتقال مباشر لطالب"
              :add="false"
              @update:model-value="onJumpToStudent"
            />
          </div>

          <!-- Per-Page Display Selector -->
          <div class="d-flex align-center gap-1 text-medium-emphasis">
            <span class="font-weight-bold">العرض:</span>
            <v-btn-toggle
              v-model="perPage"
              mandatory
              density="compact"
              color="primary"
              variant="outlined"
              rounded="lg"
            >
              <v-btn :value="1" class="font-weight-bold px-1.5" size="x-small" title="ورقة واحدة (فائقة السرعة والخفة)">
                1
              </v-btn>
              <v-btn :value="2" class="font-weight-bold px-1.5" size="x-small">
                2
              </v-btn>
              <v-btn :value="5" class="font-weight-bold px-1.5" size="x-small">
                5
              </v-btn>
              <v-btn :value="10" class="font-weight-bold px-1.5" size="x-small" title="عشر أوراق">
                10
              </v-btn>
            </v-btn-toggle>
          </div>
        </div>
        <div v-else class="text-caption font-weight-bold text-medium-emphasis">
          {{ sheetGenerationMode === 'student' ? (activeSheetStudent?.student_name || 'طالب محدد') : `ورقة عامة — النموذج ${selectedBlankVersionCode}` }}
        </div>

        <!-- Left side: Status & Zoom Controls -->
        <div class="d-flex align-center gap-2">
          <span class="text-caption font-weight-bold text-success-darken-2 d-flex align-center gap-1">
            <v-icon size="15" color="success">mdi-check-decagram-outline</v-icon>
            {{ filteredStreamStudents.length }} ورقة جاهزة
          </span>

          <!-- Zoom Controls with Quick Presets -->
          <div class="d-flex align-center bg-grey-lighten-4 rounded-lg px-1.5 py-0.5 border gap-1">
            <custom-btn
              type="show"
              label="ملاءمة"
              icon=""
              :color="sheetZoomLevel <= 0.85 ? 'primary' : 'medium-emphasis'"
              variant="text"
              class="font-weight-bold px-1.5"
              title="ملاءمة كاملة للشاشة"
              :click="() => { sheetZoomLevel = 0.78 }"
            />
            <v-divider vertical class="my-1" />
            <custom-btn
              type="show"
              :isIcon="true"
              icon="mdi-minus"
              variant="text"
              :disabled="sheetZoomLevel <= 0.5"
              :click="() => { sheetZoomLevel = Math.max(0.5, Number((sheetZoomLevel - 0.1).toFixed(2))) }"
            />
            <span class="text-caption font-weight-bold px-1 font-mono" style="min-width: 32px; text-align: center;">
              {{ Math.round(sheetZoomLevel * 100) }}%
            </span>
            <custom-btn
              type="show"
              :isIcon="true"
              icon="mdi-plus"
              variant="text"
              :disabled="sheetZoomLevel >= 2.0"
              :click="() => { sheetZoomLevel = Math.min(2.0, Number((sheetZoomLevel + 0.1).toFixed(2))) }"
            />
          </div>

        </div>
      </div>
    </div>

    <!-- Live OMR Sheet Artboard Canvas -->
    <div class="omr-preview-viewport pa-2 pa-md-3 rounded-2xl border text-center">
      <!-- ALL STUDENTS BATCH STREAM -->
      <div
        v-if="sheetGenerationMode === 'all_students'"
        ref="batchStreamRef"
        class="all-sheets-stream w-100 d-flex flex-column align-center gap-6"
      >
        <div v-if="!examDetails?.registered_students?.length" class="text-center py-12">
          <v-avatar size="56" color="grey-lighten-2" class="mb-3">
            <v-icon size="32" color="medium-emphasis">mdi-account-off-outline</v-icon>
          </v-avatar>
          <div class="text-subtitle-1 font-weight-bold mb-1">لا يوجد طلاب مسجلون في هذا الاختبار حتى الآن</div>
          <div class="text-caption text-medium-emphasis mb-4">يمكنك توليد وتعبئة طلاب تجريبيين للاختبار لمعاينة وطباعة أوراقهم</div>
          <custom-btn
            type="show"
            label="توليد كشف طلاب تجريبي للاختبار"
            icon="mdi-account-plus"
            color="primary"
            variant="flat"
            :click="() => { () => $emit('seed-students') }"
          />
        </div>

        <template v-else>
          <div
            v-for="(st, sIndex) in paginatedStudents"
            :key="`stream-sheet-${st.id}-${selectedSheetLayout}`"
            class="sheet-page-card bg-white position-relative text-start mb-6"
            :style="sheetArtboardStyle"
          >
            <!-- Page Indicator Banner (Hidden on Print) -->
            <div class="d-print-none sheet-page-header px-4 py-2 border-b d-flex align-center justify-space-between text-body-2 font-weight-bold">
              <div class="d-flex align-center gap-2 flex-wrap">
                <v-avatar color="primary" variant="flat" size="26" class="text-caption font-weight-black text-white">
                  {{ st.model_code || 'A' }}
                </v-avatar>
                <span class="text-high-emphasis">
                  الطالب: <strong class="text-primary font-weight-black">{{ st.student_name }}</strong>
                </span>
                <span class="text-medium-emphasis text-caption">
                  | رقم الجلوس: <strong class="text-dark font-mono font-weight-bold">{{ st.seat_number }}</strong>
                </span>
                <span v-if="st.secret_number" class="text-medium-emphasis text-caption">
                  | سري: <strong class="font-mono">{{ st.secret_number }}</strong>
                </span>
              </div>
              <v-chip size="small" color="primary" variant="tonal" class="font-weight-black font-mono">
                ورقة {{ getRealStudentIndex(sIndex) }} من {{ filteredStreamStudents.length }}
              </v-chip>
            </div>

            <!-- Sheet Content Wrapper with Even Paper Margins -->
            <div class="sheet-content-wrapper">
              <YemeniAuditReportSheet
                v-if="selectedSheetLayout === 'full_a4'"
                :student-name="st.student_name"
                :seat-number="st.seat_number"
                :serial-number="st.secret_number || st.model_code"
                :model-code="st.model_code || 'A'"
                :form-number="st.model_code || 'A'"
                :exam-subject="activeExam?.subject_name || 'الرياضيات'"
                :exam-stage-title="customStageTitle || (activeExam?.stage_name ? `اختبار ${activeExam.stage_name}` : (activeExam?.title || 'اختبار الشهادة الثانوية العامة (القسم العلمي)'))"
                :exam-year="customExamYear || activeExam?.year_name || '2026'"
                :center-name="customCenterName || st.center_name || st.school_name || activeExam?.directorate || 'المركز الاختباري الرئيسي'"
                :center-code="st.center_code || st.school_id || activeExam?.id || '101'"
                :governorate="customGovernorate || st.governorate || activeExam?.governorate || 'أمانة العاصمة'"
                :directorate="customDirectorate || st.directorate || activeExam?.directorate || 'السبعين'"
                :barcode-value="st.barcode_value || `EXAM_${activeExam?.id}_VER_${st.model_code || 'A'}_SEAT_${st.seat_number}`"
                :qr-value="st.qr_value || `${activeExam?.uniqueCode}|${st.model_code || 'A'}|${st.seat_number}`"
                :total-questions="getQuestionsCountForVersion(st.model_code)"
                :sections="getSectionsForVersion(st.model_code)"
              />

              <YemeniMinistrySheet
                v-else
                layout-mode="compact_a5"
                :student-name="st.student_name"
                :seat-number="st.seat_number"
                :serial-number="st.secret_number || st.model_code"
                :model-code="st.model_code || 'A'"
                :exam-subject="activeExam?.subject_name || 'الرياضيات'"
                :exam-stage-title="customStageTitle || (activeExam?.stage_name ? `اختبار ${activeExam.stage_name}` : (activeExam?.title || 'اختبار الشهادة الثانوية العامة (القسم العلمي)'))"
                :exam-year="customExamYear || activeExam?.year_name || '2026'"
                :center-name="customCenterName || st.center_name || st.school_name || activeExam?.directorate || 'المركز الامتحاني الرئيسي'"
                :governorate="customGovernorate || activeExam?.governorate || 'أمانة العاصمة'"
                :directorate="customDirectorate || st.directorate || activeExam?.directorate || 'السبعين'"
                :barcode-value="st.barcode_value || `EXAM_${activeExam?.id}_VER_${st.model_code || 'A'}_SEAT_${st.seat_number}`"
                :qr-value="st.qr_value || `${activeExam?.uniqueCode}|${st.model_code || 'A'}|${st.seat_number}`"
                :total-questions="getQuestionsCountForVersion(st.model_code)"
                :sections="getSectionsForVersion(st.model_code)"
                :interactive="false"
              />
            </div>
          </div>
        </template>
      </div>

      <!-- SINGLE SHEET CANVAS -->
      <div
        v-else
        ref="sheetArtboardRef"
        class="sheet-artboard-container bg-white position-relative"
        :style="sheetArtboardStyle"
      >
        <div class="sheet-content-wrapper">
          <YemeniAuditReportSheet
            v-if="selectedSheetLayout === 'full_a4'"
            :key="`audit-sheet-${activeSheetStudent?.id || selectedBlankVersionCode}`"
            :student-name="sheetGenerationMode === 'student' ? (activeSheetStudent?.student_name || '................................') : '................................'"
            :seat-number="sheetGenerationMode === 'student' ? (activeSheetStudent?.seat_number || '................') : '................'"
            :serial-number="sheetGenerationMode === 'student' ? (activeSheetStudent?.secret_number || '101') : activeSheetModelCode"
            :model-code="activeSheetModelCode"
            :form-number="activeSheetModelCode"
            :exam-subject="activeExam?.subject_name || 'الرياضيات'"
            :exam-stage-title="activeExam?.stage_name ? `اختبار ${activeExam.stage_name}` : (activeExam?.title || 'اختبار الشهادة الثانوية العامة (القسم العلمي)')"
            :exam-year="activeExam?.year_name || '2026'"
            :center-name="activeSheetStudent?.center_name || activeSheetStudent?.school_name || activeExam?.directorate || 'المركز الاختباري الرئيسي'"
            :center-code="activeSheetStudent?.center_code || activeSheetStudent?.school_id || activeExam?.id || '101'"
            :governorate="activeSheetStudent?.governorate || activeExam?.governorate || 'أمانة العاصمة'"
            :directorate="activeSheetStudent?.directorate || activeExam?.directorate || 'السبعين'"
            :barcode-value="activeSheetBarcode"
            :qr-value="activeSheetQr"
            :total-questions="activeModelQuestionsCount"
            :sections="activeExamSections"
            :answer-key="activeSheetAnswerKey"
            :question-marks="activeSheetQuestionMarks"
          />

          <YemeniMinistrySheet
            v-else
            :key="`compact-sheet-${activeSheetStudent?.id || selectedBlankVersionCode}`"
            layout-mode="compact_a5"
            :student-name="sheetGenerationMode === 'student' ? (activeSheetStudent?.student_name || '................................') : '................................'"
            :seat-number="sheetGenerationMode === 'student' ? (activeSheetStudent?.seat_number || '................') : '................'"
            :serial-number="sheetGenerationMode === 'student' ? (activeSheetStudent?.secret_number || '101') : activeSheetModelCode"
            :model-code="activeSheetModelCode"
            :exam-subject="activeExam?.subject_name || 'الرياضيات'"
            :exam-year="activeExam?.year_name || '2026'"
            :center-name="activeSheetStudent?.center_name || activeSheetStudent?.school_name || activeExam?.directorate || 'المركز الامتحاني الرئيسي'"
            :governorate="activeExam?.governorate || 'أمانة العاصمة'"
            :directorate="activeSheetStudent?.directorate || activeExam?.directorate || 'السبعين'"
            :barcode-value="activeSheetBarcode"
            :qr-value="activeSheetQr"
            :total-questions="activeModelQuestionsCount"
            :sections="activeExamSections"
            :interactive="true"
          />
        </div>
      </div>
    </div>

    <!-- Bottom Pagination (Only when showing multiple sheets per page) -->
    <div
      v-if="sheetGenerationMode === 'all_students' && totalPages > 1 && perPage > 1"
      class="d-flex align-center justify-center gap-2 mt-3"
    >
      <v-pagination
        v-model="currentPage"
        :length="totalPages"
        total-visible="7"
        density="compact"
        rounded="lg"
        active-color="primary"
      />
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch, nextTick, shallowRef } from 'vue'
import api from '@/services/omr/client.js'
import YemeniMinistrySheet from '@/components/omr_templates/YemeniMinistrySheet.vue'
import YemeniAuditReportSheet from '@/components/omr_templates/YemeniAuditReportSheet.vue'

const props = defineProps({
  activeExam: { type: Object, default: () => ({}) },
  examDetails: { type: Object, default: () => ({}) },
})

const emit = defineEmits([
  'seed-students',
  'refresh-details',
])

const sheetGenerationMode = ref('all_students')
const selectedStudentId = ref(null)
const selectedBlankVersionCode = ref('A')
const selectedSheetLayout = ref('compact_a5')
const sheetArtboardRef = ref(null)
const batchStreamRef = ref(null)
const filterStreamModelCode = ref('all')

const modelFilterSelectOptions = computed(() => {
  const total = props.examDetails?.registered_students?.length || 0
  const list = [
    { title: `كل النماذج (${total})`, value: 'all' }
  ]
  ;(props.examDetails?.versions || []).forEach(v => {
    list.push({ title: `النموذج ${v.versionCode}`, value: v.versionCode })
  })
  return list
})

// ─── Pagination Controls for High Performance ───
const currentPage = ref(1)
const perPage = ref(1) // Default to 1 sheet for ultra-fast rendering & zero lag!
const jumpToStudentIndex = ref(null)

const customCenterName = ref('')
const customDirectorate = ref('')
const customGovernorate = ref('')
const customExamYear = ref('')
const customStageTitle = ref('')
const showAdjustmentsPanel = ref(false)

const sheetZoomLevel = ref(0.72) // Slightly smaller default = faster render on slow devices

const isA4 = computed(() => selectedSheetLayout.value === 'full_a4')
const sheetArtboardStyle = computed(() => {
  // A4 Portrait: 210 x 297 mm -> base width ~780px
  // A5 Landscape: 210 x 148.5 mm -> base width ~860px
  const baseWidth = isA4.value ? 780 : 860
  const scaledWidth = Math.round(baseWidth * sheetZoomLevel.value)

  return {
    width: '100%',
    maxWidth: `${scaledWidth}px`,
    margin: '0 auto',
    transformOrigin: 'top center',
    transition: 'max-width 0.25s cubic-bezier(0.4, 0, 0.2, 1)',
  }
})

const institutionType = computed(() => {
  return props.activeExam?.institution_type || props.examDetails?.institution_type || props.examDetails?.exam?.institution_type || 'school'
})

const institutionLabels = computed(() => {
  const type = institutionType.value
  if (type === 'university') {
    return {
      entityFilter: 'تصفية بالكلية / القسم',
      entityAll: 'كافة الكليات المشمولة',
      icon: 'mdi-domain'
    }
  } else if (type === 'institute') {
    return {
      entityFilter: 'تصفية بالمعهد / المركز التدريبي',
      entityAll: 'كافة المعاهد المشمولة',
      icon: 'mdi-wrench-clock'
    }
  }
  return {
    entityFilter: 'تصفية بالمدرسة / المركز الامتحاني',
    entityAll: 'كافة المدارس المشمولة',
    icon: 'mdi-school-outline'
  }
})

const filterSchoolName = ref(null)

const schoolFilterOptions = computed(() => {
  const map = new Map()
  const students = props.examDetails?.registered_students || []
  students.forEach(s => {
    if (s.school_name) {
      if (!map.has(s.school_name)) {
        map.set(s.school_name, { title: s.school_name, value: s.school_name, count: 1 })
      } else {
        map.get(s.school_name).count++
      }
    }
  })
  return Array.from(map.values()).map(s => ({
    title: `${s.title} (${s.count} طالب)`,
    value: s.value
  }))
})

const filteredStreamStudents = computed(() => {
  let list = props.examDetails?.registered_students || []
  if (filterStreamModelCode.value && filterStreamModelCode.value !== 'all') {
    list = list.filter(st => (st.model_code || 'A') === filterStreamModelCode.value)
  }
  if (filterSchoolName.value) {
    list = list.filter(st => st.school_name === filterSchoolName.value)
  }
  return list
})

// Total pages computation
const totalPages = computed(() => {
  return Math.ceil(filteredStreamStudents.value.length / perPage.value) || 1
})

// Current slice of students for preview — max 10 per page for performance
const paginatedStudents = computed(() => {
  const start = (currentPage.value - 1) * perPage.value
  return filteredStreamStudents.value.slice(start, start + perPage.value)
})

const getRealStudentIndex = (sIndex) => {
  return (currentPage.value - 1) * perPage.value + sIndex + 1
}

const studentJumpOptions = computed(() => {
  return filteredStreamStudents.value.map((st, idx) => {
    const pageNum = Math.floor(idx / perPage.value) + 1
    return {
      title: `${idx + 1}. ${st.student_name} (جلوس: ${st.seat_number} | نموذج: ${st.model_code || 'A'})`,
      value: pageNum,
    }
  })
})

const onJumpToStudent = (targetPage) => {
  if (targetPage) {
    currentPage.value = targetPage
  }
}

watch([filterStreamModelCode, filterSchoolName, perPage], () => {
  currentPage.value = 1
  jumpToStudentIndex.value = null
})

const resetHeaderOverrides = () => {
  customCenterName.value = ''
  customDirectorate.value = ''
  customGovernorate.value = ''
  customExamYear.value = ''
  customStageTitle.value = ''
}

const versionCodeOptions = computed(() => {
  if (props.examDetails?.versions && Array.isArray(props.examDetails.versions)) {
    return props.examDetails.versions.map(v => v.versionCode || 'A')
  }
  return ['A', 'B', 'C', 'D']
})

const blankVersionSelectOptions = computed(() => {
  return versionCodeOptions.value.map(code => ({
    title: `النموذج ${code}`,
    value: code,
  }))
})

const studentSelectOptions = computed(() => {
  return filteredStreamStudents.value.map(st => ({
    title: `${st.student_name} — جلوس: ${st.seat_number} (نموذج ${st.model_code || 'A'})`,
    value: st.id,
  }))
})

const getQuestionsCountForVersion = (versionCode) => {
  const v = props.examDetails?.versions?.find(ver => ver.versionCode === versionCode) ||
            props.examDetails?.versions?.[0]
  if (v?.questions?.length) return v.questions.length
  if (v?.questionsCount) return v.questionsCount
  return props.activeExam?.total_questions || 20
}

const getSectionsForVersion = (versionCode) => {
  const v = props.examDetails?.versions?.find(ver => ver.versionCode === versionCode) ||
            props.examDetails?.versions?.[0]
  const qList = v?.questions || []
  const total = qList.length || v?.questionsCount || props.activeExam?.total_questions || 20
  let tfCount = 0
  let mcqCount = 0

  qList.forEach(q => {
    const typeStr = String(q.questionType || q.question_type || q.type || '').toLowerCase()
    if (typeStr.includes('true') || typeStr.includes('false') || typeStr.includes('صح') || typeStr.includes('خطأ')) {
      tfCount++
    } else {
      mcqCount++
    }
  })

  // If no detailed question records found, use standard ministerial distribution
  if (tfCount === 0 && mcqCount === 0) {
    if (total <= 20) {
      tfCount = Math.min(10, Math.floor(total / 2))
      mcqCount = total - tfCount
    } else {
      tfCount = 20
      mcqCount = total - 20
    }
  }

  if (tfCount > 0 && mcqCount > 0) {
    const tfAvg = qList.filter(q => String(q.questionType || q.question_type || '').toLowerCase().includes('true') || String(q.questionType || q.question_type || '').toLowerCase().includes('صح')).reduce((acc, q) => acc + (parseFloat(q.assignedMark || q.mark) || 1), 0) / Math.max(1, tfCount)
    const mcqAvg = qList.filter(q => !String(q.questionType || q.question_type || '').toLowerCase().includes('true') && !String(q.questionType || q.question_type || '').toLowerCase().includes('صح')).reduce((acc, q) => acc + (parseFloat(q.assignedMark || q.mark) || 1), 0) / Math.max(1, mcqCount)
    return [
      { id: 'sec1', title: 'القسم الأول: أسئلة الصواب والخطأ', type: 'true_false', from_q: 1, to_q: tfCount, choices: ['صح', 'خطأ'], mark: Math.round(tfAvg * 10) / 10 },
      { id: 'sec2', title: 'القسم الثاني: أسئلة الاختيار من متعدد', type: 'mcq', from_q: tfCount + 1, to_q: total, choices: ['1', '2', '3', '4'], mark: Math.round(mcqAvg * 10) / 10 }
    ]
  } else if (tfCount > 0) {
    const avg = qList.reduce((acc, q) => acc + (parseFloat(q.assignedMark || q.mark) || 1), 0) / Math.max(1, total)
    return [
      { id: 'sec1', title: 'أسئلة الصواب والخطأ', type: 'true_false', from_q: 1, to_q: total, choices: ['صح', 'خطأ'], mark: Math.round(avg * 10) / 10 }
    ]
  } else {
    const avg = qList.reduce((acc, q) => acc + (parseFloat(q.assignedMark || q.mark) || 1), 0) / Math.max(1, total)
    return [
      { id: 'sec1', title: 'أسئلة الاختيار من متعدد', type: 'mcq', from_q: 1, to_q: total, choices: ['1', '2', '3', '4'], mark: Math.round(avg * 10) / 10 }
    ]
  }
}

const activeSheetStudent = computed(() => {
  if (sheetGenerationMode.value !== 'student') return null
  if (!selectedStudentId.value && props.examDetails?.registered_students?.length) {
    return props.examDetails.registered_students[0]
  }
  return props.examDetails?.registered_students?.find(s => s.id === selectedStudentId.value) || null
})

const activeSheetModelCode = computed(() => {
  if (sheetGenerationMode.value === 'blank') {
    return selectedBlankVersionCode.value || 'A'
  }
  return activeSheetStudent.value?.model_code || 'A'
})

const activeSheetBarcode = computed(() => {
  const examId = props.activeExam?.id || 'EXAM'
  const model = activeSheetModelCode.value
  const seat = activeSheetStudent.value?.seat_number || 'BLANK'
  return activeSheetStudent.value?.barcode_value || `EXAM_${examId}_VER_${model}_SEAT_${seat}`
})

const activeSheetQr = computed(() => {
  const code = props.activeExam?.uniqueCode || 'EXAM'
  const model = activeSheetModelCode.value
  const seat = activeSheetStudent.value?.seat_number || 'BLANK'
  return activeSheetStudent.value?.qr_value || `${code}|${model}|${seat}`
})

const activeModelQuestionsCount = computed(() => {
  return getQuestionsCountForVersion(activeSheetModelCode.value)
})

const activeExamSections = computed(() => {
  return getSectionsForVersion(activeSheetModelCode.value)
})

const activeSheetAnswerKey = computed(() => {
  if (!props.examDetails?.versions) return {}
  const v = props.examDetails.versions.find(x => x.versionCode === activeSheetModelCode.value) || props.examDetails.versions[0]
  return v?.answerKey || v?.answer_key || {}
})

const activeSheetQuestionMarks = computed(() => {
  if (!props.examDetails?.versions) return {}
  const v = props.examDetails.versions.find(x => x.versionCode === activeSheetModelCode.value) || props.examDetails.versions[0]
  if (!v || !v.questions) return {}
  const marks = {}
  v.questions.forEach((q, idx) => {
    marks[q.orderIndex || q.id || idx + 1] = parseFloat(q.assignedMark || q.mark) || 1
  })
  return marks
})

defineExpose({
  setStudent: (studentId) => {
    selectedStudentId.value = studentId
    sheetGenerationMode.value = 'student'
  },
  setMode: (mode) => {
    sheetGenerationMode.value = mode
  },
  getPrintableElement: () => {
    return sheetArtboardRef.value?.querySelector('.yemeni-audit-report-sheet') ||
           sheetArtboardRef.value?.querySelector('svg.yemeni-ministry-sheet-svg') ||
           sheetArtboardRef.value?.querySelector('svg')
  },
  selectedSheetLayout,
  customCenterName,
  customDirectorate,
  customGovernorate,
  customExamYear,
  customStageTitle,
})
</script>

<style scoped>
.main-card {
  background: rgb(var(--v-theme-surface)) !important;
  border: 1px solid rgba(var(--v-border-color), 0.12);
  box-shadow: 0 4px 15px rgba(0, 0, 0, 0.03);
}
.omr-preview-viewport {
  min-height: 520px;
  background: #f1f5f9;
  border-color: #e2e8f0 !important;
  display: flex;
  flex-direction: column;
  align-items: center;
}

.sheet-page-card,
.sheet-artboard-container {
  display: block;
  background: #ffffff;
  border-radius: 12px;
  box-shadow: 0 10px 25px -5px rgba(0, 0, 0, 0.08), 0 8px 10px -6px rgba(0, 0, 0, 0.04), 0 0 0 1px rgba(0, 0, 0, 0.06);
  margin: 0 auto;
}

.sheet-page-header {
  background-color: #f8fafc;
  border-bottom: 1px solid #e2e8f0;
  border-top-left-radius: 12px;
  border-top-right-radius: 12px;
}

.sheet-content-wrapper {
  padding: 12px 14px 22px 14px;
  background: #ffffff;
  border-bottom-left-radius: 12px;
  border-bottom-right-radius: 12px;
}

/* Ensure SVG sheets fill 100% of the wrapper with natural aspect ratio and clean margins */
.sheet-content-wrapper :deep(svg.yemeni-ministry-sheet-svg) {
  width: 100% !important;
  height: auto !important;
  max-width: 100% !important;
  display: block;
  margin: 0 auto;
  filter: none !important; /* Remove fuzzy filter drop-shadow to keep border lines razor-sharp */
}

.sheet-content-wrapper :deep(.yemeni-audit-report-sheet) {
  width: 100% !important;
  box-sizing: border-box;
}

.omr-preview-viewport::-webkit-scrollbar {
  width: 8px;
  height: 8px;
}
.omr-preview-viewport::-webkit-scrollbar-thumb {
  background: #cbd5e1;
  border-radius: 4px;
}
.omr-preview-viewport::-webkit-scrollbar-thumb:hover {
  background: #94a3b8;
}

.font-mono {
  font-family: monospace, monospace;
}
.gap-2 { gap: 8px; }
.gap-3 { gap: 12px; }
.gap-6 { gap: 24px; }
</style>
