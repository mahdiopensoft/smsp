<template>
  <custom-dialog
    :model-value="modelValue"
    :title="data ? `تدقيق الورقة — ${data.student_name || ''} (جلوس ${data.seat_number || ''})` : 'تدقيق الورقة'"
    width="95vw"
    height="92vh"
    @update:model-value="$emit('update:modelValue', $event)"
  >
    <div v-if="loading" class="pa-3"><v-skeleton-loader type="article, table-row@8" /></div>
    <div v-else-if="data" dir="rtl" class="d-flex flex-column gap-3">
      <div class="d-flex flex-wrap align-center gap-3 rounded-xl border bg-surface px-3 py-2 text-caption">
        <div>جلوس: <strong class="font-mono text-body-2">{{ data.seat_number }}</strong></div>
        <div>النموذج: <strong class="font-mono">{{ data.model_code || '—' }}</strong></div>
        <div>الدرجة: <strong class="font-mono text-body-2 text-primary">{{ data.total_score ?? '—' }} / {{ maxScore }}</strong></div>
        <v-chip size="small" :color="reviewCount > 0 ? 'warning' : 'success'" variant="tonal" label class="font-weight-medium">
          {{ reviewCount > 0 ? `${reviewCount} سؤال يحتاج تدقيق` : 'لا توجد أسئلة معلّقة' }}
        </v-chip>
        <v-spacer />
        <v-tabs v-model="activeTab" density="compact" color="primary">
          <v-tab value="questions">الأسئلة ({{ questions.length }})</v-tab>
          <v-tab value="image">ورقة الفحص المؤشّرة</v-tab>
          <v-tab value="audit">سجل التدقيق ({{ auditLogs.length }})</v-tab>
        </v-tabs>
      </div>

      <template v-if="activeTab === 'questions'">
        <div class="d-flex align-center gap-2 flex-wrap">
          <v-chip v-for="f in filterTabs" :key="f.key" size="small" :color="qFilter === f.key ? f.color : 'default'" :variant="qFilter === f.key ? 'flat' : 'tonal'" label class="cursor-pointer font-weight-medium" @click="qFilter = f.key">
            {{ f.label }} ({{ f.count }})
          </v-chip>
        </div>
        <custom-data-table v-bind="{ items: tableItems, getData: onTableQuery, headers: qHeaders, loading: false }" :hasFilter="false" :log="false" :restore="false">
          <template #item-slot="{ item, key }">
            <template v-if="key === 'question_number'"><span class="font-mono font-weight-medium">{{ item.question_number }}</span></template>
            <template v-else-if="key === 'correct_choice'"><span class="font-mono text-success font-weight-medium">{{ item.correct_choice || '—' }}</span></template>
            <template v-else-if="key === 'marked_col'"><span class="font-mono text-caption">{{ displayMarked(item) }}</span></template>
            <template v-else-if="key === 'state_col'"><span class="text-caption">{{ stateLabel(item.bubble_state) }}</span></template>
            <template v-else-if="key === 'decision_col'">
              <v-chip size="x-small" :color="item.needs_review ? 'warning' : item.is_correct ? 'success' : 'error'" variant="tonal" label class="font-weight-medium">
                {{ item.needs_review ? 'يحتاج تدقيق' : item.is_correct ? 'صحيحة' : item.bubble_state === 'empty' ? 'فارغ' : 'خاطئة' }}
              </v-chip>
            </template>
            <template v-else-if="key === 'score_col'"><span class="font-mono">{{ item.marks_awarded }} / {{ item.assigned_weight }}</span></template>
            <template v-else-if="key === 'action_col'">
              <v-btn size="x-small" :color="item.needs_review ? 'warning' : 'primary'" variant="tonal" prepend-icon="mdi-pencil-outline" @click="openResolve(item)">حسم</v-btn>
            </template>
          </template>
        </custom-data-table>
      </template>

      <div v-else-if="activeTab === 'image'" class="d-flex flex-column gap-2">
        <div class="d-flex align-center justify-space-between">
          <v-btn-toggle v-model="imgMode" density="compact" mandatory variant="outlined" color="primary">
            <v-btn value="annotated" size="x-small">الورقة المؤشّرة</v-btn>
            <v-btn value="original" size="x-small">الأصلية الخام</v-btn>
          </v-btn-toggle>
          <div class="d-flex align-center gap-1">
            <v-btn icon size="x-small" variant="tonal" @click="zoom = Math.max(0.75, +(zoom - 0.25).toFixed(2))"><v-icon size="16">mdi-minus</v-icon></v-btn>
            <span class="font-mono text-caption">{{ Math.round(zoom * 100) }}%</span>
            <v-btn icon size="x-small" variant="tonal" @click="zoom = Math.min(2.5, +(zoom + 0.25).toFixed(2))"><v-icon size="16">mdi-plus</v-icon></v-btn>
          </div>
        </div>
        <div class="border rounded-xl pa-2 text-center" style="max-height: 62vh; overflow: auto; background: #f8fafc;">
          <v-progress-circular v-if="imgLoading" indeterminate color="primary" class="my-12" />
          <img v-else-if="currentImgUrl" :src="currentImgUrl" :style="{ maxWidth: '100%', transform: `scale(${zoom})`, transformOrigin: 'top center' }" />
          <div v-else class="text-caption text-medium-emphasis py-10">تعذر تحميل الصورة.</div>
        </div>
      </div>

      <custom-data-table v-else v-bind="{ items: auditTableItems, getData: async () => auditTableItems, headers: auditHeaders, loading: false }" :hasFilter="false" :log="false" :restore="false">
        <template #item-slot="{ item, key }">
          <template v-if="key === 'question_number'"><span class="font-mono">س{{ item.question_number }}</span></template>
          <template v-else-if="key === 'change'"><span class="font-mono text-caption">{{ item.before?.final_marked_choice || 'فارغ' }} ← {{ item.after?.final_marked_choice || 'فارغ' }} ({{ item.before?.marks_awarded ?? 0 }} ← {{ item.after?.marks_awarded ?? 0 }})</span></template>
          <template v-else-if="key === 'created_at'"><span class="font-mono text-caption">{{ formatDate(item.created_at) }}</span></template>
        </template>
      </custom-data-table>

      <div v-if="reviewCount > 0" class="rounded-lg border border-success bg-green-lighten-5 pa-2 d-flex align-center justify-space-between flex-wrap gap-2">
        <custom-check-box v-model="confirmChecked" color="success" label="أقرّ بفحص الأسئلة المعلّقة وأوافق على اعتماد النتيجة الحالية للورقة." :hide-details="true" />
        <v-btn color="success" variant="flat" size="small" :disabled="!confirmChecked || saving" :loading="saving" prepend-icon="mdi-check-all" @click="confirmWholeSheet">
          اعتماد مراجعة الورقة بالكامل
        </v-btn>
      </div>
    </div>

    <template #actions>
      <div class="d-flex justify-end w-100"><custom-btn type="cancel" variant="outlined" label="إغلاق" :click="() => $emit('update:modelValue', false)" /></div>
    </template>
  </custom-dialog>

  <custom-dialog v-model="resolveOpen" :title="`حسم قرار السؤال س${resolveTarget?.question_number || ''}`" width="480">
    <div dir="rtl" class="d-flex flex-column gap-3">
      <v-select v-model="resolveChoice" :items="choiceOptions" label="الخيار المعتمد النهائي" variant="outlined" density="compact" hide-details />
      <v-select v-model="resolveReason" :items="reasonChoices" item-title="title" item-value="value" label="سبب القرار (إلزامي للتدقيق)" variant="outlined" density="compact" hide-details />
      <v-text-field v-model="resolveNote" label="ملاحظة إضافية (اختياري)" variant="outlined" density="compact" hide-details />
    </div>
    <template #actions>
      <div class="d-flex justify-end gap-2 w-100">
        <custom-btn type="cancel" variant="outlined" label="إلغاء" :click="() => (resolveOpen = false)" />
        <v-btn color="primary" variant="flat" :loading="saving" @click="submitResolve">حفظ القرار وتحديث الدرجة</v-btn>
      </div>
    </template>
  </custom-dialog>
