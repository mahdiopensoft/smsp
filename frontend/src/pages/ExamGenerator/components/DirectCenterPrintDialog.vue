<template>
  <CustomDialog
    :model-value="modelValue"
    :width="activeJob || loadingInitialJob ? '980' : '800'"
    :height="activeJob || loadingInitialJob ? '88vh' : 'auto'"
    :title="dialogTitle"
    :subTitle="dialogSubtitle"
    @update:model-value="onDialogToggle"
  >
    <div class="px-5 py-4">
      <div v-if="loadingInitialJob && !activeJob" class="py-2">
        <v-skeleton-loader type="list-item-two-line" class="rounded-xl border-subtle mb-3 bg-surface" />
        <v-skeleton-loader type="table-heading, table-row-divider@5" class="rounded-xl border-subtle bg-surface" />
      </div>

      <template v-else-if="!activeJob">
        <!-- Calm Existing-Job Strip (blocks while running, warns when paused/stopped, offers resume) -->
        <div v-if="showExistingJobStrip" class="border-subtle rounded-xl px-4 py-3 mb-4 bg-surface d-flex align-center justify-space-between flex-wrap gap-2">
          <div class="d-flex flex-column gap-1">
            <div class="d-flex align-center gap-2 flex-wrap">
              <v-chip label size="small" :color="jobStatusColor(latestExamJob.status)" variant="tonal" class="font-weight-medium">
                {{ jobStatusLabel(latestExamJob) }}
              </v-chip>
              <span class="text-caption text-medium-emphasis">
                <strong class="font-mono text-high-emphasis">{{ latestExamJob.reference_code }}</strong>
                • {{ latestExamJob.document_track_display }} • {{ latestExamJob.progress_pct }}%
              </span>
            </div>
            <span v-if="isBlockingRunningJob" class="text-caption text-error">
              لا يمكن بدء مهمة جديدة أثناء تنفيذ المهمة الجارية — انتظر اكتمالها أو أوقفها مؤقتاً أولاً.
            </span>
            <span v-else-if="isStoppedReplaceableJob" class="text-caption text-warning">
              هذه المهمة موقفة ويمكن استئنافها؛ بدء مهمة جديدة سيحذفها مع ملفاتها نهائياً.
            </span>
          </div>
          <custom-btn type="show" variant="tonal" color="primary" label="العودة للمتابعة" icon="mdi-arrow-left" :click="() => attachToJob(latestExamJob.id)" />
        </div>

        <div v-if="govState.isPostReceiptLocked" class="border-subtle rounded-xl px-4 py-3 mb-4 bg-surface d-flex align-center gap-2 text-error">
          <v-icon size="20" color="error">mdi-lock-alert-outline</v-icon>
          <span class="text-body-2 font-weight-medium">{{ govState.lockReason }}</span>
        </div>

        <filter-fields label="إعدادات الطباعة والتغليف" class="pa-4 rounded-xl mb-3">
          <v-row dense class="align-center ga-y-1">
            <auto-list v-model="executionMode" name="LocalTextOption" :objects="executionModeOptions" cols="6" label="طريقة التنفيذ" icon="printer-pos-outline" :add="false" :clearable="false" hide-details="auto" />
            <auto-list v-model="documentTrack" name="LocalTextOption" :objects="trackOptions" cols="6" label="المحتوى المطلوب طباعته" icon="file-document-multiple-outline" :add="false" :clearable="false" hide-details="auto" @update:model-value="onTrackChange" />

            <template v-if="executionMode === 'direct_printer'">
              <auto-list v-model="selectedPrinterId" name="LocalTextOption" :objects="printerOptions" cols="8" label="الطابعة المباشرة المستهدفة (LAN / محلي)" icon="printer-wireless" :add="false" :clearable="false" hide-details="auto" />
              <v-col cols="12" sm="4" class="py-2">
                <custom-btn type="show" variant="tonal" color="primary" label="إدارة الطابعات" icon="mdi-cog-outline" class="w-100" :click="() => $emit('open-printers')" />
              </v-col>
            </template>
            <auto-list v-else v-model="packagingMode" name="LocalTextOption" :objects="packagingModeOptions" cols="12" label="هيكل تنظيم وتسمية المجلدات والملفات (ZIP)" icon="folder-zip-outline" :add="false" :clearable="false" hide-details="auto" />

            <auto-list v-if="documentTrack !== 'envelope_covers'" v-model="paperLayout" name="LocalTextOption" :objects="paperLayoutOptions" :cols="executionMode === 'direct_printer' ? '4' : '6'" label="مقاس الورقة" icon="page-layout-body" :add="false" :clearable="false" hide-details="auto" />
            <auto-list v-if="documentTrack !== 'envelope_covers'" v-model="reportPlacement" name="LocalTextOption" :objects="reportOptions" :cols="executionMode === 'direct_printer' ? '4' : '6'" label="صفحة تقرير المظروف" icon="clipboard-text-outline" :add="false" :clearable="false" hide-details="auto" />
            <auto-list v-if="executionMode === 'direct_printer'" v-model="pausePolicy" name="LocalTextOption" :objects="pauseOptions" cols="4" label="سلوك التوقف بين المظاريف" icon="pause-circle-outline" :add="false" :clearable="false" hide-details="auto" />
          </v-row>
        </filter-fields>

        <DirectPrintReprintReasonBox v-if="needsReprintReason" v-model:reason="reprintReason" v-model:notes="reprintNotes" :envelopes-count="reprintEnvelopesCount || govState.estimatedCount" />

        <div class="d-flex align-center gap-2 text-caption text-medium-emphasis px-1">
          <v-icon size="16" color="secondary">mdi-information-outline</v-icon>
          <span>تستمر المعالجة في الخلفية حتى عند تحديث الصفحة، وتبقى المظاريف «قيد الطباعة» لحين تأكيد خروج الأوراق سليمة.</span>
        </div>
      </template>

      <DirectPrintJobMonitor
        v-else
        :job="activeJob" :refresh-tick="monitorRefreshTick" :action-busy="actionBusy"
        :confirming="confirming" :downloading-pdf="downloadingPdf"
        @download-pdf="downloadArchive" @pause="pauseJob" @resume="resumeJob" @cancel="cancelJob"
        @confirm="confirmJobOutput" @retry-envelope="retryOneEnvelope" @retry-center="retryOneCenter"
      />

      <!-- Hidden Offscreen Master Template Staging Container -->
      <div v-if="stagingTemplates" ref="stagingHostRef" class="offscreen-vdp-stager" aria-hidden="true">
        <div v-for="ver in stagedVersions" :key="`stg-${ver.versionId}`" class="packet-sheet-page">
          <div v-if="documentTrack === 'omr_sheets'" class="omr-sheet-frame">
            <YemeniMinistrySheet
              :layout-mode="paperLayout === 'full_a4' ? 'full_a4' : 'compact_a5'"
              student-name="قالب قياس" seat-number="100000" serial-number="100"
              :model-code="ver.versionCode" :exam-subject="headerMeta.subjectName" :subject-code="headerMeta.subjectCode"
              :exam-stage-title="headerMeta.stageTitle" :exam-year="headerMeta.examYear" :emblem-type="headerMeta.emblemType" :ministry-name="headerMeta.ministryName"
              center-name="مركز" center-code="100" envelope-no="1" governorate="محافظة" directorate="مديرية"
              barcode-value="EXAM_1_VER_A_SEAT_100000" qr-value="1P.1N100000"
              :total-questions="ver.omrCount" :sections="ver.omrSections" :interactive="false"
            />
          </div>
          <div v-else class="question-paper-frame">
            <YemeniOfficialQuestionPaper
              :exam-title="exam?.title || ''" :exam-subject="headerMeta.subjectName" :stage-title="headerMeta.stageTitle" :exam-year="headerMeta.examYear"
              governorate="محافظة" directorate="مديرية" center-name="مركز" center-code="100" envelope-no="1"
              student-name="قالب قياس" seat-number="100000" secret-number="100"
              :model-code="ver.versionCode" :reference-code="ver.versionCode"
              :total-score="ver.totalMarks" :questions="ver.questions"
              :default-layout="paperLayout === 'a4' ? 'a4' : 'a3'"
              :is-blank-mode="false" :hide-toolbar="true" :show-student-bar="true"
            />
          </div>
        </div>
      </div>
    </div>

    <template #actions>
      <div class="w-100 d-flex align-center justify-space-between flex-wrap gap-2">
        <custom-btn v-if="activeJob && ['completed', 'cancelled', 'paused_checkpoint', 'failed', 'awaiting_confirmation', 'partially_failed'].includes(activeJob.status)" type="refresh" label="إعداد مهمة طباعة جديدة" :click="resetJobView" />
        <custom-btn v-else-if="!activeJob && !loadingInitialJob && executionMode !== 'direct_printer' && !stagingText" type="show" variant="text" color="secondary" label="إدارة الطابعات" icon="mdi-printer-settings" :click="() => $emit('open-printers')" />
        <span v-else class="text-caption text-medium-emphasis">{{ stagingText }}</span>

        <div class="d-flex align-center gap-2">
          <custom-btn type="cancel" :label="activeJob || loadingInitialJob ? 'إغلاق' : 'إلغاء'" elevation="0" :click="() => onDialogToggle(false)" />
          <custom-btn v-if="!activeJob && !loadingInitialJob" type="add" :color="needsReprintReason ? 'warning' : 'primary'" :icon="executionMode === 'direct_printer' ? 'mdi-printer-pos-outline' : 'mdi-folder-zip-outline'" :label="startButtonLabel" :loading="submitting" :disabled="isBlockingRunningJob || govState.isPostReceiptLocked || !reprintNotesValid || (executionMode === 'direct_printer' && !selectedPrinterId)" :click="startPrintJob" />
        </div>
      </div>
    </template>
  </CustomDialog>

  <confirm-dialog v-model="replaceConfirmDialog" type="warning" title="استبدال المهمة السابقة الموقفة" :message="replaceConfirmMessage" text_right="نعم، حذف السابقة والبدء" text_left="تراجع" @confirm="executeStartPrintJob(true)" />
