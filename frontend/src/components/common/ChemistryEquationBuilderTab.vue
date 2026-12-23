<template>
  <div class="eq-builder">
    <!-- 1. Arrow & Conditions Bar -->
    <div class="d-flex align-center flex-wrap ga-3 mb-3 px-1">
      <span class="text-caption font-weight-bold text-medium-emphasis">سهم التفاعل:</span>
      <v-btn-toggle v-model="arrowType" mandatory density="compact" color="primary" variant="outlined" rounded="lg">
        <v-btn value="forward" size="small">→ أمامي</v-btn>
        <v-btn value="eq" size="small">⇄ اتزان</v-btn>
        <v-btn value="heat" size="small">Δ→ تسخين</v-btn>
        <v-btn value="custom" size="small">شروط مخصصة</v-btn>
      </v-btn-toggle>
      <template v-if="arrowType === 'custom'">
        <v-text-field v-model="condTop" density="compact" variant="outlined" hide-details label="فوق السهم (مثل: Ni)" style="max-width: 210px;" />
        <v-text-field v-model="condBottom" density="compact" variant="outlined" hide-details label="تحت السهم (اختياري)" style="max-width: 190px;" />
      </template>
    </div>

    <!-- 2. Two Columns: Reactants (LEFT) & Products (RIGHT) matching chemical equation direction -->
    <div class="sides-grid mb-3" dir="ltr">
      <div v-for="side in sides" :key="side.key" class="side-card rounded-xl border pa-3" dir="rtl">
        <div class="d-flex align-center justify-space-between mb-3">
          <span class="text-body-2 font-weight-bold">{{ side.title }}</span>
          <v-btn size="small" color="primary" variant="tonal" rounded="lg" prepend-icon="mdi-plus" @click="addTerm(side.key)">
            إضافة مادة
          </v-btn>
        </div>

        <div class="term-headers text-caption text-medium-emphasis mb-1" dir="ltr">
          <span>المعامل</span><span>الصيغة</span><span>الحالة</span><span>غاز/راسب</span><span></span><span></span>
        </div>

        <div
          v-for="(term, idx) in side.list"
          :key="`${side.key}-${idx}`"
          class="term-row mb-2"
          :class="{ 'is-drag-over': dragOver && dragOver.side === side.key && dragOver.idx === idx }"
          dir="ltr"
          draggable="true"
          @dragstart="onDragStart(side.key, idx)"
          @dragover.prevent="onDragOver(side.key, idx)"
          @drop.prevent="onDrop(side.key, idx)"
          @dragend="onDragEnd"
        >
          <div class="coeff-stepper">
            <button type="button" class="step-btn" title="إنقاص" @click="stepCoeff(term, -1)">−</button>
            <span class="step-val">{{ term.coeff }}</span>
            <button type="button" class="step-btn" title="زيادة" @click="stepCoeff(term, 1)">+</button>
          </div>
          <v-text-field v-model="term.formula" density="compact" variant="outlined" hide-details placeholder="H2O" class="formula-input" />
          <v-select v-model="term.state" :items="stateItems" item-title="title" item-value="value" density="compact" variant="outlined" hide-details class="state-select" />
          <v-btn-toggle v-model="term.mark" density="compact" color="primary" variant="outlined" rounded="lg" class="mark-toggle">
            <v-btn value="up" size="x-small" title="تصاعد غاز">↑</v-btn>
            <v-btn value="down" size="x-small" title="تكوّن راسب">↓</v-btn>
          </v-btn-toggle>
          <v-btn icon="mdi-delete-outline" size="small" variant="text" color="error" title="حذف المادة" @click="removeTerm(side.key, idx)" />
          <div class="drag-handle d-flex align-center justify-center" title="اسحب لإعادة الترتيب أو انقر لنقل لأعلى/أسفل" @click="cycleMove(side.key, idx)">
            <v-icon size="18" color="grey">mdi-drag-vertical</v-icon>
          </div>
        </div>

        <div class="mt-3 pt-2 border-t">
          <div class="text-caption text-medium-emphasis mb-2">إضافة سريعة:</div>
          <div class="d-flex align-center flex-wrap ga-2" dir="ltr">
            <button v-if="selectedElement" type="button" class="quick-chem-btn is-el" @click="appendQuick(side.key, selectedElement.symbol)">
              + {{ selectedElement.symbol }}
            </button>
            <button v-for="f in quickFormulas" :key="`${side.key}-${f}`" type="button" class="quick-chem-btn" @click="appendQuick(side.key, f)">
              {{ f }}
            </button>
          </div>
        </div>
      </div>
    </div>

    <!-- 3. Live Exam Preview (BELOW the Builder as requested) -->
    <div class="rounded-xl border pa-3 mb-2 bg-surface">
      <div class="d-flex align-center justify-space-between flex-wrap ga-2 mb-2">
        <span class="text-caption font-weight-bold text-primary d-flex align-center ga-1">
          <v-icon size="16" color="primary">mdi-eye-check-outline</v-icon>
          معاينة المعادلة كما تظهر في ورقة الامتحان
        </span>
        <div class="d-flex align-center ga-2 flex-wrap">
          <v-chip
            v-if="balance.ready"
            size="small"
            :color="balance.balanced ? 'success' : 'warning'"
            variant="tonal"
            label
            class="font-weight-regular"
          >
            {{ balance.summary }}
          </v-chip>
          <v-btn-toggle v-model="displayMode" mandatory density="compact" color="primary" variant="outlined" rounded="lg">
            <v-btn value="block" size="small">معادلة مستقلة</v-btn>
            <v-btn value="inline" size="small">ضمن السطر</v-btn>
          </v-btn-toggle>
        </div>
      </div>

      <div class="eq-preview-stage rounded-lg border pa-3 text-center" dir="ltr">
        <span v-if="!builtLatex" class="text-caption text-medium-emphasis">أضف المتفاعلات والنواتج بالأعلى لبناء المعادلة...</span>
        <div v-else v-html="$sanitizeHtml(renderedHtml)"></div>
      </div>

      <div v-if="balance.rows.length" class="d-flex align-center flex-wrap ga-2 mt-2">
        <v-chip
          v-for="row in balance.rows"
          :key="row.element"
          size="x-small"
          :color="row.ok ? 'success' : 'warning'"
          variant="tonal"
          label
          class="font-weight-regular"
        >
          {{ row.element }}: {{ row.left }} → {{ row.right }}
        </v-chip>
      </div>
    </div>

    <!-- 4. Non-Blocking Scientific Warnings -->
    <v-alert v-if="warnings.length" type="warning" variant="tonal" density="compact" rounded="lg" class="mb-2 text-caption">
      <div class="font-weight-bold mb-1">تنبيهات علمية (لا تمنع الإدراج إذا كنت تريد اختبار الطالب في اكتشاف الخطأ):</div>
      <ul class="ps-4 ma-0">
        <li v-for="(w, i) in warnings" :key="i">{{ w }}</li>
      </ul>
    </v-alert>

    <!-- 5. Deterministic Local Library Match Helper -->
    <v-alert v-if="matchedReaction" type="info" variant="tonal" density="compact" rounded="lg" class="mb-2 text-caption">
      <div class="d-flex align-center justify-space-between flex-wrap ga-2">
        <span>تفاعل مطابق في المكتبة المحلية: <strong>{{ matchedReaction.nameAr }}</strong></span>
        <v-btn size="x-small" color="primary" variant="flat" rounded="lg" @click="applyMatchedReaction">
          تعبئة النواتج والمعادلة الموزونة تلقائياً
        </v-btn>
      </div>
    </v-alert>

    <!-- 6. Footer Actions -->
    <div class="d-flex align-center justify-space-between flex-wrap ga-2 mt-3">
      <v-btn size="small" variant="text" color="secondary" prepend-icon="mdi-eraser" @click="resetBuilder">مسح المعادلة</v-btn>
      <custom-btn
        type="save"
        label="إدراج المعادلة في السؤال"
        icon="mdi-check-circle-outline"
        color="primary"
        variant="flat"
        :disabled="!builtLatex"
        :click="insertEquation"
      />
    </div>
  </div>
