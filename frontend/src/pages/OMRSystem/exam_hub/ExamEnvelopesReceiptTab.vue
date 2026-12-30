<template>
  <div class="envelope-receipt-tab">
    <!-- شريط الملخص الميداني -->
    <div class="d-flex flex-wrap gap-2 mb-3">
      <v-chip label size="small" color="primary" variant="tonal" class="font-weight-medium">المظاريف: {{ summary.total || 0 }}</v-chip>
      <v-chip label size="small" color="success" variant="tonal" class="font-weight-medium">تم الاستلام: {{ summary.received || 0 }}</v-chip>
      <v-chip label size="small" color="warning" variant="tonal" class="font-weight-medium">المتبقي: {{ summary.pending || 0 }}</v-chip>
      <v-chip label size="small" color="info" variant="tonal" class="font-weight-medium">الطلاب المقيّدون: {{ summary.expected_students || 0 }}</v-chip>
      <v-chip label size="small" color="success" variant="tonal" class="font-weight-medium">المستلم فعلياً: {{ summary.received_sheets || 0 }}</v-chip>
      <v-chip label size="small" color="secondary" variant="tonal" class="font-weight-medium">الغائبون: {{ summary.absent_total || 0 }}</v-chip>
      <v-chip v-if="summary.open_discrepancies > 0" label size="small" color="error" variant="flat" class="font-weight-medium">
        محاضر مفتوحة: {{ summary.open_discrepancies }}
      </v-chip>
    </div>

    <!-- شريط المسح السريع بالباركود / QR -->
    <div class="rounded-lg border pa-3 mb-4 bg-surface d-flex flex-wrap align-center gap-3">
      <v-text-field ref="barcodeInputRef" v-model="barcodeInput" label="مسح باركود / رمز المظروف (QR)" placeholder="مثال: ENV-11-SCH41-01 — وجّه القارئ إلى الملصق أو اكتبه واضغط Enter" prepend-inner-icon="mdi-barcode-scan" variant="outlined" density="compact" hide-details="auto" clearable :error-messages="barcodeError" style="min-width: 280px; flex: 1;" @keyup.enter="handleBarcodeScan" @update:model-value="barcodeError = ''" />
      <custom-btn icon="mdi-check-decagram-outline" label="فحص / استلام المظروف" color="primary" :loading="lookingUp" :click="handleBarcodeScan" />
      <custom-btn icon="mdi-image-search-outline" variant="tonal" color="primary" label="رفع صورة / PDF للملصق" :loading="scanningImage" :click="() => labelFileInputRef?.click()" />
      <custom-btn icon="mdi-camera-outline" variant="tonal" color="info" label="تصوير بالكاميرا" :click="() => (cameraDialog = true)" />
      <custom-btn icon="mdi-refresh" variant="tonal" label="تحديث" :loading="loading" :click="fetchEnvelopes" />
      <input ref="labelFileInputRef" type="file" accept="image/*,.pdf,application/pdf" class="d-none" @change="onLabelFileSelected" />
    </div>

    <!-- تنبيه نطاق المركز المحدد -->
    <v-alert v-if="filteredCenterName" type="info" variant="tonal" density="compact" class="mb-3">
      يتم عرض مظاريف <strong>{{ filteredCenterName }}</strong> فقط ({{ summary.total || 0 }} مظروف / {{ summary.expected_students || 0 }} طالب).
    </v-alert>

    <!-- تنبيه صريح إن لم تُولَّد مظاريف -->
    <v-alert
      v-if="!loading && envelopes.length === 0"
      type="info"
      variant="tonal"
      density="compact"
      class="mb-3"
    >
      لا توجد مظاريف طباعة مولّدة لهذا الاختبار/المركز بعد. تأكد من تجهيز المظاريف في شاشة «طباعة أوراق الاختبار والإجابة» (النظام 3).
    </v-alert>

    <!-- جدول المظاريف والأعداد والفوارق -->
    <custom-data-table v-bind="{ items: tableItems, getData: onTableQuery, headers, loading, actionList: envelopeActions }" :hasFilter="false" :log="false" :restore="false">
      <template #item-slot="{ item, key }">
        <template v-if="key === 'envelope_num'">
          <span class="font-weight-bold font-mono">
            {{ item.envelope_number }}/{{ item.total_envelopes_in_center }}
          </span>
        </template>

        <template v-else-if="key === 'envelope_code'">
          <div class="font-mono font-weight-bold text-body-2">{{ item.envelope_code }}</div>
        </template>

        <template v-else-if="key === 'seat_range'">
          <span class="font-mono text-caption">
            {{ item.seat_from || '—' }} ← {{ item.seat_to || '—' }}
          </span>
        </template>

        <template v-else-if="key === 'expected'">
          <span class="font-mono font-weight-bold">{{ item.students_count }}</span>
        </template>

        <template v-else-if="key === 'reserve'">
          <span class="font-mono text-medium-emphasis">{{ item.reserve_count }}</span>
        </template>

        <template v-else-if="key === 'received_sheets'">
          <span class="font-mono font-weight-bold" :class="item.is_received ? 'text-teal-darken-2' : 'text-disabled'">
            {{ item.is_received ? item.received_sheets_count : '—' }}
          </span>
        </template>

        <template v-else-if="key === 'absent_col'">
          <span class="font-mono" :class="item.is_received ? '' : 'text-disabled'">
            {{ item.is_received ? item.absent_count : '—' }}
          </span>
        </template>

        <template v-else-if="key === 'discrepancy'">
          <template v-if="!item.is_received">
            <span class="text-disabled">—</span>
          </template>
          <v-chip v-else-if="item.discrepancy_amount === 0" size="x-small" color="success" variant="tonal" class="font-weight-medium">مطابق</v-chip>
          <div v-else class="d-flex flex-column align-center">
            <v-chip size="x-small" color="error" variant="flat" class="font-weight-medium">
              {{ item.discrepancy_amount > 0 ? `عجز -${item.discrepancy_amount}` : `فائض +${Math.abs(item.discrepancy_amount)}` }}
            </v-chip>
            <span v-if="item.discrepancy_reports && item.discrepancy_reports.length" class="text-caption font-mono text-error mt-1">
              {{ item.discrepancy_reports[0].reference_code }}
            </span>
          </div>
        </template>

        <template v-else-if="key === 'receipt_status'">
          <v-chip size="x-small" :color="statusColor(item.status)" variant="tonal" class="font-weight-medium text-no-wrap">
            {{ item.status_label }}
          </v-chip>
        </template>

        <template v-else-if="key === 'received_meta'">
          <div v-if="item.is_received" class="text-caption">
            <div class="font-weight-bold">{{ item.received_by_name || 'غير مسجّل' }}</div>
            <div class="text-medium-emphasis font-mono">{{ formatDateTime(item.received_at) }}</div>
          </div>
          <span v-else class="text-disabled">—</span>
        </template>
      </template>
    </custom-data-table>

    <!-- نافذة مطابقة وتأكيد استلام المظروف -->
    <custom-dialog
      v-model="receiptDialog"
      :title="`مطابقة واستلام المظروف — ${selectedEnvelope?.envelope_code || ''}`"
      width="560"
    >
      <div v-if="selectedEnvelope" class="pa-2">
        <div class="rounded-lg border pa-3 mb-4 bg-grey-lighten-5 d-flex flex-wrap gap-3 text-body-2">
          <div><strong>المركز الامتحاني:</strong> {{ selectedEnvelope.exam_center_name || '—' }}</div>
          <div v-if="selectedEnvelope.school_name"><strong>المدرسة:</strong> {{ selectedEnvelope.school_name }}</div>
          <div><strong>نطاق الجلوس:</strong> <span class="font-mono">{{ selectedEnvelope.seat_from || '—' }} ← {{ selectedEnvelope.seat_to || '—' }}</span></div>
          <div><strong>الطلاب المقيّدون بالمظروف:</strong> <span class="font-mono font-weight-bold text-primary">{{ selectedEnvelope.students_count }}</span></div>
          <div><strong>الاحتياط:</strong> <span class="font-mono">{{ selectedEnvelope.reserve_count }}</span></div>
        </div>

        <v-alert v-if="isSelectedLocked" color="blue-grey-darken-2" border="start" border-color="blue-grey-darken-4" variant="tonal" density="compact" icon="mdi-lock-outline" class="mb-3">
          <span style="color: #111827;">هذا المظروف دخل مرحلة <strong>«{{ selectedEnvelope.status_label }}»</strong> — بيانات الاستلام مقفلة للعرض فقط ولا يمكن تعديلها.</span>
        </v-alert>
        <v-alert v-else-if="selectedEnvelope.is_received" color="amber-darken-3" border="start" border-color="amber-darken-4" variant="tonal" density="compact" icon="mdi-information-outline" class="mb-3">
          <span style="color: #111827;">هذا المظروف مُستلَم مسبقاً بواسطة <strong>{{ selectedEnvelope.received_by_name || 'مستخدم النظام' }}</strong> ({{ formatDateTime(selectedEnvelope.received_at) }}). الحفظ سيُحدّث بيانات الاستلام.</span>
        </v-alert>

      <v-row dense>
        <v-col cols="12" sm="4"><v-text-field v-model.number="form.received_sheets_count" type="number" min="0" label="المستلم فعلياً *" variant="outlined" density="compact" :readonly="isSelectedLocked" /></v-col>
        <v-col cols="12" sm="4"><v-text-field v-model.number="form.absent_count" type="number" min="0" label="عدد الغائبين" variant="outlined" density="compact" :readonly="isSelectedLocked" /></v-col>
        <v-col cols="12" sm="4"><v-text-field v-model.number="form.damaged_count" type="number" min="0" label="تالف / غير مستخدم" variant="outlined" density="compact" :readonly="isSelectedLocked" /></v-col>
        <v-col cols="12"><v-textarea v-model="form.notes" label="ملاحظات الاستلام أو مبرر العجز/الفائض" rows="2" variant="outlined" density="compact" hide-details="auto" :readonly="isSelectedLocked" /></v-col>
      </v-row>

        <v-alert
          :type="computedDiscrepancy === 0 ? 'success' : 'error'"
          variant="tonal"
          density="compact"
          class="mt-3"
        >
          <template v-if="computedDiscrepancy === 0">
            العدد مطابق تماماً ({{ Number(form.received_sheets_count || 0) }} مستلم + {{ Number(form.absent_count || 0) }} غائب = {{ selectedEnvelope.students_count }} مقيّد).
          </template>
          <template v-else-if="computedDiscrepancy > 0">
            يوجد <strong>عجز بمقدار ({{ computedDiscrepancy }}) ورقة</strong> — سيُحرّر محضر رسمي تلقائياً (DIS-...) عند التأكيد.
          </template>
          <template v-else>
            يوجد <strong>فائض بمقدار ({{ Math.abs(computedDiscrepancy) }}) ورقة</strong> — سيُحرّر محضر رسمي تلقائياً (DIS-...) عند التأكيد.
          </template>
        </v-alert>
      </div>

      <template #actions>
        <div class="d-flex justify-end gap-2 w-100">
          <custom-btn type="cancel" variant="outlined" :label="isSelectedLocked ? 'إغلاق' : 'إلغاء'" :click="() => (receiptDialog = false)" />
          <custom-btn v-if="!isSelectedLocked" icon="mdi-check-circle-outline" :color="computedDiscrepancy === 0 ? 'success' : 'error'" :label="computedDiscrepancy === 0 ? 'تأكيد الاستلام (مطابق)' : 'استلام وتحرير محضر'" :loading="savingReceipt" :click="submitReceipt" />
        </div>
      </template>
    </custom-dialog>

    <EnvelopeCameraScanDialog
      v-model="cameraDialog"
      :capturing="scanningImage"
      @captured="scanLabelImageFile"
    />
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted, nextTick, getCurrentInstance } from 'vue'
import api from '@/services/omr/client.js'
import EnvelopeCameraScanDialog from './EnvelopeCameraScanDialog.vue'

