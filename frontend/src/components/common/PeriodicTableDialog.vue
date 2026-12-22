<template>
  <custom-dialog
    :model-value="modelValue"
    @update:model-value="$emit('update:modelValue', $event)"
    title="الجدول الدوري (118 عنصراً) والتفاعلات الكيميائية"
    width="min(1120px, 96vw)"
    height="90vh"
  >
    <div v-if="loading" class="pa-8 text-center">
      <v-progress-circular indeterminate color="primary" size="40" class="mb-3" />
      <div class="text-body-2 font-weight-bold">جاري تحميل الجدول الدوري المحلي (118 عنصراً)...</div>
    </div>

    <v-alert v-else-if="loadError" type="error" variant="tonal" rounded="lg" class="mb-3">
      {{ loadError }}
    </v-alert>

    <div v-else>
      <v-tabs v-model="activeTab" color="primary" density="compact" show-arrows class="mb-3 border-b">
        <v-tab value="table" prepend-icon="mdi-periodic-table">الجدول الدوري (118 عنصراً)</v-tab>
        <v-tab value="reactions" prepend-icon="mdi-flask-outline">التفاعلات الكيميائية (Offline)</v-tab>
        <v-tab value="pubchem" prepend-icon="mdi-earth">بحث الإنترنت (PubChem)</v-tab>
      </v-tabs>

      <!-- TAB 1: FULL 118-ELEMENT PERIODIC TABLE -->
      <div v-if="activeTab === 'table'">
        <v-row dense class="align-center mb-2">
          <v-col cols="12" sm="5">
            <custom-text-field
              v-model="searchQuery"
              label="ابحث باسم العنصر أو رمزه أو عدده الذري (مثال: أكسجين، O، 8)"
              icon="magnify"
              clearable
            />
          </v-col>
          <auto-list
            v-model="categoryFilter"
            name="LocalTextOption"
            :objects="categoryOptions"
            label="تصفية الفئة"
            cols="4"
            :add="false"
          />
          <v-col cols="12" sm="3" class="d-flex align-center justify-end gap-2">
            <v-btn-toggle v-model="bohrStyle" mandatory density="compact" color="primary" variant="outlined" rounded="lg">
              <v-btn value="color" size="x-small">ملوّن</v-btn>
              <v-btn value="bw" size="x-small">أبيض / أسود</v-btn>
            </v-btn-toggle>
          </v-col>
        </v-row>

        <!-- 18-Column Periodic Table Grid -->
        <div class="pt-scroll-wrap rounded-xl border pa-2 mb-3">
          <div class="pt-grid">
            <button
              v-for="el in elements"
              :key="el.number"
              type="button"
              class="pt-cell"
              :class="{
                'is-selected': selectedElement && selectedElement.number === el.number,
                'is-dimmed': !matchedNumbers.has(el.number),
              }"
              :style="{
                gridColumn: el.xpos,
                gridRow: el.ypos,
                backgroundColor: el.bg,
                borderColor: selectedElement && selectedElement.number === el.number ? '#0f172a' : el.border,
              }"
              :title="`${el.number} - ${el.nameAr} (${el.nameEn})`"
              @click="selectedElement = el"
            >
              <span class="pt-num">{{ el.number }}</span>
              <span class="pt-sym" :style="{ color: el.color }">{{ el.symbol }}</span>
              <span class="pt-ar">{{ el.nameAr }}</span>
            </button>
          </div>
        </div>

        <!-- Selected Element Inspector + Live 2D Bohr Shell SVG -->
        <div v-if="selectedElement" class="element-inspector rounded-xl border pa-3">
          <v-row dense class="align-center">
            <v-col cols="12" md="6">
              <div class="d-flex align-center gap-3 mb-2">
                <div
                  class="el-hero-tile d-flex flex-column align-center justify-center rounded-lg border"
                  :style="{ backgroundColor: selectedElement.bg, borderColor: selectedElement.border, color: selectedElement.color }"
                >
                  <span class="text-caption">{{ selectedElement.number }}</span>
                  <span class="text-h5 font-weight-bold lh-1">{{ selectedElement.symbol }}</span>
                  <span class="text-caption">{{ selectedElement.atomicMass.toFixed(2) }}</span>
                </div>
                <div>
                  <div class="text-subtitle-1 font-weight-bold">
                    {{ selectedElement.nameAr }} <span class="text-medium-emphasis">({{ selectedElement.nameEn }})</span>
                  </div>
                  <div class="d-flex align-center flex-wrap gap-1 mt-1">
                    <v-chip size="x-small" color="info" variant="tonal" label class="font-weight-regular">
                      {{ selectedElement.categoryAr }}
                    </v-chip>
                    <v-chip size="x-small" color="secondary" variant="tonal" label class="font-weight-regular">
                      {{ selectedElement.phaseAr }}
                    </v-chip>
                    <v-chip size="x-small" color="secondary" variant="tonal" label class="font-weight-regular">
                      دورة {{ selectedElement.period }} • مجموعة {{ selectedElement.group ?? '—' }}
                    </v-chip>
                  </div>
                </div>
              </div>

              <div class="el-props-grid text-caption mb-3">
                <div><strong>البروتونات (p⁺):</strong> {{ selectedElement.number }}</div>
                <div><strong>النيوترونات (n⁰):</strong> {{ selectedElement.neutrons }}</div>
                <div><strong>الكتلة الذرية:</strong> {{ selectedElement.atomicMass }}</div>
                <div><strong>السالبية الكهربائية:</strong> {{ selectedElement.electronegativity }}</div>
                <div class="grid-span-2">
                  <strong>التوزيع الإلكتروني:</strong>
                  <span dir="ltr" class="d-inline-block ms-1 font-mono">{{ selectedElement.electronConfig }}</span>
                </div>
                <div class="grid-span-2">
                  <strong>مستويات الطاقة:</strong>
                  <span dir="ltr" class="d-inline-block ms-1 font-mono">{{ bohrLayout.distributionText }}</span>
                </div>
              </div>

              <div class="d-flex align-center flex-wrap gap-2">
                <custom-btn
                  type="save"
                  label="حفظ ذرة العنصر وإدراجها"
                  icon="mdi-image-plus-outline"
                  color="primary"
                  variant="flat"
                  :loading="savingAtom"
                  :click="saveBohr2DToArchive"
                />
                <v-btn
                  size="small"
                  color="secondary"
                  variant="tonal"
                  rounded="lg"
                  prepend-icon="mdi-cube-scan"
                  @click="openIn3DStudio"
                >
                  فتح في استوديو 3D
                </v-btn>
                <v-btn
                  size="small"
                  color="secondary"
                  variant="outlined"
                  rounded="lg"
                  prepend-icon="mdi-code-tags"
                  @click="insertSymbol(false)"
                >
                  إدراج الرمز ({{ selectedElement.symbol }})
                </v-btn>
                <v-btn
                  size="small"
                  color="secondary"
                  variant="outlined"
                  rounded="lg"
                  @click="insertSymbol(true)"
                >
                  رمز بالعدد الذري والكتلي
                </v-btn>
              </div>
            </v-col>

            <v-col cols="12" md="6">
              <div class="bohr-stage rounded-xl border bg-white text-center pa-2">
                <svg
                  ref="bohrSvgRef"
                  xmlns="http://www.w3.org/2000/svg"
                  viewBox="0 0 640 460"
                  width="100%"
                  style="max-height: 255px; display: block; margin: 0 auto;"
                >
                  <rect width="640" height="460" fill="#ffffff" />
                  <circle
                    v-for="ring in bohrLayout.rings"
                    :key="`r-${ring.letter}`"
                    :cx="bohrLayout.cx"
                    :cy="bohrLayout.cy"
                    :r="ring.radius"
                    fill="none"
                    :stroke="bohrLayout.ringStroke"
                    stroke-width="2"
                  />
                  <g v-for="ring in bohrLayout.rings" :key="`el-${ring.letter}`">
                    <circle
                      v-for="(ePt, idx) in ring.electrons"
                      :key="`e-${ring.letter}-${idx}`"
                      :cx="ePt.x"
                      :cy="ePt.y"
                      r="8"
                      :fill="bohrLayout.electronFill"
                      stroke="#ffffff"
                      stroke-width="1.5"
                    />
                  </g>
                  <circle :cx="bohrLayout.cx" :cy="bohrLayout.cy" r="34" :fill="bohrLayout.nucleusFill" />
                  <text :x="bohrLayout.cx" :y="bohrLayout.cy - 4" text-anchor="middle" fill="#ffffff" font-family="Tajawal, Arial, sans-serif" font-size="22" font-weight="700">
                    {{ selectedElement.symbol }}
                  </text>
                  <text :x="bohrLayout.cx" :y="bohrLayout.cy + 16" text-anchor="middle" fill="#ffffff" font-family="Tajawal, Arial, sans-serif" font-size="11" font-weight="600">
                    {{ selectedElement.number }}p⁺ {{ selectedElement.neutrons }}n⁰
                  </text>
                  <text x="320" y="438" text-anchor="middle" fill="#0f172a" font-family="Tajawal, Arial, sans-serif" font-size="18" font-weight="700" direction="rtl">
                    ذرة {{ selectedElement.nameAr }} ({{ selectedElement.symbol }}) — {{ bohrLayout.distributionText }}
                  </text>
                </svg>
              </div>
            </v-col>
          </v-row>
        </div>
      </div>

      <!-- TAB 2 & TAB 3: OFFLINE REACTIONS + PUBCHEM ONLINE SEARCH -->
      <ReactionExplorerTab
        v-else
        :mode="activeTab"
        :academic-context="academicContext"
        @insert-text="handleInsertText"
        @saved="handleSavedAsset"
      />
    </div>

    <template #actions>
      <v-btn variant="text" color="secondary" class="font-weight-bold" @click="closeDialog">إغلاق</v-btn>
    </template>
  </custom-dialog>
