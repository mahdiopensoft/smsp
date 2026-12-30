<template>
  <div class="quarantine-tab">
    <!-- فلاتر صندوق العزل -->
    <div class="rounded-lg border pa-3 mb-4 bg-grey-lighten-5 d-flex flex-wrap align-center gap-3">
      <v-select
        v-model="filterStatus"
        :items="statusOptions"
        label="حالة المعالجة"
        variant="outlined"
        density="compact"
        hide-details
        style="max-width: 210px;"
        @update:model-value="() => { page = 1; fetchItems() }"
      />
      <v-select
        v-model="filterReason"
        :items="reasonOptions"
        label="سبب العزل"
        variant="outlined"
        density="compact"
        hide-details
        style="max-width: 250px;"
        @update:model-value="() => { page = 1; fetchItems() }"
      />
      <custom-btn icon="mdi-refresh" variant="tonal" label="تحديث" :loading="loading" :click="fetchItems" />
    </div>

    <custom-data-table
      v-bind="{ items: tableItems, getData: onTableQuery, headers, loading, actionList }"
      :hasFilter="false"
      :log="false"
      :restore="false"
    >
      <template #item-slot="{ item, key }">
        <template v-if="key === 'reason_label'">
          <v-chip size="x-small" :color="reasonColor(item.reason)" variant="tonal" label class="font-weight-medium text-no-wrap">
            {{ item.reason_label }}
          </v-chip>
        </template>
        <template v-else-if="key === 'source'">
          <div class="text-caption">
            <div class="font-mono">{{ item.source_filename }}</div>
            <div class="text-medium-emphasis">صفحة {{ item.source_page_number }}</div>
          </div>
        </template>
        <template v-else-if="key === 'detected'">
          <div class="font-mono text-caption">
            <div v-if="item.detected_seat">جلوس: {{ item.detected_seat }}</div>
            <div v-else-if="item.detected_qr">{{ item.detected_qr }}</div>
            <span v-else class="text-disabled">—</span>
          </div>
        </template>
        <template v-else-if="key === 'status_label'">
          <v-chip size="x-small" :color="statusColor(item.status)" variant="tonal" label class="font-weight-medium text-no-wrap">
            {{ item.status_label }}
          </v-chip>
        </template>
      </template>
    </custom-data-table>

    <!-- نافذة معاينة ومعالجة الورقة المعزولة -->
    <custom-dialog v-model="resolveDialog" :title="`معالجة ورقة معزولة — ${activeItem?.reason_label || ''}`" width="920" height="86vh">
      <div v-if="activeItem" class="pa-2">
        <v-row dense>
          <v-col cols="12" md="7">
            <div class="rounded-lg border pa-2 bg-grey-lighten-5 d-flex align-center justify-center" style="min-height: 260px;">
              <v-progress-circular v-if="loadingPreview" indeterminate color="primary" size="32" />
              <img
                v-else-if="previewBlobUrl"
                :src="previewBlobUrl"
                class="rounded"
                style="max-width: 100%; max-height: 62vh; object-fit: contain;"
              />
              <span v-else class="text-caption text-error">تعذر تحميل معاينة الصورة.</span>
            </div>
          </v-col>
          <v-col cols="12" md="5">
            <v-alert :type="activeItem.reason === 'blank_page' ? 'info' : 'warning'" variant="tonal" density="compact" class="mb-3">
              <div class="font-weight-bold mb-1">{{ activeItem.reason_label }}</div>
              <div class="text-caption">{{ activeItem.details }}</div>
            </v-alert>

            <div class="text-caption border rounded pa-3 mb-3">
              <div><strong>الملف الأصلي:</strong> <span class="font-mono">{{ activeItem.source_filename }}</span> (صفحة {{ activeItem.source_page_number }})</div>
              <div><strong>المظروف المتوقع:</strong> <span class="font-mono">{{ activeItem.envelope_code || '—' }}</span></div>
              <div v-if="activeItem.detected_seat"><strong>رقم الجلوس المكتشف:</strong> <span class="font-mono">{{ activeItem.detected_seat }}</span></div>
              <div v-if="activeItem.duplicate_source"><strong>حالة التكرار:</strong> <span class="font-weight-bold">{{ activeItem.duplicate_source === 'archived' ? 'سبق أرشفتها' : 'سبق عزلها' }}</span></div>
              <div><strong>QR المقروء:</strong> <span class="font-mono">{{ activeItem.detected_qr || (activeItem.reason === 'duplicate_file' ? 'لم يُفحص (تم إيقافه بتطابق SHA-256 قبل قراءة QR)' : 'غير مقروء') }}</span></div>
            </div>

            <template v-if="activeItem.status === 'pending'">
              <v-alert v-if="activeItem.can_assign === false" type="error" variant="tonal" density="compact" class="mb-3">
                <div class="font-weight-bold mb-1">الربط اليدوي ممنوع</div>
                <div class="text-caption">{{ activeItem.assign_block_reason }}</div>
              </v-alert>
              <v-text-field
                v-else
                v-model="assignSeat"
                :label="activeItem.envelope_code ? `ربط يدوي برقم الجلوس (ضمن المظروف ${activeItem.envelope_code} فقط)` : 'ربط يدوي برقم الجلوس (من هذا الاختبار)'"
                placeholder="مثال: 94139"
                variant="outlined"
                density="compact"
                hide-details="auto"
                class="mb-3"
              />
              <v-textarea
                v-model="resolutionNotes"
                :label="activeItem.can_assign === false ? 'سبب الاستبعاد الرسمي (إلزامي)' : 'ملاحظة / سبب الاستبعاد'"
                placeholder="مثال: ورقة من اختبار/مظروف آخر أُعيدت لقسمها الصحيح"
                rows="3"
                variant="outlined"
                density="compact"
                hide-details="auto"
              />
            </template>
            <v-alert v-else type="success" variant="tonal" density="compact">
              تمت المعالجة: {{ activeItem.status_label }} — {{ activeItem.resolution_notes }}
            </v-alert>
          </v-col>
        </v-row>
      </div>

      <template #actions>
        <div class="d-flex justify-space-between align-center flex-wrap gap-2 w-100">
          <custom-btn type="cancel" variant="outlined" label="إغلاق" :click="() => (resolveDialog = false)" />
          <div v-if="activeItem?.status === 'pending'" class="d-flex gap-2">
            <custom-btn
              icon="mdi-delete-outline"
              color="error"
              variant="tonal"
              label="استبعاد موثّق"
              :loading="saving"
              :click="() => submitResolve('discard')"
            />
            <custom-btn
              v-if="activeItem?.can_assign !== false"
              icon="mdi-link-variant"
              color="success"
              variant="flat"
              label="ربط ونقل للأرشيف"
              :loading="saving"
              :disabled="!assignSeat.trim()"
              :click="() => submitResolve('assign')"
            />
          </div>
        </div>
      </template>
    </custom-dialog>
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted, onBeforeUnmount, getCurrentInstance } from 'vue'
import api from '@/services/omr/client.js'

