<template>
  <div class="upload-scan-tab">
    <!-- الخطوة 1: اختيار طريقة الفرز -->
    <filter-fields label="1. اختر طريقة الفرز قبل رفع الملفات" class="mb-3">
      <v-row dense>
        <v-col cols="12" md="6">
          <div class="mode-card" :class="{ 'is-selected': intakeMode === 'by_envelope' }" @click="intakeMode = 'by_envelope'">
            <div class="mode-icon" :class="{ 'is-selected': intakeMode === 'by_envelope' }">
              <v-icon size="20">mdi-package-variant-closed</v-icon>
            </div>
            <div class="flex-grow-1 min-w-0">
              <div class="d-flex align-center justify-space-between gap-2">
                <span class="font-weight-bold text-body-2">سحب مظروف واحد محدد</span>
                <v-icon v-if="intakeMode === 'by_envelope'" size="18" color="primary">mdi-check-circle</v-icon>
              </div>
              <div class="text-caption text-medium-emphasis mt-1">
                تختار مظروفاً واحداً ثم ترفع أوراقه فقط — يكشف النظام فوراً لو تسللت ورقة من مظروف آخر.
              </div>
            </div>
          </div>
        </v-col>

        <v-col cols="12" md="6">
          <div class="mode-card" :class="{ 'is-selected': intakeMode === 'auto_qr_sort' }" @click="intakeMode = 'auto_qr_sort'">
            <div class="mode-icon" :class="{ 'is-selected': intakeMode === 'auto_qr_sort' }">
              <v-icon size="20">mdi-qrcode-scan</v-icon>
            </div>
            <div class="flex-grow-1 min-w-0">
              <div class="d-flex align-center justify-space-between gap-2">
                <span class="font-weight-bold text-body-2">فرز جماعي تلقائي بالـ QR</span>
                <v-icon v-if="intakeMode === 'auto_qr_sort'" size="18" color="primary">mdi-check-circle</v-icon>
              </div>
              <div class="text-caption text-medium-emphasis mt-1">
                ترفع ملفاً فيه أوراق عدة مظاريف مختلطة — يقرأ النظام الـ QR ويضع كل ورقة في مجلدها تلقائياً.
              </div>
            </div>
          </div>
        </v-col>
      </v-row>
    </filter-fields>

    <!-- الخطوة 2: تحديد المظروف (فقط عند وضع مظروف واحد) -->
    <filter-fields v-if="intakeMode === 'by_envelope'" label="2. حدّد المظروف الذي تريد رفع أوراقه الآن" class="mb-3">
      <v-row dense class="align-center">
        <v-col cols="12" md="5">
          <auto-list v-model="selectedEnvelopeId" name="ExamHubModel" icon="email-outline" :objects="envelopeObjects" label="المظروف المعتمد استلامه *" cols="12" :add="false" :hide-details="true" />
        </v-col>
        <v-col cols="12" md="4">
          <v-text-field v-model="barcodeInput" label="قارئ باركود USB (اختياري)" placeholder="امسح ملصق المظروف واضغط Enter" prepend-inner-icon="mdi-barcode-scan" variant="outlined" density="compact" :hide-details="!barcodeError" clearable :error-messages="barcodeError" @keyup.enter="matchEnvelopeBarcode" @update:model-value="barcodeError = ''" />
        </v-col>
        <v-col cols="12" md="3" class="d-flex align-center gap-2">
          <v-btn variant="tonal" color="primary" class="control-btn flex-grow-1" prepend-icon="mdi-image-search-outline" :loading="scanningLabel" @click="() => labelFileRef?.click()">رفع ملصق</v-btn>
          <v-btn variant="tonal" color="info" class="control-btn flex-grow-1" prepend-icon="mdi-camera-outline" @click="cameraDialog = true">كاميرا</v-btn>
          <input ref="labelFileRef" type="file" accept="image/*,.pdf,application/pdf" class="d-none" @change="onLabelFile" />
        </v-col>
      </v-row>
      <div class="text-caption text-medium-emphasis mt-2">
        يمكنك تحديد المظروف من القائمة أو بقارئ USB أو برفع صورة/PDF لملصقه أو بتصويره بالكاميرا.
      </div>
      <v-alert v-if="receivedEnvelopes.length === 0" type="warning" variant="tonal" density="compact" class="mt-2">
        لا توجد مظاريف معتمد استلامها لهذا الاختبار/المركز بعد — اعتمد الاستلام أولاً من شاشة «استلام المظاريف للتصحيح».
      </v-alert>
    </filter-fields>

    <!-- الخطوة 3: اختيار ملفات الماسحة والرفع -->
    <filter-fields :label="`${intakeMode === 'by_envelope' ? '3' : '2'}. ارفع ملفات المسح الضوئي (الخارجة من الماسحة)`" class="mb-3">
      <v-row dense class="align-center">
        <v-col cols="12" md="5">
          <v-file-input v-model="selectedFiles" label="اختر ملف PDF أو صور أو ZIP" placeholder="مثال: batch_01.pdf أو صور أوراق الطلاب" prepend-icon="" prepend-inner-icon="mdi-paperclip" variant="outlined" density="compact" multiple clearable accept=".pdf,.tif,.tiff,.zip,.jpg,.jpeg,.png,.bmp,.webp" hide-details class="compact-file-input">
            <template #selection="{ fileNames }">
              <v-chip size="small" color="primary" variant="tonal" label class="font-weight-medium">{{ fileNames.length === 1 ? fileNames[0] : `${fileNames.length} ملف محدد (${selectedSizeLabel})` }}</v-chip>
            </template>
          </v-file-input>
        </v-col>
        <v-col cols="6" md="2">
          <v-btn variant="tonal" color="secondary" class="control-btn w-100" prepend-icon="mdi-folder-open-outline" @click="() => folderInputRef?.click()">اختيار مجلد</v-btn>
          <input ref="folderInputRef" type="file" webkitdirectory directory multiple class="d-none" @change="onFolderPicked" />
        </v-col>
        <v-col cols="6" md="2"><v-select v-model="dpi" :items="dpiOptions" label="الدقة (DPI)" variant="outlined" density="compact" hide-details /></v-col>
        <v-col cols="12" md="3">
          <v-btn color="primary" variant="flat" class="control-btn w-100 font-weight-medium" prepend-icon="mdi-folder-arrow-up-outline" :loading="uploading" :disabled="!canUpload" @click="requestUploadBatch">فرز وأرشفة الدفعة</v-btn>
        </v-col>
      </v-row>
      <div class="text-caption text-medium-emphasis mt-2">
        لن يتم التصحيح هنا — فقط يتم حفظ نسخة أصلية وفرز الصفحات السليمة في مجلدات المراكز والمظاريف وعزل أي ورقة بها مشكلة.
      </div>
    </filter-fields>

    <!-- شريط مصغّر فقط إذا تم تصغير نافذة السحب أثناء العمل -->
    <div v-if="liveProgress && !progressDialogOpen" class="section-block mb-3 py-2 px-3 d-flex align-center justify-space-between flex-wrap gap-2">
      <div class="d-flex align-center gap-2 text-caption" style="color: #111827;">
        <v-progress-circular v-if="uploadingHttp || liveProgress.status === 'running'" indeterminate size="14" width="2" color="primary" />
        <v-icon v-else size="16" :color="liveProgress.status === 'failed' ? 'error' : (liveProgress.status === 'needs_confirmation' ? 'warning' : 'success')">mdi-file-tree-outline</v-icon>
        <strong>{{ liveProgress.stage_label || 'متابعة السحب والأرشفة' }}</strong>
        <span class="font-mono text-medium-emphasis">{{ liveProgress.done_sheets || 0 }} / {{ liveProgress.total_sheets || '—' }}</span>
      </div>
      <div class="d-flex align-center gap-2">
        <v-btn size="x-small" color="primary" variant="tonal" prepend-icon="mdi-open-in-new" @click="progressDialogOpen = true">عرض النافذة</v-btn>
        <v-btn v-if="!uploadingHttp && liveProgress.status !== 'running'" icon="mdi-close" size="x-small" variant="text" @click="liveProgress = null" />
      </div>
    </div>

    <!-- نتيجة آخر دفعة -->
    <div v-if="lastResult && !liveProgress" class="section-block mb-4">
      <div class="d-flex align-center justify-space-between flex-wrap gap-2 mb-2">
        <div class="font-weight-bold text-body-2">نتيجة آخر دفعة (دفعة #{{ lastResult.batch_id }})</div>
        <div class="d-flex flex-wrap gap-2">
          <v-chip label size="small" color="success" variant="tonal">تمت الأرشفة: {{ lastResult.archived_count }}</v-chip>
          <v-chip v-if="(lastResult.skipped_count || 0) > 0" label size="small" color="warning" variant="tonal"><span style="color: #111827;">متخطّى: {{ lastResult.skipped_count }}</span></v-chip>
          <v-chip v-if="(lastResult.cover_count || 0) > 0" label size="small" color="info" variant="tonal">غلاف مفصول تلقائياً: {{ lastResult.cover_count }}</v-chip>
          <v-chip v-if="(lastResult.quarantined_count || 0) > 0" label size="small" color="warning" variant="tonal">معزول للمراجعة: {{ lastResult.quarantined_count }}</v-chip>
          <v-chip v-if="(lastResult.blank_count || 0) > 0" label size="small" color="secondary" variant="tonal">فارغة: {{ lastResult.blank_count }}</v-chip>
          <v-chip v-if="(lastResult.rejected_files || []).length > 0" label size="small" color="error" variant="tonal">مرفوضة: {{ lastResult.rejected_files.length }}</v-chip>
        </div>
      </div>
      <v-alert :type="lastResult.quarantined_count > 0 ? 'warning' : 'success'" variant="tonal" density="compact" class="mb-3">{{ lastResult.message }}</v-alert>
      <v-table v-if="(lastResult.envelopes || []).length" density="compact" class="border rounded">
        <thead><tr><th>رمز المظروف</th><th class="text-center">المؤرشف</th><th class="text-center">المستلم</th><th class="text-center">المتبقي</th><th class="text-center">عزل معلّق</th><th class="text-center">الحالة</th></tr></thead>
        <tbody>
          <tr v-for="env in lastResult.envelopes" :key="env.envelope_id">
            <td class="font-mono">{{ env.envelope_code }}</td>
            <td class="text-center font-mono">{{ env.archived_count }}</td>
            <td class="text-center font-mono">{{ env.expected_sheets }}</td>
            <td class="text-center font-mono font-weight-bold" :class="Math.max(0, (env.expected_sheets || 0) - (env.archived_count || 0)) > 0 ? 'text-warning' : 'text-success'">{{ Math.max(0, (env.expected_sheets || 0) - (env.archived_count || 0)) }}</td>
            <td class="text-center font-mono">{{ env.pending_quarantine }}</td>
            <td class="text-center"><v-chip size="x-small" :color="env.status === 'scanned' ? 'success' : 'info'" variant="tonal" label class="font-weight-medium">{{ env.status === 'scanned' ? 'مكتمل السحب' : 'قيد السحب' }}</v-chip></td>
          </tr>
        </tbody>
      </v-table>
    </div>

    <!-- شريط مجلد السحب التلقائي للماسحات (Hot-Folder) -->
    <HotFolderBar :exam-id="examId" :dpi="dpi" @swept="(res) => emit('uploaded', res)" />

    <EnvelopeCameraScanDialog v-model="cameraDialog" :capturing="scanningLabel" @captured="scanLabelFile" />
    <ScanLiveProgressDialog
      v-model="progressDialogOpen"
      :state="liveProgress || {}"
      :upload-percent="uploadPercent"
      :uploading-http="uploadingHttp"
      :busy="resuming"
      @decide="onDuplicateDecision"
      @open-tree="() => { progressDialogOpen = false; emit('open-tree') }"
    />
    <confirm-dialog v-model="replaceConfirmOpen" type="warning" color="warning" icon="alert-outline" title="تأكيد استبدال النسخة الخام" message="يوجد لهذا المظروف نسخة مسحوبة مسبقاً — راجع التفاصيل قبل المتابعة:" text_right="تأكيد الاستبدال" text_left="إلغاء" @confirm="() => uploadBatch(true)">
      <template #body>
        <div class="replace-info-box mt-3 text-right">
          <div v-for="(val, key) in replaceConfirmDetails" :key="key" class="replace-info-row"><span class="replace-key">{{ key }}</span><span class="replace-val">{{ val }}</span></div>
        </div>
      </template>
    </confirm-dialog>
  </div>
</template>

<script setup>
import { ref, computed, onBeforeUnmount, getCurrentInstance } from 'vue'
import api from '@/services/omr/client.js'
import EnvelopeCameraScanDialog from '../exam_hub/EnvelopeCameraScanDialog.vue'
import HotFolderBar from './HotFolderBar.vue'
import ScanLiveProgressDialog from './ScanLiveProgressDialog.vue'

const props = defineProps({
  examId: { type: [Number, String], default: null },
  centerId: { type: [Number, String], default: null },
  envelopes: { type: Array, default: () => [] },
})

const emit = defineEmits(['uploaded', 'open-tree'])
const instance = getCurrentInstance()
const showAlert = (type, payload) => instance?.appContext?.config?.globalProperties?.$alert?.(type, payload)
const showSnack = (type, payload) => (instance?.appContext?.config?.globalProperties?.$snack || showAlert)(type, payload)

const intakeMode = ref('by_envelope')
const barcodeInput = ref('')
const barcodeError = ref('')
const selectedEnvelopeId = ref(null)
const selectedFiles = ref([])
const selectedSizeLabel = computed(() => {
  const list = Array.isArray(selectedFiles.value) ? selectedFiles.value : (selectedFiles.value ? [selectedFiles.value] : [])
  const totalBytes = list.reduce((sum, f) => sum + Number(f?.size || 0), 0)
  if (totalBytes >= 1024 * 1024) return `${(totalBytes / (1024 * 1024)).toFixed(1)} MB`
  return `${Math.max(1, Math.round(totalBytes / 1024))} KB`
})
const dpi = ref(220)
const dpiOptions = [150, 220, 300]
const uploading = ref(false)
const uploadingHttp = ref(false)
const uploadPercent = ref(0)
const resuming = ref(false)
const liveProgress = ref(null)
const progressDialogOpen = ref(false)
const pendingBatchId = ref(null)
const activeToken = ref('')
let pollTimer = null
const replaceConfirmOpen = ref(false)
const lastResult = ref(null)
const labelFileRef = ref(null)
const folderInputRef = ref(null)
const cameraDialog = ref(false)
const scanningLabel = ref(false)
const SUPPORTED_EXT_RE = /\.(pdf|tif|tiff|zip|jpg|jpeg|png|bmp|webp)$/i

const onFolderPicked = (ev) => {
  const picked = Array.from(ev?.target?.files || []).filter((f) => SUPPORTED_EXT_RE.test(f.name || ''))
  if (ev?.target) ev.target.value = ''
  if (!picked.length) {
    showAlert('warning', { title: 'مجلد فارغ', message: 'لا يحتوي المجلد على صور أو ملفات PDF أو ZIP مدعومة.' })
    return
  }
  selectedFiles.value = picked
  showSnack('success', { title: 'تم اختيار المجلد', message: `تم تحميل (${picked.length}) ملف جاهز للفرز والأرشفة.` })
}

const RECEIVED_STATES = new Set(['received_for_grading', 'scanning', 'scanned', 'grading', 'graded', 'grading_approved', 'review_approved'])
const GRADED_LOCK_STATES = new Set(['grading', 'graded', 'grading_approved', 'review_approved'])
const receivedEnvelopes = computed(() => props.envelopes.filter((e) => RECEIVED_STATES.has(e.status)))
const selectedEnvelopeObj = computed(() =>
  receivedEnvelopes.value.find((e) => Number(e.id) === Number(selectedEnvelopeId.value)) || null
)
const replaceConfirmDetails = computed(() => {
  const e = selectedEnvelopeObj.value
  if (!e) return {}
  const loc = [e.governorate_name, e.directorate_name, e.exam_center_name || e.school_name].filter(Boolean).join(' / ')
  return { 'رمز المظروف': e.envelope_code || '—', 'المركز / الموقع': loc || '—', 'الأوراق المؤرشفة حالياً': `${e.archived_count || 0} من ${e.expected_sheets || e.students_count || 0}`, 'الأثر عند التأكيد': 'سيتم استبدال النسخة الخام والأوراق المؤرشفة السابقة بالملفات الجديدة وإعادة الفرز بالكامل.' }
})
const envelopeObjects = computed(() =>
  receivedEnvelopes.value.map((e) => {
    const seq = e.envelope_number ? `مظروف ${e.envelope_number}${e.total_envelopes_in_center ? `/${e.total_envelopes_in_center}` : ''}` : ''
    const range = e.seat_from && e.seat_to ? `جلوس ${e.seat_from}–${e.seat_to}` : ''
    const place = e.school_name || e.exam_center_name || ''
    const meta = [seq, place, range].filter(Boolean).join(' • ')
    return {
      value: e.id,
      title: `${e.envelope_code} — ${meta} (${e.archived_count || 0}/${e.expected_sheets || e.students_count || 0})`,
    }
  })
)

const canUpload = computed(() => {
  if (!props.examId || uploading.value) return false
  const hasFiles = Array.isArray(selectedFiles.value) ? selectedFiles.value.length > 0 : Boolean(selectedFiles.value)
  if (!hasFiles) return false
  if (intakeMode.value === 'by_envelope') return Boolean(selectedEnvelopeId.value)
  return receivedEnvelopes.value.length > 0
})

const matchEnvelopeBarcode = () => {
  const code = (barcodeInput.value || '').trim().toLowerCase()
  if (!code) return
  const found = receivedEnvelopes.value.find((e) => String(e.envelope_code || '').toLowerCase() === code)
  if (!found) {
    barcodeError.value = 'هذا المظروف غير موجود ضمن المظاريف المعتمدة.'
    return
  }
  selectedEnvelopeId.value = found.id
  barcodeInput.value = ''
  barcodeError.value = ''
}

const onLabelFile = (ev) => { const f = ev?.target?.files?.[0]; if (ev?.target) ev.target.value = ''; if (f) scanLabelFile(f) }
const scanLabelFile = async (file) => {
  if (!file || !props.examId) return
  scanningLabel.value = true; barcodeError.value = ''
  try {
    const fd = new FormData(); fd.append('image', file)
    const resp = await api.post(`/api/omr/exam-linking/${props.examId}/scan-envelope-image/`, fd, { headers: { 'Content-Type': 'multipart/form-data' } })
    cameraDialog.value = false; barcodeInput.value = resp.data?.envelope_code || ''; matchEnvelopeBarcode()
  } catch (err) {
    cameraDialog.value = false; barcodeError.value = err?.response?.data?.message || 'تعذر قراءة باركود أو QR واضح من الملف.'
  } finally { scanningLabel.value = false }
}

const requestUploadBatch = () => {
  if (!canUpload.value) return
  if (intakeMode.value === 'by_envelope' && selectedEnvelopeObj.value) {
    const env = selectedEnvelopeObj.value
    if (GRADED_LOCK_STATES.has(env.status)) {
      showAlert('errorData', { message: 'لا يمكن استبدال النسخة الخام لمظروف تم تصحيحه أو اعتماده.' })
      return
    }
    if ((env.archived_count || 0) > 0 || (env.quarantine_pending || 0) > 0) {
      replaceConfirmOpen.value = true
      return
    }
  }
  uploadBatch(false)
}

const stopPolling = () => { if (pollTimer) { clearTimeout(pollTimer); pollTimer = null } }
let uploadClockTimer = null
const stopUploadClock = () => { if (uploadClockTimer) { clearTimeout(uploadClockTimer); uploadClockTimer = null } }
const tickUploadClock = (startedAt) => {
  if (!uploadingHttp.value || !liveProgress.value) return
  liveProgress.value = { ...liveProgress.value, elapsed_ms: Date.now() - startedAt }
  uploadClockTimer = setTimeout(() => tickUploadClock(startedAt), 1000)
}
onBeforeUnmount(() => { stopPolling(); stopUploadClock() })

const makeToken = () => (typeof globalThis.crypto?.randomUUID === 'function' ? `scan_${globalThis.crypto.randomUUID().replace(/-/g, '')}` : `scan_${Array.from(globalThis.crypto.getRandomValues(new Uint8Array(8)), (b) => b.toString(16).padStart(2, '0')).join('')}`)

const pollProgress = async (token) => {
  if (!token || token !== activeToken.value) return
  try {
    const resp = await api.get(`/api/omr/batch-progress/${encodeURIComponent(token)}/`)
    const d = resp.data || {}
    if (d.found) liveProgress.value = d
    if (d.status === 'needs_confirmation') {
      stopPolling(); uploading.value = false
      pendingBatchId.value = d.batch_id || null
      progressDialogOpen.value = true
      return
    }
    if (['completed', 'partially_completed', 'failed'].includes(d.status)) {
      stopPolling(); uploading.value = false
      if (d.result) { lastResult.value = d.result; selectedFiles.value = []; emit('uploaded', d.result) }
      if (d.status === 'failed') showAlert('errorData', { message: d.message || 'تعذر أرشفة الدفعة.' })
      else showSnack(d.quarantined_count > 0 ? 'warning' : 'success', { title: 'اكتملت الأرشفة', message: d.message || 'تم فرز وأرشفة الدفعة.' })
      return
    }
  } catch (err) {
    console.warn('scan progress poll warning:', err?.message)
  }
  pollTimer = setTimeout(() => pollProgress(token), 500)
}

const onDuplicateDecision = async (decision, envelopeIds = null) => {
  if (!pendingBatchId.value) return
  resuming.value = true
  try {
    const token = makeToken()
    activeToken.value = token
    const body = { batch_id: pendingBatchId.value, decision, progress_token: token }
    if (Array.isArray(envelopeIds) && envelopeIds.length) body.envelope_ids = envelopeIds
    const resp = await api.post('/api/omr/scan-archive/resume-batch/', body)
    if (decision === 'cancel') {
      pendingBatchId.value = null; liveProgress.value = null; progressDialogOpen.value = false
      showSnack('info', { message: resp.data?.message || 'تم إلغاء الدفعة.' })
      return
    }
    pendingBatchId.value = null; uploading.value = true
    liveProgress.value = { ...(liveProgress.value || {}), status: 'running', duplicate_info: null, phase: 'archiving', phase_index: 3, stage_label: 'جاري أرشفة الأوراق الجديدة...' }
    pollProgress(token)
  } catch (err) {
    showAlert('errorData', { message: err?.response?.data?.message || 'تعذر استكمال الدفعة.' })
  } finally { resuming.value = false }
}

const uploadBatch = async (replaceExisting = false) => {
  if (!canUpload.value) return
  stopPolling()
  const token = makeToken()
  activeToken.value = token
  uploading.value = true; uploadingHttp.value = true; uploadPercent.value = 0; progressDialogOpen.value = true
  const uploadStartedAt = Date.now()
  liveProgress.value = { status: 'running', phase: 'saving_raw', phase_index: 0, stage_label: 'جاري رفع الملفات إلى السيرفر...', total_sheets: 0, done_sheets: 0, archived_count: 0, skipped_count: 0, quarantined_count: 0, elapsed_ms: 0, live_tree: [] }
  stopUploadClock(); tickUploadClock(uploadStartedAt)
  try {
    const fd = new FormData()
    fd.append('exam_id', String(props.examId))
    fd.append('intake_mode', intakeMode.value)
    fd.append('dpi', String(dpi.value))
    fd.append('async_mode', '1')
    fd.append('progress_token', token)
    if (replaceExisting) fd.append('replace_existing', 'true')
    if (props.centerId) fd.append('center_id', String(props.centerId))
    if (intakeMode.value === 'by_envelope' && selectedEnvelopeId.value) fd.append('envelope_id', String(selectedEnvelopeId.value))
    const list = Array.isArray(selectedFiles.value) ? selectedFiles.value : [selectedFiles.value]
    list.forEach((f) => fd.append('files', f))

    await api.post('/api/omr/scan-archive/upload/', fd, {
      headers: { 'Content-Type': 'multipart/form-data' },
      onUploadProgress: (ev) => {
        if (ev.total) uploadPercent.value = Math.round((ev.loaded / ev.total) * 100)
      },
    })
    stopUploadClock(); uploadingHttp.value = false; uploadPercent.value = 100
    pollProgress(token)
  } catch (err) {
    stopUploadClock(); uploadingHttp.value = false; uploading.value = false; liveProgress.value = null
    showAlert('errorData', { message: err?.response?.data?.message || 'تعذر رفع وأرشفة ملفات المسح.' })
  }
}
</script>

<style scoped>
.section-block { border: 1px solid rgba(var(--v-border-color), 0.14); border-radius: 12px; padding: 14px; background: rgb(var(--v-theme-surface)); }
.control-btn { height: 40px !important; text-transform: none; }
.compact-file-input :deep(.v-field__input) { flex-wrap: nowrap !important; overflow: hidden; min-height: 40px !important; max-height: 40px !important; }
.mode-card { display: flex; align-items: flex-start; gap: 12px; border: 1.5px solid rgba(var(--v-theme-on-surface), 0.12); border-radius: 10px; padding: 12px 14px; cursor: pointer; transition: border-color 0.18s ease, background-color 0.18s ease; height: 100%; background: rgb(var(--v-theme-surface)); }
.mode-card:hover { border-color: rgba(var(--v-theme-primary), 0.45); }
.mode-card.is-selected { border-color: rgb(var(--v-theme-primary)); background: rgba(var(--v-theme-primary), 0.05); }
.mode-icon { width: 38px; height: 38px; border-radius: 9px; display: flex; align-items: center; justify-content: center; flex-shrink: 0; background: rgba(var(--v-theme-on-surface), 0.06); color: rgba(var(--v-theme-on-surface), 0.65); }
.mode-icon.is-selected { background: rgba(var(--v-theme-primary), 0.14); color: rgb(var(--v-theme-primary)); }
.replace-info-box { border: 1px solid rgba(var(--v-theme-on-surface), 0.08); background: rgba(var(--v-theme-on-surface), 0.02); border-radius: 10px; padding: 10px 14px; font-weight: 400; font-size: 0.85rem; }
.replace-info-row { display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; padding: 6px 0; border-bottom: 1px dashed rgba(var(--v-theme-on-surface), 0.08); }
.replace-info-row:last-child { border-bottom: none; }
.replace-key { color: rgba(var(--v-theme-on-surface), 0.58); font-weight: 400; white-space: nowrap; }
.replace-val { color: rgba(var(--v-theme-on-surface), 0.9); font-weight: 400; text-align: left; }
</style>
