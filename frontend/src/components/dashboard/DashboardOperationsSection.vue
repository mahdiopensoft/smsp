<template>
  <!-- Mode 1: Active Exams & 5-Stage Secret Print Envelopes Matrix Card -->
  <div v-if="view === 'exams'" class="main-card pa-6 rounded-2xl h-100 d-flex flex-column">
    <div class="d-flex align-center justify-space-between flex-wrap gap-2 mb-5">
      <div>
        <div class="d-flex align-center gap-2 mb-1">
          <v-icon color="primary">mdi-email-seal-outline</v-icon>
          <h3 class="text-h6 font-weight-bold">الاختبارات النشطة ومراحل تجهيز المظاريف</h3>
        </div>
        <p class="text-caption text-medium-emphasis mb-0">متابعة تجميد المفاتيح وتسكين الطلاب وتشميع مظاريف المطبعة السرية</p>
      </div>
      <v-chip size="small" color="primary" variant="tonal" class="font-weight-bold px-3">
        {{ formatNum(printEnvelopes?.total) }} مظروف • {{ formatNum(printEnvelopes?.total_sheets) }} ورقة
      </v-chip>
    </div>

    <!-- 5-Stage Connected Horizontal Envelope Pipeline (Card-Free) -->
    <div class="env-pipeline-wrap mb-5">
      <div class="env-stepper-row">
        <div
          v-for="(step, idx) in envelopeSteps"
          :key="step.key"
          class="env-node-col"
          :class="{ 'is-populated': step.count > 0 }"
        >
          <div class="env-node-head">
            <span v-if="idx > 0" class="env-connector connector-prev" />
            <span
              class="env-node-circle"
              :style="step.count > 0
                ? { background: step.color, color: '#ffffff', boxShadow: `0 4px 12px ${step.color}40` }
                : { background: 'rgba(148,163,184,0.12)', color: '#94a3b8' }"
            >
              <v-icon size="16">{{ step.icon }}</v-icon>
            </span>
            <span v-if="idx < envelopeSteps.length - 1" class="env-connector connector-next" />
          </div>
          <div
            class="env-node-count"
            :style="{ color: step.count > 0 ? step.color : undefined }"
          >
            {{ formatNum(step.count) }}
          </div>
          <div class="env-node-label">{{ step.label }}</div>
        </div>
      </div>

      <!-- Thin Proportional Distribution Bar Across the 5 Stages -->
      <div v-if="envelopesTotalForBar > 0" class="env-dist-bar mt-3">
        <div
          v-for="step in envelopeSteps.filter(s => s.count > 0)"
          :key="`bar-${step.key}`"
          class="env-dist-seg"
          :style="{
            width: Math.max((step.count / envelopesTotalForBar) * 100, 4) + '%',
            background: step.color
          }"
          :title="`${step.label}: ${formatNum(step.count)} مظروف`"
        />
      </div>
    </div>

    <!-- Active Exams Clean Executive Table (No Nested Cards) -->
    <div v-if="examsOverview.length === 0" class="text-center py-8 text-medium-emphasis">
      <v-icon size="38" class="mb-2">mdi-file-certificate-outline</v-icon>
      <div>لا توجد اختبارات نشطة حالياً</div>
    </div>
    <div v-else class="exams-table-wrap flex-grow-1">
      <table class="exams-exec-table">
        <thead>
          <tr>
            <th>الاختبار والمادة</th>
            <th>المفاتيح المجمدة</th>
            <th>الطلاب المسكّنون</th>
            <th>المظاريف والأوراق</th>
            <th class="seal-col">تقدّم التشميع</th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="ex in examsOverview"
            :key="ex.id"
            class="exam-tr cursor-pointer"
            @click="$emit('navigate', 'omr-print-registry')"
          >
            <td>
              <div class="d-flex align-center gap-2">
                <span
                  class="ex-dot-indicator"
                  :style="{ background: ex.is_approved ? '#0d9488' : '#d97706' }"
                  :title="ex.is_approved ? 'معتمد' : 'مسودة'"
                />
                <div class="ex-title-block">
                  <div class="ex-name">{{ ex.title }}</div>
                  <div class="ex-sub">
                    <span class="ex-subj">{{ ex.subject_name }}</span>
                    <span class="ex-sep">•</span>
                    <span class="ex-code">{{ ex.unique_code }}</span>
                    <span class="ex-sep">•</span>
                    <span>{{ ex.creation_mode_label }}</span>
                  </div>
                </div>
              </div>
            </td>
            <td>
              <div class="ex-metric-inline text-brand-blue">
                <v-icon size="14" color="#0174c8">mdi-lock-check-outline</v-icon>
                <strong>{{ ex.frozen_keys_count }} / {{ ex.versions_count }}</strong>
                <span class="ex-unit">نموذج</span>
              </div>
            </td>
            <td>
              <div class="ex-metric-inline text-brand-teal">
                <strong>{{ formatNum(ex.registrations_count) }}</strong>
                <span class="ex-unit">طالب</span>
              </div>
            </td>
            <td>
              <div class="ex-env-stack">
                <strong>{{ formatNum(ex.envelopes_total) }} مظروف</strong>
                <span class="ex-unit">{{ formatNum(ex.total_sheets) }} ورقة</span>
              </div>
            </td>
            <td>
              <div class="ex-seal-cell">
                <div class="d-flex align-center justify-space-between mb-1">
                  <span class="ex-seal-ratio">{{ ex.envelopes_sealed }} / {{ ex.envelopes_total }}</span>
                  <strong class="ex-seal-pct">{{ ex.envelopes_progress_pct }}%</strong>
                </div>
                <div class="seal-track">
                  <div
                    class="seal-fill"
                    :style="{ width: Math.max(ex.envelopes_progress_pct, ex.envelopes_sealed > 0 ? 8 : 0) + '%' }"
                  />
                </div>
              </div>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>

  <!-- Mode 2: OMR Scanning Batches & Student Tracks Switchable Card -->
  <div v-else class="main-card pa-6 rounded-2xl h-100 d-flex flex-column">
    <div class="d-flex align-center justify-space-between flex-wrap gap-2 mb-4">
      <div>
        <div class="d-flex align-center gap-2 mb-1">
          <v-icon color="#0d9488">mdi-qrcode-scan</v-icon>
          <h3 class="text-h6 font-weight-bold">
            {{ panelTab === 'omr' ? 'أداء المسح والتصحيح الآلي (OMR)' : 'توزيع الطلاب حسب المسار' }}
          </h3>
        </div>
        <p class="text-caption text-medium-emphasis mb-0">
          {{ panelTab === 'omr' ? 'حالة دفعات المسح الضوئي ومؤشرات دقة التصحيح' : 'توزيع الطلاب المقيدين على الصفوف والمسارات' }}
        </p>
      </div>

      <div class="segmented-control">
        <button type="button" :class="{ active: panelTab === 'omr' }" @click="panelTab = 'omr'">دفعات OMR</button>
        <button type="button" :class="{ active: panelTab === 'tracks' }" @click="panelTab = 'tracks'">المسارات</button>
      </div>
    </div>

    <!-- OMR Summary Chips -->
    <div v-if="panelTab === 'omr'" class="d-flex align-center flex-wrap gap-2 mb-4">
      <v-chip size="small" color="#0d9488" variant="tonal" class="font-weight-bold">
        دقة الثقة: {{ omrStats.avgConfidence }}%
      </v-chip>
      <v-chip size="small" color="primary" variant="tonal" class="font-weight-bold">
        {{ formatNum(omrStats.batchesCount) }} دفعة مسح
      </v-chip>
      <v-chip
        size="small"
        :color="omrStats.needsReview > 0 ? '#d97706' : '#0d9488'"
        variant="tonal"
        class="font-weight-bold"
      >
        مراجعة بشرية: {{ formatNum(omrStats.needsReview) }}
      </v-chip>
    </div>

    <div class="flex-grow-1">
      <VueApexCharts
        v-if="panelTab === 'omr' && omrNonEmpty.length > 0"
        key="classic-omr-bar"
        type="bar"
        height="245"
        :options="omrChartOptions"
        :series="omrChartSeries"
      />
      <VueApexCharts
        v-else-if="panelTab === 'tracks' && studentTracks.length > 0"
        key="classic-tracks-donut"
        type="donut"
        height="255"
        :options="tracksChartOptions"
        :series="tracksChartSeries"
      />
      <div v-else class="text-center py-10 text-medium-emphasis">
        لا توجد بيانات مسجلة حالياً
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, ref } from 'vue'
import VueApexCharts from 'vue3-apexcharts'

