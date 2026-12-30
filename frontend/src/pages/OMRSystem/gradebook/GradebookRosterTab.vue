<template>
  <div dir="rtl">
    <div class="px-4 py-3 d-flex align-center justify-space-between flex-wrap gap-2 border-b">
      <div class="d-flex align-center flex-wrap gap-2">
        <v-chip
          v-for="ch in statusChips"
          :key="ch.value"
          :color="statusFilter === ch.value ? ch.color : undefined"
          :variant="statusFilter === ch.value ? (ch.value === 'blank' ? 'tonal' : 'flat') : 'tonal'"
          label
          size="small"
          class="cursor-pointer font-weight-medium filter-chip"
          @click="statusFilter = ch.value"
        >
          <span :style="ch.value === 'blank' && statusFilter === ch.value ? 'color: #92400E;' : ''">{{ ch.label }}</span>
        </v-chip>
        <v-chip v-if="centerFilterName" size="small" color="primary" variant="tonal" closable @click:close="$emit('clear-center')">
          المركز: {{ centerFilterName }}
        </v-chip>
      </div>
      <div class="d-flex align-center flex-wrap gap-2">
        <custom-btn v-if="selectedRegIds.length > 0" type="add" color="success" icon="mdi-send-check" :label="`ترحيل المحدد (${selectedRegIds.length})`" :click="() => $emit('dispatch-selected', selectedRegIds)" />
        <custom-btn type="show" variant="tonal" color="primary" icon="mdi-file-delimited-outline" label="تصدير كامل (CSV)" :disabled="tableItems.count === 0" :click="() => $emit('export', 'full')" />
        <custom-btn type="show" variant="tonal" color="secondary" icon="mdi-incognito" label="تصدير سري أعمى" :disabled="tableItems.count === 0" :click="() => $emit('export', 'blind_secret')" />
        <custom-btn type="show" variant="tonal" color="primary" icon="mdi-printer-outline" label="طباعة رسمية" :disabled="tableItems.count === 0" :click="() => $emit('print', 'full')" />
      </div>
    </div>

    <custom-data-table
      v-bind="{ items: tableItems, getData: onTableQuery, headers, loading }"
      :hasFilter="false"
      :showSelect="false"
      :actions="false"
      :log="false"
      :restore="false"
    >
      <template #item-slot="{ item, key }">
        <template v-if="key === 'select_col'">
          <v-checkbox
            v-if="item.status !== 'absent' && !item.is_dispatched"
            :model-value="selectedRegIds.includes(item.registration_id)"
            hide-details
            density="compact"
            color="primary"
            @update:model-value="(val) => toggleReg(item.registration_id, val)"
          />
          <v-icon v-else-if="item.is_dispatched" size="16" color="success">mdi-lock-check-outline</v-icon>
          <span v-else class="text-disabled">—</span>
        </template>
        <template v-else-if="key === 'envelope_code'">
          <div class="text-center w-100 font-mono text-caption text-primary">{{ item.envelope_code || '—' }}</div>
        </template>
        <template v-else-if="key === 'envelope_serial'">
          <div class="text-center w-100 font-mono text-caption">{{ item.envelope_serial ?? '—' }}</div>
        </template>
        <template v-else-if="key === 'seat_number'">
          <div class="text-center w-100 font-mono text-caption font-weight-medium">{{ item.seat_number || '—' }}</div>
        </template>
        <template v-else-if="key === 'secret_number'">
          <div class="text-center w-100 font-mono text-caption">{{ item.secret_number || '—' }}</div>
        </template>
        <template v-else-if="key === 'student_name'">
          <div class="text-caption font-weight-medium">{{ item.student_name || '—' }}</div>
        </template>
        <template v-else-if="key === 'center_name'">
          <div class="text-caption">{{ item.center_name || '—' }}</div>
        </template>
        <template v-else-if="key === 'model_code'">
          <div class="text-center w-100 font-mono text-caption">{{ item.model_code || '—' }}</div>
        </template>
        <template v-else-if="key === 'status_col'">
          <div class="text-center w-100">
            <v-chip size="x-small" :color="rowStatusColor(item)" variant="tonal" label class="font-weight-medium text-no-wrap">
              <span :style="item.is_blank_sheet ? 'color: #111827;' : ''">{{ item.status_label }}</span>
            </v-chip>
          </div>
        </template>
        <template v-else-if="key === 'score_col'">
          <div class="text-center w-100">
            <span v-if="item.status === 'absent'" class="text-error font-weight-medium">غ</span>
            <span v-else class="font-mono font-weight-medium">{{ item.score }} <span class="text-caption text-medium-emphasis">/ {{ item.max_score }}</span></span>
          </div>
        </template>
        <template v-else-if="key === 'grade_col'">
          <div class="text-center w-100">
            <v-chip size="x-small" :color="item.grade?.color || 'grey'" variant="tonal" label class="font-weight-medium">
              {{ item.grade?.code }} — {{ item.grade?.name_ar }}
            </v-chip>
          </div>
        </template>
        <template v-else-if="key === 'dispatch_col'">
          <div v-if="item.is_dispatched" class="text-center w-100">
            <v-chip size="x-small" :color="item.tamper_seal_ok === false ? 'error' : 'success'" variant="tonal" label class="font-weight-medium">
              <v-icon start size="13">{{ item.tamper_seal_ok === false ? 'mdi-alert-octagon' : 'mdi-shield-check' }}</v-icon>
              {{ item.tamper_seal_ok === false ? 'تحذير: تغيّر الختم!' : 'مرحّل ومقفل' }}
            </v-chip>
            <div class="font-mono text-caption text-medium-emphasis mt-1">{{ item.control_receipt_code }}</div>
          </div>
          <span v-else-if="item.status === 'absent'" class="text-caption text-disabled">—</span>
          <v-chip v-else size="x-small" color="grey" variant="tonal" label class="font-weight-medium">غير مرحّل</v-chip>
        </template>
      </template>
    </custom-data-table>
  </div>
