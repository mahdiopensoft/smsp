<template>
  <custom-dialog
    :model-value="modelValue"
    :title="data ? `تدقيق الورقة — ${data.student_name || ''} (جلوس ${data.seat_number || ''})` : 'تدقيق الورقة'"
    width="96vw"
    height="92vh"
    @update:model-value="$emit('update:modelValue', $event)"
  >
    <div v-if="loading && !data" class="pa-3"><v-skeleton-loader type="article, table-row@8" /></div>
    <div v-else-if="data" dir="rtl" class="d-flex flex-column review-shell">
      <!-- شريط تحميل ثابت المكان والارتفاع (3px دائماً — صفر اهتزاز للنافذة عند التنقل) -->
      <div class="switch-bar-slot">
        <v-progress-linear :active="switching" :indeterminate="switching" color="primary" height="3" rounded />
      </div>
      <!-- شريط علوي ثابت الارتفاع (صفر اهتزاز عند الاعتماد أو التنقل) -->
      <div class="d-flex align-center justify-space-between gap-2 rounded-xl border px-3 py-2 mb-2 text-caption review-topbar" :class="isBlankSheet && data.status !== 'reviewed' ? 'bg-amber-lighten-5 border-warning' : 'bg-surface'">
        <div class="d-flex align-center gap-3 flex-wrap">
          <div>جلوس: <span class="font-mono font-weight-medium text-body-2 text-primary">{{ data.seat_number }}</span></div><span class="text-disabled">|</span>
          <div>النموذج: <span class="font-mono font-weight-medium">{{ data.model_code || '—' }}</span></div><span class="text-disabled">|</span>
          <div>الدرجة: <span class="font-mono font-weight-medium text-body-2 text-primary">{{ data.total_score ?? '—' }} من {{ maxScore }}</span></div>
          <v-chip size="small" :color="sheetStatusChip.color" variant="tonal" label class="font-weight-medium"><span :style="sheetStatusChip.color === 'deep-orange-darken-2' ? 'color: #111827;' : ''">{{ sheetStatusChip.label }}</span></v-chip>
          <span v-if="isBlankSheet && data.status !== 'reviewed'" style="color: #111827;" class="font-weight-medium">— ورقة غير مظلّلة بالكامل (0 إجابة)، راجع الصورة قبل الاعتماد</span>
        </div>
        <span v-if="positionLabel" class="font-mono text-caption font-weight-medium text-medium-emphasis px-1 flex-shrink-0">{{ positionLabel }}</span>
      </div>
      <!-- تقسيم نظيف إلى نصفين: يمين (الأسئلة / سجل التدقيق) + يسار (الورقة الممسوحة دائماً ظاهرة) -->
      <v-row dense class="flex-grow-1 review-split">
        <v-col cols="12" lg="6" class="d-flex flex-column">
          <div class="rounded-xl border bg-surface pa-3 d-flex flex-column flex-grow-1 pane-card">
            <div class="d-flex align-center justify-space-between flex-wrap gap-2 mb-2">
              <v-tabs v-model="activeTab" density="compact" color="primary" class="pane-tabs">
                <v-tab value="questions">الأسئلة ({{ questions.length }})</v-tab>
                <v-tab value="audit">سجل التدقيق ({{ auditLogs.length }})</v-tab>
              </v-tabs>
              <div v-if="activeTab === 'questions'" class="d-flex align-center gap-2 flex-wrap">
                <v-chip v-for="f in filterTabs" :key="f.key" size="small" :color="qFilter === f.key ? f.color : 'default'" :variant="qFilter === f.key ? 'flat' : 'tonal'" label class="cursor-pointer font-weight-medium filter-pill-chip" @click="qFilter = f.key">
                  {{ f.label }} ({{ f.count }})
                </v-chip>
              </div>
            </div>

            <div class="pane-scroll">
              <custom-data-table
                v-if="activeTab === 'questions'"
                v-bind="{ items: tableItems, getData: onTableQuery, headers: qHeaders, loading: false }"
                :hasFilter="false"
                :actions="false"
                :log="false"
                :restore="false"
              >
                <template #item-slot="{ item, key }">
                  <template v-if="key === 'question_number'"><span class="font-mono font-weight-medium">{{ item.question_number }}</span></template>
                  <template v-else-if="key === 'correct_choice'"><span class="font-mono text-success font-weight-medium">{{ displayCorrect(item) }}</span></template>
                  <template v-else-if="key === 'marked_col'"><span class="font-mono text-caption">{{ displayMarked(item) }}</span></template>
                  <template v-else-if="key === 'state_col'"><span class="text-caption">{{ detailStateLabel(item) }}</span></template>
                  <template v-else-if="key === 'policy_col'">
                    <span class="text-caption font-weight-medium" style="color: #111827;">
                      {{ item.policy_reason || '—' }}
                    </span>
                  </template>
                  <template v-else-if="key === 'decision_col'">
                    <v-chip size="x-small" :color="item.needs_review ? 'deep-orange-darken-2' : item.is_correct ? 'success' : 'error'" variant="tonal" label class="font-weight-medium text-no-wrap">
                      <span :style="item.needs_review ? 'color: #111827;' : ''">{{ item.needs_review ? 'يحتاج تدقيق' : item.is_correct ? 'صحيحة' : item.bubble_state === 'empty' ? 'فارغ' : 'خاطئة' }}</span>
                    </v-chip>
                  </template>
                  <template v-else-if="key === 'score_col'"><span class="text-caption font-weight-medium text-no-wrap">{{ item.marks_awarded }} من {{ item.assigned_weight }}</span></template>
                  <template v-else-if="key === 'action_col'">
                    <custom-btn v-if="item.needs_review" type="ok" variant="tonal" color="deep-orange-darken-2" text_color="#1E293B" label="اعتماد" icon="mdi-check-circle-outline" :click="() => openResolve(item)" />
                    <v-chip v-else size="small" color="success" variant="tonal" label prepend-icon="mdi-check-circle-outline" class="font-weight-medium">
                      معتمد
                    </v-chip>
                  </template>
                </template>
              </custom-data-table>

              <custom-data-table
                v-else
                v-bind="{ items: auditTableItems, getData: async () => auditTableItems, headers: auditHeaders, loading: false }"
                :hasFilter="false"
                :actions="false"
                :search="false"
                :log="false"
                :restore="false"
              >
                <template #item-slot="{ item, key }">
                  <template v-if="key === 'question_number'"><span class="font-mono">س{{ item.question_number }}</span></template>
                  <template v-else-if="key === 'change'"><span class="font-mono text-caption">{{ item.before?.final_marked_choice || 'فارغ' }} ← {{ item.after?.final_marked_choice || 'فارغ' }} ({{ item.before?.marks_awarded ?? 0 }} ← {{ item.after?.marks_awarded ?? 0 }})</span></template>
                  <template v-else-if="key === 'created_at'"><span class="font-mono text-caption">{{ formatDate(item.created_at) }}</span></template>
                </template>
              </custom-data-table>
            </div>
          </div>
        </v-col>

        <v-col cols="12" lg="6" class="d-flex flex-column">
          <div class="rounded-xl border bg-surface pa-3 d-flex flex-column flex-grow-1 pane-card">
            <div class="d-flex align-center justify-space-between flex-wrap gap-2 mb-2">
              <v-btn-toggle v-model="imgMode" density="compact" mandatory variant="outlined" color="primary">
                <v-btn value="annotated" size="x-small">الورقة المؤشّرة</v-btn>
                <v-btn value="original" size="x-small">الأصلية الخام</v-btn>
              </v-btn-toggle>
              <div class="d-flex align-center gap-1">
                <custom-btn is-icon variant="tonal" color="secondary" icon="minus" label="تصغير" :click="() => (zoom = Math.max(0.75, +(zoom - 0.25).toFixed(2)))" />
                <span class="font-mono text-caption font-weight-medium px-1">{{ Math.round(zoom * 100) }}%</span>
                <custom-btn is-icon variant="tonal" color="secondary" icon="plus" label="تكبير" :click="() => (zoom = Math.min(2.5, +(zoom + 0.25).toFixed(2)))" />
                <custom-btn type="refresh" variant="text" color="secondary" label="إعادة" :click="() => (zoom = 1)" />
              </div>
            </div>
            <div class="pane-scroll border rounded-lg pa-2 text-center sheet-canvas">
              <v-progress-circular v-if="imgLoading" indeterminate color="primary" class="my-12" />
              <img v-else-if="currentImgUrl" :src="currentImgUrl" :style="{ width: `${zoom * 100}%`, maxWidth: 'none', height: 'auto', display: 'block', margin: '0 auto' }" />
              <div v-else class="text-caption text-medium-emphasis py-10">تعذر تحميل صورة الورقة.</div>
            </div>
            <div class="d-flex flex-wrap align-center justify-center gap-3 pt-2 text-caption text-medium-emphasis">
              <span><span class="leg-dot" style="background:#16a02e"></span>صحيحة</span>
              <span><span class="leg-dot" style="background:#dc2626"></span>خاطئة (X)</span>
              <span><span class="leg-dot" style="background:#7c3aed"></span>تظليل مزدوج</span>
              <span><span class="leg-dot" style="background:#ea580c"></span>نصف مظلّلة</span>
              <span><span class="leg-dot" style="background:#c026d3"></span>مشطوب (X)</span>
              <span><span class="leg-dot" style="background:#1e8296"></span>أثر مسح</span>
            </div>
          </div>
        </v-col>
      </v-row>
    </div>

    <template #actions>
      <div dir="rtl" class="d-flex align-center justify-space-between flex-wrap gap-2 w-100 review-footer-bar">
        <div v-if="data && needsSheetReview" class="d-flex align-center gap-2 flex-wrap">
          <v-select v-model="adminStatus" :items="adminStatusOptions" item-title="title" item-value="value" label="حالة الورقة" variant="outlined" density="compact" hide-details style="min-width: 150px; max-width: 165px;" />
          <custom-check-box v-model="confirmChecked" color="success" :label="isBlankSheet && reviewCount === 0 ? 'أقرّ بفحص الورقة (0).' : 'أقرّ بفحص المعلّقات.'" :hide-details="true" class="flex-shrink-0" />
          <div class="d-flex align-center gap-2 flex-shrink-0">
            <custom-btn v-if="hasNext" type="add" color="success" variant="flat" icon="mdi-check-all" label="اعتماد وانتقال للتالية" :disabled="!confirmChecked || saving" :loading="saving" :click="() => confirmWholeSheet(true)" />
            <custom-btn type="add" :variant="hasNext ? 'tonal' : 'flat'" :color="hasNext ? 'primary' : 'success'" icon="mdi-check" :label="hasNext ? 'اعتماد فقط' : 'اعتماد مراجعة الورقة بالكامل'" :disabled="!confirmChecked || saving" :loading="saving" :click="() => confirmWholeSheet(false)" />
          </div>
        </div>
        <span v-else-if="data" class="text-caption text-success font-weight-medium">
          <v-icon start size="15">mdi-check-decagram</v-icon>{{ isBlankSheet ? 'تم فحص واعتماد هذه الورقة غير المظلّلة.' : 'لا توجد أسئلة معلّقة في هذه الورقة.' }}
        </span>
        <span v-else />
        <div class="d-flex align-center gap-2">
          <template v-if="hasPrev || hasNext">
            <custom-btn type="prev" variant="outlined" color="primary" label="السابقة" :disabled="!hasPrev || saving" :click="() => $emit('prev')" />
            <span v-if="positionLabel" class="font-mono text-caption font-weight-medium text-medium-emphasis px-1">{{ positionLabel }}</span>
            <custom-btn type="next" variant="outlined" color="primary" label="التالية" :disabled="!hasNext || saving" :click="() => $emit('next')" />
          </template>
          <custom-btn type="cancel" variant="outlined" label="إغلاق" :click="() => $emit('update:modelValue', false)" />
        </div>
      </div>
    </template>
  </custom-dialog>

  <custom-dialog v-model="resolveOpen" :title="`اعتماد قرار السؤال س${resolveTarget?.question_number || ''}`" width="480">
    <div dir="rtl" class="d-flex flex-column gap-3">
      <v-select v-model="resolveChoice" :items="choiceOptions" label="الخيار المعتمد النهائي" variant="outlined" density="compact" hide-details />
      <v-select v-model="resolveReason" :items="reasonChoices" item-title="title" item-value="value" label="سبب القرار (إلزامي للتدقيق)" variant="outlined" density="compact" hide-details />
      <v-text-field v-model="resolveNote" label="ملاحظة إضافية (اختياري)" variant="outlined" density="compact" hide-details />
    </div>
    <template #actions>
      <div class="d-flex justify-end gap-2 w-100">
        <custom-btn type="cancel" variant="outlined" label="إلغاء" :click="() => (resolveOpen = false)" />
        <custom-btn type="add" color="primary" icon="mdi-check-circle-outline" label="اعتماد القرار وتحديث الدرجة" :loading="saving" :click="submitResolve" />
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
  hasPrev: { type: Boolean, default: false },
  hasNext: { type: Boolean, default: false },
  positionLabel: { type: String, default: '' },
})
const emit = defineEmits(['update:modelValue', 'updated', 'prev', 'next'])
const instance = getCurrentInstance()
const showAlert = (type, payload) => instance?.appContext?.config?.globalProperties?.$alert?.(type, payload)
const showSnack = (type, payload) => (instance?.appContext?.config?.globalProperties?.$snack || showAlert)(type, payload)

