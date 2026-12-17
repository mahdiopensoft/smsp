<template>
  <custom-dialog
    :model-value="modelValue"
    @update:model-value="$emit('update:modelValue', $event)"
    title="استوديو الصيغ البنائية والتفاعلات الكيميائية 2D (عضوية ولاعضوية — 100% Offline)"
    width="1080"
    height="88vh"
  >
    <div>
      <!-- Top Bar: Title + Preset Molecules + Undo/Clear -->
      <v-row dense class="align-center mb-2">
        <v-col cols="12" sm="4">
          <custom-text-field v-model="moleculeTitle" label="اسم المركب أو التفاعل الكيميائي *" />
        </v-col>
        <auto-list
          v-model="selectedPreset"
          name="LocalTextOption"
          :objects="presetMolecules"
          label="مركبات وصيغ بنائية جاهزة (منهج الثانوي)"
          cols="5"
          :add="false"
          @update:model-value="applyMoleculePreset"
        />
        <v-col cols="12" sm="3" class="d-flex align-center justify-end gap-1">
          <v-btn-toggle v-model="toolMode" mandatory density="compact" color="primary" variant="outlined" rounded="lg">
            <v-btn value="draw" size="x-small" class="font-weight-bold" prepend-icon="mdi-pencil">رسم</v-btn>
            <v-btn value="delete" size="x-small" color="error" class="font-weight-bold" prepend-icon="mdi-eraser-variant">حذف</v-btn>
          </v-btn-toggle>
          <v-btn size="x-small" variant="tonal" color="primary" icon="mdi-undo" title="تراجع" :disabled="atoms.length === 0" @click="undoLast" />
          <v-btn size="x-small" variant="text" color="error" @click="clearAll">مسح</v-btn>
        </v-col>
      </v-row>

      <!-- Tools Strip Row 1: Bond Order + Rings + Reaction Symbols -->
      <div class="d-flex flex-wrap align-center gap-2 mb-2 pa-2 rounded-xl border bg-surface-soft">
        <v-btn-toggle v-model="bondOrder" mandatory density="compact" color="primary" variant="outlined" rounded="lg" @update:model-value="toolMode = 'draw'">
          <v-btn :value="1" size="x-small" class="font-weight-bold">أحادية —</v-btn>
          <v-btn :value="2" size="x-small" class="font-weight-bold">ثنائية =</v-btn>
          <v-btn :value="3" size="x-small" class="font-weight-bold">ثلاثية ≡</v-btn>
          <v-btn :value="4" size="x-small" class="font-weight-bold">منقطة ┄</v-btn>
        </v-btn-toggle>

        <v-divider vertical class="mx-1" />

        <v-btn size="x-small" color="indigo" variant="tonal" class="font-weight-bold" @click="stampRing(6, true)">
          + بنزين
        </v-btn>
        <v-btn size="x-small" color="indigo" variant="tonal" class="font-weight-bold" @click="stampRing(6, false)">
          + هكسان حلقي
        </v-btn>
        <v-btn size="x-small" color="indigo" variant="tonal" class="font-weight-bold" @click="stampRing(5, false)">
          + بنتان حلقي
        </v-btn>

        <v-divider vertical class="mx-1" />

        <span class="text-caption font-weight-bold text-medium-emphasis">سهم تفاعل:</span>
        <v-btn size="x-small" color="deep-purple" variant="tonal" class="font-weight-bold" @click="addReactionSymbol('→', 'Δ / عامل حفاز')">→</v-btn>
        <v-btn size="x-small" color="deep-purple" variant="tonal" class="font-weight-bold" @click="addReactionSymbol('⇌', '')">⇌</v-btn>
        <v-btn size="x-small" color="deep-purple" variant="tonal" class="font-weight-bold" @click="addReactionSymbol('+', '')">+</v-btn>

        <v-spacer />

        <!-- Charge / Lone Pair Inspector for Selected Atom -->
        <div v-if="selectedAtom" class="d-flex align-center gap-1">
          <span class="text-caption font-weight-bold text-teal-darken-2">شحنة المحدد:</span>
          <v-btn
            v-for="ch in ['', '+', '−', '2+', '2−', 'δ+', 'δ−', '••']"
            :key="ch || 'none'"
            size="x-small"
            :variant="selectedAtom.charge === ch ? 'flat' : 'tonal'"
            :color="selectedAtom.charge === ch ? 'teal-darken-1' : 'secondary'"
            class="px-2 font-weight-bold"
            @click="selectedAtom.charge = ch"
          >
            {{ ch || '×' }}
          </v-btn>
        </div>
      </div>

      <!-- Tools Strip Row 2: Atom & Functional Groups Palette -->
      <div class="d-flex flex-wrap align-center gap-1 mb-2 pa-2 rounded-xl border bg-surface-soft">
        <span class="text-caption font-weight-bold text-medium-emphasis me-1">الذرة / المجموعة:</span>
        <v-btn
          v-for="el in atomPalette"
          :key="el"
          size="x-small"
          :color="activeElement === el && toolMode === 'draw' ? 'teal-darken-1' : 'secondary'"
          :variant="activeElement === el && toolMode === 'draw' ? 'flat' : 'tonal'"
          class="font-weight-bold font-mono"
          @click="selectElementTool(el)"
        >
          {{ el }}
        </v-btn>
      </div>

      <!-- Interactive 2D Molecular Canvas -->
      <div class="canvas-shell rounded-xl border overflow-hidden">
        <svg
          ref="chemSvgRef"
          viewBox="0 0 700 400"
          :class="['chem-svg-canvas', toolMode === 'delete' ? 'cursor-delete' : '']"
          @pointerdown.self="onCanvasClick"
          @pointermove="onPointerMove"
          @pointerup="onPointerUp"
        >
          <defs>
            <pattern id="chemGrid" width="24" height="24" patternUnits="userSpaceOnUse">
              <circle cx="12" cy="12" r="0.8" fill="#cbd5e1" />
            </pattern>
          </defs>
          <rect width="700" height="400" fill="url(#chemGrid)" data-editor-only="true" />

          <!-- Bonds -->
          <g v-for="b in bonds" :key="b.id" class="bond-group" @click.stop="onBondClick(b)">
            <template v-for="(seg, idx) in getBondLines(b)" :key="idx">
              <line
                :x1="seg.x1"
                :y1="seg.y1"
                :x2="seg.x2"
                :y2="seg.y2"
                stroke="#0f172a"
                stroke-width="2.4"
                stroke-linecap="round"
                :stroke-dasharray="b.order === 4 ? '6 4' : undefined"
              />
            </template>
            <!-- Hitbox for easy clicking -->
            <line
              :x1="atomById(b.from)?.x || 0"
              :y1="atomById(b.from)?.y || 0"
              :x2="atomById(b.to)?.x || 0"
              :y2="atomById(b.to)?.y || 0"
              stroke="transparent"
              stroke-width="12"
              data-editor-only="true"
            />
          </g>

          <!-- Aromatic Rings Inner Circles -->
          <circle
            v-for="rc in ringCircles"
            :key="rc.id"
            :cx="rc.cx"
            :cy="rc.cy"
            :r="rc.r"
            fill="none"
            stroke="#0f172a"
            stroke-width="2"
            stroke-dasharray="5 3"
          />

          <!-- Reaction Symbols (Arrows / Conditions) -->
          <g
            v-for="sym in reactionSymbols"
            :key="sym.id"
            :transform="`translate(${sym.x}, ${sym.y})`"
            class="atom-node"
            @pointerdown.stop="onReactionDown($event, sym)"
          >
            <rect
              v-if="selectedReactionId === sym.id"
              x="-34"
              y="-24"
              width="68"
              height="42"
              rx="6"
              fill="rgba(99, 102, 241, 0.1)"
              stroke="#4f46e5"
              stroke-dasharray="3 2"
              data-editor-only="true"
            />
            <text x="0" y="6" text-anchor="middle" font-size="28" font-weight="bold" fill="#0f172a">{{ sym.symbol }}</text>
            <text v-if="sym.caption" x="0" y="-14" text-anchor="middle" font-size="11" font-weight="bold" fill="#334155">{{ sym.caption }}</text>
          </g>

          <!-- Atoms / Functional Groups -->
          <g
            v-for="a in atoms"
            :key="a.id"
            :transform="`translate(${a.x}, ${a.y})`"
            class="atom-node"
            @pointerdown.stop="onAtomDown($event, a)"
          >
            <circle
              v-if="selectedAtomId === a.id"
              r="21"
              fill="rgba(15, 118, 110, 0.14)"
              stroke="#0f766e"
              stroke-width="1.5"
              data-editor-only="true"
            />
            <circle
              v-if="!a.hideLabel"
              :r="a.label.length > 3 ? 21 : a.label.length > 2 ? 17 : 13"
              fill="#ffffff"
            />
            <text
              v-if="!a.hideLabel"
              x="0"
              y="5"
              text-anchor="middle"
              :font-size="a.label.length > 3 ? 13 : 16"
              font-weight="bold"
              font-family="Arial, sans-serif"
              :fill="atomColor(a.label)"
            >
              {{ a.label }}
            </text>
            <!-- Formal / Partial Charge or Lone Pair -->
            <text
              v-if="a.charge"
              :x="a.hideLabel ? 8 : 14"
              y="-9"
              text-anchor="start"
              font-size="12"
              font-weight="bold"
              fill="#b91c1c"
            >
              {{ a.charge }}
            </text>
          </g>
        </svg>
      </div>

      <div class="text-caption text-medium-emphasis mt-2">
        طريقة الرسم: اختر مركباً جاهزاً أو انقر لوضع ذرة وربطها؛ انقر على أي رابطة لتبديل نوعها (—، =، ≡، ┄)، أو فعّل وضع «حذف» لإزالة أي ذرة/رابطة بنقرة واحدة، كما يمكنك إضافة شحنة (+، −، δ+، ••) للذرة المحددة.
      </div>
    </div>

    <template #actions>
      <v-btn variant="text" color="secondary" class="font-weight-bold" @click="closeDialog">
        إلغاء
      </v-btn>
      <custom-btn
        type="save"
        label="حفظ الصيغة بالأرشيف وإدراجها في السؤال"
        icon="mdi-check-circle"
        color="teal-darken-1"
        variant="flat"
        :loading="saving"
        :disabled="atoms.length === 0 && reactionSymbols.length === 0"
        :click="exportAndAttach"
      />
    </template>
  </custom-dialog>
