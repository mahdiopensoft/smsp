<template>
  <custom-dialog
    :model-value="modelValue"
    :title="dialogTitle"
    :subTitle="dialogSubTitle"
    :width="inMonitorMode ? '1240' : '860'"
    :height="inMonitorMode ? '88vh' : 'auto'"
    @update:model-value="onDialogToggle"
  >
    <div v-if="loadingJob && !job" class="pa-3"><v-skeleton-loader type="article, table-row@5" /></div>

    <GradingJobSetupPane
      v-else-if="!job"
      :latest-exam-job="latestExamJob"
      :selected-ids="selectedIds"
      :ready-rows="readyRows"
      :all-rows="allRows"
      :regrade-row="regradeRow"
      @attach-job="attachExistingJob"
      @update:config="(cfg) => (setupConfig = cfg)"
    />

    <div v-else dir="rtl" class="pa-1">
      <div class="border rounded-xl pa-4 mb-3 bg-surface">
        <div class="d-flex align-center justify-space-between flex-wrap gap-3 mb-3">
          <div class="d-flex flex-column gap-1">
            <div class="d-flex align-center gap-2 flex-wrap">
              <v-chip label size="small" :color="statusColor(job.status)" variant="tonal" class="font-weight-medium">
                <v-progress-circular v-if="isRunning" indeterminate size="12" width="2" class="me-2" />
                {{ job.stage_label || job.status_label }}
              </v-chip>
              <span v-if="job.current_envelope_code" class="text-caption text-medium-emphasis font-mono">
                قيد المعالجة: {{ job.current_envelope_code }}
              </span>
              <v-chip size="x-small" variant="tonal" color="primary" label class="font-weight-medium">
                {{ job.parallel_workers > 1 ? `${job.parallel_workers} عمال بالتوازي` : 'عامل واحد' }}
              </v-chip>
              <v-chip size="x-small" variant="outlined" color="secondary" label>
                {{ job.worker_mode === 'celery' ? 'Celery' : (job.worker_mode === 'subprocess' ? 'عامل مستقل معزول' : 'عامل خلفية محلي') }}
              </v-chip>
            </div>
            <div class="text-caption text-medium-emphasis d-flex align-center flex-wrap gap-2">
              <span><strong>{{ job.completed_centers }}</strong> / {{ job.total_centers }} مركز</span>
              <span>•</span>
              <span><strong>{{ job.completed_envelopes }}</strong> / {{ job.total_envelopes }} مظروف</span>
              <span>•</span>
              <span><strong>{{ job.processed_sheets }}</strong> / {{ job.total_sheets }} ورقة</span>
              <span class="text-success">({{ job.completed_sheets }} مكتمل</span>
              <span class="text-warning">· {{ job.needs_review_sheets }} مراجعة</span>
              <span class="text-error">· {{ job.failed_sheets }} فشل)</span>
              <template v-if="job.sheets_per_sec > 0">
                <span>•</span>
                <span class="font-mono">{{ job.sheets_per_sec }} ورقة/ث</span>
              </template>
              <template v-if="job.elapsed_ms > 0">
                <span>•</span>
                <span class="font-mono font-weight-bold text-primary">
                  الزمن الكلي: {{ totalElapsedText }}
                </span>
              </template>
              <template v-if="etaText">
                <span>•</span>
                <span>المتبقي: {{ etaText }}</span>
              </template>
            </div>
          </div>

          <div class="d-flex align-center gap-2 flex-wrap">
            <custom-btn v-if="canResume" type="add" color="primary" label="متابعة واستئناف المتبقي" icon="mdi-play-circle-outline" :loading="busyAction === 'resume'" :disabled="busyAction !== null || isDrainingPause" :click="() => doAction('resume')" />
            <custom-btn v-if="isRunning" type="show" color="warning" variant="tonal" label="إيقاف مؤقت" icon="mdi-pause-circle-outline" :loading="busyAction === 'pause'" :disabled="busyAction !== null" :click="() => doAction('pause')" />
            <custom-btn v-if="['queued', 'running', 'paused'].includes(job.status)" type="del" label="إلغاء" icon="mdi-stop-circle-outline" :loading="busyAction === 'cancel'" :disabled="busyAction !== null" :click="() => doAction('cancel')" />
          </div>
        </div>

        <div class="d-flex align-center gap-3 mt-1">
          <v-progress-linear
            :model-value="job.progress_pct || 0"
            :color="statusColor(job.status)"
            :indeterminate="isRunning && !(job.progress_pct > 0)"
            height="10"
            rounded="pill"
            bg-opacity="0.14"
            class="flex-grow-1"
          />
          <span class="text-body-2 font-mono font-weight-bold" :class="`text-${statusColor(job.status)}`" style="min-width: 48px; text-align: end;">
            {{ job.progress_pct || 0 }}%
          </span>
        </div>

        <v-alert v-if="job.error_message" type="error" variant="tonal" density="compact" class="rounded-lg mt-3 text-caption">
          <strong>سبب التعثّر:</strong> {{ job.error_message }}
        </v-alert>
      </div>

      <v-row dense class="align-center mb-2">
        <auto-list v-model="statusFilter" name="LocalTextOption" :objects="statusOptions" :cols="governorates.length > 1 ? '6' : '12'" label="حالة المركز" icon="filter-variant" :add="false" :clearable="false" hide-details="auto" @update:model-value="reloadCenters" />
        <auto-list v-if="governorates.length > 1" v-model="govFilter" name="LocalTextOption" :objects="govOptions" cols="6" label="المحافظة" icon="map-marker-radius-outline" :add="false" hide-details="auto" @update:model-value="reloadCenters" />
      </v-row>

      <div class="rounded-xl border overflow-hidden bg-surface">
        <custom-data-table
          :headers="centerHeaders" :items="centerItems" :getData="fetchCenters" :customLoading="loadingCenters"
          :pagination="true" :numbering="true" :search="true" :hasFilter="false" :log="false" :restore="false"
          :showSelect="false" :hasInfo="false" :ExportToExcel="false" :actions="true" :editItem="false"
          :actionList="getCenterActionList" class="bg-transparent"
        >
          <template #item-slot="{ item, key, index }">
            <template v-if="key === 'numbering'">
              <span class="font-mono text-caption text-medium-emphasis">{{ ((page - 1) * pageSize) + (index ?? 0) + 1 }}</span>
            </template>
            <template v-else-if="key === 'center_name'">
              <div class="py-1">
                <div class="text-body-2 font-weight-medium">
                  {{ item.center_name }}
                  <span v-if="item.center_code" class="text-caption font-mono text-medium-emphasis ms-1">({{ item.center_code }})</span>
                </div>
                <div v-if="item.governorate_name || item.directorate_name" class="text-caption text-medium-emphasis">
                  {{ item.governorate_name }}<span v-if="item.directorate_name"> / {{ item.directorate_name }}</span>
                </div>
              </div>
            </template>
            <template v-else-if="key === 'envelopes_count'">
              <v-chip label size="small" color="secondary" variant="tonal" class="font-mono font-weight-medium">
                {{ item.completed_count < item.envelopes_count ? `${item.completed_count}/${item.envelopes_count}` : item.envelopes_count }} مظروف
              </v-chip>
            </template>
            <template v-else-if="key === 'seat_range'">
              <span v-if="item.seat_from || item.seat_to" class="font-mono text-caption"><bdi dir="ltr">{{ item.seat_from }}</bdi> ← <bdi dir="ltr">{{ item.seat_to }}</bdi></span>
              <span v-else class="text-caption text-medium-emphasis">—</span>
            </template>
            <template v-else-if="key === 'sheets_col'">
              <span class="font-mono text-caption">{{ item.processed_sheets }} من {{ item.total_sheets }}</span>
            </template>
            <template v-else-if="key === 'total_elapsed_ms'">
              <div v-if="item.total_elapsed_ms > 0" class="font-mono text-caption text-medium-emphasis lh-sm">
                <div>{{ (item.total_elapsed_ms / 1000).toFixed(2) }}s</div>
                <div class="text-disabled" style="font-size: 10px;"><bdi dir="ltr">{{ formatMsRaw(item.total_elapsed_ms) }}</bdi></div>
              </div>
              <span v-else class="font-mono text-caption text-medium-emphasis">—</span>
            </template>
            <template v-else-if="key === 'status_col'">
              <v-chip label size="small" :color="centerColor(item.status)" variant="tonal" class="font-weight-medium">{{ item.status_label }}</v-chip>
            </template>
          </template>
        </custom-data-table>
      </div>
    </div>

    <template #actions>
      <div class="w-100 d-flex align-center justify-space-between flex-wrap gap-2">
        <div class="d-flex align-center gap-2 flex-wrap">
          <custom-btn v-if="job && !isRunning" type="refresh" label="إعداد مهمة تصحيح جديدة" :click="switchToSetup" />
          <v-chip v-if="job && job.elapsed_ms > 0" label size="small" color="primary" variant="tonal" class="font-mono font-weight-medium">
            <v-icon start size="14" icon="mdi-timer-outline" />
            مجموع الزمن الكلي: <bdi dir="ltr" class="ms-1">{{ formatMsRaw(job.elapsed_ms) }}</bdi>
          </v-chip>
        </div>
        <div class="d-flex align-center gap-2">
          <custom-btn type="cancel" variant="outlined" :label="inMonitorMode ? 'إغلاق' : 'إلغاء'" :click="() => onDialogToggle(false)" />
          <custom-btn
            v-if="!inMonitorMode"
            type="add"
            color="primary"
            icon="mdi-play-circle-outline"
            :label="setupConfig?.force_regrade ? 'بدء إعادة التصحيح الآن' : (setupConfig?.scopeMode === 'all_exam' ? 'بدء تصحيح الاختبار الآن' : `بدء التصحيح الآن (${setupConfig?.targetSummary?.envelopes || 0} مظروف)`)"
            :loading="submitting"
            :disabled="!setupConfig?.canStart"
            :click="submitNewJob"
          />
        </div>
      </div>
    </template>
  </custom-dialog>

  <custom-dialog
    v-model="centerDlg"
    width="860"
    height="74vh"
    :title="`مظاريف المركز — ${activeCenter?.center_name || ''}`"
    :subTitle="activeCenter ? `${activeCenter.envelopes_count} مظروف • ${activeCenter.total_sheets} ورقة` : ''"
  >
    <div class="px-2 py-2" dir="rtl">
      <div class="rounded-xl border overflow-hidden bg-surface">
        <custom-data-table
          :headers="envelopeHeaders" :items="envItemsTable" :getData="reloadCenterItems" :customLoading="loadingCenterItems"
          :pagination="true" :numbering="true" :search="false" :hasFilter="false" :log="false" :restore="false"
          :showSelect="false" :hasInfo="false" :ExportToExcel="false" :actions="false" :editItem="false"
          class="bg-transparent"
        >
          <template #item-slot="{ item, key, index }">
            <template v-if="key === 'numbering'"><span class="font-mono text-caption text-medium-emphasis">{{ (index ?? 0) + 1 }}</span></template>
            <template v-else-if="key === 'envelope_code'">
              <span class="font-mono text-body-2 font-weight-medium">{{ item.envelope_code }}</span>
              <div v-if="item.error_message" class="text-caption text-error mt-1">{{ item.error_message }}</div>
            </template>
            <template v-else-if="key === 'seat_range'"><span class="font-mono text-caption"><bdi dir="ltr">{{ item.seat_from }}</bdi> ← <bdi dir="ltr">{{ item.seat_to }}</bdi></span></template>
            <template v-else-if="key === 'sheets'"><span class="font-mono text-caption">{{ item.processed_sheets }} من {{ item.total_sheets }}</span></template>
            <template v-else-if="key === 'elapsed_ms'">
              <div v-if="item.elapsed_ms > 0" class="font-mono text-caption text-medium-emphasis lh-sm">
                <div>{{ (item.elapsed_ms / 1000).toFixed(2) }}s</div>
                <div class="text-disabled" style="font-size: 10px;"><bdi dir="ltr">{{ formatMsRaw(item.elapsed_ms) }}</bdi></div>
              </div>
              <span v-else class="font-mono text-caption text-medium-emphasis">—</span>
            </template>
            <template v-else-if="key === 'status'"><v-chip label size="small" :color="centerColor(item.status)" variant="tonal" class="font-weight-medium">{{ item.status_label }}</v-chip></template>
          </template>
        </custom-data-table>
      </div>
    </div>
    <template #actions>
      <div class="d-flex justify-end w-100"><custom-btn type="cancel" variant="outlined" label="إغلاق" :click="() => (centerDlg = false)" /></div>
    </template>
  </custom-dialog>
