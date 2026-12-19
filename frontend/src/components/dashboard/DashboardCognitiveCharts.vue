<template>
  <!-- Difficulty: semi-circle gauge + legend rows -->
  <div v-if="view === 'difficulty'" class="main-card pa-6 rounded-2xl h-100 d-flex flex-column">
    <div class="d-flex align-center justify-space-between mb-2">
      <div>
        <div class="d-flex align-center gap-2 mb-1">
          <v-icon color="#d97706">mdi-gauge</v-icon>
          <h3 class="text-h6 font-weight-bold">توزيع مستوى الصعوبة</h3>
        </div>
        <p class="text-caption text-medium-emphasis mb-0">نسبة الأسئلة السهلة والمتوسطة والصعبة</p>
      </div>
      <v-chip size="small" variant="tonal" color="#d97706" class="font-weight-medium">3 مستويات</v-chip>
    </div>

    <div class="semi-wrap">
      <template v-if="diffTotal > 0">
        <VueApexCharts
          type="donut"
          height="240"
          :options="diffOptions"
          :series="diffSeries"
        />
        <div class="semi-center">
          <div class="semi-total">{{ formatNum(diffTotal) }}</div>
          <div class="semi-sub">إجمالي الأسئلة</div>
        </div>
      </template>
      <div v-else class="text-center py-12 text-medium-emphasis">لا توجد أسئلة مصنفة بعد</div>
    </div>

    <div class="d-flex flex-column gap-2 mt-auto">
      <div v-for="d in difficulty" :key="d.name" class="legend-row pa-2 rounded-lg d-flex align-center justify-space-between">
        <div class="d-flex align-center gap-2">
          <span class="legend-dot" :style="{ background: d.color }"></span>
          <span class="text-body-2 font-weight-bold">{{ d.name }}</span>
        </div>
        <div class="d-flex align-center gap-2">
          <span class="text-body-2 font-weight-black">{{ formatNum(d.count) }}</span>
          <v-chip size="x-small" variant="tonal" class="font-weight-bold" :style="{ color: d.color }">
            {{ d.percentage }}%
          </v-chip>
        </div>
      </div>
    </div>
  </div>

  <!-- Bloom: radar + compact level chips -->
  <div v-else class="main-card pa-6 rounded-2xl h-100 d-flex flex-column">
    <div class="d-flex align-center justify-space-between mb-2">
      <div>
        <div class="d-flex align-center gap-2 mb-1">
          <v-icon color="primary">mdi-brain</v-icon>
          <h3 class="text-h6 font-weight-bold">توزيع مستويات بلوم المعرفية</h3>
        </div>
        <p class="text-caption text-medium-emphasis mb-0">التوازن بين مستويات التفكير الستة</p>
      </div>
      <v-chip size="small" color="primary" variant="tonal" class="font-weight-medium">هرم بلوم</v-chip>
    </div>

    <VueApexCharts
      v-if="bloomTotal > 0"
      type="radar"
      height="250"
      :options="bloomOptions"
      :series="bloomSeries"
    />
    <div v-else class="text-center py-12 text-medium-emphasis">لا توجد أسئلة مصنفة بعد</div>

    <div class="bloom-chips mt-auto">
      <div v-for="b in bloom" :key="b.name" class="bloom-chip pa-2 rounded-lg d-flex align-center justify-space-between">
        <div class="d-flex align-center gap-2">
          <span class="legend-dot" :style="{ background: b.color }"></span>
          <span class="text-caption font-weight-bold">{{ b.name }}</span>
        </div>
        <span class="text-caption font-weight-black" :style="{ color: b.color }">
          {{ formatNum(b.count) }} <span class="text-medium-emphasis">({{ b.percentage }}%)</span>
        </span>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import VueApexCharts from 'vue3-apexcharts'

const props = defineProps({
  view: { type: String, default: 'difficulty' },
  difficulty: { type: Array, default: () => [] },
  bloom: { type: Array, default: () => [] },
  isDark: { type: Boolean, default: false },
})

function formatNum(v) {
  const n = Number(v ?? 0)
  return Number.isFinite(n) ? n.toLocaleString('en-US') : '0'
}

const diffTotal = computed(() => props.difficulty.reduce((a, d) => a + Number(d.count || 0), 0))
const bloomTotal = computed(() => props.bloom.reduce((a, b) => a + Number(b.count || 0), 0))

const diffSeries = computed(() => props.difficulty.map((d) => Number(d.count || 0)))
const DIFF_GRADIENTS = ['#2dd4bf', '#38bdf8', '#fcd34d']

