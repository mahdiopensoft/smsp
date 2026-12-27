<template>
  <custom-dialog
    :model-value="modelValue"
    @update:model-value="$emit('update:modelValue', $event)"
    title="الجدول الدوري (118 عنصراً) والتفاعلات وبناء المعادلات"
    width="min(1220px, 96vw)"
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
        <v-tab value="builder" prepend-icon="mdi-plus-box-outline">بناء المعادلة</v-tab>
        <v-tab value="reactions" prepend-icon="mdi-flask-outline">التفاعلات الكيميائية (76)</v-tab>
        <v-tab value="resources" prepend-icon="mdi-book-open-variant-outline">استخدامات ومصادر (أوفلاين)</v-tab>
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

        <!-- Clickable Textbook Color Legend Bar -->
        <div class="d-flex align-center flex-wrap gap-1 mb-2 px-1">
          <button
            v-for="cat in legendCategories"
            :key="cat.key"
            type="button"
            class="pt-legend-pill"
            :class="{ 'is-active': categoryFilter === cat.key, 'is-bw': isBw }"
            :style="isBw ? {} : { backgroundColor: cat.bg, borderColor: categoryFilter === cat.key ? '#0f172a' : cat.border, color: cat.color }"
            @click="categoryFilter = categoryFilter === cat.key ? 'all' : cat.key"
          >
            {{ cat.label }}
          </button>
        </div>

        <v-alert v-if="actionError" type="error" variant="tonal" density="compact" rounded="lg" class="mb-2 text-caption">
          {{ actionError }}
        </v-alert>

        <!-- 18-Column Universal LTR Periodic Table Grid (Group 1A Left → Group 8A Right) -->
        <div class="pt-scroll-wrap rounded-xl border pa-2 mb-3">
          <div class="pt-grid" :class="{ 'is-bw': isBw }" dir="ltr">
            <div v-for="gh in groupHeaders" :key="`g-${gh.col}`" class="pt-group-hdr" :style="{ gridColumn: gh.col + 1, gridRow: 1 }">
              <span>{{ gh.iupac }}</span><small>{{ gh.num }}</small>
            </div>
            <div v-for="pNum in 7" :key="`p-${pNum}`" class="pt-period-hdr" :style="{ gridColumn: 1, gridRow: pNum + 1 }">{{ pNum }}</div>
            <div class="pt-series-slot" :class="{ 'is-bw': isBw }" style="grid-column: 4; grid-row: 7; background: #fbcfe8; border-color: #f472b6; color: #9d174d;">57–71</div>
            <div class="pt-series-slot" :class="{ 'is-bw': isBw }" style="grid-column: 4; grid-row: 8; background: #fecdd3; border-color: #fb7185; color: #9f1239;">89–103</div>
            <div class="pt-series-lbl" style="grid-column: 1 / span 3; grid-row: 10;">لانثانيدات</div>
            <div class="pt-series-lbl" style="grid-column: 1 / span 3; grid-row: 11;">أكتينيدات</div>
            <button
              v-for="el in elements"
              :key="el.number"
              type="button"
              class="pt-cell"
              :class="{
                'is-selected': selectedElement && selectedElement.number === el.number,
                'is-dimmed': !matchedNumbers.has(el.number),
                'is-bw': isBw,
              }"
              :style="isBw
                ? { gridColumn: el.xpos + 1, gridRow: el.ypos + 1 }
                : { gridColumn: el.xpos + 1, gridRow: el.ypos + 1, backgroundColor: el.bg, borderColor: selectedElement && selectedElement.number === el.number ? '#0f172a' : el.border }"
              :title="`${el.number} - ${el.nameAr} (${el.nameEn})`"
              @click="selectedElement = el"
              @mouseenter="hoveredElement = el"
              @mouseleave="hoveredElement = null"
            >
              <span class="pt-num">{{ el.number }}</span>
              <span class="pt-sym" :style="isBw ? {} : { color: el.color }">{{ el.symbol }}</span>
              <span class="pt-ar">{{ el.nameAr }}</span>
            </button>
          </div>
        </div>

        <!-- Selected / Hovered Element Inspector + Live 2D Bohr Shell SVG + Real Photo -->
        <div v-if="displayElement" class="element-inspector rounded-xl border pa-3">
          <v-row dense class="align-stretch">
            <v-col cols="12" md="6" class="d-flex flex-column ga-3">
              <!-- Element Header -->
              <div class="d-flex align-center ga-3">
                <div
                  class="el-hero-tile d-flex flex-column align-center justify-center rounded-xl border"
                  :class="{ 'is-bw': isBw }"
                  :style="isBw ? {} : { backgroundColor: displayElement.bg, borderColor: displayElement.border, color: displayElement.color }"
                >
                  <span class="text-caption">{{ displayElement.number }}</span>
                  <span class="text-h5 font-weight-bold lh-1">{{ displayElement.symbol }}</span>
                  <span class="text-caption">{{ displayElement.atomicMass.toFixed(2) }}</span>
                </div>
                <div class="flex-grow-1">
                  <div class="text-subtitle-1 font-weight-bold mb-1">
                    {{ displayElement.nameAr }} <span class="text-medium-emphasis font-weight-regular">({{ displayElement.nameEn }})</span>
                  </div>
                  <div class="d-flex align-center flex-wrap ga-1">
                    <v-chip size="x-small" color="info" variant="tonal" label class="font-weight-regular">{{ displayElement.categoryAr }}</v-chip>
                    <v-chip size="x-small" color="secondary" variant="tonal" label class="font-weight-regular">{{ displayElement.phaseAr }}</v-chip>
                    <v-chip size="x-small" color="secondary" variant="tonal" label class="font-weight-regular">دورة {{ displayElement.period }} • مجموعة {{ displayElement.group ?? '—' }}</v-chip>
                  </div>
                </div>
              </div>

              <!-- 4 Clean Stat Cards -->
              <div class="el-stats-grid">
                <div class="el-stat-box">
                  <span class="el-stat-lbl">البروتونات (p⁺)</span>
                  <strong class="el-stat-val">{{ displayElement.number }}</strong>
                </div>
                <div class="el-stat-box">
                  <span class="el-stat-lbl">النيوترونات (n⁰)</span>
                  <strong class="el-stat-val">{{ displayElement.neutrons }}</strong>
                </div>
                <div class="el-stat-box">
                  <span class="el-stat-lbl">الكتلة الذرية</span>
                  <strong class="el-stat-val">{{ displayElement.atomicMass }}</strong>
                </div>
                <div class="el-stat-box">
                  <span class="el-stat-lbl">السالبية</span>
                  <strong class="el-stat-val">{{ displayElement.electronegativity }}</strong>
                </div>
              </div>

              <!-- Electron Configuration Box -->
              <div class="el-detail-box rounded-lg border pa-2">
                <div class="d-flex align-center justify-space-between mb-1">
                  <span class="text-caption font-weight-bold text-medium-emphasis">التوزيع الإلكتروني</span>
                  <span v-if="displayElement.electronConfigShort && displayElement.electronConfigShort !== displayElement.electronConfig" dir="ltr" class="text-caption font-mono text-primary">
                    {{ displayElement.electronConfigShort }}
                  </span>
                </div>
                <div dir="ltr" class="el-config-code font-mono text-caption">{{ displayElement.electronConfig }}</div>
              </div>

              <!-- Energy Shells Visual Pills -->
              <div class="el-detail-box rounded-lg border pa-2">
                <div class="text-caption font-weight-bold text-medium-emphasis mb-1">مستويات الطاقة</div>
                <div class="d-flex align-center flex-wrap ga-1" dir="ltr">
                  <span v-for="ring in bohrLayout.rings" :key="`sh-${ring.letter}`" class="shell-pill font-mono">
                    <strong>{{ ring.letter }}</strong>={{ ring.count }}
                  </span>
                </div>
              </div>

              <!-- Balanced 2x2 Action Buttons -->
              <div class="el-actions-grid">
                <custom-btn type="save" label="حفظ ذرة العنصر وإدراجها" icon="mdi-image-plus-outline" color="primary" variant="flat" class="w-100" :loading="savingAtom" :click="saveBohr2DToArchive" />
                <v-btn size="small" color="secondary" variant="tonal" rounded="lg" prepend-icon="mdi-cube-scan" class="w-100" title="يفتح نفس الذرة داخل الاستوديو ثلاثي الأبعاد لتدويرها والتقاط صورة 300 DPI" @click="openIn3DStudio">فتح في استوديو 3D</v-btn>
                <v-btn size="small" color="secondary" variant="outlined" rounded="lg" prepend-icon="mdi-code-tags" class="w-100" @click="insertSymbol(false)">إدراج الرمز ({{ displayElement.symbol }})</v-btn>
                <v-btn size="small" color="secondary" variant="outlined" rounded="lg" class="w-100" @click="insertSymbol(true)">رمز بالعدد الذري والكتلي</v-btn>
              </div>
            </v-col>

            <v-col cols="12" md="6" class="d-flex">
              <div class="bohr-stage rounded-xl border text-center pa-2 w-100 d-flex align-center justify-center">
                <svg ref="bohrSvgRef" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 460" width="100%" style="max-height: 255px; display: block; margin: 0 auto;">
                  <rect data-export-bg width="640" height="460" :fill="isDark ? '#1e293b' : '#ffffff'" />
                  <circle
                    v-for="ring in bohrLayout.rings"
                    :key="`r-${ring.letter}`"
                    :cx="bohrLayout.cx"
                    :cy="bohrLayout.cy"
                    :r="ring.radius"
                    fill="none"
                    :stroke="isDark && isBw ? '#cbd5e1' : bohrLayout.ringStroke"
                    stroke-width="2"
                  />
                  <g v-for="ring in bohrLayout.rings" :key="`el-${ring.letter}`">
                    <circle
                      v-for="(ePt, idx) in ring.electrons"
                      :key="`e-${ring.letter}-${idx}`"
                      :cx="ePt.x"
                      :cy="ePt.y"
                      r="8"
                      :fill="isDark && isBw ? '#e2e8f0' : bohrLayout.electronFill"
                      :stroke="isDark ? '#0f172a' : '#ffffff'"
                      stroke-width="1.5"
                    />
                  </g>
                  <circle :cx="bohrLayout.cx" :cy="bohrLayout.cy" r="34" :fill="bohrLayout.nucleusFill" />
                  <text :x="bohrLayout.cx" :y="bohrLayout.cy - 4" text-anchor="middle" fill="#ffffff" font-family="Tajawal, Arial, sans-serif" font-size="22" font-weight="700">
                    {{ displayElement.symbol }}
                  </text>
                  <text :x="bohrLayout.cx" :y="bohrLayout.cy + 16" text-anchor="middle" fill="#ffffff" font-family="Tajawal, Arial, sans-serif" font-size="11" font-weight="600">
                    {{ displayElement.number }}p⁺ {{ displayElement.neutrons }}n⁰
                  </text>
                  <text data-export-title x="320" y="438" text-anchor="middle" :fill="isDark ? '#f1f5f9' : '#0f172a'" font-family="Tajawal, Arial, sans-serif" font-size="18" font-weight="700" direction="rtl">
                    ذرة {{ displayElement.nameAr }} ({{ displayElement.symbol }}) — {{ bohrLayout.distributionText }}
                  </text>
                </svg>
              </div>
            </v-col>
          </v-row>
          <ElementPhotoPropertiesCard :element="displayElement" />
        </div>
      </div>

      <!-- TAB 2: VISUAL CHEMICAL EQUATION BUILDER -->
      <ChemistryEquationBuilderTab
        v-else-if="activeTab === 'builder'"
        :selected-element="selectedElement"
        @insert-text="handleInsertText"
      />

      <!-- TAB 3: OFFLINE BALANCED REACTIONS LIBRARY -->
      <ReactionExplorerTab v-else-if="activeTab === 'reactions'" @insert-text="handleInsertText" />
      <!-- TAB 4: OFFLINE ELEMENT USES POSTERS & WORKSHEETS (CC BY-SA 4.0) -->
      <PeriodicResourcesTab v-else />
    </div>

    <template #actions>
      <v-btn variant="text" color="secondary" class="font-weight-bold" @click="closeDialog">إغلاق</v-btn>
    </template>
  </custom-dialog>
