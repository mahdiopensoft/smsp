<template>
  <div class="upload-scan-tab">
    <!-- الخطوة 1: اختيار طريقة الفرز -->
    <div class="section-block mb-4">
      <div class="section-title mb-2">
        <span class="mini-step">1</span>
        <span>اختر طريقة الفرز قبل رفع الملفات</span>
      </div>
      <v-row dense>
        <v-col cols="12" md="6">
          <div
            class="mode-card"
            :class="{ 'is-selected': intakeMode === 'by_envelope' }"
            @click="intakeMode = 'by_envelope'"
          >
            <div class="d-flex align-center justify-space-between mb-1">
              <div class="d-flex align-center gap-2">
                <v-icon size="20" :color="intakeMode === 'by_envelope' ? 'primary' : 'medium-emphasis'">
                  mdi-package-variant-closed
                </v-icon>
                <span class="font-weight-bold text-body-2">سحب مظروف واحد محدد</span>
              </div>
              <v-icon v-if="intakeMode === 'by_envelope'" size="18" color="primary">mdi-check-circle</v-icon>
            </div>
            <div class="text-caption text-medium-emphasis">
              تختار مظروفاً واحداً ثم ترفع أوراقه فقط — يكشف النظام فوراً لو تسللت ورقة من مظروف آخر.
            </div>
          </div>
        </v-col>

        <v-col cols="12" md="6">
          <div
            class="mode-card"
            :class="{ 'is-selected': intakeMode === 'auto_qr_sort' }"
            @click="intakeMode = 'auto_qr_sort'"
          >
            <div class="d-flex align-center justify-space-between mb-1">
              <div class="d-flex align-center gap-2">
                <v-icon size="20" :color="intakeMode === 'auto_qr_sort' ? 'primary' : 'medium-emphasis'">
                  mdi-qrcode-scan
                </v-icon>
                <span class="font-weight-bold text-body-2">فرز جماعي تلقائي بالـ QR</span>
              </div>
              <v-icon v-if="intakeMode === 'auto_qr_sort'" size="18" color="primary">mdi-check-circle</v-icon>
            </div>
            <div class="text-caption text-medium-emphasis">
              ترفع ملفاً فيه أوراق عدة مظاريف مختلطة — يقرأ النظام الـ QR ويضع كل ورقة في مجلدها تلقائياً.
            </div>
          </div>
        </v-col>
      </v-row>
    </div>

    <!-- الخطوة 2: تحديد المظروف (فقط عند وضع مظروف واحد) -->
    <div v-if="intakeMode === 'by_envelope'" class="section-block mb-4">
      <div class="section-title mb-2">
        <span class="mini-step">2</span>
        <span>حدّد المظروف الذي تريد رفع أوراقه الآن</span>
      </div>
      <v-row dense class="align-center">
        <v-col cols="12" md="6">
          <v-select
            v-model="selectedEnvelopeId"
            :items="envelopeOptions"
            item-title="label"
            item-value="id"
            label="المظروف المعتمد استلامه *"
            placeholder="اختر المظروف من القائمة"
            prepend-inner-icon="mdi-email-outline"
            variant="outlined"
            density="compact"
            hide-details
            clearable
          />
        </v-col>
        <v-col cols="12" md="6">
          <div class="d-flex align-center gap-2">
            <v-text-field
              v-model="barcodeInput"
              label="قارئ باركود USB (اختياري)"
              placeholder="امسح ملصق المظروف واضغط Enter"
              prepend-inner-icon="mdi-barcode-scan"
              variant="outlined"
              density="compact"
              hide-details="auto"
              clearable
              :error-messages="barcodeError"
              style="flex: 1;"
              @keyup.enter="matchEnvelopeBarcode"
              @update:model-value="barcodeError = ''"
            />
            <v-btn
              icon
              variant="tonal"
              color="primary"
              size="small"
              title="رفع صورة أو PDF لملصق المظروف"
              :loading="scanningLabel"
              @click="() => labelFileRef?.click()"
            >
              <v-icon size="20">mdi-image-search-outline</v-icon>
            </v-btn>
            <v-btn
              icon
              variant="tonal"
              color="info"
              size="small"
              title="تصوير ملصق المظروف بالكاميرا"
              @click="cameraDialog = true"
            >
              <v-icon size="20">mdi-camera-outline</v-icon>
            </v-btn>
            <input ref="labelFileRef" type="file" accept="image/*,.pdf,application/pdf" class="d-none" @change="onLabelFile" />
          </div>
        </v-col>
      </v-row>
      <div class="text-caption text-medium-emphasis mt-2">
        يمكنك تحديد المظروف من القائمة أو بقارئ USB أو برفع صورة/PDF لملصقه أو بتصويره بالكاميرا.
      </div>
      <v-alert v-if="receivedEnvelopes.length === 0" type="warning" variant="tonal" density="compact" class="mt-2">
        لا توجد مظاريف معتمد استلامها لهذا الاختبار/المركز بعد — اعتمد الاستلام أولاً من شاشة «استلام وتجهيز الاختبارات».
      </v-alert>
    </div>

    <!-- الخطوة 3: اختيار ملفات الماسحة والرفع -->
    <div class="section-block mb-4">
      <div class="section-title mb-2">
        <span class="mini-step">{{ intakeMode === 'by_envelope' ? '3' : '2' }}</span>
        <span>ارفع ملفات المسح الضوئي (الخارجة من الماسحة)</span>
      </div>
      <v-row dense class="align-center">
        <v-col cols="12" md="6">
          <v-file-input
            v-model="selectedFiles"
            label="اختر ملف PDF أو صور أو ZIP"
            placeholder="مثال: batch_01.pdf أو صور أوراق الطلاب"
            prepend-icon=""
            prepend-inner-icon="mdi-paperclip"
            variant="outlined"
            density="compact"
            multiple
            chips
            show-size
            accept=".pdf,.tif,.tiff,.zip,.jpg,.jpeg,.png,.bmp,.webp"
            hide-details
          />
        </v-col>
        <v-col cols="6" md="2">
          <v-btn variant="tonal" color="secondary" class="w-100" prepend-icon="mdi-folder-open-outline" @click="() => folderInputRef?.click()">
            اختيار مجلد
          </v-btn>
          <input ref="folderInputRef" type="file" webkitdirectory directory multiple class="d-none" @change="onFolderPicked" />
        </v-col>
        <v-col cols="6" md="2">
          <v-select v-model="dpi" :items="dpiOptions" label="الدقة (DPI)" variant="outlined" density="compact" hide-details />
        </v-col>
        <v-col cols="12" md="2">
          <custom-btn icon="mdi-folder-arrow-up-outline" color="primary" variant="flat" class="w-100" label="فرز وأرشفة" :loading="uploading" :disabled="!canUpload" :click="uploadBatch" />
        </v-col>
      </v-row>
      <div class="text-caption text-medium-emphasis mt-2">
        لن يتم التصحيح هنا — فقط يتم حفظ نسخة أصلية وفرز الصفحات السليمة في مجلدات المراكز والمظاريف وعزل أي ورقة بها مشكلة.
      </div>
    </div>

    <!-- نتيجة آخر دفعة -->
    <div v-if="lastResult" class="section-block mb-4">
      <div class="d-flex align-center justify-space-between flex-wrap gap-2 mb-2">
        <div class="font-weight-bold text-body-2">نتيجة آخر دفعة (دفعة #{{ lastResult.batch_id }})</div>
        <div class="d-flex flex-wrap gap-2">
          <v-chip label size="small" color="success" variant="tonal">تمت الأرشفة: {{ lastResult.archived_count }}</v-chip>
          <v-chip label size="small" color="warning" variant="tonal">معزول: {{ lastResult.quarantined_count }}</v-chip>
          <v-chip v-if="lastResult.blank_count > 0" label size="small" color="secondary" variant="tonal">فارغة: {{ lastResult.blank_count }}</v-chip>
          <v-chip v-if="(lastResult.rejected_files || []).length > 0" label size="small" color="error" variant="tonal">
            مرفوضة: {{ lastResult.rejected_files.length }}
          </v-chip>
        </div>
      </div>

      <v-alert :type="lastResult.quarantined_count > 0 ? 'warning' : 'success'" variant="tonal" density="compact" class="mb-3">
        {{ lastResult.message }}
      </v-alert>

      <v-table v-if="(lastResult.envelopes || []).length" density="compact" class="border rounded">
        <thead>
          <tr>
            <th>رمز المظروف</th>
            <th class="text-center">المؤرشف</th>
            <th class="text-center">المستلم</th>
            <th class="text-center">عزل معلّق</th>
            <th class="text-center">الحالة</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="env in lastResult.envelopes" :key="env.envelope_id">
            <td class="font-mono">{{ env.envelope_code }}</td>
            <td class="text-center font-mono">{{ env.archived_count }}</td>
            <td class="text-center font-mono">{{ env.expected_sheets }}</td>
            <td class="text-center font-mono">{{ env.pending_quarantine }}</td>
            <td class="text-center">
              <v-chip size="x-small" :color="env.status === 'scanned' ? 'success' : 'info'" variant="tonal" label class="font-weight-medium">
                {{ env.status === 'scanned' ? 'مكتمل السحب' : 'قيد السحب' }}
              </v-chip>
            </td>
          </tr>
        </tbody>
      </v-table>
    </div>

    <!-- شريط مجلد السحب التلقائي للماسحات (Hot-Folder) -->
    <HotFolderBar :exam-id="examId" :dpi="dpi" @swept="(res) => emit('uploaded', res)" />

    <EnvelopeCameraScanDialog v-model="cameraDialog" :capturing="scanningLabel" @captured="scanLabelFile" />
  </div>
</template>

<script setup>
import { ref, computed, getCurrentInstance } from 'vue'
import api from '@/services/omr/client.js'
import EnvelopeCameraScanDialog from '../exam_hub/EnvelopeCameraScanDialog.vue'
import HotFolderBar from './HotFolderBar.vue'

const props = defineProps({
  examId: { type: [Number, String], default: null },
  centerId: { type: [Number, String], default: null },
  envelopes: { type: Array, default: () => [] },
})

const emit = defineEmits(['uploaded'])
const instance = getCurrentInstance()
const showAlert = (type, payload) => instance?.appContext?.config?.globalProperties?.$alert?.(type, payload)

const intakeMode = ref('by_envelope')
const barcodeInput = ref('')
const barcodeError = ref('')
const selectedEnvelopeId = ref(null)
const selectedFiles = ref([])
const dpi = ref(220)
const dpiOptions = [150, 220, 300]
const uploading = ref(false)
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
  showAlert('success', { title: 'تم اختيار المجلد', message: `تم تحميل (${picked.length}) ملف جاهز للفرز والأرشفة.` })
}

