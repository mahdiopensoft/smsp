<template>
  <CustomDialog
    :model-value="modelValue"
    @update:model-value="$emit('update:modelValue', $event)"
    width="720"
    height="auto"
    :showClose="true"
  >
    <template #title>
      <div class="qap-header">
        <div class="qap-emblem" :class="isFinalStage ? 'is-final' : 'is-stage'">
          <v-icon size="20">
            {{ isFinalStage ? 'mdi-check-decagram-outline' : 'mdi-shield-check-outline' }}
          </v-icon>
        </div>

        <div class="qap-header-copy">
          <div class="qap-title-row">
            <span class="qap-title">
              {{ isFinalStage ? 'اعتماد نهائي وإدراج في البنك' : 'اعتماد المرحلة والانتقال للتالي' }}
            </span>
            <span v-if="question" class="qap-id font-mono">#{{ question.id }}</span>
          </div>

          <div class="qap-subtitle">
            <template v-if="isFinalStage">
              التحقق النهائي وإدراج السؤال رسمياً في بنك الأسئلة المعتمد
            </template>
            <template v-else-if="summary?.next_stage_name">
              إحالة السؤال إلى: {{ summary.next_stage_name }}
              <template v-if="summary.next_reviewer_name">
                ({{ summary.next_reviewer_name }})
              </template>
            </template>
            <template v-else>
              مراجعة معايير الجودة قبل اعتماد هذه المرحلة
            </template>
          </div>
        </div>
      </div>
    </template>

    <template v-if="question">
      <div class="qap-body">
        <!-- Formal Question Context & Transfer Strip -->
        <QuestionContextSummary
          class="mb-5"
          :question="question"
          :subject-name="subjectName"
          route-verb="إلى"
          :from-label="summary?.current_stage_name || 'المرحلة الحالية'"
          :to-label="routeDestinationLabel"
          :to-tone="isFinalStage ? 'final' : 'next'"
        />

        <!-- Formal Quality Criteria Checklist -->
        <div class="qap-section mb-4">
          <div class="qap-section-head">
            <div class="qap-head-left">
              <span class="qap-section-label">معايير التحقق والاعتماد</span>
              <span class="qap-progress-text font-mono" :class="allPassed ? 'is-complete' : 'is-partial'">
                ({{ passedCount }}/{{ CRITERIA.length }})
              </span>
            </div>

            <button
              v-if="!allPassed"
              type="button"
              class="qap-select-all-link"
              @click="checkAllCriteria"
            >
              تحديد جميع المعايير
            </button>
          </div>

          <div class="qap-progress-track mb-3">
            <div
              class="qap-progress-fill"
              :class="{ 'is-complete': allPassed }"
              :style="{ width: `${(passedCount / CRITERIA.length) * 100}%` }"
            ></div>
          </div>

          <div class="qap-criteria-grid">
            <button
              v-for="item in CRITERIA"
              :key="item.key"
              type="button"
              role="checkbox"
              :aria-checked="Boolean(form[item.key])"
              class="qap-criterion-card"
              :class="{ 'is-checked': form[item.key] }"
              @click="toggleCriterion(item.key)"
            >
              <span class="qap-crit-checkbox" aria-hidden="true">
                <v-icon v-if="form[item.key]" size="12" color="white">mdi-check</v-icon>
              </span>

              <div class="qap-crit-content">
                <div class="qap-crit-title">{{ item.title }}</div>
                <div class="qap-crit-sub">{{ item.subtitle }}</div>
              </div>
            </button>
          </div>

          <div v-if="requireChecklist && !allPassed" class="qap-guardrail mt-3">
            <v-icon size="15" class="flex-shrink-0">mdi-alert-circle-outline</v-icon>
            <span>تشترط هذه المرحلة استيفاء جميع معايير الجودة الستة (6/6) قبل إتمام الاعتماد.</span>
          </div>
        </div>

        <!-- Integrated Formal Reviewer Notes Composer -->
        <QuestionNotesField
          v-model="form.notes"
          input-id="question-approve-notes"
          label="ملاحظات المحكّم وتوثيق الاعتماد"
          placeholder="أضف أي ملاحظات توثيقية تُحفظ ضمن سجل الاعتماد والتدقيق (اختياري)..."
          audit-note="تُحفظ الملاحظات في سجل الاعتماد الرسمي للسؤال"
          :rows="3"
          :required="false"
          :focus-tone="isFinalStage ? 'success' : 'primary'"
        />
      </div>
    </template>

    <template #actions>
      <div class="qap-footer">
        <span v-if="requireChecklist && !allPassed" class="qap-footer-hint">
          متبقي {{ CRITERIA.length - passedCount }} معايير لإتاحة الاعتماد
        </span>

        <div class="qap-footer-actions">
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
            :icon="isFinalStage ? 'check-decagram-outline' : 'check-circle-outline'"
            :color="isFinalStage ? 'success' : 'primary'"
            variant="tonal"
            class="font-weight-bold px-6"
            :class="isFinalStage ? 'qap-confirm-final' : 'qap-confirm-stage'"
            :loading="loading"
            :disabled="requireChecklist && !allPassed"
            :click="submitApproval"
          />
        </div>
      </div>
    </template>
  </CustomDialog>
