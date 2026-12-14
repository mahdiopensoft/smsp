<template>
  <CustomDialog
    :model-value="modelValue"
    @update:model-value="$emit('update:modelValue', $event)"
    width="95vw"
    height="92vh"
    :title="dialogTitle"
    :subTitle="dialogSubtitle"
    :showClose="true"
  >
    <div v-if="envelope" class="packet-dialog-shell">
      <!-- Top Control & Confirmation Strip -->
      <div class="d-print-none packet-toolbar rounded-xl border border-slate-200 bg-white pa-3 px-4 mb-3">
        <div class="d-flex align-center justify-space-between flex-wrap gap-3">
          <!-- Packet Metadata & Track Switcher -->
          <div class="d-flex align-center gap-2 flex-wrap">
            <div class="packet-mode-switch pa-1 rounded-xl">
              <button
                type="button"
                class="packet-mode-btn"
                :class="{ 'is-active': activePacketType === 'questions' }"
                @click="switchPacketType('questions')"
              >
                <v-icon size="15">mdi-file-document-outline</v-icon>
                أوراق الأسئلة
                <v-icon v-if="envelope.questions_printed" size="14" color="success">mdi-check-circle</v-icon>
              </button>
              <button
                type="button"
                class="packet-mode-btn"
                :class="{ 'is-active': activePacketType === 'omr_sheets' }"
                @click="switchPacketType('omr_sheets')"
              >
                <v-icon size="15">mdi-checkbox-marked-circle-outline</v-icon>
                أوراق التظليل (OMR)
                <v-icon v-if="envelope.omr_printed" size="14" color="success">mdi-check-circle</v-icon>
              </button>
            </div>

            <v-chip size="small" color="primary" variant="tonal" class="font-weight-bold font-mono">
              {{ students.length }} ورقة
            </v-chip>
            <v-chip size="small" color="secondary" variant="tonal" class="font-weight-bold">
              {{ effectiveOrder === 'descending' ? 'ترتيب عكسي (للآلات Face-Up)' : 'ترتيب تصاعدي (Face-Down)' }}
            </v-chip>

            <div v-if="activePacketType === 'questions'" class="packet-mode-switch pa-1 rounded-lg">
              <button
                type="button"
                class="packet-mode-btn text-caption"
                :class="{ 'is-active': questionLayout === 'a3' }"
                @click="questionLayout = 'a3'"
              >
                A3 وزاري
              </button>
              <button
                type="button"
                class="packet-mode-btn text-caption"
                :class="{ 'is-active': questionLayout === 'a4' }"
                @click="questionLayout = 'a4'"
              >
                A4 صفحتان
              </button>
            </div>

            <div v-else class="packet-mode-switch pa-1 rounded-lg">
              <button
                type="button"
                class="packet-mode-btn text-caption"
                :class="{ 'is-active': omrLayout === 'compact_a5' }"
                @click="omrLayout = 'compact_a5'"
              >
                A5 عرضي
              </button>
              <button
                type="button"
                class="packet-mode-btn text-caption"
                :class="{ 'is-active': omrLayout === 'full_a4' }"
                @click="omrLayout = 'full_a4'"
              >
                A4 عرضي
              </button>
            </div>

            <div class="d-flex align-center gap-1">
              <span class="text-caption font-weight-bold text-medium-emphasis">عدد PDF:</span>
              <v-select
                v-model="pdfBatchCount"
                :items="pdfBatchCountOptions"
                item-title="title"
                item-value="value"
                density="compact"
                variant="outlined"
                hide-details
                style="width: 105px;"
              />
            </div>
          </div>

          <!-- Primary Print, Batch PDF & Explicit Operator Confirmation Actions -->
          <div class="d-flex align-center gap-2 flex-wrap">
            <custom-btn
              type="show"
              :label="exportingBatchPdf ? `تجهيز PDF (${pdfProgressText})...` : `تنزيل PDF (${effectivePdfCount} ${activePacketType === 'questions' ? 'أسئلة' : 'إجابة'})`"
              icon="mdi-file-pdf-box"
              color="deep-orange"
              variant="tonal"
              class="font-weight-bold"
              :loading="exportingBatchPdf"
              :disabled="loading || !students.length || printingAll"
              :click="exportEnvelopeBatchPdf"
            />
            <custom-btn
              type="add"
              :label="printingAll ? 'جاري تجهيز حزمة الطباعة...' : `طباعة حزمة المظروف كاملة (${students.length} ورقة)`"
              icon="mdi-printer"
              color="primary"
              class="font-weight-bold px-5"
              :loading="printingAll"
              :disabled="loading || !students.length || exportingBatchPdf"
              :click="printEntireEnvelopePacket"
            />
            <custom-btn
              type="add"
              :label="isCurrentTrackConfirmed ? 'تم توثيق الطباعة ✓' : confirmTrackLabel"
              :icon="isCurrentTrackConfirmed ? 'mdi-check-decagram' : 'mdi-check-circle-outline'"
              :color="isCurrentTrackConfirmed ? 'teal-darken-1' : 'success'"
              :variant="isCurrentTrackConfirmed ? 'tonal' : 'flat'"
              class="font-weight-bold"
              :loading="confirmingTrack"
              :disabled="loading || !students.length"
              :click="confirmCurrentTrackPrinted"
            />
          </div>
        </div>

        <!-- Post-Print Explicit Confirmation Alert -->
        <v-alert
          v-if="awaitingConfirmation && !isCurrentTrackConfirmed"
          type="warning"
          variant="tonal"
          density="compact"
          class="rounded-xl mt-3"
          icon="mdi-printer-check"
        >
          <div class="d-flex align-center justify-space-between flex-wrap gap-2">
            <div class="text-caption font-weight-bold">
              أُرسل أمر الطباعة للـ {{ students.length }} ورقة ({{ envelope.seat_from }} ← {{ envelope.seat_to }}).
              تحقّق من خروج الأوراق سليمة من الطابعة ثم اضغط <strong>«{{ confirmTrackLabel }}»</strong> للتوثيق في قاعدة البيانات.
            </div>
            <div class="d-flex align-center gap-2">
              <custom-btn
                type="add"
                :label="confirmTrackLabel"
                icon="mdi-check"
                color="success"
                class="font-weight-bold"
                :loading="confirmingTrack"
                :click="confirmCurrentTrackPrinted"
              />
              <custom-btn
                type="show"
                label="تسجيل تالف / إعادة طباعة"
                icon="mdi-printer-alert"
                variant="outlined"
                color="warning"
                :click="() => $emit('request-reprint', envelope)"
              />
            </div>
          </div>
        </v-alert>
      </div>

      <!-- Loading State -->
      <div v-if="loading" class="text-center py-12 rounded-2xl border bg-white">
        <v-progress-circular indeterminate color="primary" size="46" class="mb-3" />
        <div class="text-subtitle-2 font-weight-bold">
          جاري تحميل طلاب المظروف ({{ envelope.students_count }} طالب) ونماذجهم الفعلية...
        </div>
        <div v-if="versionsLoadProgress" class="text-caption text-medium-emphasis mt-1">
          {{ versionsLoadProgress }}
        </div>
      </div>

      <!-- Empty State -->
      <div v-else-if="!students.length" class="text-center py-12 rounded-2xl border bg-white text-medium-emphasis">
        <v-icon size="46" class="mb-2">mdi-account-off-outline</v-icon>
        <div class="font-weight-bold">لا يوجد طلاب مرتبطون بهذا المظروف.</div>
      </div>

      <!-- Packet Preview & Full Print Host -->
      <div v-else>
        <!-- Preview Pagination Bar (Hidden during print) -->
        <div
          v-if="!renderingAllForPrint && totalPages > 1"
          class="d-print-none d-flex align-center justify-space-between flex-wrap gap-2 mb-3 px-2"
        >
          <span class="text-caption font-weight-bold text-medium-emphasis">
            عرض المعاينة: الأوراق {{ pageStartIndex + 1 }} – {{ Math.min(pageStartIndex + perPage, students.length) }} من إجمالي {{ students.length }} ورقة
            (زر «طباعة حزمة المظروف كاملة» يطبع جميع الـ {{ students.length }} ورقة دفعة واحدة)
          </span>
          <v-pagination
            v-model="currentPage"
            :length="totalPages"
            total-visible="7"
            density="compact"
            rounded="lg"
            active-color="primary"
          />
        </div>

        <!-- Scrollable Preview Wrapper (Never Clipped During Print) -->
        <div class="packet-sheets-scroller">
          <div ref="printContainerRef" class="packet-print-inner">
            <div
              v-for="(st, idx) in renderedStudents"
              :key="`${activePacketType}-${st.id}-${idx}`"
              class="packet-sheet-page"
            >
            <!-- Non-printable Student Strip Header in Preview -->
            <div class="d-print-none student-preview-strip d-flex align-center justify-space-between flex-wrap gap-2 px-3 py-1.5 mb-2 rounded-lg">
              <div class="d-flex align-center gap-2 text-caption">
                <v-chip size="x-small" color="primary" variant="flat" class="font-mono font-weight-black">
                  #{{ st.envelope_serial }}
                </v-chip>
                <strong class="text-slate-900">{{ st.studentName }}</strong>
                <span class="text-medium-emphasis">•</span>
                <span>جلوس: <strong class="font-mono text-primary">{{ st.seatNumber }}</strong></span>
                <span v-if="st.secretNumber" class="text-medium-emphasis">• سري: <strong class="font-mono">{{ st.secretNumber }}</strong></span>
                <span class="text-medium-emphasis">•</span>
                <v-chip size="x-small" color="teal-darken-1" variant="tonal" class="font-mono font-weight-bold">
                  نموذج {{ st.versionCode }}
                </v-chip>
              </div>
              <span class="text-caption text-medium-emphasis">
                {{ st.committeeName }} — {{ st.schoolName }}
              </span>
            </div>

            <!-- STREAM A: REAL OFFICIAL YEMENI MINISTRY OMR SHEET (A5 / A4) -->
            <div v-if="activePacketType === 'omr_sheets'" class="omr-sheet-frame mx-auto bg-white" :class="omrLayout === 'full_a4' ? 'omr-frame-a4' : ''">
              <YemeniMinistrySheet
                :layout-mode="omrLayout"
                :student-name="st.studentName"
                :seat-number="st.seatNumber"
                :serial-number="st.secretNumber || st.versionCode"
                :model-code="st.versionCode"
                :exam-subject="subjectName"
                :subject-code="subjectCode"
                :exam-stage-title="stageTitle"
                :exam-year="examYear"
                :center-name="st.examCenterName"
                :center-code="st.examCenterCode"
                :envelope-no="st.envelopeNumber"
                :governorate="st.governorateName"
                :directorate="st.directorateName"
                :emblem-type="emblemType"
                :ministry-name="ministryName"
                :barcode-value="st.barcodeValue"
                :qr-value="st.qrValue"
                :total-questions="getVersionQuestionsCount(st.versionId)"
                :sections="getVersionOmrSections(st.versionId)"
                :interactive="false"
              />
            </div>

            <!-- STREAM B: REAL OFFICIAL YEMENI MINISTRY QUESTION PAPER (A3 / A4) -->
            <div v-else class="question-paper-frame mx-auto bg-white">
              <YemeniOfficialQuestionPaper
                :exam-title="exam?.title || ''"
                :exam-subject="subjectName"
                :stage-title="stageTitle"
                :exam-year="examYear"
                :governorate="st.governorateName"
                :directorate="st.directorateName"
                :center-name="st.examCenterName"
                :center-code="st.examCenterCode"
                :envelope-no="st.envelopeNumber"
                :student-name="st.studentName"
                :seat-number="st.seatNumber"
                :secret-number="st.secretNumber"
                :student-photo="st.studentPhoto || ''"
                :model-code="st.versionCode"
                :reference-code="st.versionCode"
                :total-score="getVersionTotalMarks(st.versionId)"
                :questions="getVersionQuestions(st.versionId)"
                :default-layout="questionLayout"
                :is-blank-mode="false"
                :hide-toolbar="true"
                :show-student-bar="true"
              />
            </div>
          </div>
          </div>
        </div>
      </div>
    </div>

    <template #actions>
      <div class="d-flex align-center justify-space-between w-100 flex-wrap gap-2">
        <div class="d-flex align-center gap-2 text-caption text-medium-emphasis">
          <v-icon size="15" :color="envelope?.questions_printed ? 'success' : 'grey'">
            {{ envelope?.questions_printed ? 'mdi-check-circle' : 'mdi-circle-outline' }}
          </v-icon>
          <span>الأسئلة</span>
          <span>•</span>
          <v-icon size="15" :color="envelope?.omr_printed ? 'success' : 'grey'">
            {{ envelope?.omr_printed ? 'mdi-check-circle' : 'mdi-circle-outline' }}
          </v-icon>
          <span>OMR</span>
          <span>•</span>
          <v-icon size="15" :color="envelope?.label_printed ? 'success' : 'grey'">
            {{ envelope?.label_printed ? 'mdi-check-circle' : 'mdi-circle-outline' }}
          </v-icon>
          <span>الليبل</span>
        </div>

        <custom-btn
          label="إغلاق"
          variant="outlined"
          color="secondary"
          class="font-weight-bold px-5"
          :click="() => $emit('update:modelValue', false)"
        />
      </div>
    </template>
  </CustomDialog>