</template>

<script setup>
import { ref, computed } from 'vue'
import {
  checkReactionBalance,
  validateEquationWarnings,
  buildReactionCe,
  matchLocalReactionByReactants,
} from '@/utils/equationBalance'
import { LOCAL_REACTIONS } from '@/utils/chemistryReactionsData'
import { parseScientificMarkup } from '@/utils/scientificRenderer'

defineProps({ selectedElement: { type: Object, default: null } })
const emit = defineEmits(['insert-text'])

const reactants = ref([
  { coeff: 2, formula: 'H2', state: 'g', mark: '' },
  { coeff: 1, formula: 'O2', state: 'g', mark: '' },
])
const products = ref([{ coeff: 2, formula: 'H2O', state: 'l', mark: '' }])
const arrowType = ref('forward')
const condTop = ref('شرارة')
const condBottom = ref('')
const displayMode = ref('block')
const dragSource = ref(null)
const dragOver = ref(null)

const stateItems = [
  { title: '—', value: '' }, { title: '(s)', value: 's' },
  { title: '(l)', value: 'l' }, { title: '(g)', value: 'g' }, { title: '(aq)', value: 'aq' },
]
const quickFormulas = ['H2', 'O2', 'N2', 'Cl2', 'H2O', 'CO2', 'CH4', 'NH3', 'HCl', 'NaOH', 'NaCl', 'H2SO4', 'CaCO3', 'Fe', 'Mg']

