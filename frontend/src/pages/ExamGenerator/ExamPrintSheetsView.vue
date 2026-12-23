<template>
  <div class="qb-print-sheets-v4" :class="dialogMode ? 'pa-1' : 'pa-4 pa-md-8'">
    <!-- Non-printable Standalone Action Header -->
    <div
      v-if="!dialogMode"
      class="d-print-none mb-5 d-flex align-center justify-space-between flex-wrap gap-3 pa-4 rounded-2xl main-card"
    >
      <div class="d-flex align-center">
        <back-to class="me-2" @click="router.back()" />
        <v-avatar size="40" color="primary" variant="tonal" class="me-3 rounded-xl">
          <v-icon size="22">mdi-checkbox-marked-circle-outline</v-icon>
        </v-avatar>
        <div>
          <h1 class="text-h6 font-weight-black mb-0">طباعة أوراق التظليل الرسمية (OMR)</h1>
          <span class="text-caption text-medium-emphasis">
            ورقة الإجابة الوزارية المعتمدة لأجهزة المسح الضوئي (مع الباركود وQR وعلامات المحاذاة)
          </span>
        </div>
      </div>

      <div class="d-flex align-center gap-2 flex-wrap">
        <div v-if="versionOptions.length > 1" style="min-width: 170px;">
          <auto-list
            v-model="selectedVersionId"
            name="LocalTextOption"
            :objects="versionOptions"
            cols="12"
            class="pa-0"
            label="النموذج"
            icon="format-list-bulleted-type"
            :add="false"
            :clearable="false"
            @update:model-value="onVersionChange"
          />
        </div>

        <!-- Grouped Export Menu -->
        <v-menu v-if="!previewOnly" location="bottom end" offset="6">
          <template #activator="{ props: menuProps }">
            <v-btn
              v-bind="menuProps"
              size="small"
              variant="tonal"
              color="indigo"
              rounded="lg"
              prepend-icon="mdi-download-outline"
              append-icon="mdi-chevron-down"
              class="font-weight-bold px-3 toolbar-action-btn"
              :loading="exportingImage || exportingPdf"
              :disabled="loading || !exam"
            >
              تصدير وتنزيل
            </v-btn>
          </template>
          <v-card rounded="xl" elevation="8" class="border-subtle pa-2" min-width="250">
            <v-list density="compact" class="pa-0 bg-transparent">
              <v-list-item
                rounded="lg"
                :disabled="loading || !exam || exportingImage || exportingPdf"
                @click="exportPdf"
              >
                <template #prepend>
                  <v-icon color="indigo" size="20" class="me-2">mdi-file-pdf-box</v-icon>
                </template>
                <v-list-item-title class="text-body-2 font-weight-bold">
                  تنزيل ملف PDF ({{ sheetLayout === 'full_a4' ? 'A4' : 'A5' }})
                </v-list-item-title>
                <v-list-item-subtitle class="text-caption">
                  ملف طباعة رسمي بدقة 300 DPI
                </v-list-item-subtitle>
              </v-list-item>
              <v-list-item
                rounded="lg"
                :disabled="loading || !exam || exportingImage || exportingPdf"
                @click="exportImage"
              >
                <template #prepend>
                  <v-icon color="teal" size="20" class="me-2">mdi-image-outline</v-icon>
                </template>
                <v-list-item-title class="text-body-2 font-weight-bold">
                  تنزيل صورة PNG
                </v-list-item-title>
                <v-list-item-subtitle class="text-caption">
                  صورة عالية الدقة متوافقة للفتح والطباعة (300 DPI)
                </v-list-item-subtitle>
              </v-list-item>
            </v-list>
          </v-card>
        </v-menu>

        <!-- Primary Print Action -->
        <v-btn
          v-if="!previewOnly && !hidePrint"
          size="small"
          color="primary"
          variant="flat"
          rounded="lg"
          prepend-icon="mdi-printer"
          class="font-weight-bold px-4 toolbar-action-btn"
          :disabled="loading || !exam"
          @click="print"
        >
          طباعة الورقة
        </v-btn>
      </div>
    </div>

    <!-- Unified Compact Grouped Toolbar (Display & Size Group + Export & Print Group) -->
    <div
      class="d-print-none d-flex align-center justify-space-between flex-wrap gap-2 rounded-xl main-card"
      :class="dialogMode ? 'sticky-dialog-toolbar mb-3 pa-2 px-3' : 'mb-4 pa-3 px-4'"
    >
      <!-- Group 1: Sheet Type & Paper Size -->
      <div class="d-flex align-center gap-2 flex-wrap">
        <!-- Blank Sheet vs Filled Answer Key -->
        <div class="segmented-mode-bar pa-1 rounded-xl">
          <button
            type="button"
            class="segmented-mode-btn font-weight-bold"
            :class="{ 'is-active': sheetMode === 'blank' }"
            @click="sheetMode = 'blank'"
          >
            <v-icon size="15">mdi-file-outline</v-icon>
            <span>ورقة الطالب</span>
          </button>
          <button
            type="button"
            class="segmented-mode-btn font-weight-bold"
            :class="{ 'is-active': sheetMode === 'key' }"
            @click="sheetMode = 'key'"
          >
            <v-icon size="15">mdi-key</v-icon>
            <span>مفتاح الإجابة</span>
          </button>
        </div>

        <!-- A5 vs A4 Paper Size Switcher -->
        <div class="segmented-mode-bar pa-1 rounded-xl">
          <button
            type="button"
            class="segmented-mode-btn font-weight-bold"
            :class="{ 'is-active': sheetLayout === 'compact_a5' }"
            @click="sheetLayout = 'compact_a5'"
          >
            <v-icon size="15">mdi-card-outline</v-icon>
            <span>A5 وزاري</span>
          </button>
          <button
            type="button"
            class="segmented-mode-btn font-weight-bold"
            :class="{ 'is-active': sheetLayout === 'full_a4' }"
            @click="sheetLayout = 'full_a4'"
          >
            <v-icon size="15">mdi-file-document-outline</v-icon>
            <span>A4 مكبّر</span>
          </button>
        </div>
      </div>

      <!-- Group 2: Export Dropdown + Primary Print Button (Dialog Mode) -->
      <div v-if="dialogMode && !previewOnly" class="d-flex align-center gap-2 flex-wrap">
        <v-menu location="bottom end" offset="6">
          <template #activator="{ props: menuProps }">
            <v-btn
              v-bind="menuProps"
              size="small"
              variant="tonal"
              color="indigo"
              rounded="lg"
              prepend-icon="mdi-download-outline"
              append-icon="mdi-chevron-down"
              class="font-weight-bold px-3 toolbar-action-btn"
              :loading="exportingImage || exportingPdf"
              :disabled="loading || !exam"
            >
              تصدير وتنزيل
            </v-btn>
          </template>
          <v-card rounded="xl" elevation="8" class="border-subtle pa-2" min-width="250">
            <v-list density="compact" class="pa-0 bg-transparent">
              <v-list-item
                rounded="lg"
                :disabled="loading || !exam || exportingImage || exportingPdf"
                @click="exportPdf"
              >
                <template #prepend>
                  <v-icon color="indigo" size="20" class="me-2">mdi-file-pdf-box</v-icon>
                </template>
                <v-list-item-title class="text-body-2 font-weight-bold">
                  تنزيل ملف PDF ({{ sheetLayout === 'full_a4' ? 'A4' : 'A5' }})
                </v-list-item-title>
                <v-list-item-subtitle class="text-caption">
                  ملف طباعة رسمي بدقة 300 DPI
                </v-list-item-subtitle>
              </v-list-item>
              <v-list-item
                rounded="lg"
                :disabled="loading || !exam || exportingImage || exportingPdf"
                @click="exportImage"
              >
                <template #prepend>
                  <v-icon color="teal" size="20" class="me-2">mdi-image-outline</v-icon>
                </template>
                <v-list-item-title class="text-body-2 font-weight-bold">
                  تنزيل صورة PNG
                </v-list-item-title>
                <v-list-item-subtitle class="text-caption">
                  صورة عالية الدقة متوافقة للفتح والطباعة (300 DPI)
                </v-list-item-subtitle>
              </v-list-item>
            </v-list>
          </v-card>
        </v-menu>

        <v-btn
          v-if="!hidePrint"
          size="small"
          color="primary"
          variant="flat"
          rounded="lg"
          prepend-icon="mdi-printer"
          class="font-weight-bold px-4 toolbar-action-btn"
          :disabled="loading || !exam"
          @click="print"
        >
          طباعة الورقة
        </v-btn>
      </div>

      <div v-else class="d-flex align-center gap-2 text-caption text-medium-emphasis">
        <v-chip size="x-small" color="primary" variant="tonal" class="font-weight-bold font-mono">
          {{ totalQuestionsCount }} سؤال
        </v-chip>
        <v-chip v-if="modelCode" size="x-small" color="teal-darken-1" variant="tonal" class="font-weight-bold font-mono">
          نموذج {{ modelCode }}
        </v-chip>
      </div>
    </div>

    <!-- Loading State -->
    <div v-if="loading" class="text-center py-12 main-card rounded-2xl">
      <v-progress-circular indeterminate color="primary" size="48" class="mb-3" />
      <p class="text-subtitle-1 font-weight-bold">جاري تجهيز ورقة التظليل الوزارية الرسمية...</p>
    </div>

    <!-- REAL Official Yemeni Ministry OMR Sheet -->
    <div v-else-if="exam" class="d-flex justify-center">
      <div
        ref="paperSheetRef"
        class="official-omr-stage bg-white rounded-2xl pa-3 pa-md-4 mx-auto"
        :class="sheetLayout === 'full_a4' ? 'stage-a4' : 'stage-a5'"
      >
        <YemeniMinistrySheet
          ref="yemeniSheetRef"
          :key="`omr-${exam.id}-${activeVersionId || 'v0'}-${sheetMode}-${sheetLayout}`"
          :layout-mode="sheetLayout"
          :student-name="sheetMode === 'key' ? `مفتاح الإجابة المعتمد — نموذج ${modelCode}` : '................................'"
          :seat-number="sheetMode === 'key' ? 'KEY' : '................'"
          :serial-number="modelCode || '01'"
          :model-code="modelCode || '01'"
          :exam-subject="subjectName"
          :subject-code="subjectCode"
          :exam-stage-title="stageTitle"
          :exam-year="examYear"
          :center-name="centerName"
          :center-code="centerCode"
          :governorate="governorateName"
          :directorate="directorateName"
          :emblem-type="emblemType"
          :ministry-name="ministryName"
          :document-label="sheetMode === 'key' ? 'مفتاح الإجابة المظلل المعتمد' : 'ورقة الإجابة الآلية'"
          :barcode-value="barcodeValue"
          :qr-value="qrValue"
          :total-questions="totalQuestionsCount"
          :sections="omrSections"
          :student-answers="sheetMode === 'key' ? answerKeyMap : {}"
          :answer-key="answerKeyMap"
          :show-inspection-overlay="false"
          :interactive="false"
        />
      </div>
    </div>

    <!-- Empty / Error State -->
    <div v-else class="text-center py-12 main-card rounded-2xl">
      <v-icon size="48" color="error" class="mb-3">mdi-alert-circle-outline</v-icon>
      <p class="text-h6 font-weight-bold text-error">عذراً، لا توجد بيانات لعرض ورقة التظليل.</p>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { useDataStore } from '@/stores/dataStore'
