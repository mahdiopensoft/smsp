<template>
  <!-- Mode 1: Geographic Centers (8) + Sovereign Readiness Radial (4) -->
  <v-row v-if="view === 'all' || view === 'geo-readiness'" class="mb-6">
    <v-col cols="12" lg="8">
      <div class="main-card pa-6 rounded-2xl h-100 d-flex flex-column">
        <div class="d-flex align-center justify-space-between flex-wrap gap-3 mb-4">
          <div>
            <div class="d-flex align-center gap-2 mb-1">
              <v-icon color="primary">mdi-map-marker-radius-outline</v-icon>
              <h3 class="text-h6 font-weight-bold">الانتشار الجغرافي للمراكز الامتحانية حسب المحافظة</h3>
            </div>
            <p class="text-caption text-medium-emphasis mb-0">
              توزيع {{ formatNum(geographicCenters?.total_centers) }} مركز امتحاني عبر {{ geographicCenters?.governorates_count ?? 0 }} محافظة
              <span v-if="topGov"> • الأعلى كثافة: <strong>{{ topGov.name }} ({{ formatNum(topGov.centers_count) }})</strong></span>
            </p>
          </div>

          <div class="segmented-control">
            <button type="button" :class="{ active: geoMode === 'bar' }" @click="geoMode = 'bar'">أعمدة بيانية</button>
            <button type="button" :class="{ active: geoMode === 'treemap' }" @click="geoMode = 'treemap'">خريطة حرارية</button>
          </div>
        </div>

        <div class="flex-grow-1">
          <VueApexCharts
            v-if="geoItems.length > 0 && geoMode === 'bar'"
            key="classic-geo-bar"
            type="bar"
            height="300"
            :options="geoBarOptions"
            :series="geoBarSeries"
          />
          <VueApexCharts
            v-else-if="geoItems.length > 0 && geoMode === 'treemap'"
            key="classic-geo-tree"
            type="treemap"
            height="300"
            :options="geoTreemapOptions"
            :series="geoTreemapSeries"
          />
          <div v-else class="text-center py-12 text-medium-emphasis">
            لا توجد مراكز امتحانية مسجلة حالياً
          </div>
        </div>
      </div>
    </v-col>

    <v-col cols="12" lg="4">
      <div class="main-card pa-6 rounded-2xl h-100 d-flex flex-column justify-space-between">
        <div>
          <div class="d-flex align-center justify-space-between mb-1">
            <div class="d-flex align-center gap-2">
              <v-icon color="#0d9488">mdi-shield-check-outline</v-icon>
              <h3 class="text-h6 font-weight-bold">مؤشر الجاهزية السيادية</h3>
            </div>
            <v-chip size="small" color="#0d9488" variant="tonal" class="font-weight-bold">
              {{ overallScore }}%
            </v-chip>
          </div>
          <p class="text-caption text-medium-emphasis mb-3">جاهزية المفاتيح المشفرة والاختبارات والتسكين والبنك</p>

          <div class="d-flex justify-center my-2">
            <VueApexCharts
              type="radialBar"
              height="220"
              :options="radialOptions"
              :series="radialSeries"
            />
          </div>

          <div class="d-flex flex-column gap-2 mt-3">
            <div
              v-for="ring in rings"
              :key="ring.key"
              class="legend-item pa-2 rounded-lg d-flex align-center justify-space-between"
            >
              <div class="d-flex align-center gap-2 overflow-hidden">
                <span class="legend-dot flex-shrink-0" :style="{ background: ring.color }"></span>
                <span class="text-caption font-weight-bold text-truncate">{{ ring.label }}</span>
              </div>
              <div class="d-flex align-center gap-2 flex-shrink-0">
                <span class="text-caption text-medium-emphasis">{{ formatNum(ring.done) }}/{{ formatNum(ring.total) }}</span>
                <v-chip size="x-small" variant="tonal" class="font-weight-bold" :style="{ color: ring.color }">
                  {{ ring.percentage }}%
                </v-chip>
              </div>
            </div>
          </div>
        </div>
      </div>
    </v-col>
  </v-row>

  <!-- Mode 2: Standalone Secret Print Load Card (Dual Switcher: By Governorate | Top 10 Centers) -->
  <div v-else-if="view === 'print-load'" class="main-card pa-6 rounded-2xl h-100 d-flex flex-column">
    <div class="d-flex align-center justify-space-between flex-wrap gap-3 mb-3">
      <div>
        <div class="d-flex align-center gap-2 mb-1">
          <v-icon color="primary">mdi-printer-pos-check-outline</v-icon>
          <h3 class="text-h6 font-weight-bold">أحمال المطبعة السرية</h3>
        </div>
        <p class="text-caption text-medium-emphasis mb-0">
          <template v-if="printMode === 'governorates'">
            تجميع كامل أوراق الطباعة على مستوى المحافظات ({{ printGovernorates.length }} محافظات/جهات • {{ formatNum(totalSheets) }} ورقة)
          </template>
          <template v-else>
            {{ selectedPrintGovName ? `أعلى مراكز ${selectedPrintGovName} ضغطاً على المطبعة` : 'أعلى 10 مراكز امتحانية ضغطاً على المطبعة السرية' }}
          </template>
        </p>
      </div>

      <div class="d-flex align-center gap-2 flex-wrap">
        <div class="segmented-control" role="tablist" aria-label="عرض أحمال المطبعة">
          <button
            type="button"
            :class="{ active: printMode === 'governorates' }"
            @click="printMode = 'governorates'"
          >
            حسب المحافظة
          </button>
          <button
            type="button"
            :class="{ active: printMode === 'centers' }"
            @click="printMode = 'centers'"
          >
            أعلى 10 مراكز
          </button>
        </div>
        <v-chip size="small" color="primary" variant="tonal" class="font-weight-bold px-3">
          {{ formatNum(activePrintSheetsTotal) }} ورقة
        </v-chip>
      </div>
    </div>

    <!-- Optional Governorate Quick Filter Pills when viewing Top 10 Centers -->
    <div
      v-if="printMode === 'centers' && printGovernorates.length > 1"
      class="gov-filter-pills d-flex align-center flex-wrap gap-2 mb-3"
    >
      <button
        type="button"
        class="gov-pill-btn"
        :class="{ active: selectedPrintGovKey === 'all' }"
        @click="selectedPrintGovKey = 'all'"
      >
        كل المحافظات
      </button>
      <button
        v-for="gov in printGovernorates"
        :key="gov.key"
        type="button"
        class="gov-pill-btn"
        :class="{ active: selectedPrintGovKey === gov.key }"
        @click="selectedPrintGovKey = gov.key"
      >
        {{ gov.name }}
        <span class="gov-pill-cnt">{{ gov.centers_count }}</span>
      </button>
    </div>

    <div class="flex-grow-1">
      <VueApexCharts
        v-if="activePrintItems.length > 0"
        :key="`print-chart-${printMode}-${selectedPrintGovKey}`"
        type="bar"
        height="305"
        :options="printChartOptions"
        :series="printChartSeries"
      />
      <div v-else class="text-center py-12 text-medium-emphasis">
        لا توجد مظاريف طباعة مولّدة بعد
      </div>
    </div>
  </div>

  <!-- Mode 3: Standalone Curriculum Coverage Card (for Tab 2 Grid) -->
  <div v-else-if="view === 'curriculum'" class="main-card pa-6 rounded-2xl h-100 d-flex flex-column">
    <div class="d-flex align-center justify-space-between flex-wrap gap-2 mb-4">
      <div>
        <div class="d-flex align-center gap-2 mb-1">
          <v-icon color="#0d9488">mdi-notebook-multiple</v-icon>
          <h3 class="text-h6 font-weight-bold">تغطية المنهج الدراسي (الوحدات والدروس)</h3>
        </div>
        <p class="text-caption text-medium-emphasis mb-0">توزيع الوحدات والدروس المضافة لكل مادة دراسية</p>
      </div>
      <v-chip size="small" color="#0d9488" variant="tonal" class="font-weight-bold px-3">
        {{ curriculumCoverage?.total_units ?? 0 }} وحدة • {{ curriculumCoverage?.total_lessons ?? 0 }} درس
      </v-chip>
    </div>

    <div class="flex-grow-1">
      <VueApexCharts
        v-if="curriculumItems.length > 0"
        type="line"
        height="305"
        :options="curriculumChartOptions"
        :series="curriculumChartSeries"
      />
      <div v-else class="text-center py-12 text-medium-emphasis">
        لا توجد وحدات أو دروس مضافة بعد
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, ref } from 'vue'
import VueApexCharts from 'vue3-apexcharts'