</template>

<script setup>
import { ref, computed, watch } from 'vue'
import { useTheme } from 'vuetify'
import {
  loadPeriodicTable,
  filterElements,
  buildElementLatex,
  computeBohr2DLayout,
  CATEGORY_FILTER_OPTIONS,
  LEGEND_CATEGORIES,
  GROUP_HEADERS,
} from '@/utils/periodicTableData'
import { svgElementToPngBlob, uploadStudioImageToArchive } from '@/utils/mediaArchiveUpload'
import ReactionExplorerTab from '@/components/common/ReactionExplorerTab.vue'
import ChemistryEquationBuilderTab from '@/components/common/ChemistryEquationBuilderTab.vue'
import ElementPhotoPropertiesCard from '@/components/common/ElementPhotoPropertiesCard.vue'
import PeriodicResourcesTab from '@/components/common/PeriodicResourcesTab.vue'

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
const hoveredElement = ref(null)
const displayElement = computed(() => hoveredElement.value || selectedElement.value)
const searchQuery = ref('')
const categoryFilter = ref('all')
const bohrStyle = ref('color')
const bohrSvgRef = ref(null)
const savingAtom = ref(false)
const actionError = ref('')
const categoryOptions = CATEGORY_FILTER_OPTIONS
const legendCategories = LEGEND_CATEGORIES
const groupHeaders = GROUP_HEADERS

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

