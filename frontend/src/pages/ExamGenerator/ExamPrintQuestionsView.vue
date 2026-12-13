<template>
  <div class="qb-print-questions-v4" :class="dialogMode ? 'pa-2' : 'pa-4 pa-md-6'">
    <!-- Non-printable Action Header -->
    <div class="d-print-none mb-4 pa-3 px-4 rounded-2xl main-card">
      <div class="d-flex align-center justify-space-between flex-wrap gap-3">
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
        <div v-else class="d-flex align-center gap-2 text-body-2">
          <v-icon size="18" color="primary">mdi-file-document-edit-outline</v-icon>
          <span class="font-weight-bold">{{ activeVersionLabel || activeVersionCode }}</span>
          <span v-if="enrichedQuestions.length" class="text-caption text-medium-emphasis">
            • {{ enrichedQuestions.length }} سؤالاً • {{ totalScore }} درجة
          </span>
        </div>

        <div class="d-flex align-center gap-2 flex-wrap">
          <!-- Model Switcher (only in standalone page mode when exam has multiple models) -->
          <div v-if="!dialogMode && allVersions.length > 1" class="d-flex align-center gap-1">
            <custom-btn
              type="show"
              :isIcon="true"
              label="النموذج السابق"
              icon="mdi-chevron-right"
              color="primary"
              variant="tonal"
              :disabled="activeVersionIdx <= 0"
              title="النموذج السابق"
              :click="() => { stepVersion(-1) }"
            />
            <v-select
              v-model="activeVersionId"
              :items="versionSelectItems"
              item-title="title"
              item-value="value"
              density="compact"
              variant="outlined"
              hide-details
              style="min-width: 150px;"
            />
            <custom-btn
              type="show"
              :isIcon="true"
              label="النموذج التالي"
              icon="mdi-chevron-left"
              color="primary"
              variant="tonal"
              :disabled="activeVersionIdx >= allVersions.length - 1"
              title="النموذج التالي"
              :click="() => { stepVersion(1) }"
            />
          </div>

          <!-- Layout Toggle: Official A3 / Official A4 / Classic -->
          <v-btn-toggle
            v-model="viewMode"
            mandatory
            density="compact"
            color="primary"
            variant="outlined"
            rounded="lg"
          >
            <v-btn value="official_a3" size="small" class="font-weight-bold" prepend-icon="mdi-book-open-page-variant-outline">
              A3 وزاري
            </v-btn>
            <v-btn value="official_a4" size="small" class="font-weight-bold" prepend-icon="mdi-file-outline">
              A4 صفحتان
            </v-btn>
            <v-btn value="classic" size="small" class="font-weight-bold" prepend-icon="mdi-view-agenda-outline">
              مبسّط
            </v-btn>
          </v-btn-toggle>

          <custom-btn
            type="show"
            label="تنزيل صورة (600 DPI)"
            icon="mdi-image-outline"
            color="teal"
            variant="tonal"
            v-if="viewMode !== 'classic' && exam"
            class="font-weight-bold px-3"
            :loading="exportingImage"
            :disabled="exportingPdf || loading"
            title="تنزيل الورقة كصورة PNG فائقة الدقة 300 DPI جاهزة للإرسال والطباعة"
            :click="downloadHighResImage"
          />

          <custom-btn
            type="show"
            label="تنزيل PDF"
            icon="mdi-file-pdf-box"
            color="deep-orange"
            variant="tonal"
            v-if="viewMode !== 'classic' && exam"
            class="font-weight-bold px-3"
            :loading="exportingPdf"
            :disabled="exportingImage || exportingBatchPdf || loading"
            title="تنزيل ملف PDF مطابق لمقاس الورقة الفعلي (A3 عرضي أو A4 طولي) جاهز للطباعة"
            :click="downloadOfficialPdf"
          />

          <div v-if="viewMode !== 'classic' && exam" class="d-flex align-center gap-1">
            <v-select
              v-model="batchPdfCount"
              :items="batchCountOptions"
              density="compact"
              variant="outlined"
              hide-details
              style="width: 86px;"
            />
            <custom-btn
              type="show"
              :label="exportingBatchPdf ? `PDF (${batchProgressText})` : `تنزيل ${batchPdfCount} أوراق PDF`"
              icon="mdi-file-document-multiple-outline"
              color="indigo"
              variant="tonal"
              class="font-weight-bold px-3"
              :loading="exportingBatchPdf"
              :disabled="exportingImage || exportingPdf || loading"
              title="تنزيل عدة نماذج أو نسخ من أوراق الأسئلة مدمجة في ملف PDF واحد جاهز للطباعة"
              :click="downloadBatchOfficialPdf"
            />
          </div>

          <custom-btn
            type="add"
            label="طباعة الورقة"
            icon="mdi-printer"
            color="primary"
            class="font-weight-bold px-5"
            :click="print"
          />
        </div>
      </div>

      <!-- Fine-Grained Print Options Bar (for Official Ministerial Paper) -->
      <div
        v-if="viewMode !== 'classic' && exam"
        class="mt-3 pt-3 border-t d-flex align-center justify-space-between flex-wrap gap-3"
      >
        <div class="d-flex align-center flex-wrap gap-4">
          <v-switch
            v-model="showStudentBar"
            label="سطر بيانات الطالب"
            density="compact"
            color="primary"
            hide-details
            inset
          />
          <v-switch
            v-model="showWatermark"
            label="العلامة المائية"
            density="compact"
            color="primary"
            hide-details
            inset
          />
          <div class="d-flex align-center gap-2">
            <span class="text-caption font-weight-bold text-medium-emphasis">الآلة الحاسبة:</span>
            <v-btn-toggle
              v-model="calculatorPolicy"
              mandatory
              density="compact"
              color="primary"
              variant="outlined"
              rounded="lg"
            >
              <v-btn value="none" size="x-small" class="font-weight-bold">بدون</v-btn>
              <v-btn value="allowed" size="x-small" class="font-weight-bold">يُسمح</v-btn>
              <v-btn value="prohibited" size="x-small" class="font-weight-bold">يُمنع</v-btn>
            </v-btn-toggle>
          </div>
        </div>

        <div class="d-flex align-center gap-2">
          <span class="text-caption font-weight-bold text-medium-emphasis">كثافة الأسطر:</span>
          <v-btn-toggle
            v-model="densityMode"
            mandatory
            density="compact"
            color="teal"
            variant="outlined"
            rounded="lg"
          >
            <v-btn value="auto" size="x-small" class="font-weight-bold">تلقائي</v-btn>
            <v-btn value="normal" size="x-small" class="font-weight-bold">عادي</v-btn>
            <v-btn value="compact" size="x-small" class="font-weight-bold">مضغوط</v-btn>
            <v-btn value="ultra" size="x-small" class="font-weight-bold">فائق</v-btn>
          </v-btn-toggle>
        </div>
      </div>
    </div>

    <!-- Loading State -->
    <div v-if="loading" class="text-center py-12 main-card rounded-2xl">
      <v-progress-circular indeterminate color="primary" size="48" class="mb-3" />
      <p class="text-subtitle-1 font-weight-bold">جاري تحميل بيانات الاختبار والأسئلة...</p>
    </div>

    <!-- ═══ MODE 1: OFFICIAL YEMENI MINISTRY QUESTION PAPER (A3 / A4 MILLIMETER EXACT) ═══ -->
    <div v-else-if="exam && viewMode !== 'classic'" class="official-paper-scroll-host">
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

    <!-- ═══ MODE 2: CLASSIC CARD PRINT SHEET (Preserved Legacy Option) ═══ -->
    <div ref="classicPaperRef" class="print-paper-sheet pa-8 rounded-2xl mx-auto" v-else-if="exam">
      <div class="exam-paper-header mb-8 pb-6 border-b-2 border-slate-300 text-center">
        <div class="text-caption text-medium-emphasis mb-1">{{ ministryHeading }}</div>
        <h1 class="text-h4 font-weight-black mb-3">{{ exam.title }}</h1>
        <div class="d-flex justify-center flex-wrap gap-4 text-body-1 font-weight-bold mb-4">
          <span v-if="activeVersionLabel" class="paper-badge"><strong>النموذج:</strong> {{ activeVersionLabel }}</span>
          <span class="paper-badge"><strong>المادة:</strong> {{ subjectName }}</span>
          <span class="paper-badge"><strong>{{ exam.institution_type === 'institute' ? 'التخصص:' : exam.institution_type === 'university' ? 'القسم:' : 'الصف:' }}</strong> {{ levelName }}</span>
          <span class="paper-badge"><strong>الزمن:</strong> ساعتان</span>
          <span class="paper-badge"><strong>الدرجة الكلية:</strong> {{ totalScore }}</span>
        </div>
      </div>

      <div class="questions-list d-flex flex-column gap-6">
        <div
          v-for="(q, index) in enrichedQuestions"
          :key="q.orderId || q.id || index"
          class="question-paper-item break-inside-avoid pa-4 rounded-xl border-subtle"
        >
          <div v-if="q.sectionHeader" class="mb-3 pb-2 border-b text-subtitle-2 font-weight-black text-primary">
            {{ q.sectionHeader }}
          </div>
          <div class="d-flex align-start mb-2">
            <span class="q-number-badge font-weight-black me-3 flex-shrink-0">{{ q.orderIndex || index + 1 }}</span>
            <div class="flex-grow-1">
              <div class="d-flex justify-space-between align-start gap-2 mb-3">
                <div v-if="q.content" class="text-body-1 font-weight-bold quran-print-text" v-html="$sanitizeHtml(q.content)" />
                <div v-else class="text-caption text-medium-emphasis font-weight-medium">سؤال مصوّر:</div>
                <span class="score-chip font-weight-bold">({{ q.assignedMark }} درجات)</span>
              </div>

              <div v-if="q.image" class="mb-3">
                <img :src="resolvePaperMediaUrl(q.image)" alt="صورة السؤال" class="print-question-img rounded-lg bg-white" />
              </div>

              <div
                v-if="!(!q.content && q.image) && ((q.options && q.options.length > 0) || q.questionType === 'mcq' || q.questionType === 'Single Choice' || q.questionType === 'Multiple Choice')"
                class="options-grid mt-3"
              >
                <div v-for="(opt, idx) in q.options" :key="opt.id || idx" class="option-pill d-flex align-center">
                  <span class="option-circle me-2 flex-shrink-0">{{ ['أ', 'ب', 'ج', 'د', 'هـ', 'و'][idx] || idx + 1 }}</span>
                  <div class="flex-grow-1">
                    <span v-if="opt.text" class="font-weight-medium quran-print-text">{{ opt.text }}</span>
                    <div v-if="opt.image" class="mt-1">
                      <img :src="resolvePaperMediaUrl(opt.image)" alt="صورة الخيار" class="print-option-img rounded" />
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>

      <div class="footer mt-12 text-center text-body-2 pt-6 border-t border-slate-200">
        <p class="font-weight-bold text-medium-emphasis mb-0">*** انتهت الأسئلة - مع تمنياتنا بالتوفيق والنجاح ***</p>
      </div>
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
import { ref, computed, watch, onMounted, nextTick } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { useDataStore } from '@/stores/dataStore'
import { examsService } from '@/services/examsService'
import YemeniOfficialQuestionPaper from '@/components/omr_templates/YemeniOfficialQuestionPaper.vue'
import { resolvePaperMediaUrl } from '@/components/omr_templates/questionPaperEngine'
import { captureOfficialQuestionPaperCanvases, downloadCanvasesAsPdf } from '@/components/omr_templates/questionPaperExporter'
import { printElementInIframe } from './utils/dialogPrintHelper'

