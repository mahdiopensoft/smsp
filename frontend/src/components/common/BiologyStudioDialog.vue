<template>
  <custom-dialog
    :model-value="modelValue"
    @update:model-value="$emit('update:modelValue', $event)"
    title="استوديو مادة الأحياء (الرسوم التشريحية ومربع بانيت)"
    width="min(1100px, 95vw)"
    height="90vh"
  >
    <div>
      <v-tabs v-model="activeTab" color="success" density="compact" class="mb-3 border-b">
        <v-tab value="annotator" prepend-icon="mdi-map-marker-plus-outline">الرسوم التشريحية والتأشير</v-tab>
        <v-tab value="punnett" prepend-icon="mdi-grid">مولّد مربع بانيت ورموز الوراثة</v-tab>
      </v-tabs>

      <v-alert v-if="actionError" type="error" variant="tonal" density="compact" rounded="lg" class="mb-2 text-caption">
        {{ actionError }}
      </v-alert>

      <!-- TAB 1: Anatomical Diagram Annotator -->
      <div v-if="activeTab === 'annotator'">
        <v-row dense class="align-center mb-2">
          <v-col cols="12" sm="4">
            <custom-text-field v-model="diagramTitle" label="عنوان الرسم" :max-length="100" :counter="100" :rules="[$required, $max_length(100)]" />
          </v-col>
          <auto-list
            v-model="selectedBioTemplate"
            name="LocalTextOption"
            :objects="bioTemplateOptions"
            label="اختر قالباً تشريحياً"
            cols="5"
            :add="false"
            @update:model-value="applyBioTemplate"
          />
          <v-col cols="12" sm="3" class="d-flex align-center flex-wrap ga-1 justify-end">
            <input ref="fileInputRef" type="file" accept="image/*" class="d-none" @change="onLocalImagePick" />
            <v-btn size="small" color="primary" variant="tonal" rounded="lg" prepend-icon="mdi-upload" @click="$refs.fileInputRef.click()">رفع صورة</v-btn>
            <v-btn size="small" color="teal-darken-1" variant="tonal" rounded="lg" prepend-icon="mdi-image-multiple-outline" @click="showArchivePicker = true">الأرشيف</v-btn>
          </v-col>
        </v-row>

        <!-- Pin & Mask Toolbar -->
        <div v-if="bgDataUrl" class="d-flex align-center flex-wrap ga-2 mb-2 pa-2 rounded-xl border bg-surface-soft">
          <v-btn size="small" color="teal-darken-1" variant="tonal" rounded="lg" prepend-icon="mdi-arrow-top-right-bold-outline" @click="addPin('number')">+ سهم مرقّم</v-btn>
          <v-btn size="small" color="indigo" variant="tonal" rounded="lg" prepend-icon="mdi-alpha-a-circle-outline" @click="addPin('letter')">+ سهم حرفي</v-btn>
          <v-btn size="small" color="warning" variant="tonal" rounded="lg" prepend-icon="mdi-rectangle-outline" @click="addMaskBox">+ إخفاء تسمية</v-btn>
          <v-checkbox v-model="showPartLegend" label="إظهار دليل الأجزاء" density="compact" color="success" hide-details class="ms-1" />
          <v-btn-toggle v-model="renderStyle" mandatory density="compact" color="primary" variant="outlined" rounded="lg">
            <v-btn value="color" size="x-small">ملوّن</v-btn>
            <v-btn value="bw" size="x-small">أبيض / أسود</v-btn>
          </v-btn-toggle>
          <v-spacer />
          <v-btn size="small" color="error" variant="text" prepend-icon="mdi-eraser" :disabled="!annotations.length && !masks.length" @click="clearAnnotations">مسح</v-btn>
        </div>

        <!-- Template Visual Picker Cards (Empty State) -->
        <div v-if="!bgDataUrl" class="rounded-xl pa-4 border">
          <div class="text-subtitle-2 font-weight-bold mb-1">اختر قالباً تشريحياً عالي الدقة أو ارفع صورتك الخاصة</div>
          <div class="text-caption text-medium-emphasis mb-3">جميع القوالب تتضمن أسهماً دقيقة ودليل أجزاء عربي يمكنك إخفاؤه لأسئلة «سمِّ الأجزاء المشار إليها».</div>
          <div class="tpl-grid mb-3">
            <button v-for="item in templateCards" :key="item.value" type="button" class="tpl-card rounded-xl border pa-2 text-center" @click="applyBioTemplate(item.value)">
              <img :src="item.thumb" :alt="item.text" class="tpl-thumb" />
              <div class="text-caption font-weight-bold mt-1">{{ item.text }}</div>
            </button>
          </div>
          <div class="d-flex justify-center flex-wrap ga-2">
            <v-btn color="success" variant="flat" rounded="lg" prepend-icon="mdi-upload" @click="$refs.fileInputRef.click()">رفع صورة من الجهاز</v-btn>
            <v-btn color="teal-darken-1" variant="tonal" rounded="lg" prepend-icon="mdi-image-multiple-outline" @click="showArchivePicker = true">اختيار من الأرشيف</v-btn>
          </div>
        </div>

        <!-- Interactive SVG Stage -->
        <template v-else>
          <div class="bio-stage-wrap rounded-xl border overflow-hidden">
            <svg
              ref="bioSvgRef"
              :viewBox="`0 0 ${canvasW} ${totalSvgHeight}`"
              class="bio-svg-canvas"
              :class="{ 'is-bw': renderStyle === 'bw' }"
              @pointermove="onPointerMove"
              @pointerup="onPointerUp"
              @pointerdown.self="selectedId = null"
            >
              <defs>
                <marker id="bioArrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
                  <path d="M 0 1 L 10 5 L 0 9 z" fill="#0f172a" />
                </marker>
                <filter id="bioGrayscale"><feColorMatrix type="saturate" values="0" /></filter>
              </defs>

              <rect :width="canvasW" :height="totalSvgHeight" fill="#ffffff" />
              <image
                :href="bgDataUrl"
                :x="imgRect.x"
                :y="imgRect.y"
                :width="imgRect.w"
                :height="imgRect.h"
                :filter="renderStyle === 'bw' ? 'url(#bioGrayscale)' : undefined"
                preserveAspectRatio="xMidYMid meet"
              />

              <!-- White Mask Boxes -->
              <g v-for="m in masks" :key="m.id" class="draggable-el" @pointerdown.stop="startDrag($event, m, 'mask')">
                <rect :x="m.x" :y="m.y" :width="m.w" :height="m.h" fill="#ffffff" :stroke="selectedId === m.id ? '#d97706' : '#cbd5e1'" :stroke-dasharray="selectedId === m.id ? '4 2' : undefined" stroke-width="1.2" />
                <circle :cx="m.x + m.w" :cy="m.y + m.h" r="6" fill="#d97706" data-editor-only="true" @pointerdown.stop="startDrag($event, m, 'mask-resize')" />
              </g>

              <!-- Numbered / Lettered Arrow Pins -->
              <g v-for="p in annotations" :key="p.id">
                <line :x1="p.lx" :y1="p.ly" :x2="p.tx" :y2="p.ty" stroke="#ffffff" stroke-width="4.5" />
                <line :x1="p.lx" :y1="p.ly" :x2="p.tx" :y2="p.ty" stroke="#0f172a" stroke-width="2.2" marker-end="url(#bioArrow)" />
                <circle :cx="p.tx" :cy="p.ty" r="7" fill="rgba(220,38,38,0.22)" stroke="#dc2626" stroke-width="1.4" class="draggable-el" data-editor-only="true" @pointerdown.stop="startDrag($event, p, 'tip')" />
                <g :transform="`translate(${p.lx}, ${p.ly})`" class="draggable-el" @pointerdown.stop="startDrag($event, p, 'badge')">
                  <circle r="15" fill="#ffffff" :stroke="selectedId === p.id ? '#15803d' : '#0f172a'" :stroke-width="selectedId === p.id ? 3 : 2.2" />
                  <text x="0" y="5" text-anchor="middle" font-family="Tajawal, Arial, sans-serif" font-size="13" font-weight="bold" fill="#0f172a">{{ p.label }}</text>
                </g>
              </g>

              <!-- Embedded Print Legend Bar (Arabic Part Names) -->
              <g v-if="showPartLegend && legendRows.length">
                <line x1="24" :y1="canvasH + 2" :x2="canvasW - 24" :y2="canvasH + 2" stroke="#cbd5e1" stroke-width="1.4" />
                <rect x="0" :y="canvasH + 3" :width="canvasW" :height="legendHeight" fill="#f8fafc" />
                <text v-for="(item, idx) in legendSvgItems" :key="`lg-${idx}`" :x="item.x" :y="item.y" text-anchor="middle" font-family="Tajawal, Arial, sans-serif" font-size="12" font-weight="700" fill="#0f172a">
                  {{ item.text }}
                </text>
              </g>
            </svg>
          </div>

          <!-- Selected Pin Editor / Compact Key Chips -->
          <div v-if="selectedPin || selectedMask || annotations.length" class="d-flex align-center flex-wrap ga-2 mt-2 pa-2 rounded-lg border bg-surface-soft">
            <template v-if="selectedPin">
              <span class="text-caption font-weight-bold text-success">تعديل السهم:</span>
              <v-text-field v-model="selectedPin.label" density="compact" variant="outlined" hide-details="auto" label="الرمز" :maxlength="100" :counter="100" style="max-width: 72px;" />
              <v-text-field v-model="selectedPin.name" density="compact" variant="outlined" hide-details="auto" label="اسم الجزء (يظهر في الدليل)" :maxlength="100" :counter="100" style="max-width: 240px;" />
              <v-btn size="small" color="error" variant="tonal" rounded="lg" prepend-icon="mdi-delete-outline" @click="deleteSelected">حذف</v-btn>
            </template>
            <template v-else-if="selectedMask">
              <span class="text-caption font-weight-bold text-warning-darken-2">مربع إخفاء محدد</span>
              <v-btn size="small" color="error" variant="tonal" rounded="lg" prepend-icon="mdi-delete-outline" @click="deleteSelected">حذف المربع</v-btn>
            </template>
            <template v-else>
              <span class="text-caption text-medium-emphasis">اضغط على أي دائرة أو رأس سهم للتعديل:</span>
              <v-chip v-for="p in annotations" :key="`ch-${p.id}`" size="x-small" color="secondary" variant="tonal" label class="font-weight-regular cursor-pointer" @click="selectedId = p.id">
                {{ p.label }}: {{ p.name || 'بدون اسم' }}
              </v-chip>
            </template>
          </div>
        </template>
      </div>

      <!-- TAB 2: Interactive Punnett Square Builder & Genetics Symbols -->
      <div v-else>
        <v-row dense class="align-center mb-2">
          <auto-list v-model="crossPreset" name="LocalTextOption" :objects="crossPresets" label="قالب التزاوج" cols="4" :add="false" @update:model-value="applyCrossPreset" />
          <v-col cols="6" sm="3"><custom-text-field v-model="parent1" label="الطراز الجيني للأب ♂" /></v-col>
          <v-col cols="6" sm="3"><custom-text-field v-model="parent2" label="الطراز الجيني للأم ♀" /></v-col>
          <v-col cols="12" sm="2"><v-checkbox v-model="blankCellsForStudent" label="خانات (؟) للطالب" density="compact" color="success" hide-details /></v-col>
        </v-row>

        <div class="d-flex flex-wrap ga-2 mb-3 pa-2 rounded-lg border bg-surface-soft align-center">
          <span class="text-caption font-weight-bold">رموز وراثية سريعة:</span>
          <v-chip v-for="sym in geneticsSymbols" :key="sym.label" size="small" color="secondary" variant="tonal" label class="cursor-pointer font-weight-regular" @click="insertGeneticsSymbol(sym.value)">
            {{ sym.label }}
          </v-chip>
        </div>

        <div class="pa-4 rounded-xl border bg-surface text-center">
          <div class="text-caption font-weight-bold text-success mb-2" dir="ltr">
            {{ parent1 }} ♂ × {{ parent2 }} ♀
          </div>
          <table class="punnett-preview-table mx-auto" dir="ltr">
            <thead>
              <tr>
                <th>♂ \ ♀</th>
                <th v-for="(g1, i) in gametes1" :key="`g1-${i}`">{{ g1 }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(g2, r) in gametes2" :key="`g2-${r}`">
                <th>{{ g2 }}</th>
                <td v-for="(g1, c) in gametes1" :key="`c-${r}-${c}`">{{ blankCellsForStudent ? '؟' : combineGametes(g1, g2) }}</td>
              </tr>
            </tbody>
          </table>
          <div v-if="!blankCellsForStudent && ratioSummary" class="mt-3 text-caption font-weight-bold text-primary" dir="ltr">
            النسب الطرازية: {{ ratioSummary }}
          </div>
        </div>
      </div>

      <AcademicImageArchiveDrawer v-model="showArchivePicker" :academic-context="academicContext" @select="onArchiveImageSelected" />
    </div>

    <template #actions>
      <v-btn variant="text" color="secondary" class="font-weight-bold" @click="closeDialog">إلغاء</v-btn>
      <custom-btn v-if="activeTab === 'annotator'" type="save" label="حفظ الرسم المؤشّر وإدراجه" icon="mdi-check-circle" color="success" variant="flat" :loading="saving" :disabled="!bgDataUrl" :click="exportAnnotatedBiology" />
      <custom-btn v-else type="save" label="إدراج مربع بانيت في السؤال" icon="mdi-table-plus" color="success" variant="flat" :click="insertPunnettMarkdown" />
    </template>
  </custom-dialog>
</template>

<script setup>
import { ref, computed } from 'vue'
import AcademicImageArchiveDrawer from './AcademicImageArchiveDrawer.vue'
import { svgElementToPngBlob, uploadStudioImageToArchive } from '@/utils/mediaArchiveUpload'
import { BIO_CELL_TEMPLATES } from '@/utils/biologyCellTemplates'
import { BIO_ANATOMY_TEMPLATES } from '@/utils/biologyAnatomyTemplates'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  academicContext: { type: Object, default: () => ({}) },
})
const emit = defineEmits(['update:modelValue', 'saved', 'insert-text'])

