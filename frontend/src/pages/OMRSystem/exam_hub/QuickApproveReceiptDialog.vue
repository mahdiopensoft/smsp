<template>
  <custom-dialog
    :model-value="modelValue"
    :title="`اعتماد الاستلام السريع — ${exam?.title || ''}`"
    width="1060"
    height="86vh"
    persistent
    @update:model-value="$emit('update:modelValue', $event)"
  >
    <div class="d-flex flex-column gap-3 pa-1">
      <!-- شريط تعريف الاختبار والمركز -->
      <div class="rounded-lg border pa-3 bg-surface d-flex align-center justify-space-between flex-wrap gap-2">
        <div class="d-flex align-center flex-wrap gap-2 text-body-2">
          <span class="font-weight-bold text-primary">{{ exam?.subject_name || '—' }}</span>
          <span class="text-disabled">•</span>
          <span>{{ exam?.governorate || '—' }}{{ centerDirectorate ? ` — ${centerDirectorate}` : '' }}</span>
          <span class="text-disabled">•</span>
          <span class="font-weight-bold">{{ centerDisplayName }}</span>
        </div>
        <div class="d-flex flex-wrap gap-2">
          <v-chip label size="small" color="primary" variant="tonal" class="font-weight-medium">
            المظاريف: {{ summary.total || 0 }}
          </v-chip>
          <v-chip label size="small" color="warning" variant="tonal" class="font-weight-medium">
            بانتظار الاعتماد: {{ pendingEnvelopes.length }}
          </v-chip>
          <v-chip label size="small" color="info" variant="tonal" class="font-weight-medium">
            إجمالي الطلاب: {{ summary.expected_students || 0 }}
          </v-chip>
          <v-chip label size="small" color="success" variant="tonal" class="font-weight-medium">
            المحدد حالياً: {{ selectedPendingCount }} مظروف ({{ selectedStudentsTotal }} طالب)
          </v-chip>
        </div>
      </div>

      <!-- شريط التحديد السريع -->
      <div class="d-flex align-center justify-space-between flex-wrap gap-2">
        <div class="text-caption text-medium-emphasis">
          يُعرض هنا مظاريف هذا المركز فقط. حدّد المظاريف المستلمة فعلياً ثم فعّل مربع الإقرار الأخضر بالأسفل للاعتماد.
        </div>
        <div v-if="pendingEnvelopes.length > 0" class="d-flex align-center gap-2">
          <v-btn
            prepend-icon="mdi-checkbox-multiple-marked-outline"
            variant="tonal"
            color="success"
            density="comfortable"
            class="font-weight-medium px-3"
            @click="toggleSelectAll"
          >
            {{ allPendingSelected ? 'إلغاء تحديد الكل' : `تحديد الكل (${pendingEnvelopes.length})` }}
          </v-btn>
        </div>
      </div>

      <!-- جدول مظاريف المركز -->
      <custom-data-table
        v-bind="{ items: tableItems, getData: onTableQuery, headers, loading }"
        :hasFilter="false"
        :log="false"
        :restore="false"
      >
        <template #item-slot="{ item, key }">
          <template v-if="key === 'pick'">
            <div class="d-flex justify-center">
              <v-checkbox
                v-if="!item.is_received"
                :model-value="selectedIds.includes(item.id)"
                color="success"
                density="compact"
                hide-details
                @update:model-value="toggleRow(item.id, $event)"
              />
              <v-icon v-else size="18" color="success" title="تم استلامه مسبقاً">mdi-check-circle</v-icon>
            </div>
          </template>

          <template v-else-if="key === 'envelope_num'">
            <span class="font-mono font-weight-bold">{{ item.envelope_number }}/{{ item.total_envelopes_in_center }}</span>
          </template>

          <template v-else-if="key === 'envelope_code'">
            <span class="font-mono font-weight-bold text-body-2">{{ item.envelope_code }}</span>
          </template>

          <template v-else-if="key === 'seat_range'">
            <span class="font-mono text-caption">{{ item.seat_from || '—' }} ← {{ item.seat_to || '—' }}</span>
          </template>

          <template v-else-if="key === 'students_count'">
            <span class="font-mono font-weight-bold text-primary">{{ item.students_count }}</span>
          </template>

          <template v-else-if="key === 'reserve_count'">
            <span class="font-mono text-medium-emphasis">{{ item.reserve_count }}</span>
          </template>

          <template v-else-if="key === 'total_sheets'">
            <span class="font-mono font-weight-bold">{{ item.total_sheets }}</span>
          </template>

          <template v-else-if="key === 'receipt_status'">
            <v-chip
              size="x-small"
              :color="item.is_received ? 'success' : 'warning'"
              variant="tonal"
              class="font-weight-medium text-no-wrap"
            >
              {{ item.is_received ? 'معتمد / مستلم' : 'بانتظار الاستلام' }}
            </v-chip>
          </template>
        </template>
      </custom-data-table>

      <!-- تنبيه إن كانت جميع المظاريف مستلمة مسبقاً -->
      <v-alert v-if="!loading && envelopes.length > 0 && pendingEnvelopes.length === 0" type="success" variant="tonal" density="compact">
        جميع مظاريف هذا المركز معتمدة ومستلمة بالفعل وجاهزة للمسح الآلي والتصحيح.
      </v-alert>

      <!-- ملاحظة اختيارية + مربع الإقرار الأخضر الموحد -->
      <div v-if="pendingEnvelopes.length > 0" class="rounded-lg border pa-3 bg-surface">
        <v-textarea
          v-model="notes"
          label="ملاحظة الاعتماد السريع (اختياري)"
          placeholder="مثال: تم الاستلام الفعلي والمطابقة الكاملة من لجنة المركز"
          rows="2"
          variant="outlined"
          density="compact"
          hide-details="auto"
          class="mb-2"
        />
        <v-row dense>
          <custom-check-box
            v-model="confirmed"
            cols="12"
            label="أقرّ باستلام المظاريف المحددة أعلاه فعلياً ومطابقة أعدادها للكشوفات الرسمية، وأعتمد جاهزيتها لمرحلة المسح الآلي والتصحيح."
          />
        </v-row>
        <div class="text-caption text-medium-emphasis mt-1">
          ملاحظة: في حال اكتشاف غياب أو عجز لاحقاً في أي مظروف، يمكنك تعديله من «نافذة الاستلام والتجهيز» وتحرير محضر رسمي تلقائياً.
        </div>
      </div>
    </div>

    <template #actions>
      <div class="d-flex justify-space-between align-center flex-wrap gap-2 w-100">
        <custom-btn
          type="cancel"
          variant="outlined"
          label="إلغاء"
          :disabled="saving"
          :click="close"
        />
        <custom-btn
          icon="mdi-check-decagram-outline"
          color="success"
          variant="flat"
          :label="pendingEnvelopes.length > 0 ? `اعتماد استلام (${selectedPendingCount}) مظروف` : 'تم الاعتماد مسبقاً'"
          :loading="saving"
          :disabled="!canSubmit"
          :click="submitBulkApprove"
        />
      </div>
    </template>
  </custom-dialog>
