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
      <div class="d-flex align-center justify-space-between gap-2 flex-wrap mb-3">
        <div class="d-flex align-center gap-2 flex-wrap">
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
        <custom-btn
          v-if="blankPendingCount > 0 && envelope?.status !== 'review_approved'"
          type="add"
          color="primary"
          variant="tonal"
          icon="mdi-check-decagram-outline"
          :label="`اعتماد غير المظلّلة دفعة واحدة (${blankPendingCount})`"
          :loading="bulkSaving"
          :click="() => (bulkConfirmOpen = true)"
        />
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
            <v-chip size="x-small" :color="rowNeedsReview(item) ? 'deep-orange-darken-2' : statusColor(item.status)" variant="tonal" class="font-weight-medium text-no-wrap">
              <span :style="rowNeedsReview(item) ? 'color: #111827;' : ''">{{ item.status_label }}</span>
            </v-chip>
          </template>
          <template v-else-if="key === 'review_col'">
            <custom-btn
              type="show"
              variant="tonal"
              :color="rowNeedsReview(item) ? 'deep-orange-darken-2' : 'primary'"
              :text_color="rowNeedsReview(item) ? '#1E293B' : ''"
              :label="rowNeedsReview(item) ? 'تدقيق' : 'عرض'"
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

  <custom-dialog v-model="bulkConfirmOpen" title="اعتماد الأوراق غير المظلّلة دفعة واحدة" width="520">
    <div dir="rtl" class="d-flex flex-column gap-3 pa-2">
      <v-alert type="info" variant="tonal" density="compact">
        سيتم اعتماد <strong>({{ blankPendingCount }})</strong> ورقة غير مظلّلة بالكامل (0 إجابة وبدون أسئلة معلّقة) مع تسجيل سجل تدقيق مستقل لكل ورقة باسمك والوقت.
      </v-alert>
      <v-select
        v-model="bulkAdminStatus"
        :items="adminStatusChoices"
        item-title="title"
        item-value="value"
        label="التصنيف الإداري المعتمد للأوراق"
        variant="outlined"
        density="compact"
        hide-details
      />
      <custom-text-note
        v-model="bulkNote"
        :label="bulkRequiresNote ? 'مبرّر إلزامي لهذا التصنيف' : 'ملاحظة توثيقية (اختياري — مثلاً: حسب كشف الحضور والغياب)'"
        :rows="2"
      />
    </div>
    <template #actions>
      <div class="d-flex justify-end gap-2 w-100">
        <custom-btn type="cancel" variant="outlined" label="إلغاء" :click="() => (bulkConfirmOpen = false)" />
        <custom-btn
          type="add"
          :color="bulkAdminStatus === 'absent' || bulkAdminStatus === 'cheating' ? 'error' : 'primary'"
          icon="mdi-check-decagram-outline"
          label="تأكيد الاعتماد"
          :loading="bulkSaving"
          :disabled="bulkRequiresNote && bulkNote.trim().length < 3"
          :click="executeBulkBlankConfirm"
        />
      </div>
    </template>
  </custom-dialog>
  <ReviewSheetDialog
    v-model="sheetDialog"
    :submission-id="activeSubId"
    :reason-choices="reasonChoices"
    :has-prev="activeNavIdx > 0"
    :has-next="activeNavIdx >= 0 && activeNavIdx < navIds.length - 1"
    :position-label="activeNavIdx >= 0 ? `${activeNavIdx + 1}/${navIds.length}` : ''"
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
const showSnack = (type, payload) => (instance?.appContext?.config?.globalProperties?.$snack || showAlert)(type, payload)

const loading = ref(false)
const bulkSaving = ref(false)
const bulkConfirmOpen = ref(false)
const bulkAdminStatus = ref('regular')
const bulkNote = ref('')
const adminStatusChoices = ref([
  { value: 'regular', title: 'منتظم (حاضر — درجة 0)', requires_note: false },
  { value: 'absent', title: 'غائب (0.1)', requires_note: false },
  { value: 'cheating', title: 'غش (0.3)', requires_note: true },
  { value: 'disruption', title: 'شغب / حرمان (0.4)', requires_note: true },
  { value: 'phone', title: 'تلفون / محجوب (0.8)', requires_note: true },
  { value: 'other', title: 'أخرى (0.8)', requires_note: true },
])
const bulkRequiresNote = computed(() => Boolean(adminStatusChoices.value.find((c) => c.value === bulkAdminStatus.value)?.requires_note))
const items = ref([])
const statusFilter = ref('needs_review')
const search = ref('')
const page = ref(1)
const pageSize = ref(10)
const sheetDialog = ref(false)
const activeSubId = ref(null)
const navIds = ref([])

