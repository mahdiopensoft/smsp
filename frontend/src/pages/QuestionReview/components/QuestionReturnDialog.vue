<template>
  <CustomDialog
    :model-value="modelValue"
    @update:model-value="$emit('update:modelValue', $event)"
    width="680"
    height="auto"
    :showClose="true"
  >
    <template #title>
      <div class="qrt-header">
        <div class="qrt-emblem" :class="isRevoke ? 'is-danger' : 'is-warn'">
          <v-icon size="20">
            {{ isRevoke ? 'mdi-shield-remove-outline' : 'mdi-undo-variant' }}
          </v-icon>
        </div>

        <div class="qrt-header-copy">
          <div class="qrt-title-row">
            <span class="qrt-title">{{ dialogTitle }}</span>
            <span v-if="question" class="qrt-id font-mono">#{{ question.id }}</span>
          </div>
          <div class="qrt-subtitle">{{ dialogSubtitle }}</div>
        </div>
      </div>
    </template>

    <template v-if="question">
      <div class="qrt-body">
        <!-- Formal Question Context & Transfer Strip -->
        <QuestionContextSummary
          class="mb-4"
          :question="question"
          :subject-name="subjectName"
          route-verb="إلى"
          :from-label="routeFromLabel"
          :to-label="routeToLabel"
          :to-tone="isRevoke ? 'danger' : 'warn'"
        />

        <!-- Formal Notice for Final Approval Revocation -->
        <div v-if="isRevoke" class="qrt-revoke-notice mb-4">
          <v-icon size="16" class="flex-shrink-0">mdi-information-outline</v-icon>
          <span>يُسحب السؤال مؤقتاً من بنك الأسئلة المعتمد لإعادة المراجعة، ويتعذّر السحب إذا كان مدرجاً داخل اختبار معتمد.</span>
        </div>

        <!-- Symmetric 2-Column Formal Guidance Notes -->
        <div class="qrt-section mb-4">
          <div class="qrt-section-head">
            <span class="qrt-section-label">ملاحظات مرجعية سريعة</span>
            <span class="qrt-section-hint">انقر لإدراج الملاحظة أو إزالتها</span>
          </div>

          <div class="qrt-templates-grid">
            <button
              v-for="item in quickReasons"
              :key="item"
              type="button"
              class="qrt-template-tile"
              :class="[{ 'is-active': isQuickSelected(item) }, isRevoke ? 'is-danger' : 'is-warn']"
              @click="toggleQuickReason(item)"
            >
              <span class="qrt-tile-box" aria-hidden="true">
                <v-icon v-if="isQuickSelected(item)" size="12" color="white">mdi-check</v-icon>
              </span>
              <span class="qrt-tile-text">{{ item }}</span>
            </button>
          </div>
        </div>

        <!-- Integrated Formal Reason Composer -->
        <QuestionNotesField
          v-model="reasonText"
          input-id="question-return-reason"
          :label="isRevoke ? 'سبب إلغاء الاعتماد والملاحظات' : 'سبب الإرجاع والتعديلات المطلوبة'"
          :placeholder="isRevoke
            ? 'اكتب سبب إلغاء الاعتماد النهائي والتعديلات المطلوبة بوضوح...'
            : 'اكتب سبب الإرجاع والتعديلات المطلوبة ليظهر للمستلم وفي سجل التدقيق...'"
          audit-note="يُوثّق السبب رسمياً في سجل الاعتماد والتدقيق ويصل للمستلم"
          :rows="4"
          :required="true"
          focus-tone="primary"
          :show-error="showValidationHint"
          error-message="يرجى تدوين سبب الإرجاع أو اختيار إحدى الملاحظات أعلاه للمتابعة."
          @blur="touched = true"
        />
      </div>
    </template>

    <template #actions>
      <div class="qrt-footer">
        <custom-btn
          label="إلغاء"
          variant="outlined"
          color="secondary"
          class="font-weight-bold px-5"
          :disabled="loading"
          :click="closeDialog"
        />

        <custom-btn
          :label="confirmLabel"
          :icon="isRevoke ? 'shield-remove-outline' : 'undo-variant'"
          color="error"
          variant="tonal"
          class="font-weight-bold px-6 qrt-confirm-btn"
          :loading="loading"
          :disabled="!trimmedReason"
          :click="submitReturn"
        />
      </div>
    </template>
  </CustomDialog>
</template>

<script setup>
import { ref, computed, watch } from 'vue'
import QuestionContextSummary from './QuestionContextSummary.vue'
import QuestionNotesField from './QuestionNotesField.vue'

