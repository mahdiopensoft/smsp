<template>
  <custom-dialog
    :model-value="modelValue"
    @update:model-value="$emit('update:modelValue', $event)"
    title="استوديو الفيزياء والجسيمات 2D (دوائر RLC، ميكانيكا، جسيمات ومجالات، ذرة بور، بصريات)"
    width="1080"
    height="88vh"
  >
    <div>
      <!-- Top Row: Title + Quick Presets + Tools -->
      <v-row dense class="align-center mb-2">
        <v-col cols="12" sm="4">
          <custom-text-field
            v-model="diagramTitle"
            label="عنوان المخطط" :max-length="100" :counter="100" :rules="[$required, $max_length(100)]"
            @update:model-value="userEditedTitle = true"
          />
        </v-col>
        <auto-list
          v-model="selectedPreset"
          name="LocalTextOption"
          :objects="presetOptions"
          label="قوالب فيزيائية جاهزة"
          cols="5"
          :add="false"
          @update:model-value="applyPreset"
        />
        <v-col cols="12" sm="3" class="d-flex align-center justify-end gap-1">
          <v-btn size="small" variant="tonal" color="primary" icon="mdi-content-copy" title="تكرار المحدد" :disabled="!selectedItem" @click="duplicateSelected" />
          <v-btn size="small" variant="tonal" color="primary" icon="mdi-rotate-right" title="تدوير 45°" :disabled="!selectedItem" @click="rotateSelected(45)" />
          <v-btn size="small" variant="tonal" color="error" icon="mdi-delete-outline" title="حذف المحدد" :disabled="!selectedItem" @click="deleteSelected" />
          <v-btn size="small" variant="text" color="error" prepend-icon="mdi-eraser" @click="clearCanvas">
            مسح
          </v-btn>
        </v-col>
      </v-row>

      <!-- Palette Tabs: Electricity / Mechanics / Particles & Fields / Optics -->
      <v-tabs v-model="paletteTab" color="primary" density="compact" class="mb-2 border-b">
        <v-tab value="electric" prepend-icon="mdi-flash">الدوائر الكهربائية و RLC</v-tab>
        <v-tab value="mechanics" prepend-icon="mdi-axis-arrow">الميكانيكا والقوى</v-tab>
        <v-tab value="particles" prepend-icon="mdi-atom">الجسيمات والمجالات والذرة</v-tab>
        <v-tab value="optics" prepend-icon="mdi-flare">البصريات والموجات</v-tab>
      </v-tabs>

      <div class="d-flex flex-wrap gap-2 mb-3 pa-2 rounded-xl border bg-surface-soft">
        <v-btn
          v-for="tool in activeTools"
          :key="tool.type"
          size="small"
          variant="outlined"
          color="primary"
          class="font-weight-bold"
          :prepend-icon="tool.icon"
          @click="addElement(tool)"
        >
          {{ tool.label }}
        </v-btn>
      </div>

      <!-- Selected Item Inspector -->
      <div v-if="selectedItem" class="inspector-bar d-flex align-center flex-wrap ga-2 mb-2 pa-2 px-3 rounded-lg bg-primary-soft border">
        <span class="text-caption font-weight-bold text-primary flex-shrink-0">تعديل المحدد:</span>
        <div class="inspector-field">
          <custom-text-field v-model="selectedItem.label" label="التسمية (مثال: R₁ = 4 Ω أو +q أو F = 20 N)" :max-length="100" :counter="100" :rules="[$max_length(100)]" hide-details="auto" />
        </div>
        <div class="d-flex align-center flex-wrap ga-1">
          <v-btn size="small" height="38" variant="tonal" color="primary" @click="selectedItem.scale = Math.min(2.2, +(selectedItem.scale + 0.15).toFixed(2))">تكبير +</v-btn>
          <v-btn size="small" height="38" variant="tonal" color="primary" @click="selectedItem.scale = Math.max(0.45, +(selectedItem.scale - 0.15).toFixed(2))">تصغير -</v-btn>
          <v-btn size="small" height="38" variant="tonal" color="secondary" @click="rotateSelected(15)">+15°</v-btn>
          <v-btn size="small" height="38" variant="tonal" color="secondary" @click="rotateSelected(45)">+45°</v-btn>
          <v-btn size="small" height="38" variant="tonal" color="indigo" @click="duplicateSelected">تكرار</v-btn>
        </div>
      </div>

      <!-- Interactive SVG Drawing Canvas (Drag & Drop) -->
      <div class="canvas-shell rounded-xl border overflow-hidden">
        <svg
          ref="svgCanvasRef"
          viewBox="0 0 700 420"
          class="physics-svg-canvas"
          @pointermove="onPointerMove"
          @pointerup="onPointerUp"
          @pointerleave="onPointerUp"
          @pointerdown.self="selectedId = null"
        >
          <defs>
            <marker id="physArrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
              <path d="M 0 1 L 10 5 L 0 9 z" fill="#0f172a" />
            </marker>
          </defs>

          <!-- Draggable Physics Elements -->
          <g
            v-for="el in elements"
            :key="el.id"
            :transform="`translate(${el.x}, ${el.y}) rotate(${el.rotation}) scale(${el.scale})`"
            class="phys-draggable"
            @pointerdown.stop="startDrag($event, el)"
          >
            <!-- Selection Halo (editor-only) -->
            <rect
              v-if="selectedId === el.id"
              x="-56"
              y="-38"
              width="112"
              height="76"
              rx="8"
              fill="rgba(29, 78, 216, 0.08)"
              stroke="#1d4ed8"
              stroke-dasharray="4 3"
              stroke-width="1.3"
              data-editor-only="true"
            />

            <!-- Resistor -->
            <g v-if="el.type === 'resistor'">
              <line x1="-46" y1="0" x2="-28" y2="0" stroke="#0f172a" stroke-width="2.2" />
              <polyline points="-28,0 -23,-11 -14,11 -5,-11 4,11 13,-11 22,11 28,0" fill="none" stroke="#0f172a" stroke-width="2.2" stroke-linejoin="round" />
              <line x1="28" y1="0" x2="46" y2="0" stroke="#0f172a" stroke-width="2.2" />
            </g>

            <!-- Inductor / Coil (L) -->
            <g v-else-if="el.type === 'inductor'">
              <line x1="-46" y1="0" x2="-30" y2="0" stroke="#0f172a" stroke-width="2.2" />
              <path d="M -30 0 A 7.5 11 0 0 1 -15 0 A 7.5 11 0 0 1 0 0 A 7.5 11 0 0 1 15 0 A 7.5 11 0 0 1 30 0" fill="none" stroke="#0f172a" stroke-width="2.3" />
              <line x1="30" y1="0" x2="46" y2="0" stroke="#0f172a" stroke-width="2.2" />
            </g>

            <!-- Battery DC -->
            <g v-else-if="el.type === 'battery'">
              <line x1="-42" y1="0" x2="-8" y2="0" stroke="#0f172a" stroke-width="2.2" />
              <line x1="-8" y1="-20" x2="-8" y2="20" stroke="#0f172a" stroke-width="2.4" />
              <line x1="6" y1="-11" x2="6" y2="11" stroke="#0f172a" stroke-width="4" />
              <line x1="6" y1="0" x2="42" y2="0" stroke="#0f172a" stroke-width="2.2" />
              <text x="-20" y="-12" font-size="13" font-weight="bold" fill="#0f172a">+</text>
              <text x="14" y="-12" font-size="14" font-weight="bold" fill="#0f172a">-</text>
            </g>

            <!-- AC Power Source -->
            <g v-else-if="el.type === 'ac_source'">
              <line x1="-42" y1="0" x2="-17" y2="0" stroke="#0f172a" stroke-width="2.2" />
              <circle cx="0" cy="0" r="17" fill="#fff" stroke="#0f172a" stroke-width="2.2" />
              <path d="M -10 0 Q -5 -10 0 0 T 10 0" fill="none" stroke="#0f172a" stroke-width="2.2" />
              <line x1="17" y1="0" x2="42" y2="0" stroke="#0f172a" stroke-width="2.2" />
            </g>

            <!-- Capacitor -->
            <g v-else-if="el.type === 'capacitor'">
              <line x1="-42" y1="0" x2="-7" y2="0" stroke="#0f172a" stroke-width="2.2" />
              <line x1="-7" y1="-19" x2="-7" y2="19" stroke="#0f172a" stroke-width="2.6" />
              <line x1="7" y1="-19" x2="7" y2="19" stroke="#0f172a" stroke-width="2.6" />
              <line x1="7" y1="0" x2="42" y2="0" stroke="#0f172a" stroke-width="2.2" />
            </g>

            <!-- Diode -->
            <g v-else-if="el.type === 'diode'">
              <line x1="-42" y1="0" x2="-12" y2="0" stroke="#0f172a" stroke-width="2.2" />
              <polygon points="-12,-13 12,0 -12,13" fill="#ffffff" stroke="#0f172a" stroke-width="2.2" />
              <line x1="12" y1="-14" x2="12" y2="14" stroke="#0f172a" stroke-width="2.8" />
              <line x1="12" y1="0" x2="42" y2="0" stroke="#0f172a" stroke-width="2.2" />
            </g>

            <!-- Ground -->
            <g v-else-if="el.type === 'ground'">
              <line x1="0" y1="-22" x2="0" y2="0" stroke="#0f172a" stroke-width="2.2" />
              <line x1="-18" y1="0" x2="18" y2="0" stroke="#0f172a" stroke-width="2.4" />
              <line x1="-12" y1="6" x2="12" y2="6" stroke="#0f172a" stroke-width="2.2" />
              <line x1="-5" y1="12" x2="5" y2="12" stroke="#0f172a" stroke-width="2" />
            </g>

            <!-- Switch -->
            <g v-else-if="el.type === 'switch'">
              <line x1="-42" y1="0" x2="-16" y2="0" stroke="#0f172a" stroke-width="2.2" />
              <circle cx="-16" cy="0" r="3.5" fill="#fff" stroke="#0f172a" stroke-width="2" />
              <line x1="-13" y1="-2" x2="15" y2="-16" stroke="#0f172a" stroke-width="2.2" />
              <circle cx="16" cy="0" r="3.5" fill="#fff" stroke="#0f172a" stroke-width="2" />
              <line x1="16" y1="0" x2="42" y2="0" stroke="#0f172a" stroke-width="2.2" />
            </g>

            <!-- Lamp -->
            <g v-else-if="el.type === 'lamp'">
              <line x1="-42" y1="0" x2="-16" y2="0" stroke="#0f172a" stroke-width="2.2" />
              <circle cx="0" cy="0" r="16" fill="#fff" stroke="#0f172a" stroke-width="2.2" />
              <line x1="-11" y1="-11" x2="11" y2="11" stroke="#0f172a" stroke-width="2" />
              <line x1="11" y1="-11" x2="-11" y2="11" stroke="#0f172a" stroke-width="2" />
              <line x1="16" y1="0" x2="42" y2="0" stroke="#0f172a" stroke-width="2.2" />
            </g>

            <!-- Ammeter / Voltmeter -->
            <g v-else-if="el.type === 'ammeter' || el.type === 'voltmeter'">
              <line x1="-42" y1="0" x2="-16" y2="0" stroke="#0f172a" stroke-width="2.2" />
              <circle cx="0" cy="0" r="16" fill="#fff" stroke="#0f172a" stroke-width="2.2" />
              <text x="0" y="5" text-anchor="middle" font-size="15" font-weight="bold" fill="#0f172a">
                {{ el.type === 'ammeter' ? 'A' : 'V' }}
              </text>
              <line x1="16" y1="0" x2="42" y2="0" stroke="#0f172a" stroke-width="2.2" />
            </g>

            <!-- Wire Segment -->
            <g v-else-if="el.type === 'wire'">
              <line x1="-48" y1="0" x2="48" y2="0" stroke="#0f172a" stroke-width="2.4" />
              <circle cx="-48" cy="0" r="3" fill="#0f172a" />
              <circle cx="48" cy="0" r="3" fill="#0f172a" />
            </g>

            <!-- Force / Velocity / Field Vector Arrow -->
            <g v-else-if="el.type === 'vector'">
              <line x1="-42" y1="0" x2="40" y2="0" stroke="#0f172a" stroke-width="2.6" marker-end="url(#physArrow)" />
            </g>

            <!-- Mass Block -->
            <g v-else-if="el.type === 'mass'">
              <rect x="-26" y="-20" width="52" height="40" rx="3" fill="#f1f5f9" stroke="#0f172a" stroke-width="2.2" />
            </g>

            <!-- Inclined Plane -->
            <g v-else-if="el.type === 'incline'">
              <polygon points="-60,28 60,28 60,-28" fill="#f8fafc" stroke="#0f172a" stroke-width="2.2" />
              <text x="-34" y="22" font-size="12" font-weight="bold" fill="#0f172a">θ</text>
            </g>

            <!-- Spring -->
            <g v-else-if="el.type === 'spring'">
              <line x1="-46" y1="0" x2="-30" y2="0" stroke="#0f172a" stroke-width="2" />
              <path d="M -30 0 C -26 -14 -20 -14 -18 0 C -16 14 -10 14 -8 0 C -6 -14 0 -14 2 0 C 4 14 10 14 12 0 C 14 -14 20 -14 22 0 L 30 0 L 46 0" fill="none" stroke="#0f172a" stroke-width="2" />
            </g>

            <!-- Pulley -->
            <g v-else-if="el.type === 'pulley'">
              <line x1="0" y1="-34" x2="0" y2="0" stroke="#0f172a" stroke-width="2.2" />
              <line x1="-22" y1="-34" x2="22" y2="-34" stroke="#0f172a" stroke-width="3" />
              <circle cx="0" cy="0" r="18" fill="#fff" stroke="#0f172a" stroke-width="2.2" />
              <circle cx="0" cy="0" r="3.5" fill="#0f172a" />
              <line x1="-18" y1="0" x2="-18" y2="55" stroke="#0f172a" stroke-width="1.8" />
              <line x1="18" y1="0" x2="18" y2="55" stroke="#0f172a" stroke-width="1.8" />
            </g>

            <!-- Positive Charge (+q) -->
            <g v-else-if="el.type === 'charge_pos'">
              <circle cx="0" cy="0" r="16" fill="#fef2f2" stroke="#b91c1c" stroke-width="2.4" />
              <line x1="-7" y1="0" x2="7" y2="0" stroke="#b91c1c" stroke-width="2.6" />
              <line x1="0" y1="-7" x2="0" y2="7" stroke="#b91c1c" stroke-width="2.6" />
            </g>

            <!-- Negative Charge (-q) -->
            <g v-else-if="el.type === 'charge_neg'">
              <circle cx="0" cy="0" r="16" fill="#eff6ff" stroke="#1d4ed8" stroke-width="2.4" />
              <line x1="-7" y1="0" x2="7" y2="0" stroke="#1d4ed8" stroke-width="2.6" />
            </g>

            <!-- Magnetic Field Into Page (⊗ B) -->
            <g v-else-if="el.type === 'bfield_in'">
              <circle cx="0" cy="0" r="14" fill="#ffffff" stroke="#0f172a" stroke-width="2" />
              <line x1="-8" y1="-8" x2="8" y2="8" stroke="#0f172a" stroke-width="2" />
              <line x1="8" y1="-8" x2="-8" y2="8" stroke="#0f172a" stroke-width="2" />
            </g>

            <!-- Magnetic Field Out of Page (⊙ B) -->
            <g v-else-if="el.type === 'bfield_out'">
              <circle cx="0" cy="0" r="14" fill="#ffffff" stroke="#0f172a" stroke-width="2" />
              <circle cx="0" cy="0" r="4" fill="#0f172a" />
            </g>

            <!-- Bar Magnet (N - S) -->
            <g v-else-if="el.type === 'magnet'">
              <rect x="-46" y="-14" width="46" height="28" fill="#fee2e2" stroke="#0f172a" stroke-width="2" />
              <rect x="0" y="-14" width="46" height="28" fill="#dbeafe" stroke="#0f172a" stroke-width="2" />
              <text x="-23" y="5" text-anchor="middle" font-size="14" font-weight="bold" fill="#0f172a">N</text>
              <text x="23" y="5" text-anchor="middle" font-size="14" font-weight="bold" fill="#0f172a">S</text>
            </g>

            <!-- Bohr Atom Orbitals -->
            <g v-else-if="el.type === 'bohr_atom'">
              <circle cx="0" cy="0" r="11" fill="#e2e8f0" stroke="#0f172a" stroke-width="2" />
              <text x="0" y="4" text-anchor="middle" font-size="11" font-weight="bold" fill="#0f172a">+</text>
              <circle cx="0" cy="0" r="28" fill="none" stroke="#0f172a" stroke-width="1.5" stroke-dasharray="4 3" />
              <circle cx="0" cy="0" r="48" fill="none" stroke="#0f172a" stroke-width="1.5" stroke-dasharray="4 3" />
              <circle cx="0" cy="0" r="68" fill="none" stroke="#0f172a" stroke-width="1.5" stroke-dasharray="4 3" />
              <circle cx="28" cy="0" r="4" fill="#1d4ed8" />
              <circle cx="-34" cy="-34" r="4" fill="#1d4ed8" />
              <circle cx="48" cy="48" r="4" fill="#1d4ed8" />
              <text x="3" y="-31" font-size="10" font-weight="bold" fill="#334155">n=1</text>
              <text x="3" y="-51" font-size="10" font-weight="bold" fill="#334155">n=2</text>
              <text x="3" y="-71" font-size="10" font-weight="bold" fill="#334155">n=3</text>
            </g>

            <!-- Sine Wave (λ) -->
            <g v-else-if="el.type === 'wave'">
              <line x1="-66" y1="0" x2="66" y2="0" stroke="#94a3b8" stroke-width="1.2" stroke-dasharray="4 3" />
              <path d="M -60 0 Q -45 -28 -30 0 T 0 0 T 30 0 T 60 0" fill="none" stroke="#0f172a" stroke-width="2.4" />
            </g>

            <!-- Convex / Concave Lens -->
            <g v-else-if="el.type === 'convex_lens'">
              <path d="M 0 -42 Q 16 0 0 42 Q -16 0 0 -42 Z" fill="rgba(186,230,253,0.45)" stroke="#0f172a" stroke-width="2" />
              <line x1="-55" y1="0" x2="55" y2="0" stroke="#64748b" stroke-width="1" stroke-dasharray="4 3" />
            </g>
            <g v-else-if="el.type === 'concave_lens'">
              <path d="M -12 -42 Q -2 0 -12 42 L 12 42 Q 2 0 12 -42 Z" fill="rgba(186,230,253,0.45)" stroke="#0f172a" stroke-width="2" />
              <line x1="-55" y1="0" x2="55" y2="0" stroke="#64748b" stroke-width="1" stroke-dasharray="4 3" />
            </g>

            <!-- Prism -->
            <g v-else-if="el.type === 'prism'">
              <polygon points="0,-34 -34,26 34,26" fill="rgba(226,232,240,0.45)" stroke="#0f172a" stroke-width="2.2" />
            </g>

            <!-- Text Label -->
            <g v-else-if="el.type === 'text'">
              <text x="0" y="5" text-anchor="middle" font-size="15" font-weight="bold" fill="#0f172a">{{ el.label }}</text>
            </g>

            <!-- Element Caption (for non-text elements) -->
            <text
              v-if="el.type !== 'text' && el.label"
              x="0"
              :y="el.type === 'mass' ? 5 : el.type === 'bohr_atom' ? 84 : -24"
              text-anchor="middle"
              font-size="13"
              font-weight="bold"
              fill="#0f172a"
            >
              {{ el.label }}
            </text>
          </g>
        </svg>
      </div>
      <div class="text-caption text-medium-emphasis mt-2">
        تلميح: اسحب أي عنصر بالماوس لترتيبه بدقة (يلتقط تلقائياً على الشبكة)، واضغط عليه لتغيير تسميته أو تكبيره أو تدويره، ثم احفظه كصورة طباعة عالية الدقة في أرشيف الدرس.
      </div>
    </div>

    <template #actions>
      <v-btn variant="text" color="secondary" class="font-weight-bold" @click="closeDialog">
        إلغاء
      </v-btn>
      <custom-btn
        type="save"
        label="حفظ في أرشيف الصور وإدراج في السؤال"
        icon="mdi-check-circle"
        color="primary"
        variant="flat"
        :loading="saving"
        :disabled="elements.length === 0"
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

