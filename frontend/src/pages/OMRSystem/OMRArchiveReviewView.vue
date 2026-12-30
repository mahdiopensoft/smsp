<template>
  <div dir="rtl">
    <filter-fields label="خيارات التصفية والبحث المتقدم" class="main-card border-0 pa-5 rounded-2xl mb-6">
      <v-row dense class="align-center">
        <auto-list v-model="filterGov" name="ExamHubGovernorate" :objects="govObjects" label="المحافظة" cols="2" :add="false" :loading="loadingScope" @update:model-value="onGovChange" />
        <auto-list v-model="filterDir" name="ExamHubDirectorate" :objects="dirObjects" label="المديرية" cols="2" :add="false" :loading="loadingScope" @update:model-value="onDirChange" />
        <auto-list v-model="filterCenter" name="ExamHubCenter" :objects="centerObjects" label="المركز الامتحاني" cols="3" :add="false" :loading="loadingScope" @update:model-value="onCenterChange" />
        <auto-list v-model="selectedExamId" name="ExamHubModel" icon="file-document-outline" :objects="examObjects" label="الاختبار المعتمد *" cols="3" :add="false" :loading="loadingScope" @update:model-value="loadEnvelopes" />
        <v-col cols="auto" class="d-flex align-center gap-2">
          <custom-btn type="filter" label="فلترة" color="primary" class="font-weight-bold mb-6" :click="refreshAll" />
          <custom-btn icon="filter-off" label="الغاء فلترة" variant="tonal" color="error" class="font-weight-bold mb-6" :click="resetAllFilters" />
        </v-col>
      </v-row>
    </filter-fields>

    <v-alert v-if="!loadingScope && !hasAnyReady" type="info" variant="tonal" density="compact" class="mb-4">
      لا توجد مظاريف معتمدة للتدقيق بعد. يجب اعتماد تصحيح المظروف أولاً من شاشة «التصحيح الآلي من الأرشيف» ليظهر هنا.
    </v-alert>

    <template v-if="selectedExamId">
      <ArchiveStatsStrip
        :cards="statCards"
        :loading="loadingEnvelopes"
        :selected-key="statusFilter"
        class="mb-4"
        @select="onStatSelect"
      />
      <div class="main-card border-0 rounded-2xl overflow-hidden">
        <div v-if="statusFilter !== 'all' || centerApprovalTarget" class="px-4 pt-3 d-flex align-center justify-space-between flex-wrap gap-2">
          <div>
            <v-chip v-if="statusFilter !== 'all'" size="small" color="primary" variant="tonal" closable @click:close="statusFilter = 'all'">
              {{ activeFilterLabel }}
            </v-chip>
          </div>
          <div v-if="centerApprovalTarget" class="d-flex align-center gap-2 flex-wrap">
            <v-chip v-if="centerApprovalTarget.allApprovedForGradebook" size="small" color="success" variant="tonal" label prepend-icon="mdi-check-decagram" class="font-weight-medium">
              المركز معتمد بالكامل للرصد ({{ centerApprovalTarget.approved_count }}/{{ centerApprovalTarget.total_count }})
            </v-chip>
            <custom-btn
              v-else
              :type="centerApprovalTarget.ready ? 'add' : 'show'"
              :variant="centerApprovalTarget.ready ? 'flat' : 'tonal'"
              :color="centerApprovalTarget.ready ? 'success' : 'secondary'"
              :disabled="!centerApprovalTarget.ready"
              :label="centerApprovalTarget.ready ? `اعتماد المركز للرصد (${centerApprovalTarget.approved_count}/${centerApprovalTarget.total_count})` : `اعتماد المظاريف أولاً (${centerApprovalTarget.approved_count}/${centerApprovalTarget.total_count})`"
              icon="mdi-check-decagram-outline"
              :click="() => openCenterConfirm()"
            />
          </div>
        </div>

        <custom-data-table
          v-bind="{ items: tableItems, getData: onTableQuery, headers, loading: loadingEnvelopes }"
          :hasFilter="false"
          :actions="false"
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
            <template v-else-if="key === 'needs_review_count'">
              <span :class="['font-mono text-caption font-weight-medium', item.needs_review_count > 0 ? 'text-deep-orange-darken-2' : 'text-medium-emphasis']">{{ item.needs_review_count }}</span>
            </template>
            <template v-else-if="key === 'reviewed_count'">
              <span class="font-mono text-caption font-weight-medium text-teal-darken-2">{{ item.reviewed_count }}</span>
            </template>
            <template v-else-if="key === 'completed_count'">
              <span class="font-mono text-caption font-weight-medium text-success">{{ item.completed_count }}</span>
            </template>
            <template v-else-if="key === 'audit_logs_count'">
              <span class="font-mono text-caption">{{ item.audit_logs_count }}</span>
            </template>
            <template v-else-if="key === 'review_state'">
              <v-chip v-if="item.center_review_approved" size="x-small" color="success" variant="tonal" label prepend-icon="mdi-check-decagram" class="font-weight-medium text-no-wrap">
                معتمد للرصد
              </v-chip>
              <v-chip v-else-if="item.review_approved" size="x-small" color="success" variant="tonal" label prepend-icon="mdi-lock-check-outline" class="font-weight-medium text-no-wrap">
                معتمد ومقفل
              </v-chip>
              <v-chip v-else size="x-small" :color="item.review_done ? 'success' : 'deep-orange-darken-2'" variant="tonal" label class="font-weight-medium text-no-wrap">
                <span :style="!item.review_done ? 'color: #111827;' : ''">{{ item.review_done ? 'جاهز للاعتماد' : `بحاجة تدقيق (${Math.max(item.needs_review_count || 0, item.blank_unreviewed_count || 0)})` }}</span>
              </v-chip>
            </template>
            <template v-else-if="key === 'actions_col'">
              <div class="d-flex align-center justify-center gap-1">
                <custom-btn
                  type="show"
                  variant="tonal"
                  :color="item.needs_review_count > 0 || (item.blank_unreviewed_count || 0) > 0 ? 'deep-orange-darken-2' : 'primary'"
                  :text_color="item.needs_review_count > 0 || (item.blank_unreviewed_count || 0) > 0 ? '#111827' : ''"
                  :label="item.needs_review_count > 0 || (item.blank_unreviewed_count || 0) > 0 ? 'تدقيق' : 'عرض'"
                  icon="mdi-eye-outline"
                  :click="() => openEnvelope(item)"
                />
                <custom-btn
                  v-if="item.can_approve_review"
                  type="ok"
                  variant="flat"
                  color="success"
                  label="اعتماد"
                  icon="mdi-check-circle-outline"
                  :click="() => openEnvConfirm(item)"
                />
              </div>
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
    <confirm-dialog
      v-model="envConfirmOpen"
      type="success"
      color="success"
      icon="check-circle-outline"
      title="تأكيد اعتماد تدقيق المظروف"
      :message="`هل تؤكد اعتماد تدقيق المظروف (${confirmEnvTarget?.envelope_code || ''})؟ بعد الاعتماد سيتم قفل جميع أوراقه نهائياً ضد التعديل.`"
      text_right="تأكيد الاعتماد"
      text_left="إلغاء"
      @confirm="executeApproveEnvelope"
    />
    <confirm-dialog
      v-model="centerConfirmOpen"
      type="success"
      color="success"
      icon="check-decagram-outline"
      title="تأكيد اعتماد المركز بالكامل للرصد"
      :message="`هل تؤكد اعتماد مركز (${centerApprovalTarget?.center_name || ''}) بالكامل (${centerApprovalTarget?.total_count || 0} مظروف) وإحالة درجاته إلى شاشة كشف الدرجات والرصد؟`"
      text_right="اعتماد المركز للرصد"
      text_left="إلغاء"
      @confirm="executeApproveCenter"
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
const showSnack = (type, payload) => {
  const gp = instance?.appContext?.config?.globalProperties
  if (gp?.$snack) gp.$snack(type, payload)
  else gp?.$alert?.(type, payload)
}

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
const envConfirmOpen = ref(false)
const confirmEnvTarget = ref(null)
const centerConfirmOpen = ref(false)