</template>

<script setup>
import { ref, computed, watch, nextTick, onBeforeUnmount, getCurrentInstance } from 'vue'
import YemeniMinistrySheet from '@/components/omr_templates/YemeniMinistrySheet.vue'
import YemeniOfficialQuestionPaper from '@/components/omr_templates/YemeniOfficialQuestionPaper.vue'
import DirectPrintJobMonitor from './DirectPrintJobMonitor.vue'
import DirectPrintReprintReasonBox from './DirectPrintReprintReasonBox.vue'
import { directPrintService } from '@/services/directPrintService'
import { waitForPrintReady } from '@/utils/waitForPrintReady'
import { assembleVdpTemplatesFromCache, buildOmrLayoutSignature, extractAndCacheVdpReps, planVdpStagingReps } from '@/utils/envelopeTemplateExport'
import { buildCenterVdpExtraCss, loadAllExamVersionsForStaging, resolveExamPrintHeaderMeta } from '@/utils/directPrintTemplateStager'
import {
  DOCUMENT_TRACK_OPTIONS as trackOptions, EXECUTION_MODE_OPTIONS as executionModeOptions,
  PACKAGING_MODE_OPTIONS as packagingModeOptions, PAUSE_POLICY_OPTIONS as pauseOptions,
  REPORT_PLACEMENT_OPTIONS as reportOptions, RUNNING_JOB_STATUSES, STOPPED_REPLACEABLE_JOB_STATUSES,
  buildDirectPrintSubmitPayload, buildPaperLayoutOptions, buildPrinterOptions,
  buildReplaceStoppedJobMessage, detectDirectPrintGovernance, jobStatusColor, jobStatusLabel,
  persistExamActivePrintJobId, resolveDirectPrintDialogHeading,
} from '@/utils/directPrintJobHelpers'