const props = defineProps({
  view: { type: String, default: 'exams' },
  examsOverview: { type: Array, default: () => [] },
  printEnvelopes: { type: Object, default: () => ({}) },
  omrBatchesBreakdown: { type: Array, default: () => [] },
  omrStats: {
    type: Object,
    default: () => ({ avgConfidence: 0, batchesCount: 0, needsReview: 0 }),
  },
  studentTracks: { type: Array, default: () => [] },
  isDark: { type: Boolean, default: false },
})

defineEmits(['navigate'])

const panelTab = ref('omr')

function formatNum(v) {
  const n = Number(v ?? 0)
  return Number.isFinite(n) ? n.toLocaleString('en-US') : '0'
}

const envelopeSteps = computed(() => {
  const env = props.printEnvelopes || {}
  return [
    { key: 'planned', label: 'مُخطّط', count: env.planned ?? 0, icon: 'mdi-clipboard-list-outline', color: '#0174c8' },
    { key: 'printing', label: 'قيد الطباعة', count: env.printing ?? 0, icon: 'mdi-printer-wireless', color: '#38bdf8' },
    { key: 'printed', label: 'مطبوع', count: env.printed ?? 0, icon: 'mdi-file-check-outline', color: '#0284c7' },
    { key: 'sealed', label: 'مختوم', count: env.verified_sealed ?? 0, icon: 'mdi-seal-variant', color: '#0d9488' },
    { key: 'dispatched', label: 'مُسلّم', count: env.dispatched ?? 0, icon: 'mdi-truck-check-outline', color: '#f59e0b' },
  ]
})

