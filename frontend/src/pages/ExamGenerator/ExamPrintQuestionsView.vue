<template>
  <div class="qb-print-questions-v4" :class="dialogMode ? 'is-dialog-mode' : 'pa-4 pa-md-6'">
    <!-- Non-printable Compact Grouped Action Header (Teleports cleanly into unified dialog card when merged) -->
    <Teleport :to="toolbarTarget || 'body'" :disabled="!isMergedToolbar">
      <div
        class="d-print-none"
        :class="isMergedToolbar ? 'w-100' : (dialogMode ? 'main-card sticky-dialog-toolbar mb-2 pa-2 px-3 rounded-xl' : 'main-card mb-4 pa-3 px-4 rounded-2xl')"
      >
        <div class="d-flex align-center justify-space-between flex-wrap gap-2">
          <!-- Standalone Title (Page mode) OR Layout Toggles (Merged Dialog mode) -->
          <div v-if="!dialogMode" class="d-flex align-center">
            <back-to class="me-2" @click="router.back()" />
            <v-avatar size="40" color="primary" variant="tonal" class="me-3 rounded-xl">
              <v-icon size="22">mdi-file-document-edit-outline</v-icon>
            </v-avatar>
            <div>
              <h1 class="text-h6 font-weight-black mb-0">معاينة وطباعة ورقة الأسئلة الرسمية</h1>
              <span class="text-caption text-medium-emphasis">
                {{ exam?.title || 'ورقة الاختبار الوزارية المعتمدة بالمليمتر' }}
                <template v-if="activeVersionLabel"> • {{ activeVersionLabel }}</template>
              </span>
            </div>
          </div>

          <div v-else class="d-flex align-center gap-2 flex-wrap">
            <!-- Group 1: Paper Layout Mode (Unified Segmented Bar matching Key & OMR tabs) -->
            <div class="segmented-mode-bar pa-1 rounded-xl">
              <button type="button" class="segmented-mode-btn font-weight-bold" :class="{ 'is-active': viewMode === 'official_a3' }" @click="viewMode = 'official_a3'">
                <v-icon size="15">mdi-book-open-page-variant-outline</v-icon>
                <span>A3 وزاري</span>
              </button>
              <button type="button" class="segmented-mode-btn font-weight-bold" :class="{ 'is-active': viewMode === 'official_a4' }" @click="viewMode = 'official_a4'">
                <v-icon size="15">mdi-file-outline</v-icon>
                <span>A4 صفحتان</span>
              </button>
            </div>

            <!-- Group 2: Paper Display Settings Menu (only when printing/editing, hidden in previewOnly) -->
            <v-menu v-if="exam && !previewOnly" v-model="settingsMenuOpen" :close-on-content-click="false" location="bottom end" offset="6">
              <template #activator="{ props: menuProps }">
                <v-btn v-bind="menuProps" size="small" variant="tonal" color="secondary" rounded="lg" prepend-icon="mdi-tune-variant" append-icon="mdi-chevron-down" class="font-weight-bold px-3 toolbar-action-btn">
                  إعدادات الورقة
                </v-btn>
              </template>
              <v-card rounded="xl" elevation="8" class="border-subtle pa-4" min-width="320" max-width="360">
                <div class="d-flex align-center gap-2 mb-3 pb-2 border-b">
                  <v-icon size="18" color="primary">mdi-tune-variant</v-icon>
                  <span class="text-subtitle-2 font-weight-black">خيارات عرض وتنسيق الورقة</span>
                </div>
                <div class="d-flex flex-column gap-3">
                  <div class="d-flex align-center justify-space-between">
                    <span class="text-body-2 font-weight-medium">سطر بيانات الطالب</span>
                    <v-switch v-model="showStudentBar" density="compact" color="primary" hide-details inset />
                  </div>
                  <div class="d-flex align-center justify-space-between">
                    <span class="text-body-2 font-weight-medium">العلامة المائية</span>
                    <v-switch v-model="showWatermark" density="compact" color="primary" hide-details inset />
                  </div>
                  <v-divider />
                  <div>
                    <div class="text-caption font-weight-bold text-medium-emphasis mb-2">الآلة الحاسبة</div>
                    <v-btn-toggle v-model="calculatorPolicy" mandatory density="compact" color="primary" variant="outlined" rounded="lg" class="w-100">
                      <v-btn value="none" size="small" class="flex-grow-1 font-weight-bold">بدون</v-btn>
                      <v-btn value="allowed" size="small" class="flex-grow-1 font-weight-bold">يُسمح</v-btn>
                      <v-btn value="prohibited" size="small" class="flex-grow-1 font-weight-bold">يُمنع</v-btn>
                    </v-btn-toggle>
                  </div>
                  <div>
                    <div class="text-caption font-weight-bold text-medium-emphasis mb-2">كثافة الأسطر</div>
                    <v-btn-toggle v-model="densityMode" mandatory density="compact" color="teal" variant="outlined" rounded="lg" class="w-100">
                      <v-btn value="auto" size="small" class="flex-grow-1 font-weight-bold">تلقائي</v-btn>
                      <v-btn value="normal" size="small" class="flex-grow-1 font-weight-bold">عادي</v-btn>
                      <v-btn value="compact" size="small" class="flex-grow-1 font-weight-bold">مضغوط</v-btn>
                      <v-btn value="ultra" size="small" class="flex-grow-1 font-weight-bold">فائق</v-btn>
                    </v-btn-toggle>
                  </div>
                </div>
              </v-card>
            </v-menu>
          </div>

          <!-- Left Side: Meta Chips (Dialog) + Standalone Controls + Export/Print Actions -->
          <div class="d-flex align-center gap-2 flex-wrap">
            <!-- Model Switcher & Layout (standalone page mode only) -->
            <template v-if="!dialogMode">
              <div v-if="allVersions.length > 1" class="d-flex align-center gap-1">
                <custom-btn type="show" :isIcon="true" label="النموذج السابق" icon="mdi-chevron-right" color="primary" variant="tonal" :disabled="activeVersionIdx <= 0" title="النموذج السابق" :click="() => { stepVersion(-1) }" />
                <v-select v-model="activeVersionId" :items="versionSelectItems" item-title="title" item-value="value" density="compact" variant="outlined" hide-details style="min-width: 150px;" />
                <custom-btn type="show" :isIcon="true" label="النموذج التالي" icon="mdi-chevron-left" color="primary" variant="tonal" :disabled="activeVersionIdx >= allVersions.length - 1" title="النموذج التالي" :click="() => { stepVersion(1) }" />
              </div>
              <div class="segmented-mode-bar pa-1 rounded-xl">
                <button type="button" class="segmented-mode-btn font-weight-bold" :class="{ 'is-active': viewMode === 'official_a3' }" @click="viewMode = 'official_a3'">
                  <v-icon size="15">mdi-book-open-page-variant-outline</v-icon>
                  <span>A3 وزاري</span>
                </button>
                <button type="button" class="segmented-mode-btn font-weight-bold" :class="{ 'is-active': viewMode === 'official_a4' }" @click="viewMode = 'official_a4'">
                  <v-icon size="15">mdi-file-outline</v-icon>
                  <span>A4 صفحتان</span>
                </button>
              </div>
            </template>

            <div v-else class="d-flex align-center gap-2 text-caption">
              <v-chip size="x-small" color="primary" variant="tonal" class="font-weight-medium font-mono">{{ activeVersionCode }}</v-chip>
              <v-chip v-if="enrichedQuestions.length" size="x-small" color="secondary" variant="tonal" class="font-weight-medium">{{ enrichedQuestions.length }} سؤال</v-chip>
              <v-chip v-if="enrichedQuestions.length" size="x-small" color="success" variant="tonal" class="font-weight-medium">{{ totalScore }} درجة</v-chip>
            </div>

            <!-- Group 3: Direct PDF Download Action -->
            <v-btn v-if="exam && !previewOnly" size="small" variant="tonal" color="primary" rounded="lg" prepend-icon="mdi-file-pdf-box" class="font-weight-bold px-3 toolbar-action-btn" :loading="exportingPdf" :disabled="loading" @click="downloadOfficialPdf">
              تنزيل ملف PDF
            </v-btn>

            <!-- Group 4: Primary Print Action -->
            <v-btn v-if="!previewOnly && !hidePrint" size="small" color="primary" variant="flat" rounded="lg" prepend-icon="mdi-printer" class="font-weight-bold px-4 toolbar-action-btn" :disabled="loading || !exam" @click="print">
              طباعة الورقة
            </v-btn>
          </div>
        </div>
      </div>
    </Teleport>

    <!-- Loading State -->
    <div v-if="loading" class="text-center py-12 main-card rounded-2xl">
      <v-progress-circular indeterminate color="primary" size="48" class="mb-3" />
      <p class="text-subtitle-1 font-weight-bold">جاري تحميل بيانات الاختبار والأسئلة...</p>
    </div>

    <!-- OFFICIAL YEMENI MINISTRY QUESTION PAPER (A3 / A4 MILLIMETER EXACT) -->
    <div v-else-if="exam" class="official-paper-scroll-host">
      <YemeniOfficialQuestionPaper
        ref="officialPaperRef"
        :exam-title="exam.title || ''"
        :exam-subject="subjectName"
        :stage-title="stageTitleText"
        :exam-year="exam.yearName || ''"
        :model-code="activeVersionCode"
        :reference-code="activeVersionCode"
        :total-score="totalScore"
        :questions="enrichedQuestions"
        :constants-images="auxiliaryAssets"
        :default-layout="viewMode === 'official_a3' ? 'a3' : 'a4'"
        :is-blank-mode="true"
        :hide-toolbar="true"
        :show-student-bar="showStudentBar"
        :calculator-policy="calculatorPolicy"
        :show-watermark="showWatermark"
        :density-override="densityMode"
      />
    </div>

    <div v-else class="text-center py-12 main-card rounded-2xl">
      <v-icon size="48" color="error" class="mb-3">mdi-alert-circle-outline</v-icon>
      <p class="text-h6 font-weight-bold text-error">عذراً، لا توجد بيانات لعرضها. الرجاء العودة للصفحة السابقة.</p>
    </div>

    <v-snackbar
      v-model="exportNotice.show"
      :color="exportNotice.color"
      location="bottom center"
      timeout="4500"
      rounded="lg"
    >
      <div class="d-flex align-center gap-2 font-weight-bold">
        <v-icon size="20">{{ exportNotice.color === 'error' ? 'mdi-alert-circle' : 'mdi-check-circle' }}</v-icon>
        <span>{{ exportNotice.text }}</span>
      </div>
    </v-snackbar>
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { useDataStore } from '@/stores/dataStore'
import { examsService } from '@/services/examsService'
import YemeniOfficialQuestionPaper from '@/components/omr_templates/YemeniOfficialQuestionPaper.vue'

