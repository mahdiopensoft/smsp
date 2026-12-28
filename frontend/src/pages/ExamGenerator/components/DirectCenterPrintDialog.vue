<template>
  <CustomDialog
    :model-value="modelValue"
    width="860"
    height="84vh"
    :title="dialogTitle"
    :subTitle="dialogSubtitle"
    @update:model-value="onDialogToggle"
  >
    <div class="px-5 py-3">
      <filter-fields
        v-if="!activeJob"
        label="إعدادات الطباعة السريعة والإرسال المباشر (PDF Form XObject VDP)"
        class="border-subtle pa-4 rounded-xl mb-3"
      >
        <v-row dense class="align-center">
          <auto-list v-model="executionMode" name="LocalTextOption" :objects="executionModeOptions" cols="6" label="طريقة التنفيذ" icon="printer-pos-outline" :add="false" :clearable="false" hide-details="auto" />
          <auto-list v-model="documentTrack" name="LocalTextOption" :objects="trackOptions" cols="6" label="المحتوى المطلوب طباعته" icon="file-document-multiple-outline" :add="false" :clearable="false" hide-details="auto" @update:model-value="onTrackChange" />

          <template v-if="executionMode === 'direct_printer'">
            <auto-list v-model="selectedPrinterId" name="LocalTextOption" :objects="printerOptions" cols="8" label="الطابعة المباشرة المستهدفة (LAN / محلي)" icon="printer-wireless" :add="false" :clearable="false" hide-details="auto" />
            <v-col cols="12" sm="4" class="py-2">
              <custom-btn type="show" label="إدارة الطابعات" icon="mdi-cog-outline" class="w-100" :click="() => $emit('open-printers')" />
            </v-col>
          </template>

          <auto-list v-if="documentTrack !== 'envelope_covers'" v-model="paperLayout" name="LocalTextOption" :objects="paperLayoutOptions" :cols="executionMode === 'direct_printer' ? '4' : '6'" label="مقاس الورقة" icon="page-layout-body" :add="false" :clearable="false" hide-details="auto" />
          <auto-list v-if="documentTrack !== 'envelope_covers'" v-model="reportPlacement" name="LocalTextOption" :objects="reportOptions" :cols="executionMode === 'direct_printer' ? '4' : '6'" label="صفحة تقرير المظروف" icon="clipboard-text-outline" :add="false" :clearable="false" hide-details="auto" />
          <auto-list v-if="executionMode === 'direct_printer'" v-model="pausePolicy" name="LocalTextOption" :objects="pauseOptions" cols="4" label="سلوك التوقف بين المظاريف" icon="pause-circle-outline" :add="false" :clearable="false" hide-details="auto" />
          <v-col v-if="executionMode !== 'direct_printer' && !printers.length" cols="12" class="d-flex justify-end pt-1">
            <custom-btn type="show" label="تعريف طابعة شبكة محلية للإرسال المباشر" icon="mdi-printer-wireless" :click="() => $emit('open-printers')" />
          </v-col>
        </v-row>

        <v-alert type="info" variant="tonal" density="compact" class="rounded-xl mt-3 text-caption">
          <strong>محرك الختم السريع (XObject VDP):</strong>
          يُرسم كل نموذج فريد مرة واحدة فقط ككائن مشترك في الـ PDF وتُختم بيانات الطلاب فوقه في ثوانٍ؛
          وتبقى حالة المظاريف <strong>«قيد الطباعة»</strong> لحين ضغطك على <strong>«تأكيد خروج الأوراق سليمة»</strong>.
        </v-alert>
      </filter-fields>

      <DirectPrintJobMonitor
        v-else
        :job="activeJob"
        :action-busy="actionBusy"
        :confirming="confirming"
        :downloading-pdf="downloadingPdf"
        @download-pdf="downloadMasterPdf"
        @resume="resumeJob"
        @cancel="cancelJob"
        @confirm="confirmJobOutput"
        @retry-envelope="retryOneEnvelope"
      />

      <!-- Hidden Offscreen Master Template Staging Container (mounts ONLY 1-4 unique blank templates for ~120ms) -->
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
        <custom-btn
          v-if="activeJob && ['completed', 'cancelled', 'failed', 'awaiting_confirmation'].includes(activeJob.status)"
          type="refresh" label="إعداد مهمة طباعة جديدة" :click="resetJobView"
        />
        <span v-else class="text-caption text-medium-emphasis">{{ stagingText }}</span>

        <div class="d-flex align-center gap-2">
          <custom-btn type="cancel" :label="activeJob ? 'إغلاق' : 'إلغاء'" elevation="0" :click="() => onDialogToggle(false)" />
          <custom-btn
            v-if="!activeJob"
            type="save"
            :label="executionMode === 'direct_printer' ? 'بدء الإرسال المباشر للطابعة' : 'توليد وتنزيل ملف PDF السريع'"
            :loading="submitting"
            :disabled="executionMode === 'direct_printer' && !selectedPrinterId"
            :click="startPrintJob"
          />
        </div>
      </div>
    </template>
  </CustomDialog>
