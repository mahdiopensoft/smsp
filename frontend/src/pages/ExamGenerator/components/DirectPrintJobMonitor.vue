<template>
  <div class="job-monitor-shell">
    <!-- Compact Non-Redundant Progress & Actions Bar -->
    <div class="border-subtle rounded-xl pa-4 mb-3 bg-surface">
      <div class="d-flex align-center justify-space-between flex-wrap gap-3 mb-3">
        <div class="d-flex flex-column gap-1">
          <div class="d-flex align-center gap-2 flex-wrap">
            <v-chip label size="small" :color="jobStatusColor(job.status)" variant="tonal" class="font-weight-medium">
              <v-progress-circular v-if="isJobActive" indeterminate size="12" width="2" class="me-2" />
              {{ jobStatusLabel(job) }}
            </v-chip>
            <span v-if="isJobActive && job.current_envelope_code" class="text-caption text-medium-emphasis font-mono">
              المظروف الحالي: {{ job.current_envelope_code }}
            </span>
            <span v-else-if="job.has_download_pdf && job.artifact_size_bytes" :title="job.artifact_filename" class="text-caption text-medium-emphasis font-mono">
              ({{ formatBytes(job.artifact_size_bytes) }})
            </span>
          </div>
          <div class="text-caption text-medium-emphasis d-flex align-center flex-wrap gap-2">
            <span><strong>{{ job.completed_centers || 0 }}</strong> / {{ job.total_centers || pagination.count }} مركز</span>
            <span>•</span>
            <span><strong>{{ job.completed_envelopes }}</strong> / {{ job.total_envelopes }} مظروف</span>
            <span>•</span>
            <span><strong>{{ job.processed_sheets }}</strong> / {{ job.total_sheets }} ورقة</span>
            <template v-if="job.sheets_per_sec > 0">
              <span>•</span>
              <span class="font-mono">{{ job.sheets_per_sec }} ورقة/ث</span>
            </template>
            <template v-if="etaText">
              <span>•</span>
              <span>المتبقي: {{ etaText }}</span>
            </template>
          </div>
        </div>

        <div class="d-flex align-center gap-2 flex-wrap">
          <custom-btn v-if="job.has_download_pdf" :type="job.status === 'awaiting_confirmation' ? 'show' : 'add'" :variant="job.status === 'awaiting_confirmation' ? 'tonal' : 'flat'" color="primary" label="تنزيل الحزمة (ZIP)" icon="mdi-folder-zip-outline" :loading="downloadingPdf" :click="() => $emit('download-pdf')" />
          <custom-btn v-if="job.status === 'awaiting_confirmation'" type="add" color="success" label="تأكيد خروج الأوراق سليمة" icon="mdi-check-decagram-outline" :loading="confirming" :click="() => $emit('confirm')" />
          <custom-btn v-if="canResumeJob" type="add" color="primary" label="متابعة واستئناف المتبقي" icon="mdi-play-circle-outline" :loading="actionBusy" :click="() => $emit('resume')" />
          <custom-btn v-if="['queued', 'rendering', 'spooling'].includes(job.status)" type="show" color="warning" variant="tonal" label="إيقاف مؤقت" icon="mdi-pause-circle-outline" :loading="actionBusy" :click="() => $emit('pause')" />
          <custom-btn v-if="['queued', 'rendering', 'spooling', 'paused_checkpoint'].includes(job.status)" type="del" label="إلغاء" icon="mdi-stop-circle-outline" :loading="actionBusy" :click="() => $emit('cancel')" />
        </div>
      </div>

      <div class="d-flex align-center gap-3 mt-1">
        <v-progress-linear
          :model-value="job.progress_pct || 0"
          :color="jobStatusColor(job.status)"
          :indeterminate="isJobActive && !(job.progress_pct > 0)"
          height="10"
          rounded="pill"
          bg-opacity="0.14"
          class="flex-grow-1 job-progress-bar"
          :class="{ 'is-active': isJobActive && (job.progress_pct || 0) > 0 }"
        />
        <span class="text-body-2 font-mono font-weight-bold progress-pct-label" :class="`text-${jobStatusColor(job.status)}`">
          {{ job.progress_pct || 0 }}%
        </span>
      </div>

      <v-alert v-if="job.error_message" type="error" variant="tonal" density="compact" class="rounded-lg mt-3 text-caption">
        <strong>سبب التعثّر:</strong> {{ job.error_message }}
      </v-alert>
    </div>

    <!-- Unified Core Filters (<auto-list>) -->
    <v-row dense class="align-center mb-1">
      <auto-list v-model="statusFilter" name="LocalTextOption" :objects="statusFilterOptions" :cols="governorates.length > 1 ? '6' : '12'" label="حالة المركز" icon="filter-variant" :add="false" :clearable="false" hide-details="auto" @update:model-value="onFilterChanged" />
      <auto-list v-if="governorates.length > 1" v-model="selectedGovId" name="LocalTextOption" :objects="govSelectItems" cols="6" label="المحافظة" icon="map-marker-radius-outline" :add="false" hide-details="auto" @update:model-value="onFilterChanged" />
    </v-row>

    <!-- Unified System Data Table (<custom-data-table>) with Server Pagination (10/page) & Search -->
    <div class="rounded-xl border-subtle overflow-hidden bg-surface">
      <custom-data-table
        ref="centersTableRef"
        :headers="centerHeaders" :items="centersTableItems" :getData="fetchCentersTable" :customLoading="loadingCenters"
        :pagination="true" :numbering="true" :search="true" :hasFilter="false" :log="false" :restore="false"
        :showSelect="false" :hasInfo="false" :ExportToExcel="false" :actions="true" :editItem="false"
        :actionList="(item) => getCenterActionList(item)" class="bg-transparent"
      >
        <template #item-slot="{ item, key, index }">
          <template v-if="key === 'numbering'">
            <span class="font-mono text-caption text-medium-emphasis">
              {{ ((pagination.current_page || 1) - 1) * (pagination.page_size || 10) + (index ?? 0) + 1 }}
            </span>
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
            <span v-if="item.seat_from || item.seat_to" class="font-mono text-caption">
              <bdi dir="ltr">{{ item.seat_from }}</bdi> ← <bdi dir="ltr">{{ item.seat_to }}</bdi>
            </span>
            <span v-else class="text-caption text-medium-emphasis">—</span>
          </template>

          <template v-else-if="key === 'total_sheets'">
            <span class="font-mono text-body-2">{{ item.total_sheets }}</span>
          </template>

          <template v-else-if="key === 'total_elapsed_ms'">
            <span class="font-mono text-caption text-medium-emphasis">
              {{ item.total_elapsed_ms > 0 ? `${(item.total_elapsed_ms / 1000).toFixed(1)}s` : '—' }}
            </span>
          </template>

          <template v-else-if="key === 'status'">
            <v-chip label size="small" :color="itemStatusColor(item.status)" variant="tonal" class="font-weight-medium">
              {{ centerStatusLabel(item) }}
            </v-chip>
          </template>
        </template>
      </custom-data-table>
    </div>

    <!-- Unified Sub-Dialog for Inspecting One Center's Envelopes -->
    <CustomDialog
      v-model="envelopesDialogOpen"
      width="860"
      height="74vh"
      :title="`مظاريف المركز — ${inspectedCenter?.center_name || ''}`"
      :subTitle="inspectedCenter ? `${inspectedCenter.envelopes_count} مظروف • ${inspectedCenter.total_sheets} ورقة` : ''"
    >
      <div class="px-4 py-3">
        <div class="rounded-xl border-subtle overflow-hidden bg-surface">
          <custom-data-table
            :headers="envelopeHeaders" :items="inspectedItemsTable" :getData="reloadInspectedCenterItems" :customLoading="loadingCenterItems"
            :pagination="false" :numbering="true" :search="false" :hasFilter="false" :log="false" :restore="false"
            :showSelect="false" :hasInfo="false" :ExportToExcel="false" :actions="true" :editItem="false"
            :actionList="(it) => getEnvelopeActionList(it)" class="bg-transparent"
          >
            <template #item-slot="{ item, key, index }">
              <template v-if="key === 'numbering'">
                <span class="font-mono text-caption text-medium-emphasis">{{ (index ?? 0) + 1 }}</span>
              </template>
              <template v-else-if="key === 'envelope_code'">
                <span class="font-mono text-body-2 font-weight-medium">{{ item.envelope_code }}</span>
                <div v-if="item.error" class="text-caption text-error mt-1">{{ item.error }}</div>
              </template>
              <template v-else-if="key === 'seat_range'">
                <span class="font-mono text-caption"><bdi dir="ltr">{{ item.seat_from }}</bdi> ← <bdi dir="ltr">{{ item.seat_to }}</bdi></span>
              </template>
              <template v-else-if="key === 'sheets'">
                <span class="font-mono text-body-2">{{ item.sheets }}</span>
              </template>
              <template v-else-if="key === 'elapsed_ms'">
                <span class="font-mono text-caption text-medium-emphasis">{{ item.elapsed_ms ? `${(item.elapsed_ms / 1000).toFixed(1)}s` : '—' }}</span>
              </template>
              <template v-else-if="key === 'status'">
                <v-chip label size="small" :color="itemStatusColor(item.status)" variant="tonal" class="font-weight-medium">
                  {{ itemStatusLabel(item.status) }}
                </v-chip>
              </template>
            </template>
          </custom-data-table>
        </div>
      </div>

      <template #actions>
        <div class="w-100 d-flex align-center justify-space-between flex-wrap gap-2">
          <custom-btn
            v-if="inspectedCenter?.can_download_center"
            type="add"
            label="تنزيل ملفات هذا المركز"
            icon="mdi-download-outline"
            :click="() => downloadOneCenter(inspectedCenter)"
          />
          <span v-else />
          <custom-btn type="cancel" label="إغلاق" elevation="0" :click="() => { envelopesDialogOpen = false }" />
        </div>
      </template>
    </CustomDialog>
  </div>