const RETURN_REASONS = [
  'صياغة السؤال غير واضحة',
  'الإجابة أو البدائل غير دقيقة',
  'ملاحظات لغوية أو إملائية',
  'عدم التوافق مع الدرس أو المستوى',
  'تحسين أو إرفاق صورة توضيحية',
  'مراجعة الدقة العلمية للمحتوى',
]

const REVOKE_REASONS = [
  'اكتشاف خطأ علمي يستدعي التعديل',
  'تصحيح مفتاح الإجابة أو البدائل',
  'تعديل الصياغة اللغوية للسؤال',
  'مواءمة السؤال مع تحديثات المنهج',
]

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  question: { type: Object, default: null },
  mode: { type: String, default: 'return_previous' }, // 'return_previous' | 'revoke_final'
  subjectName: { type: String, default: '' },
  authorName: { type: String, default: '' },
  loading: { type: Boolean, default: false },
})

const emit = defineEmits(['update:modelValue', 'confirm'])

const reasonText = ref('')
const touched = ref(false)

watch(
  () => [props.modelValue, props.question?.id, props.mode],
  ([isOpen]) => {
    if (isOpen) {
      reasonText.value = ''
      touched.value = false
    }
  }
)

const isRevoke = computed(() => props.mode === 'revoke_final')
const summary = computed(() => props.question?.approval_summary || null)
const returnsToAuthor = computed(() =>
  !isRevoke.value && (!summary.value || summary.value.returns_to_author || !summary.value.prev_stage_name)
)

const resolvedAuthor = computed(() =>
  props.authorName ||
  props.question?.author_name ||
  props.question?.created_by_username ||
  'المُعدّ'
)

const dialogTitle = computed(() => {
  if (isRevoke.value) return 'إلغاء الاعتماد النهائي للسؤال'
  if (!returnsToAuthor.value) return 'إلغاء الاعتماد وإرجاع للسابق'
  return 'إرجاع السؤال إلى المُعدّ للتعديل'
})

const dialogSubtitle = computed(() => {
  if (isRevoke.value) {
    return 'إعادة السؤال إلى مسار التحكيم وسحبه من بنك الأسئلة المعتمد'
  }
  if (!returnsToAuthor.value) {
    const rev = summary.value.prev_reviewer_name ? ` (${summary.value.prev_reviewer_name})` : ''
    return `إعادة التوجيه إلى: ${summary.value.prev_stage_name}${rev}`
  }
  return `إعادة السؤال إلى (${resolvedAuthor.value}) للتعديل وإعادة الإرسال`
})

const routeFromLabel = computed(() => {
  if (isRevoke.value) return 'معتمد في البنك'
  return summary.value?.current_stage_name || 'المرحلة الحالية'
})

const routeToLabel = computed(() => {
  if (isRevoke.value) return 'مسار التحكيم والمراجعة'
  if (!returnsToAuthor.value) {
    const rev = summary.value.prev_reviewer_name ? ` • ${summary.value.prev_reviewer_name}` : ''
    return `${summary.value.prev_stage_name}${rev}`
  }
  return `المُعدّ • ${resolvedAuthor.value}`
})

const confirmLabel = computed(() => {
  if (isRevoke.value) return 'تأكيد إلغاء الاعتماد النهائي'
  if (!returnsToAuthor.value) return 'تأكيد الإلغاء والإرجاع للسابق'
  return 'تأكيد الإرجاع للمُعدّ'
})

const quickReasons = computed(() => (isRevoke.value ? REVOKE_REASONS : RETURN_REASONS))
const trimmedReason = computed(() => String(reasonText.value || '').trim())
const showValidationHint = computed(() => touched.value && !trimmedReason.value)

const isQuickSelected = (phrase) => {
  const lines = String(reasonText.value || '')
    .split('\n')
    .map((line) => line.trim())
    .filter(Boolean)
  return lines.includes(phrase)
}

const toggleQuickReason = (phrase) => {
  const lines = String(reasonText.value || '')
    .split('\n')
    .map((line) => line.trim())
    .filter(Boolean)
  const idx = lines.indexOf(phrase)
  if (idx >= 0) {
    lines.splice(idx, 1)
  } else {
    lines.push(phrase)
  }
  reasonText.value = lines.join('\n')
  touched.value = true
}

const closeDialog = () => {
  emit('update:modelValue', false)
}

const submitReturn = () => {
  touched.value = true
  if (!trimmedReason.value) return
  emit('confirm', trimmedReason.value)
}
</script>