const props = defineProps({
  modelValue: { type: Boolean, default: false }, exam: { type: Object, default: null },
  jobScope: { type: String, default: 'exam_center' }, centerItem: { type: Object, default: null },
  envelope: { type: Object, default: null }, scopeFilters: { type: Object, default: () => ({}) },
  initialTrack: { type: String, default: 'questions' }, initialJobId: { type: [Number, String], default: null },
})
const emit = defineEmits(['update:modelValue', 'open-printers', 'job-updated', 'job-confirmed'])
const { proxy } = getCurrentInstance()

const executionMode = ref('master_pdf'); const packagingMode = ref('zip_by_envelope')
const documentTrack = ref('questions'); const paperLayout = ref('a3')
const reportPlacement = ref('end'); const pausePolicy = ref('none')
const selectedPrinterId = ref(null); const printers = ref([])
const submitting = ref(false); const stagingTemplates = ref(false); const stagingText = ref('')
const stagedVersions = ref([]); const stagingHostRef = ref(null)
const activeJob = ref(null); const loadingInitialJob = ref(false); const userChoseNewSetup = ref(false)
const latestExamJob = ref(null); const replaceConfirmDialog = ref(false)
const monitorRefreshTick = ref(0); const actionBusy = ref(false); const confirming = ref(false)
const downloadingPdf = ref(false); const autoDownloadedJobId = ref(null)
const reprintReason = ref('damaged'); const reprintNotes = ref('')
const reprintRequiredFromServer = ref(false); const reprintEnvelopesCount = ref(0)
let pollTimer = null