</template>

<script setup>
import { ref, computed } from 'vue'
import { svgElementToPngBlob, uploadStudioImageToArchive } from '@/utils/mediaArchiveUpload'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  academicContext: { type: Object, default: () => ({}) },
})
const emit = defineEmits(['update:modelValue', 'saved'])

const chemSvgRef = ref(null)
const moleculeTitle = ref('صيغة بنائية كيميائية')
const selectedPreset = ref(null)
const toolMode = ref('draw') // 'draw' | 'delete'
const bondOrder = ref(1)
const activeElement = ref('C')
const atoms = ref([])
const bonds = ref([])
const ringCircles = ref([])
const reactionSymbols = ref([])
const selectedAtomId = ref(null)
const selectedReactionId = ref(null)
const saving = ref(false)
let seq = 1
const draggingObj = ref(null)

const atomPalette = ['C', 'H', 'O', 'N', 'S', 'P', 'Cl', 'Br', 'F', 'OH', 'CH₃', 'CH₂', 'COOH', 'NH₂', 'NO₂', 'CHO', 'CN', 'SO₃H']

const presetMolecules = [
  { text: 'حلقة البنزين (C₆H₆)', value: 'benzene' },
  { text: 'الفينول (C₆H₅OH)', value: 'phenol' },
  { text: 'الطولوين / ميثيل بنزين (C₆H₅CH₃)', value: 'toluene' },
  { text: 'حمض البنزويك (C₆H₅COOH)', value: 'benzoic_acid' },
  { text: 'الأنيلين / أمينو بنزين (C₆H₅NH₂)', value: 'aniline' },
  { text: 'النيتروبنزين (C₆H₅NO₂)', value: 'nitrobenzene' },
  { text: 'حمض الأسيتيك / الإيثانويك (CH₃COOH)', value: 'acetic_acid' },
  { text: 'الإيثانول (CH₃CH₂OH)', value: 'ethanol' },
  { text: 'الأسيتالدهيد / الإيثانال (CH₃CHO)', value: 'acetaldehyde' },
  { text: 'الأسيتون / البروبانون (CH₃COCH₃)', value: 'acetone' },
  { text: 'خلات الإيثيل / إستر (CH₃COOC₂H₅)', value: 'ethyl_acetate' },
  { text: 'الإيثين (H₂C=CH₂)', value: 'ethene' },
  { text: 'الأسيتيلين / الإيثاين (H-C≡C-H)', value: 'acetylene' },
  { text: 'حمض الكبريتيك البنائي (H₂SO₄)', value: 'h2so4' },
  { text: 'حلقة الجلوكوز السداسية (C₆H₁₂O₆)', value: 'glucose_ring' },
]