const props = defineProps({
  dialogMode: { type: Boolean, default: false },
  toolbarTarget: { type: [String, Object], default: null },
  previewOnly: { type: Boolean, default: false },
  hidePrint: { type: Boolean, default: false },
  examId: { type: [Number, String], default: null },
  versionId: { type: [Number, String], default: null },
  examData: { type: Object, default: null },
  versionData: { type: Object, default: null },
})
const isMergedToolbar = computed(() => Boolean(props.dialogMode && props.toolbarTarget))

const router = useRouter()
const route = useRoute()
const store = useDataStore()

const hasPreloadedDialogData = Boolean(
  props.dialogMode && props.examData?.id && props.versionData?.id
  && (props.versionData.questions_loaded || (Array.isArray(props.versionData.questions) && props.versionData.questions.length > 0))
)
const loading = ref(!hasPreloadedDialogData)
const exam = ref(hasPreloadedDialogData ? props.examData : null)
const allVersions = ref(hasPreloadedDialogData ? [props.versionData] : [])
const activeVersionId = ref(hasPreloadedDialogData ? props.versionData.id : null)
const auxiliaryAssets = ref(hasPreloadedDialogData && Array.isArray(props.examData.auxiliary_assets) ? props.examData.auxiliary_assets : [])
const subjectName = ref(hasPreloadedDialogData ? (props.examData.subjectName || props.examData.subject_name || 'المادة الدراسية') : '')