const paperLayoutOptions = computed(() => buildPaperLayoutOptions(documentTrack.value))
const printerOptions = computed(() => buildPrinterOptions(printers.value))
const headerMeta = computed(() => resolveExamPrintHeaderMeta(props.exam))
const dialogHeading = computed(() => resolveDirectPrintDialogHeading({
  activeJob: activeJob.value, loadingInitialJob: loadingInitialJob.value, initialJobId: props.initialJobId,
  userChoseNewSetup: userChoseNewSetup.value, jobScope: props.jobScope, envelope: props.envelope, centerItem: props.centerItem, exam: props.exam,
}))
const dialogTitle = computed(() => dialogHeading.value.title)
const dialogSubtitle = computed(() => dialogHeading.value.subtitle)
const isBlockingRunningJob = computed(() => RUNNING_JOB_STATUSES.includes(latestExamJob.value?.status))
const isStoppedReplaceableJob = computed(() => STOPPED_REPLACEABLE_JOB_STATUSES.includes(latestExamJob.value?.status))
const showExistingJobStrip = computed(() => Boolean(latestExamJob.value && latestExamJob.value.status !== 'completed'))
const replaceConfirmMessage = computed(() => buildReplaceStoppedJobMessage(latestExamJob.value))
const govState = computed(() => detectDirectPrintGovernance({
  exam: props.exam, jobScope: props.jobScope, envelope: props.envelope, centerItem: props.centerItem, documentTrack: documentTrack.value,
}))
const needsReprintReason = computed(() => !govState.value.isPostReceiptLocked && (govState.value.needsReprintReason || reprintRequiredFromServer.value))
const reprintNotesValid = computed(() => !needsReprintReason.value || String(reprintNotes.value || '').trim().length >= 5)
const startButtonLabel = computed(() => (needsReprintReason.value
  ? (executionMode.value === 'direct_printer' ? 'إعادة الإرسال للطابعة (موثّقة)' : 'بدء إعادة الطباعة الموثّقة (ZIP)')
  : (executionMode.value === 'direct_printer' ? 'بدء الإرسال للطابعة' : 'بدء التوليد والتغليف (ZIP)')))

