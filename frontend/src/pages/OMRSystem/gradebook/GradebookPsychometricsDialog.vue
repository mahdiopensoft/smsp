<template>
  <custom-dialog
    :model-value="modelValue"
    :title="`التحليل الإحصائي والسيكومتري — ${payload?.exam_title || ''}`"
    width="1100"
    height="85vh"
    @update:model-value="$emit('update:modelValue', $event)"
  >
    <div dir="rtl" class="pa-2">
      <v-progress-linear v-if="loading" indeterminate color="primary" class="mb-3" />
      <v-alert v-else-if="payload?.message && !(payload?.items || []).length" type="info" variant="tonal" density="compact" class="mb-3">
        {{ payload.message }}
      </v-alert>

      <template v-if="payload">
        <v-row dense class="mb-3">
          <v-col v-for="c in summaryCards" :key="c.label" cols="6" sm="3">
            <div class="rounded-xl border bg-surface pa-3 text-center">
              <div class="text-caption text-medium-emphasis">{{ c.label }}</div>
              <div class="font-mono text-h6 font-weight-medium text-primary mt-1">{{ c.value }}</div>
            </div>
          </v-col>
        </v-row>

        <div v-if="(payload.grade_distribution || []).length" class="rounded-xl border bg-surface pa-3 mb-3">
          <div class="text-caption font-weight-medium mb-2">توزيع التقديرات (المراكز المعتمدة فقط)</div>
          <div class="d-flex flex-wrap gap-2">
            <v-chip v-for="g in payload.grade_distribution" :key="g.code" size="small" variant="tonal" color="primary" label class="font-mono">
              {{ g.code }}: {{ g.count }} ({{ g.percent }}%)
            </v-chip>
          </div>
        </div>

        <custom-data-table
          v-if="(payload.items || []).length"
          v-bind="{ items: itemTable, getData: onQuery, headers, loading }"
          :hasFilter="false"
          :showSelect="false"
          :actions="false"
          :log="false"
          :restore="false"
        >
          <template #item-slot="{ item, key }">
            <template v-if="key === 'question_number'">
              <span class="font-mono font-weight-medium">س{{ item.question_number }}</span>
            </template>
            <template v-else-if="key === 'difficulty_label'">
              <v-chip size="x-small" :color="item.difficulty_label === 'صعب' ? 'error' : item.difficulty_label === 'سهل' ? 'success' : 'primary'" variant="tonal" label>
                {{ item.difficulty_label }}
              </v-chip>
            </template>
            <template v-else-if="key === 'ratio'">
              <span class="font-mono text-caption">{{ item.correct_count }} / {{ item.total_responses }}</span>
            </template>
            <template v-else>
              <span class="font-mono text-caption">{{ item[key] }}</span>
            </template>
          </template>
        </custom-data-table>
      </template>
    </div>
    <template #actions>
      <div class="d-flex justify-end w-100">
        <custom-btn type="cancel" variant="outlined" label="إغلاق" :click="() => $emit('update:modelValue', false)" />
      </div>
    </template>
  </custom-dialog>
</template>

<script setup>
import { computed, getCurrentInstance, ref, watch } from 'vue'
import { gradebookAPI } from '@/services/omr/endpoints'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  examId: { type: [Number, String, null], default: null },
  centerId: { type: [Number, String, null], default: null },
})
defineEmits(['update:modelValue'])
const instance = getCurrentInstance()
const showAlert = (type, payload) => instance?.appContext?.config?.globalProperties?.$alert?.(type, payload)

const loading = ref(false)
const payload = ref(null)
const page = ref(1)
const pageSize = ref(10)

const headers = [
  { title: 'السؤال', key: 'question_number', sortable: false, align: 'center', width: '80px' },
  { title: 'الإجابة النموذجية', key: 'correct_choice', sortable: false, align: 'center', width: '110px' },
  { title: 'معامل الصعوبة P', key: 'difficulty_p', sortable: false, align: 'center', width: '120px' },
  { title: 'المستوى', key: 'difficulty_label', sortable: false, align: 'center', width: '100px' },
  { title: 'معامل التمييز D', key: 'discrimination_d', sortable: false, align: 'center', width: '120px' },
  { title: 'الصحيحة / الإجمالي', key: 'ratio', sortable: false, align: 'center', width: '130px' },
]

const summaryCards = computed(() => [
  { label: 'حجم العينة المعتمدة', value: payload.value?.sample_size ?? 0 },
  { label: 'الدرجة العظمى', value: payload.value?.max_score ?? '—' },
  { label: 'المتوسط', value: payload.value?.avg_score ?? '—' },
  { label: 'نسبة النجاح الفعلية', value: payload.value?.pass_rate !== undefined ? `${payload.value.pass_rate}%` : '—' },
])

const itemTable = computed(() => {
  const all = payload.value?.items || []
  const total = all.length
  const numPages = Math.max(1, Math.ceil(total / pageSize.value))
  const cur = Math.min(Math.max(1, page.value), numPages)
  return { results: all.slice((cur - 1) * pageSize.value, cur * pageSize.value), count: total, pagination: { count: total, total, num_pages: numPages, current_page: cur } }
})
const onQuery = async (req) => {
  const q = req?.params || req || {}
  if (q.page_size) pageSize.value = Math.max(1, Number(q.page_size) || 10)
  if (q.page) page.value = Math.max(1, Number(q.page) || 1)
  return itemTable.value
}

watch(() => props.modelValue, async (open) => {
  if (!open || !props.examId) return
  loading.value = true
  page.value = 1
  try {
    const params = props.centerId ? { center_id: props.centerId } : {}
    const { data } = await gradebookAPI.getPsychometrics(props.examId, params)
    payload.value = data
  } catch (err) {
    showAlert('errorData', { message: err?.response?.data?.message || 'تعذر جلب التحليل الإحصائي.' })
  } finally {
    loading.value = false
  }
})
</script>
