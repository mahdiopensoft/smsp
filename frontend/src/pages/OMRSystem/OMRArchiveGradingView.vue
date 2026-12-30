<template>
  <div dir="rtl">
    <filter-fields label="خيارات التصفية والبحث المتقدم" class="main-card border-0 pa-5 rounded-2xl mb-6">
      <v-row dense class="align-center">
        <auto-list v-model="filterGov" name="ExamHubGovernorate" :objects="govObjects" label="المحافظة" cols="2" :add="false" :loading="loadingScope" @update:model-value="onGovChange" />
        <auto-list v-model="filterDir" name="ExamHubDirectorate" :objects="dirObjects" label="المديرية" cols="2" :add="false" :loading="loadingScope" @update:model-value="onDirChange" />
        <auto-list v-model="filterCenter" name="ExamHubCenter" :objects="centerObjects" label="المركز الامتحاني" cols="3" :add="false" :loading="loadingScope" @update:model-value="onCenterChange" />
        <auto-list v-model="selectedExamId" name="ExamHubModel" icon="file-document-outline" :objects="examObjects" label="الاختبار الجاهز *" cols="3" :add="false" :loading="loadingScope" @update:model-value="onExamSelected" />
        <v-col cols="auto" class="d-flex align-center gap-2">
          <custom-btn type="filter" label="فلترة" color="primary" class="font-weight-bold mb-6" :click="refreshAll" />
          <custom-btn icon="filter-off" label="الغاء فلترة" variant="tonal" color="error" class="font-weight-bold mb-6" :click="resetAllFilters" />
          <custom-btn icon="mdi-compare-horizontal" variant="tonal" color="secondary" label="مقارنة" class="mb-6" :click="() => (compareDialog = true)" />
        </v-col>
      </v-row>
    </filter-fields>

    <v-alert v-if="!loadingScope && !hasAnyReady" type="info" variant="tonal" density="compact" class="mb-4">
      لا توجد اختبارات تحتوي مظاريف مغلق سحبها بعد. أغلق سحب مظروف واحد على الأقل من «مركز السحب والأرشفة» لتظهر المحافظات والمراكز والاختبارات هنا.
    </v-alert>

    <template v-if="selectedExamId">
      <ArchiveStatsStrip :cards="statCards" :loading="loadingEnvelopes" :selected-key="statusFilter" class="mb-4" @select="onStatSelect" />

      <div class="main-card border-0 rounded-2xl pa-4 mb-3">
        <div class="d-flex align-center justify-space-between flex-wrap gap-3">
          <div class="d-flex align-center gap-2 flex-wrap">
            <v-chip v-if="statusFilter !== 'all'" size="small" color="primary" variant="tonal" closable @click:close="statusFilter = 'all'">
              تصفية: {{ activeFilterLabel }}
            </v-chip>
            <ActiveGradingJobsStrip ref="jobsStripRef" :exam-id="selectedExamId" @open-job="(id) => openJobMonitor(id, null)" />
            <v-btn
              v-if="centerApprovalTarget"
              size="small"
              :variant="centerApprovalTarget.ready ? 'flat' : 'tonal'"
              :color="centerApprovalTarget.ready ? 'success' : 'secondary'"
              :disabled="!centerApprovalTarget.ready"
              prepend-icon="mdi-check-decagram-outline"
              @click="openCenterApproval"
            >
              {{ centerApprovalTarget.ready ? `اعتماد المركز للتدقيق (${centerApprovalTarget.approved_count}/${centerApprovalTarget.total_count})` : `اعتماد المظاريف أولاً (${centerApprovalTarget.approved_count}/${centerApprovalTarget.total_count})` }}
            </v-btn>
          </div>

          <div class="d-flex align-center gap-2 flex-wrap">
            <custom-btn v-if="selectableIds.length > 0" type="show" variant="tonal" color="secondary" :label="allSelected ? 'إلغاء التحديد' : `تحديد الجاهزة (${selectableIds.length})`" icon="mdi-select-all" :click="toggleSelectAll" />
            <custom-btn
              type="add"
              color="primary"
              :label="selectedIds.length > 0 ? `إعداد وبدء التصحيح (${selectedIds.length})` : 'إعداد وبدء التصحيح الآلي'"
              icon="mdi-play-circle-outline"
              :disabled="readyRows.length === 0 && selectedIds.length === 0"
              :click="openSetupDialog"
            />
          </div>
        </div>
      </div>

      <div class="main-card border-0 rounded-2xl overflow-hidden">
        <custom-data-table
          :headers="tableHeaders" :items="tableItems" :getData="onTableQuery" :customLoading="loadingEnvelopes"
          :pagination="true" :numbering="false" :search="true" :hasFilter="false" :log="false" :restore="false"
          :showSelect="false" :hasInfo="false" :ExportToExcel="false" :actions="true" :editItem="false"
          :actionList="getRowActions" class="bg-transparent"
        >
          <template #item-slot="{ item, key }">
            <template v-if="key === 'pick'">
              <v-checkbox-btn
                :model-value="selectedIds.includes(item.id)"
                :disabled="isGradingApproved(item.status) || (item.status === 'graded' && item.failed_count === 0)"
                color="primary"
                density="compact"
                @update:model-value="(val) => toggleRow(item.id, val)"
              />
            </template>
            <template v-else-if="key === 'envelope_code'">
              <div class="font-mono font-weight-medium text-primary">{{ item.envelope_code }}</div>
              <div class="text-caption text-medium-emphasis">{{ item.school_name || '—' }}</div>
            </template>
            <template v-else-if="key === 'location'">
              <div class="text-caption">{{ item.governorate_name }}</div>
              <div class="text-caption text-medium-emphasis">{{ item.directorate_name }}</div>
            </template>
            <template v-else-if="key === 'center_name'"><span class="text-caption font-weight-medium">{{ item.center_name }}</span></template>
            <template v-else-if="key === 'expected_sheets'"><span class="font-mono text-caption">{{ item.expected_sheets }}</span></template>
            <template v-else-if="key === 'archived_pending'">
              <v-chip v-if="item.archived_pending > 0" size="x-small" color="info" variant="tonal" class="font-mono font-weight-medium">{{ item.archived_pending }}</v-chip>
              <span v-else class="text-disabled font-mono">0</span>
            </template>
            <template v-else-if="key === 'counts'">
              <span class="font-mono text-caption">
                <span class="text-success font-weight-medium">{{ item.completed_count }}</span>
                <span class="text-disabled mx-1">/</span>
                <span class="text-warning font-weight-medium">{{ item.needs_review_count }}</span>
                <span class="text-disabled mx-1">/</span>
                <span :class="item.failed_count > 0 ? 'text-error font-weight-medium' : 'text-disabled'">{{ item.failed_count }}</span>
              </span>
            </template>
            <template v-else-if="key === 'status_col'">
              <v-chip size="x-small" :color="envColor(item.status)" variant="tonal" class="font-weight-medium text-no-wrap">{{ item.status_label }}</v-chip>
            </template>
          </template>
        </custom-data-table>
      </div>
    </template>

    <GradingJobMonitorDialog
      v-model="jobMonitorOpen"
      :exam-id="selectedExamId"
      :exam-title="selectedExamTitle"
      :selected-ids="selectedIds"
      :ready-rows="readyRows"
      :job-id="activeJobId"
      :initial-job="activeJobObj"
      @started="onJobStarted"
      @updated="onJobUpdated"
    />
    <EnvelopeResultsDialog v-model="resultsDialog" :envelope="activeEnvelope" :initial-status="resultsInitialStatus" @request-approve="openEnvelopeApproval" />
    <GradingApprovalDialog v-model="approvalOpen" :mode="approvalMode" :exam-id="selectedExamId" :envelope="approvalEnvelope" :center-meta="approvalCenter" @approved="onApprovalDone" />
    <CompareModesDialog v-model="compareDialog" :exam-id="selectedExamId" />
    <confirm-dialog
      v-model="regradeConfirmOpen"
      type="warning"
      color="warning"
      icon="alert-outline"
      title="تأكيد إعادة التصحيح الآلي"
      :message="`هل تريد إعادة تصحيح جميع أوراق المظروف (${regradeTarget?.envelope_code || ''}) من الأرشيف وتحديث نتائجها فعلياً عبر محرك الذكاء الاصطناعي؟`"
      text_right="إعادة التصحيح"
      text_left="إلغاء"
      @confirm="executeRegrade"
    />
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted, getCurrentInstance } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import api from '@/services/omr/client.js'
import ArchiveStatsStrip from './scan_archive/ArchiveStatsStrip.vue'
import ActiveGradingJobsStrip from './archive_grading/ActiveGradingJobsStrip.vue'
import GradingJobMonitorDialog from './archive_grading/GradingJobMonitorDialog.vue'
import EnvelopeResultsDialog from './archive_grading/EnvelopeResultsDialog.vue'
import GradingApprovalDialog from './archive_grading/GradingApprovalDialog.vue'
import CompareModesDialog from './archive_grading/CompareModesDialog.vue'

