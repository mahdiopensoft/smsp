<template>
  <div class="qnf-wrap">
    <div class="qnf-head">
      <label class="qnf-label" :for="inputId">
        <span>{{ label }}</span>
        <span v-if="required" class="qnf-req">*</span>
        <span v-else class="qnf-opt">(اختياري)</span>
      </label>

      <button
        v-if="hasText"
        type="button"
        class="qnf-clear"
        @click="$emit('update:modelValue', '')"
      >
        مسح
      </button>
    </div>

    <div
      class="qnf-frame"
      :class="[
        `tone-${focusTone}`,
        { 'is-error': showError }
      ]"
    >
      <textarea
        :id="inputId"
        :value="modelValue"
        :rows="rows"
        dir="rtl"
        class="qnf-textarea"
        :placeholder="placeholder"
        @input="$emit('update:modelValue', $event.target.value)"
        @blur="$emit('blur')"
      ></textarea>

      <div class="qnf-foot">
        <span class="qnf-meta">
          <v-icon size="13">mdi-shield-check-outline</v-icon>
          <span>{{ auditNote }}</span>
        </span>
        <span class="qnf-count font-mono">{{ trimmedLength }} حرف</span>
      </div>
    </div>

    <div v-if="showError && errorMessage" class="qnf-error">
      {{ errorMessage }}
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  modelValue: { type: String, default: '' },
  inputId: { type: String, default: 'question-review-notes' },
  label: { type: String, required: true },
  placeholder: { type: String, default: '' },
  auditNote: { type: String, default: 'يُحفظ في سجل الاعتماد والتدقيق الرسمي' },
  rows: { type: [Number, String], default: 3 },
  required: { type: Boolean, default: false },
  focusTone: { type: String, default: 'primary' }, // 'primary' | 'success'
  showError: { type: Boolean, default: false },
  errorMessage: { type: String, default: '' },
})

defineEmits(['update:modelValue', 'blur'])

const trimmedLength = computed(() => String(props.modelValue || '').trim().length)
const hasText = computed(() => trimmedLength.value > 0)
</script>

<style scoped>
.qnf-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 7px;
}

.qnf-label {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 0.82rem !important;
  font-weight: 800;
  color: rgb(var(--v-theme-on-surface));
}

.qnf-req {
  color: #dc2626;
  font-size: 0.85rem !important;
}

.qnf-opt {
  font-size: 0.74rem !important;
  font-weight: 600;
  color: rgba(var(--v-theme-on-surface), 0.5);
}

.qnf-clear {
  border: none;
  background: transparent;
  padding: 0;
  font-size: 0.73rem !important;
  font-weight: 700;
  color: rgba(var(--v-theme-on-surface), 0.55);
  cursor: pointer;
  transition: color 0.15s ease;
}

.qnf-clear:hover {
  color: #dc2626;
}

.qnf-frame {
  border-radius: 10px;
  border: 1px solid rgba(var(--v-border-color), 0.22);
  background: rgb(var(--v-theme-surface));
  overflow: hidden;
  transition: border-color 0.18s ease, box-shadow 0.18s ease;
}

.qnf-frame.tone-primary:focus-within {
  border-color: rgba(var(--v-theme-primary), 0.55);
  box-shadow: 0 0 0 3px rgba(var(--v-theme-primary), 0.09);
}

.qnf-frame.tone-success:focus-within {
  border-color: rgba(16, 185, 129, 0.55);
  box-shadow: 0 0 0 3px rgba(16, 185, 129, 0.09);
}

.qnf-frame.is-error {
  border-color: rgba(220, 38, 38, 0.48);
}

.qnf-textarea {
  display: block;
  width: 100%;
  box-sizing: border-box;
  min-height: 78px;
  padding: 12px 14px;
  border: none;
  outline: none;
  background: transparent;
  color: rgb(var(--v-theme-on-surface));
  font-size: 0.88rem !important;
  line-height: 1.75;
  text-align: right;
  direction: rtl;
  resize: vertical;
}

.qnf-textarea::placeholder {
  color: rgba(var(--v-theme-on-surface), 0.42);
  font-size: 0.82rem !important;
}

.qnf-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px;
  padding: 7px 14px;
  border-top: 1px solid rgba(var(--v-border-color), 0.09);
  background: rgba(var(--v-theme-on-surface), 0.02);
}

.qnf-meta {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 0.72rem !important;
  color: rgba(var(--v-theme-on-surface), 0.54);
}

.qnf-count {
  font-size: 0.71rem !important;
  color: rgba(var(--v-theme-on-surface), 0.48);
}

.qnf-error {
  margin-top: 6px;
  font-size: 0.74rem !important;
  font-weight: 600;
  color: #dc2626;
}
</style>