</template>

<script setup>
import { reactive, computed, watch } from 'vue'
import QuestionContextSummary from './QuestionContextSummary.vue'
import QuestionNotesField from './QuestionNotesField.vue'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  question: { type: Object, default: null },
  subjectName: { type: String, default: '' },
  loading: { type: Boolean, default: false },
})

const emit = defineEmits(['update:modelValue', 'confirm'])

const CRITERIA = [
  {
    key: 'linguistic_check',
    title: 'السلامة اللغوية والإملائية',
    subtitle: 'خلو الصياغة والتشكيل من الأخطاء النحوية والإملائية',
  },
  {
    key: 'scientific_check',
    title: 'السلامة العلمية وصحة المفاهيم',
    subtitle: 'دقة المحتوى العلمي والمصطلحات الأكاديمية المعتمدة',
  },
  {
    key: 'answer_check',
    title: 'دقة الإجابة والبدائل',
    subtitle: 'صحة الإجابة المحددة وخلو البدائل من التمويه الخاطئ',
  },
  {
    key: 'curriculum_check',
    title: 'التوافق مع المنهج والدرس',
    subtitle: 'ارتباط السؤال بالوحدة والدرس المحددين في المقرر',
  },
  {
    key: 'bloom_check',
    title: 'تصنيف بلوم ومستوى الصعوبة',
    subtitle: 'ملاءمة المستوى المعرفي ودرجة الصعوبة المقررة',
  },
  {
    key: 'image_check',
    title: 'وضوح الصور والمرفقات',
    subtitle: 'جودة ووضوح الرسومات والأشكال المرفقة (إن وجدت)',
  },
]

const form = reactive({
  linguistic_check: true,
  scientific_check: true,
  image_check: true,
  answer_check: true,
  curriculum_check: true,
  bloom_check: true,
  notes: '',
})

const resetForm = () => {
  form.linguistic_check = true
  form.scientific_check = true
  form.image_check = true
  form.answer_check = true
  form.curriculum_check = true
  form.bloom_check = true
  form.notes = ''
}

watch(
  () => [props.modelValue, props.question?.id],
  ([isOpen]) => {
    if (isOpen) resetForm()
  }
)

const summary = computed(() => props.question?.approval_summary || null)

const isFinalStage = computed(() => {
  if (!summary.value) return true
  return Boolean(summary.value.is_final_stage)
})

const requireChecklist = computed(() => Boolean(summary.value?.require_checklist))

const confirmLabel = computed(() => {
  const s = summary.value
  if (!s || s.is_final_stage) return 'اعتماد نهائي وإدراج في البنك'
  if (s.next_stage_name) return `اعتماد وتحويل إلى (${s.next_stage_name})`
  return 'اعتماد المرحلة وتحويل للتالي'
})

const routeDestinationLabel = computed(() => {
  if (isFinalStage.value) return 'بنك الأسئلة المعتمد'
  const stage = summary.value?.next_stage_name || 'المرحلة التالية'
  return summary.value?.next_reviewer_name
    ? `${stage} • ${summary.value.next_reviewer_name}`
    : stage
})

const passedCount = computed(() =>
  CRITERIA.reduce((acc, item) => acc + (form[item.key] ? 1 : 0), 0)
)

const allPassed = computed(() => passedCount.value === CRITERIA.length)

const toggleCriterion = (key) => {
  form[key] = !form[key]
}

const checkAllCriteria = () => {
  CRITERIA.forEach((item) => {
    form[item.key] = true
  })
}

const closeDialog = () => {
  emit('update:modelValue', false)
}

const submitApproval = () => {
  if (requireChecklist.value && !allPassed.value) return
  emit('confirm', {
    linguistic_check: Boolean(form.linguistic_check),
    scientific_check: Boolean(form.scientific_check),
    image_check: Boolean(form.image_check),
    answer_check: Boolean(form.answer_check),
    curriculum_check: Boolean(form.curriculum_check),
    bloom_check: Boolean(form.bloom_check),
    notes: String(form.notes || '').trim(),
  })
}
</script>

<style scoped>
.qap-header {
  display: flex;
  align-items: center;
  gap: 12px;
  width: 100%;
  max-width: 100%;
  min-width: 0;
  padding-inline-end: 24px;
}