</template>

<script setup>
import { ref, computed, watch, nextTick, onBeforeUnmount, getCurrentInstance } from 'vue'
import { saveAs } from 'file-saver'
import YemeniMinistrySheet from '@/components/omr_templates/YemeniMinistrySheet.vue'
import YemeniOfficialQuestionPaper from '@/components/omr_templates/YemeniOfficialQuestionPaper.vue'
import DirectPrintJobMonitor from './DirectPrintJobMonitor.vue'
import { directPrintService } from '@/services/directPrintService'
import { waitForPrintReady } from '@/utils/waitForPrintReady'
import { assembleVdpTemplatesFromCache, buildOmrLayoutSignature, extractAndCacheVdpReps, planVdpStagingReps } from '@/utils/envelopeTemplateExport'
import { buildCenterVdpExtraCss, loadAllExamVersionsForStaging, resolveExamPrintHeaderMeta } from '@/utils/directPrintTemplateStager'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  exam: { type: Object, default: null },
  jobScope: { type: String, default: 'exam_center' },
  centerItem: { type: Object, default: null },
  envelope: { type: Object, default: null },
  scopeFilters: { type: Object, default: () => ({}) },
  initialTrack: { type: String, default: 'questions' },
})
const emit = defineEmits(['update:modelValue', 'open-printers', 'job-updated', 'job-confirmed'])
const { proxy } = getCurrentInstance()

const executionMode = ref('direct_printer')
const documentTrack = ref('questions')
const paperLayout = ref('a3')
const reportPlacement = ref('end')
const pausePolicy = ref('none')
const selectedPrinterId = ref(null)
const printers = ref([])

const submitting = ref(false)
const stagingTemplates = ref(false)
const stagingText = ref('')
const stagedVersions = ref([])
const stagingHostRef = ref(null)

const activeJob = ref(null)
const actionBusy = ref(false)
const confirming = ref(false)
const downloadingPdf = ref(false)
const autoDownloadedJobId = ref(null)
let pollTimer = null

const executionModeOptions = [
  { text: 'إرسال مباشر للطابعة على الشبكة المحلية', value: 'direct_printer' },
  { text: 'توليد وتنزيل ملف PDF موحّد فائق السرعة', value: 'master_pdf' },
]
const trackOptions = [
  { text: 'أوراق الأسئلة للطلاب', value: 'questions' },
  { text: 'أوراق التظليل والإجابة (OMR)', value: 'omr_sheets' },
  { text: 'أغلفة المظاريف الرسمية (A3)', value: 'envelope_covers' },
]
const reportOptions = [
  { text: 'تقرير في نهاية كل مظروف', value: 'end' },
  { text: 'تقرير في بداية كل مظروف', value: 'start' },
  { text: 'بدون صفحة تقرير', value: 'none' },
]
const pauseOptions = [
  { text: 'مستمر بدون توقف (مع إزاحة المظاريف)', value: 'none' },
  { text: 'توقف تفاعلي بعد كل مظروف', value: 'each_envelope' },
]