</template>

<script setup>
import { ref, computed, watch, nextTick } from 'vue'
import { examsService } from '@/services/examsService'
import YemeniMinistrySheet from '@/components/omr_templates/YemeniMinistrySheet.vue'
import YemeniOfficialQuestionPaper from '@/components/omr_templates/YemeniOfficialQuestionPaper.vue'
import { buildOfficialQuestionPaperPrintCss } from '@/components/omr_templates/questionPaperPrintStyles'
import { exportBatchQuestionPapersPdf, exportBatchSvgSheetsPdf } from '@/components/omr_templates/questionPaperExporter'
import { printElementInIframe } from '../utils/dialogPrintHelper'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  exam: { type: Object, required: true },
  envelope: { type: Object, default: null },
  packetType: { type: String, default: 'omr_sheets' }, // 'omr_sheets' | 'questions'
  sheetOrder: { type: String, default: 'ascending' },
  defaultQuestionLayout: { type: String, default: 'a3' },
  defaultOmrLayout: { type: String, default: 'compact_a5' },
})

const emit = defineEmits(['update:modelValue', 'track-confirmed', 'request-reprint'])

const loading = ref(false)
const printingAll = ref(false)
const exportingBatchPdf = ref(false)
const pdfProgressText = ref('')
const pdfBatchCount = ref(5)
const pdfExportSliceLimit = ref(null)
const confirmingTrack = ref(false)
const renderingAllForPrint = ref(false)
const awaitingConfirmation = ref(false)
const versionsLoadProgress = ref('')

