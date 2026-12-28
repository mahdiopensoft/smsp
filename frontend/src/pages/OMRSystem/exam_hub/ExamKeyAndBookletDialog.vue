<template>
  <custom-dialog
    :model-value="modelValue"
    @update:model-value="$emit('update:modelValue', $event)"
    :title="`معاينة الكراسة الرسمية وورقة التظليل المظلّلة — النموذج ${currentVersion?.versionCode || ''}`"
    width="98vw"
    height="96vh"
  >
    <div class="d-flex flex-column h-100">
      <!-- شريط التبديل بين النماذج -->
      <div class="toolbar-strip d-flex align-center justify-space-between flex-wrap gap-3 px-4 py-2 mb-3 rounded-lg border bg-surface">
        <div class="d-flex align-center gap-2 flex-wrap">
          <v-select
            :model-value="activeVersionTab"
            @update:model-value="$emit('update:activeVersionTab', $event)"
            :items="versionOptions"
            item-title="title"
            item-value="value"
            label="النموذج المعروض"
            variant="outlined"
            density="compact"
            hide-details
            style="min-width: 240px;"
          />
          <v-chip label size="small" color="primary" variant="tonal" class="font-weight-medium">
            {{ questionsList.length }} سؤال
          </v-chip>
          <v-chip label size="small" color="success" variant="tonal" class="font-weight-medium">
            {{ answeredCount }} / {{ questionsList.length }} إجابة مظلّلة
          </v-chip>
        </div>

        <div class="d-flex align-center gap-2">
          <v-chip label size="small" color="info" variant="tonal" class="font-weight-medium">
            مفتاح حقيقي معتمد (صواب/خطأ: {{ tfCount }} • متعدد: {{ mcqCount }})
          </v-chip>
        </div>
      </div>

      <!-- العرض المتجاور: الكراسة الرسمية | ورقة التظليل المظلّلة -->
      <v-row dense class="flex-grow-1 side-by-side-grid">
        <!-- الجانب الأول: ورقة الكراسة الوزارية الرسمية -->
        <v-col cols="12" :lg="bookletExpanded ? 12 : 7" class="d-flex flex-column h-100">
          <div class="panel-header px-3 py-2 rounded-t-lg border border-b-0 d-flex align-center justify-space-between flex-wrap gap-2">
            <div class="d-flex align-center gap-2">
              <span class="header-dot bg-primary" />
              <v-icon size="16" color="primary">mdi-file-document-outline</v-icon>
              <span class="font-weight-bold text-body-2 text-on-surface">
                1) ورقة كراسة الأسئلة الرسمية — النموذج {{ currentVersion?.versionCode || '' }}
              </span>
              <span class="text-caption text-medium-emphasis">({{ activeExam?.subject_name || '' }})</span>
            </div>

            <!-- أزرار تكبير/تصغير وملء عرض الكراسة -->
            <div class="d-flex align-center gap-1 zoom-controls">
              <v-btn icon size="x-small" variant="text" title="تصغير الكراسة" @click="adjustZoom(-0.1)">
                <v-icon size="16">mdi-magnify-minus-outline</v-icon>
              </v-btn>
              <span class="text-caption font-mono px-1 zoom-label">{{ Math.round(bookletZoom * 100) }}%</span>
              <v-btn icon size="x-small" variant="text" title="تكبير الكراسة" @click="adjustZoom(0.1)">
                <v-icon size="16">mdi-magnify-plus-outline</v-icon>
              </v-btn>
              <v-btn icon size="x-small" variant="text" title="إعادة الحجم الافتراضي" @click="bookletZoom = 0.92">
                <v-icon size="15">mdi-restore</v-icon>
              </v-btn>
              <v-divider vertical class="mx-1" style="height: 18px;" />
              <v-btn
                size="x-small"
                :variant="bookletExpanded ? 'flat' : 'tonal'"
                color="primary"
                class="px-2"
                :prepend-icon="bookletExpanded ? 'mdi-arrow-collapse' : 'mdi-arrow-expand'"
                @click="bookletExpanded = !bookletExpanded"
              >
                {{ bookletExpanded ? 'عرض متجاور' : 'تكبير الكراسة' }}
              </v-btn>
            </div>
          </div>

          <div class="panel-scroll flex-grow-1 border rounded-b-lg pa-3 sheet-bg text-center">
            <div v-if="!questionsList.length" class="text-center py-8 text-medium-emphasis">
              لا توجد أسئلة متوفرة لهذا النموذج.
            </div>
            <div v-else class="d-inline-block text-start" :style="{ zoom: bookletZoom }">
              <YemeniOfficialQuestionPaper
                :key="`official-paper-${currentVersion?.versionCode || activeVersionTab}`"
                :exam-title="activeExam?.title || ''"
                :exam-subject="activeExam?.subject_name || ''"
                :stage-title="activeExam?.stage_name ? `اختبار ${activeExam.stage_name}` : (activeExam?.title || '')"
                :exam-year="activeExam?.year_name || ''"
                :governorate="activeExam?.governorate || ''"
                :directorate="activeExam?.directorate || ''"
                :center-name="activeExam?.school_center || ''"
                :exam-time="activeExam?.time_allowed || activeExam?.exam_time || ''"
                :day-name="activeExam?.day_name || ''"
                :exam-date="activeExam?.exam_date || ''"
                :is-blank-mode="true"
                :model-code="currentVersion?.versionCode || 'A'"
                :questions="questionsList"
                :constants-images="activeExam?.auxiliary_assets || []"
                default-layout="a4"
                header-photo-style="official_print"
                :hide-toolbar="true"
                :show-diagnostics="false"
              />
            </div>
          </div>
        </v-col>

        <!-- الجانب المقابل: ورقة التظليل المظلّلة بمفتاح الحل الحقيقي -->
        <v-col v-show="!bookletExpanded" cols="12" lg="5" class="d-flex flex-column h-100">
          <div class="panel-header px-3 py-2 rounded-t-lg border border-b-0 d-flex align-center justify-space-between">
            <div class="d-flex align-center gap-2">
              <span class="header-dot bg-success" />
              <v-icon size="16" color="success">mdi-card-text-outline</v-icon>
              <span class="font-weight-bold text-body-2 text-on-surface">
                2) ورقة التظليل (مظلّلة بالمفتاح) — النموذج {{ currentVersion?.versionCode || '' }}
              </span>
            </div>
            <v-chip label size="x-small" color="success" variant="tonal" class="font-weight-medium">OMR Key</v-chip>
          </div>

          <div class="panel-scroll flex-grow-1 border rounded-b-lg pa-3 sheet-bg text-center">
            <div class="sheet-frame d-inline-block bg-white pa-2 rounded elevation-1">
              <YemeniMinistrySheet
                :key="`key-sheet-${currentVersion?.versionCode || activeVersionTab}`"
                layout-mode="compact_a5"
                student-name="نموذج مفتاح الإجابة المعتمد"
                seat-number="ANSWER-KEY"
                :serial-number="currentVersion?.versionCode || 'A'"
                :model-code="currentVersion?.versionCode || 'A'"
                :exam-subject="activeExam?.subject_name || '—'"
                :exam-stage-title="activeExam?.title || 'مفتاح الإجابة المعتمد'"
                :exam-year="activeExam?.year_name || '2026'"
                :center-name="activeExam?.school_center || 'المركز الامتحاني'"
                :governorate="activeExam?.governorate || ''"
                :directorate="activeExam?.directorate || ''"
                :barcode-value="`KEY_${activeExam?.id || 0}_${currentVersion?.versionCode || 'A'}`"
                :qr-value="`${activeExam?.uniqueCode || 'EXAM'}|${currentVersion?.versionCode || 'A'}|KEY`"
                :total-questions="Math.max(questionsList.length, 1)"
                :sections="sheetSections"
                :student-answers="normalizedAnswerKey"
                :answer-key="normalizedAnswerKey"
                :interactive="false"
              />
            </div>
          </div>
        </v-col>
      </v-row>
    </div>

    <template #actions>
      <div class="d-flex justify-end w-100">
        <custom-btn type="cancel" variant="outlined" label="إغلاق المعاينة" :click="() => $emit('update:modelValue', false)" />
      </div>
    </template>
  </custom-dialog>