// Print layout controls
const officialPaperRef = ref(null)
const viewMode = ref('official_a3')
const showStudentBar = ref(true)
const calculatorPolicy = ref('none')
const showWatermark = ref(true)
const densityMode = ref('auto')
const settingsMenuOpen = ref(false)
const exportingPdf = ref(false)
const exportNotice = ref({ show: false, color: 'success', text: '' })

const activeVersion = computed(() => {
  if (!allVersions.value.length) return null
  return allVersions.value.find(v => Number(v.id) === Number(activeVersionId.value)) || allVersions.value[0]
})

const activeVersionIdx = computed(() => {
  if (!activeVersion.value) return -1
  return allVersions.value.findIndex(v => Number(v.id) === Number(activeVersion.value.id))
})

const activeVersionCode = computed(() => activeVersion.value?.versionCode || 'M01')
const activeVersionLabel = computed(() => activeVersion.value?.display_label || activeVersion.value?.versionCode || '')

const versionSelectItems = computed(() =>
  allVersions.value.map(v => ({
    title: `${v.versionCode || ''} — ${v.display_label || v.versionCode || ''}`,
    value: v.id,
  }))
)

const enrichedQuestions = computed(() => {
  const v = activeVersion.value
  if (!v) return []
  return (v.questions || []).map(q => ({
    ...q,
    assignedMark: q.assignedMark ?? 1,
    options: q.options || [],
  }))
})

