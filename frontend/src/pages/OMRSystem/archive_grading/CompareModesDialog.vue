<template>
  <custom-dialog
    :model-value="modelValue"
    title="مختبر مقارنة أوضاع التحليل (تجريبي — لا يحفظ في قاعدة البيانات)"
    width="97vw"
    height="94vh"
    @update:model-value="$emit('update:modelValue', $event)"
  >
    <div class="compare-root" dir="rtl">
      <!-- شريط رفع الورقة والإعدادات -->
      <div class="rounded-xl border bg-surface pa-3 mb-3">
        <v-row dense class="align-center">
          <v-col cols="12" md="4">
            <v-file-input
              v-model="selectedFile"
              accept="image/*,.pdf"
              label="ارفع أي ورقة إجابة (صورة أو PDF) *"
              prepend-icon=""
              prepend-inner-icon="mdi-file-upload-outline"
              variant="outlined"
              density="compact"
              hide-details
              clearable
            />
          </v-col>
          <v-col cols="12" sm="6" md="3">
            <v-select
              v-model="templateId"
              :items="templateOptions"
              item-title="title"
              item-value="value"
              label="القالب"
              variant="outlined"
              density="compact"
              hide-details
              :loading="loadingTemplates"
            />
          </v-col>
          <v-col cols="6" sm="3" md="1">
            <v-select v-model="dpi" :items="[150, 200, 220, 300]" label="DPI" variant="outlined" density="compact" hide-details />
          </v-col>
          <v-col cols="6" sm="3" md="2" class="d-flex justify-center">
            <v-chip v-if="result?.device_used" size="small" :color="isGpu(result.device_used) ? 'success' : 'warning'" variant="tonal" class="font-mono font-weight-medium">
              <v-icon start size="15">{{ isGpu(result.device_used) ? 'mdi-gpu' : 'mdi-cpu-64-bit' }}</v-icon>
              {{ isGpu(result.device_used) ? 'GPU نشط' : 'CPU فقط' }}
            </v-chip>
            <v-chip v-else size="small" color="secondary" variant="tonal">بلا حفظ بالقاعدة</v-chip>
          </v-col>
          <v-col cols="12" md="2" class="d-flex justify-end">
            <v-btn color="primary" variant="flat" prepend-icon="mdi-compare-horizontal" block :loading="running" :disabled="!fileObj" @click="runCompare">
              تشغيل المقارنة
            </v-btn>
          </v-col>
        </v-row>
      </div>

      <!-- ملخص الورقة والفروقات -->
      <v-alert v-if="errorMsg" type="error" variant="tonal" density="compact" class="mb-3">{{ errorMsg }}</v-alert>

      <div v-if="result" class="d-flex flex-wrap align-center justify-space-between gap-2 rounded-xl border px-3 py-2 mb-3" :class="result.diff_count > 0 ? 'bg-amber-lighten-5 border-warning' : 'bg-green-lighten-5 border-success'">
        <div class="d-flex align-center flex-wrap gap-3 text-caption">
          <strong :class="result.diff_count > 0 ? 'text-warning-darken-3' : 'text-success-darken-2'" class="text-body-2">
            <v-icon start size="18">{{ result.diff_count > 0 ? 'mdi-alert-outline' : 'mdi-check-decagram-outline' }}</v-icon>
            {{ result.diff_count > 0 ? `اختلاف في ${result.diff_count} من أصل ${result.total_questions} سؤال` : `تطابق كامل في جميع الأسئلة (${result.total_questions}/${result.total_questions})` }}
          </strong>
          <span v-if="result.diff_count > 0" class="font-mono text-amber-darken-4">
            الأسئلة المختلفة: {{ result.diffs.map((d) => `س${d.question_number}`).join('، ') }}
          </span>
          <span class="text-medium-emphasis">• أقصى فرق ثقة: <strong class="font-mono">{{ result.max_confidence_delta }}%</strong></span>
        </div>
        <div class="d-flex align-center flex-wrap gap-2 text-caption">
          <v-chip size="x-small" color="info" variant="tonal" label>القالب: {{ result.template_name }} ({{ result.detected_dpi }} DPI)</v-chip>
          <v-chip v-if="result.sheet_meta?.seat_number" size="x-small" color="primary" variant="tonal" label class="font-mono">
            جلوس: {{ result.sheet_meta.seat_number }}
          </v-chip>
          <v-chip v-if="result.sheet_meta?.has_answer_key" size="x-small" color="success" variant="tonal" label>
            مفتاح إجابة مرتبط ({{ result.sheet_meta.model_code || '—' }})
          </v-chip>
          <v-chip v-else size="x-small" color="secondary" variant="tonal" label>بدون مفتاح إجابة (فحص الدوائر فقط)</v-chip>
        </div>
      </div>

      <!-- تقسيم الشاشة نصفين (الجانب الأيمن / الجانب الأيسر) -->
      <v-row dense class="flex-grow-1">
        <v-col v-for="pane in panes" :key="pane.key" cols="12" lg="6">
          <div class="pane-card rounded-xl border bg-surface pa-3 h-100 d-flex flex-column">
            <div class="d-flex align-center justify-space-between gap-2 mb-2 flex-wrap">
              <div class="d-flex align-center gap-2">
                <v-chip size="x-small" :color="pane.color" variant="flat" label class="font-weight-medium">{{ pane.title }}</v-chip>
                <v-select
                  v-model="pane.mode.value"
                  :items="modeOptions"
                  item-title="title"
                  item-value="value"
                  variant="outlined"
                  density="compact"
                  hide-details
                  style="width: 235px;"
                />
              </div>
              <div class="d-flex align-center gap-1">
                <v-btn-toggle v-model="pane.view.value" density="compact" mandatory color="primary" variant="outlined">
                  <v-btn value="image" size="x-small" prepend-icon="mdi-image-outline">الورقة</v-btn>
                  <v-btn value="table" size="x-small" prepend-icon="mdi-table">الأسئلة</v-btn>
                </v-btn-toggle>
              </div>
            </div>

            <template v-if="pane.data">
              <!-- مؤشرات الأداء والدقة -->
              <div class="kpi-strip rounded-lg border px-2 py-1 mb-2">
                <div class="kpi-item">
                  <span class="kpi-k">زمن التحليل</span>
                  <strong class="font-mono text-primary">{{ pane.data.ai_ms }} ms</strong>
                </div>
                <div class="kpi-item">
                  <span class="kpi-k">المصعّدة</span>
                  <strong class="font-mono">{{ pane.data.escalated_crops }} / {{ pane.data.total_crops }}</strong>
                </div>
                <div v-if="pane.data.score !== null" class="kpi-item">
                  <span class="kpi-k">الدرجة</span>
                  <strong class="font-mono text-success">{{ pane.data.score }} / {{ pane.data.max_score }}</strong>
                </div>
                <div class="kpi-item text-success"><span class="kpi-k">صحيح</span><strong class="font-mono">{{ pane.data.counts.correct }}</strong></div>
                <div class="kpi-item text-error"><span class="kpi-k">خطأ</span><strong class="font-mono">{{ pane.data.counts.wrong }}</strong></div>
                <div class="kpi-item text-purple"><span class="kpi-k">مزدوج</span><strong class="font-mono">{{ pane.data.counts.multiple }}</strong></div>
                <div class="kpi-item text-pink-darken-1"><span class="kpi-k">مشطوب</span><strong class="font-mono">{{ pane.data.counts.crossed }}</strong></div>
                <div class="kpi-item text-deep-orange"><span class="kpi-k">نصف</span><strong class="font-mono">{{ pane.data.counts.half_filled }}</strong></div>
                <div class="kpi-item text-medium-emphasis"><span class="kpi-k">فارغ</span><strong class="font-mono">{{ pane.data.counts.empty }}</strong></div>
              </div>

              <!-- عرض الورقة المؤشرة -->
              <div v-if="pane.view.value === 'image'" class="sheet-box border rounded-lg">
                <img
                  v-if="pane.data.annotated_image_data_url"
                  :src="pane.data.annotated_image_data_url"
                  class="sheet-img"
                  :style="{ transform: `scale(${zoom})`, transformOrigin: 'top center' }"
                />
                <div v-else class="text-caption text-medium-emphasis py-10 text-center">تعذر رسم العلامات على الورقة.</div>
              </div>

              <!-- جدول الأسئلة مع تمييز الاختلافات -->
              <div v-else class="table-box border rounded-lg">
                <v-table density="compact" hover fixed-header>
                  <thead>
                    <tr class="bg-grey-lighten-4">
                      <th class="text-center">س</th>
                      <th class="text-center">المتوقعة</th>
                      <th class="text-center">المكتشفة</th>
                      <th class="text-center">الحالة</th>
                      <th class="text-center">الدرجة</th>
                      <th class="text-center">الثقة</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr
                      v-for="q in filterPaneQuestions(pane.data.questions)"
                      :key="q.question_number"
                      :class="diffSet.has(q.question_number) ? 'bg-amber-lighten-4 font-weight-bold' : q.needs_review ? 'bg-amber-lighten-5' : ''"
                    >
                      <td class="text-center font-mono">
                        {{ q.question_number }}
                        <v-icon v-if="diffSet.has(q.question_number)" size="13" color="warning">mdi-swap-horizontal</v-icon>
                      </td>
                      <td class="text-center font-mono text-success">{{ q.correct_choice || '—' }}</td>
                      <td class="text-center font-mono">{{ q.marked_choice || '—' }}</td>
                      <td class="text-center text-caption">
                        <div>{{ stateLabel(q.bubble_state) }}</div>
                        <div v-if="aiTags(q.ai_results)" class="text-medium-emphasis" style="font-size: 10px;">{{ aiTags(q.ai_results) }}</div>
                      </td>
                      <td class="text-center font-mono">{{ q.marks_awarded !== null ? q.marks_awarded : '—' }}</td>
                      <td class="text-center font-mono text-caption">{{ q.confidence }}%</td>
                    </tr>
                  </tbody>
                </v-table>
              </div>
            </template>

            <div v-else class="empty-pane border rounded-lg d-flex flex-column align-center justify-center text-medium-emphasis">
              <v-progress-circular v-if="running" indeterminate color="primary" size="34" class="mb-2" />
              <v-icon v-else size="40" color="grey-lighten-1" class="mb-2">mdi-file-compare</v-icon>
              <span class="text-caption">{{ running ? 'جاري تحليل الورقة ورسم العلامات...' : 'ارفع ورقة واضغط «تشغيل المقارنة» لعرض النتيجة والعلامات' }}</span>
            </div>
          </div>
        </v-col>
      </v-row>

      <!-- شريط التكبير والدليل اللوني الموحد -->
      <div v-if="result" class="d-flex align-center justify-space-between flex-wrap gap-2 mt-2 px-1 text-caption">
        <div class="d-flex flex-wrap gap-3">
          <span class="text-success font-weight-medium">○ إجابة صحيحة</span>
          <span class="text-error font-weight-medium">✖ إجابة خاطئة</span>
          <span class="text-purple font-weight-medium">◎ تظليل مزدوج / تعارض (تدقيق)</span>
          <span class="text-deep-orange font-weight-medium">◎ نصف مظللة / جزئي</span>
          <span class="text-pink-darken-2 font-weight-medium">☒ مشطوب / علامة غير معتمدة (✗ / ✓ / —)</span>
          <span class="text-cyan-darken-2 font-weight-medium">○ أثر مسح بالممحاة</span>
          <span class="text-medium-emphasis">• دائرة فارغة</span>
        </div>
        <div class="d-flex align-center gap-2">
          <v-checkbox v-if="result.diff_count > 0" v-model="diffsOnly" density="compact" hide-details label="الاختلافات فقط" />
          <v-btn icon size="x-small" variant="tonal" @click="zoom = Math.max(0.75, +(zoom - 0.25).toFixed(2))"><v-icon size="15">mdi-minus</v-icon></v-btn>
          <span class="font-mono">{{ Math.round(zoom * 100) }}%</span>
          <v-btn icon size="x-small" variant="tonal" @click="zoom = Math.min(2.5, +(zoom + 0.25).toFixed(2))"><v-icon size="15">mdi-plus</v-icon></v-btn>
          <v-btn icon size="x-small" variant="tonal" @click="zoom = 1"><v-icon size="15">mdi-fit-to-screen-outline</v-icon></v-btn>
        </div>
      </div>
    </div>

    <template #actions>
      <div class="d-flex justify-space-between align-center w-100 flex-wrap gap-2">
        <span class="text-caption text-medium-emphasis">تشغيل تجريبي معزول عبر محرك الذكاء الاصطناعي — لا يُعدّل الأرشيف أو الدرجات.</span>
        <custom-btn type="cancel" variant="outlined" label="إغلاق" :click="() => $emit('update:modelValue', false)" />
      </div>
    </template>
  </custom-dialog>