const loading = ref(false); const switching = ref(false); const saving = ref(false); const data = ref(null); const auditLogs = ref([])
let loadSeq = 0
const activeTab = ref('questions'); const qFilter = ref('review'); const search = ref(''); const page = ref(1); const pageSize = ref(10)
const imgMode = ref('annotated'); const imgLoading = ref(false); const zoom = ref(1)
const annUrl = ref(''); const origUrl = ref(''); const confirmChecked = ref(false)
const resolveOpen = ref(false); const resolveTarget = ref(null); const resolveChoice = ref('EMPTY'); const resolveReason = ref('OTHER'); const resolveNote = ref(''); const adminStatus = ref('regular')
const adminStatusOptions = computed(() => data.value?.admin_status_choices || [{ value: 'regular', title: 'منتظم (حاضر)' }, { value: 'absent', title: 'غائب' }, { value: 'cheating', title: 'غش' }, { value: 'disruption', title: 'شغب / حرمان' }, { value: 'phone', title: 'تلفون / محجوب' }, { value: 'other', title: 'أخرى' }])

const qHeaders = [
  { title: 'س', key: 'question_number', sortable: false, align: 'center', width: '50px' },
  { title: 'النموذجية', key: 'correct_choice', sortable: false, align: 'center', width: '74px' },
  { title: 'الطالب', key: 'marked_col', sortable: false, align: 'center', width: '95px' },
  { title: 'الحالة', key: 'state_col', sortable: false, align: 'center', width: '105px' },
  { title: 'سبب القرار (السياسة)', key: 'policy_col', sortable: false, width: '215px' },
  { title: 'النتيجة', key: 'decision_col', sortable: false, align: 'center', width: '92px' },
  { title: 'الدرجة', key: 'score_col', sortable: false, align: 'center', width: '68px' },
  { title: 'قرار', key: 'action_col', sortable: false, align: 'center', width: '88px' },
]
const auditHeaders = [
  { title: 'السؤال', key: 'question_number', sortable: false, align: 'center', width: '70px' },
  { title: 'المراجع', key: 'reviewer_name', sortable: false, width: '120px' },
  { title: 'السبب', key: 'reason_label', sortable: false, width: '160px' },
  { title: 'التغيير', key: 'change', sortable: false, width: '170px' },
  { title: 'الوقت', key: 'created_at', sortable: false, width: '130px' },
]