const headers = [
  { title: 'السري', key: 'secret_number', sortable: false, align: 'center', width: '100px' },
  { title: 'رقم الجلوس', key: 'seat_number', sortable: false, width: '120px' },
  { title: 'الطالب', key: 'student_name', sortable: false, width: '210px' },
  { title: 'النموذج', key: 'model_code', sortable: false, align: 'center', width: '90px' },
  { title: 'الدرجة', key: 'total_score', sortable: false, align: 'center', width: '85px' },
  { title: 'الثقة', key: 'confidence', sortable: false, align: 'center', width: '85px' },
  { title: 'الحالة', key: 'status_col', sortable: false, align: 'center', width: '185px' },
  { title: 'إجراء', key: 'review_col', sortable: false, align: 'center', width: '105px' },
]

const rowNeedsReview = (s) => s?.status === 'needs_review' || (Boolean(s?.is_blank_sheet) && s?.status !== 'reviewed')
const blankPendingCount = computed(() => items.value.filter((x) => Boolean(x.is_blank_sheet) && x.status !== 'reviewed').length)
const statusChips = computed(() => [
  { value: 'needs_review', label: 'تحتاج تدقيق', color: 'deep-orange-darken-2', count: items.value.filter(rowNeedsReview).length },
  { value: 'reviewed', label: 'تم تدقيقها', color: 'teal-darken-2', count: items.value.filter((x) => x.status === 'reviewed').length },
  { value: 'completed', label: 'مكتملة', color: 'success', count: items.value.filter((x) => x.status === 'completed' && !x.is_blank_sheet).length },
  { value: 'all', label: 'الكل', color: 'primary', count: items.value.length },
])
const filteredItems = computed(() => {
  const q = (search.value || '').trim().toLowerCase()
  return items.value.filter((s) => {
    if (statusFilter.value === 'needs_review' && !rowNeedsReview(s)) return false
    else if (statusFilter.value === 'completed' && (s.status !== 'completed' || s.is_blank_sheet)) return false
    else if (statusFilter.value !== 'all' && statusFilter.value !== 'needs_review' && statusFilter.value !== 'completed' && s.status !== statusFilter.value) return false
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

const loadSheets = async (silent = false) => {
  if (!props.envelope?.id) { items.value = []; return }
  if (!silent) loading.value = true
  try {
    const resp = await api.get('/api/omr/archive-review/sheets/', { params: { envelope_id: props.envelope.id } })
    items.value = resp.data?.results || []
    if (Array.isArray(resp.data?.admin_status_choices) && resp.data.admin_status_choices.length) {
      adminStatusChoices.value = resp.data.admin_status_choices
    }
    if (!sheetDialog.value && statusFilter.value === 'needs_review' && !items.value.some(rowNeedsReview)) statusFilter.value = 'all'
  } catch (err) {
    showAlert('errorData', { message: err?.response?.data?.message || 'تعذر جلب أوراق المظروف للتدقيق.' })
  } finally {
    if (!silent) loading.value = false
  }
}

const activeNavIdx = computed(() => navIds.value.indexOf(activeSubId.value))
const stepSheet = (delta) => {
  const nextId = navIds.value[activeNavIdx.value + delta]
  if (nextId) activeSubId.value = nextId
}
const executeBulkBlankConfirm = async () => {
  if (!props.envelope?.id) return
  bulkSaving.value = true
  try {
    const resp = await api.post('/api/omr/archive-review/confirm-blank-bulk/', {
      envelope_id: props.envelope.id,
      admin_status: bulkAdminStatus.value,
      reason_text: bulkNote.value.trim(),
    })
    bulkConfirmOpen.value = false
    bulkNote.value = ''
    showSnack('success', { message: resp.data?.message || 'تم اعتماد الأوراق غير المظلّلة.' })
    await loadSheets(true)
    emit('updated')
  } catch (err) {
    showAlert('errorData', { message: err?.response?.data?.message || 'تعذر الاعتماد الجماعي للأوراق غير المظلّلة.' })
  } finally {
    bulkSaving.value = false
  }
}
const openSheet = (row) => {
  // Snapshot the ordered sheet IDs so approving one sheet never hides Prev/Next or jumps position
  navIds.value = filteredItems.value.map((r) => r.id)
  activeSubId.value = row.id
  sheetDialog.value = true
}
const onSheetUpdated = async (payload) => {
  const sid = payload?.submissionId
  const newStatus = payload?.status
  if (sid && newStatus) {
    const row = items.value.find((r) => r.id === sid)
    if (row) {
      row.status = newStatus
      if (newStatus === 'reviewed') row.status_label = payload?.adminStatusLabel && payload.adminStatus !== 'regular' ? payload.adminStatusLabel : (row.is_blank_sheet ? 'معتمدة (غير مظلّلة)' : 'تم تدقيقها')
    }
  }
  await loadSheets(true)
  emit('updated')
}

watch(() => [props.modelValue, props.envelope?.id], ([open]) => {
  if (open) { statusFilter.value = 'needs_review'; search.value = ''; page.value = 1; loadSheets() }
})
</script>

<style scoped>
.filter-pill-chip { height: 28px !important; padding: 0 12px !important; justify-content: center; }
.filter-pill-chip :deep(.v-chip__content) { display: inline-flex; align-items: center; justify-content: center; line-height: 1; }
</style>