const BIO_TEMPLATE_SVGS = { ...BIO_CELL_TEMPLATES, ...BIO_ANATOMY_TEMPLATES }
const buildSvgDataUrl = (innerSvg, w = 520, h = 400) =>
  `data:image/svg+xml;charset=utf-8,${encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${w} ${h}" width="${w}" height="${h}">${innerSvg}</svg>`)}`

const bioTemplateOptions = [
  { text: 'الخلية الحيوانية', value: 'animal_cell' },
  { text: 'الخلية النباتية', value: 'plant_cell' },
  { text: 'الخلية العصبية', value: 'neuron' },
  { text: 'الحبل الشوكي', value: 'spinal_cord' },
  { text: 'القلب وحجراته', value: 'heart' },
  { text: 'الحمض النووي DNA', value: 'dna_helix' },
  { text: 'العين البشرية', value: 'human_eye' },
  { text: 'الأذن البشرية', value: 'human_ear' },
  { text: 'الجهاز التنفسي', value: 'respiratory_system' },
  { text: 'الجهاز الهضمي', value: 'digestive_system' },
  { text: 'البلاستيدة الخضراء', value: 'chloroplast' },
]
const ASSET_BASE = '/assets/biology'
const templateCards = bioTemplateOptions.map((o) => ({
  ...o,
  thumb: `${ASSET_BASE}/${o.value}.jpg`,
}))

const activeTab = ref('annotator')
const diagramTitle = ref('رسم تشريحي مؤشّر (أحياء)')
const selectedBioTemplate = ref(null)
const showArchivePicker = ref(false)
const bioSvgRef = ref(null)
const bgDataUrl = ref('')
const canvasW = 700
const canvasH = 460
const imgRect = ref({ x: 90, y: 30, w: 520, h: 400 })
const annotations = ref([])
const masks = ref([])
const selectedId = ref(null)
const dragState = ref(null)
const showPartLegend = ref(true)
const renderStyle = ref('color')
const saving = ref(false)
const actionError = ref('')
let seq = 1
const arabicLetters = ['أ', 'ب', 'ج', 'د', 'هـ', 'و', 'ز', 'ح']

const selectedPin = computed(() => annotations.value.find((a) => a.id === selectedId.value) || null)
const selectedMask = computed(() => masks.value.find((m) => m.id === selectedId.value) || null)
const legendRows = computed(() => annotations.value.filter((a) => (a.name || '').trim()))
const legendHeight = computed(() => (showPartLegend.value && legendRows.value.length ? Math.ceil(legendRows.value.length / 3) * 26 + 18 : 0))
const totalSvgHeight = computed(() => canvasH + legendHeight.value)
const legendSvgItems = computed(() => {
  const cols = 3
  const colW = (canvasW - 40) / cols
  return legendRows.value.map((a, idx) => ({
    text: `${a.name} (${a.label})`,
    x: canvasW - 20 - (idx % cols) * colW - colW / 2,
    y: canvasH + 22 + Math.floor(idx / cols) * 24,
  }))
})

async function applyBioTemplate(key) {
  const opt = bioTemplateOptions.find((o) => o.value === key)
  const tpl = BIO_TEMPLATE_SVGS[key] || { title: opt?.text || key, pins: [], svg: '' }
  selectedBioTemplate.value = key
  diagramTitle.value = tpl.title
  masks.value = []
  annotations.value = (tpl.pins || []).map((p) => ({ id: seq++, name: '', ...p }))
  selectedId.value = null
  actionError.value = ''
  const imgUrl = `${ASSET_BASE}/${key}.jpg`
  try {
    const res = await fetch(imgUrl)
    if (!res.ok) throw new Error(`HTTP ${res.status}`)
    const blob = await res.blob()
    const reader = new FileReader()
    reader.onload = (e) => loadImageToStage(e.target.result, tpl.title)
    reader.readAsDataURL(blob)
  } catch {
    if (tpl.svg) {
      bgDataUrl.value = buildSvgDataUrl(tpl.svg, 520, 400)
      imgRect.value = { x: 90, y: 30, w: 520, h: 400 }
    }
  }
}

function loadImageToStage(dataUrl, fallbackTitle = '') {
  bgDataUrl.value = dataUrl
  if (fallbackTitle && diagramTitle.value === 'رسم تشريحي مؤشّر (أحياء)') diagramTitle.value = fallbackTitle
  const img = new Image()
  img.onload = () => {
    const ratio = img.width / Math.max(1, img.height)
    let w = 520
    let h = w / ratio
    if (h > 420) { h = 420; w = h * ratio }
    imgRect.value = { x: Math.round((canvasW - w) / 2), y: Math.round((canvasH - h) / 2), w: Math.round(w), h: Math.round(h) }
  }
  img.src = dataUrl
}
function onLocalImagePick(evt) {
  const file = evt.target.files?.[0]
  if (!file) return
  const reader = new FileReader()
  reader.onload = (e) => loadImageToStage(e.target.result, file.name.replace(/\.[^.]+$/, ''))
  reader.readAsDataURL(file)
}
async function onArchiveImageSelected(asset) {
  if (!asset?.file_url) return
  try {
    const blob = await (await fetch(asset.file_url)).blob()
    const reader = new FileReader()
    reader.onload = (e) => loadImageToStage(e.target.result, asset.title || '')
    reader.readAsDataURL(blob)
  } catch { loadImageToStage(asset.file_url, asset.title || '') }
}

function addPin(kind) {
  const idx = annotations.value.length
  const id = seq++
  annotations.value.push({
    id, label: kind === 'letter' ? (arabicLetters[idx] || String(idx + 1)) : String(idx + 1), name: '',
    lx: idx % 2 === 0 ? 640 : 60, ly: 62 + (idx % 7) * 52, tx: idx % 2 === 0 ? 420 : 280, ty: 78 + (idx % 7) * 52,
  })
  selectedId.value = id
}
function addMaskBox() {
  const id = seq++
  masks.value.push({ id, x: 290, y: 160 + (masks.value.length % 5) * 35, w: 95, h: 26 })
  selectedId.value = id
}
function deleteSelected() {
  if (!selectedId.value) return
  annotations.value = annotations.value.filter((a) => a.id !== selectedId.value)
  masks.value = masks.value.filter((m) => m.id !== selectedId.value)
  selectedId.value = null
}
function clearAnnotations() { annotations.value = []; masks.value = []; selectedId.value = null }

function getSvgPt(evt) {
  const pt = bioSvgRef.value.createSVGPoint()
  pt.x = evt.clientX; pt.y = evt.clientY
  return pt.matrixTransform(bioSvgRef.value.getScreenCTM().inverse())
}
function startDrag(evt, item, mode) { selectedId.value = item.id; const p = getSvgPt(evt); dragState.value = { item, mode, startX: p.x, startY: p.y, orig: { ...item } } }
function onPointerMove(evt) {
  if (!dragState.value) return
  const p = getSvgPt(evt)
  const { item, mode, startX, startY, orig } = dragState.value
  const dx = p.x - startX, dy = p.y - startY
  if (mode === 'badge') { item.lx = Math.round(orig.lx + dx); item.ly = Math.round(orig.ly + dy) }
  else if (mode === 'tip') { item.tx = Math.round(orig.tx + dx); item.ty = Math.round(orig.ty + dy) }
  else if (mode === 'mask') { item.x = Math.round(orig.x + dx); item.y = Math.round(orig.y + dy) }
  else if (mode === 'mask-resize') { item.w = Math.max(24, Math.round(orig.w + dx)); item.h = Math.max(16, Math.round(orig.h + dy)) }
}
const onPointerUp = () => { dragState.value = null }

async function exportAnnotatedBiology() {
  if (!bioSvgRef.value || !bgDataUrl.value) return
  saving.value = true; actionError.value = ''
  try {
    selectedId.value = null
    const blob = await svgElementToPngBlob(bioSvgRef.value, 1400, Math.round(1400 * (totalSvgHeight.value / canvasW)))
    const asset = await uploadStudioImageToArchive({
      blob, filename: `bio_annotated_${Date.now()}.png`,
      title: diagramTitle.value.trim() || 'رسم أحياء مؤشّر', assetType: 'annotated_bio',
      tags: 'أحياء, تشريح, رسم مؤشّر',
      sourceMetadata: { studio: 'bio_annotator', template: selectedBioTemplate.value, annotations: annotations.value, masks: masks.value },
      academicContext: props.academicContext,
    })
    emit('saved', asset); closeDialog()
  } catch (err) {
    actionError.value = err?.response?.data?.message || err?.message || 'تعذر حفظ الرسم التشريحي في الأرشيف.'
  } finally { saving.value = false }
}

// ── Punnett Square Builder ──
const crossPreset = ref('mono'), crossType = ref('mono'), parent1 = ref('Aa'), parent2 = ref('Aa'), blankCellsForStudent = ref(false)
const crossPresets = [
  { text: 'تهجين أحادي (Aa × Aa)', value: 'mono' }, { text: 'تهجين ثنائي (AaBb × AaBb)', value: 'di' },
  { text: 'تزاوج اختباري (Aa × aa)', value: 'test' }, { text: 'مرتبطة بالجنس (XᴴXʰ × XᴴY)', value: 'sex_linked' },
]
const geneticsSymbols = [
  { label: '♂ (ذكر)', value: '♂' }, { label: '♀ (أنثى)', value: '♀' }, { label: '× (تزاوج)', value: ' × ' },
  { label: 'P (الآباء)', value: 'P' }, { label: 'F₁', value: 'F₁' }, { label: 'F₂', value: 'F₂' },
  { label: '2n → n', value: '2n → n' }, { label: "5' → 3'", value: "5' → 3'" },
]
function applyCrossPreset(val) {
  if (val === 'di') { crossType.value = 'di'; parent1.value = 'AaBb'; parent2.value = 'AaBb' }
  else if (val === 'test') { crossType.value = 'mono'; parent1.value = 'Aa'; parent2.value = 'aa' }
  else if (val === 'sex_linked') { crossType.value = 'sex'; parent1.value = 'XᴴY'; parent2.value = 'XᴴXʰ' }
  else { crossType.value = 'mono'; parent1.value = 'Aa'; parent2.value = 'Aa' }
}
function extractGametes(g, type) {
  const clean = (g || '').replace(/\s+/g, '')
  if (type === 'sex') return (clean.match(/[A-Za-z][ᴴʰᴬᴮ]?/g) || ['Xᴴ', 'Y']).slice(0, 2)
  if (type === 'di' && clean.length >= 4) return [clean[0] + clean[2], clean[0] + clean[3], clean[1] + clean[2], clean[1] + clean[3]]
  return [clean[0] || 'A', clean[1] || 'a']
}
function combineGametes(g1, g2) {
  if (crossType.value === 'sex') return g1 === 'Y' ? g2 + g1 : g1 + g2
  if (g1.length === 2 && g2.length === 2) return [g1[0], g2[0]].sort().join('') + [g1[1], g2[1]].sort().join('')
  return [g1, g2].sort().join('')
}
const gametes1 = computed(() => extractGametes(parent1.value, crossType.value))
const gametes2 = computed(() => extractGametes(parent2.value, crossType.value))
const ratioSummary = computed(() => {
  const counts = new Map()
  gametes2.value.forEach((g2) => gametes1.value.forEach((g1) => {
    const res = combineGametes(g1, g2)
    counts.set(res, (counts.get(res) || 0) + 1)
  }))
  return Array.from(counts.entries()).map(([k, v]) => `${v} ${k}`).join(' : ')
})
const insertGeneticsSymbol = (val) => emit('insert-text', val)
function insertPunnettMarkdown() {
  const g1 = gametes1.value, g2 = gametes2.value
  const header = `| ♂ / ♀ | ${g1.join(' | ')} |`
  const sep = `|${['---', ...g1.map(() => '---')].join('|')}|`
  const rows = g2.map((rG) => `| ${rG} | ${g1.map((cG) => (blankCellsForStudent.value ? '؟' : combineGametes(cG, rG))).join(' | ')} |`)
  emit('insert-text', `\n${header}\n${sep}\n${rows.join('\n')}\n`)
  closeDialog()
}
const closeDialog = () => emit('update:modelValue', false)
</script>

<style scoped>
.bg-surface-soft { background: rgba(var(--v-theme-on-surface), 0.025); }
.tpl-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; }
@media (max-width: 720px) { .tpl-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
.tpl-card { background: rgb(var(--v-theme-surface)); cursor: pointer; transition: all 0.14s ease; }
.tpl-card:hover { border-color: rgb(var(--v-theme-success)) !important; transform: translateY(-2px); box-shadow: 0 4px 12px rgba(0, 0, 0, 0.12); }
.tpl-thumb { width: 100%; height: 118px; object-fit: contain; display: block; border-radius: 6px; background: #ffffff; }
.bio-stage-wrap { background: rgb(var(--v-theme-surface)); }
.bio-svg-canvas { width: 100%; max-height: 410px; display: block; user-select: none; margin: 0 auto; border-radius: 8px; }
:global(.v-theme--dark) .bio-svg-canvas,
:global(.v-theme--dark) .tpl-thumb { filter: brightness(0.92) contrast(0.98); }
.draggable-el { cursor: move; }
.punnett-preview-table { border-collapse: collapse; min-width: 280px; }
.punnett-preview-table th, .punnett-preview-table td { border: 1.5px solid rgba(var(--v-theme-on-surface), 0.35); padding: 8px 16px; font-weight: 700; font-size: 15px; }
.punnett-preview-table th { background: rgba(var(--v-theme-on-surface), 0.1); color: rgb(var(--v-theme-on-surface)); }
.punnett-preview-table td { color: rgb(var(--v-theme-on-surface)); }
</style>