</template>

<script setup>
import { ref, computed, watch } from 'vue'
import api from '@/services/omr/client.js'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  examId: { type: [Number, String], default: null },
})
defineEmits(['update:modelValue'])

const modeOptions = [
  { value: 'dual', title: 'مزدوج كامل (أعلى تحقّق)' },
  { value: 'cascade', title: 'تحليل هرمي ذكي (سريع)' },
  { value: 'cnn_only', title: 'النموذج الأول فقط (5 أصناف)' },
  { value: 'yolo_only', title: 'النموذج الثاني فقط (3 أصناف)' },
]

const selectedFile = ref(null)
const templateId = ref('AUTO')
const templates = ref([])
const loadingTemplates = ref(false)
const dpi = ref(220)
const running = ref(false)
const errorMsg = ref('')
const result = ref(null)
const zoom = ref(1)
const diffsOnly = ref(false)

const leftMode = ref('cascade')
const rightMode = ref('dual')
const leftView = ref('image')
const rightView = ref('image')

const fileObj = computed(() => (Array.isArray(selectedFile.value) ? selectedFile.value[0] : selectedFile.value) || null)
const templateOptions = computed(() => [
  { value: 'AUTO', title: 'تلقائي (قراءة من الورقة)' },
  ...templates.value.map((t) => ({ value: String(t.id), title: `${t.name} (${t.total_questions} سؤال)` })),
])
const diffSet = computed(() => new Set((result.value?.diffs || []).map((d) => d.question_number)))