const atomById = (id) => atoms.value.find((a) => a.id === id)
const selectedAtom = computed(() => atomById(selectedAtomId.value) || null)

function selectElementTool(el) {
  activeElement.value = el
  toolMode.value = 'draw'
}

function atomColor(lbl) {
  if (lbl.startsWith('O')) return '#b91c1c'
  if (lbl.startsWith('N')) return '#1d4ed8'
  if (lbl === 'Cl' || lbl === 'Br' || lbl === 'F') return '#047857'
  if (lbl === 'S' || lbl === 'SO₃H') return '#b45309'
  if (lbl === 'P') return '#7c2d12'
  return '#0f172a'
}

function getBondLines(b) {
  const a1 = atomById(b.from)
  const a2 = atomById(b.to)
  if (!a1 || !a2) return []
  const dx = a2.x - a1.x
  const dy = a2.y - a1.y
  const len = Math.hypot(dx, dy) || 1
  const nx = -dy / len
  const ny = dx / len
  if (b.order === 1 || b.order === 4) return [{ x1: a1.x, y1: a1.y, x2: a2.x, y2: a2.y }]
  if (b.order === 2) {
    const off = 3.2
    return [
      { x1: a1.x + nx * off, y1: a1.y + ny * off, x2: a2.x + nx * off, y2: a2.y + ny * off },
      { x1: a1.x - nx * off, y1: a1.y - ny * off, x2: a2.x - nx * off, y2: a2.y - ny * off },
    ]
  }
  const off = 5
  return [
    { x1: a1.x, y1: a1.y, x2: a2.x, y2: a2.y },
    { x1: a1.x + nx * off, y1: a1.y + ny * off, x2: a2.x + nx * off, y2: a2.y + ny * off },
    { x1: a1.x - nx * off, y1: a1.y - ny * off, x2: a2.x - nx * off, y2: a2.y - ny * off },
  ]
}

