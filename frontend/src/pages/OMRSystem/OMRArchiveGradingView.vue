<template>
  <div class="pa-4 pa-md-6" dir="rtl">
    <!-- الترويسة والفلاتر الثابتة (لا تقفز أبداً أثناء التحميل أو الاختيار) -->
    <div class="rounded-2xl border bg-surface pa-4 mb-4 elevation-1">
      <div class="d-flex align-center justify-space-between flex-wrap gap-2 mb-3">
        <span class="text-subtitle-2 font-weight-bold text-high-emphasis">التصحيح الآلي من الأرشيف</span>
        <div class="d-flex align-center gap-2">
          <v-btn prepend-icon="mdi-compare-horizontal" variant="tonal" color="primary" size="small" class="font-weight-medium" @click="compareDialog = true">
            مقارنة الأوضاع (تجريبي)
          </v-btn>
          <custom-btn icon="mdi-refresh" variant="tonal" label="تحديث" :loading="loadingEnvelopes || loadingScope" :click="refreshAll" />
        </div>
      </div>
      <filter-fields label="تصفية المظاريف الجاهزة للتصحيح الآلي من الأرشيف">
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
            <auto-list v-model="selectedExamId" name="ExamHubModel" icon="file-document-outline" :objects="examObjects" label="4. الاختبار الجاهز *" cols="12" :add="false" :hide-details="true" :loading="loadingScope" @update:model-value="loadEnvelopes" />
          </v-col>
        </v-row>
      </filter-fields>

      <v-alert v-if="!loadingScope && !hasAnyReady" type="info" variant="tonal" density="compact" class="mt-3">
        لا توجد اختبارات تحتوي مظاريف مغلق سحبها بعد. أغلق سحب مظروف واحد على الأقل من «مركز السحب والأرشفة» لتظهر المحافظات والمراكز والاختبارات هنا.
      </v-alert>
    </div>

    <!-- شريط الإحصائيات + جدول المظاريف الجاهزة (أسفل الفلاتر لمنع القفز) -->
    <template v-if="selectedExamId">
      <ArchiveStatsStrip
        :cards="statCards"
        :loading="loadingEnvelopes"
        :selected-key="statusFilter"
        class="mb-4"
        @select="onStatSelect"
      />
      <div class="rounded-2xl border bg-surface pa-4 pa-md-5 elevation-1">
      <div class="d-flex align-center justify-space-between flex-wrap gap-3 mb-3">
        <div class="d-flex align-center gap-2 flex-wrap">
          <v-chip v-if="statusFilter !== 'all'" size="small" color="primary" variant="tonal" closable @click:close="statusFilter = 'all'">
            تصفية: {{ activeFilterLabel }}
          </v-chip>
          <v-btn
            v-if="['graded', 'needs_review', 'failed'].includes(statusFilter) && visibleRows.length === 1"
            size="small"
            variant="tonal"
            color="info"
            prepend-icon="mdi-eye-outline"
            @click="openResults(visibleRows[0], statusFilter === 'graded' ? 'completed' : statusFilter)"
          >
            عرض الأوراق ({{ activeStatCount }})
          </v-btn>
          <span class="text-body-2 font-weight-medium">
            المحدد للتصحيح: <strong class="font-mono text-primary">{{ selectedIds.length }}</strong> مظروف
            (<strong class="font-mono">{{ selectedPendingSheets }}</strong> ورقة بانتظار التصحيح)
          </span>
        </div>

        <div class="d-flex align-center gap-2 flex-wrap">
          <v-btn
            v-if="centerApprovalTarget"
            size="small"
            :variant="centerApprovalTarget.ready ? 'flat' : 'tonal'"
            :color="centerApprovalTarget.ready ? 'success' : 'secondary'"
            :disabled="!centerApprovalTarget.ready"
            :title="centerApprovalTarget.ready ? 'تأكيد اعتماد المركز بالكامل' : 'يجب اعتماد جميع مظاريف المركز أولاً قبل اعتماد المركز'"
            prepend-icon="mdi-check-decagram-outline"
            @click="openCenterApproval"
          >
            {{ centerApprovalTarget.ready ? `اعتماد المركز للتدقيق (${centerApprovalTarget.approved_count}/${centerApprovalTarget.total_count})` : `اعتماد المظاريف أولاً (${centerApprovalTarget.approved_count}/${centerApprovalTarget.total_count})` }}
          </v-btn>
          <v-select
            v-model="engineMode"
            :items="engineModeOptions"
            item-title="title"
            item-value="value"
            label="وضع التحليل"
            variant="outlined"
            density="compact"
            hide-details
            style="width: 210px;"
          />
          <v-select v-model="scanDpi" :items="[150, 200, 220, 300]" label="DPI" variant="outlined" density="compact" hide-details style="width: 96px;" />
          <v-btn prepend-icon="mdi-select-all" variant="tonal" color="secondary" density="comfortable" :disabled="selectableIds.length === 0" @click="toggleSelectAll">
            {{ allSelected ? 'إلغاء تحديد الكل' : 'تحديد الجاهزة كلها' }}
          </v-btn>
          <v-btn prepend-icon="mdi-play-circle-outline" variant="flat" color="primary" density="comfortable" class="px-5" :disabled="selectedIds.length === 0 || grading" :loading="grading" @click="startGrading(selectedIds)">
            بدء التصحيح الآلي من الأرشيف
          </v-btn>
        </div>
      </div>

      <div v-if="loadingEnvelopes" class="py-3">
        <v-skeleton-loader type="table-heading, table-row@5" class="rounded-lg border" />
      </div>

      <v-alert v-else-if="visibleRows.length === 0" type="info" variant="tonal" density="compact">
        لا توجد مظاريف مطابقة للفلاتر الحالية.
      </v-alert>

      <v-table v-else density="compact" hover class="border rounded-lg">
        <thead>
          <tr class="bg-grey-lighten-4">
            <th style="width: 44px;" class="text-center">#</th>
            <th>المظروف</th>
            <th>المحافظة / المديرية</th>
            <th>المركز الامتحاني</th>
            <th class="text-center">المستلم</th>
            <th class="text-center">بانتظار التصحيح</th>
            <th class="text-center">مكتمل / مراجعة / فشل</th>
            <th class="text-center">الحالة</th>
            <th class="text-center">إجراءات</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="row in visibleRows" :key="row.id">
            <td class="text-center">
              <v-checkbox-btn
                :model-value="selectedIds.includes(row.id)"
                :disabled="row.status === 'grading_approved' || (row.status === 'graded' && row.failed_count === 0)"
                color="primary"
                density="compact"
                @update:model-value="(val) => toggleRow(row.id, val)"
              />
            </td>
            <td>
              <div class="font-mono font-weight-medium text-primary">{{ row.envelope_code }}</div>
              <div class="text-caption text-medium-emphasis">{{ row.school_name || '—' }}</div>
            </td>
            <td class="text-caption">
              <div>{{ row.governorate_name }}</div>
              <div class="text-medium-emphasis">{{ row.directorate_name }}</div>
            </td>
            <td class="text-caption font-weight-medium">{{ row.center_name }}</td>
            <td class="text-center font-mono">{{ row.expected_sheets }}</td>
            <td class="text-center font-mono">
              <v-chip v-if="row.archived_pending > 0" size="x-small" color="info" variant="tonal" class="font-weight-medium">
                {{ row.archived_pending }}
              </v-chip>
              <span v-else class="text-disabled">0</span>
            </td>
            <td class="text-center font-mono text-caption">
              <span class="text-success font-weight-medium">{{ row.completed_count }}</span>
              <span class="text-disabled mx-1">/</span>
              <span class="text-warning font-weight-medium">{{ row.needs_review_count }}</span>
              <span class="text-disabled mx-1">/</span>
              <span :class="row.failed_count > 0 ? 'text-error font-weight-medium' : 'text-disabled'">{{ row.failed_count }}</span>
            </td>
            <td class="text-center">
              <v-chip size="x-small" :color="envColor(row.status)" variant="tonal" class="font-weight-medium text-no-wrap">
                {{ row.status_label }}
              </v-chip>
            </td>
            <td class="text-center">
              <div class="d-flex justify-center gap-1">
                <v-btn v-if="row.status === 'graded' && row.can_approve_grading" size="x-small" variant="tonal" color="success" prepend-icon="mdi-check-decagram-outline" title="تأكيد اعتماد التصحيح للمظروف وإحالته للتدقيق" :disabled="grading" @click="openEnvelopeApproval(row)">
                  اعتماد
                </v-btn>
                <v-btn v-if="row.archived_pending > 0 || row.failed_count > 0" icon size="x-small" variant="text" color="primary" title="تصحيح هذا المظروف الآن" :disabled="grading" @click="startGrading([row.id], false)">
                  <v-icon size="18">mdi-play-circle-outline</v-icon>
                </v-btn>
                <v-btn v-else-if="row.status !== 'grading_approved' && (row.status === 'graded' || row.completed_count > 0 || row.needs_review_count > 0)" icon size="x-small" variant="text" color="warning" title="إعادة تصحيح هذا المظروف بالكامل من الأرشيف" :disabled="grading" @click="confirmRegrade(row)">
                  <v-icon size="18">mdi-refresh-circle</v-icon>
                </v-btn>
                <v-btn icon size="x-small" variant="text" color="info" title="عرض نتائج أوراق المظروف وتفاصيل الذكاء الاصطناعي" @click="openResults(row, 'all')">
                  <v-icon size="18">mdi-format-list-bulleted</v-icon>
                </v-btn>
              </div>
            </td>
          </tr>
        </tbody>
      </v-table>
      </div>
    </template>

    <GradingProgressDialog
      v-model="progressDialog"
      :exam-id="selectedExamId"
      :running="grading"
      :progress="liveProgress"
      :result="lastResult"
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
import { ref, computed, onMounted, onBeforeUnmount, getCurrentInstance } from 'vue'
import api from '@/services/omr/client.js'
import ArchiveStatsStrip from './scan_archive/ArchiveStatsStrip.vue'
import GradingProgressDialog from './archive_grading/GradingProgressDialog.vue'
import EnvelopeResultsDialog from './archive_grading/EnvelopeResultsDialog.vue'
import GradingApprovalDialog from './archive_grading/GradingApprovalDialog.vue'
import CompareModesDialog from './archive_grading/CompareModesDialog.vue'