const props = defineProps({
  view: {
    type: String,
    default: 'geo-readiness',
  },
  geographicCenters: {
    type: Object,
    default: () => ({ governorates_count: 0, total_centers: 0, items: [] }),
  },
  readinessRadial: {
    type: Object,
    default: () => ({ overall_score: 0, rings: [] }),
  },
  printLoadByGovernorate: {
    type: Array,
    default: () => [],
  },
  printLoadByCenter: {
    type: Array,
    default: () => [],
  },
  totalSheets: {
    type: Number,
    default: 0,
  },
  curriculumCoverage: {
    type: Object,
    default: () => ({ total_units: 0, total_lessons: 0, items: [] }),
  },
  isDark: {
    type: Boolean,
    default: false,
  },
})

const geoMode = ref('bar')
const printMode = ref('governorates')
const selectedPrintGovKey = ref('all')

function formatNum(v) {
  const n = Number(v ?? 0)
  return Number.isFinite(n) ? n.toLocaleString('en-US') : '0'
}

// 1. Geographic Exam Centers
const geoItems = computed(() => props.geographicCenters?.items || [])
const topGov = computed(() => geoItems.value[0] || null)

const geoBarSeries = computed(() => [
  {
    name: 'عدد المراكز الامتحانية',
    data: geoItems.value.map((g) => Number(g.centers_count || 0)),
  },
])