</template>

<script setup>
import { ref, computed, watch } from 'vue'
import {
  loadPeriodicTable,
  filterElements,
  buildElementLatex,
  computeBohr2DLayout,
  CATEGORY_FILTER_OPTIONS,
} from '@/utils/periodicTableData'
import { svgElementToPngBlob, uploadStudioImageToArchive } from '@/utils/mediaArchiveUpload'
import ReactionExplorerTab from '@/components/common/ReactionExplorerTab.vue'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  academicContext: { type: Object, default: () => ({}) },
})
const emit = defineEmits(['update:modelValue', 'insert-text', 'saved', 'open-3d-element'])

const activeTab = ref('table')
const loading = ref(false)
const loadError = ref('')
const elements = ref([])
const selectedElement = ref(null)
const searchQuery = ref('')
const categoryFilter = ref('all')
const bohrStyle = ref('color')
const bohrSvgRef = ref(null)
const savingAtom = ref(false)
const categoryOptions = CATEGORY_FILTER_OPTIONS

watch(
  () => props.modelValue,
  async (opened) => {
    if (!opened || elements.value.length) return
    loading.value = true
    loadError.value = ''
    try {
      elements.value = await loadPeriodicTable()
      // Default selection: Oxygen (O) — atomic number 8!
      selectedElement.value = elements.value.find((e) => e.number === 8) || elements.value[0]
    } catch (err) {
      loadError.value = err?.message || 'تعذر تحميل الجدول الدوري'
    } finally {
      loading.value = false
    }
  }
)