const panes = computed(() => [
  { key: 'left', title: 'الوضع (أ)', color: 'primary', mode: leftMode, view: leftView, data: result.value?.left || null },
  { key: 'right', title: 'الوضع (ب)', color: 'teal-darken-1', mode: rightMode, view: rightView, data: result.value?.right || null },
])

const isGpu = (dev) => String(dev || '').toLowerCase().startsWith('cuda')
const stateLabel = (st) => ({ single: 'مظلّلة', filled: 'مظلّلة', multiple: 'مزدوج', ambiguous: 'متعارض', empty: 'فارغة', half_filled: 'نصف مظلّلة', crossed: 'مشطوبة', erased: 'مسح بالممحاة' }[st] || st || '—')
const aiTags = (ar) => {
  if (!ar || typeof ar !== 'object') return ''
  const map = { crossed: 'مشطوب', half_filled: 'نصف', erased: 'مسح' }
  return Object.entries(ar).filter(([, v]) => map[v]).map(([k, v]) => `${map[v]}:${k}`).join(' · ')
}
const filterPaneQuestions = (qs) => (diffsOnly.value && diffSet.value.size > 0 ? (qs || []).filter((q) => diffSet.value.has(q.question_number)) : (qs || []))

const loadTemplates = async () => {
  if (templates.value.length) return
  loadingTemplates.value = true
  try {
    const resp = await api.get('/api/omr/archive-grading/templates/')
    templates.value = resp.data?.results || []
  } catch (err) {
    console.warn('Templates load failed:', err)
  } finally {
    loadingTemplates.value = false
  }
}