function stampRing(sides = 6, aromatic = false, cx = 350, cy = 210, radius = 64) {
  const ids = []
  for (let i = 0; i < sides; i++) {
    const angle = (Math.PI * 2 * i) / sides - Math.PI / 2
    const id = seq++
    atoms.value.push({
      id,
      label: 'C',
      hideLabel: true,
      charge: '',
      x: Math.round(cx + Math.cos(angle) * radius),
      y: Math.round(cy + Math.sin(angle) * radius),
    })
    ids.push(id)
  }
  for (let i = 0; i < sides; i++) {
    bonds.value.push({
      id: seq++,
      from: ids[i],
      to: ids[(i + 1) % sides],
      order: aromatic && i % 2 === 0 ? 2 : 1,
    })
  }
  if (aromatic) {
    ringCircles.value.push({ id: seq++, cx, cy, r: Math.round(radius * 0.56) })
  }
  return ids
}

function addReactionSymbol(symbol, caption = '') {
  const id = seq++
  reactionSymbols.value.push({
    id,
    symbol,
    caption,
    x: 350 + (reactionSymbols.value.length % 3) * 40,
    y: 200,
  })
  selectedReactionId.value = id
  selectedAtomId.value = null
}

function applySubstitutedBenzene(title, subLabel) {
  moleculeTitle.value = title
  const ids = stampRing(6, true, 350, 225, 68)
  const subId = seq++
  atoms.value.push({ id: subId, label: subLabel, hideLabel: false, charge: '', x: 350, y: 98 })
  bonds.value.push({ id: seq++, from: ids[0], to: subId, order: 1 })
}