const props = defineProps({
  activeExam: { type: Object, required: true },
  centerId: { type: [Number, String], default: null },
  initialEnvelopeCode: { type: String, default: '' },
})

const emit = defineEmits(['updated', 'initial-code-consumed'])
const instance = getCurrentInstance()
const showAlert = (type, payload) => instance?.appContext?.config?.globalProperties?.$alert?.(type, payload)

const loading = ref(false)
const lookingUp = ref(false)
const savingReceipt = ref(false)
const envelopes = ref([])
const summary = ref({})
const filteredCenterName = ref('')
const barcodeInput = ref('')
const barcodeError = ref('')
const barcodeInputRef = ref(null)
const labelFileInputRef = ref(null)
const cameraDialog = ref(false)
const scanningImage = ref(false)
const searchText = ref('')

const receiptDialog = ref(false)
const selectedEnvelope = ref(null)
const form = ref({ received_sheets_count: 0, absent_count: 0, damaged_count: 0, notes: '' })

const headers = [
  { title: 'المظروف', key: 'envelope_num', sortable: false, align: 'center', width: '70px' },
  { title: 'رمز الباركود (QR)', key: 'envelope_code', sortable: false, width: '165px' },
  { title: 'المركز الامتحاني', key: 'exam_center_name', sortable: false, width: '190px' },
  { title: 'المدرسة', key: 'school_name', sortable: false, width: '190px' },
  { title: 'نطاق الجلوس', key: 'seat_range', sortable: false, align: 'center', width: '125px' },
  { title: 'المقيّدون', key: 'expected', sortable: false, align: 'center', width: '80px' },
  { title: 'الاحتياط', key: 'reserve', sortable: false, align: 'center', width: '75px' },
  { title: 'المستلم', key: 'received_sheets', sortable: false, align: 'center', width: '75px' },
  { title: 'الغائبون', key: 'absent_col', sortable: false, align: 'center', width: '75px' },
  { title: 'الفارق / المحضر', key: 'discrepancy', sortable: false, align: 'center', width: '130px' },
  { title: 'الحالة', key: 'receipt_status', sortable: false, align: 'center', width: '160px' },
  { title: 'المستلم والوقت', key: 'received_meta', sortable: false, width: '145px' },
]

