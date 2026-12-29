<template>
  <custom-dialog
    :model-value="modelValue"
    :title="`تدقيق أوراق المظروف — ${envelope?.envelope_code || ''}`"
    width="1240"
    @update:model-value="$emit('update:modelValue', $event)"
  >
    <div v-if="loading" class="pa-2"><v-skeleton-loader type="table-heading, table-row@6" class="rounded-lg border" /></div>
    <v-alert v-else-if="items.length === 0" type="info" variant="tonal" density="compact">لا توجد أوراق في هذا المظروف.</v-alert>
    <template v-else>
      <div class="d-flex align-center gap-2 flex-wrap mb-3">
        <v-chip
          v-for="opt in statusChips"
          :key="opt.value"
          size="small"
          :color="statusFilter === opt.value ? opt.color : 'default'"
          :variant="statusFilter === opt.value ? 'flat' : 'tonal'"
          label
          class="cursor-pointer font-weight-medium filter-pill-chip"
          @click="statusFilter = opt.value"
        >
          {{ opt.label }} ({{ opt.count }})
        </v-chip>
      </div>

      <custom-data-table
        v-bind="{ items: tableItems, getData: onTableQuery, headers, loading: false }"
        :hasFilter="false"
        :actions="false"
        :log="false"
        :restore="false"
      >
        <template #item-slot="{ item, key }">
          <template v-if="key === 'secret_number'">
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
              <span :style="item.status === 'needs_review' ? 'color: #111827;' : ''">{{ item.status_label }}</span>
            </v-chip>
          </template>
          <template v-else-if="key === 'review_col'">
            <custom-btn
              type="show"
              variant="tonal"
              :color="item.status === 'needs_review' ? 'deep-orange-darken-2' : 'primary'"
              :text_color="item.status === 'needs_review' ? '#1E293B' : ''"
              :label="item.status === 'needs_review' ? 'تدقيق' : 'عرض'"
              icon="mdi-eye-outline"
              :click="() => openSheet(item)"
            />
          </template>
        </template>
      </custom-data-table>
    </template>

    <template #actions>
      <div class="d-flex justify-end w-100">
        <custom-btn type="cancel" variant="outlined" label="إغلاق" :click="() => $emit('update:modelValue', false)" />
      </div>
    </template>
  </custom-dialog>

  <ReviewSheetDialog
    v-model="sheetDialog"
    :submission-id="activeSubId"
    :reason-choices="reasonChoices"
    :has-prev="activeSubIdx > 0"
    :has-next="activeSubIdx >= 0 && activeSubIdx < filteredItems.length - 1"
    :position-label="activeSubIdx >= 0 ? `${activeSubIdx + 1}/${filteredItems.length}` : ''"
    @prev="stepSheet(-1)"
    @next="stepSheet(1)"
    @updated="onSheetUpdated"
  />
</template>

<script setup>
import { ref, computed, watch, getCurrentInstance } from 'vue'
import api from '@/services/omr/client.js'
import ReviewSheetDialog from './ReviewSheetDialog.vue'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  envelope: { type: Object, default: null },
  reasonChoices: { type: Array, default: () => [] },
})
const emit = defineEmits(['update:modelValue', 'updated'])
const instance = getCurrentInstance()
const showAlert = (type, payload) => instance?.appContext?.config?.globalProperties?.$alert?.(type, payload)

const loading = ref(false)
const items = ref([])
const statusFilter = ref('needs_review')
const search = ref('')
const page = ref(1)
const pageSize = ref(10)
const sheetDialog = ref(false)
const activeSubId = ref(null)

