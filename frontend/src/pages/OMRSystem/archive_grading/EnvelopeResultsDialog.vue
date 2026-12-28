<template>
  <custom-dialog
    :model-value="modelValue"
    :title="`نتائج أوراق المظروف — ${envelope?.envelope_code || ''}`"
    width="1080"
    height="85vh"
    @update:model-value="$emit('update:modelValue', $event)"
  >
    <div v-if="loading" class="pa-2">
      <v-skeleton-loader type="table-heading, table-row@6" class="rounded-lg border" />
    </div>
    <v-alert v-else-if="items.length === 0" type="info" variant="tonal" density="compact">
      لا توجد أوراق مرتبطة بهذا المظروف حتى الآن.
    </v-alert>
    <template v-else>
      <div class="d-flex align-center justify-space-between flex-wrap gap-2 mb-3">
        <div class="d-flex align-center gap-2 flex-wrap">
          <v-chip
            v-for="opt in statusChips"
            :key="opt.value"
            size="small"
            :color="statusFilter === opt.value ? opt.color : 'default'"
            :variant="statusFilter === opt.value ? 'flat' : 'tonal'"
            label
            class="cursor-pointer font-weight-medium"
            @click="statusFilter = opt.value"
          >
            {{ opt.label }} ({{ opt.count }})
          </v-chip>
        </div>
        <v-text-field
          v-model="search"
          label="بحث برقم الجلوس أو الاسم أو السري"
          prepend-inner-icon="mdi-magnify"
          variant="outlined"
          density="compact"
          clearable
          hide-details
          style="max-width: 280px;"
        />
      </div>

      <v-alert v-if="filteredItems.length === 0" type="warning" variant="tonal" density="compact">
        لا توجد أوراق مطابقة للتصفية الحالية.
      </v-alert>
      <v-table v-else density="compact" hover class="border rounded-lg">
        <thead>
          <tr class="bg-grey-lighten-4">
            <th class="text-center" style="width: 52px;">#</th>
            <th class="text-center">السري</th>
            <th>رقم الجلوس</th>
            <th>الطالب</th>
            <th class="text-center">النموذج</th>
            <th class="text-center">الدرجة</th>
            <th class="text-center">الثقة</th>
            <th class="text-center">الحالة</th>
            <th class="text-center">تفاصيل AI</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="s in filteredItems" :key="s.id">
            <td class="text-center font-mono text-caption text-medium-emphasis">{{ s.envelope_serial || s.row_number || '—' }}</td>
            <td class="text-center font-mono text-caption">{{ s.secret_number || '—' }}</td>
            <td class="font-mono font-weight-medium text-primary">{{ s.seat_number || '—' }}</td>
            <td class="text-caption">{{ s.student_name || '—' }}</td>
            <td class="text-center font-mono text-caption">{{ s.model_code || '—' }}</td>
            <td class="text-center font-mono font-weight-medium">{{ s.total_score !== null ? s.total_score : '—' }}</td>
            <td class="text-center font-mono text-caption">{{ s.confidence !== null ? `${s.confidence}%` : '—' }}</td>
            <td class="text-center">
              <v-chip size="x-small" :color="statusColor(s.status)" variant="tonal" class="font-weight-medium text-no-wrap">
                {{ s.status_label }}
              </v-chip>
            </td>
            <td class="text-center">
              <v-btn icon size="x-small" variant="text" color="primary" title="فحص الورقة وقرار الذكاء الاصطناعي لكل سؤال" @click="openDetails(s)">
                <v-icon size="18">mdi-brain</v-icon>
              </v-btn>
            </td>
          </tr>
        </tbody>
      </v-table>
    </template>

    <template #actions>
      <div class="d-flex justify-end w-100">
        <custom-btn type="cancel" variant="outlined" label="إغلاق" :click="() => $emit('update:modelValue', false)" />
      </div>
    </template>
  </custom-dialog>

  <SubmissionAIDetailDialog
    v-model="detailOpen"
    :submission-id="detailSubId"
    :initial-filter="detailInitFilter"
  />
</template>

<script setup>
import { ref, computed, watch, getCurrentInstance } from 'vue'
import api from '@/services/omr/client.js'
import SubmissionAIDetailDialog from './SubmissionAIDetailDialog.vue'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  envelope: { type: Object, default: null },
  initialStatus: { type: String, default: 'all' },
})
defineEmits(['update:modelValue'])
const instance = getCurrentInstance()
const showAlert = (type, payload) => instance?.appContext?.config?.globalProperties?.$alert?.(type, payload)

const loading = ref(false)
const items = ref([])
const statusFilter = ref('all')
const search = ref('')
const detailOpen = ref(false)
const detailSubId = ref(null)
const detailInitFilter = ref('all')

const statusChips = computed(() => [
  { value: 'all', label: 'الكل', color: 'primary', count: items.value.length },
  { value: 'completed', label: 'مكتمل', color: 'success', count: items.value.filter((x) => x.status === 'completed' || x.status === 'reviewed').length },
  { value: 'needs_review', label: 'تحتاج مراجعة', color: 'warning', count: items.value.filter((x) => x.status === 'needs_review').length },
  { value: 'failed', label: 'فشل', color: 'error', count: items.value.filter((x) => x.status === 'failed').length },
])
const filteredItems = computed(() => {
  const q = (search.value || '').trim().toLowerCase()
  return items.value.filter((s) => {
    if (statusFilter.value === 'completed' && !['completed', 'reviewed'].includes(s.status)) return false
    if (statusFilter.value === 'needs_review' && s.status !== 'needs_review') return false
    if (statusFilter.value === 'failed' && s.status !== 'failed') return false
    if (!q) return true
    return [s.seat_number, s.secret_number, s.student_name, s.model_code].some((v) => String(v || '').toLowerCase().includes(q))
  })
})
const statusColor = (st) => (st === 'completed' || st === 'reviewed' ? 'success' : st === 'needs_review' ? 'warning' : st === 'failed' ? 'error' : 'info')

const loadResults = async () => {
  if (!props.envelope?.id) { items.value = []; return }
  loading.value = true
  try {
    const resp = await api.get('/api/omr/archive-grading/envelope-results/', { params: { envelope_id: props.envelope.id } })
    items.value = resp.data?.results || []
  } catch (err) {
    showAlert('errorData', { message: err?.response?.data?.message || 'تعذر جلب نتائج المظروف.' })
  } finally {
    loading.value = false
  }
}

const openDetails = (row) => {
  detailSubId.value = row.id
  detailInitFilter.value = row.status === 'needs_review' ? 'review' : 'all'
  detailOpen.value = true
}

watch(() => [props.modelValue, props.envelope?.id], ([open]) => {
  if (open) {
    statusFilter.value = props.initialStatus || 'all'
    search.value = ''
    loadResults()
  }
})
</script>