import { examsService } from '@/services/examsService'
import YemeniMinistrySheet from '@/components/omr_templates/YemeniMinistrySheet.vue'
import { printElementInIframe } from './utils/dialogPrintHelper'

const props = defineProps({
  dialogMode: { type: Boolean, default: false },
  previewOnly: { type: Boolean, default: false },
  hidePrint: { type: Boolean, default: false },
  examId: { type: [Number, String], default: null },
  versionId: { type: [Number, String], default: null },
  examData: { type: Object, default: null },
  versionData: { type: Object, default: null },
  initialSheetMode: { type: String, default: 'blank' }, // 'blank' | 'key'
})

const router = useRouter()
const route = useRoute()
const store = useDataStore()

const loading = ref(true)
const exportingPdf = ref(false)
const exportingImage = ref(false)
const exam = ref(null)
const versionsList = ref([])
const selectedVersionId = ref(null)
const activeVersion = ref(null)
const rawQuestions = ref([])
const sheetMode = ref(props.initialSheetMode === 'key' ? 'key' : 'blank')
const sheetLayout = ref('compact_a5') // 'compact_a5' | 'full_a4'
const paperSheetRef = ref(null)
const yemeniSheetRef = ref(null)

const isTrueFalseQuestion = (q) => {
  const typeStr = String(q?.questionType || q?.question_type || q?.type || '').toLowerCase()
  if (
    typeStr.includes('true') ||
    typeStr.includes('false') ||
    typeStr.includes('صح') ||
    typeStr.includes('خطأ') ||
    typeStr === 'tf'
  ) {
    return true
  }
  const opts = Array.isArray(q?.options) ? q.options : []
  if (opts.length === 2) {
    const texts = opts.map(o => String(o.text || o.content || '').trim())
    if (texts.some(t => ['صح', 'صواب', 'true', 't'].includes(t.toLowerCase()))) {
      return true
    }
  }
  return false
}