const paperLayoutOptions = computed(() =>
  documentTrack.value === 'omr_sheets'
    ? [{ text: 'A5 أفقي وزاري', value: 'compact_a5' }, { text: 'A4 أفقي مكبّر', value: 'full_a4' }]
    : [{ text: 'A3 أفقي عمودان (معيار الوزارة)', value: 'a3' }, { text: 'A4 عمودي (صفحتان)', value: 'a4' }]
)

const printerOptions = computed(() =>
  printers.value.map((p) => ({
    text: `${p.name} (${p.connection_type === 'os_spooler' ? p.os_printer_name : `${p.host}:${p.port}`})`,
    value: p.id,
  }))
)

const headerMeta = computed(() => resolveExamPrintHeaderMeta(props.exam))

const dialogTitle = computed(() => {
  if (props.jobScope === 'single_envelope' && props.envelope) return `الطباعة المباشرة والسريعة للمظروف — ${props.envelope.envelope_code}`
  if (props.centerItem) return `طباعة المركز الامتحاني بالكامل — ${props.centerItem.examCenterName || 'المركز'}`
  return 'الطباعة المباشرة والسريعة للمظاريف (XObject VDP)'
})

const dialogSubtitle = computed(() => {
  if (props.jobScope === 'single_envelope' && props.envelope) return `${props.envelope.examCenterName || ''} • ${props.envelope.students_count || 0} ورقة`
  if (props.centerItem) return `${props.centerItem.envelopes_count || 1} مظاريف • إجمالي ${props.centerItem.total_sheets || props.centerItem.students_count || 0} ورقة`
  return `${props.exam?.title || ''} — تجهيز النماذج الفريدة مرة واحدة وبث مباشر للطابعة`
})

function notify(msg, type = 'success') {
  if (proxy?.$alert) proxy.$alert(type === 'error' ? 'errorData' : type, { message: msg })
}

function onTrackChange(val) { paperLayout.value = val === 'omr_sheets' ? 'compact_a5' : 'a3' }
function stopPolling() { if (pollTimer) { clearTimeout(pollTimer); pollTimer = null } }

async function pollProgressOnce() {
  stopPolling()
  if (!activeJob.value?.id || !props.modelValue) return
  try {
    const res = await directPrintService.getPrintJobProgress(activeJob.value.id)
    if (res?.job) {
      activeJob.value = res.job
      emit('job-updated', res.job)
      if (res.job.execution_mode === 'master_pdf' && res.job.has_download_pdf && autoDownloadedJobId.value !== res.job.id) {
        autoDownloadedJobId.value = res.job.id
        downloadMasterPdf()
      }
      if (['queued', 'rendering', 'spooling'].includes(res.job.status)) {
        pollTimer = setTimeout(pollProgressOnce, 900)
      }
    }
  } catch (err) {
    console.error('Failed polling print job:', err)
  }
}

async function loadActivePrinters() {
  try {
    const res = await directPrintService.getPrinters({ active_only: '1' })
    printers.value = res?.results || []
    if (!printers.value.length) {
      executionMode.value = 'master_pdf'
      selectedPrinterId.value = null
    } else if (!selectedPrinterId.value || !printers.value.some((p) => p.id === selectedPrinterId.value)) {
      selectedPrinterId.value = (printers.value.find((p) => p.is_default) || printers.value[0]).id
    }
  } catch (err) {
    console.error('Failed loading active printers:', err)
  }
}

