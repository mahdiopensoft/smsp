<template>
  <CustomDialog
    :model-value="modelValue"
    @update:model-value="$emit('update:modelValue', $event)"
    width="95vw"
    height="92vh"
    :title="dialogTitle"
    :subTitle="exam ? `${exam.title}${exam.uniqueCode ? ' • ' + exam.uniqueCode : ''}` : ''"
    :showClose="true"
  >
    <div v-if="exam" class="d-flex flex-column">
      <!-- Unified Top Switcher Bar (Questions / Answer Key / OMR Sheet + Model Selector) -->
      <div class="d-print-none d-flex align-center justify-space-between flex-wrap gap-3 pa-3 px-4 mb-3 rounded-xl border bg-white">
        <div class="d-flex align-center gap-1 pa-1 rounded-xl border bg-slate-50">
          <custom-btn
            type="show"
            label="ورقة الأسئلة الرسمية"
            icon="mdi-file-document-outline"
            :color="modalType === 'questions' ? 'primary' : undefined"
            :variant="modalType === 'questions' ? 'flat' : 'text'"
            class="font-weight-bold"
            :click="() => { modalType = 'questions' }"
          />
          <custom-btn
            type="show"
            label="مفتاح الإجابة الرسمي"
            icon="mdi-key-variant"
            :color="modalType === 'key' ? 'primary' : undefined"
            :variant="modalType === 'key' ? 'flat' : 'text'"
            class="font-weight-bold"
            :click="() => { modalType = 'key' }"
          />
          <custom-btn
            type="show"
            label="ورقة التظليل (OMR)"
            icon="mdi-checkbox-marked-circle-outline"
            :color="modalType === 'sheets' ? 'primary' : undefined"
            :variant="modalType === 'sheets' ? 'flat' : 'text'"
            class="font-weight-bold"
            :click="() => { modalType = 'sheets' }"
          />
        </div>

        <div v-if="versionOptions.length > 1" style="min-width: 190px; max-width: 240px;">
          <auto-list
            v-model="versionIndex"
            name="LocalTextOption"
            :objects="versionOptions"
            cols="12"
            class="pa-0"
            label="النموذج"
            icon="format-list-bulleted-type"
            :add="false"
            :clearable="false"
          />
        </div>
      </div>

      <div v-if="loadingDetails" class="text-center py-12">
        <v-progress-circular indeterminate color="primary" size="40" class="mb-3" />
        <div class="text-body-2 font-weight-medium text-medium-emphasis">جاري تحميل بيانات النموذج...</div>
      </div>

      <template v-else>
        <!-- Question Paper -->
        <ExamPrintQuestionsView
          v-if="modalType === 'questions'"
          :key="`dlg-q-${exam.id}-${activeVersion?.id || versionIndex}`"
          :dialog-mode="true"
          :preview-only="previewOnly"
          :exam-id="exam.id"
          :version-id="activeVersion?.id"
          :exam-data="resolvedDetails || exam"
          :version-data="activeVersion"
        />

        <!-- Official Answer Key -->
        <ExamPrintKeyView
          v-else-if="modalType === 'key'"
          :key="`dlg-key-${exam.id}-${activeVersion?.id || versionIndex}`"
          :dialog-mode="true"
          :preview-only="previewOnly"
          :exam-id="exam.id"
          :version-id="activeVersion?.id"
          :exam-data="resolvedDetails || exam"
          :version-data="activeVersion"
        />

        <!-- Official OMR Sheet -->
        <ExamPrintSheetsView
          v-else-if="modalType === 'sheets'"
          :key="`dlg-omr-${exam.id}-${activeVersion?.id || versionIndex}`"
          :dialog-mode="true"
          :preview-only="previewOnly"
          :exam-id="exam.id"
          :version-id="activeVersion?.id"
          :exam-data="resolvedDetails || exam"
          :version-data="activeVersion"
          :initial-sheet-mode="sheetMode"
        />
      </template>
    </div>

    <template #actions>
      <custom-btn
        label="إغلاق"
        variant="outlined"
        color="secondary"
        class="font-weight-bold px-5"
        :click="() => $emit('update:modelValue', false)"
      />
    </template>
  </CustomDialog>