</template>

<script setup>
import { computed, getCurrentInstance, ref, watch } from 'vue'
import { directPrintService } from '@/services/directPrintService'
import {
  CENTER_STATUS_FILTER_OPTIONS as statusFilterOptions,
  JOB_CENTERS_TABLE_HEADERS as centerHeaders,
  JOB_CENTER_ITEMS_HEADERS as envelopeHeaders,
  centerStatusLabel,
  formatBytes,
  formatEtaSeconds,
  itemStatusColor,
  itemStatusLabel,
  jobStatusColor,
  jobStatusLabel,
  mergeRowsInPlace,
} from '@/utils/directPrintJobHelpers'

const props = defineProps({
  job: { type: Object, required: true },
  refreshTick: { type: Number, default: 0 },
  actionBusy: { type: Boolean, default: false },
  confirming: { type: Boolean, default: false },
  downloadingPdf: { type: Boolean, default: false },
})

const emit = defineEmits(['download-pdf', 'pause', 'resume', 'cancel', 'confirm', 'retry-envelope', 'retry-center'])
const { proxy } = getCurrentInstance()

const centersTableRef = ref(null)
const centers = ref([])
const governorates = ref([])
const pagination = ref({ count: 0, num_pages: 1, current_page: 1, page_size: 10 })
const statusFilter = ref('all')
const selectedGovId = ref(null)
const currentSearch = ref('')
const loadingCenters = ref(false)
let silentCentersInFlight = false
let silentItemsInFlight = false