const activePacketType = ref(props.packetType || 'omr_sheets')
const questionLayout = ref(props.defaultQuestionLayout === 'a4' ? 'a4' : 'a3')
const omrLayout = ref(props.defaultOmrLayout === 'full_a4' ? 'full_a4' : 'compact_a5')
const effectiveOrder = ref(props.sheetOrder || 'ascending')
const students = ref([])
const versionQuestionsMap = ref({})
const versionMarksMap = ref({})
const currentPage = ref(1)
const printContainerRef = ref(null)

const perPage = computed(() => (activePacketType.value === 'omr_sheets' ? 6 : 3))
const totalPages = computed(() => Math.max(1, Math.ceil(students.value.length / perPage.value)))
const pageStartIndex = computed(() => (currentPage.value - 1) * perPage.value)

const pdfBatchCountOptions = computed(() => {
  const total = students.value.length || 0
  const base = [
    { title: '5 أوراق', value: 5 },
    { title: '10 أوراق', value: 10 },
    { title: '20 ورقة', value: 20 },
    { title: `الكل (${total})`, value: 0 },
  ]
  return base
})

const effectivePdfCount = computed(() => {
  const total = students.value.length
  if (!total) return 0
  if (!pdfBatchCount.value || pdfBatchCount.value <= 0) return total
  return Math.min(total, pdfBatchCount.value)
})

