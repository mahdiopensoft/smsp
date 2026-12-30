<template>
  <div class="qb-print-key-v4" :class="dialogMode ? '' : 'pa-4 pa-md-8'">
    <!-- Non-printable Standalone Action Header -->
    <div
      v-if="!dialogMode"
      class="d-print-none mb-5 d-flex align-center justify-space-between flex-wrap gap-3 pa-4 rounded-2xl main-card"
    >
      <div class="d-flex align-center">
        <back-to class="me-2" @click="router.back()" />
        <v-avatar size="40" color="primary" variant="tonal" class="me-3 rounded-xl">
          <v-icon size="22">mdi-key-chain</v-icon>
        </v-avatar>
        <div>
          <h1 class="text-h6 font-weight-black mb-0">مفتاح الإجابة الرسمي المعتمد</h1>
          <span class="text-caption text-medium-emphasis">
            وثيقة الكنترول والتصحيح الرسمية — مهيأة للطباعة في صفحة A4 واحدة أو بالصيغة التفصيلية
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
        <custom-btn
          v-if="!previewOnly && !hidePrint"
          type="add"
          label="طباعة مفتاح الإجابة"
          icon="mdi-printer"
          color="primary"
          class="font-weight-bold px-6"
          :disabled="loading || !exam"
          :click="print"
        />
      </div>
    </div>

    <!-- Unified Controls Bar (Teleports into merged dialog card when toolbarTarget is provided) -->
    <Teleport :to="toolbarTarget || 'body'" :disabled="!isMergedToolbar">
      <div
        class="d-print-none d-flex align-center justify-space-between flex-wrap gap-3"
        :class="isMergedToolbar ? 'w-100' : 'mb-4 pa-3 px-4 rounded-xl main-card'"
      >
        <div class="segmented-mode-bar pa-1 rounded-xl">
          <button type="button" class="segmented-mode-btn font-weight-bold" :class="{ 'is-active': viewMode === 'compact' }" @click="viewMode = 'compact'">
            <v-icon start size="16">mdi-grid</v-icon>
            الوثيقة المختصرة (صفحة واحدة)
          </button>
          <button type="button" class="segmented-mode-btn font-weight-bold" :class="{ 'is-active': viewMode === 'detailed' }" @click="viewMode = 'detailed'">
            <v-icon start size="16">mdi-format-list-numbered</v-icon>
            الجدول التفصيلي (مع النص)
          </button>
        </div>

        <div class="d-flex align-center gap-2 flex-wrap">
          <div v-if="!loading && enrichedQuestions.length" class="d-flex align-center gap-2 text-caption">
            <v-chip size="x-small" color="primary" variant="tonal" class="font-weight-medium font-mono">{{ modelCode }}</v-chip>
            <v-chip size="x-small" color="secondary" variant="tonal" class="font-weight-medium">{{ enrichedQuestions.length }} سؤال</v-chip>
            <v-chip size="x-small" color="success" variant="tonal" class="font-weight-medium">{{ totalMarksDisplay }} درجة</v-chip>
          </div>
          <custom-btn v-if="dialogMode && !previewOnly && !hidePrint" type="add" label="طباعة مفتاح الإجابة" icon="mdi-printer" color="primary" class="font-weight-bold px-5" :disabled="loading || !exam" :click="print" />
        </div>
      </div>
    </Teleport>

    <!-- Loading State -->
    <div v-if="loading" class="text-center py-12 main-card rounded-2xl">
      <v-progress-circular indeterminate color="primary" size="48" class="mb-3" />
      <p class="text-subtitle-1 font-weight-bold">جاري تجهيز مفتاح الإجابة الرسمي...</p>
    </div>

    <!-- Printable Official Ministerial Key Sheet -->
    <div v-else-if="exam" ref="paperSheetRef" class="official-key-sheet mx-auto" dir="rtl">
      <!-- Double Official Outer Frame -->
      <div class="key-sheet-frame">
        <!-- 1. Official 3-Column Ministry Header (Authentic Yemeni Calligraphy & Eagle) -->
        <div class="key-header-grid">
          <!-- Right: Authentic Republic Calligraphy + Ministry Lines -->
          <div class="key-header-right">
            <img
              src="/yemen_calligraphy.svg"
              alt="الجمهورية اليمنية"
              class="yemen-calligraphy-img"
            />
            <div class="gov-line-2">{{ ministryName }}</div>
            <div class="gov-line-3">{{ sectorName }}</div>
          </div>

          <!-- Center: Official Republic Eagle + Formal Confidentiality Stamp + Title -->
          <div class="key-header-center">
            <img
              v-if="emblemSrc"
              :src="emblemSrc"
              alt="شعار الجمهورية"
              class="official-emblem"
            />
            <div class="doc-official-stamp">سري — مفتاح الإجابة الرسمي المعتمد</div>
            <h1 class="exam-main-title">{{ exam.title }}</h1>
          </div>

          <!-- Left: Structured Control Model & QR Verification Card -->
          <div class="key-header-left">
            <div class="model-qr-card">
              <div class="model-qr-header">بطاقة النموذج والتحقق</div>
              <div class="model-qr-body">
                <div class="model-box-meta">
                  <span class="model-box-label">رمز النموذج</span>
                  <span class="model-box-code">{{ modelCode }}</span>
                  <span class="model-box-sub">{{ modelLabel }}</span>
                </div>
                <div class="model-qr-divider"></div>
                <img v-if="qrDataUrl" :src="qrDataUrl" alt="QR" class="key-qr-img" />
              </div>
            </div>
          </div>
        </div>

        <!-- 2. Formal Metadata Strip -->
        <table class="meta-strip-table">
          <tbody>
            <tr>
              <td class="meta-lbl">المادة</td>
              <td class="meta-val">{{ subjectName }}</td>
              <td class="meta-lbl">{{ levelLabel }}</td>
              <td class="meta-val">{{ levelName }}</td>
              <td class="meta-lbl">العام الدراسي</td>
              <td class="meta-val">{{ examYear || '—' }}</td>
            </tr>
            <tr>
              <td class="meta-lbl">النموذج</td>
              <td class="meta-val font-mono">{{ modelLabel }}</td>
              <td class="meta-lbl">عدد الأسئلة</td>
              <td class="meta-val font-mono">{{ enrichedQuestions.length }} سؤال</td>
              <td class="meta-lbl">الدرجة الكلية</td>
              <td class="meta-val font-mono">{{ totalMarksDisplay }} درجة</td>
            </tr>
          </tbody>
        </table>

        <!-- 3A. COMPACT 1-PAGE MINISTERIAL MATRIX VIEW -->
        <div v-if="viewMode === 'compact'" class="compact-sections-wrap">
          <div
            v-for="sec in groupedSections"
            :key="sec.id"
            class="key-section-block"
          >
            <div class="section-banner">
              <span class="section-banner-title">
                {{ sec.title }}
                <span class="section-range">(من س{{ sec.fromQ }} إلى س{{ sec.toQ }})</span>
              </span>
              <span class="section-banner-meta">
                {{ sec.items.length }} سؤال • {{ formatMark(sec.totalMarks) }} درجة
              </span>
            </div>

            <div class="compact-matrix-grid" :class="sec.type === 'true_false' ? 'grid-5-col' : 'grid-5-col'">
              <div
                v-for="item in sec.items"
                :key="item.num"
                class="matrix-cell"
              >
                <span class="cell-qnum">{{ item.num }}</span>
                <span
                  class="cell-answer"
                  :class="item.isTf ? (item.isTrueAns ? 'ans-true' : 'ans-false') : 'ans-mcq'"
                >
                  {{ item.compactLabel }}
                </span>
                <span class="cell-mark">{{ formatMark(item.mark) }}د</span>
              </div>
            </div>
          </div>

          <!-- Compact Distribution & Grade Totals Bar -->
          <div class="summary-totals-bar">
            <div v-for="sec in groupedSections" :key="`sum-${sec.id}`" class="summary-item">
              <span>{{ sec.shortTitle }}:</span>
              <strong>{{ sec.items.length }} سؤال ({{ formatMark(sec.totalMarks) }} درجة)</strong>
            </div>
            <div class="summary-item summary-grand">
              <span>الإجمالي الكلي:</span>
              <strong>{{ enrichedQuestions.length }} سؤال — {{ totalMarksDisplay }} درجة</strong>
            </div>
          </div>
        </div>

        <!-- 3B. DETAILED TABLE VIEW (WITH OPTION TEXT) -->
        <div v-else class="detailed-table-wrap">
          <table class="official-detail-table">
            <thead>
              <tr>
                <th style="width: 58px;">رقم</th>
                <th style="width: 110px;">نوع السؤال</th>
                <th style="width: 115px;">الإجابة المعتمدة</th>
                <th>نص الإجابة الصحيحة</th>
                <th style="width: 68px;">الدرجة</th>
                <th v-if="showBloomColumn" style="width: 95px;">المستوى</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="item in normalizedItems" :key="item.num">
                <td class="text-center font-mono font-weight-black">{{ item.num }}</td>
                <td class="text-center text-caption">{{ item.isTf ? 'صواب وخطأ' : 'اختيار من متعدد' }}</td>
                <td class="text-center">
                  <span
                    class="detail-ans-pill"
                    :class="item.isTf ? (item.isTrueAns ? 'ans-true' : 'ans-false') : 'ans-mcq'"
                  >
                    {{ item.compactLabel }}
                  </span>
                </td>
                <td class="detail-ans-text">{{ item.answerText || '—' }}</td>
                <td class="text-center font-mono font-weight-bold">{{ formatMark(item.mark) }}</td>
                <td v-if="showBloomColumn" class="text-center text-caption">{{ item.bloomText }}</td>
              </tr>
            </tbody>
            <tfoot>
              <tr>
                <td :colspan="showBloomColumn ? 4 : 3" class="text-end font-weight-black">الإجمالي الكلي للنموذج</td>
                <td class="text-center font-mono font-weight-black">{{ totalMarksDisplay }}</td>
                <td v-if="showBloomColumn"></td>
              </tr>
            </tfoot>
          </table>
        </div>

        <!-- 4. Official Certification & Signatures Block -->
        <div class="signatures-block">
          <div class="sig-col">
            <div class="sig-title">واضع / مراجع النموذج</div>
            <div class="sig-name">الاسم: ............................</div>
            <div class="sig-line">التوقيع: ..........................</div>
          </div>
          <div class="sig-col">
            <div class="sig-title">رئيس لجنة التصحيح والكنترول</div>
            <div class="sig-name">الاسم: ............................</div>
            <div class="sig-line">التوقيع: ..........................</div>
          </div>
          <div class="sig-col">
            <div class="sig-title">اعتماد مدير عام الاختبارات</div>
            <div class="sig-name">الختم الرسمي والاعتماد</div>
            <div class="sig-line">التوقيع: ..........................</div>
          </div>
        </div>

        <!-- 5. Verification Footer -->
        <div class="sheet-footer-meta">
          <span>رمز الاختبار: <strong class="font-mono">{{ exam.uniqueCode || `#${exam.id}` }}</strong></span>
          <span>النموذج: <strong class="font-mono">{{ modelCode }}</strong></span>
          <span>تاريخ الطباعة: <strong class="font-mono">{{ todayFormatted }}</strong></span>
        </div>
      </div>
    </div>

    <div v-else class="text-center py-12 main-card rounded-2xl">
      <v-icon size="48" color="error" class="mb-3">mdi-alert-circle-outline</v-icon>
      <p class="text-h6 font-weight-bold text-error">عذراً، لا توجد بيانات لعرض مفتاح الإجابة.</p>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import QRCode from 'qrcode'