const resolveCorrectAnswerForOmr = (q) => {
  const isTf = isTrueFalseQuestion(q)
  const opts = Array.isArray(q?.options) ? q.options : []
  if (opts.length > 0) {
    const foundIdx = opts.findIndex(o => o.isTrue || o.is_correct)
    if (foundIdx !== -1) {
      if (isTf) {
        const txt = String(opts[foundIdx]?.text || opts[foundIdx]?.content || '').trim().toLowerCase()
        if (txt.includes('خطأ') || txt.includes('false') || txt === 'f') return 'خطأ'
        if (txt.includes('صح') || txt.includes('صواب') || txt.includes('true') || txt === 't') return 'صح'
        return foundIdx === 0 ? 'صح' : 'خطأ'
      }
      return String(foundIdx + 1)
    }
  }
  if (isTf && q?.isTrue !== undefined && q?.isTrue !== null) {
    return q.isTrue ? 'صح' : 'خطأ'
  }
  if (q?.correct_answer) {
    return String(q.correct_answer)
  }
  return isTf ? 'صح' : '1'
}

const versionOptions = computed(() =>
  (versionsList.value || []).map(v => ({
    text: v.display_label || `نموذج ${v.versionCode || v.id}`,
    value: v.id,
  }))
)

const activeVersionId = computed(() => activeVersion.value?.id || selectedVersionId.value || null)