const instance = getCurrentInstance()
const showAlert = (type, payload) => instance?.appContext?.config?.globalProperties?.$alert?.(type, payload)

const loadingScope = ref(false)
const loadingEnvelopes = ref(false)
const hasAnyReady = ref(false)
const exams = ref([])
const selectedExamId = ref(null)

const filterGov = ref('all')
const filterDir = ref('all')
const filterCenter = ref('all')
const filterMeta = ref({ governorates: [], directorates: [], centers: [] })
const rows = ref([])
const summary = ref({})
const statusFilter = ref('all')
const selectedIds = ref([])
const scanDpi = ref(220)
const engineMode = ref('dual')
const engineModeOptions = [
  { value: 'dual', title: 'مزدوج كامل (أعلى تحقّق)' },
  { value: 'cascade', title: 'تحليل هرمي ذكي (سريع)' },
  { value: 'cnn_only', title: 'النموذج الأول فقط (5 أصناف)' },
  { value: 'yolo_only', title: 'النموذج الثاني فقط (3 أصناف)' },
]

const grading = ref(false)
const progressDialog = ref(false)
const liveProgress = ref(null)
const lastResult = ref(null)
let pollTimer = null

const resultsDialog = ref(false)
const compareDialog = ref(false)
const approvalOpen = ref(false)
const approvalMode = ref('envelope')
const approvalEnvelope = ref(null)
const approvalCenter = ref(null)
const activeEnvelope = ref(null)
const resultsInitialStatus = ref('all')
const regradeConfirmOpen = ref(false)
const regradeTarget = ref(null)

