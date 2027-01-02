<template>
  <custom-dialog
    :model-value="modelValue"
    :title="data ? `${data.student_name || 'ورقة طالب'} — جلوس ${data.seat_number || ''}` : 'تفاصيل ورقة الإجابة'"
    width="1240"
    height="90vh"
    @update:model-value="$emit('update:modelValue', $event)"
  >
    <div v-if="loading" class="pa-3"><v-skeleton-loader type="article, table-row@8" /></div>
    <v-alert v-else-if="!data" type="info" variant="tonal" density="compact">لا تتوفر بيانات لهذه الورقة.</v-alert>
    <div v-else class="inspector-root">
      <!-- شريط البيانات والإحصائيات العلوي (مستلهم من الشاشة الرسمية بتنظيم أنظف) -->
      <div class="meta-strip rounded-xl border bg-surface px-3 py-2 mb-3">
        <div class="meta-cell"><span class="meta-k">رقم الجلوس</span><strong class="font-mono text-body-2">{{ data.seat_number || '—' }}</strong></div>
        <div class="meta-cell"><span class="meta-k">النموذج</span><strong class="font-mono text-body-2">{{ data.model_code || '—' }}</strong></div>
        <div class="meta-cell meta-status" :class="stats.review > 0 ? 'is-warn' : 'is-ok'">
          <span class="meta-k">الحالة</span>
          <strong class="text-caption">{{ stats.review > 0 ? 'يحتاج تدقيق' : 'مكتملة' }}</strong>
        </div>
        <div class="meta-cell">
          <span class="meta-k">الدرجة المحسوبة</span>
          <strong class="font-mono text-body-2 text-primary">{{ data.total_score ?? '—' }} / {{ stats.maxScore }} ({{ stats.pct }}%)</strong>
        </div>
        <v-divider vertical class="mx-1 d-none d-md-block" style="height: 28px;" />
        <div class="stat-pill"><span>الأسئلة</span><strong class="font-mono">{{ questions.length }}</strong></div>
        <div class="stat-pill text-success"><span>صحيحة</span><strong class="font-mono">{{ stats.correct }}</strong></div>
        <div class="stat-pill text-error"><span>خاطئة</span><strong class="font-mono">{{ stats.wrong }}</strong></div>
        <div class="stat-pill text-purple"><span>مشطوب</span><strong class="font-mono">{{ stats.crossed }}</strong></div>
        <div class="stat-pill text-deep-orange"><span>نصف مظلل</span><strong class="font-mono">{{ stats.half }}</strong></div>
        <div class="stat-pill text-warning"><span>مزدوج</span><strong class="font-mono">{{ stats.multiple }}</strong></div>
        <div class="stat-pill text-medium-emphasis"><span>لم يُجب</span><strong class="font-mono">{{ stats.empty }}</strong></div>
      </div>

      <!-- التبويبات الثلاثة الرسمية -->
      <v-tabs v-model="activeTab" color="primary" density="comfortable" class="border-b mb-3">
        <v-tab value="questions" class="font-weight-medium">
          <v-icon start size="18">mdi-format-list-numbered</v-icon>
          جدول تفصيل الأسئلة والدوائر ({{ questions.length }})
        </v-tab>
        <v-tab value="annotated" class="font-weight-medium">
          <v-icon start size="18">mdi-check-circle-outline</v-icon>
          ورقة فحص وتدقيق الذكاء الاصطناعي
        </v-tab>
        <v-tab value="original" class="font-weight-medium">
          <v-icon start size="18">mdi-image-outline</v-icon>
          الورقة الممسوحة الأصلية
        </v-tab>
      </v-tabs>

      <!-- تبويب 1: جدول الأسئلة -->
      <div v-if="activeTab === 'questions'">
        <div class="d-flex align-center gap-1 flex-wrap mb-2">
          <v-chip v-for="f in filterTabs" :key="f.key" size="small" :color="qFilter === f.key ? f.color : 'default'" :variant="qFilter === f.key ? 'flat' : 'tonal'" label class="cursor-pointer font-weight-medium" @click="qFilter = f.key">
            {{ f.label }} ({{ f.count }})
          </v-chip>
        </div>
        <div class="table-scroll">
          <custom-data-table
            v-bind="{ items: tableItems, getData: onTableQuery, headers: qHeaders, loading: false }"
            :hasFilter="false"
            :actions="false"
            :log="false"
            :restore="false"
          >
            <template #item-slot="{ item, key }">
              <template v-if="key === 'question_number'">
                <span class="font-mono font-weight-bold">{{ item.question_number }}</span>
              </template>
              <template v-else-if="key === 'q_type'">
                <v-chip size="x-small" :color="item.is_true_false ? 'teal' : 'indigo'" variant="tonal" label class="font-weight-regular">
                  {{ item.is_true_false ? 'صح/خطأ' : 'اختيار' }}
                </v-chip>
              </template>
              <template v-else-if="key === 'correct_choice'">
                <span class="font-mono font-weight-medium text-success">{{ displayCorrect(item) }}</span>
              </template>
              <template v-else-if="key === 'marked_col'">
                <span class="font-mono font-weight-medium" :class="choiceClass(item)">{{ displayMarked(item) }}</span>
              </template>
              <template v-else-if="key === 'state_col'">
                <span class="text-caption">{{ stateLabel(item.bubble_state) }}</span>
              </template>
              <template v-else-if="key === 'decision_col'">
                <v-chip size="x-small" :color="decisionColor(item)" variant="tonal" label class="font-weight-medium">
                  {{ decisionLabel(item) }}
                </v-chip>
              </template>
              <template v-else-if="key === 'score_col'">
                <span class="text-caption font-weight-medium text-no-wrap">{{ item.marks_awarded }} من {{ item.assigned_weight }}</span>
              </template>
              <template v-else-if="key === 'conf_col'">
                <span class="font-mono text-caption">{{ item.confidence !== null ? `${item.confidence}%` : '—' }}</span>
              </template>
            </template>
          </custom-data-table>
        </div>
      </div>

      <!-- تبويب 2 و 3: الورقة المؤشرة بالذكاء الاصطناعي / الورقة الأصلية -->
      <div v-else class="d-flex flex-column gap-2">
        <div class="d-flex align-center justify-space-between flex-wrap gap-2">
          <div class="text-caption text-medium-emphasis">
            الملف: <strong class="font-mono">{{ data.source_filename || '—' }}</strong>
            <span v-if="data.envelope_code" class="ms-2">• المظروف: <strong class="font-mono">{{ data.envelope_code }}</strong></span>
          </div>
          <div class="d-flex align-center gap-1">
            <v-btn icon size="x-small" variant="tonal" title="تصغير" @click="zoom = Math.max(0.75, +(zoom - 0.25).toFixed(2))"><v-icon size="16">mdi-minus</v-icon></v-btn>
            <v-chip size="x-small" label class="font-mono">{{ Math.round(zoom * 100) }}%</v-chip>
            <v-btn icon size="x-small" variant="tonal" title="تكبير" @click="zoom = Math.min(2.5, +(zoom + 0.25).toFixed(2))"><v-icon size="16">mdi-plus</v-icon></v-btn>
            <v-btn icon size="x-small" variant="tonal" title="ملاءمة" @click="zoom = 1"><v-icon size="16">mdi-fit-to-screen-outline</v-icon></v-btn>
          </div>
        </div>
        <div class="sheet-stage border rounded-xl">
          <div v-if="(activeTab === 'annotated' && annLoading) || (activeTab === 'original' && origLoading)" class="d-flex align-center justify-center py-12">
            <v-progress-circular indeterminate color="primary" size="32" />
          </div>
          <img
            v-else-if="activeTab === 'annotated' ? annUrl : origUrl"
            :src="activeTab === 'annotated' ? annUrl : origUrl"
            class="sheet-photo"
            :style="{ transform: `scale(${zoom})`, transformOrigin: 'top center' }"
          />
          <div v-else class="text-center text-caption text-medium-emphasis py-12">تعذر تحميل الصورة.</div>
        </div>
        <div v-if="activeTab === 'annotated'" class="legend-bar rounded-lg border px-3 py-2 d-flex flex-wrap justify-center gap-4 text-caption">
          <span class="text-success font-weight-medium">● إجابة صحيحة</span>
          <span class="text-error font-weight-medium">✖ إجابة خاطئة</span>
          <span class="text-purple font-weight-medium">● تظليل مزدوج (تدقيق)</span>
          <span class="text-deep-orange font-weight-medium">● نصف مظللة / باهتة</span>
          <span class="text-pink-darken-1 font-weight-medium">☒ مشطوب بالقلم</span>
          <span class="text-medium-emphasis">• دائرة فارغة مكتشفة</span>
        </div>
      </div>
    </div>

    <template #actions>
      <div class="d-flex justify-space-between align-center flex-wrap gap-2 w-100">
        <span class="text-caption text-medium-emphasis">تم التحليل الآلي عبر محرك الذكاء الاصطناعي</span>
        <div class="d-flex gap-2">
          <custom-btn type="cancel" variant="outlined" label="إغلاق" :click="() => $emit('update:modelValue', false)" />
          <v-btn v-if="stats.review > 0" color="warning" variant="flat" prepend-icon="mdi-eye-outline" density="comfortable" @click="$router.push(`/omr-archive-review?exam=${data?.exam_id || ''}`)">
            الانتقال للمراجعة البشرية
          </v-btn>
        </div>
      </div>
    </template>
  </custom-dialog>