const route = useRoute()
const router = useRouter()
const instance = getCurrentInstance()
const showAlert = (type, payload) => instance?.appContext?.config?.globalProperties?.$alert?.(type, payload)

const loadingScope = ref(false); const loadingEnvelopes = ref(false); const hasAnyReady = ref(false)
const exams = ref([]); const selectedExamId = ref(null)
const filterGov = ref('all'); const filterDir = ref('all'); const filterCenter = ref('all')
const filterMeta = ref({ governorates: [], directorates: [], centers: [] })
const rows = ref([]); const summary = ref({}); const statusFilter = ref('all'); const selectedIds = ref([])
const search = ref(''); const page = ref(1); const pageSize = ref(10)
const resultsDialog = ref(false); const compareDialog = ref(false); const approvalOpen = ref(false)
const approvalMode = ref('envelope'); const approvalEnvelope = ref(null); const approvalCenter = ref(null)
const activeEnvelope = ref(null); const resultsInitialStatus = ref('all')
const regradeConfirmOpen = ref(false); const regradeTarget = ref(null)
const jobsStripRef = ref(null); const jobMonitorOpen = ref(false); const activeJobId = ref(null); const activeJobObj = ref(null)

const tableHeaders = [
  { title: '', key: 'pick', sortable: false, align: 'center', width: '48px' },
  { title: 'المظروف', key: 'envelope_code', sortable: false, width: '165px' },
  { title: 'المحافظة / المديرية', key: 'location', sortable: false, width: '145px' },
  { title: 'المركز الامتحاني', key: 'center_name', sortable: false, width: '215px' },
  { title: 'المستلم', key: 'expected_sheets', sortable: false, align: 'center', width: '85px' },
  { title: 'بانتظار', key: 'archived_pending', sortable: false, align: 'center', width: '85px' },
  { title: 'مكتمل / مراجعة / فشل', key: 'counts', sortable: false, align: 'center', width: '175px' },
  { title: 'الحالة', key: 'status_col', sortable: false, align: 'center', width: '130px' },
]