const renderedStudents = computed(() => {
  if (pdfExportSliceLimit.value !== null) {
    return students.value.slice(0, pdfExportSliceLimit.value)
  }
  if (renderingAllForPrint.value) return students.value
  return students.value.slice(pageStartIndex.value, pageStartIndex.value + perPage.value)
})

const dialogTitle = computed(() => {
  const code = props.envelope?.envelope_code || ''
  return activePacketType.value === 'questions'
    ? `طباعة حزمة أوراق الأسئلة للمظروف — ${code}`
    : `طباعة حزمة أوراق التظليل (OMR) للمظروف — ${code}`
})

const dialogSubtitle = computed(() => {
  const e = props.envelope
  if (!e) return ''
  return `${e.examCenterName || ''} (${e.examCenterCode || ''}) • نطاق الجلوس: ${e.seat_from} ← ${e.seat_to} • ${e.students_count} طالب`
})

const isCurrentTrackConfirmed = computed(() => {
  if (!props.envelope) return false
  return activePacketType.value === 'questions'
    ? Boolean(props.envelope.questions_printed)
    : Boolean(props.envelope.omr_printed)
})

const confirmTrackLabel = computed(() =>
  activePacketType.value === 'questions'
    ? 'تأكيد خروج أوراق الأسئلة سليمة'
    : 'تأكيد خروج أوراق OMR سليمة'
)