const envelopesDialogOpen = ref(false)
const inspectedCenter = ref(null)
const inspectedItems = ref([])
const loadingCenterItems = ref(false)

const govSelectItems = computed(() => [
  { text: 'جميع المحافظات', value: null },
  ...governorates.value.map((g) => ({ text: g.name, value: g.id })),
])
const isJobActive = computed(() => ['queued', 'rendering', 'spooling'].includes(props.job?.status))
const canResumeJob = computed(() => {
  if (typeof props.job?.can_resume === 'boolean') return props.job.can_resume
  return ['paused_checkpoint', 'cancelled', 'partially_failed', 'failed'].includes(props.job?.status)
    && Number(props.job?.completed_envelopes || 0) < Number(props.job?.total_envelopes || 0)
})
const etaText = computed(() => formatEtaSeconds(props.job?.eta_seconds))
const centersTableItems = computed(() => ({ results: centers.value, pagination: pagination.value }))
const inspectedItemsTable = computed(() => ({
  results: inspectedItems.value,
  pagination: { count: inspectedItems.value.length, num_pages: 1, current_page: 1, page_size: Math.max(10, inspectedItems.value.length) },
}))

function notifyError(msg) {
  if (proxy?.$alert) proxy.$alert('errorData', { message: msg })
}

async function fetchCentersTable(tableArg = null, { silent = false } = {}) {
  if (!props.job?.id) return centersTableItems.value
  if (silent && (silentCentersInFlight || loadingCenters.value)) return centersTableItems.value
  const p = tableArg?.params || {}
  if (Object.prototype.hasOwnProperty.call(p, 'search')) currentSearch.value = String(p.search || '').trim()
  const page = Number(p.page || pagination.value.current_page || 1)
  const pageSize = Number(p.page_size || p.perPage || pagination.value.page_size || 10)
  if (silent) silentCentersInFlight = true
  else loadingCenters.value = true
  try {
    const res = await directPrintService.getPrintJobCenters(props.job.id, {
      page, page_size: pageSize, search: currentSearch.value, status: statusFilter.value,
      ...(selectedGovId.value ? { governorate_id: selectedGovId.value } : {}),
    })
    const fresh = res?.results || []
    centers.value = silent ? mergeRowsInPlace(centers.value, fresh, 'site_key') : fresh
    if (res?.pagination) {
      pagination.value = res.pagination
      if (centersTableRef.value?.params && res.pagination.current_page) {
        centersTableRef.value.params.page = res.pagination.current_page
      }
    }
    if (Array.isArray(res?.governorates)) governorates.value = res.governorates
  } catch (err) {
    if (!silent) notifyError(err?.response?.data?.message || 'تعذّر تحميل قائمة المراكز للمهمة.')
  } finally {
    if (silent) silentCentersInFlight = false
    else loadingCenters.value = false
  }
  return centersTableItems.value
}