const svgCanvasRef = ref(null)
const diagramTitle = ref('مخطط فيزيائي')
const userEditedTitle = ref(false)
const selectedPreset = ref(null)
const paletteTab = ref('electric')
const elements = ref([])
const selectedId = ref(null)
const saving = ref(false)
let nextId = 1

const dragging = ref(null)

const presetOptions = [
  { text: 'دائرة كهربائية على التوالي (بطارية + مقاومتان + أميتر)', value: 'series_circuit' },
  { text: 'دائرة تيار متردد RLC (مصدر متردد + R + L + C)', value: 'rlc_circuit' },
  { text: 'تحليل القوى على سطح مائل (كتلة + F + mg + N)', value: 'inclined_forces' },
  { text: 'بكرة ثابتة مع كتلتين (m₁ و m₂ + قوة الشد T)', value: 'pulley_masses' },
  { text: 'حركة جسيم مشحون (+q) داخل مجال مغناطيسي (⊗ B)', value: 'charged_particle_b' },
  { text: 'نموذج ذرة بور (مستويات الطاقة n=1,2,3 + انتقال فوتون)', value: 'bohr_atom' },
  { text: 'عدسة محدبة مع شعاع ضوئي وبؤرة F', value: 'optics_lens' },
]

const toolsByTab = {
  electric: [
    { type: 'battery', label: 'بطارية DC', icon: 'mdi-battery', defaultLabel: '12 V' },
    { type: 'ac_source', label: 'مصدر متردد ~', icon: 'mdi-sine-wave', defaultLabel: 'V(t)' },
    { type: 'resistor', label: 'مقاومة R', icon: 'mdi-resistor', defaultLabel: 'R = 4 Ω' },
    { type: 'inductor', label: 'ملف حث L', icon: 'mdi-current-ac', defaultLabel: 'L' },
    { type: 'capacitor', label: 'مكثف C', icon: 'mdi-pause', defaultLabel: 'C' },
    { type: 'diode', label: 'وصلة ثنائية (دايود)', icon: 'mdi-play-outline', defaultLabel: 'D' },
    { type: 'switch', label: 'مفتاح S', icon: 'mdi-electric-switch', defaultLabel: 'S' },
    { type: 'lamp', label: 'مصباح', icon: 'mdi-lightbulb-outline', defaultLabel: '' },
    { type: 'ammeter', label: 'أميتر A', icon: 'mdi-alpha-a-circle-outline', defaultLabel: '' },
    { type: 'voltmeter', label: 'فولتميتر V', icon: 'mdi-alpha-v-circle-outline', defaultLabel: '' },
    { type: 'ground', label: 'تأريض', icon: 'mdi-arrow-collapse-down', defaultLabel: '' },
    { type: 'wire', label: 'سلك توصيل', icon: 'mdi-minus', defaultLabel: '' },
    { type: 'text', label: 'نص / قيمة', icon: 'mdi-format-text', defaultLabel: 'I = 2 A' },
  ],
  mechanics: [
    { type: 'mass', label: 'كتلة m', icon: 'mdi-cube-outline', defaultLabel: 'm = 5 kg' },
    { type: 'vector', label: 'متجه قوة F', icon: 'mdi-arrow-right-bold', defaultLabel: 'F = 20 N' },
    { type: 'incline', label: 'سطح مائل', icon: 'mdi-triangle-outline', defaultLabel: 'θ = 30°' },
    { type: 'spring', label: 'نابض k', icon: 'mdi-sine-wave', defaultLabel: 'k' },
    { type: 'pulley', label: 'بكرة', icon: 'mdi-circle-double', defaultLabel: '' },
    { type: 'text', label: 'تسمية حرة', icon: 'mdi-format-text', defaultLabel: 'a = 2 m/s²' },
  ],
  particles: [
    { type: 'charge_pos', label: 'شحنة موجبة +q', icon: 'mdi-plus-circle-outline', defaultLabel: '+q' },
    { type: 'charge_neg', label: 'شحنة سالبة -q', icon: 'mdi-minus-circle-outline', defaultLabel: '-q' },
    { type: 'bfield_in', label: 'مجال للداخل ⊗ B', icon: 'mdi-close-circle-outline', defaultLabel: '' },
    { type: 'bfield_out', label: 'مجال للخارج ⊙ B', icon: 'mdi-record-circle-outline', defaultLabel: '' },
    { type: 'magnet', label: 'قضيب مغناطيسي N-S', icon: 'mdi-magnet', defaultLabel: '' },
    { type: 'bohr_atom', label: 'ذرة بور (مدارات)', icon: 'mdi-atom', defaultLabel: 'نموذج بور' },
    { type: 'vector', label: 'متجه سرعة / قوة', icon: 'mdi-arrow-right-bold', defaultLabel: 'v' },
    { type: 'text', label: 'تسمية / فوتون', icon: 'mdi-format-text', defaultLabel: 'E = hν' },
  ],
  optics: [
    { type: 'convex_lens', label: 'عدسة محدبة', icon: 'mdi-ellipse-outline', defaultLabel: 'عدسة محدبة' },
    { type: 'concave_lens', label: 'عدسة مقعرة', icon: 'mdi-vector-curve', defaultLabel: 'عدسة مقعرة' },
    { type: 'prism', label: 'منشور زجاجي', icon: 'mdi-triangle', defaultLabel: 'منشور' },
    { type: 'wave', label: 'موجة جيبية λ', icon: 'mdi-sine-wave', defaultLabel: 'λ' },
    { type: 'vector', label: 'شعاع ضوئي', icon: 'mdi-ray-start-arrow', defaultLabel: 'شعاع' },
    { type: 'text', label: 'تسمية بؤرة F', icon: 'mdi-format-text', defaultLabel: 'F' },
  ],
}