const props = defineProps({
  examId: { type: [Number, String], default: null },
  initialSearch: { type: String, default: '' },
})

const emit = defineEmits(['updated'])
const instance = getCurrentInstance()
const showAlert = (type, payload) => instance?.appContext?.config?.globalProperties?.$alert?.(type, payload)
const showSnack = (type, payload) => (instance?.appContext?.config?.globalProperties?.$snack || showAlert)(type, payload)

const loading = ref(false)
const saving = ref(false)
const items = ref([])
const pagination = ref({ count: 0, total: 0, num_pages: 1, current_page: 1, page_size: 10 })
const page = ref(1)
const pageSize = ref(10)
const search = ref(props.initialSearch || '')
let preserveInitialOnce = Boolean(props.initialSearch)
watch(() => props.initialSearch, (val) => {
  if (val !== undefined && val !== search.value) {
    search.value = val || ''
    preserveInitialOnce = Boolean(val)
    page.value = 1
    if (props.examId) fetchItems()
  }
})
const filterStatus = ref('pending')
const filterReason = ref('all')

const resolveDialog = ref(false)
const activeItem = ref(null)
const assignSeat = ref('')
const resolutionNotes = ref('')
const previewBlobUrl = ref('')
const loadingPreview = ref(false)

const statusOptions = [
  { title: 'بانتظار المعالجة', value: 'pending' },
  { title: 'تم الربط والفرز', value: 'resolved' },
  { title: 'تم الاستبعاد الموثق', value: 'discarded' },
  { title: 'الكل', value: 'all' },
]

const reasonOptions = [
  { title: 'كافة الأسباب', value: 'all' },
  { title: 'صفحة فارغة', value: 'blank_page' },
  { title: 'QR غير مقروء', value: 'unreadable_qr' },
  { title: 'مظروف / مركز آخر', value: 'wrong_envelope' },
  { title: 'اختبار / مادة أخرى', value: 'wrong_exam' },
  { title: 'رقم جلوس مكرر', value: 'duplicate_seat' },
  { title: 'ملف مكرر (SHA-256)', value: 'duplicate_file' },
  { title: 'رقم جلوس غير مسجل', value: 'unknown_seat' },
]