const examObjects = computed(() => exams.value.map((e) => ({ value: e.id, title: `${e.title}${e.subject_name ? ` — ${e.subject_name}` : ''} (${e.ready_envelopes} جاهز)` })))
const selectedExamTitle = computed(() => exams.value.find((e) => Number(e.id) === Number(selectedExamId.value))?.title || '')
const govObjects = computed(() => [{ value: 'all', title: 'كل المحافظات' }, ...(filterMeta.value.governorates || []).map((g) => ({ value: g.id, title: g.name }))])
const dirObjects = computed(() => [{ value: 'all', title: 'كل المديريات' }, ...(filterMeta.value.directorates || []).map((d) => ({ value: d.id, title: d.name }))])
const centerObjects = computed(() => [{ value: 'all', title: 'كل المراكز' }, ...(filterMeta.value.centers || []).map((c) => ({ value: c.id, title: c.name }))])
const statCards = computed(() => [
  { key: 'all', title: 'المظاريف المسحوبة', count: summary.value.total_envelopes || 0, icon: 'mdi-package-variant-closed', color: '#1976D2' },
  { key: 'scanned', title: 'جاهزة للتصحيح', count: summary.value.ready_envelopes || 0, icon: 'mdi-clock-check-outline', color: '#0288D1' },
  { key: 'pending_sheets', title: 'أوراق بانتظار التصحيح', count: summary.value.pending_sheets || 0, icon: 'mdi-file-document-outline', color: '#7C3AED' },
  { key: 'graded', title: 'أوراق مكتملة', count: summary.value.graded_sheets || 0, icon: 'mdi-check-decagram-outline', color: '#2E7D32' },
  { key: 'needs_review', title: 'تحتاج مراجعة', count: summary.value.needs_review_sheets || 0, icon: 'mdi-account-search-outline', color: (summary.value.needs_review_sheets || 0) > 0 ? '#ED6C02' : '#64748B' },
  { key: 'failed', title: 'فشل / يحتاج إعادة', count: summary.value.failed_sheets || 0, icon: 'mdi-alert-circle-outline', color: (summary.value.failed_sheets || 0) > 0 ? '#DC2626' : '#64748B' },
  { key: 'grading_approved', title: 'معتمد للتدقيق', count: summary.value.approved_envelopes || 0, icon: 'mdi-shield-check-outline', color: '#059669' },
])
const activeFilterLabel = computed(() => statCards.value.find((c) => c.key === statusFilter.value)?.title || '')
const onStatSelect = (card) => { statusFilter.value = card.key === statusFilter.value ? 'all' : card.key }