</template>

<script setup>
import { ref, computed, watch, getCurrentInstance } from 'vue'
import api from '@/services/omr/client.js'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  exam: { type: Object, default: null },
  centerId: { type: [Number, String], default: null },
})

const emit = defineEmits(['update:modelValue', 'approved'])
const instance = getCurrentInstance()
const showAlert = (type, payload) => instance?.appContext?.config?.globalProperties?.$alert?.(type, payload)
const showSnack = (type, payload) => (instance?.appContext?.config?.globalProperties?.$snack || showAlert)(type, payload)

const loading = ref(false)
const saving = ref(false)
const envelopes = ref([])
const summary = ref({})
const filteredCenterName = ref('')
const selectedIds = ref([])
const confirmed = ref(false)
const notes = ref('')

const headers = [
  { title: 'اختيار', key: 'pick', sortable: false, align: 'center', width: '65px' },
  { title: 'المظروف', key: 'envelope_num', sortable: false, align: 'center', width: '80px' },
  { title: 'رمز الباركود (QR)', key: 'envelope_code', sortable: false, width: '175px' },
  { title: 'المدرسة', key: 'school_name', sortable: false, width: '210px' },
  { title: 'نطاق الجلوس', key: 'seat_range', sortable: false, align: 'center', width: '130px' },
  { title: 'الطلاب', key: 'students_count', sortable: false, align: 'center', width: '75px' },
  { title: 'الاحتياط', key: 'reserve_count', sortable: false, align: 'center', width: '75px' },
  { title: 'إجمالي الأوراق', key: 'total_sheets', sortable: false, align: 'center', width: '105px' },
  { title: 'الحالة', key: 'receipt_status', sortable: false, align: 'center', width: '140px' },
]