const props = defineProps({
  dialogMode: { type: Boolean, default: false },
  examId: { type: [Number, String], default: null },
  versionId: { type: [Number, String], default: null },
  examData: { type: Object, default: null },
  versionData: { type: Object, default: null },
})

const router = useRouter()
const route = useRoute()
const store = useDataStore()

const loading = ref(true)
const exam = ref(null)
const allVersions = ref([])
const activeVersionId = ref(null)
const auxiliaryAssets = ref([])
const subjectName = ref('')
const levelName = ref('')

// Print layout controls
const officialPaperRef = ref(null)
const classicPaperRef = ref(null)
const viewMode = ref('official_a3')
const showStudentBar = ref(true)
const calculatorPolicy = ref('none')
const showWatermark = ref(true)
const densityMode = ref('auto')
const exportingImage = ref(false)
const exportingPdf = ref(false)
const exportingBatchPdf = ref(false)
const batchPdfCount = ref(5)
const batchCountOptions = [2, 3, 5, 10, 15, 20]
const batchProgressText = ref('')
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

const ministryHeading = computed(() => {
  if (exam.value?.institution_type === 'institute') return 'الجمهورية اليمنية - وزارة التعليم الفني والتدريب المهني'
  if (exam.value?.institution_type === 'university') return 'الجمهورية اليمنية - وزارة التعليم العالي والبحث العلمي'
  return 'الجمهورية اليمنية - وزارة التربية والتعليم'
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
      levelName.value = props.examData.institution_type === 'institute'
        ? (props.examData.specialization_name || props.examData.curriculum_name || 'التخصص المهني')
        : (props.examData.classTrackName || props.examData.class_track_name || props.examData.level_name || 'الصف العام')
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
        levelName.value = details.institution_type === 'institute'
          ? (details.specialization_name || details.curriculum_name || 'التخصص المهني')
          : (details.classTrackName || details.level_name || 'الصف العام')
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
    levelName.value = loadedExam.level_name || 'الصف العام'
  } catch (err) {
    console.error('Error loading print view:', err)
  } finally {
    loading.value = false
  }
}