function onFilterChanged() {
  pagination.value = { ...pagination.value, current_page: 1 }
  if (centersTableRef.value?.params) centersTableRef.value.params.page = 1
  fetchCentersTable({ params: { page: 1, page_size: pagination.value.page_size || 10, search: currentSearch.value } })
}

async function openCenterEnvelopesDialog(centerRow) {
  inspectedCenter.value = centerRow
  inspectedItems.value = []
  envelopesDialogOpen.value = true
  await reloadInspectedCenterItems()
}

async function reloadInspectedCenterItems(_tableArg = null, { silent = false } = {}) {
  if (!props.job?.id || !inspectedCenter.value?.site_key) return inspectedItemsTable.value
  if (silent && (silentItemsInFlight || loadingCenterItems.value)) return inspectedItemsTable.value
  if (silent) silentItemsInFlight = true
  else loadingCenterItems.value = true
  try {
    const res = await directPrintService.getPrintJobCenterItems(props.job.id, inspectedCenter.value.site_key)
    const fresh = res?.results || []
    inspectedItems.value = silent ? mergeRowsInPlace(inspectedItems.value, fresh, 'envelope_id') : fresh
  } catch (err) {
    if (!silent) notifyError(err?.response?.data?.message || 'تعذّر تحميل مظاريف المركز.')
  } finally {
    if (silent) silentItemsInFlight = false
    else loadingCenterItems.value = false
  }
  return inspectedItemsTable.value
}