function notify(msg, type = 'success') { if (proxy?.$alert) proxy.$alert(type === 'error' ? 'errorData' : type, { message: msg }) }
function persistActiveJobId(id) { persistExamActivePrintJobId(props.exam?.id, id) }
function onTrackChange(val) { paperLayout.value = val === 'omr_sheets' ? 'compact_a5' : 'a3'; reprintRequiredFromServer.value = false; reprintEnvelopesCount.value = 0 }
function stopPolling() { if (pollTimer) { clearTimeout(pollTimer); pollTimer = null } }

async function pollSummaryOnce() {
  stopPolling()
  if (!activeJob.value?.id || !props.modelValue) return
  try {
    const res = await directPrintService.getPrintJobSummary(activeJob.value.id)
    if (res?.job) {
      const prevDone = activeJob.value.completed_envelopes
      const prevStatus = activeJob.value.status
      const prevEnv = activeJob.value.current_envelope_code
      activeJob.value = res.job
      if (prevDone !== res.job.completed_envelopes || prevStatus !== res.job.status || prevEnv !== res.job.current_envelope_code) {
        monitorRefreshTick.value += 1
        emit('job-updated', res.job)
      }
      if (res.job.execution_mode === 'master_pdf' && res.job.has_download_pdf && autoDownloadedJobId.value !== res.job.id && prevStatus !== res.job.status) {
        autoDownloadedJobId.value = res.job.id
        downloadArchive()
      }
      if (['queued', 'rendering', 'spooling'].includes(res.job.status)) {
        pollTimer = setTimeout(pollSummaryOnce, 1200)
      }
    }
  } catch (err) {
    console.error('Failed polling print job summary:', err)
  }
}

async function attachToJob(jobId) {
  if (!jobId) return
  userChoseNewSetup.value = false
  try {
    const res = await directPrintService.getPrintJobSummary(jobId)
    if (res?.job) {
      activeJob.value = res.job
      autoDownloadedJobId.value = res.job.has_download_pdf ? res.job.id : null
      persistActiveJobId(res.job.id)
      monitorRefreshTick.value += 1
      pollSummaryOnce()
    }
  } catch (err) {
    console.error('Failed loading existing print job:', err)
  }
}

async function loadActivePrintersAndJobs() {
  try {
    const [pRes, jRes] = await Promise.all([
      directPrintService.getPrinters({ active_only: '1' }),
      props.exam?.id ? directPrintService.getPrintJobs({ exam_id: props.exam.id, limit: 1 }) : Promise.resolve({ results: [] }),
    ])
    printers.value = pRes?.results || []
    latestExamJob.value = (jRes?.results || [])[0] || null
    if (printers.value.length && (!selectedPrinterId.value || !printers.value.some((p) => p.id === selectedPrinterId.value))) {
      selectedPrinterId.value = (printers.value.find((p) => p.is_default) || printers.value[0]).id
    } else if (!printers.value.length) {
      executionMode.value = 'master_pdf'
      selectedPrinterId.value = null
    }
  } catch (err) {
    console.error('Failed loading printers or active jobs:', err)
  }
}

function startPrintJob() {
  if (!props.exam?.id || submitting.value) return
  if (isBlockingRunningJob.value) { notify('توجد مهمة طباعة جارية حالياً لهذا الاختبار؛ يرجى الانتظار حتى تكتمل أو إيقافها مؤقتاً أولاً.', 'error'); return }
  if (isStoppedReplaceableJob.value) { replaceConfirmDialog.value = true; return }
  executeStartPrintJob(false)
}

