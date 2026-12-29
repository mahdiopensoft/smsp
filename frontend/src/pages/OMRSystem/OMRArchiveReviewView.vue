<template>
  <div class="pa-4 pa-md-6" dir="rtl">
    <div class="rounded-2xl border bg-surface pa-4 mb-4 elevation-1">
      <div class="d-flex align-center justify-space-between flex-wrap gap-2 mb-3">
        <span class="text-subtitle-2 font-weight-bold text-high-emphasis">المراجعة والتدقيق (من الأرشيف)</span>
        <custom-btn icon="mdi-refresh" variant="tonal" label="تحديث" :loading="loadingScope || loadingEnvelopes" :click="refreshAll" />
      </div>
      <filter-fields label="تصفية المظاريف المعتمدة للتدقيق فقط">
        <v-row dense class="align-center">
          <v-col cols="12" sm="6" md="3">
            <auto-list v-model="filterGov" name="ExamHubGovernorate" :objects="govObjects" label="1. المحافظة" cols="12" :add="false" :hide-details="true" :loading="loadingScope" @update:model-value="onGovChange" />
          </v-col>
          <v-col cols="12" sm="6" md="3">
            <auto-list v-model="filterDir" name="ExamHubDirectorate" :objects="dirObjects" label="2. المديرية" cols="12" :add="false" :hide-details="true" :loading="loadingScope" @update:model-value="onDirChange" />
          </v-col>
          <v-col cols="12" sm="6" md="3">
            <auto-list v-model="filterCenter" name="ExamHubCenter" :objects="centerObjects" label="3. المركز الامتحاني" cols="12" :add="false" :hide-details="true" :loading="loadingScope" @update:model-value="onCenterChange" />
          </v-col>
          <v-col cols="12" sm="6" md="3">
            <auto-list v-model="selectedExamId" name="ExamHubModel" icon="file-document-outline" :objects="examObjects" label="4. الاختبار المعتمد *" cols="12" :add="false" :hide-details="true" :loading="loadingScope" @update:model-value="loadEnvelopes" />
          </v-col>
        </v-row>
      </filter-fields>

      <v-alert v-if="!loadingScope && !hasAnyReady" type="info" variant="tonal" density="compact" class="mt-3">
        لا توجد مظاريف معتمدة للتدقيق بعد. يجب اعتماد تصحيح المظروف أولاً من شاشة «التصحيح الآلي من الأرشيف» ليظهر هنا.
      </v-alert>
    </div>

    <template v-if="selectedExamId">
      <ArchiveStatsStrip
        :cards="statCards"
        :loading="loadingEnvelopes"
        :selected-key="statusFilter"
        class="mb-4"
        @select="onStatSelect"
      />
      <div class="rounded-2xl border bg-surface pa-4 elevation-1">
        <div class="d-flex align-center justify-space-between flex-wrap gap-2 mb-3">
          <div class="d-flex align-center gap-2">
            <span class="text-body-2 font-weight-medium">المظاريف المعتمدة للتدقيق ({{ visibleRows.length }})</span>
            <v-chip v-if="statusFilter !== 'all'" size="small" color="primary" variant="tonal" closable @click:close="statusFilter = 'all'">
              {{ activeFilterLabel }}
            </v-chip>
          </div>
          <v-text-field
            v-model="search"
            label="بحث برمز المظروف أو المركز"
            prepend-inner-icon="mdi-magnify"
            variant="outlined"
            density="compact"
            clearable
            hide-details
            style="max-width: 260px;"
          />
        </div>

        <custom-data-table
          v-bind="{ items: tableItems, getData: onTableQuery, headers, loading: loadingEnvelopes }"
          :hasFilter="false"
          :log="false"
          :restore="false"
        >
          <template #item-slot="{ item, key }">
            <template v-if="key === 'envelope_code'">
              <div class="font-mono font-weight-medium text-primary">{{ item.envelope_code }}</div>
              <div class="text-caption text-medium-emphasis">{{ item.school_name || '—' }}</div>
            </template>
            <template v-else-if="key === 'location'">
              <div class="text-caption">{{ item.governorate_name }}</div>
              <div class="text-caption text-medium-emphasis">{{ item.directorate_name }}</div>
            </template>
            <template v-else-if="key === 'center_name'">
              <span class="text-caption font-weight-medium">{{ item.center_name }}</span>
            </template>
            <template v-else-if="key === 'counts'">
              <span class="font-mono text-caption">
                <span class="text-warning font-weight-medium">{{ item.needs_review_count }} مراجعة</span>
                <span class="mx-1 text-disabled">/</span>
                <span class="text-teal font-weight-medium">{{ item.reviewed_count }} مدقّق</span>
                <span class="mx-1 text-disabled">/</span>
                <span class="text-success font-weight-medium">{{ item.completed_count }} مكتمل</span>
              </span>
            </template>
            <template v-else-if="key === 'audit_logs_count'">
              <span class="font-mono text-caption">{{ item.audit_logs_count }}</span>
            </template>
            <template v-else-if="key === 'review_state'">
              <v-chip size="x-small" :color="item.review_done ? 'success' : 'warning'" variant="tonal" class="font-weight-medium text-no-wrap">
                {{ item.review_done ? 'مكتمل التدقيق' : `بحاجة تدقيق (${item.needs_review_count})` }}
              </v-chip>
            </template>
            <template v-else-if="key === 'actions_col'">
              <v-btn size="x-small" :color="item.needs_review_count > 0 ? 'warning' : 'primary'" variant="tonal" prepend-icon="mdi-account-search-outline" @click="openEnvelope(item)">
                {{ item.needs_review_count > 0 ? 'تدقيق الأوراق' : 'استعراض' }}
              </v-btn>
            </template>
          </template>
        </custom-data-table>
      </div>
    </template>

    <ReviewEnvelopeSheetsDialog
      v-model="sheetsDialog"
      :envelope="activeEnvelope"
      :reason-choices="reasonChoices"
      @updated="loadEnvelopes"
    />
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted, getCurrentInstance } from 'vue'
import api from '@/services/omr/client.js'
import ArchiveStatsStrip from './scan_archive/ArchiveStatsStrip.vue'
import ReviewEnvelopeSheetsDialog from './archive_review/ReviewEnvelopeSheetsDialog.vue'