</template>

<script setup>
import { ref, computed, watch, onBeforeUnmount, getCurrentInstance } from 'vue'
import api from '@/services/omr/client.js'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  submissionId: { type: [Number, String], default: null },
  reasonChoices: { type: Array, default: () => [] },
})
const emit = defineEmits(['update:modelValue', 'updated'])
const instance = getCurrentInstance()
const showAlert = (type, payload) => instance?.appContext?.config?.globalProperties?.$alert?.(type, payload)

const loading = ref(false); const saving = ref(false); const data = ref(null); const auditLogs = ref([])
const activeTab = ref('questions'); const qFilter = ref('review'); const page = ref(1); const pageSize = ref(10)
const imgMode = ref('annotated'); const imgLoading = ref(false); const zoom = ref(1)
const annUrl = ref(''); const origUrl = ref(''); const confirmChecked = ref(false)
const resolveOpen = ref(false); const resolveTarget = ref(null); const resolveChoice = ref('EMPTY'); const resolveReason = ref('OTHER'); const resolveNote = ref('')

const qHeaders = [
  { title: 'السؤال', key: 'question_number', sortable: false, align: 'center', width: '75px' },
  { title: 'النموذجية', key: 'correct_choice', sortable: false, align: 'center', width: '90px' },
  { title: 'تظليل الطالب', key: 'marked_col', sortable: false, align: 'center', width: '160px' },
  { title: 'الحالة', key: 'state_col', sortable: false, align: 'center', width: '165px' },
  { title: 'النتيجة', key: 'decision_col', sortable: false, align: 'center', width: '125px' },
  { title: 'الدرجة', key: 'score_col', sortable: false, align: 'center', width: '90px' },
  { title: 'قرار', key: 'action_col', sortable: false, align: 'center', width: '95px' },
]
const auditHeaders = [
  { title: 'السؤال', key: 'question_number', sortable: false, align: 'center', width: '80px' },
  { title: 'المراجع', key: 'reviewer_name', sortable: false, width: '140px' },
  { title: 'السبب', key: 'reason_label', sortable: false, width: '220px' },
  { title: 'التغيير', key: 'change', sortable: false, width: '200px' },
  { title: 'ملاحظات', key: 'reason_text', sortable: false },
  { title: 'الوقت', key: 'created_at', sortable: false, width: '140px' },
]