</template>

<script setup>
import { ref, computed, watch } from 'vue'
import { examsService } from '@/services/examsService'
import ExamPrintQuestionsView from '../ExamPrintQuestionsView.vue'
import ExamPrintKeyView from '../ExamPrintKeyView.vue'
import ExamPrintSheetsView from '../ExamPrintSheetsView.vue'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  exam: { type: Object, default: null },
  examDetails: { type: Object, default: null },
  initialType: { type: String, default: 'questions' }, // 'questions' | 'key' | 'sheets'
  initialVersionIndex: { type: Number, default: 0 },
  initialSheetMode: { type: String, default: 'blank' },
  previewOnly: { type: Boolean, default: false },
})

defineEmits(['update:modelValue'])

const modalType = ref('questions')
const versionIndex = ref(0)
const sheetMode = ref('blank')
const loadingDetails = ref(false)
const localDetails = ref(null)

const resolvedDetails = computed(() => {
  if (props.examDetails && props.exam?.id && Number(props.examDetails.id) === Number(props.exam.id)) {
    return props.examDetails
  }
  return localDetails.value
})

const versions = computed(() => resolvedDetails.value?.versions || props.exam?.versions || props.exam?.versionsList || [])

const activeVersion = computed(() => {
  const list = versions.value
  if (!list.length) return null
  return list[versionIndex.value] || list[0]
})

const versionOptions = computed(() =>
  versions.value.map((v, idx) => ({
    text: v.display_label || `نموذج ${v.versionCode}`,
    value: idx,
  }))
)

const dialogTitle = computed(() => {
  if (props.previewOnly) {
    if (modalType.value === 'questions') return 'معاينة ورقة الأسئلة'
    if (modalType.value === 'key') return 'معاينة مفتاح الإجابة'
    return 'معاينة ورقة التظليل (OMR)'
  }
  if (modalType.value === 'questions') return 'معاينة وطباعة ورقة الأسئلة الرسمية'
  if (modalType.value === 'key') return 'معاينة وطباعة مفتاح الإجابة الرسمي'
  return 'معاينة وطباعة ورقة التظليل (OMR)'
})

async function ensureTargetVersionLoaded(examId, idx) {
  const list = versions.value
  const target = list[idx] || list[0]
  if (!examId || !target || target.questions_loaded) return
  if (Array.isArray(target.questions) && target.questions.length > 0) {
    target.questions_loaded = true
    return
  }
  try {
    const res = await examsService.getExamVersionQuestions(examId, target.id)
    if (res?.success) {
      target.questions = res.questions || []
      target.questions_count = res.questions_count ?? target.questions.length
      target.total_marks = res.total_marks ?? target.total_marks
      target.questions_loaded = true
    }
  } catch (err) {
    console.error('Failed loading exam version questions for dialog:', err)
  }
}

async function initDialogState() {
  if (!props.modelValue || !props.exam?.id) return
  modalType.value = props.initialType || 'questions'
  versionIndex.value = props.initialVersionIndex || 0
  sheetMode.value = props.initialSheetMode || (modalType.value === 'key' ? 'key' : 'blank')

  if (!resolvedDetails.value) {
    loadingDetails.value = true
    try {
      localDetails.value = await examsService.getExamModelsDetails(props.exam.id, { include_questions: false })
    } catch (err) {
      console.error('Failed loading exam details for dialog:', err)
    } finally {
      loadingDetails.value = false
    }
  }

  await ensureTargetVersionLoaded(props.exam.id, versionIndex.value)
}

watch(
  () => props.modelValue,
  (open) => {
    if (open) {
      initDialogState()
    } else {
      localDetails.value = null
    }
  },
  { immediate: true }
)

watch(versionIndex, (idx) => {
  if (props.modelValue && props.exam?.id) {
    ensureTargetVersionLoaded(props.exam.id, idx)
  }
})
</script>