const visibleRows = computed(() => {
  const q = (search.value || '').trim().toLowerCase()
  return rows.value.filter((r) => {
    if (statusFilter.value === 'scanned' && r.status !== 'scanned') return false
    if (statusFilter.value === 'pending_sheets' && !((r.archived_pending || 0) > 0)) return false
    if (statusFilter.value === 'graded' && !((r.completed_count || 0) > 0)) return false
    if (statusFilter.value === 'needs_review' && !((r.needs_review_count || 0) > 0)) return false
    if (statusFilter.value === 'failed' && !((r.failed_count || 0) > 0)) return false
    if (statusFilter.value === 'grading_approved' && !isGradingApproved(r.status)) return false
    if (!q) return true
    return [r.envelope_code, r.center_name, r.directorate_name, r.governorate_name].some((v) => String(v || '').toLowerCase().includes(q))
  })
})
const isGradingApproved = (st) => st === 'grading_approved' || st === 'review_approved'
const readyRows = computed(() => visibleRows.value.filter((r) => !isGradingApproved(r.status) && !(r.status === 'graded' && r.failed_count === 0)))
const selectableIds = computed(() => readyRows.value.map((r) => r.id))
const allSelected = computed(() => selectableIds.value.length > 0 && selectableIds.value.every((id) => selectedIds.value.includes(id)))
const toggleRow = (id, checked) => { selectedIds.value = checked ? Array.from(new Set([...selectedIds.value, id])) : selectedIds.value.filter((x) => x !== id) }
const toggleSelectAll = () => { selectedIds.value = allSelected.value ? [] : [...selectableIds.value] }
const envColor = (st) => (isGradingApproved(st) ? 'teal-darken-2' : st === 'graded' ? 'success' : st === 'grading' ? 'warning' : 'info')

const tableItems = computed(() => {
  const all = visibleRows.value; const total = all.length
  const numPages = Math.max(1, Math.ceil(total / pageSize.value))
  const curPage = Math.min(Math.max(1, page.value), numPages)
  return { results: all.slice((curPage - 1) * pageSize.value, curPage * pageSize.value), pagination: { count: total, total, num_pages: numPages, current_page: curPage, page_size: pageSize.value } }
})
const onTableQuery = async (req) => {
  const q = req?.params || req || {}
  if (Object.prototype.hasOwnProperty.call(q, 'search')) search.value = String(q.search || '')
  if (q.page_size) pageSize.value = Number(q.page_size) || 10
  if (q.page) page.value = Number(q.page) || 1
  return tableItems.value
}
watch([statusFilter, search], () => { page.value = 1 })