const headers = [
  { title: 'المظروف', key: 'envelope_code', sortable: false, width: '165px' },
  { title: 'المحافظة / المديرية', key: 'location', sortable: false, width: '145px' },
  { title: 'المركز الامتحاني', key: 'center_name', sortable: false, width: '210px' },
  { title: 'بحاجة مراجعة', key: 'needs_review_count', sortable: false, align: 'center', width: '105px' },
  { title: 'مدقّقة', key: 'reviewed_count', sortable: false, align: 'center', width: '85px' },
  { title: 'مكتملة', key: 'completed_count', sortable: false, align: 'center', width: '85px' },
  { title: 'سجلات التدقيق', key: 'audit_logs_count', sortable: false, align: 'center', width: '105px' },
  { title: 'الحالة', key: 'review_state', sortable: false, align: 'center', width: '145px' },
  { title: 'إجراء', key: 'actions_col', sortable: false, align: 'center', width: '185px' },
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
    if (statusFilter.value === 'needs_review' && !(r.needs_review_count > 0 || (r.blank_unreviewed_count || 0) > 0)) return false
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
  if (Object.prototype.hasOwnProperty.call(q, 'search')) search.value = String(q.search || '')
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
const resetAllFilters = async () => { filterGov.value = 'all'; filterDir.value = 'all'; filterCenter.value = 'all'; selectedExamId.value = null; statusFilter.value = 'all'; rows.value = []; summary.value = {}; await fetchScope() }
const centerApprovalTarget = computed(() => {
  const cidSet = new Set(rows.value.map((r) => r.center_id).filter(Boolean))
  if (cidSet.size !== 1) return null
  const cid = [...cidSet][0]
  const cRows = rows.value.filter((r) => r.center_id === cid)
  const approved = cRows.filter((r) => r.review_approved).length
  const allForGb = cRows.every((r) => r.center_review_approved)
  return { center_id: cid, center_name: cRows[0]?.center_name || '', approved_count: approved, total_count: cRows.length, ready: cRows.length > 0 && approved === cRows.length && !allForGb, allApprovedForGradebook: allForGb }
})
const openEnvConfirm = (env) => { confirmEnvTarget.value = env; envConfirmOpen.value = true }
const openCenterConfirm = () => { if (centerApprovalTarget.value?.ready) centerConfirmOpen.value = true }
const executeApproveEnvelope = async () => {
  const env = confirmEnvTarget.value; envConfirmOpen.value = false
  if (!env?.id) return
  try {
    const resp = await api.post('/api/omr/archive-review/approve-envelope/', { envelope_id: env.id })
    showSnack('success', { message: resp.data?.message || 'تم اعتماد تدقيق المظروف.' })
    await loadEnvelopes()
  } catch (err) { showAlert('errorData', { message: err?.response?.data?.message || 'تعذر اعتماد تدقيق المظروف.' }) }
}
const executeApproveCenter = async () => {
  const tgt = centerApprovalTarget.value; centerConfirmOpen.value = false
  if (!tgt?.center_id || !selectedExamId.value) return
  try {
    const resp = await api.post('/api/omr/archive-review/approve-center/', { exam_id: selectedExamId.value, center_id: tgt.center_id })
    showSnack('success', { message: resp.data?.message || 'تم اعتماد المركز للرصد.' })
    await loadEnvelopes()
  } catch (err) { showAlert('errorData', { message: err?.response?.data?.message || 'تعذر اعتماد المركز للرصد.' }) }
}
const openEnvelope = (env) => { activeEnvelope.value = env; sheetsDialog.value = true }

onMounted(fetchScope)
</script>