const questions = computed(() => data.value?.questions || [])
const reviewCount = computed(() => questions.value.filter((q) => q.needs_review).length)
const isBlankSheet = computed(() => Boolean(data.value?.is_blank_sheet) || (questions.value.length > 0 && questions.value.every((q) => q.bubble_state === 'empty' && !q.marked_choice)))
const needsSheetReview = computed(() => reviewCount.value > 0 || (isBlankSheet.value && data.value?.status !== 'reviewed'))
const sheetStatusChip = computed(() => {
  if (reviewCount.value > 0) return { color: 'deep-orange-darken-2', label: `${reviewCount.value} سؤال يحتاج تدقيق` }
  if (isBlankSheet.value && data.value?.status !== 'reviewed') return { color: 'deep-orange-darken-2', label: 'ورقة فارغة بالكامل — تحتاج تدقيق واعتماد' }
  if (data.value?.admin_status && data.value.admin_status !== 'regular') return { color: data.value.admin_status === 'absent' || data.value.admin_status === 'cheating' ? 'error' : 'amber-darken-3', label: `معتمدة (${data.value.admin_status_label})` }
  if (isBlankSheet.value) return { color: 'success', label: 'تم اعتماد الورقة (فارغة)' }
  return { color: 'success', label: 'لا توجد أسئلة معلّقة' }
})
const maxScore = computed(() => questions.value.reduce((s, q) => s + Number(q.assigned_weight || 0), 0))
const filterTabs = computed(() => [
  { key: 'review', label: 'معلقة', color: 'deep-orange-darken-2', count: reviewCount.value },
  { key: 'multiple', label: 'مزدوج', color: 'amber-darken-4', count: questions.value.filter((q) => q.bubble_state === 'multiple').length },
  { key: 'all', label: 'الكل', color: 'primary', count: questions.value.length },
])
const filteredQuestions = computed(() => {
  const sq = (search.value || '').trim()
  return questions.value.filter((q) => {
    if (qFilter.value === 'review' && !q.needs_review) return false
    if (qFilter.value === 'multiple' && q.bubble_state !== 'multiple') return false
    if (sq && !String(q.question_number).includes(sq)) return false
    return true
  })
})
const tableItems = computed(() => {
  const all = filteredQuestions.value; const total = all.length
  const numPages = Math.max(1, Math.ceil(total / pageSize.value))
  const curPage = Math.min(Math.max(1, page.value), numPages)
  return { results: all.slice((curPage - 1) * pageSize.value, curPage * pageSize.value), count: total, pagination: { count: total, total, num_pages: numPages, current_page: curPage } }
})
const auditTableItems = computed(() => ({ results: auditLogs.value, count: auditLogs.value.length, pagination: { count: auditLogs.value.length, total: auditLogs.value.length, num_pages: 1, current_page: 1 } }))
const onTableQuery = async (req) => {
  const q = req?.params || req || {}
  if (Object.prototype.hasOwnProperty.call(q, 'search')) search.value = String(q.search || '')
  if (q.page_size) pageSize.value = Number(q.page_size) || 10
  if (q.page) page.value = Number(q.page) || 1
  return tableItems.value
}
const currentImgUrl = computed(() => (imgMode.value === 'annotated' ? annUrl.value : origUrl.value))
const isEnglishSheet = computed(() => questions.value.some((q) => ['T', 'F', 'A', 'B', 'C', 'D', 'E'].includes(String(q?.marked_choice || '').trim().toUpperCase())))
const choiceOptions = computed(() => {
  const en = isEnglishSheet.value
  const list = resolveTarget.value?.is_true_false ? (en ? [{ title: 'T (True)', value: 'T' }, { title: 'F (False)', value: 'F' }] : [{ title: 'صح', value: 'صح' }, { title: 'خطأ', value: 'خطأ' }]) : (en ? ['A', 'B', 'C', 'D'] : ['1', '2', '3', '4']).map((v) => ({ title: v, value: v }))
  return [...list, { title: 'فارغ / ملغي (0)', value: 'EMPTY' }]
})
const displayCorrect = (q) => {
  const c = String(q?.correct_choice || '').trim().toUpperCase()
  if (!c) return '—'
  if (isEnglishSheet.value) return q?.is_true_false ? ({ A: 'T', B: 'F', T: 'T', F: 'F', 'صح': 'T', 'خطأ': 'F', '1': 'T', '2': 'F' }[c] || q.correct_choice) : ({ '1': 'A', '2': 'B', '3': 'C', '4': 'D', '5': 'E' }[c] || c)
  return q?.is_true_false ? ({ A: 'صح', B: 'خطأ', T: 'صح', F: 'خطأ', TRUE: 'صح', FALSE: 'خطأ', '1': 'صح', '2': 'خطأ' }[c] || q.correct_choice) : ({ A: '1', B: '2', C: '3', D: '4', E: '5' }[c] || q.correct_choice)
}
const displayMarked = (q) => (!q?.marked_choice ? (q?.bubble_state === 'empty' ? 'فارغ' : '—') : q.bubble_state === 'half_filled' ? `${q.marked_choice} (نصف)` : q.bubble_state === 'crossed' ? `${q.marked_choice} (مشطوب)` : q.marked_choice)
const detailStateLabel = (q) => {
  const st = q?.bubble_state
  if (st === 'multiple') {
    if (q?.is_true_false && Number(q.marks_awarded || 0) === 0) return 'تظليل مزدوج (صح/خطأ · صفر)'
    if (Number(q.marks_awarded || 0) > 0 && Number(q.marks_awarded || 0) < Number(q.assigned_weight || 1)) return 'تظليل مزدوج (50% جزئية)'
    if (Number(q.marks_awarded || 0) === 0) return 'تظليل مزدوج (كلاهما خطأ)'
    return 'تظليل مزدوج'
  }
  return ({ single: 'مظلّلة', filled: 'مظلّلة', ambiguous: 'تعارض / تدقيق', empty: 'فارغة', half_filled: 'نصف مظلّلة', crossed: 'مشطوب', erased: 'أثر مسح' }[st] || st || '—')
}
const formatDate = (iso) => (iso ? String(iso).slice(0, 16).replace('T', ' ') : '—')
const revokeImgs = () => { if (annUrl.value) URL.revokeObjectURL(annUrl.value); if (origUrl.value) URL.revokeObjectURL(origUrl.value); annUrl.value = ''; origUrl.value = '' }
const preloadImage = (url) => new Promise((resolve) => {
  if (!url) { resolve(); return }
  const im = new Image()
  im.onload = () => resolve()
  im.onerror = () => resolve()
  im.src = url
})

