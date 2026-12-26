<template>
  <custom-dialog
    :model-value="modelValue"
    @update:model-value="$emit('update:modelValue', $event)"
    title="استوديو الصيغ البنائية والتفاعلات 2D (100% Offline)"
    width="min(1120px, 95vw)"
    height="90vh"
  >
    <div>
      <v-alert v-if="actionError" type="error" variant="tonal" density="compact" rounded="lg" class="mb-2 text-caption">
        {{ actionError }}
      </v-alert>

      <!-- Top Bar: Title + Preset Molecules + Mode Toggle + Undo/Clear -->
      <v-row dense class="align-center mb-2">
        <v-col cols="12" sm="4">
          <custom-text-field v-model="moleculeTitle" label="اسم المركب / التفاعل" :max-length="100" :counter="100" :rules="[$required, $max_length(100)]" />
        </v-col>
        <auto-list
          v-model="selectedPreset"
          name="LocalTextOption"
          :objects="presetMolecules"
          label="مركبات جاهزة"
          cols="4"
          :add="false"
          @update:model-value="applyMoleculePreset"
        />
        <v-col cols="12" sm="4" class="d-flex align-center justify-end ga-1 flex-wrap">
          <v-btn-toggle v-model="toolMode" mandatory density="compact" color="primary" variant="outlined" rounded="lg">
            <v-btn value="draw" size="small" prepend-icon="mdi-pencil">رسم</v-btn>
            <v-btn value="move" size="small" prepend-icon="mdi-cursor-move">تحريك</v-btn>
            <v-btn value="delete" size="small" color="error" prepend-icon="mdi-eraser-variant">حذف</v-btn>
          </v-btn-toggle>
          <v-btn size="small" variant="tonal" color="primary" icon="mdi-undo" title="تراجع" :disabled="history.length === 0" @click="undoLast" />
          <v-btn size="small" variant="text" color="error" @click="clearAll">مسح</v-btn>
        </v-col>
      </v-row>

      <!-- Tools Strip Row 1: Bonds + Rings + Arrows + Display Toggles -->
      <div class="d-flex flex-wrap align-center ga-2 mb-2 pa-2 rounded-xl border bg-surface-soft">
        <v-btn-toggle v-model="bondOrder" mandatory density="compact" color="primary" variant="outlined" rounded="lg" @update:model-value="toolMode = 'draw'">
          <v-btn :value="1" size="small">أحادية —</v-btn>
          <v-btn :value="2" size="small">ثنائية =</v-btn>
          <v-btn :value="3" size="small">ثلاثية ≡</v-btn>
          <v-btn :value="4" size="small">منقطة ┄</v-btn>
        </v-btn-toggle>

        <v-divider vertical class="mx-1" />

        <div class="d-flex align-center flex-wrap ga-1">
          <v-btn size="small" color="indigo" variant="tonal" rounded="lg" @click="stampRing(6, true)">+ بنزين</v-btn>
          <v-btn size="small" color="indigo" variant="tonal" rounded="lg" @click="stampRing(6, false)">+ هكسان</v-btn>
          <v-btn size="small" color="indigo" variant="tonal" rounded="lg" @click="stampRing(5, false)">+ بنتان</v-btn>
        </div>

        <v-divider vertical class="mx-1" />

        <div class="d-flex align-center ga-1">
          <span class="text-caption font-weight-bold text-medium-emphasis">سهم:</span>
          <v-btn size="small" color="secondary" variant="tonal" rounded="lg" @click="addReactionSymbol('→', 'Δ')">→</v-btn>
          <v-btn size="small" color="secondary" variant="tonal" rounded="lg" @click="addReactionSymbol('⇌', '')">⇌</v-btn>
          <v-btn size="small" color="secondary" variant="tonal" rounded="lg" @click="addReactionSymbol('+', '')">+</v-btn>
        </div>

        <v-spacer />

        <v-checkbox v-model="showTitleHeader" label="إظهار الاسم" density="compact" color="primary" hide-details />
        <v-btn-toggle v-model="renderStyle" mandatory density="compact" color="primary" variant="outlined" rounded="lg">
          <v-btn value="color" size="x-small">ملوّن</v-btn>
          <v-btn value="bw" size="x-small">أبيض/أسود</v-btn>
        </v-btn-toggle>
      </div>

      <!-- Tools Strip Row 2: Atom Palette + Selected Atom/Arrow Inspector -->
      <div class="d-flex flex-wrap align-center ga-1 mb-2 pa-2 rounded-xl border bg-surface-soft">
        <span class="text-caption font-weight-bold text-medium-emphasis me-1">الذرة / المجموعة:</span>
        <v-btn
          v-for="el in atomPalette"
          :key="el"
          size="x-small"
          :color="activeElement === el && toolMode === 'draw' ? 'teal-darken-1' : 'secondary'"
          :variant="activeElement === el && toolMode === 'draw' ? 'flat' : 'tonal'"
          class="font-mono"
          @click="selectElementTool(el)"
        >
          {{ el }}
        </v-btn>
      </div>

      <!-- Selected Atom Charge OR Selected Reaction Arrow Condition Inspector -->
      <div v-if="selectedAtom || selectedReaction" class="d-flex flex-wrap align-center ga-2 mb-2 px-3 py-2 rounded-lg border bg-surface-soft">
        <template v-if="selectedAtom">
          <span class="text-caption font-weight-bold text-teal-darken-2">الذرة المحددة ({{ selectedAtom.label }}):</span>
          <v-btn
            v-for="ch in ['', '+', '−', '2+', '2−', 'δ+', 'δ−', '••']"
            :key="ch || 'none'"
            size="x-small"
            :variant="selectedAtom.charge === ch ? 'flat' : 'tonal'"
            :color="selectedAtom.charge === ch ? 'teal-darken-1' : 'secondary'"
            @click="pushHistory(); selectedAtom.charge = ch"
          >
            {{ ch || 'بدون شحنة' }}
          </v-btn>
        </template>
        <template v-else-if="selectedReaction">
          <span class="text-caption font-weight-bold text-primary">تعديل السهم ({{ selectedReaction.symbol }}):</span>
          <v-text-field v-model="selectedReaction.caption" density="compact" variant="outlined" hide-details label="شروط التفاعل فوق السهم (مثال: Ni / Δ)" style="max-width: 280px;" />
          <v-btn size="small" color="error" variant="tonal" rounded="lg" prepend-icon="mdi-delete-outline" @click="deleteSelectedReaction">حذف السهم</v-btn>
        </template>
      </div>

      <!-- Interactive 2D Molecular Canvas -->
      <div class="canvas-shell rounded-xl border overflow-hidden">
        <svg
          ref="chemSvgRef"
          :viewBox="`0 0 700 ${totalSvgH}`"
          :class="['chem-svg-canvas', toolMode === 'delete' ? 'cursor-delete' : toolMode === 'move' ? 'cursor-move' : '']"
          @pointerdown.self="onCanvasClick"
          @pointermove="onPointerMove"
          @pointerup="onPointerUp"
          @pointerleave="onPointerUp"
        >
          <rect width="700" :height="totalSvgH" fill="#ffffff" pointer-events="none" />

          <!-- Optional Exported Title Header -->
          <g v-if="showTitleHeader && moleculeTitle.trim()" pointer-events="none">
            <rect x="0" y="0" width="700" height="38" fill="#f8fafc" />
            <line x1="20" y1="38" x2="680" y2="38" stroke="#e2e8f0" stroke-width="1.2" />
            <text x="350" y="24" text-anchor="middle" font-family="Tajawal, Arial, sans-serif" font-size="14" font-weight="700" fill="#0f172a">
              {{ moleculeTitle.trim() }}
            </text>
          </g>

          <g :transform="`translate(0, ${headerOffset})`">
            <!-- Bonds -->
            <g v-for="b in bonds" :key="b.id" class="bond-group" @click.stop="onBondClick(b)">
              <line
                v-for="(seg, idx) in getBondLines(b)"
                :key="idx"
                :x1="seg.x1" :y1="seg.y1" :x2="seg.x2" :y2="seg.y2"
                stroke="#0f172a" stroke-width="2.6" stroke-linecap="round"
                :stroke-dasharray="b.order === 4 ? '6 4' : undefined"
              />
              <line :x1="atomById(b.from)?.x || 0" :y1="atomById(b.from)?.y || 0" :x2="atomById(b.to)?.x || 0" :y2="atomById(b.to)?.y || 0" stroke="transparent" stroke-width="12" data-editor-only="true" />
            </g>

            <!-- Clean Solid Aromatic Rings (NO double bonds overlap!) -->
            <circle
              v-for="rc in ringCircles"
              :key="rc.id"
              :cx="getRingCenter(rc).cx"
              :cy="getRingCenter(rc).cy"
              :r="rc.r"
              fill="none"
              stroke="#0f172a"
              stroke-width="2.2"
            />

            <!-- Reaction Symbols (Arrows / Conditions) -->
            <g v-for="sym in reactionSymbols" :key="sym.id" :transform="`translate(${sym.x}, ${sym.y})`" class="atom-node" @pointerdown.stop="onReactionDown($event, sym)">
              <rect v-if="selectedReactionId === sym.id" x="-38" y="-28" width="76" height="48" rx="6" fill="rgba(79,70,229,0.08)" stroke="#4f46e5" stroke-dasharray="3 2" data-editor-only="true" />
              <text x="0" y="6" text-anchor="middle" font-size="28" font-weight="bold" fill="#0f172a">{{ sym.symbol }}</text>
              <text v-if="sym.caption" x="0" y="-14" text-anchor="middle" font-family="Tajawal, Arial, sans-serif" font-size="11" font-weight="bold" fill="#334155">{{ sym.caption }}</text>
            </g>

            <!-- Atoms / Functional Groups -->
            <g v-for="a in atoms" :key="a.id" :transform="`translate(${a.x}, ${a.y})`" class="atom-node" @pointerdown.stop="onAtomDown($event, a)">
              <!-- Hitbox so hidden-label ring carbons are always clickable, draggable & deletable -->
              <circle r="15" fill="transparent" data-editor-only="true" />
              <circle v-if="selectedAtomId === a.id" r="21" fill="rgba(15,118,110,0.14)" stroke="#0f766e" stroke-width="1.5" data-editor-only="true" />
              <circle v-if="!a.hideLabel" :r="a.label.length > 3 ? 21 : a.label.length > 2 ? 17 : 13" fill="#ffffff" />
              <text v-if="!a.hideLabel" x="0" y="5" text-anchor="middle" :font-size="a.label.length > 3 ? 12.5 : 16" font-weight="bold" font-family="Arial, sans-serif" :fill="atomColor(a.label)">
                {{ a.label }}
              </text>
              <text v-if="a.charge" :x="a.hideLabel ? 8 : 15" y="-9" text-anchor="start" font-size="12" font-weight="bold" :fill="renderStyle === 'bw' ? '#0f172a' : '#b91c1c'">
                {{ a.charge }}
              </text>
            </g>
          </g>
        </svg>
      </div>

      <div class="text-caption text-medium-emphasis mt-2">
        اختر مركباً جاهزاً أو ارسم بالنقر؛ استخدم «تحريك» لنقل الذرات بدون إنشاء روابط، أو انقر على أي رابطة لتبديل نوعها (—، =، ≡، ┄)، أو على أي سهم لتعديل شروطه.
      </div>
    </div>

    <template #actions>
      <v-btn variant="text" color="secondary" class="font-weight-bold" @click="closeDialog">إلغاء</v-btn>
      <custom-btn
        type="save"
        label="حفظ الصيغة بالأرشيف وإدراجها"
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
import {
  CHEM_ATOM_PALETTE,
  CHEM_PRESET_OPTIONS,
  getAtomColor,
  buildRingGeometry,
  buildMoleculePreset,
} from '@/utils/chem2dPresets'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  academicContext: { type: Object, default: () => ({}) },
})
const emit = defineEmits(['update:modelValue', 'saved'])

