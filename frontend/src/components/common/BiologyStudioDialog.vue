<template>
  <custom-dialog
    :model-value="modelValue"
    @update:model-value="$emit('update:modelValue', $event)"
    title="استوديو مادة الأحياء (رسوم تشريحية جاهزة وتأشير وترقيم + مربع بانيت والوراثة)"
    width="1080"
    height="88vh"
  >
    <div>
      <v-tabs v-model="activeTab" color="success" density="compact" class="mb-3 border-b">
        <v-tab value="annotator" prepend-icon="mdi-map-marker-plus-outline">تأشير وترقيم الرسوم التشريحية</v-tab>
        <v-tab value="punnett" prepend-icon="mdi-grid">مولّد مربع بانيت ورموز الوراثة</v-tab>
      </v-tabs>

      <!-- TAB 1: Anatomical Diagram Annotator -->
      <div v-if="activeTab === 'annotator'">
        <v-row dense class="align-center mb-2">
          <v-col cols="12" sm="4">
            <custom-text-field v-model="diagramTitle" label="عنوان الرسم التشريحي المؤشّر *" />
          </v-col>
          <auto-list
            v-model="selectedBioTemplate"
            name="LocalTextOption"
            :objects="bioTemplateOptions"
            label="قوالب تشريحية جاهزة (100% Offline)"
            cols="4"
            :add="false"
            @update:model-value="applyBioTemplate"
          />
          <v-col cols="12" sm="4" class="d-flex align-center flex-wrap gap-1 justify-end">
            <input ref="fileInputRef" type="file" accept="image/*" class="d-none" @change="onLocalImagePick" />
            <v-btn size="small" color="primary" variant="tonal" prepend-icon="mdi-upload" @click="$refs.fileInputRef.click()">
              رفع صورة
            </v-btn>
            <v-btn size="small" color="teal-darken-1" variant="tonal" prepend-icon="mdi-image-multiple-outline" @click="showArchivePicker = true">
              من الأرشيف
            </v-btn>
          </v-col>
        </v-row>

        <!-- Pin & Mask Toolbar -->
        <div v-if="bgDataUrl" class="d-flex align-center flex-wrap gap-2 mb-2 pa-2 rounded-xl border bg-surface-soft">
          <v-btn size="small" color="teal-darken-1" variant="tonal" prepend-icon="mdi-arrow-top-right-bold-outline" @click="addPin('number')">
            + سهم مرقّم (1، 2، 3)
          </v-btn>
          <v-btn size="small" color="indigo" variant="tonal" prepend-icon="mdi-alpha-a-circle-outline" @click="addPin('letter')">
            + سهم حرفي (أ، ب، ج)
          </v-btn>
          <v-btn size="small" color="warning" variant="tonal" prepend-icon="mdi-rectangle-outline" @click="addMaskBox">
            + مربع إخفاء تسمية
          </v-btn>

          <v-divider v-if="selectedPin || selectedMask" vertical class="mx-1" />

          <!-- Selected Pin Inspector -->
          <div v-if="selectedPin" class="d-flex align-center gap-2">
            <span class="text-caption font-weight-bold text-success">تعديل السهم:</span>
            <div style="width: 110px;">
              <custom-text-field v-model="selectedPin.label" label="الرمز" />
            </div>
            <v-btn size="x-small" color="error" variant="tonal" icon="mdi-delete-outline" title="حذف السهم المحدد" @click="deleteSelected" />
          </div>
          <div v-else-if="selectedMask" class="d-flex align-center gap-2">
            <span class="text-caption font-weight-bold text-warning-darken-2">مربع إخفاء محدد</span>
            <v-btn size="x-small" color="error" variant="tonal" prepend-icon="mdi-delete-outline" @click="deleteSelected">حذف المربع</v-btn>
          </div>

          <v-spacer />
          <v-btn size="small" color="error" variant="text" prepend-icon="mdi-eraser" :disabled="!annotations.length && !masks.length" @click="clearAnnotations">
            مسح التأشيرات
          </v-btn>
        </div>

        <div v-if="!bgDataUrl" class="empty-bio-stage rounded-xl pa-8 text-center border-dashed">
          <v-icon size="52" color="success" class="mb-2">mdi-brain</v-icon>
          <div class="text-subtitle-1 font-weight-bold mb-1">اختر قالباً تشريحياً جاهزاً من الأعلى أو ارفع صورتك الخاصة</div>
          <div class="text-caption text-medium-emphasis mb-4">
            يتضمن الاستوديو رسوماً تشريحية نقية جاهزة (الخلية الحيوانية والنباتية، الخلية العصبية، الحبل الشوكي، القلب، DNA)، مع إمكانية تغطية التسميات الأصلية ووضع أسهم مرقّمة (1، 2، 3...) لأسئلة الاختبار.
          </div>
          <div class="d-flex justify-center flex-wrap gap-2">
            <v-btn color="success" variant="flat" prepend-icon="mdi-upload" class="font-weight-bold" @click="$refs.fileInputRef.click()">
              رفع صورة من الجهاز
            </v-btn>
            <v-btn color="teal-darken-1" variant="tonal" prepend-icon="mdi-image-multiple-outline" class="font-weight-bold" @click="showArchivePicker = true">
              اختيار من أرشيف الصور
            </v-btn>
            <v-btn color="primary" variant="outlined" prepend-icon="mdi-dna" class="font-weight-bold" @click="applyBioTemplate('animal_cell')">
              تجربة قالب الخلية الحيوانية
            </v-btn>
          </div>
        </div>

        <div v-else class="bio-stage-wrap rounded-xl border overflow-hidden">
          <svg
            ref="bioSvgRef"
            :viewBox="`0 0 ${canvasW} ${canvasH}`"
            class="bio-svg-canvas"
            @pointermove="onPointerMove"
            @pointerup="onPointerUp"
            @pointerdown.self="selectedId = null"
          >
            <defs>
              <marker id="bioArrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
                <path d="M 0 1 L 10 5 L 0 9 z" fill="#0f172a" />
              </marker>
            </defs>

            <rect :width="canvasW" :height="canvasH" fill="#ffffff" />
            <image :href="bgDataUrl" :x="imgRect.x" :y="imgRect.y" :width="imgRect.w" :height="imgRect.h" preserveAspectRatio="xMidYMid meet" />

            <!-- White Mask Boxes to cover original textbook labels -->
            <g v-for="m in masks" :key="m.id" class="draggable-el" @pointerdown.stop="startDrag($event, m, 'mask')">
              <rect
                :x="m.x"
                :y="m.y"
                :width="m.w"
                :height="m.h"
                fill="#ffffff"
                :stroke="selectedId === m.id ? '#d97706' : '#cbd5e1'"
                :stroke-dasharray="selectedId === m.id ? '4 2' : undefined"
                stroke-width="1.2"
              />
              <!-- Resize handle (editor-only) -->
              <circle
                :cx="m.x + m.w"
                :cy="m.y + m.h"
                r="6"
                fill="#d97706"
                data-editor-only="true"
                @pointerdown.stop="startDrag($event, m, 'mask-resize')"
              />
            </g>

            <!-- Numbered / Lettered Arrow Pins -->
            <g v-for="p in annotations" :key="p.id">
              <!-- White outer halo for line clarity over dark anatomy -->
              <line :x1="p.lx" :y1="p.ly" :x2="p.tx" :y2="p.ty" stroke="#ffffff" stroke-width="4.5" />
              <line :x1="p.lx" :y1="p.ly" :x2="p.tx" :y2="p.ty" stroke="#0f172a" stroke-width="2.2" marker-end="url(#bioArrow)" />

              <!-- Draggable Arrow Tip Handle -->
              <circle
                :cx="p.tx"
                :cy="p.ty"
                r="7"
                fill="rgba(220, 38, 38, 0.25)"
                stroke="#dc2626"
                stroke-width="1.4"
                class="draggable-el"
                data-editor-only="true"
                @pointerdown.stop="startDrag($event, p, 'tip')"
              />

              <!-- Draggable Numbered/Lettered Badge -->
              <g :transform="`translate(${p.lx}, ${p.ly})`" class="draggable-el" @pointerdown.stop="startDrag($event, p, 'badge')">
                <circle
                  r="16"
                  fill="#ffffff"
                  :stroke="selectedId === p.id ? '#15803d' : '#0f172a'"
                  :stroke-width="selectedId === p.id ? 3 : 2.2"
                />
                <text x="0" y="5" text-anchor="middle" font-size="14" font-weight="bold" fill="#0f172a">{{ p.label }}</text>
              </g>
            </g>
          </svg>
        </div>

        <div v-if="bgDataUrl" class="text-caption text-medium-emphasis mt-2">
          اسحب <strong>الدائرة المرقّمة</strong> للهامش المناسب، واسحب <strong>النقطة الحمراء (رأس السهم)</strong> للعضو المطلوب بدقة؛ وتُخفى النقاط الحمراء تلقائياً عند التصدير للطباعة!
        </div>
      </div>

      <!-- TAB 2: Interactive Punnett Square Builder & Genetics Symbols -->
      <div v-else>
        <v-row dense class="align-center mb-2">
          <auto-list
            v-model="crossPreset"
            name="LocalTextOption"
            :objects="crossPresets"
            label="قوالب تزاوج وراثي جاهزة"
            cols="4"
            :add="false"
            @update:model-value="applyCrossPreset"
          />
          <v-col cols="6" sm="3">
            <custom-text-field v-model="parent1" label="الطراز الجيني للأب ♂" />
          </v-col>
          <v-col cols="6" sm="3">
            <custom-text-field v-model="parent2" label="الطراز الجيني للأم ♀" />
          </v-col>
          <v-col cols="12" sm="2">
            <v-checkbox v-model="blankCellsForStudent" label="خانات (؟) للطالب" density="compact" color="success" hide-details />
          </v-col>
        </v-row>

        <!-- Quick Genetics Symbols Bar -->
        <div class="d-flex flex-wrap gap-2 mb-3 pa-2 rounded-lg border bg-surface-soft">
          <span class="text-caption font-weight-bold align-self-center me-1">رموز وراثية سريعة:</span>
          <v-chip
            v-for="sym in geneticsSymbols"
            :key="sym.label"
            size="small"
            color="success"
            variant="tonal"
            class="cursor-pointer font-weight-bold"
            @click="$emit('insert-text', sym.value)"
          >
            {{ sym.label }}
          </v-chip>
        </div>

        <!-- Live Punnett Square Preview Table -->
        <div class="pa-4 rounded-xl border bg-surface text-center">
          <div class="text-caption font-weight-bold text-success mb-2">
            معاينة مربع بانيت ({{ parent1 }} ♂ × {{ parent2 }} ♀)
          </div>
          <table class="punnett-preview-table mx-auto">
            <thead>
              <tr>
                <th class="punnett-corner">♂ / ♀</th>
                <th v-for="(g1, i) in gametes1" :key="`g1-${i}`">{{ g1 }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(g2, r) in gametes2" :key="`g2-${r}`">
                <th>{{ g2 }}</th>
                <td v-for="(g1, c) in gametes1" :key="`c-${r}-${c}`">
                  {{ blankCellsForStudent ? '؟' : combineGametes(g1, g2) }}
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      <!-- Academic Image Archive Picker -->
      <AcademicImageArchiveDrawer
        v-model="showArchivePicker"
        :academic-context="academicContext"
        @select="onArchiveImageSelected"
      />
    </div>

    <template #actions>
      <v-btn variant="text" color="secondary" class="font-weight-bold" @click="closeDialog">
        إلغاء
      </v-btn>
      <custom-btn
        v-if="activeTab === 'annotator'"
        type="save"
        label="حفظ الرسم المؤشّر بالأرشيف وإدراجه في السؤال"
        icon="mdi-check-circle"
        color="success"
        variant="flat"
        :loading="saving"
        :disabled="!bgDataUrl"
        :click="exportAnnotatedBiology"
      />
      <custom-btn
        v-else
        type="save"
        label="إدراج مربع بانيت في نص السؤال"
        icon="mdi-table-plus"
        color="success"
        variant="flat"
        :click="insertPunnettMarkdown"
      />
    </template>
  </custom-dialog>
</template>

<script setup>
import { ref, computed } from 'vue'
import AcademicImageArchiveDrawer from './AcademicImageArchiveDrawer.vue'
import { svgElementToPngBlob, uploadStudioImageToArchive } from '@/utils/mediaArchiveUpload'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  academicContext: { type: Object, default: () => ({}) },
})
const emit = defineEmits(['update:modelValue', 'saved', 'insert-text'])