const matchedNumbers = computed(() =>
  new Set(filterElements(elements.value, searchQuery.value, categoryFilter.value).map((e) => e.number))
)

const bohrLayout = computed(() =>
  computeBohr2DLayout(selectedElement.value, { isBw: bohrStyle.value === 'bw' })
)

function insertSymbol(withIsotope) {
  const latex = buildElementLatex(selectedElement.value, { withIsotope })
  if (!latex) return
  emit('insert-text', latex)
  closeDialog()
}

function openIn3DStudio() {
  if (!selectedElement.value) return
  emit('open-3d-element', selectedElement.value)
  closeDialog()
}

async function saveBohr2DToArchive() {
  if (!bohrSvgRef.value || !selectedElement.value) return
  savingAtom.value = true
  try {
    const el = selectedElement.value
    const blob = await svgElementToPngBlob(bohrSvgRef.value, 1280, 920)
    const asset = await uploadStudioImageToArchive({
      blob,
      filename: `atom_${el.symbol}_${el.number}_${Date.now()}.png`,
      title: `ذرة ${el.nameAr} (${el.symbol}) — توزيع الإلكترونات`,
      assetType: 'chem_structure',
      tags: `الجدول الدوري, ذرة, ${el.nameAr}, ${el.symbol}`,
      sourceMetadata: { studio: 'periodic_table_2d', atomicNumber: el.number, symbol: el.symbol },
      academicContext: props.academicContext,
    })
    emit('saved', asset)
    closeDialog()
  } finally {
    savingAtom.value = false
  }
}

const handleInsertText = (snippet) => {
  emit('insert-text', snippet)
  closeDialog()
}
const handleSavedAsset = (asset) => {
  emit('saved', asset)
  closeDialog()
}
const closeDialog = () => emit('update:modelValue', false)
</script>

<style scoped>
.pt-scroll-wrap {
  overflow-x: auto;
  background: rgba(var(--v-theme-on-surface), 0.02);
}
.pt-grid {
  display: grid;
  grid-template-columns: repeat(18, minmax(46px, 1fr));
  grid-template-rows: repeat(10, auto);
  gap: 3px;
  min-width: 880px;
}
.pt-cell {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 3px 2px;
  min-height: 46px;
  border: 1px solid #cbd5e1;
  border-radius: 6px;
  cursor: pointer;
  transition: transform 0.1s ease, opacity 0.15s ease;
  color: #0f172a;
}
.pt-cell:hover { transform: scale(1.06); z-index: 2; }
.pt-cell.is-selected { border-width: 2px; box-shadow: 0 0 0 2px rgba(29, 78, 216, 0.25); z-index: 3; }
.pt-cell.is-dimmed { opacity: 0.2; }
.pt-num { font-size: 9px !important; line-height: 1; color: #475569; }
.pt-sym { font-size: 14px !important; font-weight: 700; line-height: 1.15; }
.pt-ar { font-size: 8px !important; line-height: 1.1; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 100%; }
.element-inspector { background: rgb(var(--v-theme-surface)); }
.el-hero-tile { width: 76px; height: 76px; flex-shrink: 0; }
.el-props-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 4px 12px; }
.grid-span-2 { grid-column: span 2; }
.font-mono { font-family: ui-monospace, monospace !important; }
.lh-1 { line-height: 1.1; }
</style>
