<template>
  <div dir="rtl">
    <filter-fields label="خيارات التصفية والبحث المتقدم" class="main-card border-0 pa-5 rounded-2xl mb-6">
      <v-row dense class="align-center">
        <auto-list v-model="filterGov" name="ExamHubGovernorate" :objects="govObjects" label="المحافظة" cols="3" :add="false" :loading="loadingExams" @update:model-value="onGovChange" />
        <auto-list v-model="filterDir" name="ExamHubDirectorate" :objects="dirObjects" label="المديرية" cols="3" :add="false" :loading="loadingExams" @update:model-value="onDirChange" />
        <auto-list v-model="filterCenter" name="ExamHubCenter" :objects="centerObjects" label="المركز الامتحاني" cols="3" :add="false" :loading="loadingCenters" />
        <auto-list v-model="selectedExamId" name="ExamHubModel" icon="file-document-outline" :objects="examObjects" label="الاختبار *" cols="3" :add="false" :loading="loadingExams" @update:model-value="onExamChange" />
        <v-col cols="12" class="d-flex align-center gap-2 pt-1">
          <custom-btn type="filter" label="فلترة" color="primary" class="font-weight-bold" :click="applyFilters" />
          <custom-btn icon="filter-off" label="الغاء فلترة" variant="tonal" color="error" class="font-weight-bold" :click="resetFilters" />
        </v-col>
      </v-row>
    </filter-fields>

    <v-alert v-if="!loadingExams && exams.length === 0" type="info" variant="tonal" density="compact" class="mb-4 rounded-lg">
      <div class="d-flex align-center justify-space-between flex-wrap gap-2">
        <span>لا توجد اختبارات أو مراكز معتمدة بالكامل للرصد بعد — لا يظهر أي اختبار هنا إلا بعد اعتماد أوراق ومظاريف المركز ثم «اعتماد المركز للرصد» من شاشة المراجعة والتدقيق.</span>
        <custom-btn type="show" variant="tonal" color="primary" icon="mdi-arrow-left" label="الانتقال للمراجعة والتدقيق" :click="() => router.push('/omr-archive-review')" />
      </div>
    </v-alert>

    <v-alert v-else-if="!selectedExamId && !loadingExams" type="info" variant="tonal" density="compact" class="mb-4 rounded-lg">
      اختر اختباراً معتمداً لعرض مراكزه الجاهزة للرصد وكشف الدرجات الرسمي والترحيل للكنترول.
    </v-alert>

    <template v-if="appliedExamId">
      <v-alert v-if="(centersSummary.tampered_count || 0) > 0" type="error" variant="tonal" density="compact" class="mb-3 rounded-lg" icon="mdi-shield-alert-outline">
        تحذير أمني: تم رصد <strong>{{ centersSummary.tampered_count }}</strong> سجل مرحّل تختلف درجته الحالية عن بصمة الختم وقت الترحيل!
      </v-alert>

      <v-alert v-if="!loadingCenters && (centersSummary.approved_centers || 0) === 0" type="warning" variant="tonal" density="compact" class="mb-4 rounded-lg">
        <div class="d-flex align-center justify-space-between flex-wrap gap-2">
          <span style="color: #111827;">لا توجد مراكز معتمدة بالكامل للرصد لهذا الاختبار بعد — يجب اعتماد أوراق ومظاريف المركز ثم «اعتماد المركز للرصد» من شاشة المراجعة.</span>
          <custom-btn type="show" variant="tonal" color="primary" icon="mdi-arrow-left" label="الانتقال للمراجعة والتدقيق" :click="() => router.push('/omr-archive-review')" />
        </div>
      </v-alert>

      <ArchiveStatsStrip :cards="statCards" :loading="loadingCenters" class="mb-4" />

      <div class="main-card border-0 rounded-2xl overflow-hidden">
        <div class="px-4 pt-3 pb-2 d-flex align-center justify-space-between flex-wrap gap-2 border-b">
          <v-tabs v-model="activeTab" color="primary" density="compact">
            <v-tab value="centers">جاهزية المراكز والترحيل ({{ approvedCenters.length }})</v-tab>
            <v-tab value="roster">كشف درجات الطلاب ({{ rosterStats.registered_count ?? centersSummary.approved_registered ?? 0 }})</v-tab>
            <v-tab value="receipts">إيصالات الترحيل ({{ receiptRows.length }})</v-tab>
          </v-tabs>
          <div class="d-flex align-center gap-2 flex-wrap">
            <custom-btn
              type="show"
              variant="tonal"
              color="primary"
              icon="mdi-chart-bell-curve-cumulative"
              label="التحليل الإحصائي"
              :disabled="(centersSummary.approved_present || 0) === 0"
              :click="() => (psyDialog = true)"
            />
          </div>
        </div>

        <GradebookCentersTab
          v-if="activeTab === 'centers'"
          :rows="visibleCenters"
          :max-score="maxScore"
          :loading="loadingCenters"
          @open-roster="openCenterRoster"
          @dispatch-centers="askDispatchCenters"
          @rollback-center="askRollbackCenter"
        />
        <GradebookRosterTab
          v-else-if="activeTab === 'roster'"
          :exam-id="appliedExamId"
          :center-id="activeRosterCenterId"
          :center-filter-name="activeRosterCenterName"
          :refresh-key="rosterRefreshKey"
          @clear-center="clearRosterCenter"
          @stats-loaded="(s) => (rosterStats = s || {})"
          @dispatch-selected="askDispatchSelected"
          @export="exportCsv"
          @print="printSheet"
        />
        <GradebookReceiptsTab
          v-else-if="activeTab === 'receipts'"
          :rows="receiptRows"
          :loading="loadingReceipts"
          @rollback-batch="askRollbackBatch"
        />
      </div>
    </template>

    <confirm-dialog
      v-model="dispatchConfirmOpen"
      type="success"
      title="تأكيد ترحيل الدرجات للكنترول المركزي"
      :message="dispatchConfirmMsg"
      text_right="تأكيد الترحيل"
      text_left="إلغاء"
      color="success"
      icon="send-check"
      :loading="acting"
      @confirm="executeDispatch"
    />

    <custom-dialog v-model="rollbackDialogOpen" title="إلغاء الترحيل (بسبب موثّق)" width="520">
      <div dir="rtl" class="d-flex flex-column gap-3 pa-2">
        <v-alert type="warning" variant="tonal" density="compact">
          <span style="color: #111827;">سيُفتح قفل السجلات في <strong>{{ rollbackTargetLabel }}</strong> وتُسجّل عملية الإلغاء في سجل التدقيق الرسمي.</span>
        </v-alert>
        <custom-text-note v-model="rollbackReason" label="مبرّر إلغاء الترحيل (إلزامي — 5 أحرف على الأقل)" :rows="3" />
      </div>
      <template #actions>
        <div class="d-flex justify-end gap-2 w-100">
          <custom-btn type="cancel" variant="outlined" label="إلغاء" :click="() => (rollbackDialogOpen = false)" />
          <custom-btn type="add" color="warning" text_color="#111827" icon="mdi-undo-variant" label="تأكيد إلغاء الترحيل" :loading="acting" :disabled="rollbackReason.trim().length < 5" :click="executeRollback" />
        </div>
      </template>
    </custom-dialog>

    <GradebookPsychometricsDialog v-model="psyDialog" :exam-id="appliedExamId" :center-id="activeRosterCenterId" />
  </div>