const centerApprovalTarget = computed(() => {
  const cidSet = new Set(rows.value.map((r) => r.center_id).filter(Boolean))
  if (cidSet.size !== 1) return null
  const cid = [...cidSet][0]
  const cRows = rows.value.filter((r) => r.center_id === cid)
  const approved = cRows.filter((r) => isGradingApproved(r.status)).length
  if (approved >= cRows.length) return null
  return { center_id: cid, center_name: cRows[0]?.center_name || '', approved_count: approved, total_count: cRows.length, ready: approved === cRows.length && cRows.every((r) => r.status === 'graded' || isGradingApproved(r.status)) }
})

const getRowActions = (row) => {
  const acts = [{ title_ar: 'عرض نتائج الأوراق', title_en: 'View Sheet Results', click: () => openResults(row, 'all') }]
  if (row.status === 'graded' && row.can_approve_grading) {
    acts.push({ title_ar: 'اعتماد التصحيح للتدقيق', title_en: 'Approve Grading', click: () => openEnvelopeApproval(row) })
  }
  if (row.archived_pending > 0 || row.failed_count > 0) {
    acts.push({ title_ar: 'إعداد وتصحيح المظروف', title_en: 'Setup & Grade Envelope', click: () => { selectedIds.value = [row.id]; openSetupDialog() } })
  } else if (!isGradingApproved(row.status) && (row.status === 'graded' || row.completed_count > 0 || row.needs_review_count > 0)) {
    acts.push({ title_ar: 'إعادة التصحيح بالكامل', title_en: 'Regrade Envelope', click: () => confirmRegrade(row) })
  }
  return acts
}

const clearDialogJobState = () => { activeJobId.value = null; activeJobObj.value = null; jobMonitorOpen.value = false }
const syncExamQuery = (id) => {
  const q = { ...route.query }
  if (id) q.exam = String(id)
  else delete q.exam
  router.replace({ query: q }).catch(() => {})
}
const fetchScopeOptions = async () => {
  loadingScope.value = true
  try {
    const params = {}
    if (filterGov.value && filterGov.value !== 'all') params.governorate_id = filterGov.value
    if (filterDir.value && filterDir.value !== 'all') params.directorate_id = filterDir.value
    if (filterCenter.value && filterCenter.value !== 'all') params.center_id = filterCenter.value
    const resp = await api.get('/api/omr/archive-grading/scope-options/', { params })
    hasAnyReady.value = Boolean(resp.data?.has_any_ready)
    filterMeta.value = { governorates: resp.data?.governorates || [], directorates: resp.data?.directorates || [], centers: resp.data?.centers || [] }
    exams.value = resp.data?.exams || []
  } catch (err) { showAlert('errorData', { message: err?.response?.data?.message || 'تعذر جلب خيارات التصفية.' }) } finally { loadingScope.value = false }
}
const onExamSelected = async (id) => { clearDialogJobState(); selectedIds.value = []; syncExamQuery(id); await loadEnvelopes() }
const onGovChange = async () => { clearDialogJobState(); filterDir.value = 'all'; filterCenter.value = 'all'; selectedExamId.value = null; syncExamQuery(null); rows.value = []; summary.value = {}; selectedIds.value = []; await fetchScopeOptions() }
const onDirChange = async () => { clearDialogJobState(); filterCenter.value = 'all'; selectedExamId.value = null; syncExamQuery(null); rows.value = []; summary.value = {}; selectedIds.value = []; await fetchScopeOptions() }
const onCenterChange = async () => { clearDialogJobState(); selectedExamId.value = null; syncExamQuery(null); rows.value = []; summary.value = {}; selectedIds.value = []; await fetchScopeOptions() }
const refreshAll = async () => { await fetchScopeOptions(); if (selectedExamId.value) await loadEnvelopes() }
const resetAllFilters = async () => { clearDialogJobState(); filterGov.value = 'all'; filterDir.value = 'all'; filterCenter.value = 'all'; selectedExamId.value = null; syncExamQuery(null); statusFilter.value = 'all'; rows.value = []; summary.value = {}; selectedIds.value = []; await fetchScopeOptions() }