</template>

<script setup>
import { ref, computed } from 'vue'
import YemeniOfficialQuestionPaper from '@/components/omr_templates/YemeniOfficialQuestionPaper.vue'
import YemeniMinistrySheet from '@/components/omr_templates/YemeniMinistrySheet.vue'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  activeExam: { type: Object, default: () => ({}) },
  examDetails: { type: Object, default: () => ({}) },
  activeVersionTab: { type: Number, default: 0 },
})

defineEmits(['update:modelValue', 'update:activeVersionTab'])

const bookletZoom = ref(0.92)
const bookletExpanded = ref(false)
const adjustZoom = (delta) => {
  bookletZoom.value = Math.min(1.6, Math.max(0.55, Math.round((bookletZoom.value + delta) * 100) / 100))
}

const TRUE_TOKENS = ['صح', 'ص', 't', 'true', '1', 'a', 'أ', '✓']
const FALSE_TOKENS = ['خطأ', 'خ', 'f', 'false', '2', 'b', 'ب', '✗']
const ARABIC_LETTERS = ['أ', 'ب', 'ج', 'د', 'هـ']

const isTfQuestion = (q) => {
  const t = String(q?.questionType || q?.question_type || q?.type || '').toLowerCase()
  return t.includes('true') || t.includes('false') || t.includes('صح') || t.includes('خطأ')
}