const subjectName = computed(() => props.exam?.subjectName || props.exam?.subject_name || 'المادة الدراسية')
const subjectCode = computed(() => String(props.exam?.subject_id || (typeof props.exam?.subject === 'object' ? props.exam?.subject?.id : props.exam?.subject) || '1'))
const stageTitle = computed(() => {
  const e = props.exam || {}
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
  const y = props.exam?.yearName || props.exam?.year_name || ''
  return y && y !== '-' ? String(y) : ''
})
const emblemType = computed(() => {
  const inst = props.exam?.institution_type || 'school'
  if (inst === 'university') return 'university_seal'
  if (inst === 'institute') return 'institute_seal'
  return 'republic_eagle'
})
const ministryName = computed(() => {
  const inst = props.exam?.institution_type || 'school'
  if (inst === 'university') return 'وزارة التعليم العالي والبحث العلمي'
  if (inst === 'institute') return 'وزارة التعليم الفني والتدريب المهني'
  return 'وزارة التربية والتعليم والبحث العلمي'
})

const isTrueFalseQuestion = (q) => {
  const t = String(q?.questionType || q?.question_type || q?.type || '').toLowerCase()
  if (t.includes('true') || t.includes('false') || t.includes('صح') || t.includes('خطأ') || t === 'tf') return true
  const opts = Array.isArray(q?.options) ? q.options : []
  return opts.length === 2 && opts.some(o => ['صح', 'صواب', 'true'].includes(String(o.text || '').trim().toLowerCase()))
}

const isNonOmrQuestion = (q) => {
  const t = String(q?.questionType || q?.question_type || '').toLowerCase().trim()
  return (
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
  )
}

const getVersionQuestions = (versionId) => versionQuestionsMap.value[versionId] || []
const getVersionOmrQuestions = (versionId) => getVersionQuestions(versionId).filter((q) => !isNonOmrQuestion(q))
const getVersionQuestionsCount = (versionId) => {
  const omrQs = getVersionOmrQuestions(versionId)
  if (omrQs.length > 0) return omrQs.length
  return getVersionQuestions(versionId).length || props.exam?.questions_count || 50
}
const getVersionTotalMarks = (versionId) => versionMarksMap.value[versionId] || props.exam?.total_marks || 100

const getVersionOmrSections = (versionId) => {
  const qs = getVersionOmrQuestions(versionId)
  if (!qs.length) {
    const total = getVersionQuestionsCount(versionId)
    return total <= 20
      ? [{ id: 'sec1', title: 'أسئلة الاختيار من متعدد', type: 'mcq', from_q: 1, to_q: total, choices: ['1', '2', '3', '4'], mark: 1 }]
      : [
          { id: 'sec1', title: 'القسم الأول: أسئلة الصواب والخطأ', type: 'true_false', from_q: 1, to_q: 20, choices: ['صح', 'خطأ'], mark: 1 },
          { id: 'sec2', title: 'القسم الثاني: أسئلة الاختيار من متعدد', type: 'mcq', from_q: 21, to_q: total, choices: ['1', '2', '3', '4'], mark: 2 },
        ]
  }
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
      groups.push({ type: qType, from_q: qNum, to_q: qNum, marksSum: mark, count: 1 })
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
}