const sides = computed(() => [
  { key: 'reactants', title: 'المتفاعلات (اليسار)', list: reactants.value },
  { key: 'products', title: 'النواتج (اليمين)', list: products.value },
])
const balance = computed(() => checkReactionBalance(reactants.value, products.value))
const warnings = computed(() => validateEquationWarnings(reactants.value, products.value))
const matchedReaction = computed(() => matchLocalReactionByReactants(reactants.value, LOCAL_REACTIONS))
const builtLatex = computed(() => buildReactionCe({
  reactants: reactants.value, products: products.value,
  arrowType: arrowType.value, condTop: condTop.value, condBottom: condBottom.value, displayMode: displayMode.value,
}))
const renderedHtml = computed(() => parseScientificMarkup(builtLatex.value))

const listOf = (k) => (k === 'reactants' ? reactants.value : products.value)
const stepCoeff = (term, delta) => { term.coeff = Math.max(1, Math.min(99, (Number(term.coeff) || 1) + delta)) }
const addTerm = (k) => listOf(k).push({ coeff: 1, formula: '', state: '', mark: '' })
const removeTerm = (k, idx) => listOf(k).splice(idx, 1)
function appendQuick(k, formula) {
  const arr = listOf(k)
  const empty = arr.find((t) => !t.formula.trim())
  if (empty) empty.formula = formula
  else arr.push({ coeff: 1, formula, state: '', mark: '' })
}
function parseCeSideToTerms(str) {
  return String(str || '').split('+').map((raw) => {
    let s = raw.trim()
    let mark = ''
    if (/\s*\^$/.test(s)) { mark = 'up'; s = s.replace(/\s*\^$/, '').trim() }
    else if (/\s*v$/.test(s)) { mark = 'down'; s = s.replace(/\s*v$/, '').trim() }
    const cm = s.match(/^(\d+)/)
    const coeff = cm ? Number(cm[1]) : 1
    if (cm) s = s.slice(cm[1].length).trim()
    const sm = s.match(/\((s|l|g|aq)\)$/i)
    const state = sm ? sm[1].toLowerCase() : ''
    if (sm) s = s.slice(0, -sm[0].length).trim()
    return { coeff, formula: s, state, mark }
  }).filter((t) => t.formula)
}
function applyMatchedReaction() {
  const r = matchedReaction.value
  if (!r) return
  const parts = String(r.ce || '').split(/->|<=>/)
  reactants.value = parseCeSideToTerms(parts[0])
  const rhsRaw = (parts[1] || '').replace(/^\[[^\]]*\](\[[^\]]*\])?\s*/, '')
  products.value = parseCeSideToTerms(rhsRaw)
  arrowType.value = String(r.ce).includes('<=>') ? 'eq' : String(r.ce).includes('\\Delta') ? 'heat' : 'forward'
}
function onDragStart(side, idx) { dragSource.value = { side, idx } }
function onDragOver(side, idx) { if (dragSource.value?.side === side) dragOver.value = { side, idx } }
function onDrop(side, targetIdx) {
  const src = dragSource.value
  if (!src || src.side !== side || src.idx === targetIdx) return
  const arr = listOf(side)
  const [item] = arr.splice(src.idx, 1)
  arr.splice(targetIdx, 0, item)
  dragSource.value = null; dragOver.value = null
}
function onDragEnd() { dragSource.value = null; dragOver.value = null }
function cycleMove(side, idx) {
  const arr = listOf(side)
  if (arr.length < 2) return
  const target = idx === 0 ? 1 : idx - 1
  const [item] = arr.splice(idx, 1)
  arr.splice(target, 0, item)
}
function resetBuilder() {
  reactants.value = [{ coeff: 1, formula: '', state: '', mark: '' }]
  products.value = [{ coeff: 1, formula: '', state: '', mark: '' }]
  condTop.value = ''; condBottom.value = ''
}
const insertEquation = () => { if (builtLatex.value) emit('insert-text', builtLatex.value) }
</script>

