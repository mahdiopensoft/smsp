<template>
  <custom-dialog
    :model-value="modelValue"
    :title="`فحص قرار الذكاء الاصطناعي — جلوس ${data?.seat_number || ''}`"
    width="94vw"
    height="90vh"
    @update:model-value="$emit('update:modelValue', $event)"
  >
    <div v-if="loading" class="pa-3">
      <v-skeleton-loader type="article, table-row@8" />
    </div>
    <v-alert v-else-if="!data" type="info" variant="tonal" density="compact">
      لا تتوفر بيانات لهذه الورقة.
    </v-alert>
    <div v-else class="ai-detail-shell">
      <!-- شريط المؤشرات العلوي المنظّم -->
      <div class="kpi-row mb-3">
        <div class="kpi-item">
          <div class="kpi-lbl">الدرجة النهائية</div>
          <div class="kpi-val text-primary font-mono">{{ data.total_score ?? '—' }} <span class="text-caption text-medium-emphasis">/ {{ stats.maxScore }}</span></div>
        </div>
        <div class="kpi-item">
          <div class="kpi-lbl">النسبة</div>
          <div class="kpi-val font-mono" :class="stats.pct >= 50 ? 'text-success' : 'text-error'">{{ stats.pct }}%</div>
        </div>
        <div class="kpi-item">
          <div class="kpi-lbl">صحيح</div>
          <div class="kpi-val font-mono text-success">{{ stats.correct }}</div>
        </div>
        <div class="kpi-item">
          <div class="kpi-lbl">خطأ</div>
          <div class="kpi-val font-mono text-error">{{ stats.wrong }}</div>
        </div>
        <div class="kpi-item">
          <div class="kpi-lbl">مزدوج</div>
          <div class="kpi-val font-mono text-warning">{{ stats.multiple }}</div>
        </div>
        <div class="kpi-item">
          <div class="kpi-lbl">فارغ</div>
          <div class="kpi-val font-mono text-secondary">{{ stats.empty }}</div>
        </div>
        <div class="kpi-item">
          <div class="kpi-lbl">متوسط الثقة</div>
          <div class="kpi-val font-mono text-info">{{ stats.avgConf }}%</div>
        </div>
        <div class="kpi-item">
          <div class="kpi-lbl">للمراجعة</div>
          <div class="kpi-val font-mono" :class="stats.review > 0 ? 'text-warning' : 'text-success'">{{ stats.review }}</div>
        </div>
      </div>

      <v-row dense class="ai-panes">
        <!-- الجانب الأيمن: ورقة الطالب الحقيقية المؤرشفة مع أدوات التكبير -->
        <v-col cols="12" lg="5" class="d-flex flex-column">
          <div class="rounded-xl border bg-surface pa-3 d-flex flex-column h-100">
            <div class="d-flex align-center justify-space-between flex-wrap gap-2 mb-2">
              <div class="text-caption">
                <strong>{{ data.student_name || '—' }}</strong>
                <span class="mx-1 text-disabled">•</span>
                نموذج <strong class="font-mono text-primary">{{ data.model_code || '—' }}</strong>
              </div>
              <div class="d-flex align-center gap-1">
                <v-btn icon size="x-small" variant="tonal" title="تصغير" @click="zoom = Math.max(0.75, +(zoom - 0.25).toFixed(2))"><v-icon size="16">mdi-minus</v-icon></v-btn>
                <v-chip size="x-small" label class="font-mono">{{ Math.round(zoom * 100) }}%</v-chip>
                <v-btn icon size="x-small" variant="tonal" title="تكبير" @click="zoom = Math.min(2.5, +(zoom + 0.25).toFixed(2))"><v-icon size="16">mdi-plus</v-icon></v-btn>
                <v-btn icon size="x-small" variant="tonal" title="ملاءمة" @click="zoom = 1"><v-icon size="16">mdi-fit-to-screen-outline</v-icon></v-btn>
              </div>
            </div>
            <div class="sheet-viewport rounded-lg border flex-grow-1">
              <div v-if="imgLoading" class="d-flex align-center justify-center h-100">
                <v-progress-circular indeterminate color="primary" size="28" />
              </div>
              <img
                v-else-if="sheetBlobUrl"
                :src="sheetBlobUrl"
                :alt="`sheet-${data.seat_number}`"
                class="sheet-img"
                :style="{ transform: `scale(${zoom})`, transformOrigin: 'top center' }"
              />
              <div v-else class="d-flex align-center justify-center h-100 text-caption text-medium-emphasis">
                تعذر تحميل صورة الورقة المؤرشفة.
              </div>
            </div>
            <div class="text-caption text-medium-emphasis mt-2 d-flex justify-space-between flex-wrap gap-2">
              <span>الملف: <strong class="font-mono">{{ data.source_filename || '—' }}</strong></span>
              <span v-if="data.envelope_code">المظروف: <strong class="font-mono">{{ data.envelope_code }}</strong></span>
            </div>
          </div>
        </v-col>

        <!-- الجانب الأيسر: جدول قرارات الذكاء الاصطناعي سؤالاً بسؤال -->
        <v-col cols="12" lg="7" class="d-flex flex-column">
          <div class="rounded-xl border bg-surface pa-3 d-flex flex-column h-100">
            <div class="d-flex align-center justify-space-between flex-wrap gap-2 mb-2">
              <div class="d-flex align-center gap-1 flex-wrap">
                <v-chip
                  v-for="f in filterTabs"
                  :key="f.key"
                  size="small"
                  :color="qFilter === f.key ? f.color : 'default'"
                  :variant="qFilter === f.key ? 'flat' : 'tonal'"
                  label
                  class="cursor-pointer font-weight-medium"
                  @click="qFilter = f.key"
                >
                  {{ f.label }} ({{ f.count }})
                </v-chip>
              </div>
            </div>
            <div class="questions-scroll flex-grow-1 border rounded-lg">
              <v-table density="compact" hover fixed-header>
                <thead>
                  <tr class="bg-grey-lighten-4">
                    <th class="text-center">السؤال</th>
                    <th class="text-center">النوع</th>
                    <th class="text-center">حالة التظليل</th>
                    <th class="text-center">المكتشف</th>
                    <th class="text-center">الصحيح</th>
                    <th class="text-center">الدرجة</th>
                    <th class="text-center">الثقة</th>
                    <th class="text-center">القرار</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="q in filteredQuestions" :key="q.question_number" :class="rowHighlight(q)">
                    <td class="text-center font-mono font-weight-bold">س{{ q.question_number }}</td>
                    <td class="text-center">
                      <v-chip size="x-small" :color="q.is_true_false ? 'teal' : 'indigo'" variant="tonal" label>
                        {{ q.is_true_false ? 'صح/خطأ' : 'اختيار' }}
                      </v-chip>
                    </td>
                    <td class="text-center text-caption">{{ stateLabel(q.bubble_state) }}</td>
                    <td class="text-center font-mono font-weight-medium">{{ q.marked_choice || (q.bubble_state === 'multiple' ? 'مزدوج' : '—') }}</td>
                    <td class="text-center font-mono text-success font-weight-medium">{{ q.correct_choice || '—' }}</td>
                    <td class="text-center font-mono font-weight-bold">{{ q.marks_awarded }} / {{ q.assigned_weight }}</td>
                    <td class="text-center font-mono text-caption">{{ q.confidence !== null ? `${q.confidence}%` : '—' }}</td>
                    <td class="text-center">
                      <v-chip size="x-small" :color="decisionColor(q)" variant="tonal" label class="font-weight-medium">
                        {{ decisionLabel(q) }}
                      </v-chip>
                    </td>
                  </tr>
                </tbody>
              </v-table>
            </div>
          </div>
        </v-col>
      </v-row>
    </div>

    <template #actions>
      <div class="d-flex justify-end w-100">
        <custom-btn type="cancel" variant="outlined" label="إغلاق" :click="() => $emit('update:modelValue', false)" />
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
const qFilter = ref('all')
const zoom = ref(1)
const sheetBlobUrl = ref('')
const imgLoading = ref(false)