</template>

<script setup>
import { ref, computed, watch, onBeforeUnmount, getCurrentInstance } from 'vue'
import api from '@/services/omr/client.js'
import GradingJobSetupPane from './GradingJobSetupPane.vue'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  examId: { type: [Number, String], default: null },
  examTitle: { type: String, default: '' },
  selectedIds: { type: Array, default: () => [] },
  readyRows: { type: Array, default: () => [] },
  allRows: { type: Array, default: () => [] },
  regradeRow: { type: Object, default: null },
  jobId: { type: [Number, String], default: null },
  initialJob: { type: Object, default: null },
})
const emit = defineEmits(['update:modelValue', 'updated', 'started'])
const instance = getCurrentInstance()
const showAlert = (type, payload) => instance?.appContext?.config?.globalProperties?.$alert?.(type, payload)
const showSnack = (type, payload) => (instance?.appContext?.config?.globalProperties?.$snack || showAlert)(type, payload)

const loadingJob = ref(false); const loadingCenters = ref(false); const busyAction = ref(null); const submitting = ref(false)
const job = ref(null); const activeJobId = ref(null); const latestExamJob = ref(null); const setupConfig = ref(null)
const governorates = ref([]); const statusFilter = ref('all'); const govFilter = ref(null)
const centerItems = ref({ results: [], pagination: { count: 0, total: 0, num_pages: 1, current_page: 1, page_size: 10 } })
const page = ref(1); const pageSize = ref(10); const search = ref('')
const centerDlg = ref(false); const activeCenter = ref(null); const centerEnvItems = ref([]); const loadingCenterItems = ref(false)
let pollTimer = null