<style scoped>
.qrt-header {
  display: flex;
  align-items: center;
  gap: 12px;
  width: 100%;
  max-width: 100%;
  min-width: 0;
  padding-inline-end: 24px;
}

.qrt-emblem {
  width: 40px;
  height: 40px;
  border-radius: 10px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.qrt-emblem.is-warn {
  background: rgba(217, 119, 6, 0.09);
  border: 1px solid rgba(217, 119, 6, 0.24);
  color: #b45309;
}

.qrt-emblem.is-danger {
  background: rgba(220, 38, 38, 0.09);
  border: 1px solid rgba(220, 38, 38, 0.24);
  color: #dc2626;
}

.qrt-header-copy {
  min-width: 0;
  flex: 1;
  white-space: normal;
}

.qrt-title-row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}

.qrt-title {
  font-size: 1.04rem !important;
  font-weight: 800;
  color: rgb(var(--v-theme-on-surface));
  letter-spacing: -0.01em;
  white-space: normal;
}

.qrt-id {
  padding: 1px 7px;
  border-radius: 6px;
  background: rgba(var(--v-theme-on-surface), 0.06);
  color: rgba(var(--v-theme-on-surface), 0.65);
  font-size: 0.72rem !important;
  font-weight: 700;
}

.qrt-subtitle {
  margin-top: 3px;
  font-size: 0.76rem !important;
  line-height: 1.45;
  color: rgba(var(--v-theme-on-surface), 0.58);
  white-space: normal;
}

.qrt-body {
  padding: 16px 24px 12px;
  color: rgb(var(--v-theme-on-surface));
}

.qrt-section-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 8px;
}

.qrt-section-label {
  font-size: 0.82rem !important;
  font-weight: 800;
  color: rgb(var(--v-theme-on-surface));
}

.qrt-section-hint {
  font-size: 0.72rem !important;
  color: rgba(var(--v-theme-on-surface), 0.52);
}

.qrt-templates-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px;
}

@media (max-width: 600px) {
  .qrt-templates-grid {
    grid-template-columns: 1fr;
  }
}

.qrt-template-tile {
  display: flex;
  align-items: center;
  gap: 9px;
  width: 100%;
  padding: 9px 12px;
  border-radius: 8px;
  border: 1px solid rgba(var(--v-border-color), 0.14);
  background: rgb(var(--v-theme-surface));
  color: rgba(var(--v-theme-on-surface), 0.82);
  text-align: start;
  cursor: pointer;
  transition: border-color 0.16s ease, background-color 0.16s ease;
}

.qrt-template-tile:hover {
  border-color: rgba(var(--v-border-color), 0.3);
  background: rgba(var(--v-theme-on-surface), 0.02);
}

.qrt-template-tile.is-active.is-warn {
  border-color: rgba(217, 119, 6, 0.38);
  background: rgba(217, 119, 6, 0.05);
  color: rgb(var(--v-theme-on-surface));
}

.qrt-template-tile.is-active.is-danger {
  border-color: rgba(220, 38, 38, 0.36);
  background: rgba(220, 38, 38, 0.045);
  color: rgb(var(--v-theme-on-surface));
}

.qrt-tile-box {
  width: 17px;
  height: 17px;
  border-radius: 4px;
  border: 1.5px solid rgba(var(--v-border-color), 0.28);
  background: rgb(var(--v-theme-surface));
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  transition: background-color 0.16s ease, border-color 0.16s ease;
}

.qrt-template-tile.is-active.is-warn .qrt-tile-box {
  background: #d97706;
  border-color: #d97706;
}

.qrt-template-tile.is-active.is-danger .qrt-tile-box {
  background: #dc2626;
  border-color: #dc2626;
}

.qrt-tile-text {
  font-size: 0.78rem !important;
  font-weight: 600;
  line-height: 1.4;
  min-width: 0;
}

.qrt-footer {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  flex-wrap: wrap;
  gap: 10px;
  width: 100%;
}

.qrt-confirm-btn {
  border: 1px solid rgba(220, 38, 38, 0.24) !important;
}

.qrt-revoke-notice {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 9px 13px;
  border-radius: 8px;
  border: 1px solid rgba(220, 38, 38, 0.2);
  border-inline-start: 3px solid #dc2626;
  background: rgba(220, 38, 38, 0.04);
  color: rgba(var(--v-theme-on-surface), 0.82);
  font-size: 0.75rem !important;
  font-weight: 600;
  line-height: 1.5;
}
</style>