const activeTools = computed(() => toolsByTab[paletteTab.value] || [])
const selectedItem = computed(() => elements.value.find((e) => e.id === selectedId.value) || null)

function addElement(tool) {
  const id = nextId++
  const offset = (elements.value.length % 6) * 20
  elements.value.push({
    id,
    type: tool.type,
    label: tool.defaultLabel || '',
    x: 240 + offset,
    y: 160 + offset,
    rotation: 0,
    scale: 1,
  })
  selectedId.value = id
}

function setPresetTitle(presetTitle) {
  if (!userEditedTitle.value || !diagramTitle.value.trim() || diagramTitle.value.trim() === 'مخطط فيزيائي') {
    diagramTitle.value = presetTitle
  }
}

function applyPreset(key) {
  if (!key) return
  elements.value = []
  nextId = 1
  if (key === 'series_circuit') {
    setPresetTitle('دائرة كهربائية موصلة على التوالي')
    elements.value = [
      { id: nextId++, type: 'battery', label: '12 V', x: 350, y: 310, rotation: 0, scale: 1 },
      { id: nextId++, type: 'resistor', label: 'R₁ = 4 Ω', x: 250, y: 120, rotation: 0, scale: 1 },
      { id: nextId++, type: 'resistor', label: 'R₂ = 2 Ω', x: 450, y: 120, rotation: 0, scale: 1 },
      { id: nextId++, type: 'ammeter', label: 'I', x: 160, y: 215, rotation: 90, scale: 1 },
      { id: nextId++, type: 'switch', label: 'S', x: 540, y: 215, rotation: 90, scale: 1 },
      { id: nextId++, type: 'wire', label: '', x: 350, y: 120, rotation: 0, scale: 1.1 },
      { id: nextId++, type: 'wire', label: '', x: 230, y: 310, rotation: 0, scale: 1.5 },
      { id: nextId++, type: 'wire', label: '', x: 470, y: 310, rotation: 0, scale: 1.5 },
    ]
  } else if (key === 'rlc_circuit') {
    setPresetTitle('دائرة تيار متردد RLC على التوالي')
    elements.value = [
      { id: nextId++, type: 'ac_source', label: 'V = V₀ sin(ωt)', x: 350, y: 315, rotation: 0, scale: 1.1 },
      { id: nextId++, type: 'resistor', label: 'R', x: 220, y: 120, rotation: 0, scale: 1 },
      { id: nextId++, type: 'inductor', label: 'L', x: 350, y: 120, rotation: 0, scale: 1 },
      { id: nextId++, type: 'capacitor', label: 'C', x: 480, y: 120, rotation: 0, scale: 1 },
      { id: nextId++, type: 'wire', label: '', x: 155, y: 215, rotation: 90, scale: 2.0 },
      { id: nextId++, type: 'wire', label: '', x: 545, y: 215, rotation: 90, scale: 2.0 },
      { id: nextId++, type: 'wire', label: '', x: 230, y: 315, rotation: 0, scale: 1.55 },
      { id: nextId++, type: 'wire', label: '', x: 470, y: 315, rotation: 0, scale: 1.55 },
    ]
  } else if (key === 'inclined_forces') {
    setPresetTitle('تحليل القوى المؤثرة على جسم فوق سطح مائل')
    elements.value = [
      { id: nextId++, type: 'incline', label: '', x: 350, y: 280, rotation: 0, scale: 1.8 },
      { id: nextId++, type: 'mass', label: 'm', x: 350, y: 225, rotation: -25, scale: 1.0 },
      { id: nextId++, type: 'vector', label: 'F', x: 420, y: 190, rotation: -25, scale: 1.0 },
      { id: nextId++, type: 'vector', label: 'mg', x: 350, y: 285, rotation: 90, scale: 1.0 },
      { id: nextId++, type: 'vector', label: 'N', x: 325, y: 170, rotation: -115, scale: 0.95 },
    ]
  } else if (key === 'pulley_masses') {
    setPresetTitle('نظام بكرة ثابتة وكتلتين معلقتين')
    elements.value = [
      { id: nextId++, type: 'pulley', label: '', x: 350, y: 110, rotation: 0, scale: 1.5 },
      { id: nextId++, type: 'mass', label: 'm₁ = 3 kg', x: 323, y: 230, rotation: 0, scale: 1.0 },
      { id: nextId++, type: 'mass', label: 'm₂ = 5 kg', x: 377, y: 270, rotation: 0, scale: 1.05 },
      { id: nextId++, type: 'vector', label: 'T', x: 295, y: 175, rotation: -90, scale: 0.7 },
      { id: nextId++, type: 'vector', label: 'm₂g', x: 377, y: 335, rotation: 90, scale: 0.85 },
    ]
  } else if (key === 'charged_particle_b') {
    setPresetTitle('حركة جسيم مشحون داخل مجال مغناطيسي منتظم')
    elements.value = [
      { id: nextId++, type: 'bfield_in', label: '', x: 200, y: 120, rotation: 0, scale: 0.95 },
      { id: nextId++, type: 'bfield_in', label: '', x: 310, y: 120, rotation: 0, scale: 0.95 },
      { id: nextId++, type: 'bfield_in', label: '', x: 420, y: 120, rotation: 0, scale: 0.95 },
      { id: nextId++, type: 'bfield_in', label: '', x: 530, y: 120, rotation: 0, scale: 0.95 },
      { id: nextId++, type: 'bfield_in', label: '', x: 200, y: 280, rotation: 0, scale: 0.95 },
      { id: nextId++, type: 'bfield_in', label: '', x: 310, y: 280, rotation: 0, scale: 0.95 },
      { id: nextId++, type: 'bfield_in', label: '', x: 420, y: 280, rotation: 0, scale: 0.95 },
      { id: nextId++, type: 'bfield_in', label: '', x: 530, y: 280, rotation: 0, scale: 0.95 },
      { id: nextId++, type: 'charge_pos', label: '+q', x: 290, y: 205, rotation: 0, scale: 1.15 },
      { id: nextId++, type: 'vector', label: 'v', x: 365, y: 205, rotation: 0, scale: 1.1 },
      { id: nextId++, type: 'vector', label: 'F_B', x: 290, y: 140, rotation: -90, scale: 1.0 },
      { id: nextId++, type: 'text', label: 'مجال مغناطيسي منتظم B (للداخل ⊗)', x: 365, y: 60, rotation: 0, scale: 1 },
    ]
  } else if (key === 'bohr_atom') {
    setPresetTitle('انتقال الإلكترون بين مستويات الطاقة في ذرة بور')
    elements.value = [
      { id: nextId++, type: 'bohr_atom', label: 'ذرة الهيدروجين (نموذج بور)', x: 310, y: 210, rotation: 0, scale: 1.65 },
      { id: nextId++, type: 'wave', label: 'فوتون E = hν', x: 525, y: 155, rotation: -15, scale: 1.05 },
      { id: nextId++, type: 'vector', label: 'ΔE = E₃ - E₁', x: 455, y: 245, rotation: 0, scale: 0.95 },
    ]
  } else if (key === 'optics_lens') {
    setPresetTitle('انكسار الأشعة في عدسة محدبة')
    elements.value = [
      { id: nextId++, type: 'convex_lens', label: 'عدسة محدبة', x: 350, y: 210, rotation: 0, scale: 1.6 },
      { id: nextId++, type: 'vector', label: 'شعاع ساقط', x: 210, y: 170, rotation: 0, scale: 1.6 },
      { id: nextId++, type: 'vector', label: 'شعاع منكسر', x: 485, y: 195, rotation: 18, scale: 1.6 },
      { id: nextId++, type: 'text', label: 'F (البؤرة)', x: 520, y: 245, rotation: 0, scale: 1 },
    ]
  }
  selectedId.value = null
}