onMounted(loadQuestionsPrintData)

watch(
  () => [props.examId, props.versionId, props.versionData?.id],
  () => {
    if (props.dialogMode) {
      loadQuestionsPrintData()
    }
  }
)

const print = async () => {
  if (viewMode.value !== 'classic' && officialPaperRef.value?.printOfficialPaper) {
    await officialPaperRef.value.printOfficialPaper()
    return
  }
  if (props.dialogMode && classicPaperRef.value) {
    await printElementInIframe(classicPaperRef.value, {
      title: `ورقة_الأسئلة_${exam.value?.title || ''}_${activeVersionCode.value || ''}`,
    })
    return
  }
  window.print()
}

const downloadHighResImage = async () => {
  if (!officialPaperRef.value?.exportHighResImage) return
  exportingImage.value = true
  try {
    const res = await officialPaperRef.value.exportHighResImage(600)
    exportNotice.value = {
      show: true,
      color: 'success',
      text: `تم تنزيل ${res.pages > 1 ? `${res.pages} صور` : 'الصورة'} بدقة فائقة (${res.widthPx}×${res.heightPx} بكسل — ${res.dpi} DPI — ${res.formatLabel})`,
    }
  } catch (err) {
    console.error('High-res image export failed:', err)
    exportNotice.value = {
      show: true,
      color: 'error',
      text: 'تعذّر تصدير الصورة عالية الدقة. تأكد من اكتمال تحميل صور الأسئلة ثم أعد المحاولة.',
    }
  } finally {
    exportingImage.value = false
  }
}