const headers = [
  { title: 'السري', key: 'secret_number', sortable: false, align: 'center', width: '100px' },
  { title: 'رقم الجلوس', key: 'seat_number', sortable: false, width: '120px' },
  { title: 'الطالب', key: 'student_name', sortable: false, width: '210px' },
  { title: 'النموذج', key: 'model_code', sortable: false, align: 'center', width: '90px' },
  { title: 'الدرجة', key: 'total_score', sortable: false, align: 'center', width: '85px' },
  { title: 'الثقة', key: 'confidence', sortable: false, align: 'center', width: '85px' },
  { title: 'الحالة', key: 'status_col', sortable: false, align: 'center', width: '130px' },
  { title: 'إجراء', key: 'review_col', sortable: false, align: 'center', width: '105px' },
]

const statusChips = computed(() => [
  { value: 'needs_review', label: 'تحتاج تدقيق', color: 'deep-orange-darken-2', count: items.value.filter((x) => x.status === 'needs_review').length },
  { value: 'reviewed', label: 'تم تدقيقها', color: 'teal-darken-2', count: items.value.filter((x) => x.status === 'reviewed').length },
  { value: 'completed', label: 'مكتملة', color: 'success', count: items.value.filter((x) => x.status === 'completed').length },
  { value: 'all', label: 'الكل', color: 'primary', count: items.value.length },
])
const filteredItems = computed(() => {
  const q = (search.value || '').trim().toLowerCase()
  return items.value.filter((s) => {
    if (statusFilter.value !== 'all' && s.status !== statusFilter.value) return false
    if (!q) return true
    return [s.seat_number, s.secret_number, s.student_name, s.model_code].some((v) => String(v || '').toLowerCase().includes(q))
  })
})
const tableItems = computed(() => {
  const all = filteredItems.value
  const total = all.length
  const numPages = Math.max(1, Math.ceil(total / pageSize.value))
  const curPage = Math.min(Math.max(1, page.value), numPages)
  const start = (curPage - 1) * pageSize.value
  return { results: all.slice(start, start + pageSize.value), count: total, pagination: { count: total, total, num_pages: numPages, current_page: curPage } }
})
const onTableQuery = async (req) => {
  const q = req?.params || req || {}
  if (Object.prototype.hasOwnProperty.call(q, 'search')) search.value = String(q.search || '')
  if (q.page_size) pageSize.value = Math.max(1, Number(q.page_size) || 10)
  if (q.page) page.value = Math.max(1, Number(q.page) || 1)
  return tableItems.value
}
watch([statusFilter, search], () => { page.value = 1 })

const statusColor = (st) => (st === 'reviewed' ? 'teal-darken-2' : st === 'completed' ? 'success' : st === 'needs_review' ? 'deep-orange-darken-2' : 'error')

const loadSheets = async () => {
  if (!props.envelope?.id) { items.value = []; return }
  loading.value = true
  try {
    const resp = await api.get('/api/omr/archive-review/sheets/', { params: { envelope_id: props.envelope.id } })
    items.value = resp.data?.results || []
    if (statusFilter.value === 'needs_review' && !items.value.some((x) => x.status === 'needs_review')) statusFilter.value = 'all'
  } catch (err) {
    showAlert('errorData', { message: err?.response?.data?.message || 'تعذر جلب أوراق المظروف للتدقيق.' })
  } finally {
    loading.value = false
  }
}

const activeSubIdx = computed(() => filteredItems.value.findIndex((r) => r.id === activeSubId.value))
const stepSheet = (delta) => {
  const next = filteredItems.value[activeSubIdx.value + delta]
  if (next) activeSubId.value = next.id
}
const openSheet = (row) => { activeSubId.value = row.id; sheetDialog.value = true }
const onSheetUpdated = async () => { await loadSheets(); emit('updated') }

watch(() => [props.modelValue, props.envelope?.id], ([open]) => {
  if (open) { statusFilter.value = 'needs_review'; search.value = ''; page.value = 1; loadSheets() }
})
</script>

<style scoped>
.filter-pill-chip { height: 28px !important; padding: 0 12px !important; justify-content: center; }
.filter-pill-chip :deep(.v-chip__content) { display: inline-flex; align-items: center; justify-content: center; line-height: 1; }
</style>