const ensureImg = async () => {
  if (!props.submissionId || !props.modelValue) return
  const seq = loadSeq
  const needAnn = imgMode.value === 'annotated' && !annUrl.value
  const needOrig = imgMode.value === 'original' && !origUrl.value
  if (!needAnn && !needOrig) return
  imgLoading.value = true
  try {
    if (needAnn) {
      const r = await api.get('/api/omr/archive-grading/annotated-preview/', { params: { submission_id: props.submissionId }, responseType: 'blob' })
      if (seq === loadSeq) annUrl.value = URL.createObjectURL(new Blob([r.data]))
    }
    if (needOrig) {
      const r = await api.get('/api/omr/scan-archive/file-preview/', { params: { kind: 'archived', id: props.submissionId }, responseType: 'blob' })
      if (seq === loadSeq) origUrl.value = URL.createObjectURL(new Blob([r.data]))
    }
  } catch (err) { console.warn('Image load failed:', err) } finally { if (seq === loadSeq) imgLoading.value = false }
}
const loadAll = async () => {
  if (!props.submissionId) return
  const seq = ++loadSeq
  const hasPrevData = Boolean(data.value)
  if (hasPrevData) switching.value = true
  else loading.value = true
  confirmChecked.value = false
  const targetId = props.submissionId
  const fetchMode = imgMode.value
  try {
    const imgReq = fetchMode === 'annotated'
      ? api.get('/api/omr/archive-grading/annotated-preview/', { params: { submission_id: targetId }, responseType: 'blob' }).catch(() => null)
      : api.get('/api/omr/scan-archive/file-preview/', { params: { kind: 'archived', id: targetId }, responseType: 'blob' }).catch(() => null)
    const [dResp, aResp, iResp] = await Promise.all([
      api.get('/api/omr/archive-grading/submission-details/', { params: { submission_id: targetId } }),
      api.get('/api/omr/archive-review/audit-logs/', { params: { submission_id: targetId } }),
      imgReq,
    ])
    if (seq !== loadSeq) return
    const nextUrl = iResp?.data ? URL.createObjectURL(new Blob([iResp.data])) : ''
    await preloadImage(nextUrl)
    if (seq !== loadSeq) { if (nextUrl) URL.revokeObjectURL(nextUrl); return }
    revokeImgs(); if (fetchMode === 'annotated') annUrl.value = nextUrl; else origUrl.value = nextUrl
    data.value = dResp.data; auditLogs.value = aResp.data?.results || []; adminStatus.value = dResp.data?.admin_status || 'regular'; page.value = 1; search.value = ''
    qFilter.value = questions.value.some((q) => q.needs_review) ? 'review' : 'all'
  } catch (err) {
    if (seq === loadSeq) showAlert('errorData', { message: err?.response?.data?.message || 'تعذر تحميل بيانات الورقة.' })
  } finally { if (seq === loadSeq) { loading.value = false; switching.value = false } }
}
const openResolve = (q) => {
  const raw = String(q.marked_choice || '').trim()
  const validSingle = ['1', '2', '3', '4', 'صح', 'خطأ', 'A', 'B', 'C', 'D', 'E', 'T', 'F'].includes(raw.toUpperCase()) && q.bubble_state !== 'multiple'
  resolveTarget.value = q; resolveChoice.value = validSingle ? (isEnglishSheet.value ? raw.toUpperCase() : raw) : 'EMPTY'
  resolveReason.value = q.bubble_state === 'multiple' ? 'MULTIPLE_RESOLVED' : 'OTHER'; resolveNote.value = ''; resolveOpen.value = true
}
const loadMetaOnly = async (refreshAnnotated = false) => {
  if (!props.submissionId) return
  const targetId = props.submissionId
  try {
    const reqs = [
      api.get('/api/omr/archive-grading/submission-details/', { params: { submission_id: targetId } }),
      api.get('/api/omr/archive-review/audit-logs/', { params: { submission_id: targetId } }),
    ]
    if (refreshAnnotated && imgMode.value === 'annotated') {
      reqs.push(api.get('/api/omr/archive-grading/annotated-preview/', { params: { submission_id: targetId }, responseType: 'blob' }).catch(() => null))
    }
    const [dResp, aResp, iResp] = await Promise.all(reqs)
    if (targetId !== props.submissionId) return
    if (iResp?.data) {
      const nextUrl = URL.createObjectURL(new Blob([iResp.data]))
      await preloadImage(nextUrl)
      if (targetId === props.submissionId) { if (annUrl.value) URL.revokeObjectURL(annUrl.value); annUrl.value = nextUrl }
      else URL.revokeObjectURL(nextUrl)
    }
    data.value = dResp.data; auditLogs.value = aResp.data?.results || []; adminStatus.value = dResp.data?.admin_status || 'regular'; confirmChecked.value = false
  } catch (err) { showAlert('errorData', { message: err?.response?.data?.message || 'تعذر تحديث بيانات الورقة.' }) }
}
const submitResolve = async () => {
  if (!resolveTarget.value) return
  saving.value = true
  try {
    const resp = await api.post('/api/omr/archive-review/resolve-question/', { submission_id: props.submissionId, question_number: resolveTarget.value.question_number, final_choice: resolveChoice.value, reason_code: resolveReason.value, reason_text: resolveNote.value })
    showSnack('success', { message: resp.data?.message || 'تم حفظ القرار.' })
    resolveOpen.value = false; await loadMetaOnly(true); emit('updated', { submissionId: props.submissionId, status: data.value?.status })
  } catch (err) { showAlert('errorData', { message: err?.response?.data?.message || 'تعذر حفظ القرار.' }) } finally { saving.value = false }
}
const confirmWholeSheet = async (goNext = false) => {
  saving.value = true
  try {
    const isBlankOnly = isBlankSheet.value && reviewCount.value === 0
    const resp = await api.post('/api/omr/archive-review/confirm-sheet/', { submission_id: props.submissionId, admin_status: adminStatus.value, reason_code: isBlankOnly ? 'BLANK_CONFIRMED' : 'OTHER', reason_text: isBlankOnly ? `تأكيد ورقة غير مظلّلة (${adminStatus.value})` : 'تأكيد مراجعة الورقة واعتماد نتيجتها الحالية' })
    showSnack('success', { message: resp.data?.message || 'تم اعتماد الورقة.' })
    emit('updated', { submissionId: props.submissionId, status: 'reviewed', adminStatus: adminStatus.value, adminStatusLabel: resp.data?.admin_status_label })
    if (goNext && props.hasNext) emit('next')
    else await loadMetaOnly(false)
  } catch (err) { showAlert('errorData', { message: err?.response?.data?.message || 'تعذر اعتماد الورقة.' }) } finally { saving.value = false }
}