import { useDataStore } from '@/stores/dataStore'
import { examsService } from '@/services/examsService'
import { resolveEmblemSrc } from '@/assets/omrEmblems'
import { printElementInIframe } from './utils/dialogPrintHelper'
import { getBloomLabel } from '@/utils/bloomConstants'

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
const versionsList = ref(hasPreloadedDialogData ? (props.examData.versions || props.examData.versions_list || [props.versionData]) : [])
const selectedVersionId = ref(hasPreloadedDialogData ? props.versionData.id : null)
const activeVersion = ref(hasPreloadedDialogData ? props.versionData : null)
const enrichedQuestions = ref(hasPreloadedDialogData ? (props.versionData.questions || []).map(q => ({
  ...q,
  assignedMark: q.assignedMark ?? q.defaultMark ?? 1,
  answers: q.options || q.answers || [],
  options: q.options || q.answers || [],
})) : [])
const initialCode = hasPreloadedDialogData ? String(props.versionData?.versionCode || props.versionData?.display_label || '01').trim() : ''
const modelLabel = ref(hasPreloadedDialogData ? (props.versionData?.display_label || `نموذج ${initialCode}`) : '')
const modelCode = ref(initialCode)
const subjectName = ref(hasPreloadedDialogData ? (props.examData.subjectName || props.examData.subject_name || 'المادة الدراسية') : '')
const levelName = ref(hasPreloadedDialogData ? (
  props.examData.institution_type === 'institute'
    ? (props.examData.specialization_name || props.examData.curriculum_name || 'التخصص المهني')
    : (props.examData.classTrackName || props.examData.class_track_name || props.examData.level_name || 'الصف العام')
) : '')
const viewMode = ref('compact') // 'compact' | 'detailed'
const qrDataUrl = ref('')
const paperSheetRef = ref(null)