const envelopesTotalForBar = computed(() =>
  envelopeSteps.value.reduce((acc, s) => acc + Number(s.count || 0), 0)
)

const omrNonEmpty = computed(() =>
  (props.omrBatchesBreakdown || []).filter((b) => Number(b.batches || 0) > 0 || Number(b.papers || 0) > 0)
)

const omrChartSeries = computed(() => [
  {
    name: 'عدد الدفعات',
    data: omrNonEmpty.value.map((b) => Number(b.batches || 0)),
  },
])

const OMR_PALETTE = {
  completed: { from: '#0d9488', to: '#2dd4bf' },
  partially_completed: { from: '#0174c8', to: '#38bdf8' },
  processing: { from: '#0284c7', to: '#7dd3fc' },
  pending: { from: '#94a3b8', to: '#cbd5e1' },
  failed: { from: '#f59e0b', to: '#fcd34d' },
}

const omrChartOptions = computed(() => ({
  chart: {
    type: 'bar',
    background: 'transparent',
    fontFamily: 'Tajawal, IBM Plex Sans Arabic, sans-serif',
    toolbar: { show: false },
  },
  theme: { mode: props.isDark ? 'dark' : 'light' },
  colors: omrNonEmpty.value.map((b) => OMR_PALETTE[b.key]?.from || b.color || '#0174c8'),
  fill: {
    type: 'gradient',
    gradient: {
      shade: 'light',
      type: 'horizontal',
      shadeIntensity: 0.15,
      gradientToColors: omrNonEmpty.value.map((b) => OMR_PALETTE[b.key]?.to || '#38bdf8'),
      inverseColors: false,
      opacityFrom: 0.96,
      opacityTo: 0.92,
      stops: [0, 100],
    },
  },
  plotOptions: {
    bar: {
      distributed: true,
      horizontal: true,
      barHeight: '38%',
      borderRadius: 9,
      borderRadiusApplication: 'end',
      colors: {
        backgroundBarColors: [props.isDark ? 'rgba(255,255,255,0.06)' : '#f1f5f9'],
        backgroundBarRadius: 9,
      },
      dataLabels: {
        position: 'top',
      },
    },
  },
  dataLabels: {
    enabled: true,
    textAnchor: 'start',
    offsetX: 8,
    style: {
      fontSize: '11px',
      fontWeight: 700,
      colors: [props.isDark ? '#e2e8f0' : '#334155'],
    },
    formatter: (val) => `${val} دفعة`,
  },
  legend: { show: false },
  grid: {
    borderColor: props.isDark ? 'rgba(255,255,255,0.07)' : 'rgba(148,163,184,0.18)',
    strokeDashArray: 4,
    xaxis: { lines: { show: true } },
    yaxis: { lines: { show: false } },
    padding: { left: 10, right: 28 },
  },
  xaxis: {
    categories: omrNonEmpty.value.map((b) => b.label),
    axisBorder: { show: false },
    axisTicks: { show: false },
    labels: { style: { colors: '#64748b', fontSize: '11px' } },
  },
  yaxis: {
    labels: {
      style: {
        colors: props.isDark ? '#cbd5e1' : '#334155',
        fontSize: '12px',
        fontWeight: 700,
        fontFamily: 'Tajawal, sans-serif',
      },
    },
  },
  tooltip: {
    theme: props.isDark ? 'dark' : 'light',
    y: {
      formatter: (val, opts) => {
        const item = omrNonEmpty.value[opts?.dataPointIndex]
        return item ? `${val} دفعة (${formatNum(item.papers)} ورقة)` : `${val} دفعة`
      },
    },
  },
}))