const activeTab = ref('annotator')
const diagramTitle = ref('رسم تشريحي مؤشّر (أحياء)')
const selectedBioTemplate = ref(null)
const showArchivePicker = ref(false)
const bioSvgRef = ref(null)
const bgDataUrl = ref('')
const canvasW = ref(700)
const canvasH = ref(460)
const imgRect = ref({ x: 85, y: 20, w: 530, h: 420 })

const annotations = ref([])
const masks = ref([])
const selectedId = ref(null)
const dragState = ref(null)
const saving = ref(false)
let seq = 1
const arabicLetters = ['أ', 'ب', 'ج', 'د', 'هـ', 'و', 'ز', 'ح']

const selectedPin = computed(() => annotations.value.find((a) => a.id === selectedId.value) || null)
const selectedMask = computed(() => masks.value.find((m) => m.id === selectedId.value) || null)

const bioTemplateOptions = [
  { text: 'الخلية الحيوانية النموذجية (نواة، ميتوكوندريا، جولجي)', value: 'animal_cell' },
  { text: 'الخلية النباتية النموذجية (جدار خلوي، فجوة، بلاستيدات)', value: 'plant_cell' },
  { text: 'الخلية العصبية (جسم الخلية، محور، غمد مايليني)', value: 'neuron' },
  { text: 'مقطع عرضي للحبل الشوكي والقوس الانعكاسي', value: 'spinal_cord' },
  { text: 'مخطط القلب والدورة الدموية (أذينان وبطينان)', value: 'heart' },
  { text: 'تركيب اللولب المزدوج للحمض النووي DNA', value: 'dna_helix' },
]