const RECEIVED_STATES = new Set(['received_for_grading', 'scanning', 'scanned'])
const receivedEnvelopes = computed(() => props.envelopes.filter((e) => RECEIVED_STATES.has(e.status)))
const envelopeOptions = computed(() =>
  receivedEnvelopes.value.map((e) => ({
    id: e.id,
    label: `${e.envelope_code} — ${e.school_name || e.exam_center_name || ''} (${e.archived_count || 0}/${e.expected_sheets || e.students_count || 0})`,
  }))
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

const onLabelFile = (ev) => {
  const file = ev?.target?.files?.[0]
  if (ev?.target) ev.target.value = ''
  if (file) scanLabelFile(file)
}

const scanLabelFile = async (file) => {
  if (!file || !props.examId) return
  scanningLabel.value = true
  barcodeError.value = ''
  try {
    const fd = new FormData()
    fd.append('image', file)
    const resp = await api.post(`/api/omr/exam-linking/${props.examId}/scan-envelope-image/`, fd, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
    cameraDialog.value = false
    barcodeInput.value = resp.data?.envelope_code || ''
    matchEnvelopeBarcode()
  } catch (err) {
    cameraDialog.value = false
    barcodeError.value = err?.response?.data?.message || 'تعذر قراءة باركود أو QR واضح من الملف.'
  } finally {
    scanningLabel.value = false
  }
}

const uploadBatch = async () => {
  if (!canUpload.value) return
  uploading.value = true
  try {
    const fd = new FormData()
    fd.append('exam_id', String(props.examId))
    fd.append('intake_mode', intakeMode.value)
    fd.append('dpi', String(dpi.value))
    if (props.centerId) fd.append('center_id', String(props.centerId))
    if (intakeMode.value === 'by_envelope' && selectedEnvelopeId.value) {
      fd.append('envelope_id', String(selectedEnvelopeId.value))
    }
    const list = Array.isArray(selectedFiles.value) ? selectedFiles.value : [selectedFiles.value]
    list.forEach((f) => fd.append('files', f))

    const resp = await api.post('/api/omr/scan-archive/upload/', fd, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
    lastResult.value = resp.data
    selectedFiles.value = []
    showAlert(resp.data?.quarantined_count > 0 ? 'warning' : 'success', {
      title: 'اكتملت الأرشفة',
      message: resp.data?.message || 'تم فرز وأرشفة الدفعة.',
    })
    emit('uploaded', resp.data)
  } catch (err) {
    showAlert('errorData', { message: err?.response?.data?.message || 'تعذر رفع وأرشفة ملفات المسح.' })
  } finally {
    uploading.value = false
  }
}
</script>

<style scoped>
.section-block { border: 1px solid rgba(var(--v-border-color), 0.14); border-radius: 12px; padding: 16px; background: rgb(var(--v-theme-surface)); }
.section-title { display: flex; align-items: center; gap: 8px; font-size: 0.9rem; font-weight: 700; }
.mini-step { display: inline-flex; align-items: center; justify-content: center; width: 22px; height: 22px; border-radius: 6px; background: rgba(var(--v-theme-primary), 0.12); color: rgb(var(--v-theme-primary)); font-size: 0.75rem; font-weight: 700; }
.mode-card { border: 1.5px solid rgba(var(--v-border-color), 0.18); border-radius: 10px; padding: 14px 16px; cursor: pointer; transition: all 0.2s ease; height: 100%; }
.mode-card:hover { border-color: rgba(var(--v-theme-primary), 0.45); }
.mode-card.is-selected { border-color: rgb(var(--v-theme-primary)); background: rgba(var(--v-theme-primary), 0.06); }
</style>