function getSvgPoint(evt) {
  const svg = svgCanvasRef.value
  const pt = svg.createSVGPoint()
  pt.x = evt.clientX
  pt.y = evt.clientY
  return pt.matrixTransform(svg.getScreenCTM().inverse())
}

function startDrag(evt, el) {
  selectedId.value = el.id
  const p = getSvgPoint(evt)
  dragging.value = { el, offsetX: p.x - el.x, offsetY: p.y - el.y }
}

function onPointerMove(evt) {
  if (!dragging.value) return
  const p = getSvgPoint(evt)
  dragging.value.el.x = Math.round((p.x - dragging.value.offsetX) / 5) * 5
  dragging.value.el.y = Math.round((p.y - dragging.value.offsetY) / 5) * 5
}

function onPointerUp() {
  dragging.value = null
}

function rotateSelected(deg = 45) {
  if (!selectedItem.value) return
  selectedItem.value.rotation = (selectedItem.value.rotation + deg) % 360
}

function duplicateSelected() {
  if (!selectedItem.value) return
  const copy = {
    ...selectedItem.value,
    id: nextId++,
    x: selectedItem.value.x + 25,
    y: selectedItem.value.y + 25,
  }
  elements.value.push(copy)
  selectedId.value = copy.id
}

function deleteSelected() {
  if (!selectedItem.value) return
  elements.value = elements.value.filter((e) => e.id !== selectedId.value)
  selectedId.value = null
}