const modelCode = computed(() => {
  const v = activeVersion.value || props.versionData
  return String(v?.versionCode || v?.display_label || '01').trim()
})

const subjectName = computed(() => {
  const e = exam.value || props.examData || {}
  return e.subjectName || e.subject_name || 'المادة الدراسية'
})

const subjectCode = computed(() => {
  const e = exam.value || props.examData || {}
  return String(e.subject_id || (typeof e.subject === 'object' ? e.subject?.id : e.subject) || '1')
})

const stageTitle = computed(() => {
  const e = exam.value || props.examData || {}
  const track = String(e.classTrackName || e.class_track_name || e.level_name || '').trim()
  const stage = String(e.stage_name || e.stageName || '').trim()
  if (track.includes('التاسع') || stage.includes('أساس') || stage.includes('اساس')) {
    return track ? `اختبار الشهادة الأساسية (${track})` : 'اختبار الشهادة الأساسية'
  }
  if (track.includes('ثانوي') || track.includes('علمي') || track.includes('أدبي') || stage.includes('ثانوي')) {
    return track ? `اختبار الشهادة الثانوية العامة (${track})` : 'اختبار الشهادة الثانوية العامة'
  }
  if (stage && track) return `اختبار ${stage} (${track})`
  if (track) return `اختبار ${track}`
  if (stage) return `اختبار ${stage}`
  return e.title || 'اختبار الشهادة العامة'
})

const examYear = computed(() => {
  const e = exam.value || props.examData || {}
  const y = e.yearName || e.year_name || (typeof e.year === 'object' ? e.year?.name_ar : '') || ''
  return y && y !== '-' ? String(y) : ''
})

const governorateName = computed(() => {
  const e = exam.value || props.examData || {}
  return e.governorate_name || e.governorateName || (typeof e.governorate === 'object' ? e.governorate?.name_ar : '') || '................................'
})

const directorateName = computed(() => {
  const e = exam.value || props.examData || {}
  return e.directorate_name || e.directorateName || (typeof e.directorate === 'object' ? e.directorate?.name_ar : '') || '................................'
})