const questions = computed(() => data.value?.questions || [])
const reviewCount = computed(() => questions.value.filter((q) => q.needs_review).length)
const maxScore = computed(() => questions.value.reduce((s, q) => s + Number(q.assigned_weight || 0), 0))
const filterTabs = computed(() => [
  { key: 'review', label: 'تحتاج تدقيق', color: 'warning', count: reviewCount.value },
  { key: 'multiple', label: 'مزدوج', color: 'orange', count: questions.value.filter((q) => q.bubble_state === 'multiple').length },
  { key: 'all', label: 'الكل', color: 'primary', count: questions.value.length },
])
const filteredQuestions = computed(() => {
  if (qFilter.value === 'review') return questions.value.filter((q) => q.needs_review)
  if (qFilter.value === 'multiple') return questions.value.filter((q) => q.bubble_state === 'multiple')
  return questions.value
})
const tableItems = computed(() => {
  const all = filteredQuestions.value; const total = all.length
  const numPages = Math.max(1, Math.ceil(total / pageSize.value))
  const curPage = Math.min(Math.max(1, page.value), numPages)
  return { results: all.slice((curPage - 1) * pageSize.value, curPage * pageSize.value), count: total, pagination: { count: total, total, num_pages: numPages, current_page: curPage } }
})
const auditTableItems = computed(() => ({ results: auditLogs.value, count: auditLogs.value.length, pagination: { count: auditLogs.value.length, total: auditLogs.value.length, num_pages: 1, current_page: 1 } }))
const onTableQuery = async (req) => { const q = req?.params || req || {}; if (q.page_size) pageSize.value = Number(q.page_size) || 10; if (q.page) page.value = Number(q.page) || 1; return tableItems.value }
const currentImgUrl = computed(() => (imgMode.value === 'annotated' ? annUrl.value : origUrl.value))
const choiceOptions = computed(() => {
  const tf = Boolean(resolveTarget.value?.is_true_false)
  return tf
    ? [{ title: 'صح', value: 'صح' }, { title: 'خطأ', value: 'خطأ' }, { title: 'فارغ / ملغي (0)', value: 'EMPTY' }]
    : [{ title: '1', value: '1' }, { title: '2', value: '2' }, { title: '3', value: '3' }, { title: '4', value: '4' }, { title: 'فارغ / ملغي (0)', value: 'EMPTY' }]
})