const statusColor = (st) => {
  if (['scanned', 'received_for_grading', 'grading', 'graded', 'grading_approved', 'review_approved'].includes(st)) return 'success'
  if (st === 'scanning') return 'info'
  if (st === 'dispatched') return 'primary'
  return 'warning'
}

const formatDateTime = (iso) => {
  if (!iso) return '—'
  return String(iso).replace('T', ' ').slice(0, 16)
}

const isSelectedLocked = computed(() => Boolean(selectedEnvelope.value?.is_receipt_locked))
const computedDiscrepancy = computed(() => {
  if (!selectedEnvelope.value) return 0
  return Number(selectedEnvelope.value.students_count || 0) - (Number(form.value.received_sheets_count || 0) + Number(form.value.absent_count || 0))
})

const filteredList = computed(() => {
  const q = (searchText.value || '').trim().toLowerCase()
  if (!q) return envelopes.value
  return envelopes.value.filter(
    (e) =>
      String(e.envelope_code || '').toLowerCase().includes(q) ||
      String(e.exam_center_name || '').toLowerCase().includes(q) ||
      String(e.school_name || '').toLowerCase().includes(q) ||
      String(e.seat_from || '').toLowerCase().includes(q) ||
      String(e.seat_to || '').toLowerCase().includes(q)
  )
})