const downloadOfficialPdf = async () => {
  if (!officialPaperRef.value?.exportOfficialPdf) return
  exportingPdf.value = true
  try {
    const res = await officialPaperRef.value.exportOfficialPdf(600)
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

const downloadBatchOfficialPdf = async () => {
  if (!officialPaperRef.value?.paperRootRef || exportingBatchPdf.value || !exam.value?.id) return
  exportingBatchPdf.value = true
  const count = Math.max(1, Number(batchPdfCount.value) || 5)
  const originalVersionId = activeVersionId.value
  const isA3 = viewMode.value === 'official_a3' && Boolean(officialPaperRef.value?.hasSecondPage)
  const widthMm = isA3 ? 420 : 210
  const heightMm = 297
  const sizeTag = isA3 ? 'A3' : 'A4'
  const allCanvases = []

  try {
    const versions = allVersions.value.length > 0 ? allVersions.value : [activeVersion.value].filter(Boolean)
    for (let i = 0; i < count; i++) {
      batchProgressText.value = `${i + 1}/${count}`
      const targetVer = versions[i % versions.length]
      if (targetVer && Number(targetVer.id) !== Number(activeVersionId.value)) {
        await ensureActiveVersionQuestionsLoaded(targetVer, exam.value.id)
        activeVersionId.value = targetVer.id
        await nextTick()
        // Wait for DOM measurement & fonts to settle on the newly selected model
        await new Promise((r) => setTimeout(r, 260))
      }
      const rootEl = officialPaperRef.value?.paperRootRef
      if (rootEl) {
        const canvases = await captureOfficialQuestionPaperCanvases(rootEl, {
          filenameBase: `ورقة_أسئلة_${subjectName.value}`,
          isA3,
          dpi: 300,
        })
        allCanvases.push(...canvases)
      }
    }

    if (allCanvases.length > 0) {
      downloadCanvasesAsPdf({
        canvases: allCanvases,
        widthMm,
        heightMm,
        filenameBase: `حزمة_أوراق_الأسئلة_${subjectName.value}_${count}_أوراق`,
        sizeTag,
      })
      exportNotice.value = {
        show: true,
        color: 'success',
        text: `تم تنزيل حزمة ${count} أوراق أسئلة في ملف PDF واحد (${allCanvases.length} صفحة — ${sizeTag} — 300 DPI)`,
      }
    }
  } catch (err) {
    console.error('Batch Question Paper PDF export failed:', err)
    exportNotice.value = {
      show: true,
      color: 'error',
      text: 'تعذّر إنشاء حزمة PDF لأوراق الأسئلة.',
    }
  } finally {
    if (originalVersionId && Number(originalVersionId) !== Number(activeVersionId.value)) {
      activeVersionId.value = originalVersionId
    }
    exportingBatchPdf.value = false
    batchProgressText.value = ''
  }
}
</script>

<style scoped>
.qb-print-questions-v4 {
  color: rgb(var(--v-theme-on-surface));
}

.main-card {
  background: rgb(var(--v-theme-surface)) !important;
  border: 1px solid rgba(var(--v-border-color), 0.12);
  box-shadow: 0 4px 15px rgba(0, 0, 0, 0.03);
}

.official-paper-scroll-host {
  width: 100%;
  overflow-x: auto;
  padding: 12px 4px 28px 4px;
  background: rgba(15, 23, 42, 0.04);
  border-radius: 16px;
}

.print-paper-sheet {
  background: rgb(var(--v-theme-surface)) !important;
  max-width: 210mm;
  min-height: 297mm;
  border: 1px solid rgba(var(--v-border-color), 0.12);
}

.paper-badge {
  padding: 4px 12px;
  border-radius: 8px;
  background: rgba(var(--v-theme-primary), 0.08);
  font-size: 0.85rem;
}

.border-subtle {
  border: 1px solid rgba(var(--v-border-color), 0.15);
}

.q-number-badge {
  width: 30px;
  height: 30px;
  border-radius: 8px;
  background: rgb(var(--v-theme-primary));
  color: #ffffff;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 0.9rem;
}

.score-chip {
  font-size: 0.8rem;
  color: rgb(var(--v-theme-primary));
  white-space: nowrap;
}

.print-question-img {
  max-width: 100%;
  height: auto;
  display: block;
}

.print-option-img {
  max-width: 180px;
  max-height: 90px;
  object-fit: contain;
}

.options-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px;
}

.option-pill {
  padding: 6px 10px;
  border-radius: 8px;
  border: 1px solid rgba(var(--v-border-color), 0.15);
}

.option-circle {
  width: 24px;
  height: 24px;
  border-radius: 6px;
  background: rgba(var(--v-theme-primary), 0.12);
  color: rgb(var(--v-theme-primary));
  font-weight: 800;
  font-size: 0.8rem;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}
</style>