const geoBarOptions = computed(() => ({
  chart: {
    type: 'bar',
    background: 'transparent',
    fontFamily: 'Tajawal, IBM Plex Sans Arabic, sans-serif',
    toolbar: { show: false },
  },
  theme: { mode: props.isDark ? 'dark' : 'light' },
  colors: ['#0174c8'],
  plotOptions: {
    bar: {
      columnWidth: '46%',
      borderRadius: 9,
      borderRadiusApplication: 'end',
      colors: {
        backgroundBarColors: [props.isDark ? 'rgba(255,255,255,0.05)' : '#f1f5f9'],
        backgroundBarRadius: 9,
      },
      dataLabels: { position: 'top' },
    },
  },
  fill: {
    type: 'gradient',
    gradient: {
      shade: 'light',
      type: 'vertical',
      shadeIntensity: 0.12,
      gradientToColors: ['#38bdf8'],
      opacityFrom: 0.96,
      opacityTo: 0.88,
      stops: [0, 100],
    },
  },
  dataLabels: {
    enabled: true,
    offsetY: -20,
    style: {
      fontSize: '11px',
      fontWeight: 700,
      colors: [props.isDark ? '#e2e8f0' : '#334155'],
    },
  },
  grid: {
    borderColor: props.isDark ? 'rgba(255,255,255,0.07)' : 'rgba(148,163,184,0.18)',
    strokeDashArray: 4,
    padding: { top: 12 },
  },
  xaxis: {
    categories: geoItems.value.map((g) => g.name),
    axisBorder: { show: false },
    axisTicks: { show: false },
    labels: {
      style: {
        colors: props.isDark ? '#cbd5e1' : '#334155',
        fontSize: '11px',
        fontWeight: 700,
        fontFamily: 'Tajawal, sans-serif',
      },
    },
  },
  yaxis: {
    labels: {
      style: { colors: '#64748b', fontSize: '11px' },
    },
  },
  tooltip: {
    theme: props.isDark ? 'dark' : 'light',
    y: {
      formatter: (val, opts) => {
        const item = geoItems.value[opts?.dataPointIndex]
        return item ? `${formatNum(val)} مركز (${item.percentage}%)` : `${val} مركز`
      },
    },
  },
}))

const geoTreemapSeries = computed(() => [
  {
    data: geoItems.value.map((g) => ({
      x: `${g.name} (${g.centers_count})`,
      y: Number(g.centers_count || 0),
    })),
  },
])

const geoTreemapOptions = computed(() => ({
  chart: {
    type: 'treemap',
    background: 'transparent',
    fontFamily: 'Tajawal, IBM Plex Sans Arabic, sans-serif',
    toolbar: { show: false },
  },
  theme: { mode: props.isDark ? 'dark' : 'light' },
  colors: ['#0174c8', '#0284c7', '#0d9488', '#14b8a6', '#1b9ef3', '#2dd4bf', '#38bdf8', '#f59e0b', '#fbbf24', '#025ca2', '#7dd3fc'],
  fill: {
    type: 'gradient',
    gradient: {
      shade: 'light',
      type: 'diagonal1',
      shadeIntensity: 0.14,
      opacityFrom: 0.96,
      opacityTo: 0.86,
    },
  },
  plotOptions: {
    treemap: { distributed: true, enableShades: false, borderRadius: 10 },
  },
  dataLabels: {
    enabled: true,
    style: { fontSize: '12px', fontWeight: 700, fontFamily: 'Tajawal, sans-serif' },
  },
  tooltip: {
    theme: props.isDark ? 'dark' : 'light',
    y: { formatter: (val) => `${formatNum(val)} مركز امتحاني` },
  },
}))