const loadPacketData = async () => {
  if (!props.envelope?.id || !props.exam?.id) return
  loading.value = true
  awaitingConfirmation.value = false
  currentPage.value = 1
  versionsLoadProgress.value = ''

  try {
    const res = await examsService.getEnvelopeStudents(props.envelope.id, { order: props.sheetOrder || 'ascending' })
    students.value = res?.students || []
    effectiveOrder.value = res?.sheetOrder || props.sheetOrder || 'ascending'

    // Load unique versions referenced in this envelope (cached & batched in parallel)
    const uniqueVersionIds = [...new Set(students.value.map(s => s.versionId).filter(Boolean))]
    const missingIds = uniqueVersionIds.filter(vid => !versionQuestionsMap.value[vid])

    if (missingIds.length > 0) {
      let loadedCount = 0
      const batchSize = 6
      for (let i = 0; i < missingIds.length; i += batchSize) {
        const slice = missingIds.slice(i, i + batchSize)
        versionsLoadProgress.value = `جاري تجهيز النماذج (${loadedCount} / ${missingIds.length})...`
        await Promise.all(
          slice.map(async (vid) => {
            try {
              const vRes = await examsService.getExamVersionQuestions(props.exam.id, vid)
              const qs = vRes?.questions || []
              versionQuestionsMap.value[vid] = qs
              versionMarksMap.value[vid] = vRes?.total_marks ?? qs.reduce((s, q) => s + (Number(q.assignedMark) || 1), 0)
            } catch (err) {
              console.warn(`Failed loading version ${vid} questions:`, err)
              versionQuestionsMap.value[vid] = []
            }
          })
        )
        loadedCount += slice.length
      }
    }
  } catch (err) {
    console.error('Failed loading envelope packet:', err)
    students.value = []
  } finally {
    loading.value = false
    versionsLoadProgress.value = ''
  }
}

const switchPacketType = (type) => {
  activePacketType.value = type
  currentPage.value = 1
  awaitingConfirmation.value = false
}

const exportEnvelopeBatchPdf = async () => {
  const count = effectivePdfCount.value
  if (!count || exportingBatchPdf.value) return
  exportingBatchPdf.value = true
  pdfProgressText.value = `0/${count}`
  pdfExportSliceLimit.value = count

  try {
    await nextTick()
    const isOmr = activePacketType.value === 'omr_sheets'
    const waitMs = isOmr ? Math.min(1800, 450 + count * 40) : Math.min(2600, 750 + count * 80)
    await new Promise((resolve) => setTimeout(resolve, waitMs))

    if (!printContainerRef.value) return
    const envCode = props.envelope?.envelope_code || 'مظروف'

    if (isOmr) {
      const svgs = Array.from(printContainerRef.value.querySelectorAll('.omr-sheet-frame svg')).slice(0, count)
      const isA4 = omrLayout.value === 'full_a4'
      await exportBatchSvgSheetsPdf(svgs, {
        filenameBase: `أوراق_الإجابة_${subjectName.value}_${envCode}`,
        widthMm: isA4 ? 297 : 210,
        heightMm: isA4 ? 210 : 148.5,
        dpi: 300,
        onProgress: (done, total) => {
          pdfProgressText.value = `${done}/${total}`
        },
      })
    } else {
      const papers = Array.from(printContainerRef.value.querySelectorAll('.yemeni-official-question-paper')).slice(0, count)
      const isA3 = questionLayout.value === 'a3'
      await exportBatchQuestionPapersPdf(papers, {
        filenameBase: `أوراق_الأسئلة_${subjectName.value}_${envCode}`,
        isA3,
        dpi: 300,
        onProgress: (done, total) => {
          pdfProgressText.value = `${done}/${total}`
        },
      })
    }
  } catch (err) {
    console.error('Envelope batch PDF export failed:', err)
  } finally {
    pdfExportSliceLimit.value = null
    exportingBatchPdf.value = false
    pdfProgressText.value = ''
  }
}