const versions = computed(() => props.examDetails?.versions || [])
const currentVersion = computed(() => versions.value[props.activeVersionTab] || versions.value[0] || null)
const versionOptions = computed(() =>
  versions.value.map((v, idx) => ({
    title: `النموذج ${v.versionCode} (${v.questionsCount || v.questions?.length || 0} سؤال)`,
    value: idx,
  }))
)

const questionsList = computed(() => currentVersion.value?.questions || [])
const tfCount = computed(() => questionsList.value.filter(isTfQuestion).length)
const mcqCount = computed(() => Math.max(0, questionsList.value.length - tfCount.value))

const normalizeTfAnswer = (rawVal, qObj) => {
  // 1. الأولوية للخيار الصحيح الفعلي داخل السؤال نفسه
  if (qObj?.options?.length) {
    const correctOpt = qObj.options.find((o) => Boolean(o?.isTrue))
    if (correctOpt) {
      const txt = String(correctOpt.text || correctOpt.label || '').trim().toLowerCase()
      if (txt.includes('خطأ') || txt.includes('false')) return 'خطأ'
      if (txt.includes('صح') || txt.includes('صواب') || txt.includes('true')) return 'صح'
    }
  }
  // 2. تحويل أي رمز مفتاح (A/B, أ/ب, 1/2, T/F) إلى صيغة ورقة التظليل الرسمية (صح/خطأ)
  const tok = String(rawVal ?? '').trim().toLowerCase()
  if (FALSE_TOKENS.includes(tok)) return 'خطأ'
  if (TRUE_TOKENS.includes(tok)) return 'صح'
  return String(rawVal ?? '').trim()
}