const diffOptions = computed(() => ({
  chart: { type: 'donut', background: 'transparent', fontFamily: 'Tajawal, sans-serif', offsetY: 20 },
  theme: { mode: props.isDark ? 'dark' : 'light' },
  labels: props.difficulty.map((d) => d.name),
  colors: props.difficulty.map((d, i) => ['#0d9488', '#0174c8', '#f59e0b'][i % 3] || d.color),
  fill: {
    type: 'gradient',
    gradient: {
      shade: 'light',
      type: 'horizontal',
      shadeIntensity: 0.16,
      gradientToColors: props.difficulty.map((_, i) => DIFF_GRADIENTS[i % DIFF_GRADIENTS.length]),
      opacityFrom: 0.96,
      opacityTo: 0.9,
    },
  },
  stroke: { width: 3, colors: [props.isDark ? '#1e293b' : '#ffffff'] },
  dataLabels: { enabled: false },
  legend: { show: false },
  plotOptions: {
    pie: {
      startAngle: -90,
      endAngle: 90,
      offsetY: 16,
      donut: {
        size: '72%',
        labels: {
          show: false,
        },
      },
    },
  },
  grid: { padding: { bottom: -100 } },
  tooltip: { theme: props.isDark ? 'dark' : 'light', y: { formatter: (v) => `${formatNum(v)} سؤال` } },
}))

const bloomSeries = computed(() => [
  { name: 'نسبة الأسئلة (%)', data: props.bloom.map((b) => Number(b.percentage || 0)) },
])
const bloomOptions = computed(() => ({
  chart: { type: 'radar', background: 'transparent', fontFamily: 'Tajawal, sans-serif', toolbar: { show: false } },
  theme: { mode: props.isDark ? 'dark' : 'light' },
  colors: ['#0174c8'],
  stroke: { width: 2.5, curve: 'smooth' },
  fill: {
    type: 'gradient',
    gradient: {
      shade: 'light',
      type: 'vertical',
      gradientToColors: ['#2dd4bf'],
      opacityFrom: 0.34,
      opacityTo: 0.12,
    },
  },
  markers: {
    size: 5,
    colors: ['#0174c8'],
    strokeColors: props.isDark ? '#1e293b' : '#ffffff',
    strokeWidth: 2,
    hover: { size: 7 },
  },
  xaxis: {
    categories: props.bloom.map((b) => b.name),
    labels: { style: { colors: Array(6).fill(props.isDark ? '#cbd5e1' : '#334155'), fontSize: '12px', fontWeight: 700 } },
  },
  yaxis: { show: false, min: 0 },
  plotOptions: {
    radar: {
      size: 95,
      polygons: {
        strokeColors: props.isDark ? 'rgba(255,255,255,0.09)' : '#e2e8f0',
        connectorColors: props.isDark ? 'rgba(255,255,255,0.09)' : '#e2e8f0',
        fill: {
          colors: props.isDark
            ? ['rgba(255,255,255,0.03)', 'transparent']
            : ['#f8fafc', '#ffffff'],
        },
      },
    },
  },
  tooltip: {
    theme: props.isDark ? 'dark' : 'light',
    y: {
      formatter: (v, o) => {
        const b = props.bloom[o?.dataPointIndex]
        return b ? `${v}% (${formatNum(b.count)} سؤال)` : `${v}%`
      },
    },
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
.semi-wrap {
  position: relative;
  min-height: 175px;
  display: flex;
  align-items: flex-start;
  justify-content: center;
  overflow: hidden;
}

.semi-center {
  position: absolute;
  bottom: 18px;
  left: 50%;
  transform: translateX(-50%);
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 3px;
  pointer-events: none;
  text-align: center;
}

.semi-total {
  font-size: 1.55rem !important;
  font-weight: 800;
  line-height: 1.1;
  font-variant-numeric: tabular-nums;
  color: rgb(var(--v-theme-on-surface));
}

.semi-sub {
  font-size: 0.74rem !important;
  font-weight: 600;
  color: rgba(var(--v-theme-on-surface), 0.6);
  white-space: nowrap;
}
.legend-row,
.bloom-chip {
  background: rgb(var(--v-theme-background));
  border: 1px solid rgba(var(--v-border-color), 0.12);
}
.legend-dot {
  width: 10px;
  height: 10px;
  border-radius: 50%;
  flex-shrink: 0;
}
.bloom-chips {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px;
}
</style>