const centerDisplayName = computed(
  () => filteredCenterName.value || props.exam?.exam_center_name || props.exam?.school_center || 'كافة المراكز'
)
const centerDirectorate = computed(
  () => props.exam?.exam_center_directorate || props.exam?.directorate || ''
)

const pendingEnvelopes = computed(() => envelopes.value.filter((e) => !e.is_received))
const selectedPendingCount = computed(
  () => pendingEnvelopes.value.filter((e) => selectedIds.value.includes(e.id)).length
)
const selectedStudentsTotal = computed(
  () =>
    pendingEnvelopes.value
      .filter((e) => selectedIds.value.includes(e.id))
      .reduce((acc, e) => acc + Number(e.students_count || 0), 0)
)
const allPendingSelected = computed(
  () => pendingEnvelopes.value.length > 0 && selectedPendingCount.value === pendingEnvelopes.value.length
)
const canSubmit = computed(() => confirmed.value && selectedPendingCount.value > 0 && !saving.value)

const tableItems = computed(() => ({
  results: envelopes.value,
  count: envelopes.value.length,
  pagination: { count: envelopes.value.length, total: envelopes.value.length, num_pages: 1, current_page: 1 },
}))

const onTableQuery = async () => tableItems.value

const toggleRow = (id, checked) => {
  if (checked) {
    if (!selectedIds.value.includes(id)) selectedIds.value = [...selectedIds.value, id]
  } else {
    selectedIds.value = selectedIds.value.filter((x) => x !== id)
  }
}

const toggleSelectAll = () => {
  if (allPendingSelected.value) {
    selectedIds.value = []
  } else {
    selectedIds.value = pendingEnvelopes.value.map((e) => e.id)
  }
}

const loadEnvelopes = async () => {
  if (!props.exam?.id) return
  loading.value = true
  confirmed.value = false
  notes.value = ''
  try {
    const params = {}
    if (props.centerId) params.center_id = props.centerId
    const resp = await api.get(`/api/omr/exam-linking/${props.exam.id}/envelopes/`, { params })
    envelopes.value = resp.data?.results || []
    summary.value = resp.data?.summary || {}
    filteredCenterName.value = resp.data?.filtered_center_name || ''
    selectedIds.value = envelopes.value.filter((e) => !e.is_received).map((e) => e.id)
  } catch (err) {
    showAlert('errorData', { message: err?.response?.data?.message || 'تعذر تحميل مظاريف هذا المركز.' })
  } finally {
    loading.value = false
  }
}

const submitBulkApprove = async () => {
  if (!canSubmit.value || !props.exam?.id) return
  saving.value = true
  try {
    const resp = await api.post(`/api/omr/exam-linking/${props.exam.id}/bulk-receive-envelopes/`, {
      center_id: props.centerId || null,
      envelope_ids: selectedIds.value,
      confirm_all_received: Boolean(confirmed.value),
      notes: notes.value || '',
    })
    showSnack('success', {
      title: 'تم اعتماد الاستلام السريع',
      message: resp.data?.message || 'تم اعتماد استلام المظاريف وإتاحتها للمسح الآلي.',
    })
    emit('approved', resp.data)
    emit('update:modelValue', false)
  } catch (err) {
    showAlert('errorData', { message: err?.response?.data?.message || 'تعذر اعتماد الاستلام الجماعي.' })
  } finally {
    saving.value = false
  }
}

const close = () => emit('update:modelValue', false)

watch(
  () => [props.modelValue, props.exam?.id, props.centerId],
  ([open]) => {
    if (open) loadEnvelopes()
  }
)
</script>