const stageTitleText = computed(() => {
  if (!exam.value) return ''
  if (exam.value.classTrackName) return `اختبار ${exam.value.classTrackName}`
  return exam.value.title || 'اختبار الشهادة العامة'
})

const totalScore = computed(() =>
  enrichedQuestions.value.reduce((sum, q) => sum + (Number(q.assignedMark) || 0), 0)
)

function stepVersion(delta) {
  const nextIdx = activeVersionIdx.value + delta
  if (nextIdx >= 0 && nextIdx < allVersions.value.length) {
    activeVersionId.value = allVersions.value[nextIdx].id
  }
}

function detectCalculatorPolicy(subName, examTitle) {
  const subLow = `${subName || ''} ${examTitle || ''}`.toLowerCase()
  if (/(كيمياء|فيزياء|chemistry|physics)/i.test(subLow)) {
    calculatorPolicy.value = 'allowed'
  } else if (/(تفاضل|جبر|رياضيات|calculus|algebra|math)/i.test(subLow)) {
    calculatorPolicy.value = 'prohibited'
  } else {
    calculatorPolicy.value = 'none'
  }
}

async function ensureActiveVersionQuestionsLoaded(targetVersion, resolvedExamId) {
  if (!targetVersion || !resolvedExamId) return
  if (targetVersion.questions_loaded && Array.isArray(targetVersion.questions)) return
  const vRes = await examsService.getExamVersionQuestions(resolvedExamId, targetVersion.id)
  const qs = vRes?.questions || []
  targetVersion.questions = qs
  targetVersion.questions_count = vRes?.questions_count ?? qs.length
  targetVersion.total_marks = vRes?.total_marks ?? targetVersion.total_marks
  targetVersion.questions_loaded = true
}

watch(activeVersionId, async (newId) => {
  if (!newId) return
  if (!props.dialogMode && Number(route.query.versionId) !== Number(newId)) {
    router.replace({ query: { ...route.query, versionId: String(newId) } }).catch(() => {})
  }
  const target = allVersions.value.find(v => Number(v.id) === Number(newId))
  if (target && exam.value?.id && !target.questions_loaded) {
    loading.value = true
    try {
      await ensureActiveVersionQuestionsLoaded(target, exam.value.id)
    } finally {
      loading.value = false
    }
  }
})

async function loadQuestionsPrintData() {
  loading.value = true
  try {
    const resolvedExamId = Number(props.examId || props.examData?.id || route.query.examId)
    const requestedVersionId = props.versionId
      ? Number(props.versionId)
      : (props.versionData?.id ? Number(props.versionData.id) : (route.query.versionId ? Number(route.query.versionId) : null))
    if (!resolvedExamId) return

    // Fast path for Dialog Mode when exam metadata is already loaded
    if (props.examData && props.examData.id) {
      exam.value = props.examData
      subjectName.value = props.examData.subjectName || props.examData.subject_name || 'المادة الدراسية'
      auxiliaryAssets.value = Array.isArray(props.examData.auxiliary_assets) ? props.examData.auxiliary_assets : []
      detectCalculatorPolicy(subjectName.value, props.examData.title)

      const targetVersion = props.versionData
        || (props.examData.versions || []).find(v => Number(v.id) === requestedVersionId)
        || props.examData.versions?.[0]

      if (targetVersion) {
        await ensureActiveVersionQuestionsLoaded(targetVersion, resolvedExamId)
        allVersions.value = [targetVersion]
        activeVersionId.value = targetVersion.id
        return
      }
    }

    try {
      const details = await examsService.getExamModelsDetails(resolvedExamId, { include_questions: false })
      if (details && details.id) {
        exam.value = details
        subjectName.value = details.subjectName || 'المادة الدراسية'
        auxiliaryAssets.value = Array.isArray(details.auxiliary_assets) ? details.auxiliary_assets : []
        allVersions.value = details.versions || []
        detectCalculatorPolicy(subjectName.value, details.title)

        if (allVersions.value.length > 0) {
          const matched = requestedVersionId
            ? allVersions.value.find(v => Number(v.id) === requestedVersionId)
            : null
          const target = matched || allVersions.value[0]
          await ensureActiveVersionQuestionsLoaded(target, resolvedExamId)
          activeVersionId.value = target.id
          return
        }
      }
    } catch (e) {
      console.warn('ExamModelsDetails fallback triggered:', e)
    }

    // Legacy fallback
    const examId = resolvedExamId
    let loadedExam = store.getById('exams', examId)
    if (!loadedExam) {
      const res = await examsService.getExamById(examId)
      loadedExam = res?.data || res
    }
    if (!loadedExam) return
    exam.value = loadedExam
    subjectName.value = loadedExam.subject_name || 'المادة الدراسية'
  } catch (err) {
    console.error('Error loading print view:', err)
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  if (hasPreloadedDialogData) {
    detectCalculatorPolicy(subjectName.value, exam.value?.title)
    return
  }
  loadQuestionsPrintData()
})