async function downloadOneCenter(grp) {
  try {
    await directPrintService.triggerStreamDownload(props.job.id, { kind: 'center', siteKey: grp.site_key })
  } catch (err) {
    notifyError(err?.response?.data?.message || 'تعذّر تنزيل ملفات المركز.')
  }
}

async function downloadOneEnvelope(it) {
  try {
    await directPrintService.triggerStreamDownload(props.job.id, { kind: 'envelope', envelopeId: it.envelope_id })
  } catch (err) {
    notifyError(err?.response?.data?.message || 'تعذّر تنزيل ملف المظروف.')
  }
}

function getCenterActionList(item) {
  const actions = [
    { title_ar: `استعراض مظاريف المركز (${item.envelopes_count || 0})`, title_en: 'Inspect Center Envelopes', click: () => openCenterEnvelopesDialog(item) },
  ]
  if (item.can_download_center) {
    actions.push({ title_ar: 'تنزيل ملفات المركز الآن', title_en: 'Download Center Package', click: () => downloadOneCenter(item) })
  }
  if (item.failed_count > 0) {
    actions.push({ title_ar: `إعادة محاولة المتعثّر (${item.failed_count})`, title_en: 'Retry Failed Envelopes', click: () => emit('retry-center', item.site_key) })
  }
  return actions
}

function getEnvelopeActionList(it) {
  const actions = []
  if (it.has_pdf) {
    actions.push({ title_ar: 'تنزيل PDF المظروف', title_en: 'Download Envelope PDF', click: () => downloadOneEnvelope(it) })
  }
  if (it.status === 'failed') {
    actions.push({ title_ar: 'إعادة محاولة المظروف', title_en: 'Retry Envelope', click: () => emit('retry-envelope', it.envelope_id) })
  }
  return actions
}

watch(() => props.job?.id, (newId) => {
  if (newId) {
    pagination.value = { count: 0, num_pages: 1, current_page: 1, page_size: 10 }
    fetchCentersTable({ params: { page: 1, page_size: 10 } })
  }
}, { immediate: true })

watch(() => props.refreshTick, () => {
  if (!props.job?.id) return
  fetchCentersTable(
    { params: { page: pagination.value.current_page || 1, page_size: pagination.value.page_size || 10, search: currentSearch.value } },
    { silent: true },
  )
  if (envelopesDialogOpen.value && inspectedCenter.value) reloadInspectedCenterItems(null, { silent: true })
})
</script>

<style scoped>
.border-subtle { border: 1px solid rgba(var(--v-border-color), 0.16); }
.gap-1 { gap: 4px; }
.gap-2 { gap: 8px; }
.gap-3 { gap: 12px; }
.progress-pct-label { min-width: 44px; text-align: end; font-variant-numeric: tabular-nums; }
.job-progress-bar :deep(.v-progress-linear__determinate) { transition: width 0.65s cubic-bezier(0.22, 1, 0.36, 1) !important; position: relative; overflow: hidden; border-radius: 999px; }
.job-progress-bar.is-active :deep(.v-progress-linear__determinate)::after { content: ''; position: absolute; inset: 0; width: 45%; background: linear-gradient(90deg, transparent 0%, rgba(255, 255, 255, 0.42) 50%, transparent 100%); animation: progressSweepRtl 1.8s ease-in-out infinite; }
@keyframes progressSweepRtl { 0% { right: -45%; } 100% { right: 110%; } }
@media (prefers-reduced-motion: reduce) { .job-progress-bar.is-active :deep(.v-progress-linear__determinate)::after { animation: none; } }
</style>
