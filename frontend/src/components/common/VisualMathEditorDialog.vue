<template>
  <custom-dialog
    :model-value="modelValue"
    @update:model-value="onDialogToggle"
    :title="`${editMode ? 'تعديل المعادلة بصرياً (WYSIWYG)' : 'محرر المعادلات العلمية والرياضية البصري (WYSIWYG)'} • ${targetLabel || 'نص السؤال'}`"
    width="980"
    height="90vh"
    :retain-focus="false"
  >
    <div>
      <!-- Top Controls: Arabic/Latin Mode & Inline/Block Display -->
      <div class="d-flex align-center justify-space-between flex-wrap gap-2 mb-3">
        <div class="d-flex align-center gap-2 flex-wrap">
          <span class="text-caption font-weight-bold text-medium-emphasis">نظام الرموز:</span>
          <v-btn-toggle
            v-model="notationLocale"
            mandatory
            density="compact"
            color="primary"
            variant="outlined"
            rounded="lg"
          >
            <v-btn value="arabic" size="small" class="font-weight-bold">
              عربي وزاري (س، ص، جا، جتا، نها، لو، ق، ل)
            </v-btn>
            <v-btn value="latin" size="small" class="font-weight-bold">
              لاتيني / دولي (x, y, sin, cos, lim, log)
            </v-btn>
          </v-btn-toggle>
        </div>

        <v-btn-toggle
          v-model="displayMode"
          mandatory
          density="compact"
          color="secondary"
          variant="outlined"
          rounded="lg"
        >
          <v-btn value="inline" size="small" class="font-weight-bold">مضمنة بالسطر</v-btn>
          <v-btn value="block" size="small" class="font-weight-bold">معادلة مستقلة بالمنتصف</v-btn>
        </v-btn-toggle>
      </div>

      <!-- Clear Single-View Category Navigation Bar (all 8 categories visible at once, zero hidden arrows) -->
      <nav
        class="math-category-nav pa-1 mb-2 border d-flex align-center flex-wrap ga-1"
        role="tablist"
        aria-label="أقسام المعادلات والرموز العلمية"
      >
        <button
          v-for="cat in mathCategories"
          :key="cat.value"
          type="button"
          role="tab"
          :aria-selected="activeTab === cat.value"
          :title="cat.title"
          class="math-nav-btn"
          :class="{ 'is-active': activeTab === cat.value }"
          @mousedown.prevent
          @click="activeTab = cat.value"
        >
          <v-icon :icon="cat.icon" size="16" />
          <span>{{ cat.label }}</span>
        </button>
      </nav>

      <!-- Visual Palette Buttons (Strict dir="ltr" on KaTeX preview so ZERO symbols ever reverse!) -->
      <div class="visual-palette rounded-xl pa-2 mb-3 border d-flex flex-wrap gap-2">
        <button
          v-for="(tpl, idx) in activeTemplates"
          :key="`${activeTab}-${notationLocale}-${idx}`"
          type="button"
          class="math-tpl-btn rounded-lg"
          :title="tpl.title"
          @mousedown.prevent
          @click="insertTemplate(tpl.latex)"
        >
          <span class="tpl-preview" dir="ltr" v-html="renderButtonPreview(tpl.previewLatex || tpl.latex)"></span>
          <span v-if="tpl.caption" class="tpl-caption">{{ tpl.caption }}</span>
        </button>
      </div>

      <!-- Instant Arabic Math Quick-Key Strip (Only in Arabic mode for effortless typing without switching keyboards) -->
      <div v-if="notationLocale === 'arabic'" class="arabic-keys-strip rounded-lg px-2 py-1 mb-3 border d-flex align-center flex-wrap gap-1">
        <span class="text-caption font-weight-bold text-primary me-1">مفاتيح سريعة (عربي):</span>
        <button v-for="ak in arabicQuickKeys" :key="ak.label" type="button" class="ar-key-btn rounded" :title="ak.title" @mousedown.prevent @click="insertTemplate(ak.latex)">{{ ak.label }}</button>
        <button type="button" class="ar-key-btn rounded" title="تحويل كل الأرقام داخل المعادلة إلى ٠–٩" @mousedown.prevent @click="convertAllDigits(true)">٠-٩ ⇄</button>
        <button type="button" class="ar-key-btn rounded" title="تحويل كل الأرقام داخل المعادلة إلى 0–9" @mousedown.prevent @click="convertAllDigits(false)">0-9 ⇄</button>
        <button v-for="d in '٠١٢٣٤٥٦٧٨٩'" :key="d" type="button" class="ar-key-btn rounded" :title="`إدراج الرقم ${d}`" @mousedown.prevent @click="insertTemplate(d)">{{ d }}</button>
      </div>

      <!-- Live Interactive MathLive WYSIWYG Field -->
      <div class="mathlive-stage rounded-xl pa-3 mb-3">
        <div class="d-flex align-center justify-space-between mb-2 flex-wrap gap-2">
          <span class="text-caption font-weight-bold text-primary d-flex align-center gap-1">
            <v-icon size="16" color="primary">mdi-cursor-text</v-icon>
            منطقة التحرير البصري المباشر (اضغط داخل أي خانة واكتب مباشرة أو انتقل بـ Tab والأسهم):
          </span>
          <div class="d-flex align-center gap-1">
            <v-btn
              size="x-small"
              variant="tonal"
              :color="isKeyboardVisible ? 'error' : 'secondary'"
              :prepend-icon="isKeyboardVisible ? 'mdi-keyboard-close' : 'mdi-keyboard'"
              @mousedown.prevent
              @click="toggleVirtualKeyboard"
            >
              {{ isKeyboardVisible ? 'إخفاء لوحة المفاتيح' : 'لوحة المفاتيح' }}
            </v-btn>
            <v-btn
              size="x-small"
              variant="text"
              color="error"
              prepend-icon="mdi-eraser"
              @click="clearField"
            >
              مسح
            </v-btn>
          </div>
        </div>

        <div
          class="math-field-shell"
          dir="ltr"
          @mousedown.stop
          @pointerdown.stop
          @keydown.stop
          @click="focusMathField"
        >
          <math-field
            ref="mathFieldRef"
            class="official-math-field"
            math-virtual-keyboard-policy="manual"
            smart-fence="true"
            smart-superscript="true"
            @input="onMathFieldInput"
            @keydown="onMathFieldKeydown"
          ></math-field>
        </div>

        <!-- Optional Raw LaTeX Inspector -->
        <div class="d-flex align-center justify-space-between mt-2 flex-wrap gap-2">
          <div class="text-caption text-medium-emphasis">
            استخدم <code>Tab</code> أو الأسهم <code>← → ↑ ↓</code> للتنقل بين البسط والمقام والأسس وحدود التكامل.
          </div>
          <v-btn
            size="x-small"
            variant="text"
            color="primary"
            :prepend-icon="showRawLatex ? 'mdi-eye-off-outline' : 'mdi-code-tags'"
            @click="showRawLatex = !showRawLatex"
          >
            {{ showRawLatex ? 'إخفاء كود LaTeX' : 'عرض كود LaTeX (للمتقدمين)' }}
          </v-btn>
        </div>

        <v-expand-transition>
          <div v-if="showRawLatex" class="mt-2">
            <v-text-field
              :model-value="currentLatex"
              label="كود LaTeX الناتج تلقائياً"
              variant="outlined"
              density="compact"
              dir="ltr"
              hide-details
              class="font-mono"
              @update:model-value="onManualLatexEdit"
            />
          </div>
        </v-expand-transition>
      </div>

      <!-- Print-Accurate KaTeX Preview -->
      <div class="print-preview-box rounded-xl pa-3 border">
        <div class="text-caption font-weight-bold text-success mb-1 d-flex align-center gap-1">
          <v-icon size="15" color="success">mdi-printer-check</v-icon>
          معاينة الطباعة النهائية على ورقة الامتحان (KaTeX عالي الدقة — Offline):
        </div>
        <div
          class="print-preview-stage pa-3 rounded-lg bg-surface"
          :class="displayMode === 'block' ? 'text-center' : 'text-right'"
        >
          <span v-if="!currentLatex.trim()" class="text-caption text-medium-emphasis">
            اختر قالباً من الأعلى أو ابدأ الكتابة داخل حقل المعادلة لعرض المعاينة...
          </span>
          <span v-else dir="ltr" class="d-inline-block" v-html="finalPrintPreviewHtml"></span>
        </div>
      </div>
    </div>

    <template #actions>
      <v-btn variant="text" color="secondary" class="font-weight-bold" @click="closeDialog">
        إلغاء
      </v-btn>
      <custom-btn
        type="save"
        :label="editMode ? 'حفظ التعديل في السؤال' : 'إدراج المعادلة في السؤال'"
        icon="mdi-check-circle"
        color="primary"
        variant="flat"
        class="font-weight-bold px-6"
        :disabled="!currentLatex.trim()"
        :click="confirmInsert"
      />
    </template>
  </custom-dialog>

  <Teleport to="body">
    <v-btn
      v-if="isKeyboardVisible"
      color="error"
      variant="elevated"
      size="small"
      rounded="pill"
      prepend-icon="mdi-keyboard-close"
      class="math-kb-dismiss-btn"
      :style="keyboardDismissStyle"
      @mousedown.prevent
      @click="hideVirtualKeyboard"
    >
      إخفاء لوحة المفاتيح
    </v-btn>
  </Teleport>