const instance = getCurrentInstance()
const showAlert = (type, payload) => instance?.appContext?.config?.globalProperties?.$alert?.(type, payload)

const loadingScope = ref(false)
const loadingEnvelopes = ref(false)
const hasAnyReady = ref(false)
const filterGov = ref('all')
const filterDir = ref('all')
const filterCenter = ref('all')
const filterMeta = ref({ governorates: [], directorates: [], centers: [] })
const exams = ref([])
const selectedExamId = ref(null)
const rows = ref([])
const summary = ref({})
const reasonChoices = ref([])
const statusFilter = ref('all')
const search = ref('')
const page = ref(1)
const pageSize = ref(10)

const sheetsDialog = ref(false)
const activeEnvelope = ref(null)

const headers = [
  { title: 'المظروف', key: 'envelope_code', sortable: false, width: '170px' },
  { title: 'المحافظة / المديرية', key: 'location', sortable: false, width: '150px' },
  { title: 'المركز الامتحاني', key: 'center_name', sortable: false, width: '220px' },
  { title: 'الأوراق (مراجعة / مدقّق / مكتمل)', key: 'counts', sortable: false, align: 'center', width: '230px' },
  { title: 'سجلات التدقيق', key: 'audit_logs_count', sortable: false, align: 'center', width: '110px' },
  { title: 'الحالة', key: 'review_state', sortable: false, align: 'center', width: '140px' },
  { title: 'إجراء', key: 'actions_col', sortable: false, align: 'center', width: '130px' },
]

const govObjects = computed(() => [{ value: 'all', title: 'كل المحافظات' }, ...(filterMeta.value.governorates || []).map((g) => ({ value: g.id, title: g.name }))])
const dirObjects = computed(() => [{ value: 'all', title: 'كل المديريات' }, ...(filterMeta.value.directorates || []).map((d) => ({ value: d.id, title: d.name }))])
const centerObjects = computed(() => [{ value: 'all', title: 'كل المراكز' }, ...(filterMeta.value.centers || []).map((c) => ({ value: c.id, title: c.name }))])
const examObjects = computed(() => exams.value.map((e) => ({ value: e.id, title: `${e.title}${e.subject_name ? ` — ${e.subject_name}` : ''} (${e.total_envelopes} معتمد)` })))