const tableItems = computed(() => ({
  results: filteredList.value,
  count: filteredList.value.length,
  pagination: { count: filteredList.value.length, total: filteredList.value.length, num_pages: 1, current_page: 1 },
}))

const onTableQuery = async (params = {}) => {
  const p = params?.params || params || {}
  if (p.search !== undefined) searchText.value = p.search || ''
  return tableItems.value
}

const envelopeActions = (item) => [
  {
    title_ar: item.is_receipt_locked ? 'عرض بيانات الاستلام (مقفل)' : (item.is_received ? 'مراجعة / تعديل الاستلام' : 'مطابقة وتأكيد الاستلام'),
    title_en: item.is_receipt_locked ? 'View Receipt (Locked)' : (item.is_received ? 'Edit Receipt' : 'Receive Envelope'),
    click: () => openReceiptDialog(item),
  },
]

const openReceiptDialog = (env) => {
  selectedEnvelope.value = env
  form.value = {
    received_sheets_count: env.is_received && env.received_sheets_count !== null ? env.received_sheets_count : env.students_count,
    absent_count: env.absent_count || 0,
    damaged_count: env.damaged_count || 0,
    notes: env.receipt_notes || '',
  }
  receiptDialog.value = true
}

const fetchEnvelopes = async () => {
  if (!props.activeExam?.id) return
  loading.value = true
  try {
    const params = {}
    if (props.centerId) params.center_id = props.centerId
    const resp = await api.get(`/api/omr/exam-linking/${props.activeExam.id}/envelopes/`, { params })
    envelopes.value = resp.data?.results || []
    summary.value = resp.data?.summary || {}
    filteredCenterName.value = resp.data?.filtered_center_name || ''
    if (props.initialEnvelopeCode) {
      const target = envelopes.value.find(
        (e) => String(e.envelope_code).toLowerCase() === String(props.initialEnvelopeCode).toLowerCase()
      )
      emit('initial-code-consumed')
      if (target && !receiptDialog.value) openReceiptDialog(target)
    }
  } catch (err) {
    showAlert('errorData', { message: err?.response?.data?.message || 'تعذر جلب مظاريف هذا الاختبار' })
  } finally {
    loading.value = false
  }
}