async function executeStartPrintJob(replaceStopped = false) {
  if (!props.exam?.id || submitting.value) return
  submitting.value = true
  try {
    let tplBundle = { templates: {}, slot_boxes: {}, extra_css: '', width_mm: 420, height_mm: 297 }
    if (documentTrack.value !== 'envelope_covers') {
      stagingText.value = 'جاري تجهيز النماذج الأساسية الفريدة...'
      const allVersions = await loadAllExamVersionsForStaging(props.exam.id)
      if (!allVersions.length) { notify('لا توجد نماذج أسئلة معتمدة لهذا الاختبار.', 'error'); return }
      const isOmr = documentTrack.value === 'omr_sheets'
      const isOmrA4 = paperLayout.value === 'full_a4'
      const isA3 = paperLayout.value !== 'a4'
      const extraCss = buildCenterVdpExtraCss(props.exam, documentTrack.value, paperLayout.value)
      const plan = planVdpStagingReps(allVersions, {
        examId: props.exam.id, isOmr, layoutKey: paperLayout.value, getOmrSig: (v) => buildOmrLayoutSignature(v.omrCount, v.omrSections),
      })
      if (plan.missingReps.length > 0) {
        stagedVersions.value = plan.missingReps
        stagingTemplates.value = true
        await nextTick()
        await waitForPrintReady(stagingHostRef.value)
        extractAndCacheVdpReps(stagingHostRef.value, plan.missingReps, { isOmr, isA3, isA4: isOmrA4, exam: props.exam, extraCss })
        stagingTemplates.value = false
      }
      tplBundle = assembleVdpTemplatesFromCache(allVersions, plan, { isOmr, isA3, isA4: isOmrA4, extraCss })
    }
    stagingText.value = 'جاري إرسال المهمة لطابور المعالجة...'
    const payload = buildDirectPrintSubmitPayload({
      examId: props.exam.id, executionMode: executionMode.value, packagingMode: packagingMode.value,
      jobScope: props.jobScope, documentTrack: documentTrack.value, paperLayout: paperLayout.value,
      reportPlacement: reportPlacement.value, pausePolicy: pausePolicy.value, replaceStopped,
      selectedPrinterId: selectedPrinterId.value, tplBundle, envelope: props.envelope,
      centerItem: props.centerItem, scopeFilters: props.scopeFilters,
      reprintReason: needsReprintReason.value ? reprintReason.value : '',
      reprintNotes: needsReprintReason.value ? reprintNotes.value : '',
    })
    const res = await directPrintService.submitPrintJob(payload)
    activeJob.value = res?.job || null
    latestExamJob.value = activeJob.value
    autoDownloadedJobId.value = null
    if (activeJob.value?.id) persistActiveJobId(activeJob.value.id)
    monitorRefreshTick.value += 1
    emit('job-updated', activeJob.value)
    pollSummaryOnce()
  } catch (err) {
    const errData = err?.response?.data || {}
    if (errData.existing_job) latestExamJob.value = errData.existing_job
    if (errData.code === 'STOPPED_JOB_CONFIRM_REQUIRED') { replaceConfirmDialog.value = true; return }
    if (errData.code === 'REPRINT_REASON_REQUIRED') {
      reprintRequiredFromServer.value = true
      reprintEnvelopesCount.value = Number(errData.reprint_envelopes_count || 0)
      notify(errData.message || 'يرجى تحديد سبب وكتابة مبرّر إعادة الطباعة للمتابعة.', 'warning')
      return
    }
    notify(errData.message || err.message || 'تعذّر بدء مهمة الطباعة.', 'error')
  } finally { stagingTemplates.value = false; stagingText.value = ''; submitting.value = false }
}