const isBw = computed(() => bohrStyle.value === 'bw')
const theme = useTheme()
const isDark = computed(() => Boolean(theme.global.current.value.dark))
const bohrLayout = computed(() => computeBohr2DLayout(displayElement.value, { isBw: isBw.value }))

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
  actionError.value = ''
  try {
    const el = selectedElement.value
    const exportSvg = bohrSvgRef.value.cloneNode(true)
    exportSvg.querySelector('[data-export-bg]')?.setAttribute('fill', '#ffffff')
    exportSvg.querySelector('[data-export-title]')?.setAttribute('fill', '#0f172a')
    if (isDark.value && isBw.value) {
      exportSvg.querySelectorAll('circle[stroke="#cbd5e1"]').forEach((c) => c.setAttribute('stroke', bohrLayout.value.ringStroke))
      exportSvg.querySelectorAll('circle[fill="#e2e8f0"]').forEach((c) => c.setAttribute('fill', bohrLayout.value.electronFill))
    }
    exportSvg.querySelectorAll('circle[stroke="#0f172a"]').forEach((c) => c.setAttribute('stroke', '#ffffff'))
    const blob = await svgElementToPngBlob(exportSvg, 1280, 920)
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
  } catch (err) {
    actionError.value = err?.response?.data?.message || err?.message || 'تعذر حفظ صورة ذرة العنصر في الأرشيف.'
  } finally {
    savingAtom.value = false
  }
}