function clearCanvas() {
  elements.value = []
  selectedId.value = null
}

async function exportAndAttach() {
  if (!svgCanvasRef.value || elements.value.length === 0) return
  saving.value = true
  try {
    selectedId.value = null
    const blob = await svgElementToPngBlob(svgCanvasRef.value, 1400, 840)
    const asset = await uploadStudioImageToArchive({
      blob,
      filename: `physics_${Date.now()}.png`,
      title: diagramTitle.value.trim() || 'مخطط فيزيائي 2D',
      assetType: 'physics_diagram',
      tags: 'فيزياء, جسيمات, مخطط 2D',
      sourceMetadata: { studio: 'physics_2d', elements: elements.value },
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
.bg-surface-soft { background: rgba(var(--v-theme-on-surface), 0.025); }
.bg-primary-soft { background: rgba(var(--v-theme-primary), 0.05); }
.inspector-field { flex: 1 1 260px; min-width: 220px; max-width: 440px; }
.inspector-field :deep(.v-col) { padding: 0 !important; max-width: 100% !important; flex-basis: 100% !important; }
.inspector-field :deep(.v-field), .inspector-field :deep(.v-field__input) { min-height: 38px !important; }
.inspector-field :deep(.v-field__input) { padding-top: 6px !important; padding-bottom: 6px !important; }
.canvas-shell {
  background-color: rgb(var(--v-theme-surface));
  background-image: linear-gradient(to right, rgba(var(--v-theme-on-surface), 0.08) 1px, transparent 1px), linear-gradient(to bottom, rgba(var(--v-theme-on-surface), 0.08) 1px, transparent 1px);
  background-size: 20px 20px;
}
.physics-svg-canvas { width: 100%; height: 390px; display: block; user-select: none; touch-action: none; }
:global(.v-theme--dark) .physics-svg-canvas { filter: invert(0.89) hue-rotate(180deg); }
.phys-draggable { cursor: move; }
</style>