// 2. Sovereign Readiness Multi-Ring RadialBar
const rings = computed(() => props.readinessRadial?.rings || [])
const overallScore = computed(() => props.readinessRadial?.overall_score ?? 0)
const radialSeries = computed(() => rings.value.map((r) => Number(r.percentage || 0)))

const RADIAL_GRADIENT_TO = ['#38bdf8', '#2dd4bf', '#7dd3fc', '#fcd34d']

const radialOptions = computed(() => ({
  chart: {
    type: 'radialBar',
    background: 'transparent',
    fontFamily: 'Tajawal, IBM Plex Sans Arabic, sans-serif',
    sparkline: { enabled: true },
  },
  theme: { mode: props.isDark ? 'dark' : 'light' },
  colors: rings.value.map((r) => r.color || '#0174c8'),
  fill: {
    type: 'gradient',
    gradient: {
      shade: 'light',
      type: 'horizontal',
      shadeIntensity: 0.18,
      gradientToColors: rings.value.map((_, i) => RADIAL_GRADIENT_TO[i % RADIAL_GRADIENT_TO.length]),
      opacityFrom: 0.96,
      opacityTo: 0.92,
      stops: [0, 100],
    },
  },
  stroke: { lineCap: 'round' },
  plotOptions: {
    radialBar: {
      startAngle: -135,
      endAngle: 225,
      hollow: { size: '38%', background: 'transparent' },
      track: {
        background: props.isDark ? 'rgba(255,255,255,0.06)' : '#f1f5f9',
        strokeWidth: '100%',
        margin: 5,
      },
      dataLabels: {
        name: {
          show: true,
          fontSize: '11px',
          color: props.isDark ? '#94a3b8' : '#64748b',
          offsetY: 16,
        },
        value: {
          show: true,
          fontSize: '22px',
          fontWeight: 800,
          color: props.isDark ? '#f8fafc' : '#0f172a',
          offsetY: -12,
          formatter: (val) => `${Number(val).toFixed(1)}%`,
        },
        total: {
          show: true,
          label: 'الجاهزية الكلية',
          fontSize: '11px',
          fontWeight: 700,
          color: props.isDark ? '#94a3b8' : '#64748b',
          formatter: () => `${overallScore.value}%`,
        },
      },
    },
  },
  labels: rings.value.map((r) => r.short_label || r.label),
  tooltip: {
    enabled: true,
    theme: props.isDark ? 'dark' : 'light',
    y: {
      formatter: (val, opts) => {
        const ring = rings.value[opts?.seriesIndex]
        return ring ? `${val}% (${formatNum(ring.done)} / ${formatNum(ring.total)} ${ring.unit})` : `${val}%`
      },
    },
  },
}))

// 3. Secret Print Load (Dual Mode: By Governorate | Top 10 Centers + Gov Drill-Down)
const printGovernorates = computed(() => props.printLoadByGovernorate || [])
const printCenters = computed(() => props.printLoadByCenter || [])

const selectedPrintGovObj = computed(() =>
  selectedPrintGovKey.value === 'all'
    ? null
    : printGovernorates.value.find((g) => g.key === selectedPrintGovKey.value) || null
)

const selectedPrintGovName = computed(() => selectedPrintGovObj.value?.name || '')

const activePrintItems = computed(() => {
  if (printMode.value === 'governorates') {
    return printGovernorates.value.length > 0 ? printGovernorates.value : printCenters.value
  }
  if (selectedPrintGovObj.value) {
    return selectedPrintGovObj.value.top_centers || []
  }
  return printCenters.value
})

const activePrintSheetsTotal = computed(() => {
  if (printMode.value === 'centers' && selectedPrintGovObj.value) {
    return Number(selectedPrintGovObj.value.total_sheets || 0)
  }
  return Number(props.totalSheets || 0)
})

const printChartSeries = computed(() => [
  {
    name: 'أوراق الطلاب الأساسية',
    data: activePrintItems.value.map((c) => Number(c.students_sheets || 0)),
  },
  {
    name: 'أوراق الاحتياط',
    data: activePrintItems.value.map((c) => Number(c.reserve_sheets || 0)),
  },
])

