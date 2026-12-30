<template>
  <div dir="rtl">
    <div v-if="selectedApprovedIds.length > 0" class="px-4 py-2 d-flex align-center justify-space-between flex-wrap gap-2 bg-surface border-b">
      <span class="text-caption font-weight-medium">تم تحديد <strong class="font-mono">{{ selectedApprovedIds.length }}</strong> مركز معتمد جاهز للترحيل</span>
      <div class="d-flex align-center gap-2">
        <custom-btn type="add" color="success" icon="mdi-send-check" :label="`ترحيل المراكز المحددة (${selectedApprovedIds.length})`" :click="() => $emit('dispatch-centers', selectedApprovedIds)" />
        <custom-btn type="cancel" variant="outlined" label="إلغاء التحديد" :click="() => (selectedKeys = [])" />
      </div>
    </div>

    <custom-data-table
      v-bind="{ items: tableItems, getData: onQuery, headers, loading }"
      :hasFilter="false"
      :showSelect="false"
      :actions="false"
      :log="false"
      :restore="false"
    >
      <template #item-slot="{ item, key }">
        <template v-if="key === 'select_col'">
          <v-checkbox
            v-if="canDispatchCenter(item)"
            :model-value="selectedKeys.includes(item.center_id)"
            hide-details
            density="compact"
            color="primary"
            @update:model-value="(val) => toggleCenter(item.center_id, val)"
          />
          <v-icon v-else size="16" color="grey">mdi-lock-outline</v-icon>
        </template>
        <template v-else-if="key === 'center_info'">
          <div class="font-weight-medium text-body-2">{{ item.center_name }}</div>
          <div class="text-caption text-medium-emphasis">
            <span v-if="item.center_code" class="font-mono me-1">{{ item.center_code }}</span>
            <span>{{ item.governorate_name }}{{ item.directorate_name ? ` — ${item.directorate_name}` : '' }}</span>
          </div>
        </template>
        <template v-else-if="key === 'envelopes'">
          <span class="font-mono text-caption font-weight-medium">{{ item.envelopes_review_approved }} / {{ item.envelopes_total }}</span>
        </template>
        <template v-else-if="key === 'registered_count'">
          <span v-if="item.approved_for_gradebook" class="font-mono text-caption font-weight-medium">{{ item.registered_count }}</span>
          <span v-else class="text-caption text-disabled">—</span>
        </template>
        <template v-else-if="key === 'present_count'">
          <span v-if="item.approved_for_gradebook" class="font-mono text-caption font-weight-medium text-success">{{ item.present_count }}</span>
          <span v-else class="text-caption text-disabled">—</span>
        </template>
        <template v-else-if="key === 'absent_count'">
          <span v-if="item.approved_for_gradebook" :class="['font-mono text-caption font-weight-medium', item.absent_count > 0 ? 'text-error' : 'text-medium-emphasis']">{{ item.absent_count }}</span>
          <span v-else class="text-caption text-medium-emphasis">مخفي</span>
        </template>
        <template v-else-if="key === 'performance'">
          <span v-if="item.approved_for_gradebook" class="font-mono text-caption">
            {{ item.avg_score }} من {{ maxScore }} ({{ item.pass_rate }}%)
          </span>
          <span v-else class="text-caption text-disabled">—</span>
        </template>
        <template v-else-if="key === 'dispatch_col'">
          <div v-if="item.approved_for_gradebook" class="text-center">
            <div class="font-mono text-caption">{{ item.dispatched_count }} / {{ item.present_count }}</div>
            <div v-if="item.last_receipt_code" class="font-mono text-caption text-primary">{{ item.last_receipt_code }}</div>
          </div>
          <span v-else class="text-caption text-disabled">—</span>
        </template>
        <template v-else-if="key === 'state_col'">
          <v-chip size="x-small" :color="stateColor(item.dispatch_status)" variant="tonal" label class="font-weight-medium text-no-wrap">
            <span :style="['ready', 'partial', 'locked'].includes(item.dispatch_status) ? 'color: #111827;' : ''">{{ item.dispatch_status_label }}</span>
          </v-chip>
          <v-chip v-if="item.tampered_count > 0" size="x-small" color="error" variant="flat" label class="ms-1 font-weight-medium">تحذير ختم ({{ item.tampered_count }})</v-chip>
        </template>
        <template v-else-if="key === 'actions_col'">
          <div class="d-flex align-center justify-center gap-1 flex-wrap">
            <custom-btn
              v-if="item.approved_for_gradebook"
              type="show"
              variant="tonal"
              color="primary"
              icon="mdi-eye-outline"
              label="الكشف"
              :click="() => $emit('open-roster', item)"
            />
            <custom-btn
              v-if="canDispatchCenter(item)"
              type="add"
              variant="tonal"
              color="success"
              icon="mdi-send-check-outline"
              label="ترحيل"
              :click="() => $emit('dispatch-centers', [item.center_id])"
            />
            <custom-btn
              v-if="item.dispatched_count > 0"
              type="cancel"
              variant="tonal"
              color="warning"
              text_color="#111827"
              icon="mdi-undo-variant"
              label="إلغاء"
              :click="() => $emit('rollback-center', item)"
            />
            <span v-if="!item.approved_for_gradebook" class="text-caption text-disabled">مقفل لحين الاعتماد</span>
          </div>
        </template>
      </template>
    </custom-data-table>
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'

