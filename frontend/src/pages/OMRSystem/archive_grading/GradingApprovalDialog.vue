<template>
  <custom-dialog
    :model-value="modelValue"
    :title="dialogTitle"
    width="560"
    @update:model-value="$emit('update:modelValue', $event)"
  >
    <div dir="rtl" class="d-flex flex-column gap-3">
      <v-alert type="info" variant="tonal" density="compact" icon="mdi-shield-check-outline">
        بعد اعتماد التصحيح، يُقفل إعادة التصحيح وتُحال الأوراق رسمياً إلى شاشة <strong>المراجعة والتدقيق</strong>.
      </v-alert>

      <div v-if="mode === 'envelope' && envelope" class="rounded-lg border bg-grey-lighten-5 pa-3 text-body-2">
        <div class="d-flex justify-space-between mb-1">
          <span class="text-medium-emphasis">المظروف:</span>
          <strong class="font-mono text-primary">{{ envelope.envelope_code }}</strong>
        </div>
        <div class="d-flex justify-space-between mb-1">
          <span class="text-medium-emphasis">المركز:</span>
          <strong>{{ envelope.center_name }}</strong>
        </div>
        <div class="d-flex justify-space-between">
          <span class="text-medium-emphasis">الأوراق المصححة:</span>
          <span class="font-mono">
            <span class="text-success font-weight-medium">{{ envelope.completed_count }} مكتمل</span>
            <span class="mx-1">·</span>
            <span class="text-warning font-weight-medium">{{ envelope.needs_review_count }} مراجعة</span>
            <span class="mx-1">·</span>
            <span :class="envelope.failed_count > 0 ? 'text-error font-weight-medium' : 'text-disabled'">{{ envelope.failed_count }} فشل</span>
          </span>
        </div>
      </div>

      <div v-else-if="mode === 'center' && centerMeta" class="rounded-lg border bg-grey-lighten-5 pa-3 text-body-2">
        <div class="d-flex justify-space-between mb-1">
          <span class="text-medium-emphasis">المركز الامتحاني:</span>
          <strong>{{ centerMeta.center_name }}</strong>
        </div>
        <div class="d-flex justify-space-between mb-1">
          <span class="text-medium-emphasis">إجمالي مظاريف المركز:</span>
          <strong class="font-mono text-primary">{{ centerMeta.total_count }} مظروف (سيُعتمد {{ centerMeta.pending_count ?? (centerMeta.total_count - centerMeta.approved_count) }})</strong>
        </div>
        <div v-if="centerMeta.completed_count !== undefined" class="d-flex justify-space-between mb-2">
          <span class="text-medium-emphasis">إجمالي الأوراق:</span>
          <span class="font-mono">
            <span class="text-success font-weight-medium">{{ centerMeta.completed_count }} مكتمل</span>
            <span class="mx-1">·</span>
            <span class="text-warning font-weight-medium">{{ centerMeta.needs_review_count }} مراجعة</span>
            <span class="mx-1">·</span>
            <span :class="(centerMeta.failed_count || 0) > 0 ? 'text-error font-weight-medium' : 'text-disabled'">{{ centerMeta.failed_count || 0 }} فشل</span>
          </span>
        </div>
        <div v-if="(centerMeta.envelope_codes || []).length" class="d-flex flex-wrap gap-1 pt-1 border-t">
          <v-chip v-for="code in centerMeta.envelope_codes" :key="code" size="x-small" color="primary" variant="tonal" class="font-mono font-weight-medium">
            {{ code }}
          </v-chip>
        </div>
      </div>

      <v-textarea
        v-model="notes"
        label="ملاحظات الاعتماد (اختياري)"
        variant="outlined"
        density="compact"
        rows="2"
        maxlength="1000"
        hide-details
        placeholder="مثال: تمت مراجعة عينة الأوراق والحالات المعلقة وجاهز للتدقيق."
      />

      <div class="rounded-lg border border-success bg-green-lighten-5 pa-2">
        <custom-check-box
          v-model="confirmed"
          color="success"
          :label="confirmLabel"
          :hide-details="true"
        />
      </div>
    </div>

    <template #actions>
      <div class="d-flex justify-end gap-2 w-100">
        <custom-btn type="cancel" variant="outlined" label="إلغاء" :disabled="submitting" :click="() => $emit('update:modelValue', false)" />
        <v-btn
          color="success"
          variant="flat"
          prepend-icon="mdi-check-decagram-outline"
          :disabled="!confirmed || submitting"
          :loading="submitting"
          @click="confirmApproval"
        >
          {{ mode === 'center' ? 'تأكيد اعتماد المركز وإحالته للتدقيق' : 'تأكيد اعتماد المظروف للتدقيق' }}
        </v-btn>
      </div>
    </template>
  </custom-dialog>
</template>

<script setup>
import { ref, computed, watch, getCurrentInstance } from 'vue'
import api from '@/services/omr/client.js'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  mode: { type: String, default: 'envelope' },
  examId: { type: [Number, String], default: null },
  envelope: { type: Object, default: null },
  centerMeta: { type: Object, default: null },
})
const emit = defineEmits(['update:modelValue', 'approved'])

const instance = getCurrentInstance()
const showAlert = (type, payload) => instance?.appContext?.config?.globalProperties?.$alert?.(type, payload)
const showSnack = (type, payload) => (instance?.appContext?.config?.globalProperties?.$snack || showAlert)(type, payload)

const notes = ref('')
const confirmed = ref(false)
const submitting = ref(false)
const dialogTitle = computed(() =>
  props.mode === 'center' ? 'اعتماد تصحيح المركز وإحالته للتدقيق' : 'تأكيد اعتماد تصحيح المظروف'
)
const confirmLabel = computed(() =>
  props.mode === 'center'
    ? 'أقرّ بمراجعة جميع مظاريف هذا المركز وأوافق على اعتماد المركز بالكامل وإحالته للمراجعة والتدقيق.'
    : 'أقرّ بمراجعة نتائج هذا المظروف وأوافق على اعتماده وإقفال إعادة التصحيح.'
)

const confirmApproval = async () => {
  submitting.value = true
  try {
    const resp =
      props.mode === 'center'
        ? await api.post('/api/omr/archive-grading/approve-center/', {
            exam_id: props.examId,
            center_id: props.centerMeta?.center_id,
            notes: notes.value,
          })
        : await api.post('/api/omr/archive-grading/approve-envelope/', {
            envelope_id: props.envelope?.id,
            notes: notes.value,
          })
    showSnack('success', { message: resp.data?.message || 'تم اعتماد التصحيح بنجاح.' })
    emit('approved', resp.data)
    emit('update:modelValue', false)
  } catch (err) {
    showAlert('errorData', { message: err?.response?.data?.message || 'تعذر اعتماد التصحيح.' })
  } finally {
    submitting.value = false
  }
}

watch(() => props.modelValue, (open) => { if (open) { notes.value = ''; confirmed.value = false } })
</script>