const centerName = computed(() => {
  const e = exam.value || props.examData || {}
  return e.center_name || e.school_name || '................................'
})

const centerCode = computed(() => {
  const e = exam.value || props.examData || {}
  return e.center_code || e.id || ''
})

const emblemType = computed(() => {
  const inst = exam.value?.institution_type || props.examData?.institution_type || 'school'
  if (inst === 'university') return 'university_seal'
  if (inst === 'institute') return 'institute_seal'
  return 'republic_eagle'
})

const ministryName = computed(() => {
  const inst = exam.value?.institution_type || props.examData?.institution_type || 'school'
  if (inst === 'university') return 'وزارة التعليم العالي والبحث العلمي'
  if (inst === 'institute') return 'وزارة التعليم الفني والتدريب المهني'
  return 'وزارة التربية والتعليم والبحث العلمي'
})

const barcodeValue = computed(() => {
  const e = exam.value || props.examData || {}
  const suffix = sheetMode.value === 'key' ? 'KEY' : 'BLANK'
  return `EXAM_${e.id || '0'}_VER_${modelCode.value}_${suffix}`
})

const qrValue = computed(() => {
  const e = exam.value || props.examData || {}
  const suffix = sheetMode.value === 'key' ? 'KEY' : 'BLANK'
  return `${e.uniqueCode || e.id || 'EXAM'}|${modelCode.value}|${suffix}`
})

const isNonOmrQuestion = (q) => {
  const t = String(q?.questionType || q?.question_type || '').toLowerCase().trim()
  if (
    t.includes('essay') ||
    t.includes('short') ||
    t.includes('fill') ||
    t.includes('match') ||
    t.includes('مقالي') ||
    t.includes('إنشائي') ||
    t.includes('انشائي') ||
    t.includes('إجابة قصيرة') ||
    t.includes('اجابة قصيرة') ||
    t.includes('أكمل') ||
    t.includes('توصيل') ||
    t.includes('كتابي') ||
    t.includes('شفوي')
  ) {
    return true
  }
  return false
}

const omrObjectiveQuestions = computed(() => {
  const qs = rawQuestions.value || []
  return qs.filter((q) => !isNonOmrQuestion(q))
})

const totalQuestionsCount = computed(() => {
  if (omrObjectiveQuestions.value.length > 0) return omrObjectiveQuestions.value.length
  if (rawQuestions.value.length > 0) return rawQuestions.value.length
  return activeVersion.value?.questions_count || exam.value?.questions_count || 50
})

const answerKeyMap = computed(() => {
  const map = {}
  omrObjectiveQuestions.value.forEach((q, idx) => {
    const qNum = Number(q.orderIndex || idx + 1)
    map[qNum] = resolveCorrectAnswerForOmr(q)
  })
  return map
})

const omrSections = computed(() => {
  const qs = omrObjectiveQuestions.value || []
  if (qs.length === 0) {
    const total = totalQuestionsCount.value
    if (total <= 20) {
      return [{ id: 'sec1', title: 'أسئلة الاختيار من متعدد', type: 'mcq', from_q: 1, to_q: total, choices: ['1', '2', '3', '4'], mark: 1 }]
    }
    return [
      { id: 'sec1', title: 'القسم الأول: أسئلة الصواب والخطأ', type: 'true_false', from_q: 1, to_q: 20, choices: ['صح', 'خطأ'], mark: 1 },
      { id: 'sec2', title: 'القسم الثاني: أسئلة الاختيار من متعدد', type: 'mcq', from_q: 21, to_q: total, choices: ['1', '2', '3', '4'], mark: 2 },
    ]
  }

  // Group contiguous runs of true_false vs mcq objective questions (excluding Essay/Subjective questions)
  const sorted = [...qs].sort((a, b) => Number(a.orderIndex || 0) - Number(b.orderIndex || 0))
  const groups = []
  sorted.forEach((q, idx) => {
    const qNum = idx + 1
    const qType = isTrueFalseQuestion(q) ? 'true_false' : 'mcq'
    const mark = parseFloat(q.assignedMark || q.defaultMark || q.mark) || 1
    const last = groups[groups.length - 1]
    if (last && last.type === qType) {
      last.to_q = qNum
      last.marksSum += mark
      last.count += 1
    } else {
      groups.push({
        type: qType,
        from_q: qNum,
        to_q: qNum,
        marksSum: mark,
        count: 1,
      })
    }
  })

  return groups.map((g, i) => ({
    id: `sec_${i + 1}`,
    title: g.type === 'true_false' ? 'أسئلة الصواب والخطأ' : 'أسئلة الاختيار من متعدد',
    type: g.type,
    from_q: g.from_q,
    to_q: g.to_q,
    choices: g.type === 'true_false' ? ['صح', 'خطأ'] : ['1', '2', '3', '4'],
    mark: Math.round((g.marksSum / Math.max(1, g.count)) * 10) / 10,
  }))
})