</template>

<script setup>
import { computed, getCurrentInstance, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import api from '@/services/omr/client.js'
import { gradebookAPI } from '@/services/omr/endpoints'
import ArchiveStatsStrip from './scan_archive/ArchiveStatsStrip.vue'
import GradebookCentersTab from './gradebook/GradebookCentersTab.vue'
import GradebookRosterTab from './gradebook/GradebookRosterTab.vue'
import GradebookReceiptsTab from './gradebook/GradebookReceiptsTab.vue'
import GradebookPsychometricsDialog from './gradebook/GradebookPsychometricsDialog.vue'
import { openPrintableGradebook } from './gradebook/printGradebookSheet'

const route = useRoute()
const router = useRouter()
const instance = getCurrentInstance()
const showAlert = (type, payload) => instance?.appContext?.config?.globalProperties?.$alert?.(type, payload)
const showSnack = (type, payload) => (instance?.appContext?.config?.globalProperties?.$snack || showAlert)(type, payload)

const loadingExams = ref(false)
const loadingCenters = ref(false)
const loadingReceipts = ref(false)
const acting = ref(false)
const exams = ref([])
const filterGov = ref('all')
const filterDir = ref('all')
const filterCenter = ref('all')
const selectedExamId = ref(null)
const appliedGov = ref('all')
const appliedDir = ref('all')
const appliedCenter = ref('all')
const appliedExamId = ref(null)
const centerRows = ref([])
const centersSummary = ref({})
const maxScore = ref(100)
const receiptRows = ref([])
const rosterStats = ref({})
const activeTab = ref('centers')
const rosterCenterFilter = ref(null)
const rosterRefreshKey = ref(0)
const psyDialog = ref(false)

const dispatchConfirmOpen = ref(false)
const dispatchPayload = ref(null)
const dispatchConfirmMsg = ref('')
const rollbackDialogOpen = ref(false)
const rollbackPayload = ref(null)
const rollbackTargetLabel = ref('')
const rollbackReason = ref('')

const approvedCenters = computed(() => centerRows.value.filter((c) => c.approved_for_gradebook))
const govObjects = computed(() => {
  const seen = new Set()
  const list = [{ value: 'all', title: 'كل المحافظات' }]
  for (const c of approvedCenters.value) {
    if (c.governorate_id && !seen.has(c.governorate_id)) { seen.add(c.governorate_id); list.push({ value: c.governorate_id, title: c.governorate_name || `#${c.governorate_id}` }) }
  }
  return list
})
const dirObjects = computed(() => {
  const seen = new Set()
  const list = [{ value: 'all', title: 'كل المديريات' }]
  for (const c of approvedCenters.value) {
    if (filterGov.value !== 'all' && c.governorate_id !== filterGov.value) continue
    if (c.directorate_id && !seen.has(c.directorate_id)) { seen.add(c.directorate_id); list.push({ value: c.directorate_id, title: c.directorate_name || `#${c.directorate_id}` }) }
  }
  return list
})
const centerObjects = computed(() => [
  { value: 'all', title: 'كل المراكز المعتمدة' },
  ...approvedCenters.value.filter((c) => {
    if (filterGov.value !== 'all' && c.governorate_id !== filterGov.value) return false
    if (filterDir.value !== 'all' && c.directorate_id !== filterDir.value) return false
    return c.center_id
  }).map((c) => ({ value: c.center_id, title: c.center_name })),
])
const examObjects = computed(() => exams.value.map((e) => ({ value: e.id, title: `${e.title}${e.subject_name ? ` — ${e.subject_name}` : ''} (${e.approved_centers_count || 0} مركز معتمد)` })))
const activeExamObj = computed(() => exams.value.find((e) => Number(e.id) === Number(appliedExamId.value)))
const visibleCenters = computed(() => approvedCenters.value.filter((c) => {
  if (appliedGov.value !== 'all' && c.governorate_id !== appliedGov.value) return false
  if (appliedDir.value !== 'all' && c.directorate_id !== appliedDir.value) return false
  if (appliedCenter.value !== 'all' && c.center_id !== appliedCenter.value) return false
  return true
}))
const activeRosterCenterId = computed(() => rosterCenterFilter.value?.center_id || (appliedCenter.value !== 'all' ? appliedCenter.value : null))
const activeRosterCenterName = computed(() => rosterCenterFilter.value?.center_name || (appliedCenter.value !== 'all' ? centerRows.value.find((c) => c.center_id === appliedCenter.value)?.center_name || '' : ''))

const statCards = computed(() => [
  { key: 'centers', title: 'مراكز معتمدة للرصد', count: `${centersSummary.value.approved_centers || 0} / ${centersSummary.value.total_centers || 0}`, icon: 'mdi-shield-check-outline', color: '#1976D2' },
  { key: 'registered', title: 'طلاب المراكز المعتمدة', count: centersSummary.value.approved_registered || 0, icon: 'mdi-account-group-outline', color: '#475569' },
  { key: 'present', title: 'الحاضرون المصحّحون', count: centersSummary.value.approved_present || 0, icon: 'mdi-check-decagram-outline', color: '#2E7D32' },
  { key: 'absent', title: 'الغائبون (مراكز معتمدة)', count: centersSummary.value.approved_absent || 0, icon: 'mdi-account-off-outline', color: (centersSummary.value.approved_absent || 0) > 0 ? '#DC2626' : '#64748B' },
  { key: 'dispatched', title: 'مرحّل ومقفل للكنترول', count: centersSummary.value.approved_dispatched || 0, icon: 'mdi-lock-check-outline', color: '#059669' },
  { key: 'pass', title: 'نسبة النجاح الفعلية', count: (rosterStats.value.present_count || 0) > 0 ? `${rosterStats.value.pass_rate}%` : '—', icon: 'mdi-chart-line', color: '#7C3AED' },
])

const loadExams = async () => {
  loadingExams.value = true
  try {
    const { data } = await gradebookAPI.list({ approved_only: 'true' })
    exams.value = data?.results || []
    const qExam = Number(route.query?.exam || 0)
    if (qExam && exams.value.some((e) => Number(e.id) === qExam)) selectedExamId.value = qExam
    else if (!exams.value.some((e) => Number(e.id) === Number(selectedExamId.value))) {
      selectedExamId.value = exams.value.length ? exams.value[0].id : null
    }
  } catch (err) { showAlert('errorData', { message: err?.response?.data?.message || 'تعذر جلب الاختبارات المعتمدة.' }) }
  finally { loadingExams.value = false }
}
const loadCenters = async (examId = appliedExamId.value) => {
  if (!examId) { centerRows.value = []; centersSummary.value = {}; return }
  loadingCenters.value = true
  try {
    const { data } = await gradebookAPI.getCenters(examId)
    centerRows.value = data?.results || []
    centersSummary.value = data?.summary || {}
    maxScore.value = Number(data?.max_score || 100)
  } catch (err) { showAlert('errorData', { message: err?.response?.data?.message || 'تعذر جلب جاهزية المراكز.' }) }
  finally { loadingCenters.value = false }
}
const loadReceipts = async () => {
  if (!appliedExamId.value) { receiptRows.value = []; return }
  loadingReceipts.value = true
  try { const { data } = await gradebookAPI.getReceipts(appliedExamId.value); receiptRows.value = data?.results || [] }
  catch (err) { showAlert('errorData', { message: err?.response?.data?.message || 'تعذر جلب إيصالات الترحيل.' }) }
  finally { loadingReceipts.value = false }
}
const refreshAll = async () => { await Promise.all([loadCenters(appliedExamId.value), loadReceipts()]); rosterRefreshKey.value += 1 }
const applyFilters = async () => {
  appliedGov.value = filterGov.value
  appliedDir.value = filterDir.value
  appliedExamId.value = selectedExamId.value
  appliedCenter.value = filterCenter.value
  rosterCenterFilter.value = null
  rosterStats.value = {}
  await refreshAll()
}
const onGovChange = () => { filterDir.value = 'all'; filterCenter.value = 'all' }
const onDirChange = () => { filterCenter.value = 'all' }
const onExamChange = () => { filterCenter.value = 'all' }
const resetFilters = () => { filterGov.value = 'all'; filterDir.value = 'all'; filterCenter.value = 'all'; appliedGov.value = 'all'; appliedDir.value = 'all'; appliedCenter.value = 'all'; rosterCenterFilter.value = null; refreshAll() }
const openCenterRoster = (item) => { rosterCenterFilter.value = item; activeTab.value = 'roster' }
const clearRosterCenter = () => { rosterCenterFilter.value = null; if (appliedCenter.value !== 'all') { appliedCenter.value = 'all'; filterCenter.value = 'all' } }

const askDispatchCenters = (centerIds) => {
  const names = centerRows.value.filter((c) => centerIds.includes(c.center_id)).map((c) => c.center_name).join('، ')
  dispatchPayload.value = { center_ids: centerIds }
  dispatchConfirmMsg.value = `هل تؤكد ترحيل درجات (${centerIds.length}) مركز (${names}) وإصدار إيصال رسمي وختم سلامة رقمي وقفل السجلات؟`
  dispatchConfirmOpen.value = true
}
const askDispatchSelected = (regIds) => {
  dispatchPayload.value = { registration_ids: regIds }
  dispatchConfirmMsg.value = `هل تؤكد ترحيل (${regIds.length}) طالب محدد للكنترول المركزي وإصدار إيصال رسمي وقفل سجلاتهم؟`
  dispatchConfirmOpen.value = true
}
const executeDispatch = async () => {
  if (!appliedExamId.value || !dispatchPayload.value) return
  acting.value = true
  try {
    const { data } = await gradebookAPI.dispatchToControl(appliedExamId.value, dispatchPayload.value)
    dispatchConfirmOpen.value = false
    showSnack('success', { title: 'تم الترحيل الرسمي', message: data?.message || 'تم ترحيل الدرجات للكنترول بنجاح.' })
    await refreshAll()
  } catch (err) { showAlert('errorData', { message: err?.response?.data?.message || 'تعذر ترحيل الدرجات.' }) }
  finally { acting.value = false }
}

const askRollbackCenter = (item) => { rollbackPayload.value = { center_id: item.center_id }; rollbackTargetLabel.value = `مركز ${item.center_name}`; rollbackReason.value = ''; rollbackDialogOpen.value = true }
const askRollbackBatch = (batch) => { rollbackPayload.value = { batch_id: batch.id }; rollbackTargetLabel.value = `الإيصال ${batch.receipt_code}`; rollbackReason.value = ''; rollbackDialogOpen.value = true }
const executeRollback = async () => {
  if (!appliedExamId.value || !rollbackPayload.value) return
  acting.value = true
  try {
    const { data } = await gradebookAPI.rollbackDispatch(appliedExamId.value, { ...rollbackPayload.value, reason: rollbackReason.value.trim() })
    rollbackDialogOpen.value = false
    showSnack('success', { title: 'تم إلغاء الترحيل', message: data?.message || 'تم إلغاء الترحيل وتوثيق السبب.' })
    await refreshAll()
  } catch (err) { showAlert('errorData', { message: err?.response?.data?.message || 'تعذر إلغاء الترحيل.' }) }
  finally { acting.value = false }
}

const exportCsv = async (mode = 'full') => {
  if (!appliedExamId.value) return
  try {
    const params = { mode }
    if (activeRosterCenterId.value) params.center_id = activeRosterCenterId.value
    const resp = await api.get(gradebookAPI.exportControlSheetUrl(appliedExamId.value), { params, responseType: 'blob' })
    const url = URL.createObjectURL(resp.data)
    const a = document.createElement('a')
    a.href = url
    a.download = `gradebook_exam_${appliedExamId.value}_${mode === 'blind_secret' ? 'blind' : 'full'}.csv`
    document.body.appendChild(a); a.click(); a.remove(); URL.revokeObjectURL(url)
  } catch (err) { showAlert('errorData', { message: err?.response?.data?.message || 'تعذر تصدير ملف الكشف.' }) }
}
const printSheet = async (mode = 'full') => {
  if (!appliedExamId.value) return
  try {
    const params = { all: 'true' }
    if (activeRosterCenterId.value) params.center_id = activeRosterCenterId.value
    const { data } = await gradebookAPI.getRoster(appliedExamId.value, params)
    const ok = openPrintableGradebook({ examTitle: activeExamObj.value?.title || '', centerName: activeRosterCenterName.value, mode, maxScore: data?.max_score || maxScore.value, stats: data?.stats || {}, records: data?.records || [] })
    if (!ok) showAlert('warning', { message: 'يرجى السماح بالنوافذ المنبثقة لفتح معاينة الطباعة.' })
  } catch (err) { showAlert('errorData', { message: err?.response?.data?.message || 'تعذر تجهيز كشف الطباعة.' }) }
}

onMounted(async () => { await loadExams(); await applyFilters() })
</script>