const tracksChartSeries = computed(() =>
  (props.studentTracks || []).map((t) => Number(t.count || 0))
)

const TRACK_COLORS = ['#0174c8', '#0d9488', '#f59e0b', '#38bdf8', '#94a3b8']
const TRACK_GRADIENTS = ['#38bdf8', '#2dd4bf', '#fcd34d', '#7dd3fc', '#cbd5e1']

const tracksChartOptions = computed(() => ({
  chart: {
    type: 'donut',
    background: 'transparent',
    fontFamily: 'Tajawal, IBM Plex Sans Arabic, sans-serif',
  },
  theme: { mode: props.isDark ? 'dark' : 'light' },
  labels: (props.studentTracks || []).map((t) => t.name),
  colors: (props.studentTracks || []).map((_, i) => TRACK_COLORS[i % TRACK_COLORS.length]),
  fill: {
    type: 'gradient',
    gradient: {
      shade: 'light',
      type: 'diagonal1',
      shadeIntensity: 0.16,
      gradientToColors: (props.studentTracks || []).map((_, i) => TRACK_GRADIENTS[i % TRACK_GRADIENTS.length]),
      opacityFrom: 0.96,
      opacityTo: 0.9,
    },
  },
  stroke: { show: true, width: 3, colors: [props.isDark ? '#1e293b' : '#ffffff'] },
  dataLabels: { enabled: false },
  legend: {
    position: 'bottom',
    fontSize: '12px',
    fontWeight: 600,
    labels: { colors: props.isDark ? '#cbd5e1' : '#334155' },
  },
  plotOptions: {
    pie: {
      donut: {
        size: '72%',
        labels: {
          show: true,
          value: {
            show: true,
            fontSize: '20px',
            fontWeight: 800,
            color: props.isDark ? '#f8fafc' : '#0f172a',
            formatter: (v) => formatNum(v),
          },
          total: {
            show: true,
            label: 'إجمالي الطلاب',
            fontSize: '11px',
            fontWeight: 700,
            color: props.isDark ? '#94a3b8' : '#64748b',
            formatter: () =>
              formatNum((props.studentTracks || []).reduce((acc, t) => acc + Number(t.count || 0), 0)),
          },
        },
      },
    },
  },
  tooltip: {
    theme: props.isDark ? 'dark' : 'light',
    y: { formatter: (val) => `${formatNum(val)} طالب` },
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

/* ===== 5-Stage Connected Horizontal Pipeline (Card-Free) ===== */
.env-pipeline-wrap {
  padding: 14px 8px 12px;
  border-radius: 14px;
  background: rgba(var(--v-theme-on-surface), 0.025);
  border: 1px solid rgba(var(--v-border-color), 0.10);
}

.env-stepper-row {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  align-items: start;
}

.env-node-col {
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
}

.env-node-head {
  width: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  position: relative;
  margin-bottom: 8px;
}

.env-connector {
  position: absolute;
  top: 50%;
  height: 2px;
  width: calc(50% - 20px);
  background: rgba(var(--v-border-color), 0.18);
  transform: translateY(-50%);
}

.connector-prev {
  inset-inline-start: 0;
}

.connector-next {
  inset-inline-end: 0;
}

.env-node-circle {
  position: relative;
  z-index: 1;
  width: 34px;
  height: 34px;
  border-radius: 50%;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  transition: transform 0.2s ease;
}

.env-node-col.is-populated .env-node-circle {
  transform: scale(1.04);
}

.env-node-count {
  font-size: 1.05rem !important;
  font-weight: 800;
  font-variant-numeric: tabular-nums;
  line-height: 1.15;
  color: rgba(var(--v-theme-on-surface), 0.42);
}

.env-node-label {
  margin-top: 2px;
  font-size: 0.72rem !important;
  font-weight: 600;
  color: rgba(var(--v-theme-on-surface), 0.68);
}

.env-dist-bar {
  display: flex;
  height: 5px;
  margin: 0 12px;
  border-radius: 999px;
  background: rgba(var(--v-theme-on-surface), 0.06);
  overflow: hidden;
  gap: 2px;
}

.env-dist-seg {
  height: 100%;
  border-radius: 999px;
  transition: width 0.4s ease;
}

/* ===== Clean Borderless Executive Table for Active Exams ===== */
.exams-table-wrap {
  overflow-x: auto;
}

.exams-exec-table {
  width: 100%;
  border-collapse: collapse;
}

.exams-exec-table thead th {
  padding: 8px 10px 10px;
  text-align: right;
  font-size: 0.72rem !important;
  font-weight: 700;
  color: rgba(var(--v-theme-on-surface), 0.56);
  border-bottom: 1px solid rgba(var(--v-border-color), 0.16);
  white-space: nowrap;
}

.exams-exec-table tbody td {
  padding: 13px 10px;
  vertical-align: middle;
  border-bottom: 1px solid rgba(var(--v-border-color), 0.10);
}

.exams-exec-table tbody tr:last-child td {
  border-bottom: 0;
}

.exam-tr {
  transition: background-color 0.18s ease;
}

.exam-tr:hover {
  background-color: rgba(1, 116, 200, 0.045);
}

.ex-dot-indicator {
  width: 8px;
  height: 8px;
  min-width: 8px;
  border-radius: 50%;
}

.ex-title-block {
  min-width: 0;
}

.ex-name {
  font-size: 0.86rem !important;
  font-weight: 800;
  color: rgb(var(--v-theme-on-surface));
  line-height: 1.3;
}

.ex-sub {
  margin-top: 2px;
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 5px;
  font-size: 0.71rem !important;
  color: rgba(var(--v-theme-on-surface), 0.6);
}

.ex-subj {
  font-weight: 700;
  color: rgba(var(--v-theme-on-surface), 0.78);
}

.ex-code {
  font-family: ui-monospace, monospace !important;
  font-size: 0.68rem !important;
}

.ex-sep {
  opacity: 0.45;
}

.ex-metric-inline {
  display: inline-flex;
  align-items: baseline;
  gap: 4px;
  font-size: 0.82rem !important;
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}

.ex-env-stack {
  display: flex;
  flex-direction: column;
  gap: 1px;
  font-size: 0.8rem !important;
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}

.ex-unit {
  font-size: 0.7rem !important;
  font-weight: 500;
  color: rgba(var(--v-theme-on-surface), 0.56);
}

.text-brand-blue { color: #0174c8 !important; }
.text-brand-teal { color: #0d9488 !important; }

.seal-col {
  min-width: 132px;
}

.ex-seal-cell {
  min-width: 120px;
}

.ex-seal-ratio {
  font-size: 0.7rem !important;
  color: rgba(var(--v-theme-on-surface), 0.62);
  font-variant-numeric: tabular-nums;
}

.ex-seal-pct {
  font-size: 0.74rem !important;
  color: #0174c8;
  font-variant-numeric: tabular-nums;
}

.seal-track {
  height: 6px;
  border-radius: 999px;
  background: rgba(var(--v-theme-on-surface), 0.08);
  overflow: hidden;
}

.seal-fill {
  height: 100%;
  border-radius: 999px;
  background: linear-gradient(90deg, #0174c8, #2dd4bf);
  transition: width 0.45s cubic-bezier(0.4, 0, 0.2, 1);
}

.cursor-pointer {
  cursor: pointer;
}

@media (max-width: 640px) {
  .env-stepper-row {
    grid-template-columns: repeat(3, minmax(0, 1fr));
    row-gap: 12px;
  }
  .env-connector {
    display: none;
  }
}
</style>