watch(
  () => [props.examId, props.versionId, props.versionData?.id],
  () => {
    if (props.dialogMode) {
      loadQuestionsPrintData()
    }
  }
)

const print = async () => {
  if (officialPaperRef.value?.printOfficialPaper) {
    await officialPaperRef.value.printOfficialPaper()
    return
  }
  window.print()
}

const downloadOfficialPdf = async () => {
  if (!officialPaperRef.value?.exportOfficialPdf) return
  exportingPdf.value = true
  try {
    const res = await officialPaperRef.value.exportOfficialPdf(300)
    exportNotice.value = {
      show: true,
      color: 'success',
      text: `تم تنزيل ملف PDF جاهز للطباعة (${res.pages} ${res.pages === 1 ? 'صفحة' : 'صفحات'} — ${res.formatLabel} — ${res.dpi} DPI)`,
    }
  } catch (err) {
    console.error('Official PDF export failed:', err)
    exportNotice.value = {
      show: true,
      color: 'error',
      text: 'تعذّر إنشاء ملف PDF. يرجى إعادة المحاولة بعد اكتمال تحميل الورقة.',
    }
  } finally {
    exportingPdf.value = false
  }
}
</script>

<style scoped>
.qb-print-questions-v4 {
  color: rgb(var(--v-theme-on-surface));
}

.sticky-dialog-toolbar {
  position: sticky;
  top: 0;
  z-index: 15;
}

.toolbar-action-btn {
  height: 36px !important;
}

.main-card {
  background: rgb(var(--v-theme-surface)) !important;
  border: 1px solid rgba(var(--v-border-color), 0.12);
  box-shadow: 0 4px 15px rgba(0, 0, 0, 0.03);
}

.qb-print-questions-v4.is-dialog-mode {
  display: flex;
  flex-direction: column;
}

.official-paper-scroll-host {
  width: 100%;
  overflow: auto;
  padding: 12px 16px;
  background: rgba(15, 23, 42, 0.04);
  border-radius: 14px;
}

.qb-print-questions-v4.is-dialog-mode .official-paper-scroll-host {
  max-height: calc(96vh - 165px);
}

@media (max-width: 960px) {
  .qb-print-questions-v4.is-dialog-mode .official-paper-scroll-host {
    max-height: calc(100vh - 190px);
  }
}

.gap-1 { gap: 4px; }
.gap-2 { gap: 8px; }
.gap-3 { gap: 12px; }

.border-subtle {
  border: 1px solid rgba(var(--v-border-color), 0.15);
}

.segmented-mode-bar {
  display: inline-flex;
  align-items: center;
  background: rgba(var(--v-theme-on-surface), 0.05);
  border: 1px solid rgba(var(--v-border-color), 0.14);
  gap: 4px;
}

.segmented-mode-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 6px 14px;
  border-radius: 10px;
  font-size: 0.8rem;
  color: rgba(var(--v-theme-on-surface), 0.72);
  background: transparent;
  border: none;
  cursor: pointer;
  transition: all 0.18s ease;
}

.segmented-mode-btn.is-active {
  background: rgb(var(--v-theme-surface));
  color: rgb(var(--v-theme-primary));
  box-shadow: 0 2px 6px rgba(0, 0, 0, 0.08);
}
</style>