const examObjects = computed(() =>
  exams.value.map((e) => ({ value: e.id, title: `${e.title}${e.subject_name ? ` — ${e.subject_name}` : ''} (${e.ready_envelopes} جاهز)` }))
)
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
const activeStatCount = computed(() => statCards.value.find((c) => c.key === statusFilter.value)?.count || 0)
const onStatSelect = (card) => { statusFilter.value = card.key === statusFilter.value ? 'all' : card.key }

const visibleRows = computed(() => {
  if (statusFilter.value === 'all' || statusFilter.value === 'pending_sheets') return statusFilter.value === 'pending_sheets' ? rows.value.filter((r) => r.archived_pending > 0) : rows.value
  if (statusFilter.value === 'scanned') return rows.value.filter((r) => r.status === 'scanned')
  if (statusFilter.value === 'graded') return rows.value.filter((r) => r.completed_count > 0)
  if (statusFilter.value === 'needs_review') return rows.value.filter((r) => r.needs_review_count > 0)
  if (statusFilter.value === 'failed') return rows.value.filter((r) => r.failed_count > 0)
  if (statusFilter.value === 'grading_approved') return rows.value.filter((r) => r.status === 'grading_approved')
  return rows.value
})
const centerApprovalTarget = computed(() => {
  const cids = Array.from(new Set(rows.value.map((r) => r.center_id).filter(Boolean)))
  if (cids.length !== 1 || !rows.value.length) return null
  const envList = rows.value
  const approvedCnt = envList.filter((r) => r.status === 'grading_approved').length
  return { center_id: cids[0], center_name: envList[0].center_name, approved_count: approvedCnt, total_count: envList.length, ready: approvedCnt === envList.length }
})
const selectableIds = computed(() => visibleRows.value.filter((r) => r.status !== 'grading_approved' && !(r.status === 'graded' && r.failed_count === 0)).map((r) => r.id))
const allSelected = computed(() => selectableIds.value.length > 0 && selectableIds.value.every((id) => selectedIds.value.includes(id)))
const selectedPendingSheets = computed(() => rows.value.filter((r) => selectedIds.value.includes(r.id)).reduce((acc, r) => acc + (r.archived_pending || 0) + (r.failed_count || 0), 0))
const toggleRow = (id, checked) => { selectedIds.value = checked ? Array.from(new Set([...selectedIds.value, id])) : selectedIds.value.filter((x) => x !== id) }
const toggleSelectAll = () => { selectedIds.value = allSelected.value ? [] : [...selectableIds.value] }
const envColor = (st) => (st === 'grading_approved' ? 'teal-darken-2' : st === 'graded' ? 'success' : st === 'grading' ? 'warning' : 'info')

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
  } catch (err) {
    showAlert('errorData', { message: err?.response?.data?.message || 'تعذر جلب خيارات التصفية.' })
  } finally {
    loadingScope.value = false
  }
}

