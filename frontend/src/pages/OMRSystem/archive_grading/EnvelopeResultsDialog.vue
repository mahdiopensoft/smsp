<template>
  <custom-dialog
    :model-value="modelValue"
    :title="`نتائج أوراق المظروف — ${envelope?.envelope_code || ''}`"
    width="1240"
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
      <custom-data-table
        v-else
        v-bind="{ items: tableItems, getData: onTableQuery, headers: envHeaders, loading: false }"
        :hasFilter="false"
        :log="false"
        :restore="false"
      >
        <template #item-slot="{ item, key }">
          <template v-if="key === 'serial_col'">
            <span class="font-mono text-caption text-medium-emphasis">{{ item.envelope_serial || item.row_number || '—' }}</span>
          </template>
          <template v-else-if="key === 'secret_number'">
            <span class="font-mono text-caption">{{ item.secret_number || '—' }}</span>
          </template>
          <template v-else-if="key === 'seat_number'">
            <span class="font-mono font-weight-medium text-primary">{{ item.seat_number || '—' }}</span>
          </template>
          <template v-else-if="key === 'student_name'">
            <span class="text-caption">{{ item.student_name || '—' }}</span>
          </template>
          <template v-else-if="key === 'model_code'">
            <span class="font-mono text-caption">{{ item.model_code || '—' }}</span>
          </template>
          <template v-else-if="key === 'total_score'">
            <span class="font-mono font-weight-medium">{{ item.total_score !== null ? item.total_score : '—' }}</span>
          </template>
          <template v-else-if="key === 'confidence'">
            <span class="font-mono text-caption">{{ item.confidence !== null ? `${item.confidence}%` : '—' }}</span>
          </template>
          <template v-else-if="key === 'status_col'">
            <v-chip size="x-small" :color="statusColor(item.status)" variant="tonal" class="font-weight-medium text-no-wrap">
              {{ item.status_label }}
            </v-chip>
          </template>
          <template v-else-if="key === 'ai_col'">
            <v-btn icon size="x-small" variant="text" color="primary" title="فحص الورقة وقرار الذكاء الاصطناعي لكل سؤال" @click="openDetails(item)">
              <v-icon size="18">mdi-brain</v-icon>
            </v-btn>
          </template>
        </template>
      </custom-data-table>
    </template>

    <template #actions>
      <div class="d-flex justify-space-between align-center flex-wrap gap-2 w-100">
        <span v-if="envelope?.status === 'grading_approved'" class="text-caption text-success font-weight-medium">
          <v-icon start size="16">mdi-check-decagram</v-icon>
          معتمد للتدقيق{{ envelope.grading_approved_by_name ? ` — ${envelope.grading_approved_by_name}` : '' }}
        </span>
        <span v-else class="text-caption text-medium-emphasis">راجع الأوراق ثم اعتمد المظروف لإحالته إلى المراجعة والتدقيق.</span>
        <div class="d-flex gap-2">
          <v-btn
            v-if="envelope?.status === 'graded' && envelope?.can_approve_grading"
            color="success"
            variant="flat"
            prepend-icon="mdi-check-decagram-outline"
            density="comfortable"
            @click="$emit('request-approve', envelope)"
          >
            تأكيد اعتماد تصحيح المظروف
          </v-btn>
          <custom-btn type="cancel" variant="outlined" label="إغلاق" :click="() => $emit('update:modelValue', false)" />
        </div>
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
defineEmits(['update:modelValue', 'request-approve'])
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
const envHeaders = [
  { title: '#', key: 'serial_col', sortable: false, align: 'center', width: '60px' },
  { title: 'السري', key: 'secret_number', sortable: false, align: 'center', width: '100px' },
  { title: 'رقم الجلوس', key: 'seat_number', sortable: false, width: '120px' },
  { title: 'الطالب', key: 'student_name', sortable: false, width: '210px' },
  { title: 'النموذج', key: 'model_code', sortable: false, align: 'center', width: '90px' },
  { title: 'الدرجة', key: 'total_score', sortable: false, align: 'center', width: '85px' },
  { title: 'الثقة', key: 'confidence', sortable: false, align: 'center', width: '85px' },
  { title: 'الحالة', key: 'status_col', sortable: false, align: 'center', width: '130px' },
  { title: 'تفاصيل AI', key: 'ai_col', sortable: false, align: 'center', width: '85px' },
]
const page = ref(1)
const pageSize = ref(10)
const tableItems = computed(() => {
  const all = filteredItems.value
  const total = all.length
  const numPages = Math.max(1, Math.ceil(total / pageSize.value))
  const curPage = Math.min(Math.max(1, page.value), numPages)
  const start = (curPage - 1) * pageSize.value
  const slice = all.slice(start, start + pageSize.value)
  return {
    results: slice,
    count: total,
    pagination: { count: total, total, num_pages: numPages, current_page: curPage },
  }
})
const onTableQuery = async (req) => {
  const q = req?.params || req || {}
  if (q.page_size) pageSize.value = Math.max(1, Number(q.page_size) || 10)
  if (q.page) page.value = Math.max(1, Number(q.page) || 1)
  return tableItems.value
}
watch([statusFilter, search], () => { page.value = 1 })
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
    page.value = 1
    loadResults()
  }
})
</script>