const printEntireEnvelopePacket = async () => {
  if (!students.value.length || printingAll.value) return
  printingAll.value = true
  renderingAllForPrint.value = true

  try {
    await nextTick()
    // Give SVG barcodes, QR codes, and question layout measurement enough time to settle
    const waitMs = activePacketType.value === 'omr_sheets'
      ? Math.min(2500, 450 + students.value.length * 18)
      : Math.min(3500, 750 + students.value.length * 35)
    await new Promise(resolve => setTimeout(resolve, waitMs))

    if (printContainerRef.value) {
      const isOmr = activePacketType.value === 'omr_sheets'
      const isA3 = questionLayout.value === 'a3'

      let extraCss = ''
      if (isOmr) {
        const isOmrA4 = omrLayout.value === 'full_a4'
        const omrW = isOmrA4 ? '297mm' : '210mm'
        const omrH = isOmrA4 ? '210mm' : '148.5mm'
        const omrInnerW = isOmrA4 ? '296.4mm' : '209.6mm'
        const omrInnerH = isOmrA4 ? '209.4mm' : '148.1mm'
        extraCss = `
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
            size: ${omrW} ${omrH};
            margin: 0;
          }
          *, *::before, *::after {
            box-sizing: border-box !important;
            -webkit-print-color-adjust: exact !important;
            print-color-adjust: exact !important;
          }
          html, body, #print-root, .packet-print-inner {
            margin: 0 !important;
            padding: 0 !important;
            width: ${omrW} !important;
            height: auto !important;
            max-height: none !important;
            overflow: visible !important;
            background: #ffffff !important;
          }
          .d-print-none, .student-preview-strip { display: none !important; }
          .packet-sheet-page {
            page-break-after: always !important;
            break-after: page !important;
            page-break-inside: avoid !important;
            break-inside: avoid !important;
            margin: 0 !important;
            padding: 0 !important;
            width: ${omrW} !important;
            height: ${omrInnerH} !important;
            overflow: hidden !important;
            display: flex !important;
            align-items: center !important;
            justify-content: center !important;
          }
          .packet-sheet-page:last-child {
            page-break-after: auto !important;
            break-after: auto !important;
          }
          .omr-sheet-frame {
            box-shadow: none !important;
            border: none !important;
            border-radius: 0 !important;
            padding: 0 !important;
            margin: 0 !important;
            max-width: none !important;
            width: ${omrW} !important;
            height: ${omrInnerH} !important;
            overflow: hidden !important;
            display: flex !important;
            align-items: center !important;
            justify-content: center !important;
          }
          .omr-sheet-frame svg {
            width: ${omrInnerW} !important;
            height: ${omrInnerH} !important;
            max-width: 100% !important;
            max-height: 100% !important;
            display: block !important;
            margin: 0 !important;
          }
        `
      } else {
        const isLtr = (props.exam?.subjectName || '').toLowerCase().includes('english')
          || (props.exam?.subject_name || '').toLowerCase().includes('english')
        const officialPaperCss = buildOfficialQuestionPaperPrintCss({ isA3, isLtr })
        extraCss = `
          ${officialPaperCss}
          @page {
            size: ${isA3 ? 'A3 landscape' : 'A4 portrait'};
            margin: 1.5mm 2mm !important;
          }
          #print-root, .packet-print-inner {
            margin: 0 !important;
            padding: 0 !important;
            width: 100% !important;
            height: auto !important;
            max-height: none !important;
            overflow: visible !important;
            background: #ffffff !important;
          }
          .d-print-none, .student-preview-strip, .measure-sandbox-hidden { display: none !important; }
          .packet-sheet-page {
            page-break-after: always !important;
            break-after: page !important;
            margin: 0 !important;
            padding: 0 !important;
            width: 100% !important;
            overflow: visible !important;
          }
          .packet-sheet-page:last-child {
            page-break-after: auto !important;
            break-after: auto !important;
          }
          .question-paper-frame {
            box-shadow: none !important;
            border: none !important;
            border-radius: 0 !important;
            padding: 0 !important;
            margin: 0 !important;
            max-width: none !important;
            width: 100% !important;
            overflow: visible !important;
          }
          .a3-spread-mode {
            width: 100% !important;
            min-height: auto !important;
            padding: 0 !important;
            margin: 0 !important;
            box-shadow: none !important;
          }
          .a3-spread-mode .exam-sheet-frame.columns-two {
            display: grid !important;
            grid-template-columns: 1fr 1fr !important;
            gap: 2.5mm !important;
            width: 100% !important;
            height: 294mm !important;
            max-height: 294mm !important;
            align-items: stretch !important;
          }
        `
      }

      await printElementInIframe(printContainerRef.value, {
        title: `${isOmr ? 'حزمة_OMR' : 'حزمة_الأسئلة'}_${props.envelope.envelope_code}`,
        includeHostStyles: !isOmr,
        extraCss,
      })
      awaitingConfirmation.value = true
    }
  } finally {
    renderingAllForPrint.value = false
    printingAll.value = false
  }
}