async function startPrintJob() {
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

    stagingText.value = 'جاري إطلاق مهمة الطباعة على الخادم...'
    const payload = {
      exam_id: props.exam.id,
      execution_mode: executionMode.value,
      job_scope: props.jobScope,
      document_track: documentTrack.value,
      paper_layout: paperLayout.value,
      report_placement: reportPlacement.value,
      pause_policy: pausePolicy.value,
      printer_id: executionMode.value === 'direct_printer' ? selectedPrinterId.value : null,
      templates: tplBundle.templates,
      slot_boxes: tplBundle.slot_boxes,
      extra_css: tplBundle.extra_css,
      width_mm: tplBundle.width_mm,
      height_mm: tplBundle.height_mm,
    }
    if (props.jobScope === 'single_envelope' && props.envelope?.id) {
      payload.envelope_ids = [props.envelope.id]
    } else if (props.centerItem) {
      payload.exam_center_id = props.centerItem.site_key ?? props.centerItem.exam_center_id ?? props.centerItem.id
    } else if (props.scopeFilters) {
      Object.assign(payload, props.scopeFilters)
    }

    const res = await directPrintService.submitPrintJob(payload)
    activeJob.value = res?.job || null
    pollProgressOnce()
  } catch (err) {
    notify(err?.response?.data?.message || err.message || 'تعذّر بدء مهمة الطباعة.', 'error')
  } finally {
    stagingTemplates.value = false
    stagingText.value = ''
    submitting.value = false
  }
}

async function resumeJob() {
  if (!activeJob.value?.id) return
  actionBusy.value = true
  try {
    const res = await directPrintService.resumePrintJob(activeJob.value.id)
    activeJob.value = res?.job || activeJob.value
    pollProgressOnce()
  } catch (err) {
    notify(err?.response?.data?.message || 'تعذّر استئناف المهمة.', 'error')
  } finally {
    actionBusy.value = false
  }
}

async function retryOneEnvelope(envId) {
  if (!activeJob.value?.id) return
  try {
    const res = await directPrintService.retryPrintJobEnvelope(activeJob.value.id, envId)
    activeJob.value = res?.job || activeJob.value
    pollProgressOnce()
  } catch (err) {
    notify(err?.response?.data?.message || 'تعذّر إعادة المحاولة.', 'error')
  }
}

async function cancelJob() {
  if (!activeJob.value?.id) return
  actionBusy.value = true
  try {
    const res = await directPrintService.cancelPrintJob(activeJob.value.id)
    activeJob.value = res?.job || activeJob.value
    stopPolling()
  } catch (err) {
    notify('تعذّر إيقاف المهمة.', 'error')
  } finally {
    actionBusy.value = false
  }
}

async function confirmJobOutput() {
  if (!activeJob.value?.id) return
  confirming.value = true
  try {
    const res = await directPrintService.confirmPrintJobPrinted(activeJob.value.id)
    activeJob.value = res?.job || activeJob.value
    notify(res?.message || 'تم تأكيد وتوثيق خروج الأوراق سليمة.')
    emit('job-confirmed', { job: activeJob.value, envelopes: res?.envelopes || [] })
  } catch (err) {
    notify(err?.response?.data?.message || 'تعذّر تأكيد الطباعة.', 'error')
  } finally {
    confirming.value = false
  }
}

async function downloadMasterPdf() {
  if (!activeJob.value?.id) return
  downloadingPdf.value = true
  try {
    const blob = await directPrintService.downloadPrintJobPdf(activeJob.value.id)
    saveAs(blob, `${activeJob.value.reference_code}_${activeJob.value.document_track}.pdf`)
  } catch (err) {
    notify('تعذّر تنزيل ملف PDF الموحّد.', 'error')
  } finally {
    downloadingPdf.value = false
  }
}

function resetJobView() {
  stopPolling()
  activeJob.value = null
}

function onDialogToggle(val) {
  if (!val) stopPolling()
  emit('update:modelValue', val)
}

watch(() => props.modelValue, (open) => {
  if (open) {
    activeJob.value = null
    documentTrack.value = props.initialTrack || 'questions'
    paperLayout.value = documentTrack.value === 'omr_sheets' ? 'compact_a5' : 'a3'
    loadActivePrinters()
  } else {
    stopPolling()
  }
})

defineExpose({ reloadPrinters: loadActivePrinters })
onBeforeUnmount(stopPolling)
</script>

<style scoped>
.border-subtle { border: 1px solid rgba(var(--v-border-color), 0.16); }
.offscreen-vdp-stager { position: fixed; left: -9999px; top: 0; width: 420mm; visibility: hidden; pointer-events: none; z-index: -1; }
.gap-2 { gap: 8px; }
</style>