const inMonitorMode = computed(() => Boolean(job.value || loadingJob.value))
const dialogTitle = computed(() => (job.value ? `متابعة مهمة التصحيح الآلي — ${job.value.reference_code}` : (props.regradeRow ? `إعداد إعادة تصحيح المظروف — ${props.regradeRow.envelope_code}` : 'إعداد وتشغيل مهمة التصحيح الآلي')))
const dialogSubTitle = computed(() => (job.value ? (job.value.exam_title || props.examTitle || '') : (props.examTitle || '')))
const isRunning = computed(() => ['queued', 'running'].includes(job.value?.status))
const isDrainingPause = computed(() => job.value?.status === 'paused' && String(job.value?.stage_label || '').startsWith('جاري الإيقاف'))
const canResume = computed(() => ['paused', 'partially_failed', 'failed'].includes(job.value?.status))
const formatMsRaw = (ms) => `${Math.round(Number(ms) || 0).toLocaleString('en-US')} ms`
const totalElapsedText = computed(() => {
  const raw = Math.round(Number(job.value?.elapsed_ms) || 0)
  if (raw <= 0) return ''
  const mins = Math.floor(raw / 60000); const secs = Math.floor((raw % 60000) / 1000); const ms = raw % 1000
  return `${mins > 0 ? `${mins}د ` : ''}${secs}ث ${ms}م.ث (${formatMsRaw(raw)})`
})
const etaText = computed(() => { const s = job.value?.eta_seconds; return !s || s <= 0 ? '' : (s >= 60 ? `${Math.floor(s / 60)} د ${s % 60} ث` : `${s} ث`) })
const statusOptions = [
  { text: 'جميع الحالات', value: 'all' }, { text: 'جاري التصحيح', value: 'processing' },
  { text: 'بالانتظار', value: 'pending' }, { text: 'مكتمل', value: 'completed' }, { text: 'تعثّر', value: 'failed' },
]
const govOptions = computed(() => [{ text: 'جميع المحافظات', value: null }, ...governorates.value.map((g) => ({ text: g.name, value: g.id }))])
const envItemsTable = computed(() => ({ results: centerEnvItems.value, pagination: { count: centerEnvItems.value.length, num_pages: 1, current_page: 1, page_size: Math.max(10, centerEnvItems.value.length) } }))
const centerHeaders = [
  { title: 'المركز الامتحاني / المحافظة', key: 'center_name', sortable: false },
  { title: 'المظاريف', key: 'envelopes_count', sortable: false, align: 'center', width: '125px' },
  { title: 'نطاق الجلوس', key: 'seat_range', sortable: false, align: 'center', width: '155px' },
  { title: 'الأوراق', key: 'sheets_col', sortable: false, align: 'center', width: '115px' },
  { title: 'الزمن', key: 'total_elapsed_ms', sortable: false, align: 'center', width: '112px' },
  { title: 'الحالة', key: 'status_col', sortable: false, align: 'center', width: '125px' },
]
const envelopeHeaders = [
  { title: 'رمز المظروف', key: 'envelope_code', sortable: false },
  { title: 'نطاق الجلوس', key: 'seat_range', sortable: false, align: 'center', width: '155px' },
  { title: 'الأوراق', key: 'sheets', sortable: false, align: 'center', width: '115px' },
  { title: 'الزمن', key: 'elapsed_ms', sortable: false, align: 'center', width: '112px' },
  { title: 'الحالة', key: 'status', sortable: false, align: 'center', width: '120px' },
]
const getCenterActionList = (item) => [{ title_ar: `استعراض مظاريف المركز (${item.envelopes_count || 0})`, title_en: 'Inspect Center Envelopes', click: () => openCenterItems(item) }]
const statusColor = (st) => ({ completed: 'success', running: 'primary', queued: 'info', paused: 'warning', partially_failed: 'warning', failed: 'error', cancelled: 'secondary' }[st] || 'secondary')
const centerColor = (st) => ({ completed: 'success', processing: 'primary', pending: 'secondary', paused: 'warning', failed: 'error', cancelled: 'secondary' }[st] || 'secondary')
const stopPoll = () => { if (pollTimer) { clearTimeout(pollTimer); pollTimer = null } }
const onDialogToggle = (val) => { if (!val) stopPoll(); emit('update:modelValue', val) }

