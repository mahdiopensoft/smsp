<template>
  <div class="qb-print-questions-v4" :class="dialogMode ? 'pa-1 is-dialog-mode' : 'pa-4 pa-md-6'">
    <!-- Non-printable Compact Grouped Action Header -->
    <div
      class="d-print-none main-card"
      :class="dialogMode ? 'sticky-dialog-toolbar mb-2 pa-2 px-3 rounded-xl' : 'mb-4 pa-3 px-4 rounded-2xl'"
    >
      <div class="d-flex align-center justify-space-between flex-wrap gap-2">
        <!-- Right Side: Title (Standalone) or Compact Meta (Dialog) -->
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
          <v-chip size="small" color="primary" variant="tonal" class="font-weight-black font-mono">
            {{ activeVersionCode }}
          </v-chip>
          <span class="font-weight-bold">{{ activeVersionLabel || activeVersionCode }}</span>
          <span v-if="enrichedQuestions.length" class="text-caption text-medium-emphasis">
            • {{ enrichedQuestions.length }} سؤالاً • {{ totalScore }} درجة
          </span>
        </div>

        <!-- Left Side: Grouped Controls by Function (Layout • Settings • Export • Print) -->
        <div class="d-flex align-center gap-2 flex-wrap">
          <!-- Model Switcher (standalone page mode only) -->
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

          <!-- Group 1: Paper Layout Mode (A3 / A4 Only) -->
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
          </v-btn-toggle>

          <!-- Group 2: Paper Display Settings Menu (Student Bar, Watermark, Calculator, Line Density) -->
          <v-menu
            v-if="exam"
            v-model="settingsMenuOpen"
            :close-on-content-click="false"
            location="bottom end"
            offset="6"
          >
            <template #activator="{ props: menuProps }">
              <v-btn
                v-bind="menuProps"
                size="small"
                variant="tonal"
                color="secondary"
                rounded="lg"
                prepend-icon="mdi-tune-variant"
                append-icon="mdi-chevron-down"
                class="font-weight-bold px-3 toolbar-action-btn"
              >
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
                  <v-switch
                    v-model="showStudentBar"
                    density="compact"
                    color="primary"
                    hide-details
                    inset
                  />
                </div>

                <div class="d-flex align-center justify-space-between">
                  <span class="text-body-2 font-weight-medium">العلامة المائية</span>
                  <v-switch
                    v-model="showWatermark"
                    density="compact"
                    color="primary"
                    hide-details
                    inset
                  />
                </div>

                <v-divider />

                <div>
                  <div class="text-caption font-weight-bold text-medium-emphasis mb-2">الآلة الحاسبة</div>
                  <v-btn-toggle
                    v-model="calculatorPolicy"
                    mandatory
                    density="compact"
                    color="primary"
                    variant="outlined"
                    rounded="lg"
                    class="w-100"
                  >
                    <v-btn value="none" size="small" class="flex-grow-1 font-weight-bold">بدون</v-btn>
                    <v-btn value="allowed" size="small" class="flex-grow-1 font-weight-bold">يُسمح</v-btn>
                    <v-btn value="prohibited" size="small" class="flex-grow-1 font-weight-bold">يُمنع</v-btn>
                  </v-btn-toggle>
                </div>

                <div>
                  <div class="text-caption font-weight-bold text-medium-emphasis mb-2">كثافة الأسطر</div>
                  <v-btn-toggle
                    v-model="densityMode"
                    mandatory
                    density="compact"
                    color="teal"
                    variant="outlined"
                    rounded="lg"
                    class="w-100"
                  >
                    <v-btn value="auto" size="small" class="flex-grow-1 font-weight-bold">تلقائي</v-btn>
                    <v-btn value="normal" size="small" class="flex-grow-1 font-weight-bold">عادي</v-btn>
                    <v-btn value="compact" size="small" class="flex-grow-1 font-weight-bold">مضغوط</v-btn>
                    <v-btn value="ultra" size="small" class="flex-grow-1 font-weight-bold">فائق</v-btn>
                  </v-btn-toggle>
                </div>
              </div>
            </v-card>
          </v-menu>

          <!-- Group 3: Unified Export & Download Menu (PDF + High-Res PNG + Multi-Sheet PDF Pack) -->
          <v-menu
            v-if="exam && !previewOnly"
            v-model="exportMenuOpen"
            :close-on-content-click="false"
            location="bottom end"
            offset="6"
          >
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
                :loading="exportingImage || exportingPdf || exportingBatchPdf"
                :disabled="loading"
              >
                {{ exportingBatchPdf ? `PDF (${batchProgressText})` : 'تصدير وتنزيل' }}
              </v-btn>
            </template>

            <v-card rounded="xl" elevation="8" class="border-subtle pa-2" min-width="290">
              <div class="px-3 py-2 text-caption font-weight-black text-medium-emphasis">
                تصدير الورقة الحالية
              </div>
              <v-list density="compact" class="pa-0 bg-transparent">
                <v-list-item
                  rounded="lg"
                  :disabled="exportingImage || exportingPdf || exportingBatchPdf || loading"
                  @click="exportMenuOpen = false; downloadOfficialPdf()"
                >
                  <template #prepend>
                    <v-icon color="deep-orange" size="20" class="me-2">mdi-file-pdf-box</v-icon>
                  </template>
                  <v-list-item-title class="text-body-2 font-weight-bold">
                    تنزيل ملف PDF
                  </v-list-item-title>
                  <v-list-item-subtitle class="text-caption">
                    مطابق لمقاس الطباعة (300 DPI)
                  </v-list-item-subtitle>
                </v-list-item>

                <v-list-item
                  rounded="lg"
                  :disabled="exportingImage || exportingPdf || exportingBatchPdf || loading"
                  @click="exportMenuOpen = false; downloadHighResImage()"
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

              <v-divider class="my-2" />

              <div class="px-3 py-1">
                <div class="text-caption font-weight-black text-medium-emphasis mb-2">
                  حزمة PDF متعددة الأوراق
                </div>
                <div class="d-flex align-center flex-wrap gap-1 mb-2" @click.stop>
                  <v-chip
                    v-for="cnt in batchCountOptions"
                    :key="cnt"
                    size="x-small"
                    :color="batchPdfCount === cnt ? 'indigo' : undefined"
                    :variant="batchPdfCount === cnt ? 'flat' : 'outlined'"
                    class="font-weight-bold cursor-pointer"
                    @click.stop="batchPdfCount = cnt"
                  >
                    {{ cnt }}
                  </v-chip>
                </div>
                <v-btn
                  block
                  size="small"
                  color="indigo"
                  variant="tonal"
                  rounded="lg"
                  prepend-icon="mdi-file-document-multiple-outline"
                  class="font-weight-bold"
                  :loading="exportingBatchPdf"
                  :disabled="exportingImage || exportingPdf || loading"
                  @click="exportMenuOpen = false; downloadBatchOfficialPdf()"
                >
                  تنزيل {{ batchPdfCount }} أوراق PDF
                </v-btn>
              </div>
            </v-card>
          </v-menu>

          <!-- Group 4: Primary Print Action -->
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
    </div>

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
import { ref, computed, watch, onMounted, nextTick } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { useDataStore } from '@/stores/dataStore'
import { examsService } from '@/services/examsService'
import YemeniOfficialQuestionPaper from '@/components/omr_templates/YemeniOfficialQuestionPaper.vue'
import { captureOfficialQuestionPaperCanvases, downloadCanvasesAsPdf } from '@/components/omr_templates/questionPaperExporter'

const props = defineProps({
  dialogMode: { type: Boolean, default: false },
  previewOnly: { type: Boolean, default: false },
  hidePrint: { type: Boolean, default: false },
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

// Print layout controls
const officialPaperRef = ref(null)
const viewMode = ref('official_a3')
const showStudentBar = ref(true)
const calculatorPolicy = ref('none')
const showWatermark = ref(true)
const densityMode = ref('auto')
const settingsMenuOpen = ref(false)
const exportMenuOpen = ref(false)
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
  if (officialPaperRef.value?.printOfficialPaper) {
    await officialPaperRef.value.printOfficialPaper()
    return
  }
  window.print()
}

const downloadHighResImage = async () => {
  if (!officialPaperRef.value?.exportHighResImage) return
  exportingImage.value = true
  try {
    const res = await officialPaperRef.value.exportHighResImage(300)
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
</style>