<style scoped>
.eq-preview-stage { min-height: 62px; font-size: 20px; background: rgb(var(--v-theme-surface)); color: rgb(var(--v-theme-on-surface)); }
.sides-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16px; }
@media (max-width: 900px) { .sides-grid { grid-template-columns: 1fr; } }
.side-card { background: rgb(var(--v-theme-surface)); }
.term-headers, .term-row { display: grid; grid-template-columns: 82px minmax(86px, 1fr) 72px 64px 32px 26px; gap: 6px; align-items: center; }
.term-headers { text-align: center; }
.term-row.is-drag-over { outline: 2px dashed rgb(var(--v-theme-primary)); border-radius: 8px; }
.drag-handle { cursor: grab; height: 34px; border-radius: 6px; }
.drag-handle:hover { background: rgba(var(--v-theme-on-surface), 0.08); }
.drag-handle:active { cursor: grabbing; }
.coeff-stepper { display: flex; align-items: center; justify-content: space-between; border: 1px solid rgba(var(--v-border-color), 0.28); border-radius: 8px; height: 40px; background: rgb(var(--v-theme-surface)); overflow: hidden; }
.step-btn { width: 24px; height: 100%; border: none; background: rgba(var(--v-theme-on-surface), 0.05); color: rgb(var(--v-theme-on-surface)); font-size: 16px !important; cursor: pointer; }
.step-btn:hover { background: rgba(var(--v-theme-primary), 0.14); color: rgb(var(--v-theme-primary)); }
.step-val { font-weight: 700; font-size: 13px !important; min-width: 24px; text-align: center; }
.formula-input :deep(input) { font-family: ui-monospace, monospace !important; text-align: center; direction: ltr; }
.state-select :deep(.v-field__input) { padding-inline: 6px; justify-content: center; }
.mark-toggle { height: 40px !important; }
.mark-toggle :deep(.v-btn) { min-width: 31px !important; padding: 0 !important; font-size: 14px !important; }
.quick-chem-btn { padding: 5px 10px; border: 1px solid rgba(var(--v-border-color), 0.25); border-radius: 8px; background: rgba(var(--v-theme-on-surface), 0.03); font-family: ui-monospace, monospace !important; font-size: 12px !important; cursor: pointer; color: rgb(var(--v-theme-on-surface)); transition: all 0.12s ease; }
.quick-chem-btn:hover { background: rgba(var(--v-theme-primary), 0.12); border-color: rgb(var(--v-theme-primary)); }
.quick-chem-btn.is-el { background: rgba(var(--v-theme-primary), 0.14); border-color: rgb(var(--v-theme-primary)); color: rgb(var(--v-theme-primary)); font-weight: 700; }
</style>