const loadVersionQuestions = async (resolvedExamId, targetVersion) => {
  if (!targetVersion) {
    rawQuestions.value = []
    return
  }
  activeVersion.value = targetVersion
  selectedVersionId.value = targetVersion.id

  if (targetVersion.questions_loaded && Array.isArray(targetVersion.questions) && targetVersion.questions.length > 0) {
    rawQuestions.value = targetVersion.questions
    return
  }
  if (Array.isArray(targetVersion.questions) && targetVersion.questions.length > 0) {
    rawQuestions.value = targetVersion.questions
    return
  }
  const vRes = await examsService.getExamVersionQuestions(resolvedExamId, targetVersion.id)
  const qs = vRes?.questions || []
  targetVersion.questions = qs
  targetVersion.questions_count = vRes?.questions_count ?? qs.length
  targetVersion.total_marks = vRes?.total_marks ?? targetVersion.total_marks
  targetVersion.questions_loaded = true
  rawQuestions.value = qs
}

const loadSheetData = async () => {
  loading.value = true
  rawQuestions.value = []
  try {
    const resolvedExamId = Number(props.examId || props.examData?.id || route.query.examId)
    const resolvedVersionId = props.versionId
      ? Number(props.versionId)
      : (props.versionData?.id ? Number(props.versionData.id) : (route.query.versionId ? Number(route.query.versionId) : null))
    if (!resolvedExamId) return

    // Fast path for Dialog Mode when exam metadata & target version are passed
    if (props.examData && props.examData.id) {
      const incomingVersions = props.examData.versions || props.examData.versions_list || []
      versionsList.value = incomingVersions
      const targetVersion =
        props.versionData ||
        incomingVersions.find(v => Number(v.id) === resolvedVersionId) ||
        incomingVersions[0]
      if (targetVersion) {
        exam.value = props.examData
        await loadVersionQuestions(resolvedExamId, targetVersion)
        return
      }
    }

    // Primary path: Fetch lightweight exam summary + requested version questions
    try {
      const details = await examsService.getExamModelsDetails(resolvedExamId, { include_questions: false })
      if (details && details.id) {
        exam.value = details
        versionsList.value = details.versions || []
        const targetVersion = resolvedVersionId
          ? (versionsList.value.find(v => Number(v.id) === resolvedVersionId) || versionsList.value[0])
          : versionsList.value[0]
        if (targetVersion) {
          await loadVersionQuestions(resolvedExamId, targetVersion)
          return
        }
      }
    } catch (e) {
      console.warn('ExamPrintSheetsView getExamModelsDetails fallback:', e)
    }

    // Legacy fallback
    let loadedExam = store.getById('exams', resolvedExamId)
    if (!loadedExam) {
      const res = await examsService.getExamById(resolvedExamId)
      loadedExam = res?.data || res
    }
    if (!loadedExam) return
    exam.value = loadedExam

    const vRes = await examsService.getExamVersions({ exam: resolvedExamId })
    const versions = Array.isArray(vRes) ? vRes : (vRes?.results || vRes?.data || [])
    versionsList.value = versions
    const targetVersion = resolvedVersionId
      ? (versions.find(v => Number(v.id) === resolvedVersionId) || versions[0])
      : versions[0]
    if (targetVersion) {
      await loadVersionQuestions(resolvedExamId, targetVersion)
    }
  } catch (err) {
    console.error('Error loading official OMR sheet view:', err)
  } finally {
    loading.value = false
  }
}