const normalizedAnswerKey = computed(() => {
  const raw = currentVersion.value?.answerKey || currentVersion.value?.answer_key || {}
  const qByNum = {}
  questionsList.value.forEach((q, idx) => {
    qByNum[Number(q.orderIndex || idx + 1)] = q
  })
  const out = {}
  Object.entries(raw).forEach(([k, v]) => {
    const num = Number(k)
    if (Number.isNaN(num) || v === null || v === undefined || String(v).trim() === '') return
    const qObj = qByNum[num]
    out[num] = qObj && isTfQuestion(qObj) ? normalizeTfAnswer(v, qObj) : String(v).trim()
  })
  // احتياط فقط للأسئلة التي لم يُدرج لها رقم في answerKey
  questionsList.value.forEach((q, idx) => {
    const num = Number(q.orderIndex || idx + 1)
    if (out[num]) return
    if (isTfQuestion(q)) {
      const tf = normalizeTfAnswer('', q)
      if (tf) out[num] = tf
    } else {
      const correctIdx = (q.options || []).findIndex((o) => Boolean(o?.isTrue))
      if (correctIdx >= 0) out[num] = ARABIC_LETTERS[correctIdx] || String.fromCharCode(65 + correctIdx)
    }
  })
  return out
})

const answeredCount = computed(() => Object.keys(normalizedAnswerKey.value).length)

const sheetSections = computed(() => {
  const qList = questionsList.value
  const total = qList.length || currentVersion.value?.questionsCount || props.activeExam?.total_questions || 20
  let tf = tfCount.value
  let mcq = mcqCount.value
  if (tf === 0 && mcq === 0) {
    tf = total <= 20 ? Math.min(10, Math.floor(total / 2)) : 20
    mcq = total - tf
  }
  const avgMark = (items) => {
    if (!items.length) return 1
    const sum = items.reduce((acc, q) => acc + (parseFloat(q.assignedMark || q.mark) || 1), 0)
    return Math.round((sum / items.length) * 10) / 10
  }
  if (tf > 0 && mcq > 0) {
    const tfItems = qList.filter(isTfQuestion)
    const mcqItems = qList.filter((q) => !isTfQuestion(q))
    return [
      { id: 'sec1', title: 'القسم الأول: أسئلة الصواب والخطأ', type: 'true_false', from_q: 1, to_q: tf, choices: ['صح', 'خطأ'], mark: avgMark(tfItems) },
      { id: 'sec2', title: 'القسم الثاني: أسئلة الاختيار من متعدد', type: 'mcq', from_q: tf + 1, to_q: total, choices: ['1', '2', '3', '4'], mark: avgMark(mcqItems) },
    ]
  }
  if (tf > 0) {
    return [{ id: 'sec1', title: 'أسئلة الصواب والخطأ', type: 'true_false', from_q: 1, to_q: total, choices: ['صح', 'خطأ'], mark: avgMark(qList) }]
  }
  return [{ id: 'sec1', title: 'أسئلة الاختيار من متعدد', type: 'mcq', from_q: 1, to_q: total, choices: ['1', '2', '3', '4'], mark: avgMark(qList) }]
})
</script>

<style scoped>
.toolbar-strip { box-shadow: 0 1px 4px rgba(0, 0, 0, 0.04); }
.side-by-side-grid { min-height: 0; overflow: hidden; }
.panel-header {
  background: rgb(var(--v-theme-surface));
  border-color: rgba(var(--v-border-color), 0.16) !important;
  box-shadow: 0 1px 2px rgba(0, 0, 0, 0.04);
}
.header-dot { width: 8px; height: 8px; border-radius: 50%; display: inline-block; flex-shrink: 0; }
.zoom-controls {
  background: rgba(var(--v-theme-on-surface), 0.035);
  border: 1px solid rgba(var(--v-border-color), 0.14);
  border-radius: 8px;
  padding: 2px 6px;
}
.zoom-label { min-width: 40px; text-align: center; }
.panel-scroll { overflow: auto; max-height: 80vh; }
.sheet-bg { background: #e8edf2; }
.sheet-frame :deep(svg) { max-width: 100%; height: auto; }
.gap-1 { gap: 4px; }
.gap-2 { gap: 8px; }
.gap-3 { gap: 12px; }
.font-mono { font-family: monospace, monospace; }
</style>
