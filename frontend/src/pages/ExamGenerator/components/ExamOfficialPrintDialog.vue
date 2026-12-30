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
      <!-- Single Unified Skeleton While Initial Details & First Model Load (Zero Piecewise Pop-in) -->
      <div v-if="loadingDetails" class="d-flex flex-column gap-3">
        <v-skeleton-loader type="heading, divider, list-item-two-line" class="rounded-xl border bg-surface" />
        <v-skeleton-loader type="image, table-heading, table-row-divider@5" class="rounded-xl border bg-surface" />
      </div>

      <!-- Unified Merged Single-Card Header (Kept in DOM via v-show so subbar #id exists before child mounts) -->
      <div v-show="!loadingDetails" class="d-print-none unified-preview-card mb-3 rounded-xl border bg-surface overflow-hidden">
        <v-progress-linear v-if="loadingVersion" indeterminate color="primary" height="2" />
        <div class="unified-preview-top d-flex align-center justify-space-between flex-wrap gap-3 px-4 py-2">
          <div class="d-flex align-center gap-1 pa-1 rounded-xl unified-tab-strip">
            <custom-btn
              type="show"
              label="ورقة الأسئلة الرسمية"
              icon="mdi-file-document-outline"
              :color="modalType === 'questions' ? 'primary' : 'secondary'"
              :variant="modalType === 'questions' ? 'flat' : 'text'"
              class="font-weight-bold"
              :click="() => { modalType = 'questions' }"
            />
            <custom-btn
              type="show"
              label="مفتاح الإجابة الرسمي"
              icon="mdi-key-variant"
              :color="modalType === 'key' ? 'primary' : 'secondary'"
              :variant="modalType === 'key' ? 'flat' : 'text'"
              class="font-weight-bold"
              :click="() => { modalType = 'key' }"
            />
            <custom-btn
              type="show"
              label="ورقة التظليل (OMR)"
              icon="mdi-checkbox-marked-circle-outline"
              :color="modalType === 'sheets' ? 'primary' : 'secondary'"
              :variant="modalType === 'sheets' ? 'flat' : 'text'"
              class="font-weight-bold"
              :click="() => { modalType = 'sheets' }"
            />
          </div>

          <div v-if="versionOptions.length > 1" style="min-width: 195px; max-width: 245px;">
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
              :disabled="loadingVersion"
              hide-details="auto"
            />
          </div>
        </div>

        <!-- Integrated Sub-bar Slot (Child print views teleport their layout toggles, chips & actions here on frame 0) -->
        <div :id="subbarId" class="unified-preview-subbar" />
      </div>

      <template v-if="!loadingDetails">
        <!-- Question Paper -->
        <ExamPrintQuestionsView
          v-if="modalType === 'questions'"
          :key="`dlg-q-${exam.id}-${activeVersion?.id || displayedVersionIndex}`"
          :dialog-mode="true"
          :toolbar-target="`#${subbarId}`"
          :preview-only="previewOnly"
          :exam-id="exam.id"
          :version-id="activeVersion?.id"
          :exam-data="resolvedDetails || exam"
          :version-data="activeVersion"
        />

        <!-- Official Answer Key -->
        <ExamPrintKeyView
          v-else-if="modalType === 'key'"
          :key="`dlg-key-${exam.id}-${activeVersion?.id || displayedVersionIndex}`"
          :dialog-mode="true"
          :toolbar-target="`#${subbarId}`"
          :preview-only="previewOnly"
          :exam-id="exam.id"
          :version-id="activeVersion?.id"
          :exam-data="resolvedDetails || exam"
          :version-data="activeVersion"
        />

        <!-- Official OMR Sheet -->
        <ExamPrintSheetsView
          v-else-if="modalType === 'sheets'"
          :key="`dlg-omr-${exam.id}-${activeVersion?.id || displayedVersionIndex}`"
          :dialog-mode="true"
          :toolbar-target="`#${subbarId}`"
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
const displayedVersionIndex = ref(0)
const sheetMode = ref('blank')
const loadingDetails = ref(true)
const loadingVersion = ref(false)
const localDetails = ref(null)
const subbarId = computed(() => `official-print-subbar-${props.exam?.id || 'dlg'}`)
let loadSeq = 0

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
  return list[displayedVersionIndex.value] || list[0]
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
  const seq = ++loadSeq
  modalType.value = props.initialType || 'questions'
  versionIndex.value = props.initialVersionIndex || 0
  displayedVersionIndex.value = versionIndex.value
  sheetMode.value = props.initialSheetMode || (modalType.value === 'key' ? 'key' : 'blank')

  // Keep ONE single unified loading phase until BOTH exam metadata AND target model questions are ready
  loadingDetails.value = true
  try {
    if (!resolvedDetails.value) {
      localDetails.value = await examsService.getExamModelsDetails(props.exam.id, { include_questions: false })
    }
    if (seq !== loadSeq) return
    await ensureTargetVersionLoaded(props.exam.id, versionIndex.value)
    if (seq !== loadSeq) return
    displayedVersionIndex.value = versionIndex.value
  } catch (err) {
    console.error('Failed loading exam details for dialog:', err)
  } finally {
    if (seq === loadSeq) loadingDetails.value = false
  }
}

watch(
  () => props.modelValue,
  (open) => {
    if (open) {
      initDialogState()
    } else {
      loadSeq += 1
      localDetails.value = null
      loadingDetails.value = true
      loadingVersion.value = false
    }
  },
  { immediate: true }
)

watch(versionIndex, async (idx) => {
  if (!props.modelValue || !props.exam?.id || loadingDetails.value) return
  const seq = ++loadSeq
  loadingVersion.value = true
  try {
    await ensureTargetVersionLoaded(props.exam.id, idx)
    if (seq === loadSeq) displayedVersionIndex.value = idx
  } finally {
    if (seq === loadSeq) loadingVersion.value = false
  }
})
</script>

<style scoped>
.unified-preview-card {
  position: sticky;
  top: 0;
  z-index: 16;
  border-color: rgba(var(--v-border-color), 0.16) !important;
  box-shadow: 0 4px 14px rgba(0, 0, 0, 0.04);
}
.unified-tab-strip {
  background: rgba(var(--v-theme-on-surface), 0.05);
  border: 1px solid rgba(var(--v-border-color), 0.14);
}
.unified-preview-subbar {
  border-top: 1px solid rgba(var(--v-border-color), 0.12);
  background: rgba(var(--v-theme-on-surface), 0.025);
  padding: 8px 16px;
}
.unified-preview-subbar:empty {
  display: none;
}
.gap-1 { gap: 4px; }
.gap-3 { gap: 12px; }
</style>