const headers = [
  { title: 'سبب العزل', key: 'reason_label', sortable: false, align: 'center', width: '165px' },
  { title: 'المظروف المتوقع', key: 'envelope_code', sortable: false, width: '160px' },
  { title: 'المكتشف', key: 'detected', sortable: false, width: '130px' },
  { title: 'الملف والصفحة', key: 'source', sortable: false, width: '190px' },
  { title: 'التفاصيل', key: 'details', sortable: false },
  { title: 'الحالة', key: 'status_label', sortable: false, align: 'center', width: '140px' },
]

const reasonColor = (r) => {
  if (r === 'blank_page') return 'secondary'
  if (r === 'wrong_exam' || r === 'wrong_envelope') return 'error'
  return 'warning'
}

const statusColor = (s) => {
  if (s === 'resolved') return 'success'
  if (s === 'discarded') return 'secondary'
  return 'warning'
}

const revokePreview = () => {
  if (previewBlobUrl.value) {
    window.URL.revokeObjectURL(previewBlobUrl.value)
    previewBlobUrl.value = ''
  }
}

const loadPreview = async (id) => {
  revokePreview()
  loadingPreview.value = true
  try {
    const resp = await api.get('/api/omr/scan-archive/file-preview/', {
      params: { kind: 'quarantine', id },
      responseType: 'blob',
    })
    previewBlobUrl.value = window.URL.createObjectURL(new Blob([resp.data]))
  } catch (err) {
    console.warn('Failed to load quarantine preview:', err)
  } finally {
    loadingPreview.value = false
  }
}

const tableItems = computed(() => ({
  results: items.value,
  count: pagination.value.count,
  pagination: pagination.value,
}))

const onTableQuery = async (req) => {
  const q = req?.params || req || {}
  if (Object.prototype.hasOwnProperty.call(q, 'search')) {
    if (preserveInitialOnce && !String(q.search || '').trim()) preserveInitialOnce = false
    else { preserveInitialOnce = false; search.value = String(q.search || '') }
  }
  if (q.page_size) pageSize.value = Math.max(1, Number(q.page_size) || 10)
  if (q.page) page.value = Math.max(1, Number(q.page) || 1)
  await fetchItems()
  return tableItems.value
}

const actionList = (item) => [
  {
    title_ar: item.status === 'pending' ? 'معاينة ومعالجة الورقة' : 'عرض تفاصيل المعالجة',
    title_en: 'Inspect & Resolve',
    click: () => openResolve(item),
  },
]

const openResolve = (item) => {
  activeItem.value = item
  assignSeat.value = item.detected_seat || ''
  resolutionNotes.value = item.resolution_notes || ''
  resolveDialog.value = true
  loadPreview(item.id)
}

const fetchItems = async () => {
  if (!props.examId) {
    items.value = []
    pagination.value = { count: 0, total: 0, num_pages: 1, current_page: 1, page_size: pageSize.value }
    return
  }
  loading.value = true
  try {
    const resp = await api.get('/api/omr/scan-archive/quarantine/', {
      params: {
        exam_id: props.examId,
        status: filterStatus.value,
        reason: filterReason.value,
        page: page.value,
        page_size: pageSize.value,
        search: search.value,
      },
    })
    items.value = resp.data?.results || []
    pagination.value = resp.data?.pagination || { count: items.value.length, total: items.value.length, num_pages: 1, current_page: page.value, page_size: pageSize.value }
  } catch (err) {
    showAlert('errorData', { message: err?.response?.data?.message || 'تعذر جلب صندوق العزل.' })
  } finally {
    loading.value = false
  }
}

const submitResolve = async (action) => {
  if (!activeItem.value) return
  saving.value = true
  try {
    const resp = await api.post(`/api/omr/scan-archive/quarantine/${activeItem.value.id}/resolve/`, {
      action,
      seat_number: assignSeat.value.trim(),
      notes: resolutionNotes.value.trim(),
    })
    showSnack('success', { title: 'تمت المعالجة', message: resp.data?.message || 'تم تحديث حالة الورقة.' })
    resolveDialog.value = false
    await fetchItems()
    emit('updated')
  } catch (err) {
    showAlert('errorData', { message: err?.response?.data?.message || 'تعذر معالجة الورقة.' })
  } finally {
    saving.value = false
  }
}

watch(resolveDialog, (open) => {
  if (!open) revokePreview()
})
watch(() => props.examId, fetchItems)
onMounted(fetchItems)
onBeforeUnmount(revokePreview)
defineExpose({ fetchItems })
</script>