const handleBarcodeScan = () => {
  const code = (barcodeInput.value || '').trim()
  if (!code) {
    barcodeError.value = 'أدخل أو امسح رمز المظروف (QR) أولاً.'
    return
  }
  barcodeError.value = ''
  const match = envelopes.value.find((e) => String(e.envelope_code).toLowerCase() === code.toLowerCase())
  if (!match) {
    barcodeError.value = `المظروف (${code}) غير موجود ضمن مظاريف هذا الاختبار/المركز.`
    return
  }
  barcodeInput.value = ''
  openReceiptDialog(match)
}

const scanLabelImageFile = async (file) => {
  if (!file || !props.activeExam?.id) return
  scanningImage.value = true
  barcodeError.value = ''
  try {
    const fd = new FormData()
    fd.append('image', file)
    const resp = await api.post(`/api/omr/exam-linking/${props.activeExam.id}/scan-envelope-image/`, fd, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
    const code = resp.data?.envelope_code
    if (code) {
      cameraDialog.value = false
      barcodeInput.value = code
      handleBarcodeScan()
    } else {
      barcodeError.value = resp.data?.message || 'تعذر قراءة باركود المظروف من الصورة.'
    }
  } catch (err) {
    barcodeError.value = err?.response?.data?.message || 'لم يتم التعرف على باركود أو QR واضح في الصورة.'
    cameraDialog.value = false
  } finally {
    scanningImage.value = false
  }
}

const onLabelFileSelected = (ev) => {
  const file = ev?.target?.files?.[0]
  if (ev?.target) ev.target.value = ''
  if (file) scanLabelImageFile(file)
}

const focusBarcodeSafely = () => {
  if (receiptDialog.value || cameraDialog.value || typeof document === 'undefined') return
  if (document.querySelector('.universal-dialog') || document.querySelectorAll('.v-overlay--active').length > 1) return
  barcodeInputRef.value?.focus?.()
}

const submitReceipt = async () => {
  if (!selectedEnvelope.value || !props.activeExam?.id) return
  savingReceipt.value = true
  try {
    const resp = await api.post(`/api/omr/exam-linking/${props.activeExam.id}/receive-envelope/`, {
      envelope_code: selectedEnvelope.value.envelope_code,
      received_sheets_count: Number(form.value.received_sheets_count || 0),
      absent_count: Number(form.value.absent_count || 0),
      damaged_count: Number(form.value.damaged_count || 0),
      notes: form.value.notes || '',
      allow_update: Boolean(selectedEnvelope.value.is_received),
    })
    showAlert(resp.data?.discrepancy_amount === 0 ? 'success' : 'warning', {
      title: resp.data?.report_reference_code ? `تم تسجيل الاستلام مع محضر ${resp.data.report_reference_code}` : 'تم استلام المظروف',
      message: resp.data?.message || 'تم حفظ بيانات الاستلام بنجاح.',
    })
    receiptDialog.value = false
    await fetchEnvelopes()
    emit('updated')
    nextTick(focusBarcodeSafely)
  } catch (err) {
    showAlert('errorData', { message: err?.response?.data?.message || 'تعذر تسجيل استلام المظروف.' })
  } finally {
    savingReceipt.value = false
  }
}

watch(() => [props.activeExam?.id, props.centerId], fetchEnvelopes)
onMounted(() => {
  fetchEnvelopes()
  nextTick(focusBarcodeSafely)
})
</script>