const chemSvgRef = ref(null)
const moleculeTitle = ref('صيغة بنائية كيميائية')
const selectedPreset = ref(null)
const toolMode = ref('draw') // 'draw' | 'move' | 'delete'
const bondOrder = ref(1)
const activeElement = ref('C')
const renderStyle = ref('color')
const showTitleHeader = ref(true)
const atoms = ref([])
const bonds = ref([])
const ringCircles = ref([])
const reactionSymbols = ref([])
const selectedAtomId = ref(null)
const selectedReactionId = ref(null)
const saving = ref(false)
const actionError = ref('')
const history = ref([])
let seq = 1
const nextId = () => seq++
const draggingObj = ref(null)

const atomPalette = CHEM_ATOM_PALETTE
const presetMolecules = CHEM_PRESET_OPTIONS
const headerOffset = computed(() => (showTitleHeader.value && moleculeTitle.value.trim() ? 38 : 0))
const totalSvgH = computed(() => 400 + headerOffset.value)

const atomById = (id) => atoms.value.find((a) => a.id === id)
const selectedAtom = computed(() => atomById(selectedAtomId.value) || null)
const selectedReaction = computed(() => reactionSymbols.value.find((s) => s.id === selectedReactionId.value) || null)
const atomColor = (lbl) => getAtomColor(lbl, renderStyle.value === 'bw')