const displayMarked = (q) => (!q?.marked_choice ? (q?.bubble_state === 'empty' ? 'فارغ' : '—') : q.bubble_state === 'half_filled' ? `${q.marked_choice} (نصف مظللة)` : q.bubble_state === 'crossed' ? `${q.marked_choice} (مشطوب)` : q.marked_choice)
const stateLabel = (st) => ({ single: 'مظلّلة', filled: 'مظلّلة', multiple: 'تظليل مزدوج', ambiguous: 'تعارض / تدقيق', empty: 'دائرة فارغة', half_filled: 'نصف مظلّلة / جزئي', crossed: 'مشطوب / علامة غير معتمدة', erased: 'أثر مسح بالممحاة' }[st] || st || '—')
const formatDate = (iso) => (iso ? String(iso).slice(0, 16).replace('T', ' ') : '—')
const revokeImgs = () => { if (annUrl.value) URL.revokeObjectURL(annUrl.value); if (origUrl.value) URL.revokeObjectURL(origUrl.value); annUrl.value = ''; origUrl.value = '' }

const loadAll = async () => {
  if (!props.submissionId) return
  loading.value = true; confirmChecked.value = false; page.value = 1; revokeImgs()
  try {
    const [dResp, aResp] = await Promise.all([
      api.get('/api/omr/archive-grading/submission-details/', { params: { submission_id: props.submissionId } }),
      api.get('/api/omr/archive-review/audit-logs/', { params: { submission_id: props.submissionId } }),
    ])
    data.value = dResp.data; auditLogs.value = aResp.data?.results || []
    if (!questions.value.some((q) => q.needs_review)) qFilter.value = 'all'
  } catch (err) {
    showAlert('errorData', { message: err?.response?.data?.message || 'تعذر تحميل بيانات الورقة.' })
  } finally { loading.value = false }
}
const ensureImg = async () => {
  if (!props.submissionId || activeTab.value !== 'image') return
  const needAnn = imgMode.value === 'annotated' && !annUrl.value
  const needOrig = imgMode.value === 'original' && !origUrl.value
  if (!needAnn && !needOrig) return
  imgLoading.value = true
  try {
    if (needAnn) { const r = await api.get('/api/omr/archive-grading/annotated-preview/', { params: { submission_id: props.submissionId }, responseType: 'blob' }); annUrl.value = URL.createObjectURL(new Blob([r.data])) }
    if (needOrig) { const r = await api.get('/api/omr/scan-archive/file-preview/', { params: { kind: 'archived', id: props.submissionId }, responseType: 'blob' }); origUrl.value = URL.createObjectURL(new Blob([r.data])) }
  } catch (err) { console.warn('Image load failed:', err) } finally { imgLoading.value = false }
}
const openResolve = (q) => { resolveTarget.value = q; resolveChoice.value = q.correct_choice ? (q.is_true_false ? (q.correct_choice === 'A' ? 'صح' : 'خطأ') : q.marked_choice || 'EMPTY') : 'EMPTY'; resolveReason.value = 'MULTIPLE_RESOLVED'; resolveNote.value = ''; resolveOpen.value = true }
const submitResolve = async () => {
  if (!resolveTarget.value) return
  saving.value = true
  try {
    const resp = await api.post('/api/omr/archive-review/resolve-question/', { submission_id: props.submissionId, question_number: resolveTarget.value.question_number, final_choice: resolveChoice.value, reason_code: resolveReason.value, reason_text: resolveNote.value })
    showAlert('successData', { message: resp.data?.message || 'تم حفظ القرار.' })
    resolveOpen.value = false; await loadAll(); emit('updated')
  } catch (err) { showAlert('errorData', { message: err?.response?.data?.message || 'تعذر حفظ القرار.' }) } finally { saving.value = false }
}
const confirmWholeSheet = async () => {
  saving.value = true
  try {
    const resp = await api.post('/api/omr/archive-review/confirm-sheet/', { submission_id: props.submissionId, reason_code: 'OTHER', reason_text: 'تأكيد مراجعة الورقة واعتماد نتيجتها الحالية' })
    showAlert('successData', { message: resp.data?.message || 'تم اعتماد الورقة.' })
    await loadAll(); emit('updated')
  } catch (err) { showAlert('errorData', { message: err?.response?.data?.message || 'تعذر اعتماد الورقة.' }) } finally { saving.value = false }
}

watch([activeTab, imgMode], ensureImg)
watch(qFilter, () => { page.value = 1 })
watch(() => [props.modelValue, props.submissionId], ([open]) => { if (open) { activeTab.value = 'questions'; qFilter.value = 'review'; zoom.value = 1; loadAll() } else revokeImgs() })
onBeforeUnmount(revokeImgs)
</script>