</template>

<script setup>
import { ref, computed, watch, onBeforeUnmount } from 'vue'
import api from '@/services/omr/client.js'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  submissionId: { type: [Number, String], default: null },
  initialFilter: { type: String, default: 'all' },
})
defineEmits(['update:modelValue'])

const loading = ref(false)
const data = ref(null)
const activeTab = ref('questions')
const qFilter = ref('all')
const search = ref('')
const zoom = ref(1)
const annUrl = ref('')
const origUrl = ref('')
const annLoading = ref(false)
const origLoading = ref(false)

const revokeAll = () => {
  if (annUrl.value) { window.URL.revokeObjectURL(annUrl.value); annUrl.value = '' }
  if (origUrl.value) { window.URL.revokeObjectURL(origUrl.value); origUrl.value = '' }
}

const fetchBlob = async (url, params) => {
  const resp = await api.get(url, { params, responseType: 'blob' })
  return window.URL.createObjectURL(new Blob([resp.data]))
}

const loadDetails = async () => {
  if (!props.submissionId) return
  loading.value = true; data.value = null; revokeAll(); activeTab.value = 'questions'; zoom.value = 1; search.value = ''
  qFilter.value = props.initialFilter || 'all'
  page.value = 1
  try {
    const resp = await api.get('/api/omr/archive-grading/submission-details/', { params: { submission_id: props.submissionId } })
    data.value = resp.data
  } catch (err) {
    console.warn('Failed to load AI details:', err)
  } finally {
    loading.value = false
  }
}