</template>

<script setup>
import { computed, getCurrentInstance, ref, watch } from 'vue'
import { gradebookAPI } from '@/services/omr/endpoints'

const props = defineProps({
  examId: { type: [Number, String], required: true },
  centerId: { type: [Number, String, null], default: null },
  centerFilterName: { type: String, default: '' },
  refreshKey: { type: Number, default: 0 },
})
const emit = defineEmits(['clear-center', 'stats-loaded', 'dispatch-selected', 'export', 'print'])
const instance = getCurrentInstance()
const showAlert = (type, payload) => instance?.appContext?.config?.globalProperties?.$alert?.(type, payload)

const loading = ref(false)
const statusFilter = ref('all')
const search = ref('')
const page = ref(1)
const pageSize = ref(10)
const selectedRegIds = ref([])
const tableItems = ref({ results: [], count: 0, pagination: { count: 0, total: 0, num_pages: 1, current_page: 1 } })

const headers = [
  { title: '', key: 'select_col', sortable: false, align: 'center', width: '40px' },
  { title: 'المظروف', key: 'envelope_code', sortable: false, align: 'center', width: '108px' },
  { title: 'التسلسل', key: 'envelope_serial', sortable: false, align: 'center', width: '58px' },
  { title: 'رقم الجلوس', key: 'seat_number', sortable: false, align: 'center', width: '88px' },
  { title: 'الرقم السري', key: 'secret_number', sortable: false, align: 'center', width: '82px' },
  { title: 'اسم الطالب', key: 'student_name', sortable: false, width: '165px' },
  { title: 'المركز الامتحاني', key: 'center_name', sortable: false, width: '165px' },
  { title: 'النموذج', key: 'model_code', sortable: false, align: 'center', width: '66px' },
  { title: 'الحالة', key: 'status_col', sortable: false, align: 'center', width: '128px' },
  { title: 'الدرجة', key: 'score_col', sortable: false, align: 'center', width: '78px' },
  { title: 'التقدير', key: 'grade_col', sortable: false, align: 'center', width: '98px' },
  { title: 'الترحيل والختم', key: 'dispatch_col', sortable: false, align: 'center', width: '132px' },
]

const statusChips = computed(() => [
  { value: 'all', label: 'الكل', color: 'primary' },
  { value: 'present', label: 'حاضر', color: 'success' },
  { value: 'blank', label: 'غير مظلّلة (0)', color: 'amber-darken-3' },
  { value: 'absent', label: 'غائب', color: 'error' },
  { value: 'passed', label: 'ناجح', color: 'success' },
  { value: 'failed', label: 'راسب', color: 'error' },
])

const rowStatusColor = (item) => {
  if (item.status === 'absent' || item.status === 'cheating') return 'error'
  if (['disruption', 'phone', 'other'].includes(item.status) || item.is_blank_sheet) return 'amber-darken-3'
  if (item.status === 'reviewed') return 'teal-darken-2'
  return 'success'
}
const toggleReg = (id, val) => {
  if (val && !selectedRegIds.value.includes(id)) selectedRegIds.value = [...selectedRegIds.value, id]
  else if (!val) selectedRegIds.value = selectedRegIds.value.filter((x) => x !== id)
}

const fetchRoster = async () => {
  if (!props.examId) return
  loading.value = true
  try {
    const params = { page: page.value, page_size: pageSize.value }
    if (props.centerId) params.center_id = props.centerId
    if (statusFilter.value && statusFilter.value !== 'all') params.status = statusFilter.value
    if ((search.value || '').trim()) params.search = search.value.trim()
    const { data } = await gradebookAPI.getRoster(props.examId, params)
    tableItems.value = {
      results: data?.records || [],
      count: Number(data?.count || 0),
      pagination: data?.pagination || { count: 0, total: 0, num_pages: 1, current_page: 1 },
    }
    emit('stats-loaded', data?.stats || {})
  } catch (err) {
    showAlert('errorData', { message: err?.response?.data?.message || 'تعذر جلب كشف درجات الطلاب.' })
  } finally {
    loading.value = false
  }
}

const onTableQuery = async (req) => {
  const q = req?.params || req || {}
  if (Object.prototype.hasOwnProperty.call(q, 'search')) search.value = String(q.search || '')
  if (q.page_size) pageSize.value = Math.max(1, Number(q.page_size) || 10)
  if (q.page) page.value = Math.max(1, Number(q.page) || 1)
  await fetchRoster()
  return tableItems.value
}

watch([statusFilter, search], () => { page.value = 1; selectedRegIds.value = []; fetchRoster() })
watch([() => props.examId, () => props.centerId, () => props.refreshKey], () => { page.value = 1; selectedRegIds.value = []; fetchRoster() }, { immediate: true })
</script>

<style scoped>
.filter-chip { min-height: 28px; display: inline-flex; align-items: center; justify-content: center; }
</style>