function applyMoleculePreset(key) {
  if (!key) return
  clearAll()
  if (key === 'benzene') {
    moleculeTitle.value = 'حلقة البنزين (C₆H₆)'
    stampRing(6, true, 350, 200, 74)
  } else if (key === 'phenol') {
    applySubstitutedBenzene('الفينول (C₆H₅OH)', 'OH')
  } else if (key === 'toluene') {
    applySubstitutedBenzene('الطولوين (C₆H₅CH₃)', 'CH₃')
  } else if (key === 'benzoic_acid') {
    applySubstitutedBenzene('حمض البنزويك (C₆H₅COOH)', 'COOH')
  } else if (key === 'aniline') {
    applySubstitutedBenzene('الأنيلين (C₆H₅NH₂)', 'NH₂')
  } else if (key === 'nitrobenzene') {
    applySubstitutedBenzene('النيتروبنزين (C₆H₅NO₂)', 'NO₂')
  } else if (key === 'acetic_acid') {
    moleculeTitle.value = 'حمض الأسيتيك (CH₃COOH)'
    const a1 = { id: seq++, label: 'CH₃', x: 240, y: 215, charge: '' }
    const a2 = { id: seq++, label: 'C', x: 340, y: 215, charge: '' }
    const a3 = { id: seq++, label: 'O', x: 340, y: 120, charge: '' }
    const a4 = { id: seq++, label: 'OH', x: 440, y: 215, charge: '' }
    atoms.value.push(a1, a2, a3, a4)
    bonds.value.push(
      { id: seq++, from: a1.id, to: a2.id, order: 1 },
      { id: seq++, from: a2.id, to: a3.id, order: 2 },
      { id: seq++, from: a2.id, to: a4.id, order: 1 }
    )
  } else if (key === 'ethanol') {
    moleculeTitle.value = 'الإيثانول (CH₃CH₂OH)'
    const a1 = { id: seq++, label: 'CH₃', x: 220, y: 220, charge: '' }
    const a2 = { id: seq++, label: 'CH₂', x: 340, y: 175, charge: '' }
    const a3 = { id: seq++, label: 'OH', x: 460, y: 220, charge: '' }
    atoms.value.push(a1, a2, a3)
    bonds.value.push(
      { id: seq++, from: a1.id, to: a2.id, order: 1 },
      { id: seq++, from: a2.id, to: a3.id, order: 1 }
    )
  } else if (key === 'acetaldehyde') {
    moleculeTitle.value = 'الأسيتالدهيد / الإيثانال (CH₃CHO)'
    const a1 = { id: seq++, label: 'CH₃', x: 240, y: 225, charge: '' }
    const a2 = { id: seq++, label: 'C', x: 350, y: 225, charge: '' }
    const a3 = { id: seq++, label: 'O', x: 350, y: 130, charge: '' }
    const a4 = { id: seq++, label: 'H', x: 445, y: 225, charge: '' }
    atoms.value.push(a1, a2, a3, a4)
    bonds.value.push(
      { id: seq++, from: a1.id, to: a2.id, order: 1 },
      { id: seq++, from: a2.id, to: a3.id, order: 2 },
      { id: seq++, from: a2.id, to: a4.id, order: 1 }
    )
  } else if (key === 'acetone') {
    moleculeTitle.value = 'الأسيتون (CH₃COCH₃)'
    const a1 = { id: seq++, label: 'CH₃', x: 235, y: 245, charge: '' }
    const a2 = { id: seq++, label: 'C', x: 350, y: 205, charge: '' }
    const a3 = { id: seq++, label: 'O', x: 350, y: 115, charge: '' }
    const a4 = { id: seq++, label: 'CH₃', x: 465, y: 245, charge: '' }
    atoms.value.push(a1, a2, a3, a4)
    bonds.value.push(
      { id: seq++, from: a1.id, to: a2.id, order: 1 },
      { id: seq++, from: a2.id, to: a3.id, order: 2 },
      { id: seq++, from: a2.id, to: a4.id, order: 1 }
    )
  } else if (key === 'ethyl_acetate') {
    moleculeTitle.value = 'خلات الإيثيل (CH₃COOC₂H₅)'
    const a1 = { id: seq++, label: 'CH₃', x: 165, y: 225, charge: '' }
    const a2 = { id: seq++, label: 'C', x: 265, y: 225, charge: '' }
    const a3 = { id: seq++, label: 'O', x: 265, y: 130, charge: '' }
    const a4 = { id: seq++, label: 'O', x: 365, y: 225, charge: '' }
    const a5 = { id: seq++, label: 'CH₂', x: 460, y: 185, charge: '' }
    const a6 = { id: seq++, label: 'CH₃', x: 555, y: 225, charge: '' }
    atoms.value.push(a1, a2, a3, a4, a5, a6)
    bonds.value.push(
      { id: seq++, from: a1.id, to: a2.id, order: 1 },
      { id: seq++, from: a2.id, to: a3.id, order: 2 },
      { id: seq++, from: a2.id, to: a4.id, order: 1 },
      { id: seq++, from: a4.id, to: a5.id, order: 1 },
      { id: seq++, from: a5.id, to: a6.id, order: 1 }
    )
  } else if (key === 'ethene') {
    moleculeTitle.value = 'الإيثين (H₂C=CH₂)'
    const c1 = { id: seq++, label: 'C', x: 295, y: 200, charge: '' }
    const c2 = { id: seq++, label: 'C', x: 405, y: 200, charge: '' }
    const h1 = { id: seq++, label: 'H', x: 225, y: 140, charge: '' }
    const h2 = { id: seq++, label: 'H', x: 225, y: 260, charge: '' }
    const h3 = { id: seq++, label: 'H', x: 475, y: 140, charge: '' }
    const h4 = { id: seq++, label: 'H', x: 475, y: 260, charge: '' }
    atoms.value.push(c1, c2, h1, h2, h3, h4)
    bonds.value.push(
      { id: seq++, from: c1.id, to: c2.id, order: 2 },
      { id: seq++, from: c1.id, to: h1.id, order: 1 },
      { id: seq++, from: c1.id, to: h2.id, order: 1 },
      { id: seq++, from: c2.id, to: h3.id, order: 1 },
      { id: seq++, from: c2.id, to: h4.id, order: 1 }
    )
  } else if (key === 'acetylene') {
    moleculeTitle.value = 'الأسيتيلين (H-C≡C-H)'
    const a1 = { id: seq++, label: 'H', x: 200, y: 200, charge: '' }
    const a2 = { id: seq++, label: 'C', x: 295, y: 200, charge: '' }
    const a3 = { id: seq++, label: 'C', x: 405, y: 200, charge: '' }
    const a4 = { id: seq++, label: 'H', x: 500, y: 200, charge: '' }
    atoms.value.push(a1, a2, a3, a4)
    bonds.value.push(
      { id: seq++, from: a1.id, to: a2.id, order: 1 },
      { id: seq++, from: a2.id, to: a3.id, order: 3 },
      { id: seq++, from: a3.id, to: a4.id, order: 1 }
    )
  } else if (key === 'h2so4') {
    moleculeTitle.value = 'حمض الكبريتيك البنائي (H₂SO₄)'
    const s = { id: seq++, label: 'S', x: 350, y: 200, charge: '' }
    const oTop = { id: seq++, label: 'O', x: 350, y: 105, charge: '' }
    const oBot = { id: seq++, label: 'O', x: 350, y: 295, charge: '' }
    const oLeft = { id: seq++, label: 'O', x: 250, y: 200, charge: '' }
    const oRight = { id: seq++, label: 'O', x: 450, y: 200, charge: '' }
    const hLeft = { id: seq++, label: 'H', x: 170, y: 200, charge: '' }
    const hRight = { id: seq++, label: 'H', x: 530, y: 200, charge: '' }
    atoms.value.push(s, oTop, oBot, oLeft, oRight, hLeft, hRight)
    bonds.value.push(
      { id: seq++, from: s.id, to: oTop.id, order: 2 },
      { id: seq++, from: s.id, to: oBot.id, order: 2 },
      { id: seq++, from: s.id, to: oLeft.id, order: 1 },
      { id: seq++, from: s.id, to: oRight.id, order: 1 },
      { id: seq++, from: oLeft.id, to: hLeft.id, order: 1 },
      { id: seq++, from: oRight.id, to: hRight.id, order: 1 }
    )
  } else if (key === 'glucose_ring') {
    moleculeTitle.value = 'حلقة الجلوكوز السداسية (C₆H₁₂O₆)'
    const ids = stampRing(6, false, 350, 215, 74)
    // Make top-right vertex Oxygen (pyranose ring)
    const oAtom = atomById(ids[1])
    if (oAtom) {
      oAtom.label = 'O'
      oAtom.hideLabel = false
    }
    const ch2oh = { id: seq++, label: 'CH₂OH', hideLabel: false, charge: '', x: 350, y: 80 }
    const oh1 = { id: seq++, label: 'OH', hideLabel: false, charge: '', x: 475, y: 255 }
    const oh2 = { id: seq++, label: 'OH', hideLabel: false, charge: '', x: 350, y: 345 }
    const oh3 = { id: seq++, label: 'OH', hideLabel: false, charge: '', x: 220, y: 255 }
    atoms.value.push(ch2oh, oh1, oh2, oh3)
    bonds.value.push(
      { id: seq++, from: ids[0], to: ch2oh.id, order: 1 },
      { id: seq++, from: ids[2], to: oh1.id, order: 1 },
      { id: seq++, from: ids[3], to: oh2.id, order: 1 },
      { id: seq++, from: ids[4], to: oh3.id, order: 1 }
    )
  }
}

