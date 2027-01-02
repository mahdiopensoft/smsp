<template>
  <div dir="rtl">
    <custom-data-table
      v-bind="{ items: tableItems, getData: onQuery, headers, loading }"
      :hasFilter="false"
      :showSelect="false"
      :actions="false"
      :log="false"
      :restore="false"
    >
      <template #item-slot="{ item, key }">
        <template v-if="key === 'receipt_code'">
          <div class="font-mono font-weight-medium text-primary">{{ item.receipt_code }}</div>
          <div class="font-mono text-caption text-medium-emphasis" :title="item.batch_checksum">
            SHA: {{ (item.batch_checksum || '').slice(0, 12) }}…
          </div>
        </template>
        <template v-else-if="key === 'scope'">
          <div class="text-caption font-weight-medium">{{ (item.center_names || []).join('، ') || '—' }}</div>
          <div class="font-mono text-caption text-medium-emphasis">{{ (item.envelope_codes || []).join('، ') || '—' }}</div>
        </template>
        <template v-else-if="key === 'counts'">
          <span class="font-mono text-caption">
            <span class="text-success font-weight-medium">{{ item.present_count }} حاضر</span>
            <span class="mx-1 text-disabled">/</span>
            <span>{{ item.absent_count }} غائب</span>
          </span>
        </template>
        <template v-else-if="key === 'metrics'">
          <span v-if="item.avg_score !== null && item.avg_score !== undefined" class="font-mono text-caption">
            {{ item.avg_score }} من {{ item.max_score }} ({{ item.pass_rate }}%)
          </span>
          <span v-else class="text-disabled">—</span>
        </template>
        <template v-else-if="key === 'audit'">
          <div class="text-caption font-weight-medium">{{ item.dispatched_by }}</div>
          <div class="font-mono text-caption text-medium-emphasis">{{ item.dispatched_at }}</div>
        </template>
        <template v-else-if="key === 'state'">
          <v-chip size="x-small" :color="item.status === 'DISPATCHED' ? 'success' : 'error'" variant="tonal" label class="font-weight-medium">
            {{ item.status_label }}
          </v-chip>
          <div v-if="item.rollback_reason" class="text-caption text-error mt-1">{{ item.rollback_reason }}</div>
        </template>
        <template v-else-if="key === 'actions_col'">
          <div class="d-flex align-center justify-center gap-1">
            <custom-btn
              type="show"
              variant="tonal"
              color="primary"
              icon="mdi-printer-outline"
              label="إيصال"
              :click="() => $emit('print-receipt', item)"
            />
            <custom-btn
              v-if="item.status === 'DISPATCHED'"
              type="cancel"
              variant="tonal"
              color="warning"
              text_color="#111827"
              icon="mdi-undo-variant"
              label="إلغاء الترحيل"
              :click="() => $emit('rollback-batch', item)"
            />
            <span v-else class="text-caption text-disabled">مُغلق</span>
          </div>
        </template>
      </template>
    </custom-data-table>
  </div>
</template>

<script setup>
import { computed, ref } from 'vue'

const props = defineProps({
  rows: { type: Array, default: () => [] },
  loading: { type: Boolean, default: false },
})
defineEmits(['rollback-batch', 'print-receipt'])

const search = ref('')
const page = ref(1)
const pageSize = ref(10)

const headers = [
  { title: 'رقم الإيصال والبصمة', key: 'receipt_code', sortable: false, width: '185px' },
  { title: 'النطاق (المراكز / المظاريف)', key: 'scope', sortable: false, width: '250px' },
  { title: 'الأوراق', key: 'counts', sortable: false, align: 'center', width: '140px' },
  { title: 'المتوسط (النجاح)', key: 'metrics', sortable: false, align: 'center', width: '145px' },
  { title: 'المرحل والوقت', key: 'audit', sortable: false, align: 'center', width: '155px' },
  { title: 'الحالة', key: 'state', sortable: false, align: 'center', width: '155px' },
  { title: 'إجراء', key: 'actions_col', sortable: false, align: 'center', width: '130px' },
]

const filtered = computed(() => {
  const q = (search.value || '').trim().toLowerCase()
  if (!q) return props.rows
  return props.rows.filter((r) => [r.receipt_code, r.dispatched_by, ...(r.center_names || []), ...(r.envelope_codes || [])].some((v) => String(v || '').toLowerCase().includes(q)))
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
</script>