const onGovChange = async () => { filterDir.value = 'all'; filterCenter.value = 'all'; selectedExamId.value = null; rows.value = []; summary.value = {}; selectedIds.value = []; await fetchScopeOptions() }
const onDirChange = async () => { filterCenter.value = 'all'; selectedExamId.value = null; rows.value = []; summary.value = {}; selectedIds.value = []; await fetchScopeOptions() }
const onCenterChange = async () => { selectedExamId.value = null; rows.value = []; summary.value = {}; selectedIds.value = []; await fetchScopeOptions() }
const refreshAll = async () => { await fetchScopeOptions(); if (selectedExamId.value) await loadEnvelopes() }

const loadEnvelopes = async () => {
  if (!selectedExamId.value) { rows.value = []; summary.value = {}; return }
  loadingEnvelopes.value = true
  try {
    const params = { exam_id: selectedExamId.value }
    if (filterGov.value && filterGov.value !== 'all') params.governorate_id = filterGov.value
    if (filterDir.value && filterDir.value !== 'all') params.directorate_id = filterDir.value
    if (filterCenter.value && filterCenter.value !== 'all') params.center_id = filterCenter.value
    const resp = await api.get('/api/omr/archive-grading/envelopes/', { params })
    rows.value = resp.data?.results || []
    summary.value = resp.data?.summary || {}
    selectedIds.value = selectedIds.value.filter((id) => rows.value.some((r) => r.id === id))
  } catch (err) {
    showAlert('errorData', { message: err?.response?.data?.message || 'تعذر جلب المظاريف الجاهزة.' })
  } finally {
    loadingEnvelopes.value = false
  }
}

const stopPolling = () => { if (pollTimer) { clearInterval(pollTimer); pollTimer = null } }
const pollProgress = (token) => {
  stopPolling()
  pollTimer = setInterval(async () => {
    try {
      const resp = await api.get(`/api/omr/batch-progress/${token}/`)
      liveProgress.value = resp.data || null
    } catch {
      /* Progress key may not exist yet before extraction starts */
    }
  }, 800)
}

const startGrading = async (ids, forceRegrade = false) => {
  if (!selectedExamId.value || !ids.length) return
  const token = `arch_${Date.now()}_${selectedExamId.value}`
  grading.value = true; lastResult.value = null; liveProgress.value = null; progressDialog.value = true
  pollProgress(token)
  try {
    const resp = await api.post('/api/omr/archive-grading/start/', {
      exam_id: selectedExamId.value, envelope_ids: ids, progress_token: token, dpi: scanDpi.value, force_regrade: forceRegrade, engine_mode: engineMode.value,
    })
    lastResult.value = resp.data
  } catch (err) {
    lastResult.value = err?.response?.data || { success: false, message: 'تعذر تشغيل التصحيح الآلي من الأرشيف.' }
    showAlert('errorData', { message: lastResult.value.message })
  } finally {
    stopPolling(); grading.value = false; await loadEnvelopes(); selectedIds.value = []
  }
}

const confirmRegrade = (row) => { regradeTarget.value = row; regradeConfirmOpen.value = true }
const executeRegrade = async () => {
  const row = regradeTarget.value
  regradeConfirmOpen.value = false
  if (row?.id) await startGrading([row.id], true)
}
const openResults = (row, initStatus = 'all') => { activeEnvelope.value = row; resultsInitialStatus.value = initStatus; resultsDialog.value = true }
const openEnvelopeApproval = (row) => { approvalMode.value = 'envelope'; approvalEnvelope.value = row; approvalCenter.value = null; approvalOpen.value = true }
const openCenterApproval = () => { if (!centerApprovalTarget.value) return; approvalMode.value = 'center'; approvalEnvelope.value = null; approvalCenter.value = centerApprovalTarget.value; approvalOpen.value = true }
const onApprovalDone = async () => { resultsDialog.value = false; await loadEnvelopes(); await fetchScopeOptions() }
onMounted(fetchScopeOptions)
onBeforeUnmount(stopPolling)
</script>