async function runJobControl(apiCall, fallbackErr, { pausePoll = false, resumePoll = false } = {}) {
  if (!activeJob.value?.id) return
  actionBusy.value = true
  try {
    activeJob.value = (await apiCall(activeJob.value.id))?.job || activeJob.value
    if (pausePoll) stopPolling()
    monitorRefreshTick.value += 1; emit('job-updated', activeJob.value)
    if (resumePoll) pollSummaryOnce()
  } catch (err) { notify(err?.response?.data?.message || fallbackErr, 'error') } finally { actionBusy.value = false }
}
const pauseJob = () => runJobControl(directPrintService.pausePrintJob, 'تعذّر إيقاف المهمة مؤقتاً.', { pausePoll: true })
const resumeJob = () => runJobControl(directPrintService.resumePrintJob, 'تعذّر استئناف المهمة.', { resumePoll: true })
const cancelJob = () => runJobControl(directPrintService.cancelPrintJob, 'تعذّر إلغاء المهمة.', { pausePoll: true })

async function retryOneEnvelope(envId) {
  if (!activeJob.value?.id) return
  try { activeJob.value = (await directPrintService.retryPrintJobEnvelope(activeJob.value.id, envId))?.job || activeJob.value; pollSummaryOnce() }
  catch (err) { notify(err?.response?.data?.message || 'تعذّر إعادة المحاولة.', 'error') }
}

async function retryOneCenter(siteKey) {
  if (!activeJob.value?.id) return
  try { activeJob.value = (await directPrintService.retryPrintJobCenter(activeJob.value.id, siteKey))?.job || activeJob.value; pollSummaryOnce() }
  catch (err) { notify(err?.response?.data?.message || 'تعذّر إعادة محاولة المركز.', 'error') }
}

async function confirmJobOutput() {
  if (!activeJob.value?.id) return
  confirming.value = true
  try {
    const res = await directPrintService.confirmPrintJobPrinted(activeJob.value.id)
    activeJob.value = res?.job || activeJob.value; monitorRefreshTick.value += 1
    notify(res?.message || 'تم تأكيد وتوثيق خروج الأوراق سليمة.')
    emit('job-confirmed', { job: activeJob.value, envelopes: res?.envelopes || [] })
  } catch (err) { notify(err?.response?.data?.message || 'تعذّر تأكيد الطباعة.', 'error') } finally { confirming.value = false }
}

async function downloadArchive() {
  if (!activeJob.value?.id) return
  downloadingPdf.value = true
  try { await directPrintService.triggerStreamDownload(activeJob.value.id, { kind: 'archive' }) }
  catch (err) { notify('تعذّر تنزيل حزمة الطباعة.', 'error') } finally { downloadingPdf.value = false }
}

function resetJobView() { stopPolling(); userChoseNewSetup.value = true; activeJob.value = null; persistActiveJobId(null); loadActivePrintersAndJobs() }
function onDialogToggle(val) { if (!val) stopPolling(); emit('update:modelValue', val) }

watch(() => props.modelValue, async (open) => {
  if (!open) { stopPolling(); loadingInitialJob.value = false; userChoseNewSetup.value = false; return }
  userChoseNewSetup.value = false; activeJob.value = null
  reprintReason.value = 'damaged'; reprintNotes.value = ''
  reprintRequiredFromServer.value = false; reprintEnvelopesCount.value = 0
  documentTrack.value = props.initialTrack || 'questions'
  paperLayout.value = documentTrack.value === 'omr_sheets' ? 'compact_a5' : 'a3'
  packagingMode.value = 'zip_by_envelope'
  if (props.initialJobId) {
    loadingInitialJob.value = true
    try { await Promise.all([attachToJob(props.initialJobId), loadActivePrintersAndJobs()]) }
    finally { loadingInitialJob.value = false }
  } else { loadingInitialJob.value = false; await loadActivePrintersAndJobs() }
})

defineExpose({ reloadPrinters: loadActivePrintersAndJobs })
onBeforeUnmount(stopPolling)
</script>

<style scoped>
.border-subtle { border: 1px solid rgba(var(--v-border-color), 0.16); }
.offscreen-vdp-stager { position: fixed; left: -9999px; top: 0; width: 420mm; visibility: hidden; pointer-events: none; z-index: -1; }
.gap-1 { gap: 4px; }
.gap-2 { gap: 8px; }
</style>