function getSvgPt(evt) {
  const svg = chemSvgRef.value
  const pt = svg.createSVGPoint()
  pt.x = evt.clientX
  pt.y = evt.clientY
  return pt.matrixTransform(svg.getScreenCTM().inverse())
}

function onCanvasClick(evt) {
  if (toolMode.value === 'delete') return
  const p = getSvgPt(evt)
  const newAtom = {
    id: seq++,
    label: activeElement.value,
    hideLabel: false,
    charge: '',
    x: Math.round(p.x / 6) * 6,
    y: Math.round(p.y / 6) * 6,
  }
  atoms.value.push(newAtom)
  if (selectedAtomId.value) {
    bonds.value.push({ id: seq++, from: selectedAtomId.value, to: newAtom.id, order: bondOrder.value })
  }
  selectedAtomId.value = newAtom.id
  selectedReactionId.value = null
}

function onAtomDown(evt, atom) {
  if (toolMode.value === 'delete') {
    atoms.value = atoms.value.filter((a) => a.id !== atom.id)
    bonds.value = bonds.value.filter((b) => b.from !== atom.id && b.to !== atom.id)
    if (selectedAtomId.value === atom.id) selectedAtomId.value = null
    return
  }
  if (selectedAtomId.value && selectedAtomId.value !== atom.id) {
    const exists = bonds.value.find(
      (b) => (b.from === selectedAtomId.value && b.to === atom.id) || (b.from === atom.id && b.to === selectedAtomId.value)
    )
    if (!exists) {
      bonds.value.push({ id: seq++, from: selectedAtomId.value, to: atom.id, order: bondOrder.value })
    }
  }
  selectedAtomId.value = atom.id
  selectedReactionId.value = null
  const p = getSvgPt(evt)
  draggingObj.value = { target: atom, dx: p.x - atom.x, dy: p.y - atom.y }
}