const confirmCurrentTrackPrinted = async () => {
  if (!props.envelope?.id || confirmingTrack.value) return
  confirmingTrack.value = true
  try {
    const res = await examsService.markEnvelopePrinted(props.envelope.id, {
      document_type: activePacketType.value,
      batch_id: `${props.envelope.envelope_code}-${activePacketType.value.toUpperCase()}`,
    })
    awaitingConfirmation.value = false
    emit('track-confirmed', {
      envelope: res?.envelope || props.envelope,
      document_type: activePacketType.value,
      message: res?.message,
    })
  } catch (err) {
    console.error('Failed confirming envelope print track:', err)
  } finally {
    confirmingTrack.value = false
  }
}

watch(
  () => [props.modelValue, props.envelope?.id, props.packetType],
  ([open]) => {
    if (props.packetType) activePacketType.value = props.packetType
    if (props.defaultQuestionLayout) questionLayout.value = props.defaultQuestionLayout === 'a4' ? 'a4' : 'a3'
    if (props.defaultOmrLayout) omrLayout.value = props.defaultOmrLayout === 'full_a4' ? 'full_a4' : 'compact_a5'
    if (open && props.envelope?.id) {
      loadPacketData()
    }
  },
  { immediate: true }
)
</script>

<style scoped>
.packet-mode-switch {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  background: rgba(var(--v-theme-on-surface), 0.05);
  border: 1px solid rgba(var(--v-border-color), 0.14);
}

.packet-mode-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 5px 12px;
  border-radius: 9px;
  font-size: 0.78rem;
  font-weight: 800;
  color: rgba(var(--v-theme-on-surface), 0.72);
  background: transparent;
  border: none;
  cursor: pointer;
  transition: all 0.16s ease;
}

.packet-mode-btn.is-active {
  background: rgb(var(--v-theme-surface));
  color: rgb(var(--v-theme-primary));
  box-shadow: 0 1px 5px rgba(0, 0, 0, 0.08);
}

.packet-sheets-scroller {
  max-height: calc(92vh - 250px);
  overflow-y: auto;
  padding: 6px 4px;
}

.packet-print-inner {
  width: 100%;
}

.packet-sheet-page {
  margin-bottom: 20px;
}

.student-preview-strip {
  background: #f1f5f9;
  border: 1px solid #cbd5e1;
}

.omr-sheet-frame {
  max-width: 900px;
  border: 1px solid #cbd5e1;
  border-radius: 10px;
  padding: 8px;
  box-shadow: 0 6px 20px rgba(15, 23, 42, 0.06);
  overflow-x: auto;
}

.omr-sheet-frame.omr-frame-a4 {
  max-width: 1120px;
}

.question-paper-frame {
  border: 1px solid #cbd5e1;
  border-radius: 10px;
  padding: 8px;
  box-shadow: 0 6px 20px rgba(15, 23, 42, 0.06);
  overflow-x: auto;
}

.gap-2 { gap: 8px; }
.gap-3 { gap: 12px; }
</style>