const props = defineProps({
  rows: { type: Array, default: () => [] },
  maxScore: { type: Number, default: 100 },
  loading: { type: Boolean, default: false },
})
defineEmits(['open-roster', 'dispatch-centers', 'rollback-center'])

const search = ref('')
const page = ref(1)
const pageSize = ref(10)
const selectedKeys = ref([])

const headers = [
  { title: '', key: 'select_col', sortable: false, align: 'center', width: '48px' },
  { title: 'المركز الامتحاني', key: 'center_info', sortable: false, width: '250px' },
  { title: 'المظاريف المعتمدة', key: 'envelopes', sortable: false, align: 'center', width: '110px' },
  { title: 'المسجّلون', key: 'registered_count', sortable: false, align: 'center', width: '90px' },
  { title: 'الحاضرون', key: 'present_count', sortable: false, align: 'center', width: '90px' },
  { title: 'الغائبون', key: 'absent_count', sortable: false, align: 'center', width: '90px' },
  { title: 'المتوسط (النجاح)', key: 'performance', sortable: false, align: 'center', width: '140px' },
  { title: 'الترحيل والإيصال', key: 'dispatch_col', sortable: false, align: 'center', width: '150px' },
  { title: 'الحالة', key: 'state_col', sortable: false, align: 'center', width: '150px' },
  { title: 'إجراء', key: 'actions_col', sortable: false, align: 'center', width: '215px' },
]

const canDispatchCenter = (item) => Boolean(item?.approved_for_gradebook && item?.present_count > item?.dispatched_count)
const stateColor = (st) => ({ dispatched: 'success', partial: 'amber-darken-4', ready: 'primary', locked: 'grey', empty: 'secondary' }[st] || 'grey')

const toggleCenter = (cid, val) => {
  if (val && !selectedKeys.value.includes(cid)) selectedKeys.value = [...selectedKeys.value, cid]
  else if (!val) selectedKeys.value = selectedKeys.value.filter((x) => x !== cid)
}
const selectedApprovedIds = computed(() =>
  selectedKeys.value.filter((cid) => props.rows.some((r) => r.center_id === cid && canDispatchCenter(r)))
)

const filtered = computed(() => {
  const q = (search.value || '').trim().toLowerCase()
  if (!q) return props.rows
  return props.rows.filter((r) => [r.center_name, r.center_code, r.directorate_name, r.governorate_name, r.last_receipt_code].some((v) => String(v || '').toLowerCase().includes(q)))
})
const tableItems = computed(() => {
  const all = filtered.value
  const total = all.length
  const numPages = Math.max(1, Math.ceil(total / pageSize.value))
  const cur = Math.min(Math.max(1, page.value), numPages)
  return { results: all.slice((cur - 1) * pageSize.value, cur * pageSize.value), count: total, pagination: { count: total, total, num_pages: numPages, current_page: cur } }
})
const onQuery = async (req) => {
  const q = req?.params || req || {}
  if (Object.prototype.hasOwnProperty.call(q, 'search')) search.value = String(q.search || '')
  if (q.page_size) pageSize.value = Math.max(1, Number(q.page_size) || 10)
  if (q.page) page.value = Math.max(1, Number(q.page) || 1)
  return tableItems.value
}
watch(() => props.rows, () => { selectedKeys.value = [] })
</script>