function buildSvgDataUrl(innerSvg, w = 520, h = 400) {
  const fullSvg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${w} ${h}" width="${w}" height="${h}">${innerSvg}</svg>`
  return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(fullSvg)}`
}

const BIO_TEMPLATE_SVGS = {
  animal_cell: {
    title: 'الخلية الحيوانية النموذجية',
    svg: `
      <rect width="520" height="400" fill="#ffffff"/>
      <ellipse cx="260" cy="200" rx="205" ry="155" fill="#f8fafc" stroke="#0f172a" stroke-width="3.2"/>
      <ellipse cx="260" cy="200" rx="196" ry="146" fill="none" stroke="#64748b" stroke-width="1.2" stroke-dasharray="6 4"/>
      <circle cx="245" cy="195" r="56" fill="#e2e8f0" stroke="#0f172a" stroke-width="2.6"/>
      <circle cx="238" cy="188" r="19" fill="#94a3b8" stroke="#0f172a" stroke-width="2"/>
      <path d="M 190 155 Q 155 180 185 215 Q 160 235 198 250" fill="none" stroke="#0f172a" stroke-width="2.2"/>
      <path d="M 180 165 Q 145 190 175 225" fill="none" stroke="#0f172a" stroke-width="1.8"/>
      <g transform="translate(365,145) rotate(-25)">
        <ellipse cx="0" cy="0" rx="34" ry="16" fill="#fef3c7" stroke="#0f172a" stroke-width="2.2"/>
        <path d="M -26 0 Q -18 -10 -12 0 T 0 0 T 12 0 T 24 0" fill="none" stroke="#0f172a" stroke-width="1.6"/>
      </g>
      <g transform="translate(155,275) rotate(22)">
        <ellipse cx="0" cy="0" rx="32" ry="15" fill="#fef3c7" stroke="#0f172a" stroke-width="2.2"/>
        <path d="M -24 0 Q -16 -9 -10 0 T 2 0 T 14 0 T 22 0" fill="none" stroke="#0f172a" stroke-width="1.6"/>
      </g>
      <g transform="translate(350,260)">
        <path d="M -28 -10 Q 0 -22 28 -10" fill="none" stroke="#0f172a" stroke-width="2.4"/>
        <path d="M -32 0 Q 0 -12 32 0" fill="none" stroke="#0f172a" stroke-width="2.4"/>
        <path d="M -26 10 Q 0 0 26 10" fill="none" stroke="#0f172a" stroke-width="2.4"/>
      </g>
      <circle cx="325" cy="95" r="14" fill="#dbeafe" stroke="#0f172a" stroke-width="2"/>
      <circle cx="150" cy="125" r="11" fill="#fce7f3" stroke="#0f172a" stroke-width="2"/>
      <circle cx="315" cy="185" r="3" fill="#0f172a"/><circle cx="325" cy="200" r="3" fill="#0f172a"/>
      <circle cx="290" cy="270" r="3" fill="#0f172a"/><circle cx="210" cy="110" r="3" fill="#0f172a"/>
    `,
    pins: [
      { label: '1', lx: 635, ly: 85, tx: 370, ty: 140 },
      { label: '2', lx: 635, ly: 205, tx: 295, ty: 195 },
      { label: '3', lx: 635, ly: 325, tx: 375, ty: 265 },
      { label: '4', lx: 65, ly: 130, tx: 165, ty: 155 },
    ],
  },
  plant_cell: {
    title: 'الخلية النباتية النموذجية',
    svg: `
      <rect width="520" height="400" fill="#ffffff"/>
      <polygon points="100,45 420,45 470,130 470,270 420,355 100,355 50,270 50,130" fill="#ecfdf5" stroke="#0f172a" stroke-width="5"/>
      <polygon points="110,58 410,58 455,135 455,265 410,342 110,342 65,265 65,135" fill="#f8fafc" stroke="#0f172a" stroke-width="2"/>
      <path d="M 160 110 Q 320 90 365 165 Q 385 265 280 295 Q 150 305 140 210 Q 130 135 160 110 Z" fill="#e0f2fe" stroke="#0f172a" stroke-width="2.2"/>
      <circle cx="135" cy="265" r="38" fill="#e2e8f0" stroke="#0f172a" stroke-width="2.5"/>
      <circle cx="132" cy="262" r="13" fill="#94a3b8" stroke="#0f172a" stroke-width="1.8"/>
      <g transform="translate(390,125) rotate(25)"><ellipse cx="0" cy="0" rx="28" ry="14" fill="#bbf7d0" stroke="#0f172a" stroke-width="2"/><line x1="-14" y1="-6" x2="-14" y2="6" stroke="#0f172a" stroke-width="2"/><line x1="0" y1="-8" x2="0" y2="8" stroke="#0f172a" stroke-width="2"/><line x1="14" y1="-6" x2="14" y2="6" stroke="#0f172a" stroke-width="2"/></g>
      <g transform="translate(385,275) rotate(-20)"><ellipse cx="0" cy="0" rx="28" ry="14" fill="#bbf7d0" stroke="#0f172a" stroke-width="2"/><line x1="-14" y1="-6" x2="-14" y2="6" stroke="#0f172a" stroke-width="2"/><line x1="0" y1="-8" x2="0" y2="8" stroke="#0f172a" stroke-width="2"/><line x1="14" y1="-6" x2="14" y2="6" stroke="#0f172a" stroke-width="2"/></g>
      <g transform="translate(260,320)"><ellipse cx="0" cy="0" rx="26" ry="12" fill="#fef3c7" stroke="#0f172a" stroke-width="2"/></g>
    `,
    pins: [
      { label: '1', lx: 635, ly: 80, tx: 460, ty: 105 },
      { label: '2', lx: 635, ly: 175, tx: 410, ty: 140 },
      { label: '3', lx: 635, ly: 270, tx: 330, ty: 225 },
      { label: '4', lx: 65, ly: 295, tx: 190, ty: 280 },
    ],
  },
  neuron: {
    title: 'تركيب الخلية العصبية النموذجية',
    svg: `
      <rect width="520" height="400" fill="#ffffff"/>
      <!-- Dendrites -->
      <path d="M 110 195 L 65 135 M 80 155 L 45 160 M 105 205 L 42 200 M 110 215 L 62 275 M 82 248 L 44 245 M 125 165 L 110 105 M 125 235 L 115 295" stroke="#0f172a" stroke-width="2.6" stroke-linecap="round" fill="none"/>
      <!-- Soma -->
      <polygon points="105,165 155,155 182,195 155,245 105,235 95,200" fill="#f1f5f9" stroke="#0f172a" stroke-width="2.8" stroke-linejoin="round"/>
      <circle cx="135" cy="200" r="20" fill="#cbd5e1" stroke="#0f172a" stroke-width="2.2"/>
      <circle cx="135" cy="200" r="7" fill="#475569"/>
      <!-- Axon Line -->
      <line x1="180" y1="200" x2="430" y2="200" stroke="#0f172a" stroke-width="4"/>
      <!-- Myelin Sheaths -->
      <rect x="200" y="182" width="46" height="36" rx="14" fill="#fef3c7" stroke="#0f172a" stroke-width="2.2"/>
      <rect x="262" y="182" width="46" height="36" rx="14" fill="#fef3c7" stroke="#0f172a" stroke-width="2.2"/>
      <rect x="324" y="182" width="46" height="36" rx="14" fill="#fef3c7" stroke="#0f172a" stroke-width="2.2"/>
      <rect x="382" y="182" width="42" height="36" rx="14" fill="#fef3c7" stroke="#0f172a" stroke-width="2.2"/>
      <!-- Axon Terminals -->
      <path d="M 430 200 L 472 155 M 430 200 L 485 185 M 430 200 L 485 218 M 430 200 L 470 255" stroke="#0f172a" stroke-width="2.4" fill="none"/>
      <circle cx="474" cy="153" r="5" fill="#0f172a"/><circle cx="487" cy="185" r="5" fill="#0f172a"/>
      <circle cx="487" cy="218" r="5" fill="#0f172a"/><circle cx="472" cy="257" r="5" fill="#0f172a"/>
    `,
    pins: [
      { label: '1', lx: 70, ly: 95, tx: 155, ty: 155 },
      { label: '2', lx: 225, ly: 100, tx: 225, ty: 205 },
      { label: '3', lx: 380, ly: 100, tx: 375, ty: 195 },
      { label: '4', lx: 625, ly: 120, tx: 555, ty: 195 },
    ],
  },
  spinal_cord: {
    title: 'مقطع عرضي للحبل الشوكي (المادة الرمادية والبيضاء)',
    svg: `
      <rect width="520" height="400" fill="#ffffff"/>
      <ellipse cx="260" cy="200" rx="175" ry="125" fill="#f8fafc" stroke="#0f172a" stroke-width="3.2"/>
      <path d="M 260 75 L 260 125 M 260 275 L 260 325" stroke="#0f172a" stroke-width="2"/>
      <!-- Gray Matter Butterfly (H-shape) -->
      <path d="M 195 125 Q 165 120 175 165 Q 185 200 172 245 Q 165 280 205 275 Q 230 265 235 225 L 285 225 Q 290 265 315 275 Q 355 280 348 245 Q 335 200 345 165 Q 355 120 325 125 Q 295 135 285 178 L 235 178 Q 225 135 195 125 Z" fill="#cbd5e1" stroke="#0f172a" stroke-width="2.5"/>
      <circle cx="260" cy="202" r="8" fill="#ffffff" stroke="#0f172a" stroke-width="2"/>
      <!-- Dorsal & Ventral Roots -->
      <path d="M 355 128 Q 425 110 475 155" fill="none" stroke="#0f172a" stroke-width="3"/>
      <ellipse cx="425" cy="122" rx="18" ry="11" fill="#e2e8f0" stroke="#0f172a" stroke-width="2"/>
      <path d="M 355 272 Q 425 290 475 245" fill="none" stroke="#0f172a" stroke-width="3"/>
    `,
    pins: [
      { label: '1', lx: 65, ly: 110, tx: 220, ty: 145 },
      { label: '2', lx: 65, ly: 220, tx: 280, ty: 225 },
      { label: '3', lx: 635, ly: 105, tx: 515, ty: 140 },
      { label: '4', lx: 635, ly: 315, tx: 510, ty: 295 },
    ],
  },
  heart: {
    title: 'المخطط التشريحي لحجرات القلب الأربعة',
    svg: `
      <rect width="520" height="400" fill="#ffffff"/>
      <!-- Great Vessels -->
      <path d="M 225 115 L 225 45 L 255 45 L 255 115" fill="#dbeafe" stroke="#0f172a" stroke-width="2.4"/>
      <path d="M 275 115 C 275 45 335 45 335 115" fill="none" stroke="#b91c1c" stroke-width="14"/>
      <path d="M 275 115 C 275 45 335 45 335 115" fill="none" stroke="#0f172a" stroke-width="2.4"/>
      <!-- Heart Outer Contour -->
      <path d="M 260 110 C 165 85 115 170 145 245 C 170 305 235 350 265 365 C 295 350 365 300 382 235 C 402 160 345 85 260 110 Z" fill="#fef2f2" stroke="#0f172a" stroke-width="3"/>
      <!-- Septum & Chambers -->
      <line x1="260" y1="112" x2="263" y2="360" stroke="#0f172a" stroke-width="4"/>
      <line x1="142" y1="205" x2="380" y2="205" stroke="#0f172a" stroke-width="2.4" stroke-dasharray="12 6"/>
      <!-- Chamber Tint -->
      <path d="M 155 135 Q 205 115 255 125 L 255 200 L 146 200 Z" fill="#dbeafe" opacity="0.55"/>
      <path d="M 148 210 L 255 210 L 258 352 Q 190 305 148 210 Z" fill="#bfdbfe" opacity="0.55"/>
    `,
    pins: [
      { label: '1', lx: 70, ly: 145, tx: 255, ty: 175 },
      { label: '2', lx: 70, ly: 295, tx: 265, ty: 285 },
      { label: '3', lx: 630, ly: 145, tx: 425, ty: 175 },
      { label: '4', lx: 630, ly: 295, tx: 420, ty: 285 },
    ],
  },
  dna_helix: {
    title: 'تركيب اللولب المزدوج للحمض النووي (DNA)',
    svg: `
      <rect width="520" height="400" fill="#ffffff"/>
      <path d="M 160 40 C 160 110 360 110 360 180 C 360 250 160 250 160 320 C 160 355 205 370 250 380" fill="none" stroke="#1d4ed8" stroke-width="6" stroke-linecap="round"/>
      <path d="M 360 40 C 360 110 160 110 160 180 C 160 250 360 250 360 320 C 360 355 315 370 270 380" fill="none" stroke="#b91c1c" stroke-width="6" stroke-linecap="round"/>
      <line x1="175" y1="68" x2="345" y2="68" stroke="#0f172a" stroke-width="3.5"/>
      <line x1="215" y1="95" x2="305" y2="95" stroke="#0f172a" stroke-width="3.5"/>
      <line x1="215" y1="138" x2="305" y2="138" stroke="#0f172a" stroke-width="3.5"/>
      <line x1="170" y1="180" x2="350" y2="180" stroke="#0f172a" stroke-width="3.5"/>
      <line x1="215" y1="222" x2="305" y2="222" stroke="#0f172a" stroke-width="3.5"/>
      <line x1="215" y1="265" x2="305" y2="265" stroke="#0f172a" stroke-width="3.5"/>
      <line x1="170" y1="312" x2="350" y2="312" stroke="#0f172a" stroke-width="3.5"/>
      <text x="132" y="45" font-size="16" font-weight="bold" fill="#0f172a">5'</text>
      <text x="372" y="45" font-size="16" font-weight="bold" fill="#0f172a">3'</text>
      <text x="260" y="63" text-anchor="middle" font-size="12" font-weight="bold" fill="#0f172a">A — T</text>
      <text x="260" y="175" text-anchor="middle" font-size="12" font-weight="bold" fill="#0f172a">G ≡ C</text>
      <text x="260" y="307" text-anchor="middle" font-size="12" font-weight="bold" fill="#0f172a">T — A</text>
    `,
    pins: [
      { label: '1', lx: 85, ly: 100, tx: 240, ty: 100 },
      { label: '2', lx: 615, ly: 195, tx: 425, ty: 195 },
    ],
  },
}

function applyBioTemplate(key) {
  if (!key || !BIO_TEMPLATE_SVGS[key]) return
  const tpl = BIO_TEMPLATE_SVGS[key]
  diagramTitle.value = tpl.title
  bgDataUrl.value = buildSvgDataUrl(tpl.svg, 520, 400)
  imgRect.value = { x: 90, y: 30, w: 520, h: 400 }
  masks.value = []
  annotations.value = (tpl.pins || []).map((p) => ({
    id: seq++,
    ...p,
  }))
  selectedId.value = null
}

function loadImageToStage(dataUrl, fallbackTitle = '') {
  bgDataUrl.value = dataUrl
  if (fallbackTitle && (!diagramTitle.value || diagramTitle.value === 'رسم تشريحي مؤشّر (أحياء)')) {
    diagramTitle.value = fallbackTitle
  }
  const img = new Image()
  img.onload = () => {
    const ratio = img.width / Math.max(1, img.height)
    const maxW = 520
    const maxH = 420
    let w = maxW
    let h = w / ratio
    if (h > maxH) {
      h = maxH
      w = h * ratio
    }
    imgRect.value = {
      x: Math.round((canvasW.value - w) / 2),
      y: Math.round((canvasH.value - h) / 2),
      w: Math.round(w),
      h: Math.round(h),
    }
  }
  img.src = dataUrl
}

function onLocalImagePick(evt) {
  const file = evt.target.files?.[0]
  if (!file) return
  const cleanName = file.name.replace(/\.[^.]+$/, '')
  const reader = new FileReader()
  reader.onload = (e) => loadImageToStage(e.target.result, cleanName)
  reader.readAsDataURL(file)
}

async function onArchiveImageSelected(asset) {
  if (!asset?.file_url) return
  try {
    const resp = await fetch(asset.file_url)
    const blob = await resp.blob()
    const reader = new FileReader()
    reader.onload = (e) => loadImageToStage(e.target.result, asset.title || '')
    reader.readAsDataURL(blob)
  } catch {
    loadImageToStage(asset.file_url, asset.title || '')
  }
}

function addPin(kind) {
  const idx = annotations.value.length
  const label = kind === 'letter' ? (arabicLetters[idx] || String(idx + 1)) : String(idx + 1)
  const yPos = 60 + (idx % 7) * 52
  const isRight = idx % 2 === 0
  const id = seq++
  annotations.value.push({
    id,
    label,
    lx: isRight ? 645 : 55,
    ly: yPos,
    tx: isRight ? 420 : 280,
    ty: yPos + 15,
  })
  selectedId.value = id
}

function addMaskBox() {
  const id = seq++
  masks.value.push({
    id,
    x: 290,
    y: 160 + (masks.value.length % 5) * 35,
    w: 95,
    h: 26,
  })
  selectedId.value = id
}

function deleteSelected() {
  if (!selectedId.value) return
  annotations.value = annotations.value.filter((a) => a.id !== selectedId.value)
  masks.value = masks.value.filter((m) => m.id !== selectedId.value)
  selectedId.value = null
}

function clearAnnotations() {
  annotations.value = []
  masks.value = []
  selectedId.value = null
}

function getSvgPt(evt) {
  const svg = bioSvgRef.value
  const pt = svg.createSVGPoint()
  pt.x = evt.clientX
  pt.y = evt.clientY
  return pt.matrixTransform(svg.getScreenCTM().inverse())
}

function startDrag(evt, item, mode) {
  selectedId.value = item.id
  const p = getSvgPt(evt)
  dragState.value = { item, mode, startX: p.x, startY: p.y, orig: { ...item } }
}

function onPointerMove(evt) {
  if (!dragState.value) return
  const p = getSvgPt(evt)
  const { item, mode, startX, startY, orig } = dragState.value
  const dx = p.x - startX
  const dy = p.y - startY
  if (mode === 'badge') {
    item.lx = Math.round(orig.lx + dx)
    item.ly = Math.round(orig.ly + dy)
  } else if (mode === 'tip') {
    item.tx = Math.round(orig.tx + dx)
    item.ty = Math.round(orig.ty + dy)
  } else if (mode === 'mask') {
    item.x = Math.round(orig.x + dx)
    item.y = Math.round(orig.y + dy)
  } else if (mode === 'mask-resize') {
    item.w = Math.max(24, Math.round(orig.w + dx))
    item.h = Math.max(16, Math.round(orig.h + dy))
  }
}

function onPointerUp() {
  dragState.value = null
}

async function exportAnnotatedBiology() {
  if (!bioSvgRef.value || !bgDataUrl.value) return
  saving.value = true
  try {
    selectedId.value = null
    const blob = await svgElementToPngBlob(bioSvgRef.value, 1400, 920)
    const asset = await uploadStudioImageToArchive({
      blob,
      filename: `bio_annotated_${Date.now()}.png`,
      title: diagramTitle.value.trim() || 'رسم أحياء مؤشّر',
      assetType: 'annotated_bio',
      tags: 'أحياء, تشريح, رسم مؤشّر',
      sourceMetadata: { studio: 'bio_annotator', annotations: annotations.value, masks: masks.value },
      academicContext: props.academicContext,
    })
    emit('saved', asset)
    closeDialog()
  } finally {
    saving.value = false
  }
}

// ── Punnett Square Builder ──
const crossPreset = ref('mono')
const crossType = ref('mono')
const parent1 = ref('Aa')
const parent2 = ref('Aa')
const blankCellsForStudent = ref(false)

const crossPresets = [
  { text: 'تهجين أحادي الصفة (Aa × Aa)', value: 'mono' },
  { text: 'تهجين ثنائي الصفة (AaBb × AaBb)', value: 'di' },
  { text: 'تزاوج اختباري (Aa × aa)', value: 'test' },
  { text: 'صفات مرتبطة بالجنس (XHXh × XHY)', value: 'sex_linked' },
]

const geneticsSymbols = [
  { label: '♂ (ذكر)', value: '♂' },
  { label: '♀ (أنثى)', value: '♀' },
  { label: '× (تزاوج)', value: ' × ' },
  { label: 'P (الآباء)', value: 'P' },
  { label: 'F₁ (الجيل الأول)', value: 'F₁' },
  { label: 'F₂ (الجيل الثاني)', value: 'F₂' },
  { label: '2n → n (انقسام منصف)', value: '2n → n' },
  { label: "5' → 3' (DNA)", value: "5' → 3'" },
]

function applyCrossPreset(val) {
  if (val === 'di') {
    crossType.value = 'di'
    parent1.value = 'AaBb'
    parent2.value = 'AaBb'
  } else if (val === 'test') {
    crossType.value = 'mono'
    parent1.value = 'Aa'
    parent2.value = 'aa'
  } else if (val === 'sex_linked') {
    crossType.value = 'sex'
    parent1.value = 'XᴴY'
    parent2.value = 'XᴴXʰ'
  } else {
    crossType.value = 'mono'
    parent1.value = 'Aa'
    parent2.value = 'Aa'
  }
}

function extractGametes(genotype, type) {
  const clean = (genotype || '').replace(/\s+/g, '')
  if (type === 'sex') {
    // Split tokens like Xᴴ, Xʰ, Y
    const tokens = clean.match(/[A-Za-z][ᴴʰᴬᴮ⁰¹²³⁺⁻]?/g) || ['Xᴴ', 'Y']
    return tokens.slice(0, 2)
  }
  if (type === 'di' && clean.length >= 4) {
    const a1 = clean[0], a2 = clean[1], b1 = clean[2], b2 = clean[3]
    return [a1 + b1, a1 + b2, a2 + b1, a2 + b2]
  }
  const c1 = clean[0] || 'A'
  const c2 = clean[1] || 'a'
  return [c1, c2]
}

function combineGametes(g1, g2) {
  if (crossType.value === 'sex') {
    return g1 === 'Y' ? g2 + g1 : g1 + g2
  }
  if (g1.length === 2 && g2.length === 2) {
    const pA = [g1[0], g2[0]].sort().join('')
    const pB = [g1[1], g2[1]].sort().join('')
    return pA + pB
  }
  return [g1, g2].sort().join('')
}

const gametes1 = computed(() => extractGametes(parent1.value, crossType.value))
const gametes2 = computed(() => extractGametes(parent2.value, crossType.value))

function insertPunnettMarkdown() {
  const g1 = gametes1.value
  const g2 = gametes2.value
  const header = `| ♂ / ♀ | ${g1.join(' | ')} |`
  const sep = `|${['---', ...g1.map(() => '---')].join('|')}|`
  const rows = g2.map((rGam) => {
    const cells = g1.map((cGam) => (blankCellsForStudent.value ? '؟' : combineGametes(cGam, rGam)))
    return `| **${rGam}** | ${cells.join(' | ')} |`
  })
  const mdTable = `\n${header}\n${sep}\n${rows.join('\n')}\n`
  emit('insert-text', mdTable)
  closeDialog()
}

const closeDialog = () => emit('update:modelValue', false)
</script>

<style scoped>
.border-dashed {
  border: 2px dashed rgba(var(--v-border-color), 0.35);
}
.bg-surface-soft {
  background: rgba(var(--v-theme-on-surface), 0.025);
}
.bio-stage-wrap {
  background: #ffffff;
}
.bio-svg-canvas {
  width: 100%;
  height: 395px;
  display: block;
  user-select: none;
}
.draggable-el {
  cursor: move;
}
.punnett-preview-table {
  border-collapse: collapse;
  min-width: 280px;
}
.punnett-preview-table th,
.punnett-preview-table td {
  border: 1.5px solid #334155;
  padding: 8px 16px;
  font-weight: 700;
  font-size: 15px;
}
.punnett-preview-table th {
  background: #f1f5f9;
}
</style>