</template>

<script setup>
import { ref, computed, watch, nextTick, onMounted, onBeforeUnmount } from 'vue'
import 'mathlive'
import { MathfieldElement } from 'mathlive'
import {
  renderKatexSmart,
  isArabicRtlFormula,
  syncMathFieldDirectionCss,
  disconnectMathFieldDirectionObserver,
  convertFormulaDigits,
} from '@/utils/arabicMathRtl'
import { applyMathLiveLocale } from '@/utils/mathliveLocaleAr'

if (typeof window !== 'undefined' && MathfieldElement) {
  MathfieldElement.fontsDirectory = '/mathlive/fonts'
  MathfieldElement.soundsDirectory = '/mathlive/sounds'
  applyMathLiveLocale(MathfieldElement, true)
}

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  initialLatex: { type: String, default: '' },
  initialDisplayMode: { type: String, default: 'inline' },
  editMode: { type: Boolean, default: false },
  targetLabel: { type: String, default: 'نص السؤال' },
})

const emit = defineEmits(['update:modelValue', 'insert'])

const mathFieldRef = ref(null)
const currentLatex = ref('')
const displayMode = ref('inline')
const notationLocale = ref('arabic') // Arabic ministerial default for Yemen curriculum!
const activeTab = ref('algebra')
const showRawLatex = ref(false)

const mathCategories = [
  { value: 'algebra', label: 'الجبر', title: 'الجبر والكسور والجذور والأسس', icon: 'mdi-calculator-variant' },
  { value: 'calculus', label: 'التفاضل والتكامل', title: 'التفاضل والتكامل والنهايات واللوغاريتمات', icon: 'mdi-math-integral' },
  { value: 'complex_conics', label: 'المركبة والقطوع', title: 'الأعداد المركبة والقطوع والتوافيق والتباديل', icon: 'mdi-chart-bell-curve' },
  { value: 'matrices', label: 'المصفوفات', title: 'المصفوفات والمتجهات والهندسة', icon: 'mdi-matrix' },
  { value: 'trig', label: 'المثلثات', title: 'النسب المثلثية والرموز', icon: 'mdi-sine-wave' },
  { value: 'physics', label: 'الفيزياء', title: 'الفيزياء ووحدات النظام الدولي (SI)', icon: 'mdi-flash' },
  { value: 'chemistry', label: 'الكيمياء', title: 'الكيمياء والمعادلات الكيميائية (mhchem)', icon: 'mdi-flask-outline' },
  { value: 'biology', label: 'الأحياء', title: 'الأحياء والوراثة والمعادلات الحيوية', icon: 'mdi-dna' },
]

const arabicQuickKeys = [
  { label: 'س', title: 'المتغير س', latex: '\\mathrm{س}' },
  { label: 'ص', title: 'المتغير ص', latex: '\\mathrm{ص}' },
  { label: 'ع', title: 'المتغير ع', latex: '\\mathrm{ع}' },
  { label: 'أ', title: 'الثابت أ', latex: '\\mathrm{أ}' },
  { label: 'ب', title: 'الثابت ب', latex: '\\mathrm{ب}' },
  { label: 'جـ', title: 'الثابت جـ', latex: '\\operatorname{جـ}' },
  { label: 'ن', title: 'العدد ن', latex: '\\mathrm{ن}' },
  { label: 'ر', title: 'الرتبة ر', latex: '\\mathrm{ر}' },
  { label: 'هـ', title: 'الزاوية / الأساس هـ', latex: '\\operatorname{هـ}' },
  { label: 'ت', title: 'الوحدة التخيلية ت', latex: '\\mathrm{ت}' },
  { label: 'ط', title: 'النسبة التقريبية ط (π)', latex: '\\mathrm{ط}' },
  { label: 'د(س)', title: 'الدالة د(س)', latex: '\\mathrm{د}(\\mathrm{س})' },
  { label: 'ق(س)', title: 'الدالة ق(س)', latex: '\\mathrm{ق}(\\mathrm{س})' },
  { label: 'دَ(س)', title: 'المشتقة الأولى دَ(س)', latex: "\\mathrm{د}'(\\mathrm{س})" },
  { label: 'دً(س)', title: 'المشتقة الثانية', latex: "\\mathrm{د}''(\\mathrm{س})" },
  { label: 'جا', title: 'جيب الزاوية', latex: '\\operatorname{جا}\\,' },
  { label: 'جتا', title: 'جيب تمام الزاوية', latex: '\\operatorname{جتا}\\,' },
  { label: 'ظا', title: 'ظل الزاوية', latex: '\\operatorname{ظا}\\,' },
  { label: 'نها', title: 'النهاية', latex: '\\underset{\\mathrm{س} \\to #0}{\\operatorname{نها}}\\,' },
  { label: 'لو', title: 'اللوغاريتم', latex: '\\operatorname{لو}_{#0}\\left(#?\\right)' },
  { label: 'ح', title: 'الأعداد الحقيقية ح', latex: '\\mathrm{ح}' },
  { label: '∞', title: 'ما لا نهاية', latex: '\\infty' },
  { label: '°', title: 'درجة', latex: '^{\\circ}' },
  { label: 'مسافة', title: 'مسافة فاصلة بين المتغيرات (مثل س ص)', latex: '\\,' },
]