const loadEnvelopes = async () => {
  if (!selectedExamId.value) { rows.value = []; summary.value = {}; return }
  loadingEnvelopes.value = true
  try {
    const params = { exam_id: selectedExamId.value }
    if (filterGov.value && filterGov.value !== 'all') params.governorate_id = filterGov.value
    if (filterDir.value && filterDir.value !== 'all') params.directorate_id = filterDir.value
    if (filterCenter.value && filterCenter.value !== 'all') params.center_id = filterCenter.value
    const resp = await api.get('/api/omr/archive-grading/envelopes/', { params })
    rows.value = resp.data?.results || []; summary.value = resp.data?.summary || {}
    selectedIds.value = selectedIds.value.filter((id) => rows.value.some((r) => r.id === id))
  } catch (err) { showAlert('errorData', { message: err?.response?.data?.message || 'تعذر جلب المظاريف الجاهزة.' }) } finally { loadingEnvelopes.value = false }
}

const openSetupDialog = () => { activeJobId.value = null; activeJobObj.value = null; jobMonitorOpen.value = true }
const openJobMonitor = (id, jobObj = null) => { activeJobId.value = id; activeJobObj.value = jobObj; jobMonitorOpen.value = true }
const onJobStarted = (created) => { activeJobId.value = created?.id || null; activeJobObj.value = created || null; selectedIds.value = []; jobsStripRef.value?.reload?.() }
const onJobUpdated = async () => { await loadEnvelopes(); jobsStripRef.value?.reload?.() }

const startSingleRegrade = async (row) => {
  if (!selectedExamId.value || !row?.id) return
  try {
    const resp = await api.post('/api/omr/grading-jobs/submit/', {
      exam_id: selectedExamId.value, job_scope: 'single_envelope', envelope_ids: [row.id],
      dpi: 220, force_regrade: true, engine_mode: 'dual', parallel_workers: 1,
    })
    const createdJob = resp.data?.job
    if (createdJob?.id) { openJobMonitor(createdJob.id, createdJob); jobsStripRef.value?.reload?.() }
  } catch (err) {
    const existing = err?.response?.data?.existing_job
    if (err?.response?.status === 409 && existing?.id) openJobMonitor(existing.id, existing)
    showAlert('errorData', { message: err?.response?.data?.message || 'تعذر بدء إعادة التصحيح الآلي.' })
  }
}

const confirmRegrade = (row) => { regradeTarget.value = row; regradeConfirmOpen.value = true }
const executeRegrade = async () => { const row = regradeTarget.value; regradeConfirmOpen.value = false; if (row?.id) await startSingleRegrade(row) }
const openResults = (row, initStatus = 'all') => { activeEnvelope.value = row; resultsInitialStatus.value = initStatus; resultsDialog.value = true }
const openEnvelopeApproval = (row) => { approvalMode.value = 'envelope'; approvalEnvelope.value = row; approvalCenter.value = null; approvalOpen.value = true }
const openCenterApproval = () => { if (!centerApprovalTarget.value) return; approvalMode.value = 'center'; approvalEnvelope.value = null; approvalCenter.value = centerApprovalTarget.value; approvalOpen.value = true }
const onApprovalDone = async () => { resultsDialog.value = false; await loadEnvelopes(); await fetchScopeOptions() }

onMounted(async () => {
  await fetchScopeOptions()
  const qExam = Number(route.query.exam || route.query.exam_id || 0)
  if (qExam && exams.value.some((e) => Number(e.id) === qExam)) { selectedExamId.value = qExam; await loadEnvelopes() }
  else {
    try {
      const resp = await api.get('/api/omr/grading-jobs/', { params: { active_only: '1', limit: 1 } })
      const active = resp.data?.results?.[0]
      if (active?.exam_id && exams.value.some((e) => Number(e.id) === Number(active.exam_id))) {
        selectedExamId.value = active.exam_id; syncExamQuery(active.exam_id); await loadEnvelopes()
      }
    } catch (err) { console.warn('Failed checking active grading job:', err) }
  }
})
</script>