const statCards = computed(() => [
  { key: 'all', title: 'المظاريف المعتمدة', count: summary.value.total_envelopes || 0, icon: 'mdi-shield-check-outline', color: '#1976D2' },
  { key: 'needs_review', title: 'أوراق تحتاج تدقيق', count: summary.value.needs_review_sheets || 0, icon: 'mdi-account-search-outline', color: (summary.value.needs_review_sheets || 0) > 0 ? '#ED6C02' : '#64748B' },
  { key: 'reviewed', title: 'تم تدقيقها بشرياً', count: summary.value.reviewed_sheets || 0, icon: 'mdi-check-all', color: '#00897B' },
  { key: 'completed', title: 'مكتملة آلياً', count: summary.value.completed_sheets || 0, icon: 'mdi-check-decagram-outline', color: '#2E7D32' },
  { key: 'done', title: 'مظاريف مكتملة التدقيق', count: summary.value.done_envelopes || 0, icon: 'mdi-package-variant-closed-check', color: '#059669' },
  { key: 'audits', title: 'سجلات التدقيق', count: summary.value.audit_logs_count || 0, icon: 'mdi-history', color: '#7C3AED' },
])
const activeFilterLabel = computed(() => statCards.value.find((c) => c.key === statusFilter.value)?.title || '')
const onStatSelect = (card) => { if (card.key !== 'audits') statusFilter.value = card.key === statusFilter.value ? 'all' : card.key }

const visibleRows = computed(() => {
  const q = (search.value || '').trim().toLowerCase()
  return rows.value.filter((r) => {
    if (statusFilter.value === 'needs_review' && !(r.needs_review_count > 0)) return false
    if (statusFilter.value === 'reviewed' && !(r.reviewed_count > 0)) return false
    if (statusFilter.value === 'completed' && !(r.completed_count > 0)) return false
    if (statusFilter.value === 'done' && !r.review_done) return false
    if (!q) return true
    return [r.envelope_code, r.center_name, r.directorate_name, r.governorate_name].some((v) => String(v || '').toLowerCase().includes(q))
  })
})
const tableItems = computed(() => {
  const all = visibleRows.value
  const total = all.length
  const numPages = Math.max(1, Math.ceil(total / pageSize.value))
  const curPage = Math.min(Math.max(1, page.value), numPages)
  const start = (curPage - 1) * pageSize.value
  return { results: all.slice(start, start + pageSize.value), count: total, pagination: { count: total, total, num_pages: numPages, current_page: curPage } }
})
const onTableQuery = async (req) => {
  const q = req?.params || req || {}
  if (q.page_size) pageSize.value = Math.max(1, Number(q.page_size) || 10)
  if (q.page) page.value = Math.max(1, Number(q.page) || 1)
  return tableItems.value
}
watch([statusFilter, search], () => { page.value = 1 })

const fetchScope = async () => {
  loadingScope.value = true
  try {
    const params = {}
    if (filterGov.value !== 'all') params.governorate_id = filterGov.value
    if (filterDir.value !== 'all') params.directorate_id = filterDir.value
    if (filterCenter.value !== 'all') params.center_id = filterCenter.value
    const resp = await api.get('/api/omr/archive-review/scope-options/', { params })
    hasAnyReady.value = Boolean(resp.data?.has_any_ready)
    filterMeta.value = { governorates: resp.data?.governorates || [], directorates: resp.data?.directorates || [], centers: resp.data?.centers || [] }
    exams.value = resp.data?.exams || []
    reasonChoices.value = resp.data?.reason_choices || []
  } catch (err) {
    showAlert('errorData', { message: err?.response?.data?.message || 'تعذر جلب خيارات المراجعة والتدقيق.' })
  } finally {
    loadingScope.value = false
  }
}

const loadEnvelopes = async () => {
  if (!selectedExamId.value) { rows.value = []; summary.value = {}; return }
  loadingEnvelopes.value = true
  try {
    const params = { exam_id: selectedExamId.value }
    if (filterGov.value !== 'all') params.governorate_id = filterGov.value
    if (filterDir.value !== 'all') params.directorate_id = filterDir.value
    if (filterCenter.value !== 'all') params.center_id = filterCenter.value
    const resp = await api.get('/api/omr/archive-review/envelopes/', { params })
    rows.value = resp.data?.results || []
    summary.value = resp.data?.summary || {}
    if (resp.data?.reason_choices?.length) reasonChoices.value = resp.data.reason_choices
  } catch (err) {
    showAlert('errorData', { message: err?.response?.data?.message || 'تعذر جلب مظاريف التدقيق.' })
  } finally {
    loadingEnvelopes.value = false
  }
}

const onGovChange = async () => { filterDir.value = 'all'; filterCenter.value = 'all'; selectedExamId.value = null; rows.value = []; summary.value = {}; await fetchScope() }
const onDirChange = async () => { filterCenter.value = 'all'; selectedExamId.value = null; rows.value = []; summary.value = {}; await fetchScope() }
const onCenterChange = async () => { selectedExamId.value = null; rows.value = []; summary.value = {}; await fetchScope() }
const refreshAll = async () => { await fetchScope(); if (selectedExamId.value) await loadEnvelopes() }
const openEnvelope = (env) => { activeEnvelope.value = env; sheetsDialog.value = true }

onMounted(fetchScope)
</script>