const ensureTabImage = async (tab) => {
  if (!props.submissionId) return
  if (tab === 'annotated' && !annUrl.value && !annLoading.value) {
    annLoading.value = true
    try { annUrl.value = await fetchBlob('/api/omr/archive-grading/annotated-preview/', { submission_id: props.submissionId }) }
    catch (err) { console.warn('Annotated preview error:', err) }
    finally { annLoading.value = false }
  }
  if (tab === 'original' && !origUrl.value && !origLoading.value) {
    origLoading.value = true
    try { origUrl.value = await fetchBlob('/api/omr/scan-archive/file-preview/', { kind: 'archived', id: props.submissionId }) }
    catch (err) { console.warn('Original preview error:', err) }
    finally { origLoading.value = false }
  }
}

const questions = computed(() => data.value?.questions || [])
const stats = computed(() => {
  const qs = questions.value
  const maxScore = qs.reduce((s, q) => s + Number(q.assigned_weight || 0), 0)
  const score = Number(data.value?.total_score || 0)
  const correct = qs.filter((q) => q.is_correct === true && q.bubble_state !== 'multiple').length
  const wrong = qs.filter((q) => q.is_correct === false && q.bubble_state !== 'empty' && q.bubble_state !== 'multiple' && q.bubble_state !== 'crossed').length
  const multiple = qs.filter((q) => q.bubble_state === 'multiple').length
  const crossed = qs.filter((q) => q.bubble_state === 'crossed').length
  const half = qs.filter((q) => q.bubble_state === 'half_filled').length
  const empty = qs.filter((q) => q.bubble_state === 'empty').length
  const review = qs.filter((q) => q.needs_review).length
  return { maxScore: maxScore.toFixed(0), pct: maxScore > 0 ? Math.round((score / maxScore) * 1000) / 10 : 0, correct, wrong, multiple, crossed, half, empty, review }
})
const filterTabs = computed(() => [
  { key: 'all', label: 'الكل', color: 'primary', count: questions.value.length },
  { key: 'review', label: 'مراجعة', color: 'warning', count: stats.value.review },
  { key: 'multiple', label: 'مزدوج', color: 'orange', count: stats.value.multiple },
  { key: 'wrong', label: 'خاطئة', color: 'error', count: stats.value.wrong },
  { key: 'empty', label: 'لم يُجب', color: 'secondary', count: stats.value.empty },
  { key: 'correct', label: 'صحيحة', color: 'success', count: stats.value.correct },
])
const filteredQuestions = computed(() => {
  const sq = (search.value || '').trim()
  return questions.value.filter((q) => {
    if (sq && !String(q.question_number).includes(sq)) return false
    if (qFilter.value === 'review') return q.needs_review
    if (qFilter.value === 'multiple') return q.bubble_state === 'multiple'
    if (qFilter.value === 'wrong') return q.is_correct === false && !['empty', 'multiple', 'crossed'].includes(q.bubble_state)
    if (qFilter.value === 'empty') return q.bubble_state === 'empty'
    if (qFilter.value === 'correct') return q.is_correct === true && q.bubble_state !== 'multiple'
    return true
  })
})
const qHeaders = [
  { title: 'رقم السؤال', key: 'question_number', sortable: false, align: 'center', width: '90px' },
  { title: 'النوع', key: 'q_type', sortable: false, align: 'center', width: '90px' },
  { title: 'الإجابة النموذجية', key: 'correct_choice', sortable: false, align: 'center', width: '125px' },
  { title: 'تظليل الطالب المكتشف', key: 'marked_col', sortable: false, align: 'center', width: '165px' },
  { title: 'حالة الدائرة', key: 'state_col', sortable: false, align: 'center', width: '165px' },
  { title: 'النتيجة', key: 'decision_col', sortable: false, align: 'center', width: '145px' },
  { title: 'الدرجة', key: 'score_col', sortable: false, align: 'center', width: '95px' },
  { title: 'ثقة الذكاء الاصطناعي', key: 'conf_col', sortable: false, align: 'center', width: '130px' },
]
const page = ref(1)
const pageSize = ref(10)
const tableItems = computed(() => {
  const all = filteredQuestions.value
  const total = all.length
  const numPages = Math.max(1, Math.ceil(total / pageSize.value))
  const curPage = Math.min(Math.max(1, page.value), numPages)
  const start = (curPage - 1) * pageSize.value
  const slice = all.slice(start, start + pageSize.value)
  return {
    results: slice,
    count: total,
    pagination: { count: total, total, num_pages: numPages, current_page: curPage },
  }
})
const onTableQuery = async (req) => {
  const q = req?.params || req || {}
  if (Object.prototype.hasOwnProperty.call(q, 'search')) search.value = String(q.search || '')
  if (q.page_size) pageSize.value = Math.max(1, Number(q.page_size) || 10)
  if (q.page) page.value = Math.max(1, Number(q.page) || 1)
  return tableItems.value
}
watch([qFilter, search], () => { page.value = 1 })
const isEnglishSheet = computed(() => questions.value.some((q) => ['T', 'F', 'A', 'B', 'C', 'D', 'E'].includes(String(q?.marked_choice || '').trim().toUpperCase())))
const displayCorrect = (q) => {
  const c = String(q?.correct_choice || '').trim().toUpperCase()
  if (!c) return '—'
  if (isEnglishSheet.value) return q?.is_true_false ? ({ A: 'T', B: 'F', T: 'T', F: 'F', 'صح': 'T', 'خطأ': 'F', '1': 'T', '2': 'F' }[c] || q.correct_choice) : ({ '1': 'A', '2': 'B', '3': 'C', '4': 'D', '5': 'E' }[c] || c)
  if (q?.is_true_false) return ({ A: 'صح', B: 'خطأ', T: 'صح', F: 'خطأ', TRUE: 'صح', FALSE: 'خطأ', '1': 'صح', '2': 'خطأ' }[c] || q.correct_choice)
  return ({ A: '1', B: '2', C: '3', D: '4', E: '5' }[c] || q.correct_choice)
}
const displayMarked = (q) => {
  if (!q?.marked_choice) return q?.bubble_state === 'empty' ? 'فارغ' : '—'
  if (q.bubble_state === 'half_filled') return `${q.marked_choice} (نصف مظللة)`
  if (q.bubble_state === 'crossed') return `${q.marked_choice} (مشطوب)`
  if (q.bubble_state === 'multiple') return `${q.marked_choice} (مظللة)`
  return q.marked_choice
}
const stateLabel = (st) => ({
  single: 'مظلّلة',
  filled: 'مظلّلة',
  multiple: 'تظليل مزدوج',
  ambiguous: 'تعارض / تدقيق',
  empty: 'دائرة فارغة',
  half_filled: 'نصف مظلّلة / جزئي',
  crossed: 'مشطوب / علامة غير معتمدة',
  erased: 'أثر مسح بالممحاة',
}[st] || st || '—')
const choiceClass = (q) => (q.bubble_state === 'multiple' ? 'text-warning' : q.bubble_state === 'crossed' ? 'text-purple' : q.bubble_state === 'half_filled' ? 'text-deep-orange' : q.is_correct ? 'text-primary' : q.bubble_state === 'empty' ? 'text-medium-emphasis' : 'text-error')
const decisionColor = (q) => (q.bubble_state === 'crossed' ? 'purple' : q.bubble_state === 'half_filled' ? 'deep-orange' : q.needs_review ? 'warning' : q.bubble_state === 'multiple' ? 'orange' : q.is_correct ? 'success' : q.bubble_state === 'empty' ? 'secondary' : 'error')
const decisionLabel = (q) => {
  if (q.bubble_state === 'crossed') return q.needs_review ? 'مشطوب (تدقيق)' : 'مشطوب'
  if (q.bubble_state === 'half_filled') return q.needs_review ? 'نصف مظللة (تدقيق)' : 'نصف مظللة'
  if (q.bubble_state === 'multiple') return q.needs_review ? 'تظليل مزدوج (تدقيق)' : 'مزدوج (0)'
  if (q.needs_review) return 'تدقيق'
  if (q.is_correct === true) return 'صحيحة'
  if (q.bubble_state === 'empty') return 'لم يُجب'
  return 'خاطئة'
}