function onReactionDown(evt, sym) {
  if (toolMode.value === 'delete') {
    reactionSymbols.value = reactionSymbols.value.filter((s) => s.id !== sym.id)
    if (selectedReactionId.value === sym.id) selectedReactionId.value = null
    return
  }
  selectedReactionId.value = sym.id
  selectedAtomId.value = null
  const p = getSvgPt(evt)
  draggingObj.value = { target: sym, dx: p.x - sym.x, dy: p.y - sym.y }
}

function onBondClick(b) {
  if (toolMode.value === 'delete') {
    bonds.value = bonds.value.filter((item) => item.id !== b.id)
    return
  }
  b.order = (b.order % 4) + 1
}

function onPointerMove(evt) {
  if (!draggingObj.value) return
  const p = getSvgPt(evt)
  draggingObj.value.target.x = Math.round((p.x - draggingObj.value.dx) / 6) * 6
  draggingObj.value.target.y = Math.round((p.y - draggingObj.value.dy) / 6) * 6
}

function onPointerUp() {
  draggingObj.value = null
}

function undoLast() {
  const removed = atoms.value.pop()
  if (removed) {
    bonds.value = bonds.value.filter((b) => b.from !== removed.id && b.to !== removed.id)
    if (selectedAtomId.value === removed.id) selectedAtomId.value = null
  }
}