const handleInsertText = (snippet) => { emit('insert-text', snippet); closeDialog() }
const closeDialog = () => emit('update:modelValue', false)
</script>

<style scoped>
.pt-scroll-wrap { overflow-x: auto; background: rgb(var(--v-theme-surface)); padding: 10px 12px !important; }
.bohr-stage { background: rgb(var(--v-theme-surface)); }
.pt-grid { display: grid; direction: ltr; grid-template-columns: 20px repeat(18, minmax(0, 1fr)); gap: 2px; min-width: 920px; width: 100%; box-sizing: border-box; }
.pt-cell.is-bw, .pt-legend-pill.is-bw, .pt-series-slot.is-bw, .el-hero-tile.is-bw { background: #f8fafc !important; border-color: #334155 !important; color: #0f172a !important; }
.pt-cell.is-bw .pt-sym { color: #0f172a !important; }
.pt-cell.is-bw.is-selected { background: #e2e8f0 !important; border-width: 2px !important; }
.pt-group-hdr { display: flex; flex-direction: column; align-items: center; font-size: 9px !important; font-weight: 700; color: rgba(var(--v-theme-on-surface), 0.85); line-height: 1.1; padding-bottom: 2px; }
.pt-group-hdr small { font-size: 8px !important; color: rgba(var(--v-theme-on-surface), 0.55); font-weight: 500; }
.pt-period-hdr { display: flex; align-items: center; justify-content: center; font-size: 10px !important; font-weight: 700; color: rgba(var(--v-theme-on-surface), 0.72); }
.pt-series-slot { display: flex; align-items: center; justify-content: center; border: 1px dashed; border-radius: 6px; font-size: 9px !important; font-weight: 700; }
.pt-series-lbl { display: flex; align-items: center; justify-content: flex-end; padding-inline-end: 6px; font-size: 10px !important; font-weight: 700; color: rgba(var(--v-theme-on-surface), 0.78); direction: rtl; }
.pt-legend-pill { padding: 2px 8px; border-radius: 6px; border: 1px solid; font-size: 10px !important; font-weight: 600; cursor: pointer; }
.pt-legend-pill.is-active { border-width: 2px; box-shadow: 0 0 0 2px rgba(15, 23, 42, 0.16); }
.pt-cell { display: flex; flex-direction: column; align-items: center; justify-content: center; padding: 3px 1px; min-height: 48px; border: 1.5px solid #cbd5e1; border-radius: 6px; cursor: pointer; transition: transform 0.1s ease, opacity 0.15s ease; color: #0f172a; }
.pt-cell:hover { transform: scale(1.06); z-index: 2; }
.pt-cell.is-selected { border-width: 2px; box-shadow: 0 0 0 2px rgba(29, 78, 216, 0.25); z-index: 3; }
.pt-cell.is-dimmed { opacity: 0.2; }
.pt-num { font-size: 9px !important; line-height: 1; color: #475569; }
.pt-sym { font-size: 14px !important; font-weight: 700; line-height: 1.15; }
.pt-ar { font-size: 8px !important; line-height: 1.1; direction: rtl; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 100%; }
.element-inspector { background: rgb(var(--v-theme-surface)); }
.el-hero-tile { width: 76px; height: 76px; flex-shrink: 0; }
.el-stats-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 8px; }
.el-stat-box { background: rgba(var(--v-theme-on-surface), 0.03); border: 1px solid rgba(var(--v-border-color), 0.16); border-radius: 8px; padding: 6px 8px; display: flex; flex-direction: column; align-items: center; text-align: center; }
.el-stat-lbl { font-size: 10px !important; color: rgba(var(--v-theme-on-surface), 0.65); line-height: 1.2; }
.el-stat-val { font-size: 14px !important; color: rgb(var(--v-theme-on-surface)); line-height: 1.3; margin-top: 2px; }
.el-detail-box { background: rgba(var(--v-theme-on-surface), 0.02); }
.el-config-code { text-align: left; word-break: break-word; line-height: 1.5; color: rgb(var(--v-theme-on-surface)); }
.shell-pill { padding: 2px 8px; border-radius: 6px; border: 1px solid rgba(var(--v-border-color), 0.22); background: rgb(var(--v-theme-surface)); font-size: 11px !important; color: rgb(var(--v-theme-on-surface)); }
.el-actions-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; }
.font-mono { font-family: ui-monospace, monospace !important; }
.lh-1 { line-height: 1.1; }
</style>