const todayFormatted = computed(() => {
  const now = new Date()
  const pad = (n) => String(n).padStart(2, '0')
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`
})

const ministryName = computed(() => {
  if (exam.value?.institution_type === 'institute') return 'وزارة التعليم الفني والتدريب المهني'
  if (exam.value?.institution_type === 'university') return 'وزارة التعليم العالي والبحث العلمي'
  return 'وزارة التربية والتعليم والبحث العلمي'
})

const sectorName = computed(() => {
  if (exam.value?.institution_type === 'institute') return 'الإدارة العامة للاختبارات والمعاهد'
  if (exam.value?.institution_type === 'university') return 'عمادة شؤون الطلاب والاختبارات'
  return 'اللجنة العليا للاختبارات — كنترول التصحيح'
})

const emblemSrc = computed(() => {
  const inst = exam.value?.institution_type || 'school'
  if (inst === 'school') return '/yemen_eagle_official.png'
  const type = inst === 'university' ? 'university_seal' : 'institute_seal'
  return resolveEmblemSrc(type)
})

const levelLabel = computed(() => {
  if (exam.value?.institution_type === 'institute') return 'التخصص'
  if (exam.value?.institution_type === 'university') return 'القسم'
  return 'الصف / المسار'
})

const examYear = computed(() => {
  const e = exam.value || {}
  const y = e.yearName || e.year_name || (typeof e.year === 'object' ? e.year?.name_ar : '') || ''
  return y && y !== '-' ? String(y) : ''
})

const versionOptions = computed(() =>
  (versionsList.value || []).map(v => ({
    text: v.display_label || `نموذج ${v.versionCode || v.id}`,
    value: v.id,
  }))
)

const isTrueFalseQuestion = (q) => {
  const typeStr = String(q?.questionType || q?.question_type || q?.type || '').toLowerCase()
  if (typeStr.includes('true') || typeStr.includes('false') || typeStr.includes('صح') || typeStr.includes('خطأ') || typeStr === 'tf') {
    return true
  }
  const opts = Array.isArray(q?.options || q?.answers) ? (q.options || q.answers) : []
  if (opts.length === 2) {
    const texts = opts.map(o => String(o.text || o.content || '').trim().toLowerCase())
    if (texts.some(t => ['صح', 'صواب', 'true', 't'].includes(t))) return true
  }
  return false
}

const getBloomText = (level) => getBloomLabel(level, '—')

const formatMark = (m) => {
  const num = Number(m || 0)
  return Number.isInteger(num) ? String(num) : num.toFixed(1)
}

const normalizedItems = computed(() => {
  const letters = ['أ', 'ب', 'ج', 'د', 'هـ', 'و']
  const sorted = [...(enrichedQuestions.value || [])].sort(
    (a, b) => Number(a.orderIndex || 0) - Number(b.orderIndex || 0)
  )

  return sorted.map((q, idx) => {
    const num = idx + 1
    const isTf = isTrueFalseQuestion(q)
    const opts = Array.isArray(q.options) && q.options.length ? q.options : (q.answers || [])
    const mark = parseFloat(q.assignedMark ?? q.defaultMark ?? q.mark ?? 1) || 1
    const bloomText = getBloomText(q.bloomLevel)

    if (isTf) {
      let isTrueAns = true
      if (opts.length > 0) {
        const foundIdx = opts.findIndex(o => o.isTrue || o.is_correct)
        if (foundIdx !== -1) {
          const txt = String(opts[foundIdx]?.text || opts[foundIdx]?.content || '').trim().toLowerCase()
          if (txt.includes('خطأ') || txt.includes('false') || txt === 'f') isTrueAns = false
          else if (txt.includes('صح') || txt.includes('صواب') || txt.includes('true') || txt === 't') isTrueAns = true
          else isTrueAns = foundIdx === 0
        }
      } else if (q.isTrue !== undefined && q.isTrue !== null) {
        isTrueAns = Boolean(q.isTrue)
      }
      return {
        num,
        isTf: true,
        isTrueAns,
        compactLabel: isTrueAns ? 'صح ✓' : 'خطأ ✕',
        answerText: isTrueAns ? 'العبارة صحيحة (صح)' : 'العبارة خاطئة (خطأ)',
        mark,
        bloomText,
      }
    }

    // MCQ
    const foundIdx = opts.findIndex(o => o.isTrue || o.is_correct)
    const choiceNum = foundIdx !== -1 ? foundIdx + 1 : 1
    const letter = letters[choiceNum - 1] || String(choiceNum)
    const ansText = foundIdx !== -1 ? String(opts[foundIdx]?.text || opts[foundIdx]?.content || '').trim() : ''

    return {
      num,
      isTf: false,
      isTrueAns: false,
      compactLabel: `${choiceNum} (${letter})`,
      answerText: ansText || `الخيار رقم ${choiceNum} (${letter})`,
      mark,
      bloomText,
    }
  })
})

const groupedSections = computed(() => {
  const items = normalizedItems.value
  if (!items.length) return []

  const groups = []
  items.forEach(item => {
    const type = item.isTf ? 'true_false' : 'mcq'
    const last = groups[groups.length - 1]
    if (last && last.type === type) {
      last.toQ = item.num
      last.totalMarks += item.mark
      last.items.push(item)
    } else {
      groups.push({
        id: `sec-${groups.length + 1}`,
        type,
        fromQ: item.num,
        toQ: item.num,
        totalMarks: item.mark,
        items: [item],
      })
    }
  })

  return groups.map((g, idx) => ({
    ...g,
    title:
      groups.length > 1
        ? `${idx === 0 ? 'القسم الأول' : idx === 1 ? 'القسم الثاني' : `القسم ${idx + 1}`}: ${g.type === 'true_false' ? 'أسئلة الصواب والخطأ' : 'أسئلة الاختيار من متعدد'}`
        : (g.type === 'true_false' ? 'أسئلة الصواب والخطأ' : 'أسئلة الاختيار من متعدد'),
    shortTitle: g.type === 'true_false' ? 'الصواب والخطأ' : 'الاختيار من متعدد',
  }))
})

const totalMarksDisplay = computed(() => {
  const sum = normalizedItems.value.reduce((acc, item) => acc + item.mark, 0)
  return formatMark(sum)
})

const showBloomColumn = computed(() => {
  if (exam.value?.creation_mode === 'imported_models') return false
  const uniqueBlooms = new Set(normalizedItems.value.map(i => i.bloomText).filter(b => b && b !== '—'))
  return uniqueBlooms.size > 1
})

const regenerateQr = async () => {
  if (!exam.value) return
  try {
    const payload = `KEY|${exam.value.uniqueCode || exam.value.id}|${modelCode.value}|Q:${enrichedQuestions.value.length}|M:${totalMarksDisplay.value}`
    qrDataUrl.value = await QRCode.toDataURL(payload, { width: 96, margin: 1, errorCorrectionLevel: 'M' })
  } catch {
    qrDataUrl.value = ''
  }
}

const applyExamAndVersion = async (details, targetVersion, questionsList) => {
  exam.value = details
  activeVersion.value = targetVersion
  selectedVersionId.value = targetVersion?.id || null
  subjectName.value = details.subjectName || details.subject_name || 'المادة الدراسية'
  levelName.value = details.institution_type === 'institute'
    ? (details.specialization_name || details.curriculum_name || 'التخصص المهني')
    : (details.classTrackName || details.class_track_name || details.level_name || 'الصف العام')
  modelCode.value = String(targetVersion?.versionCode || targetVersion?.display_label || '01').trim()
  modelLabel.value = targetVersion?.display_label || `نموذج ${modelCode.value}`
  enrichedQuestions.value = (questionsList || []).map(q => ({
    ...q,
    assignedMark: q.assignedMark ?? q.defaultMark ?? 1,
    answers: q.options || q.answers || [],
    options: q.options || q.answers || [],
  }))
  await regenerateQr()
}

const loadVersionAndApply = async (resolvedExamId, details, targetVersion) => {
  if (!targetVersion) {
    await applyExamAndVersion(details, null, [])
    return
  }
  if (targetVersion.questions_loaded && Array.isArray(targetVersion.questions) && targetVersion.questions.length > 0) {
    await applyExamAndVersion(details, targetVersion, targetVersion.questions)
    return
  }
  const vRes = await examsService.getExamVersionQuestions(resolvedExamId, targetVersion.id)
  const qs = vRes?.questions || []
  targetVersion.questions = qs
  targetVersion.questions_count = vRes?.questions_count ?? qs.length
  targetVersion.total_marks = vRes?.total_marks ?? targetVersion.total_marks
  targetVersion.questions_loaded = true
  await applyExamAndVersion(details, targetVersion, qs)
}

const loadKeyData = async () => {
  loading.value = true
  enrichedQuestions.value = []
  try {
    const resolvedExamId = Number(props.examId || props.examData?.id || route.query.examId)
    const resolvedVersionId = props.versionId
      ? Number(props.versionId)
      : (props.versionData?.id ? Number(props.versionData.id) : (route.query.versionId ? Number(route.query.versionId) : null))
    if (!resolvedExamId) return

    // Fast path for Dialog Mode
    if (props.examData && props.examData.id) {
      const incomingVersions = props.examData.versions || props.examData.versions_list || []
      versionsList.value = incomingVersions
      const targetVersion =
        props.versionData ||
        incomingVersions.find(v => Number(v.id) === resolvedVersionId) ||
        incomingVersions[0]
      if (targetVersion) {
        await loadVersionAndApply(resolvedExamId, props.examData, targetVersion)
        return
      }
    }

    // Primary path
    try {
      const details = await examsService.getExamModelsDetails(resolvedExamId, { include_questions: false })
      if (details && details.id) {
        versionsList.value = details.versions || []
        const targetVersion = resolvedVersionId
          ? (versionsList.value.find(v => Number(v.id) === resolvedVersionId) || versionsList.value[0])
          : versionsList.value[0]
        if (targetVersion) {
          await loadVersionAndApply(resolvedExamId, details, targetVersion)
          return
        }
      }
    } catch (e) {
      console.warn('ExamPrintKeyView details fallback:', e)
    }

    // Legacy fallback
    let loadedExam = store.getById('exams', resolvedExamId)
    if (!loadedExam) {
      const res = await examsService.getExamById(resolvedExamId)
      loadedExam = res?.data || res
    }
    if (!loadedExam) return

    const vRes = await examsService.getExamVersions({ exam: resolvedExamId })
    const versions = Array.isArray(vRes) ? vRes : (vRes?.results || vRes?.data || [])
    versionsList.value = versions
    const targetVersion = resolvedVersionId
      ? (versions.find(v => Number(v.id) === resolvedVersionId) || versions[0])
      : versions[0]
    await loadVersionAndApply(resolvedExamId, loadedExam, targetVersion)
  } catch (err) {
    console.error('Error loading official answer key view:', err)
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
    await loadVersionAndApply(exam.value.id, exam.value, target)
  } finally {
    loading.value = false
  }
}

const print = async () => {
  if (paperSheetRef.value) {
    await printElementInIframe(paperSheetRef.value, {
      title: `مفتاح_الإجابة_${exam.value?.title || ''}_${modelCode.value || ''}`,
      extraCss: `
        @page { size: A4 portrait; margin: 8mm; }
        .official-key-sheet {
          max-width: none !important;
          width: 100% !important;
          box-shadow: none !important;
          margin: 0 !important;
          padding: 0 !important;
          border-radius: 0 !important;
        }
        .key-sheet-frame {
          border: 2px solid #0f172a !important;
        }
      `,
    })
    return
  }
  window.print()
}

onMounted(() => {
  if (hasPreloadedDialogData) {
    regenerateQr()
    return
  }
  loadKeyData()
})

watch(
  () => [props.examId, props.versionId, props.versionData?.id],
  () => {
    if (props.dialogMode) {
      loadKeyData()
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

.official-key-sheet {
  width: 100%;
  max-width: 840px;
  background: #ffffff;
  color: #0f172a;
  padding: 14px;
  border-radius: 14px;
  box-shadow: 0 10px 30px rgba(15, 23, 42, 0.08);
}

.key-sheet-frame {
  border: 2px solid #0f172a;
  outline: 1px solid #cbd5e1;
  outline-offset: -5px;
  padding: 16px 18px 14px;
  background: #ffffff;
}

/* Official 3-Column Header */
.key-header-grid {
  display: grid;
  grid-template-columns: 1fr 1.3fr 1fr;
  align-items: center;
  gap: 14px;
  padding: 6px 4px 14px;
  border-bottom: 2.5px double #0f172a;
  margin-bottom: 12px;
}

.key-header-right {
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  line-height: 1.5;
  padding-inline-end: 8px;
}

.yemen-calligraphy-img {
  height: 30px;
  width: auto;
  max-width: 175px;
  object-fit: contain;
  display: block;
  margin-bottom: 4px;
  filter: contrast(1.15);
}

.gov-line-2 {
  font-family: 'MinistryArabic', 'Traditional Arabic', 'Cairo', sans-serif;
  font-size: 0.84rem;
  font-weight: 800;
  color: #0f172a;
}

.gov-line-3 {
  font-family: 'MinistryArabic', 'Traditional Arabic', 'Cairo', sans-serif;
  font-size: 0.74rem;
  font-weight: 700;
  color: #475569;
  margin-top: 1px;
}

.key-header-center {
  text-align: center;
  display: flex;
  flex-direction: column;
  align-items: center;
  border-inline: 1px solid #e2e8f0;
  padding-inline: 12px;
}

.official-emblem {
  height: 58px;
  width: auto;
  max-width: 78px;
  object-fit: contain;
  margin-bottom: 6px;
  display: block;
}

.doc-official-stamp {
  display: inline-block;
  font-size: 0.74rem;
  font-weight: 900;
  color: #991b1b;
  background: #fff5f5;
  border: 1.5px solid #991b1b;
  outline: 1px solid #fca5a5;
  outline-offset: -3px;
  padding: 3px 14px;
  border-radius: 4px;
  margin-bottom: 6px;
  letter-spacing: 0.1px;
}

.exam-main-title {
  font-size: 1.18rem;
  font-weight: 900;
  color: #0f172a;
  margin: 0;
  line-height: 1.3;
}

.key-header-left {
  display: flex;
  justify-content: flex-end;
  padding-inline-start: 6px;
}

.model-qr-card {
  border: 1.5px solid #0f172a;
  border-radius: 6px;
  overflow: hidden;
  background: #ffffff;
  min-width: 162px;
}

.model-qr-header {
  background: #e2e8f0;
  color: #1e293b;
  border-bottom: 1px solid #94a3b8;
  font-size: 0.66rem;
  font-weight: 800;
  text-align: center;
  padding: 3px 8px;
  letter-spacing: 0.2px;
}

.model-qr-body {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 6px 8px;
  background: #f8fafc;
}

.model-qr-divider {
  width: 1px;
  align-self: stretch;
  background: #cbd5e1;
}

.key-qr-img {
  width: 58px;
  height: 58px;
  display: block;
  background: #ffffff;
  padding: 2px;
  border: 1px solid #e2e8f0;
  border-radius: 4px;
}

.model-box-meta {
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  flex: 1;
}

.model-box-label {
  font-size: 0.66rem;
  font-weight: 700;
  color: #475569;
}

.model-box-code {
  font-size: 1.05rem;
  font-weight: 900;
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  color: #0f172a;
  line-height: 1.25;
}

.model-box-sub {
  font-size: 0.66rem;
  font-weight: 700;
  color: #1d4ed8;
}

/* Metadata Table */
.meta-strip-table {
  width: 100%;
  border-collapse: collapse;
  margin-bottom: 14px;
  font-size: 0.8rem;
}

.meta-strip-table td {
  border: 1px solid #cbd5e1;
  padding: 5px 8px;
}

.meta-lbl {
  background: #f1f5f9;
  font-weight: 800;
  color: #334155;
  width: 11%;
  white-space: nowrap;
}

.meta-val {
  font-weight: 700;
  color: #0f172a;
  width: 22%;
}

/* Section Banner */
.key-section-block {
  margin-bottom: 12px;
}

.section-banner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  background: #e2e8f0;
  color: #1e293b;
  border: 1.5px solid #64748b;
  padding: 5px 10px;
  border-radius: 6px 6px 0 0;
  font-size: 0.8rem;
  font-weight: 900;
}

.section-range {
  font-weight: 700;
  color: #475569;
  margin-right: 6px;
  font-size: 0.74rem;
}

.section-banner-meta {
  font-size: 0.74rem;
  font-weight: 800;
  color: #334155;
}

/* Compact 5-Column Ministerial Key Matrix */
.compact-matrix-grid {
  display: grid;
  border: 1.5px solid #64748b;
  border-top: none;
  border-radius: 0 0 6px 6px;
  overflow: hidden;
}

.grid-5-col {
  grid-template-columns: repeat(5, minmax(0, 1fr));
}

.matrix-cell {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 5px 7px;
  border-bottom: 1px solid #cbd5e1;
  border-left: 1px solid #cbd5e1;
  font-size: 0.78rem;
  background: #ffffff;
}

.matrix-cell:nth-child(even) {
  background: #f8fafc;
}

.cell-qnum {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 24px;
  height: 22px;
  border-radius: 5px;
  background: #e2e8f0;
  color: #0f172a;
  font-weight: 900;
  font-size: 0.74rem;
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
}

.cell-answer,
.detail-ans-pill {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  padding: 1px 7px;
  border-radius: 5px;
  font-weight: 900;
  font-size: 0.78rem;
  white-space: nowrap;
}

.ans-true {
  background: #ecfdf5;
  color: #047857;
  border: 1px solid #a7f3d0;
}

.ans-false {
  background: #fef2f2;
  color: #b91c1c;
  border: 1px solid #fecaca;
}

.ans-mcq {
  background: #eff6ff;
  color: #1d4ed8;
  border: 1px solid #bfdbfe;
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
}

.cell-mark {
  font-size: 0.68rem;
  font-weight: 700;
  color: #64748b;
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
}

/* Summary Bar */
.summary-totals-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px;
  padding: 8px 12px;
  border: 1.5px solid #0f172a;
  border-radius: 6px;
  background: #f8fafc;
  font-size: 0.78rem;
  margin-top: 8px;
}

.summary-item {
  display: flex;
  align-items: center;
  gap: 5px;
  color: #334155;
}

.summary-grand {
  color: #0f172a;
  background: #e2e8f0;
  padding: 3px 10px;
  border-radius: 5px;
}

/* Detailed Table */
.official-detail-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.8rem;
  margin-bottom: 12px;
}

.official-detail-table th {
  background: #e2e8f0;
  color: #1e293b;
  font-weight: 900;
  padding: 7px 8px;
  border: 1px solid #94a3b8;
  text-align: center;
}

.official-detail-table td {
  padding: 6px 8px;
  border: 1px solid #cbd5e1;
  color: #0f172a;
}

.official-detail-table tbody tr:nth-child(even) {
  background: #f8fafc;
}

.official-detail-table tfoot td {
  background: #f1f5f9;
  border-top: 2px solid #0f172a;
  padding: 7px 10px;
}

.detail-ans-text {
  font-weight: 600;
  line-height: 1.45;
}

/* Signatures */
.signatures-block {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 12px;
  margin-top: 16px;
  padding-top: 12px;
  border-top: 1.5px dashed #94a3b8;
}

.sig-col {
  text-align: center;
  border: 1px solid #e2e8f0;
  border-radius: 6px;
  padding: 8px;
  background: #fafafa;
}

.sig-title {
  font-size: 0.78rem;
  font-weight: 900;
  color: #0f172a;
  margin-bottom: 8px;
}

.sig-name,
.sig-line {
  font-size: 0.72rem;
  color: #475569;
  margin-top: 6px;
}

/* Footer */
.sheet-footer-meta {
  display: flex;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 10px;
  padding-top: 6px;
  border-top: 1px solid #cbd5e1;
  font-size: 0.7rem;
  color: #64748b;
}

.gap-2 { gap: 8px; }
.gap-3 { gap: 12px; }

@media (max-width: 720px) {
  .grid-5-col {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .key-header-grid {
    grid-template-columns: 1fr;
    text-align: center;
  }
  .key-header-right,
  .key-header-left {
    text-align: center;
    justify-content: center;
  }
}

@media print {
  .d-print-none {
    display: none !important;
  }
  .qb-print-key-v4 {
    padding: 0 !important;
  }
  .official-key-sheet {
    box-shadow: none !important;
    padding: 0 !important;
    max-width: none !important;
  }
}
</style>