function clearAll() {
  atoms.value = []
  bonds.value = []
  ringCircles.value = []
  reactionSymbols.value = []
  selectedAtomId.value = null
  selectedReactionId.value = null
}

async function exportAndAttach() {
  if (!chemSvgRef.value || (atoms.value.length === 0 && reactionSymbols.value.length === 0)) return
  saving.value = true
  try {
    selectedAtomId.value = null
    selectedReactionId.value = null
    const blob = await svgElementToPngBlob(chemSvgRef.value, 1400, 800)
    const asset = await uploadStudioImageToArchive({
      blob,
      filename: `chem_${Date.now()}.png`,
      title: moleculeTitle.value.trim() || 'صيغة كيميائية 2D',
      assetType: 'chem_structure',
      tags: 'كيمياء, صيغة بنائية',
      sourceMetadata: { studio: 'chem_2d', atoms: atoms.value, bonds: bonds.value, reactionSymbols: reactionSymbols.value },
      academicContext: props.academicContext,
    })
    emit('saved', asset)
    closeDialog()
  } finally {
    saving.value = false
  }
}

const closeDialog = () => emit('update:modelValue', false)
</script>

<style scoped>
.bg-surface-soft {
  background: rgba(var(--v-theme-on-surface), 0.025);
}
.canvas-shell {
  background: #ffffff;
}
.chem-svg-canvas {
  width: 100%;
  height: 365px;
  display: block;
  cursor: crosshair;
  user-select: none;
}
.cursor-delete {
  cursor: not-allowed;
}
.atom-node {
  cursor: grab;
}
.bond-group {
  cursor: pointer;
}
</style>