.qap-emblem {
  width: 40px;
  height: 40px;
  border-radius: 10px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.qap-emblem.is-final {
  background: rgba(16, 185, 129, 0.1);
  border: 1px solid rgba(16, 185, 129, 0.26);
  color: #059669;
}

.qap-emblem.is-stage {
  background: rgba(var(--v-theme-primary), 0.1);
  border: 1px solid rgba(var(--v-theme-primary), 0.24);
  color: rgb(var(--v-theme-primary));
}

.qap-header-copy {
  min-width: 0;
  flex: 1;
  white-space: normal;
}

.qap-title-row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}

.qap-title {
  font-size: 1.04rem !important;
  font-weight: 800;
  color: rgb(var(--v-theme-on-surface));
  letter-spacing: -0.01em;
  white-space: normal;
}

.qap-id {
  padding: 1px 7px;
  border-radius: 6px;
  background: rgba(var(--v-theme-on-surface), 0.06);
  color: rgba(var(--v-theme-on-surface), 0.65);
  font-size: 0.72rem !important;
  font-weight: 700;
}

.qap-subtitle {
  margin-top: 3px;
  font-size: 0.76rem !important;
  line-height: 1.45;
  color: rgba(var(--v-theme-on-surface), 0.58);
  white-space: normal;
}

.qap-body {
  padding: 16px 24px 12px;
  color: rgb(var(--v-theme-on-surface));
}

.qap-section-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 8px;
}

.qap-head-left {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.qap-section-label {
  font-size: 0.82rem !important;
  font-weight: 800;
  color: rgb(var(--v-theme-on-surface));
}

.qap-progress-text {
  font-size: 0.75rem !important;
  font-weight: 800;
}

.qap-progress-text.is-complete {
  color: #059669;
}

.qap-progress-text.is-partial {
  color: #b45309;
}

.qap-progress-track {
  width: 100%;
  height: 3px;
  border-radius: 999px;
  background: rgba(var(--v-border-color), 0.14);
  overflow: hidden;
}

.qap-progress-fill {
  height: 100%;
  border-radius: 999px;
  background: #d97706;
  transition: width 0.22s ease, background-color 0.22s ease;
}

.qap-progress-fill.is-complete {
  background: #10b981;
}

.qap-select-all-link {
  border: none;
  background: transparent;
  padding: 0;
  color: rgb(var(--v-theme-primary));
  font-size: 0.74rem !important;
  font-weight: 700;
  cursor: pointer;
}

.qap-select-all-link:hover {
  text-decoration: underline;
}

.qap-criteria-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px;
}

@media (max-width: 600px) {
  .qap-criteria-grid {
    grid-template-columns: 1fr;
  }
}

.qap-criterion-card {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  width: 100%;
  padding: 10px 12px;
  border-radius: 8px;
  border: 1px solid rgba(var(--v-border-color), 0.14);
  background: rgb(var(--v-theme-surface));
  text-align: start;
  cursor: pointer;
  transition: border-color 0.16s ease, background-color 0.16s ease;
}

.qap-criterion-card:hover {
  border-color: rgba(16, 185, 129, 0.34);
  background: rgba(16, 185, 129, 0.02);
}

.qap-criterion-card.is-checked {
  border-color: rgba(16, 185, 129, 0.34);
  background: rgba(16, 185, 129, 0.04);
}

.qap-crit-checkbox {
  width: 17px;
  height: 17px;
  margin-top: 2px;
  border-radius: 4px;
  border: 1.5px solid rgba(var(--v-border-color), 0.28);
  background: rgb(var(--v-theme-surface));
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  transition: background-color 0.16s ease, border-color 0.16s ease;
}

.qap-criterion-card.is-checked .qap-crit-checkbox {
  background: #10b981;
  border-color: #10b981;
}

.qap-crit-content {
  flex: 1;
  min-width: 0;
}

.qap-crit-title {
  font-size: 0.8rem !important;
  font-weight: 800;
  color: rgb(var(--v-theme-on-surface));
  line-height: 1.35;
}

.qap-crit-sub {
  margin-top: 2px;
  font-size: 0.71rem !important;
  line-height: 1.45;
  color: rgba(var(--v-theme-on-surface), 0.56);
}

.qap-guardrail {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 9px 12px;
  border-radius: 8px;
  border: 1px solid rgba(217, 119, 6, 0.28);
  background: rgba(217, 119, 6, 0.07);
  color: #b45309;
  font-size: 0.75rem !important;
  font-weight: 700;
}

.qap-footer {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  flex-wrap: wrap;
  gap: 12px;
  width: 100%;
}

.qap-footer-hint {
  margin-inline-end: auto;
  font-size: 0.75rem !important;
  font-weight: 700;
  color: #b45309;
}

.qap-footer-actions {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
}

.qap-confirm-final {
  border: 1px solid rgba(16, 185, 129, 0.28) !important;
}

.qap-confirm-stage {
  border: 1px solid rgba(var(--v-theme-primary), 0.28) !important;
}
</style>