const loadLatestExamJob = async () => {
  if (!props.examId) { latestExamJob.value = null; return }
  try {
    const resp = await api.get('/api/omr/grading-jobs/', { params: { exam_id: props.examId, limit: 1 } })
    latestExamJob.value = resp.data?.results?.[0] || null
  } catch (err) { latestExamJob.value = null; console.warn('loadLatestExamJob failed:', err) }
}
const loadJob = async () => {
  if (!activeJobId.value) return
  try {
    const resp = await api.get(`/api/omr/grading-jobs/${activeJobId.value}/`)
    job.value = resp.data?.job || null
  } catch (err) { showAlert('errorData', { message: err?.response?.data?.message || 'تعذر تحميل بيانات مهمة التصحيح.' }) }
}
const fetchCenters = async (req = null, { silent = false } = {}) => {
  if (!activeJobId.value) return centerItems.value
  const q = req?.params || req || {}
  if (Object.prototype.hasOwnProperty.call(q, 'search')) search.value = String(q.search || '')
  if (q.page_size) pageSize.value = Number(q.page_size) || 10
  if (q.page) page.value = Number(q.page) || 1
  if (!silent) loadingCenters.value = true
  try {
    const params = { page: page.value, page_size: pageSize.value, status: statusFilter.value, search: search.value }
    if (govFilter.value) params.governorate_id = govFilter.value
    const resp = await api.get(`/api/omr/grading-jobs/${activeJobId.value}/centers/`, { params })
    governorates.value = resp.data?.governorates || []
    const nextRows = resp.data?.results || []
    const nextPag = resp.data?.pagination || { count: 0, total: 0, num_pages: 1, current_page: 1, page_size: 10 }
    const curRows = centerItems.value.results || []
    const sameKeys = silent && curRows.length === nextRows.length && curRows.every((r, i) => r.site_key === nextRows[i]?.site_key)
    if (sameKeys) { nextRows.forEach((nr, i) => Object.assign(curRows[i], nr)); centerItems.value.pagination = nextPag }
    else centerItems.value = { results: nextRows, pagination: nextPag }
  } finally { if (!silent) loadingCenters.value = false }
  return centerItems.value
}
const reloadCenters = () => { page.value = 1; fetchCenters(null, { silent: false }) }
const tick = async (first = false) => {
  stopPoll()
  if (!props.modelValue || !activeJobId.value) return
  await Promise.all([loadJob(), fetchCenters(null, { silent: !first })])
  if (centerDlg.value && activeCenter.value) await reloadCenterItems(null, { silent: !first })
  if (isRunning.value || isDrainingPause.value) pollTimer = setTimeout(() => tick(false), 2000)
  else emit('updated')
}
const attachExistingJob = async (j) => {
  if (!j?.id) return
  activeJobId.value = j.id; job.value = { ...j }; statusFilter.value = 'all'; govFilter.value = null; page.value = 1
  await tick(true)
}
const switchToSetup = async () => { stopPoll(); activeJobId.value = null; job.value = null; await loadLatestExamJob() }
const submitNewJob = async () => {
  if (!props.examId || !setupConfig.value?.canStart) return
  submitting.value = true
  try {
    const c = setupConfig.value
    const scope = c.job_scope || (c.scopeMode === 'all_exam' ? 'multi_center' : (c.envelope_ids.length === 1 ? 'single_envelope' : 'selected_envelopes'))
    const resp = await api.post('/api/omr/grading-jobs/submit/', {
      exam_id: props.examId, job_scope: scope, envelope_ids: c.envelope_ids,
      engine_mode: c.engine_mode, dpi: c.dpi, pause_policy: c.pause_policy,
      parallel_workers: c.parallel_workers, force_regrade: Boolean(c.force_regrade),
    })
    const created = resp.data?.job
    if (created?.id) {
      latestExamJob.value = created; emit('started', created); await attachExistingJob(created)
    }
  } catch (err) {
    const ex = err?.response?.data?.existing_job
    if (err?.response?.status === 409 && ex?.id) await attachExistingJob(ex)
    showAlert('errorData', { message: err?.response?.data?.message || 'تعذر بدء مهمة التصحيح الآلي.' })
  } finally { submitting.value = false }
}
const doAction = async (act) => {
  if (!activeJobId.value) return
  busyAction.value = act
  try {
    const resp = await api.post(`/api/omr/grading-jobs/${activeJobId.value}/${act}/`)
    if (resp.data?.job) job.value = resp.data.job
    showSnack('success', { message: resp.data?.message || 'تم تنفيذ الإجراء.' })
    emit('updated'); tick(false)
  } catch (err) { showAlert('errorData', { message: err?.response?.data?.message || 'تعذر تنفيذ الإجراء.' }) } finally { busyAction.value = null }
}
const reloadCenterItems = async (_arg = null, { silent = false } = {}) => {
  if (!activeCenter.value || !activeJobId.value) return envItemsTable.value
  if (!silent) loadingCenterItems.value = true
  try {
    const resp = await api.get(`/api/omr/grading-jobs/${activeJobId.value}/centers/${encodeURIComponent(activeCenter.value.site_key)}/items/`)
    const nextRows = resp.data?.results || []
    const sameKeys = silent && centerEnvItems.value.length === nextRows.length && centerEnvItems.value.every((r, i) => r.id === nextRows[i]?.id)
    if (sameKeys) nextRows.forEach((nr, i) => Object.assign(centerEnvItems.value[i], nr))
    else centerEnvItems.value = nextRows
  } catch (err) { showAlert('errorData', { message: err?.response?.data?.message || 'تعذر جلب مظاريف المركز.' }) } finally { if (!silent) loadingCenterItems.value = false }
  return envItemsTable.value
}
const openCenterItems = async (ctr) => { activeCenter.value = ctr; centerDlg.value = true; centerEnvItems.value = []; await reloadCenterItems(null, { silent: false }) }

watch(() => [props.modelValue, props.jobId, props.examId], async ([open]) => {
  stopPoll()
  if (!open) return
  centerDlg.value = false; statusFilter.value = 'all'; govFilter.value = null; page.value = 1
  if (props.jobId) {
    activeJobId.value = props.jobId
    job.value = (props.initialJob && Number(props.initialJob.id) === Number(props.jobId)) ? { ...props.initialJob } : null
    loadingJob.value = !job.value
    await tick(!job.value)
    loadingJob.value = false
  } else {
    activeJobId.value = null; job.value = null; loadingJob.value = false
    await loadLatestExamJob()
  }
})
onBeforeUnmount(stopPoll)
</script>