function pushHistory() {
  history.value.push(JSON.stringify({
    atoms: atoms.value, bonds: bonds.value, ringCircles: ringCircles.value, reactionSymbols: reactionSymbols.value,
  }))
  if (history.value.length > 25) history.value.shift()
}

function undoLast() {
  const snap = history.value.pop()
  if (!snap) return
  const parsed = JSON.parse(snap)
  atoms.value = parsed.atoms
  bonds.value = parsed.bonds
  ringCircles.value = parsed.ringCircles
  reactionSymbols.value = parsed.reactionSymbols
  selectedAtomId.value = null
  selectedReactionId.value = null
}

function selectElementTool(el) { activeElement.value = el; toolMode.value = 'draw' }

function getRingCenter(rc) {
  if (!rc.atomIds?.length) return { cx: rc.cx, cy: rc.cy }
  const alive = rc.atomIds.map(atomById).filter(Boolean)
  if (alive.length < 3) return { cx: rc.cx, cy: rc.cy }
  return {
    cx: alive.reduce((s, a) => s + a.x, 0) / alive.length,
    cy: alive.reduce((s, a) => s + a.y, 0) / alive.length,
  }
}

function getBondLines(b) {
  const a1 = atomById(b.from), a2 = atomById(b.to)
  if (!a1 || !a2) return []
  const dx = a2.x - a1.x, dy = a2.y - a1.y
  const len = Math.hypot(dx, dy) || 1
  const nx = -dy / len, ny = dx / len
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

function stampRing(sides = 6, aromatic = false) {
  pushHistory()
  const r = buildRingGeometry(sides, { aromatic, cx: 350, cy: 205, radius: 68, nextId })
  atoms.value.push(...r.atoms)
  bonds.value.push(...r.bonds)
  ringCircles.value.push(...r.ringCircles)
}

function addReactionSymbol(symbol, caption = '') {
  pushHistory()
  const id = nextId()
  reactionSymbols.value.push({ id, symbol, caption, x: 350 + (reactionSymbols.value.length % 3) * 40, y: 200 })
  selectedReactionId.value = id
  selectedAtomId.value = null
}

function deleteSelectedReaction() {
  if (!selectedReactionId.value) return
  pushHistory()
  reactionSymbols.value = reactionSymbols.value.filter((s) => s.id !== selectedReactionId.value)
  selectedReactionId.value = null
}

function applyMoleculePreset(key) {
  const data = buildMoleculePreset(key, nextId)
  if (!data) return
  pushHistory()
  moleculeTitle.value = data.title
  atoms.value = data.atoms
  bonds.value = data.bonds
  ringCircles.value = data.ringCircles
  reactionSymbols.value = []
  selectedAtomId.value = null
  selectedReactionId.value = null
  actionError.value = ''
}

function getSvgPt(evt) {
  const pt = chemSvgRef.value.createSVGPoint()
  pt.x = evt.clientX; pt.y = evt.clientY
  const res = pt.matrixTransform(chemSvgRef.value.getScreenCTM().inverse())
  return { x: res.x, y: res.y - headerOffset.value }
}

function onCanvasClick(evt) {
  if (toolMode.value !== 'draw') { selectedAtomId.value = null; selectedReactionId.value = null; return }
  pushHistory()
  const p = getSvgPt(evt)
  const newAtom = { id: nextId(), label: activeElement.value, hideLabel: false, charge: '', x: Math.round(p.x / 6) * 6, y: Math.round(p.y / 6) * 6 }
  atoms.value.push(newAtom)
  if (selectedAtomId.value) bonds.value.push({ id: nextId(), from: selectedAtomId.value, to: newAtom.id, order: bondOrder.value })
  selectedAtomId.value = newAtom.id
  selectedReactionId.value = null
}

function onAtomDown(evt, atom) {
  if (toolMode.value === 'delete') {
    pushHistory()
    atoms.value = atoms.value.filter((a) => a.id !== atom.id)
    bonds.value = bonds.value.filter((b) => b.from !== atom.id && b.to !== atom.id)
    // Prevent orphaned aromatic ring circles when any vertex atom is deleted
    ringCircles.value = ringCircles.value.filter((rc) => !rc.atomIds?.includes(atom.id))
    if (selectedAtomId.value === atom.id) selectedAtomId.value = null
    return
  }
  if (toolMode.value === 'draw' && selectedAtomId.value && selectedAtomId.value !== atom.id) {
    const exists = bonds.value.some((b) => (b.from === selectedAtomId.value && b.to === atom.id) || (b.from === atom.id && b.to === selectedAtomId.value))
    if (!exists) { pushHistory(); bonds.value.push({ id: nextId(), from: selectedAtomId.value, to: atom.id, order: bondOrder.value }) }
  }
  selectedAtomId.value = atom.id
  selectedReactionId.value = null
  const p = getSvgPt(evt)
  draggingObj.value = { target: atom, dx: p.x - atom.x, dy: p.y - atom.y, snapshot: JSON.stringify({ atoms: atoms.value, bonds: bonds.value, ringCircles: ringCircles.value, reactionSymbols: reactionSymbols.value }), moved: false }
}

function onReactionDown(evt, sym) {
  if (toolMode.value === 'delete') {
    pushHistory()
    reactionSymbols.value = reactionSymbols.value.filter((s) => s.id !== sym.id)
    if (selectedReactionId.value === sym.id) selectedReactionId.value = null
    return
  }
  selectedReactionId.value = sym.id
  selectedAtomId.value = null
  const p = getSvgPt(evt)
  draggingObj.value = { target: sym, dx: p.x - sym.x, dy: p.y - sym.y, snapshot: JSON.stringify({ atoms: atoms.value, bonds: bonds.value, ringCircles: ringCircles.value, reactionSymbols: reactionSymbols.value }), moved: false }
}

function onBondClick(b) {
  if (toolMode.value === 'move') return
  pushHistory()
  if (toolMode.value === 'delete') bonds.value = bonds.value.filter((item) => item.id !== b.id)
  else b.order = (b.order % 4) + 1
}

function onPointerMove(evt) {
  if (!draggingObj.value) return
  const p = getSvgPt(evt)
  const nx = Math.round((p.x - draggingObj.value.dx) / 6) * 6
  const ny = Math.round((p.y - draggingObj.value.dy) / 6) * 6
  if (!draggingObj.value.moved && (nx !== draggingObj.value.target.x || ny !== draggingObj.value.target.y)) {
    history.value.push(draggingObj.value.snapshot)
    if (history.value.length > 25) history.value.shift()
    draggingObj.value.moved = true
  }
  draggingObj.value.target.x = nx
  draggingObj.value.target.y = ny
}
const onPointerUp = () => { draggingObj.value = null }

function clearAll() {
  if (atoms.value.length || reactionSymbols.value.length) pushHistory()
  selectedPreset.value = null
  atoms.value = []; bonds.value = []; ringCircles.value = []; reactionSymbols.value = []
  selectedAtomId.value = null; selectedReactionId.value = null
}

async function exportAndAttach() {
  if (!chemSvgRef.value || (atoms.value.length === 0 && reactionSymbols.value.length === 0)) return
  saving.value = true; actionError.value = ''
  try {
    selectedAtomId.value = null; selectedReactionId.value = null
    const blob = await svgElementToPngBlob(chemSvgRef.value, 1400, Math.round(1400 * (totalSvgH.value / 700)))
    const asset = await uploadStudioImageToArchive({
      blob, filename: `chem_${Date.now()}.png`,
      title: moleculeTitle.value.trim() || 'صيغة كيميائية 2D', assetType: 'chem_structure',
      tags: 'كيمياء, صيغة بنائية',
      sourceMetadata: { studio: 'chem_2d', preset: selectedPreset.value, atoms: atoms.value, bonds: bonds.value, reactionSymbols: reactionSymbols.value },
      academicContext: props.academicContext,
    })
    emit('saved', asset); closeDialog()
  } catch (err) {
    actionError.value = err?.response?.data?.message || err?.message || 'تعذر حفظ الصيغة الكيميائية في الأرشيف.'
  } finally { saving.value = false }
}

const closeDialog = () => emit('update:modelValue', false)
</script>

<style scoped>
.bg-surface-soft { background: rgba(var(--v-theme-on-surface), 0.025); }
.canvas-shell { background-color: rgb(var(--v-theme-surface)); background-image: radial-gradient(rgba(var(--v-theme-on-surface), 0.16) 1px, transparent 1px); background-size: 24px 24px; }
.chem-svg-canvas { width: 100%; height: 375px; display: block; cursor: crosshair; user-select: none; }
:global(.v-theme--dark) .chem-svg-canvas { filter: invert(0.89) hue-rotate(180deg); border-radius: 8px; }
.cursor-delete { cursor: not-allowed; }
.cursor-move { cursor: move; }
.atom-node { cursor: grab; }
.bond-group { cursor: pointer; }
.font-mono { font-family: ui-monospace, monospace !important; }
</style>