const printChartOptions = computed(() => ({
  chart: {
    type: 'bar',
    stacked: true,
    background: 'transparent',
    fontFamily: 'Tajawal, IBM Plex Sans Arabic, sans-serif',
    toolbar: { show: false },
  },
  theme: { mode: props.isDark ? 'dark' : 'light' },
  colors: ['#0174c8', '#0d9488'],
  fill: {
    type: 'gradient',
    gradient: {
      shade: 'light',
      type: 'horizontal',
      shadeIntensity: 0.14,
      gradientToColors: ['#38bdf8', '#2dd4bf'],
      inverseColors: false,
      opacityFrom: 0.96,
      opacityTo: 0.9,
      stops: [0, 100],
    },
  },
  plotOptions: {
    bar: {
      horizontal: true,
      barHeight: printMode.value === 'governorates' && activePrintItems.value.length <= 6 ? '38%' : '50%',
      borderRadius: 9,
      borderRadiusApplication: 'end',
      colors: {
        backgroundBarColors: [props.isDark ? 'rgba(255,255,255,0.06)' : '#f1f5f9'],
        backgroundBarRadius: 9,
      },
    },
  },
  dataLabels: { enabled: false },
  grid: {
    borderColor: props.isDark ? 'rgba(255,255,255,0.07)' : 'rgba(148,163,184,0.18)',
    strokeDashArray: 4,
    xaxis: { lines: { show: true } },
    yaxis: { lines: { show: false } },
  },
  xaxis: {
    categories: activePrintItems.value.map((c) => c.short_name || c.name),
    axisBorder: { show: false },
    axisTicks: { show: false },
    labels: {
      style: { colors: '#64748b', fontSize: '11px' },
      formatter: (val) => formatNum(Math.round(val)),
    },
  },
  yaxis: {
    labels: {
      maxWidth: 165,
      style: {
        colors: props.isDark ? '#cbd5e1' : '#334155',
        fontSize: '12px',
        fontWeight: 700,
        fontFamily: 'Tajawal, sans-serif',
      },
    },
  },
  legend: {
    position: 'top',
    horizontalAlign: 'right',
    fontSize: '12px',
    labels: { colors: props.isDark ? '#cbd5e1' : '#334155' },
  },
  tooltip: {
    theme: props.isDark ? 'dark' : 'light',
    shared: true,
    intersect: false,
    y: {
      formatter: (val, opts) => {
        const item = activePrintItems.value[opts?.dataPointIndex]
        if (opts?.seriesIndex === 0 && item) {
          if (printMode.value === 'governorates' && item.centers_count !== undefined) {
            return `${formatNum(val)} ورقة (${item.envelopes_count} مظروف • ${item.centers_count} مركز)`
          }
          return `${formatNum(val)} ورقة (${item.envelopes_count} مظروف)`
        }
        return `${formatNum(val)} ورقة احتياط`
      },
    },
  },
}))

// 4. Curriculum Coverage Combo Chart
const curriculumItems = computed(() => props.curriculumCoverage?.items || [])

const curriculumChartSeries = computed(() => [
  {
    name: 'عدد الدروس',
    type: 'column',
    data: curriculumItems.value.map((s) => Number(s.lessons_count || 0)),
  },
  {
    name: 'عدد الوحدات',
    type: 'line',
    data: curriculumItems.value.map((s) => Number(s.units_count || 0)),
  },
])