const revokeImg = () => {
  if (sheetBlobUrl.value) {
    window.URL.revokeObjectURL(sheetBlobUrl.value)
    sheetBlobUrl.value = ''
  }
}

const loadAll = async () => {
  if (!props.submissionId) return
  loading.value = true; imgLoading.value = true; data.value = null; revokeImg(); zoom.value = 1
  qFilter.value = props.initialFilter || 'all'
  try {
    const resp = await api.get('/api/omr/archive-grading/submission-details/', { params: { submission_id: props.submissionId } })
    data.value = resp.data
  } catch (err) {
    console.warn('Failed to load AI submission details:', err)
  } finally {
    loading.value = false
  }
  try {
    const imgResp = await api.get('/api/omr/scan-archive/file-preview/', { params: { kind: 'archived', id: props.submissionId }, responseType: 'blob' })
    sheetBlobUrl.value = window.URL.createObjectURL(new Blob([imgResp.data]))
  } catch (err) {
    console.warn('Failed to load archived sheet image:', err)
  } finally {
    imgLoading.value = false
  }
}

const questions = computed(() => data.value?.questions || [])
const stats = computed(() => {
  const qs = questions.value
  const maxScore = qs.reduce((s, q) => s + Number(q.assigned_weight || 0), 0)
  const score = Number(data.value?.total_score || 0)
  const correct = qs.filter((q) => q.is_correct === true && q.bubble_state !== 'multiple').length
  const wrong = qs.filter((q) => q.is_correct === false && q.bubble_state !== 'empty' && q.bubble_state !== 'multiple').length
  const multiple = qs.filter((q) => q.bubble_state === 'multiple').length
  const empty = qs.filter((q) => q.bubble_state === 'empty').length
  const review = qs.filter((q) => q.needs_review).length
  const confs = qs.map((q) => q.confidence).filter((c) => c !== null && c !== undefined)
  const avgConf = confs.length ? (confs.reduce((a, b) => a + Number(b), 0) / confs.length).toFixed(1) : '—'
  return { maxScore: maxScore.toFixed(0), pct: maxScore > 0 ? Math.round((score / maxScore) * 100) : 0, correct, wrong, multiple, empty, review, avgConf }
})
const filterTabs = computed(() => [
  { key: 'all', label: 'الكل', color: 'primary', count: questions.value.length },
  { key: 'review', label: 'مراجعة', color: 'warning', count: stats.value.review },
  { key: 'multiple', label: 'مزدوج', color: 'orange', count: stats.value.multiple },
  { key: 'wrong', label: 'خطأ', color: 'error', count: stats.value.wrong },
  { key: 'empty', label: 'فارغ', color: 'secondary', count: stats.value.empty },
  { key: 'correct', label: 'صحيح', color: 'success', count: stats.value.correct },
])
const filteredQuestions = computed(() => {
  const qs = questions.value
  if (qFilter.value === 'review') return qs.filter((q) => q.needs_review)
  if (qFilter.value === 'multiple') return qs.filter((q) => q.bubble_state === 'multiple')
  if (qFilter.value === 'wrong') return qs.filter((q) => q.is_correct === false && q.bubble_state !== 'empty' && q.bubble_state !== 'multiple')
  if (qFilter.value === 'empty') return qs.filter((q) => q.bubble_state === 'empty')
  if (qFilter.value === 'correct') return qs.filter((q) => q.is_correct === true && q.bubble_state !== 'multiple')
  return qs
})
const stateLabel = (st) => ({ single: 'مفرد', filled: 'مظلّل', multiple: 'مزدوج', empty: 'فارغ', half_filled: 'باهت', crossed: 'مشطوب' }[st] || st || '—')
const rowHighlight = (q) => (q.needs_review ? 'bg-amber-lighten-5' : q.bubble_state === 'multiple' ? 'bg-orange-lighten-5' : '')
const decisionColor = (q) => (q.needs_review ? 'warning' : q.is_correct ? 'success' : q.bubble_state === 'empty' ? 'secondary' : 'error')
const decisionLabel = (q) => (q.needs_review ? 'مراجعة' : q.is_correct ? 'صحيح' : q.bubble_state === 'empty' ? 'فارغ' : 'خطأ')

watch(() => [props.modelValue, props.submissionId], ([open]) => {
  if (open) loadAll()
  else revokeImg()
})
onBeforeUnmount(revokeImg)
</script>

<style scoped>
.ai-detail-shell { display: flex; flex-direction: column; height: 100%; }
.kpi-row { display: grid; grid-template-columns: repeat(8, minmax(0, 1fr)); gap: 8px; }
.kpi-item { border: 1px solid rgba(var(--v-border-color), 0.14); border-radius: 10px; padding: 8px 10px; text-align: center; background: rgb(var(--v-theme-surface)); }
.kpi-lbl { font-size: 11px; color: rgba(var(--v-theme-on-surface), 0.65); }
.kpi-val { font-size: 17px; font-weight: 700; line-height: 1.3; }
.ai-panes { flex: 1; min-height: 0; }
.sheet-viewport { overflow: auto; background: #f8fafc; min-height: 360px; max-height: 56vh; padding: 8px; }
.sheet-img { width: 100%; height: auto; display: block; transition: transform 0.15s ease; }
.questions-scroll { overflow-y: auto; max-height: 58vh; }
@media (max-width: 960px) { .kpi-row { grid-template-columns: repeat(4, minmax(0, 1fr)); } }
</style>