const onVersionChange = async (newVerId) => {
  if (!exam.value?.id || !newVerId) return
  const target = versionsList.value.find(v => Number(v.id) === Number(newVerId))
  if (!target) return
  loading.value = true
  try {
    await loadVersionQuestions(exam.value.id, target)
  } finally {
    loading.value = false
  }
}

const exportImage = async () => {
  if (!yemeniSheetRef.value?.exportHighResImage) return
  exportingImage.value = true
  try {
    await yemeniSheetRef.value.exportHighResImage(300)
  } finally {
    exportingImage.value = false
  }
}

const exportPdf = async () => {
  if (!yemeniSheetRef.value?.exportOfficialPdf) return
  exportingPdf.value = true
  try {
    await yemeniSheetRef.value.exportOfficialPdf(300)
  } finally {
    exportingPdf.value = false
  }
}

const print = async () => {
  if (paperSheetRef.value) {
    const isA4 = sheetLayout.value === 'full_a4'
    const pageW = isA4 ? '297mm' : '210mm'
    const pageH = isA4 ? '210mm' : '148.5mm'
    await printElementInIframe(paperSheetRef.value, {
      title: `ورقة_OMR_${exam.value?.title || ''}_${modelCode.value || ''}_${isA4 ? 'A4' : 'A5'}`,
      includeHostStyles: false,
      extraCss: `
        @font-face {
          font-family: 'MinistryArabic';
          src: url('/fonts/MinistryArabic-Regular.ttf') format('truetype');
          font-weight: 400;
          font-style: normal;
        }
        @font-face {
          font-family: 'MinistryArabic';
          src: url('/fonts/MinistryArabic-Bold.ttf') format('truetype');
          font-weight: 700;
          font-style: normal;
        }
        @page {
          size: ${pageW} ${pageH};
          margin: 0;
        }
        *, *::before, *::after {
          box-sizing: border-box !important;
          -webkit-print-color-adjust: exact !important;
          print-color-adjust: exact !important;
        }
        html, body, #print-root {
          margin: 0 !important;
          padding: 0 !important;
          width: ${pageW} !important;
          height: ${pageH} !important;
          overflow: hidden !important;
          background: #ffffff !important;
        }
        .official-omr-stage {
          border: none !important;
          box-shadow: none !important;
          padding: 0 !important;
          margin: 0 !important;
          max-width: none !important;
          width: ${pageW} !important;
          height: ${pageH} !important;
          overflow: hidden !important;
          border-radius: 0 !important;
        }
        .official-omr-stage svg {
          width: ${pageW} !important;
          height: ${pageH} !important;
          display: block !important;
        }
      `,
    })
    return
  }
  window.print()
}

onMounted(loadSheetData)

watch(
  () => [props.examId, props.versionId, props.versionData?.id],
  () => {
    if (props.dialogMode) {
      loadSheetData()
    }
  }
)

watch(
  () => props.initialSheetMode,
  (val) => {
    if (val === 'blank' || val === 'key') {
      sheetMode.value = val
    }
  }
)
</script>

<style scoped>
.main-card {
  background: rgb(var(--v-theme-surface)) !important;
  border: 1px solid rgba(var(--v-border-color), 0.14);
  box-shadow: 0 4px 14px rgba(0, 0, 0, 0.03);
}

.sticky-dialog-toolbar {
  position: sticky;
  top: 0;
  z-index: 15;
}

.border-subtle {
  border: 1px solid rgba(var(--v-border-color), 0.15);
}

.toolbar-action-btn {
  height: 36px !important;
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

.official-omr-stage {
  width: 100%;
  border: 1px solid rgba(var(--v-border-color), 0.18);
  box-shadow: 0 12px 32px rgba(15, 23, 42, 0.08);
  overflow-x: auto;
}

.stage-a5 {
  max-width: 920px;
}

.stage-a4 {
  max-width: 1120px;
}

.gap-2 { gap: 8px; }
.gap-3 { gap: 12px; }

@media print {
  .d-print-none {
    display: none !important;
  }
  .qb-print-sheets-v4 {
    padding: 0 !important;
    background: #fff !important;
  }
  .official-omr-stage {
    border: none !important;
    box-shadow: none !important;
    padding: 0 !important;
    max-width: none !important;
  }
}
</style>