const runCompare = async () => {
  if (!fileObj.value) return
  running.value = true; errorMsg.value = ''; diffsOnly.value = false
  try {
    const fd = new FormData()
    fd.append('file', fileObj.value)
    fd.append('mode_left', leftMode.value)
    fd.append('mode_right', rightMode.value)
    fd.append('template_id', templateId.value || 'AUTO')
    fd.append('dpi', String(dpi.value))
    if (props.examId) fd.append('exam_id', String(props.examId))
    const resp = await api.post('/api/omr/archive-grading/compare-sheet/', fd, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
    result.value = resp.data
  } catch (err) {
    errorMsg.value = err?.response?.data?.message || 'تعذر تشغيل المقارنة على هذه الورقة.'
    result.value = null
  } finally {
    running.value = false
  }
}

watch(() => props.modelValue, (open) => { if (open) loadTemplates() })
</script>

<style scoped>
.compare-root { display: flex; flex-direction: column; min-height: 70vh; }
.pane-card { min-height: 460px; }
.kpi-strip { display: flex; flex-wrap: wrap; align-items: center; gap: 6px 12px; background: rgba(var(--v-theme-on-surface), 0.025); font-size: 11.5px; }
.kpi-item { display: flex; align-items: center; gap: 4px; }
.kpi-k { color: rgba(var(--v-theme-on-surface), 0.62); }
.sheet-box { overflow: auto; background: #f8fafc; max-height: 62vh; padding: 6px; text-align: center; flex: 1; }
.sheet-img { max-width: 100%; height: auto; display: block; margin: 0 auto; transition: transform 0.15s ease; }
.table-box { overflow-y: auto; max-height: 62vh; flex: 1; }
.empty-pane { flex: 1; min-height: 360px; background: rgba(var(--v-theme-on-surface), 0.015); }
</style>