const curriculumChartOptions = computed(() => ({
  chart: {
    type: 'line',
    background: 'transparent',
    fontFamily: 'Tajawal, IBM Plex Sans Arabic, sans-serif',
    toolbar: { show: false },
  },
  theme: { mode: props.isDark ? 'dark' : 'light' },
  colors: ['#0174c8', '#0d9488'],
  stroke: { width: [0, 3], curve: 'smooth' },
  plotOptions: {
    bar: {
      columnWidth: '42%',
      borderRadius: 9,
      borderRadiusApplication: 'end',
      colors: {
        backgroundBarColors: [props.isDark ? 'rgba(255,255,255,0.05)' : '#f1f5f9'],
        backgroundBarRadius: 9,
      },
    },
  },
  fill: {
    type: ['gradient', 'solid'],
    gradient: {
      shade: 'light',
      type: 'vertical',
      shadeIntensity: 0.12,
      gradientToColors: ['#38bdf8'],
      opacityFrom: 0.96,
      opacityTo: 0.86,
    },
  },
  markers: {
    size: [0, 5],
    strokeWidth: 2,
    strokeColors: props.isDark ? '#1e293b' : '#ffffff',
    hover: { size: 7 },
  },
  dataLabels: {
    enabled: true,
    enabledOnSeries: [0],
    offsetY: -8,
    style: { fontSize: '11px', fontWeight: 700, colors: [props.isDark ? '#e2e8f0' : '#334155'] },
    background: { enabled: false },
  },
  grid: {
    borderColor: props.isDark ? 'rgba(255,255,255,0.07)' : 'rgba(148,163,184,0.18)',
    strokeDashArray: 4,
  },
  xaxis: {
    categories: curriculumItems.value.map((s) => s.name),
    axisBorder: { show: false },
    axisTicks: { show: false },
    labels: {
      style: {
        colors: props.isDark ? '#cbd5e1' : '#475569',
        fontSize: '11px',
        fontWeight: 600,
        fontFamily: 'Tajawal, sans-serif',
      },
    },
  },
  yaxis: [
    {
      title: { text: 'الدروس', style: { color: '#0174c8', fontSize: '11px', fontWeight: 700 } },
      labels: { style: { colors: '#64748b', fontSize: '11px' } },
    },
    {
      opposite: true,
      title: { text: 'الوحدات', style: { color: '#0d9488', fontSize: '11px', fontWeight: 700 } },
      labels: { style: { colors: '#64748b', fontSize: '11px' } },
    },
  ],
  legend: {
    position: 'top',
    horizontalAlign: 'right',
    fontSize: '12px',
    labels: { colors: props.isDark ? '#cbd5e1' : '#334155' },
  },
  tooltip: {
    theme: props.isDark ? 'dark' : 'light',
    shared: true,
    intersect: false,
  },
}))
</script>

<style scoped>
.main-card {
  background: rgb(var(--v-theme-surface)) !important;
  border-radius: 18px !important;
  border: 1px solid rgba(15, 23, 42, 0.08);
  box-shadow:
    0 12px 30px -8px rgba(15, 23, 42, 0.10),
    0 4px 12px -3px rgba(15, 23, 42, 0.06) !important;
  transition: box-shadow 0.28s cubic-bezier(0.4, 0, 0.2, 1), border-color 0.28s ease;
}

.main-card:hover {
  box-shadow:
    0 18px 38px -10px rgba(15, 23, 42, 0.14),
    0 6px 16px -4px rgba(1, 116, 200, 0.08) !important;
  border-color: rgba(1, 116, 200, 0.18);
}

.segmented-control {
  display: flex;
  background: rgb(var(--v-theme-background));
  padding: 4px;
  border-radius: 12px;
  gap: 2px;
}

.segmented-control button {
  border: none;
  background: transparent;
  padding: 6px 14px;
  font-size: 0.82rem;
  font-weight: 600;
  color: rgba(var(--v-theme-on-surface), 0.7);
  border-radius: 8px;
  cursor: pointer;
  transition: all 0.2s ease;
}

.segmented-control button.active {
  background: rgb(var(--v-theme-surface));
  color: rgb(var(--v-theme-primary));
  box-shadow: 0 2px 6px rgba(0, 0, 0, 0.08);
}

.legend-item {
  background: rgb(var(--v-theme-background));
  border: 1px solid rgba(var(--v-border-color), 0.12);
}

.legend-dot {
  width: 10px;
  height: 10px;
  border-radius: 50%;
}

.gov-pill-btn {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 4px 10px;
  border-radius: 999px;
  border: 1px solid rgba(var(--v-border-color), 0.18);
  background: rgb(var(--v-theme-background));
  color: rgba(var(--v-theme-on-surface), 0.72);
  font-size: 0.74rem !important;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.18s ease;
}

.gov-pill-btn:hover {
  border-color: #0174c8;
  color: #0174c8;
}

.gov-pill-btn.active {
  background: rgba(1, 116, 200, 0.12);
  border-color: rgba(1, 116, 200, 0.35);
  color: #0174c8;
  font-weight: 700;
}

.gov-pill-cnt {
  padding: 0 6px;
  border-radius: 999px;
  background: rgba(1, 116, 200, 0.12);
  color: #0174c8;
  font-size: 0.68rem !important;
  font-weight: 700;
}
</style>