const renderCache = new Map()
const renderButtonPreview = (latex) => {
  const cacheKey = `${notationLocale.value}::${latex}`
  if (renderCache.has(cacheKey)) return renderCache.get(cacheKey)
  try {
    const clean = latex
      .replace(/#0/g, '\\square')
      .replace(/#\?/g, '\\square')
      .replace(/#@/g, '\\square')
    const out = renderKatexSmart(clean, { displayMode: false })
    renderCache.set(cacheKey, out)
    return out
  } catch {
    return latex
  }
}

const activeTemplates = computed(() => {
  const isAr = notationLocale.value === 'arabic'
  const vX = isAr ? '\\mathrm{س}' : 'x'
  const vY = isAr ? '\\mathrm{ص}' : 'y'
  const vA = isAr ? '\\mathrm{أ}' : 'a'
  const vB = isAr ? '\\mathrm{ب}' : 'b'
  const vC = isAr ? '\\operatorname{جـ}' : 'c'
  const vN = isAr ? '\\mathrm{ن}' : 'n'
  const vR = isAr ? '\\mathrm{ر}' : 'r'
  const vF = isAr ? '\\mathrm{د}(\\mathrm{س})' : 'f(x)'
  const dX = isAr ? '\\mathrm{د}\\,\\mathrm{س}' : 'dx'
  const dY = isAr ? '\\mathrm{د}\\,\\mathrm{ص}' : 'dy'
  const sp = isAr ? '\\,' : ''

  // 1. Algebra, Fractions, Roots, Powers
  if (activeTab.value === 'algebra') {
    return [
      { title: 'كسر اعتيادي', caption: 'كسر', latex: '\\frac{#0}{#?}', previewLatex: `\\frac{${vA}}{${vB}}` },
      { title: 'جذر تربيعي', caption: 'جذر تربيعي', latex: '\\sqrt{#0}', previewLatex: `\\sqrt{${vX}}` },
      { title: 'جذر نوني', caption: 'جذر نوني', latex: '\\sqrt[#0]{#?}', previewLatex: `\\sqrt[${vN}]{${vX}}` },
      { title: 'أس / قوة', caption: 'أس', latex: '#@^{#0}', previewLatex: `${vX}^{2}` },
      { title: 'دليل سفلي', caption: 'دليل سفلي', latex: '#@_{#0}', previewLatex: `${vX}_{1}` },
      { title: 'قيمة مطلقة', caption: 'قيمة مطلقة', latex: '\\left|#0\\right|', previewLatex: `\\left|${vX}\\right|` },
      { title: 'أقواس كبيرة', caption: 'أقواس', latex: '\\left(#0\\right)', previewLatex: `(${vX}+1)` },
      { title: 'معادلة تربيعية', caption: 'معادلة تربيعية', latex: `${vA}${sp}${vX}^{2} + ${vB}${sp}${vX} + ${vC} = 0`, previewLatex: `${vA}${sp}${vX}^2+${vB}${sp}${vX}+${vC}=0` },
      { title: 'القانون العام', caption: 'القانون العام', latex: `${vX} = \\frac{-${vB} \\pm \\sqrt{${vB}^{2} - 4${sp}${vA}${sp}${vC}}}{2${sp}${vA}}`, previewLatex: `\\frac{-${vB}\\pm\\sqrt{\\Delta}}{2${sp}${vA}}` },
      { title: 'زائد أو ناقص', caption: '±', latex: '\\pm', previewLatex: '\\pm' },
      { title: 'ضرب', caption: '×', latex: '\\times', previewLatex: '\\times' },
      { title: 'قسمة', caption: '÷', latex: '\\div', previewLatex: '\\div' },
      { title: 'لا يساوي', caption: '≠', latex: '\\neq', previewLatex: '\\neq' },
      { title: 'أقل أو يساوي', caption: '≤', latex: '\\le', previewLatex: '\\le' },
      { title: 'أكبر أو يساوي', caption: '≥', latex: '\\ge', previewLatex: '\\ge' },
      { title: 'تقريباً', caption: '≈', latex: '\\approx', previewLatex: '\\approx' },
      { title: 'ينتمي إلى', caption: '∈', latex: '\\in', previewLatex: '\\in' },
      { title: 'الأعداد الحقيقية', caption: isAr ? 'ح' : 'ℝ', latex: isAr ? '\\mathrm{ح}' : '\\mathbb{R}', previewLatex: isAr ? '\\mathrm{ح}' : '\\mathbb{R}' },
      { title: 'ما لا نهاية', caption: '∞', latex: '\\infty', previewLatex: '\\infty' },
    ]
  }

  // 2. Calculus, Limits, Derivatives, Integrals (Full 3rd Secondary Arabic & Latin!)
  if (activeTab.value === 'calculus') {
    const limLatex = isAr
      ? `\\underset{${vX} \\to #0}{\\operatorname{نها}}\\,#?`
      : '\\lim_{x \\to #0} #?'
    const limPrev = isAr
      ? `\\underset{${vX}\\to 0}{\\operatorname{نها}}\\,${vF}`
      : '\\lim_{x\\to 0} f(x)'
    const d1Latex = isAr
      ? `\\frac{\\mathrm{د}\\,#0}{\\mathrm{د}\\,${vX}}`
      : '\\frac{d#0}{dx}'
    const d1Prev = `\\frac{${dY}}{${dX}}`
    const d2Latex = isAr
      ? `\\frac{\\mathrm{د}^{2}\\,#0}{\\mathrm{د}\\,${vX}^{2}}`
      : '\\frac{d^{2}#0}{dx^{2}}'
    const d2Prev = isAr
      ? '\\frac{\\mathrm{د}^{2}\\,\\mathrm{ص}}{\\mathrm{د}\\,\\mathrm{س}^{2}}'
      : '\\frac{d^{2}y}{dx^{2}}'
    const logLatex = isAr
      ? '\\operatorname{لو}_{#?}\\left(#0\\right)'
      : '\\log_{#?}\\left(#0\\right)'
    const lnLatex = isAr
      ? '\\operatorname{لو}_{\\operatorname{هـ}}\\left(#0\\right)'
      : '\\ln\\left(#0\\right)'
    const expBase = isAr ? '\\operatorname{هـ}' : 'e'

    return [
      { title: 'نهاية دالة', caption: 'نهاية', latex: limLatex, previewLatex: limPrev },
      { title: 'المشتقة الأولى', caption: 'مشتقة أولى', latex: d1Latex, previewLatex: d1Prev },
      { title: 'المشتقة الثانية', caption: 'مشتقة ثانية', latex: d2Latex, previewLatex: d2Prev },
      { title: 'تكامل غير محدد', caption: 'تكامل', latex: `\\int #0\\,${dX}`, previewLatex: `\\int ${vF}\\,${dX}` },
      { title: 'تكامل محدد', caption: 'تكامل محدد', latex: `\\int_{#?}^{#?} #0\\,${dX}`, previewLatex: `\\int_{${vA}}^{${vB}} ${vF}\\,${dX}` },
      { title: 'مجموع سيجما', caption: 'مجموع', latex: `\\sum_{${vR}=1}^{${vN}} #0`, previewLatex: `\\sum_{${vR}=1}^{${vN}}` },
      { title: 'لوغاريتم', caption: 'لوغاريتم', latex: logLatex, previewLatex: isAr ? `\\operatorname{لو}_{${vA}}(${vX})` : '\\log_a(x)' },
      { title: 'لوغاريتم طبيعي', caption: isAr ? 'لو_هـ' : 'ln', latex: lnLatex, previewLatex: isAr ? `\\operatorname{لو}_{\\operatorname{هـ}}(${vX})` : '\\ln(x)' },
      { title: 'دالة أسية', caption: isAr ? 'هـ^س' : 'e^x', latex: `${expBase}^{#0}`, previewLatex: `${expBase}^{${vX}}` },
      { title: 'دالة متعددة القواعد', caption: 'دالة متفرعة', latex: `${vF} = \\begin{cases} #0 & ${vX} \\ge 0 \\\\ #? & ${vX} < 0 \\end{cases}`, previewLatex: `\\begin{cases} ${vA} \\\\ ${vB} \\end{cases}` },
      { title: 'المشتقة الضمنية', caption: isAr ? 'صَ' : "y'", latex: isAr ? "\\mathrm{ص}'" : "y'", previewLatex: isAr ? "\\mathrm{ص}'" : "y'" },
      { title: 'حدود التعويض للتكامل', caption: 'حدود تكامل', latex: `\\Big[#0\\Big]_{#?}^{#?}`, previewLatex: `\\big[${vF}\\big]_{${vA}}^{${vB}}` },
    ]
  }

  // 3. Complex Numbers, Conic Sections & Combinatorics (Yemeni 3rd Secondary Algebra!)
  if (activeTab.value === 'complex_conics') {
    const vZ = isAr ? '\\mathrm{ع}' : 'z'
    const vI = isAr ? '\\mathrm{ت}' : 'i'
    const vTheta = isAr ? '\\operatorname{هـ}' : '\\theta'
    const sinOp = isAr ? '\\operatorname{جا}' : '\\sin'
    const cosOp = isAr ? '\\operatorname{جتا}' : '\\cos'
    return [
      { title: 'عدد مركب بالصورة الجبرية', caption: 'صورة جبرية', latex: `${vZ} = #0 + #?\\,${vI}`, previewLatex: `${vZ}=${vX}+${vY}${sp}${vI}` },
      { title: 'الصورة القطبية / المثلثية', caption: 'صورة قطبية', latex: `${vZ} = ${vR}\\left(${cosOp}\\,${vTheta} + ${vI}\\,${sinOp}\\,${vTheta}\\right)`, previewLatex: `${vR}(${cosOp}\\,${vTheta}+${vI}\\,${sinOp}\\,${vTheta})` },
      { title: 'مرافق العدد المركب', caption: 'مرافق ع', latex: `\\overline{${vZ}}`, previewLatex: `\\overline{${vZ}}` },
      { title: 'مقياس العدد المركب', caption: 'مقياس |ع|', latex: `\\left|${vZ}\\right| = \\sqrt{${vX}^{2}+${vY}^{2}}`, previewLatex: `|${vZ}|` },
      { title: 'التوافيق (ن ق ر)', caption: 'توافيق', latex: isAr ? '^{#0}\\mathrm{ق}_{#?}' : '\\binom{#0}{#?}', previewLatex: isAr ? '^{\\mathrm{ن}}\\mathrm{ق}_{\\mathrm{ر}}' : '\\binom{n}{r}' },
      { title: 'التباديل (ن ل ر)', caption: 'تباديل', latex: isAr ? '^{#0}\\mathrm{ل}_{#?}' : '^{#0}P_{#?}', previewLatex: isAr ? '^{\\mathrm{ن}}\\mathrm{ل}_{\\mathrm{ر}}' : '^{n}P_{r}' },
      { title: 'مضروب العدد', caption: 'مضروب !', latex: `#0!`, previewLatex: `${vN}!` },
      ...(isAr ? [{ title: 'مضروب عربي وزاري (|ن)', caption: 'مضروب |ن', latex: '\\underline{\\left|#0\\right.}', previewLatex: '\\underline{\\left|\\mathrm{ن}\\right.}' }] : []),
      { title: 'معادلة القطع المكافئ', caption: 'قطع مكافئ', latex: `${vY}^{2} = 4${sp}${vA}${sp}${vX}`, previewLatex: `${vY}^2=4${sp}${vA}${sp}${vX}` },
      { title: 'معادلة القطع الناقص', caption: 'قطع ناقص', latex: `\\frac{${vX}^{2}}{${vA}^{2}} + \\frac{${vY}^{2}}{${vB}^{2}} = 1`, previewLatex: `\\frac{${vX}^2}{${vA}^2}+\\frac{${vY}^2}{${vB}^2}=1` },
      { title: 'معادلة القطع الزائد', caption: 'قطع زائد', latex: `\\frac{${vX}^{2}}{${vA}^{2}} - \\frac{${vY}^{2}}{${vB}^{2}} = 1`, previewLatex: `\\frac{${vX}^2}{${vA}^2}-\\frac{${vY}^2}{${vB}^2}=1` },
      { title: 'معادلة الدائرة', caption: 'معادلة دائرة', latex: `(${vX}-${vA})^{2}+(${vY}-${vB})^{2}=${vR}^{2}`, previewLatex: `${vX}^2+${vY}^2=${vR}^2` },
      { title: 'الاحتمال الشرطي', caption: 'احتمال شرطي', latex: isAr ? '\\mathrm{ح}(#0 \\mid #?)' : 'P(#0 \\mid #?)', previewLatex: isAr ? '\\mathrm{ح}(\\mathrm{أ}\\mid\\mathrm{ب})' : 'P(A\\mid B)' },
    ]
  }

  // 4. Matrices, Vectors & Geometry
  if (activeTab.value === 'matrices') {
    return [
      { title: 'مصفوفة 2×2', caption: 'مصفوفة 2×2', latex: '\\begin{pmatrix} #0 & #? \\\\ #? & #? \\end{pmatrix}', previewLatex: `\\begin{pmatrix} ${vA} & ${vB} \\\\ ${vC} & 1 \\end{pmatrix}` },
      { title: 'مصفوفة 3×3', caption: 'مصفوفة 3×3', latex: '\\begin{pmatrix} #0 & #? & #? \\\\ #? & #? & #? \\\\ #? & #? & #? \\end{pmatrix}', previewLatex: '\\begin{pmatrix} 1 & 0 & 0 \\\\ 0 & 1 & 0 \\\\ 0 & 0 & 1 \\end{pmatrix}' },
      { title: 'محدد 2×2', caption: 'محدد 2×2', latex: '\\begin{vmatrix} #0 & #? \\\\ #? & #? \\end{vmatrix}', previewLatex: `\\begin{vmatrix} ${vA} & ${vB} \\\\ ${vC} & 1 \\end{vmatrix}` },
      { title: 'نظام معادلات', caption: 'نظام معادلات', latex: '\\begin{cases} #0 \\\\ #? \\end{cases}', previewLatex: `\\begin{cases} ${vX}+${vY}=5 \\\\ ${vX}-${vY}=1 \\end{cases}` },
      { title: 'متجه', caption: 'متجه', latex: '\\vec{#0}', previewLatex: isAr ? '\\vec{\\text{أ}}' : '\\vec{v}' },
      { title: 'معيار متجه', caption: 'معيار متجه', latex: '\\|\\vec{#0}\\|', previewLatex: isAr ? '\\|\\vec{\\text{أ}}\\|' : '\\|\\vec{v}\\|' },
      { title: 'قطعة مستقيمة', caption: 'قطعة مستقيمة', latex: '\\overline{#0}', previewLatex: isAr ? '\\overline{\\text{أ ب}}' : '\\overline{AB}' },
      { title: 'شعاع هندسي', caption: 'شعاع', latex: '\\overrightarrow{#0}', previewLatex: isAr ? '\\overrightarrow{\\text{أ ب}}' : '\\overrightarrow{AB}' },
      { title: 'زاوية', caption: 'زاوية', latex: '\\angle #0', previewLatex: isAr ? '\\angle \\text{أ ب جـ}' : '\\angle ABC' },
      { title: 'درجة', caption: 'درجة °', latex: '#@^{\\circ}', previewLatex: '90^{\\circ}' },
      { title: 'توازي', caption: 'يوازي', latex: '\\parallel', previewLatex: '\\parallel' },
      { title: 'تعامد', caption: 'عمودي', latex: '\\perp', previewLatex: '\\perp' },
      { title: 'مثلث', caption: 'مثلث', latex: '\\triangle #0', previewLatex: isAr ? '\\triangle \\text{أ ب جـ}' : '\\triangle ABC' },
    ]
  }

  // 5. Trigonometry & Symbols
  if (activeTab.value === 'trig') {
    if (isAr) {
      return [
        { title: 'جيب الزاوية جا', caption: 'جا', latex: '\\operatorname{جا}\\left(#0\\right)', previewLatex: '\\operatorname{جا}(\\operatorname{هـ})' },
        { title: 'جيب التمام جتا', caption: 'جتا', latex: '\\operatorname{جتا}\\left(#0\\right)', previewLatex: '\\operatorname{جتا}(\\operatorname{هـ})' },
        { title: 'ظل الزاوية ظا', caption: 'ظا', latex: '\\operatorname{ظا}\\left(#0\\right)', previewLatex: '\\operatorname{ظا}(\\operatorname{هـ})' },
        { title: 'ظل التمام ظتا', caption: 'ظتا', latex: '\\operatorname{ظتا}\\left(#0\\right)', previewLatex: '\\operatorname{ظتا}(\\operatorname{هـ})' },
        { title: 'قاطع الزاوية قا', caption: 'قا', latex: '\\operatorname{قا}\\left(#0\\right)', previewLatex: '\\operatorname{قا}(\\operatorname{هـ})' },
        { title: 'قاطع التمام قتا', caption: 'قتا', latex: '\\operatorname{قتا}\\left(#0\\right)', previewLatex: '\\operatorname{قتا}(\\operatorname{هـ})' },
        { title: 'جا² + جتا² = 1', caption: 'متطابقة أساسية', latex: '\\operatorname{جا}^{2}\\,\\operatorname{هـ} + \\operatorname{جتا}^{2}\\,\\operatorname{هـ} = 1', previewLatex: '\\operatorname{جا}^2\\,\\operatorname{هـ}+\\operatorname{جتا}^2\\,\\operatorname{هـ}=1' },
        { title: 'النسبة ط (π)', caption: 'ط (π)', latex: '\\mathrm{ط}', previewLatex: '\\mathrm{ط}' },
        { title: 'زاوية هـ', caption: 'هـ', latex: '\\operatorname{هـ}', previewLatex: '\\operatorname{هـ}' },
        { title: 'راديان ط/2', caption: 'ط/2', latex: '\\frac{\\mathrm{ط}}{2}', previewLatex: '\\frac{\\mathrm{ط}}{2}' },
        { title: 'جا⁻¹', caption: 'جا⁻¹', latex: '\\operatorname{جا}^{-1}\\left(#0\\right)', previewLatex: '\\operatorname{جا}^{-1}(\\mathrm{س})' },
      ]
    }
    return [
      { title: 'sin', caption: 'sin', latex: '\\sin\\left(#0\\right)', previewLatex: '\\sin(\\theta)' },
      { title: 'cos', caption: 'cos', latex: '\\cos\\left(#0\\right)', previewLatex: '\\cos(\\theta)' },
      { title: 'tan', caption: 'tan', latex: '\\tan\\left(#0\\right)', previewLatex: '\\tan(\\theta)' },
      { title: 'cot', caption: 'cot', latex: '\\cot\\left(#0\\right)', previewLatex: '\\cot(\\theta)' },
      { title: 'sec', caption: 'sec', latex: '\\sec\\left(#0\\right)', previewLatex: '\\sec(\\theta)' },
      { title: 'csc', caption: 'csc', latex: '\\csc\\left(#0\\right)', previewLatex: '\\csc(\\theta)' },
      { title: 'sin⁻¹', caption: 'sin⁻¹', latex: '\\sin^{-1}\\left(#0\\right)', previewLatex: '\\sin^{-1}(x)' },
      { title: 'θ', caption: 'ثيتا', latex: '\\theta', previewLatex: '\\theta' },
      { title: 'π', caption: 'باي', latex: '\\pi', previewLatex: '\\pi' },
      { title: 'α', caption: 'ألفا', latex: '\\alpha', previewLatex: '\\alpha' },
      { title: 'β', caption: 'بيتا', latex: '\\beta', previewLatex: '\\beta' },
      { title: 'φ', caption: 'فاي', latex: '\\phi', previewLatex: '\\phi' },
      { title: 'Δ', caption: 'دلتا', latex: '\\Delta', previewLatex: '\\Delta' },
    ]
  }

  // 6. Physics (SI Units, Mechanics, Electromagnetism, Modern & Nuclear Physics)
  if (activeTab.value === 'physics') {
    return [
      { title: 'قانون نيوتن الثاني', caption: 'قوة / متجه', latex: '\\vec{F} = m\\vec{a}', previewLatex: '\\vec{F}=m\\vec{a}' },
      { title: 'كمية التحرك / الزخم', caption: 'كمية التحرك', latex: '\\vec{P} = m\\vec{v}', previewLatex: '\\vec{P}=m\\vec{v}' },
      { title: 'قوة لورنتز المغناطيسية', caption: 'قوة مغناطيسية', latex: 'F = qvB\\sin\\theta', previewLatex: 'F=qvB\\sin\\theta' },
      { title: 'قانون أوم والمقاومة', caption: 'قانون أوم Ω', latex: 'R = \\frac{V}{I}\\,\\Omega', previewLatex: 'R=\\frac{V}{I}\\,\\Omega' },
      { title: 'المفاعلة الحثية', caption: 'مفاعلة حثية', latex: 'X_L = 2\\pi f L', previewLatex: 'X_L=2\\pi f L' },
      { title: 'المفاعلة السعوية', caption: 'مفاعلة سعوية', latex: 'X_C = \\frac{1}{2\\pi f C}', previewLatex: 'X_C=\\frac{1}{2\\pi f C}' },
      { title: 'طاقة الفوتون (بلانك)', caption: 'طاقة فوتون', latex: 'E = hf = \\frac{hc}{\\lambda}', previewLatex: 'E=hf=\\frac{hc}{\\lambda}' },
      { title: 'طاقة أينشتاين النووية', caption: 'E = mc²', latex: 'E = \\Delta m c^{2}', previewLatex: 'E=\\Delta mc^2' },
      { title: 'قانون كولوم', caption: 'قانون كولوم', latex: 'F = k\\frac{q_1 q_2}{r^2}', previewLatex: 'F=k\\frac{q_1 q_2}{r^2}' },
      { title: 'وحدة تسارع m/s²', caption: 'م/ث²', latex: isAr ? '\\text{م/ث}^2' : '\\text{m/s}^2', previewLatex: isAr ? '\\text{م/ث}^2' : '\\text{m/s}^2' },
      { title: 'ميكرو μ', caption: 'ميكرو μ', latex: '\\mu', previewLatex: '\\mu' },
      { title: 'أوم Ω', caption: 'أوم Ω', latex: '\\Omega', previewLatex: '\\Omega' },
      { title: 'طول موجي λ', caption: 'λ', latex: '\\lambda', previewLatex: '\\lambda' },
    ]
  }

  // 7. Chemistry (mhchem — Equations, Equilibrium, Ions, Isotopes, Organic)
  if (activeTab.value === 'chemistry') {
    return [
      { title: 'معادلة كيميائية موزونة', caption: 'معادلة موزونة', latex: '\\ce{2H2 + O2 -> 2H2O}', previewLatex: '\\ce{2H2 + O2 -> 2H2O}' },
      { title: 'تفاعل متزن عكسي', caption: 'اتزان ⇌', latex: '\\ce{#0 <=> #?}', previewLatex: '\\ce{A <=> B}' },
      { title: 'تفاعل بالتسخين Δ', caption: 'تسخين Δ', latex: '\\ce{#0 ->[\\Delta] #?}', previewLatex: '\\ce{A ->[\\Delta] B}' },
      { title: 'عامل حفاز فوق وتحت السهم', caption: 'شروط السهم', latex: '\\ce{#0 ->[\\text{حفاز}][\\Delta] #?}', previewLatex: '\\ce{A ->[\\text{حفاز}][\\Delta] B}' },
      { title: 'صيغة كيميائية وأيون', caption: 'أيون وشحنة', latex: '\\ce{SO4^{2-}}', previewLatex: '\\ce{SO4^{2-}}' },
      { title: 'نظير نووي (كتلي/ذري)', caption: 'نظير نووي', latex: '\\ce{^{235}_{92}U}', previewLatex: '\\ce{^{235}_{92}U}' },
      { title: 'ألفا / بيتا / جاما', caption: 'جسيم ألفا', latex: '\\ce{^{4}_{2}He}', previewLatex: '\\ce{^{4}_{2}He}' },
      { title: 'ثابت الاتزان Kc', caption: 'ثابت الاتزان', latex: 'K_c = \\frac{[\\ce{C}]^c[\\ce{D}]^d}{[\\ce{A}]^a[\\ce{B}]^b}', previewLatex: 'K_c=\\frac{[C]^c}{[A]^a}' },
      { title: 'الأس الهيدروجيني pH', caption: 'pH', latex: '\\text{pH} = -\\log[\\ce{H+}]', previewLatex: '\\text{pH}=-\\log[\\text{H}^+]' },
      { title: 'حالات المادة', caption: '(s)(l)(g)(aq)', latex: '\\ce{NaCl(aq)}', previewLatex: '\\ce{NaCl(aq)}' },
      { title: 'تصاعد غاز ↑', caption: 'غاز ↑', latex: '\\uparrow', previewLatex: '\\uparrow' },
      { title: 'راسب ↓', caption: 'راسب ↓', latex: '\\downarrow', previewLatex: '\\downarrow' },
    ]
  }

  // 8. Biology (Biochemical Equations & Genetics)
  return [
    { title: 'معادلة البناء الضوئي', caption: 'البناء الضوئي', latex: '\\ce{6CO2 + 6H2O ->[\\text{ضوء / كلوروفيل}] C6H12O6 + 6O2}', previewLatex: '\\ce{6CO2+6H2O->C6H12O6+6O2}' },
    { title: 'معادلة التنفس الخلوي', caption: 'التنفس الخلوي', latex: '\\ce{C6H12O6 + 6O2 -> 6CO2 + 6H2O + 38ATP}', previewLatex: '\\ce{C6H12O6+6O2->38ATP}' },
    { title: 'تحلل ATP إلى ADP', caption: 'ATP → ADP', latex: '\\ce{ATP -> ADP + P_i + \\text{طاقة}}', previewLatex: '\\ce{ATP -> ADP + P_i}' },
    { title: 'تزاوج وراثي', caption: 'تزاوج ♂ × ♀', latex: '\\text{Aa}\\,(\\male) \\times \\text{Aa}\\,(\\female)', previewLatex: 'Aa \\times Aa' },
    { title: 'انقسام منصف', caption: '2n → n', latex: '2n \\rightarrow n', previewLatex: '2n \\rightarrow n' },
    { title: 'النسخ والترجمة', caption: 'DNA → RNA', latex: '\\text{DNA} \\xrightarrow{\\text{نسخ}} \\text{mRNA} \\xrightarrow{\\text{ترجمة}} \\text{بروتين}', previewLatex: '\\text{DNA}\\to\\text{mRNA}' },
    { title: 'نسبة مندل 3:1', caption: 'نسبة 3:1', latex: '3 : 1', previewLatex: '3:1' },
    { title: 'نسبة مندل 9:3:3:1', caption: '9:3:3:1', latex: '9 : 3 : 3 : 1', previewLatex: '9:3:3:1' },
  ]
})

const finalPrintPreviewHtml = computed(() => {
  if (!currentLatex.value.trim()) return ''
  try {
    return renderKatexSmart(currentLatex.value.trim(), {
      displayMode: displayMode.value === 'block',
    })
  } catch {
    return currentLatex.value
  }
})

const shouldUseArabicRtlInField = () => {
  const val = (currentLatex.value || '').trim()
  if (/\\ce\s*\{/.test(val) || /\\text\{\s*(DNA|RNA|mRNA|ATP|ADP|pH)\s*\}/i.test(val)) {
    return false
  }
  return notationLocale.value === 'arabic'
}

const syncEditorDirection = () => {
  applyMathLiveLocale(MathfieldElement, notationLocale.value === 'arabic')
  const mf = mathFieldRef.value
  if (!mf) return
  const rtl = shouldUseArabicRtlInField()
  syncMathFieldDirectionCss(mf, rtl)
  requestAnimationFrame(() => { if (mathFieldRef.value) syncMathFieldDirectionCss(mathFieldRef.value, rtl) })
}

watch([notationLocale, currentLatex], () => syncEditorDirection())

watch(
  () => props.modelValue,
  async (opened) => {
    if (!opened) {
      try {
        window.mathVirtualKeyboard?.hide?.()
        if (window.mathVirtualKeyboard) {
          window.mathVirtualKeyboard.container = document.body
        }
      } catch {
        // ignore
      }
      return
    }
    displayMode.value = props.initialDisplayMode === 'block' ? 'block' : 'inline'
    currentLatex.value = props.initialLatex || ''
    if (currentLatex.value.trim()) {
      notationLocale.value = isArabicRtlFormula(currentLatex.value) ? 'arabic' : 'latin'
    }
    await nextTick()
    const mf = mathFieldRef.value
    if (mf) {
      syncEditorDirection()
      mf.value = currentLatex.value
      ensureMathMode(mf)
      try {
        if (window.mathVirtualKeyboard) {
          window.mathVirtualKeyboard.container = document.body
        }
      } catch {
        // ignore
      }
      setTimeout(() => {
        try {
          syncEditorDirection()
          mf.focus()
        } catch {
          // ignore
        }
      }, 60)
    }
  }
)

const isKeyboardVisible = ref(false)
const keyboardHeightPx = ref(260)
const keyboardDismissStyle = computed(() => ({
  bottom: `${Math.max(12, keyboardHeightPx.value + 10)}px`,
  right: '16px',
}))
const syncKeyboardState = () => {
  const vk = window.mathVirtualKeyboard
  isKeyboardVisible.value = Boolean(vk?.visible)
  if (vk?.boundingRect?.height > 0) keyboardHeightPx.value = Math.round(vk.boundingRect.height)
}
const hideVirtualKeyboard = () => {
  try { window.mathVirtualKeyboard?.hide?.() } finally { syncKeyboardState() }
}

onMounted(() => {
  window.mathVirtualKeyboard?.addEventListener?.('geometrychange', syncKeyboardState)
  syncKeyboardState()
  if (mathFieldRef.value) {
    syncEditorDirection()
    if (props.modelValue) {
      mathFieldRef.value.value = props.initialLatex || ''
    }
  }
})

onBeforeUnmount(() => {
  window.mathVirtualKeyboard?.removeEventListener?.('geometrychange', syncKeyboardState)
  disconnectMathFieldDirectionObserver(mathFieldRef.value)
  isKeyboardVisible.value = false
  try {
    window.mathVirtualKeyboard?.hide?.()
    if (window.mathVirtualKeyboard) {
      window.mathVirtualKeyboard.container = document.body
    }
  } catch {
    // ignore
  }
})

const onMathFieldInput = (evt) => {
  const mf = evt?.target || mathFieldRef.value
  if (mf) { currentLatex.value = mf.value || ''; syncEditorDirection() }
}
const onManualLatexEdit = (val) => {
  currentLatex.value = val || ''
  if (mathFieldRef.value) { mathFieldRef.value.value = currentLatex.value; syncEditorDirection() }
}
const focusMathField = () => { try { mathFieldRef.value?.focus?.() } catch { /* ignore */ } }

const ensureMathMode = (mf) => {
  if (!mf) return
  try {
    if (mf.mode === 'latex') {
      mf.executeCommand('complete')
    }
    if (mf.mode === 'text') {
      mf.executeCommand(['switchMode', 'math'])
    }
  } catch {
    // ignore
  }
}

const onMathFieldKeydown = (evt) => {
  const mf = mathFieldRef.value
  // 1. In Arabic RTL mode, swap Left/Right arrow keys so visual caret moves naturally with arrow direction!
  if (mf && shouldUseArabicRtlInField() && !evt.ctrlKey && !evt.metaKey && !evt.altKey) {
    if (evt.key === 'ArrowLeft') {
      evt.preventDefault()
      evt.stopPropagation()
      mf.executeCommand(evt.shiftKey ? 'extendToNextChar' : 'moveToNextChar')
      return
    }
    if (evt.key === 'ArrowRight') {
      evt.preventDefault()
      evt.stopPropagation()
      mf.executeCommand(evt.shiftKey ? 'extendToPreviousChar' : 'moveToPreviousChar')
      return
    }
  }
  // 2. Allow seamless typing of Arabic math variables directly from physical Arabic keyboard in pure math mode!
  if (evt.ctrlKey || evt.metaKey || evt.altKey) return
  const key = evt.key
  if (key && key.length === 1 && /[\u0621-\u064A]/.test(key)) {
    evt.preventDefault()
    evt.stopPropagation()
    insertTemplate(`\\mathrm{${key}}`)
  }
}

const insertTemplate = (latexSnippet) => {
  const mf = mathFieldRef.value
  if (!mf) {
    currentLatex.value += latexSnippet
    return
  }
  const hasPlaceholder = latexSnippet.includes('#0') || latexSnippet.includes('#?') || latexSnippet.includes('#@')
  try {
    mf.focus()
    // CRITICAL: Always switch back to math mode BEFORE inserting LaTeX snippets
    // so MathLive never inserts raw "\text{...}" as literal characters inside text mode!
    ensureMathMode(mf)
    mf.insert(latexSnippet, {
      mode: 'math',
      format: 'latex',
      insertionMode: 'replaceSelection',
      selectionMode: hasPlaceholder ? 'placeholder' : 'after',
    })
    // If snippet ended with \text{...} (e.g. Arabic quick key س), exit text mode immediately
    // so subsequent math operators or templates render as real math!
    if (!hasPlaceholder && mf.mode === 'text') {
      mf.executeCommand(['switchMode', 'math'])
    }
    currentLatex.value = mf.value || ''
    syncEditorDirection()
  } catch {
    mf.value = (mf.value || '') + latexSnippet
    currentLatex.value = mf.value || ''
    syncEditorDirection()
  }
}

const toggleVirtualKeyboard = () => {
  const mf = mathFieldRef.value
  if (!mf) return
  try {
    if (window.mathVirtualKeyboard) {
      window.mathVirtualKeyboard.container = document.body
      if (window.mathVirtualKeyboard.visible) {
        window.mathVirtualKeyboard.hide()
      } else {
        mf.focus()
        window.mathVirtualKeyboard.show()
      }
      syncKeyboardState()
    } else {
      mf.focus()
      mf.executeCommand('toggleVirtualKeyboard')
      syncKeyboardState()
    }
  } catch {
    // ignore
  }
}

const clearField = () => {
  currentLatex.value = ''
  if (mathFieldRef.value) { mathFieldRef.value.value = ''; mathFieldRef.value.focus() }
}
const convertAllDigits = (toIndic) => {
  const next = convertFormulaDigits(currentLatex.value, toIndic)
  onManualLatexEdit(next)
}

const onDialogToggle = (val) => {
  if (!val) {
    try {
      window.mathVirtualKeyboard?.hide?.()
    } finally {
      syncKeyboardState()
    }
  }
  emit('update:modelValue', val)
}

const closeDialog = () => {
  onDialogToggle(false)
}

const confirmInsert = () => {
  // Strip MathLive internal `\placeholder` tokens before saving into exam questions
  const clean = currentLatex.value
    .replace(/\\placeholder(?:\[[^\]]*\])?(?:\{([^}]*)\})?/g, (_, inner) => (inner && inner.trim() ? inner.trim() : ''))
    .trim()
  if (!clean) return
  const wrapped = displayMode.value === 'block' ? `$$${clean}$$` : `$${clean}$`
  emit('insert', {
    latex: clean,
    displayMode: displayMode.value,
    markup: wrapped,
  })
  closeDialog()
}
</script>

<style scoped>
.math-category-nav {
  background: rgba(var(--v-theme-on-surface), 0.035);
  border-color: rgba(var(--v-border-color), 0.18) !important;
  border-radius: 10px !important;
}

.math-nav-btn {
  flex: 1 1 auto;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 5px;
  padding: 7px 8px;
  font-size: 0.77rem;
  font-weight: 700;
  white-space: nowrap;
  color: rgba(var(--v-theme-on-surface), 0.78);
  background: transparent;
  border: 1px solid transparent;
  border-radius: 7px !important;
  cursor: pointer;
  transition: background-color 0.12s ease, color 0.12s ease, border-color 0.12s ease;
}

.math-nav-btn:hover:not(.is-active) {
  background: rgba(var(--v-theme-primary), 0.08);
  color: rgb(var(--v-theme-primary));
}

.math-nav-btn.is-active {
  background: rgb(var(--v-theme-primary));
  color: #ffffff;
  border-color: rgb(var(--v-theme-primary));
  box-shadow: 0 2px 6px rgba(var(--v-theme-primary), 0.28);
}

.visual-palette {
  background: rgba(var(--v-theme-on-surface), 0.025);
  border-color: rgba(var(--v-border-color), 0.16) !important;
  max-height: 185px;
  overflow-y: auto;
}

.math-tpl-btn {
  display: inline-flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  min-width: 78px;
  min-height: 64px;
  padding: 8px 11px;
  background: rgb(var(--v-theme-surface));
  border: 1px solid rgba(var(--v-border-color), 0.22);
  color: rgb(var(--v-theme-on-surface));
  cursor: pointer;
  transition: all 0.14s ease;
}

.math-tpl-btn:hover {
  border-color: rgb(var(--v-theme-primary));
  background: rgba(var(--v-theme-primary), 0.08);
  transform: translateY(-1px);
}

.tpl-preview {
  direction: ltr !important;
  unicode-bidi: isolate;
  font-size: 1rem;
  line-height: 1.55;
  padding: 2px 0;
}

.tpl-caption {
  font-size: 0.68rem;
  color: rgba(var(--v-theme-on-surface), 0.72);
  margin-top: 3px;
  font-weight: 700;
}

.arabic-keys-strip {
  background: rgba(var(--v-theme-primary), 0.04);
  border-color: rgba(var(--v-theme-primary), 0.22) !important;
}

.ar-key-btn {
  padding: 3px 9px;
  font-size: 13px !important;
  font-weight: 800;
  background: #ffffff;
  border: 1px solid rgba(var(--v-theme-primary), 0.28);
  color: #1e3a8a;
  cursor: pointer;
  transition: all 0.12s ease;
}

.ar-key-btn:hover {
  background: #1d4ed8;
  color: #ffffff;
}

.mathlive-stage {
  background: rgba(var(--v-theme-primary), 0.03);
  border: 1.5px solid rgba(var(--v-theme-primary), 0.25);
}

.math-field-shell {
  background: #ffffff;
  border: 1.5px solid rgba(var(--v-theme-primary), 0.45);
  border-radius: 10px;
  padding: 8px 12px;
  min-height: 76px;
  display: flex;
  align-items: center;
}

.official-math-field {
  width: 100%;
  min-height: 56px;
  font-size: 28px !important;
  color: #0f172a;
  background: #ffffff;
  border: none;
  outline: none;
  --caret-color: #1d4ed8;
  --selection-background-color: #bfdbfe;
  --selection-color: #0f172a;
  --contains-highlight-background-color: rgba(29, 78, 216, 0.04);
  --placeholder-color: #2563eb;
  --smart-fence-color: #1d4ed8;
}

.print-preview-box {
  background: rgba(var(--v-theme-success), 0.03);
  border-color: rgba(var(--v-theme-success), 0.25) !important;
}

.print-preview-stage {
  min-height: 54px;
  font-size: 22px !important;
  border: 1px solid rgba(var(--v-border-color), 0.14);
}

.math-kb-dismiss-btn {
  position: fixed !important;
  z-index: 100001 !important;
}
</style>