watch(activeTab, (tab) => ensureTabImage(tab))
watch(() => [props.modelValue, props.submissionId], ([open]) => { if (open) loadDetails(); else revokeAll() })
onBeforeUnmount(revokeAll)
</script>

<style scoped>
.inspector-root { display: flex; flex-direction: column; height: 100%; }
.meta-strip { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 14px; }
.meta-cell { display: flex; flex-direction: column; padding: 2px 8px; border-radius: 8px; background: rgba(var(--v-theme-on-surface), 0.03); }
.meta-status.is-warn { background: rgba(237, 108, 2, 0.12); color: #b45309; }
.meta-status.is-ok { background: rgba(46, 125, 50, 0.12); color: #166534; }
.meta-k { font-size: 11px; color: rgba(var(--v-theme-on-surface), 0.6); }
.stat-pill { display: flex; align-items: center; gap: 5px; font-size: 12px; font-weight: 600; }
.table-scroll { overflow-y: auto; max-height: 55vh; }
.sheet-stage { overflow: auto; background: #f8fafc; max-height: 55vh; padding: 10px; text-align: center; }
.sheet-photo { max-width: 100%; height: auto; display: block; margin: 0 auto; transition: transform 0.15s ease; }
.legend-bar { background: rgb(var(--v-theme-surface)); }
</style>