watch(imgMode, ensureImg)
watch([qFilter, search], () => { page.value = 1 })
watch(() => [props.modelValue, props.submissionId], ([open]) => { if (open) { activeTab.value = 'questions'; zoom.value = 1; loadAll() } else { loadSeq++; data.value = null; revokeImgs() } })
onBeforeUnmount(revokeImgs)
</script>

<style scoped>
.review-shell { height: 100%; min-height: 0; }
.switch-bar-slot { height: 3px; flex: 0 0 3px; margin-bottom: 8px; overflow: hidden; }
.review-topbar { min-height: 44px; flex: 0 0 auto; }
.review-footer-bar { min-height: 44px; flex: 0 0 auto; }
.review-split { min-height: 0; }
.pane-card { height: 68vh; min-height: 500px; max-height: 68vh; }
.pane-scroll { flex: 1 1 auto; min-height: 0; overflow: auto; }
.sheet-canvas { background: #f8fafc; }
.pane-tabs :deep(.v-tab) { font-size: 0.8rem; min-width: auto; padding: 0 12px; }
.filter-pill-chip { height: 28px !important; padding: 0 12px !important; justify-content: center; }
.filter-pill-chip :deep(.v-chip__content) { display: inline-flex; align-items: center; justify-content: center; line-height: 1; }
.leg-dot { display: inline-block; width: 9px; height: 9px; border-radius: 50%; margin-left: 4px; vertical-align: middle; }
</style>
