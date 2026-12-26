<template>
  <div class="omr-telemetry-monitor pa-4 pa-md-5" dir="rtl">
    <!-- ── Header Toolbar ───────────────────────────────────────────── -->
    <v-card class="rounded-xl border elevation-0 pa-4 mb-4">
      <div class="d-flex align-center justify-space-between flex-wrap ga-3">
        <div class="d-flex align-center ga-3">
          <v-avatar color="secondary" variant="tonal" size="40" rounded="lg">
            <v-icon size="22">mdi-speedometer</v-icon>
          </v-avatar>
          <div>
            <h2 class="text-subtitle-1 font-weight-bold text-high-emphasis mb-0">
              لوحة المراقبة الحية للأداء والعتاد
            </h2>
            <p class="text-caption text-medium-emphasis mb-0">
              قياسات فعلية بالمللي ثانية لمراحل التصحيح، حالة GPU/CPU، والطاقة الإنتاجية الحقيقية
            </p>
          </div>
        </div>

        <div class="d-flex align-center ga-2 flex-wrap">
          <v-switch
            v-model="autoRefresh"
            color="primary"
            density="compact"
            hide-details
            label="تحديث تلقائي (3 ث)"
            class="me-2"
          />
          <custom-btn
            type="show"
            label="مقارنة النموذجين"
            icon="mdi-flask-outline"
            color="secondary"
            variant="tonal"
            :click="() => $router.push('/omr-model-arena')"
          />
          <custom-btn
            type="show"
            label="تصفير العدادات"
            icon="mdi-restart"
            color="secondary"
            variant="tonal"
            :loading="isResetting"
            :click="handleReset"
          />
          <custom-btn
            type="show"
            label="تحديث الآن"
            icon="mdi-refresh"
            color="primary"
            variant="flat"
            :loading="isLoading"
            :click="fetchAll"
          />
        </div>
      </div>
    </v-card>

    <v-alert v-if="errorMsg" type="error" variant="tonal" rounded="lg" density="compact" class="mb-4" closable>
      {{ errorMsg }}
    </v-alert>

    <!-- ── Row 1: Unified Clean KPI Cards ───────────────────────────── -->
    <v-row dense class="mb-4">
      <v-col cols="12" sm="6" md="3">
        <v-card class="kpi-card rounded-xl border elevation-0 pa-4 h-100 d-flex flex-column justify-space-between">
          <div class="d-flex align-center justify-space-between mb-2">
            <span class="text-caption text-medium-emphasis">العتاد النشط</span>
            <v-chip
              size="x-small"
              :color="hardware.cuda_available ? 'success' : 'secondary'"
              variant="tonal"
              label
              class="font-weight-regular"
            >
              {{ hardware.cuda_available ? 'GPU CUDA' : 'CPU' }}
            </v-chip>
          </div>
          <div class="text-body-1 font-weight-bold text-high-emphasis text-truncate" :title="hardware.device_name">
            {{ hardware.device_name || 'CPU' }}
          </div>
          <div class="text-caption text-medium-emphasis mt-2 font-mono">
            {{ hardware.active_device || 'cpu' }}
            <span v-if="hardware.cuda_available"> • {{ hardware.allocated_vram_mb }} / {{ hardware.total_vram_mb }} MB</span>
          </div>
        </v-card>
      </v-col>

      <v-col cols="12" sm="6" md="3">
        <v-card class="kpi-card rounded-xl border elevation-0 pa-4 h-100 d-flex flex-column justify-space-between">
          <div class="d-flex align-center justify-space-between mb-2">
            <span class="text-caption text-medium-emphasis">السرعة الفعلية</span>
            <v-icon size="16" color="secondary">mdi-flash-outline</v-icon>
          </div>
          <div class="text-h6 font-weight-bold text-high-emphasis font-mono">
            <template v-if="hasLiveThroughput">
              {{ formatNum(effectivePerMinute) }} <span class="text-caption font-weight-regular text-medium-emphasis">ورقة/د</span>
            </template>
            <template v-else>—</template>
          </div>
          <div class="text-caption text-medium-emphasis mt-2">
            {{ hasLiveThroughput ? `${effectiveSps.toFixed(2)} ورقة/ثانية (قياس حي)` : 'بانتظار مسح أول ورقة' }}
          </div>
        </v-card>
      </v-col>

      <v-col cols="12" sm="6" md="3">
        <v-card class="kpi-card rounded-xl border elevation-0 pa-4 h-100 d-flex flex-column justify-space-between">
          <div class="d-flex align-center justify-space-between mb-2">
            <span class="text-caption text-medium-emphasis">الإنتاجية / ساعة</span>
            <v-icon size="16" color="secondary">mdi-clock-outline</v-icon>
          </div>
          <div class="text-h6 font-weight-bold text-high-emphasis font-mono">
            <template v-if="hasLiveThroughput">
              {{ formatNum(effectivePerHour) }} <span class="text-caption font-weight-regular text-medium-emphasis">ورقة/س</span>
            </template>
            <template v-else>—</template>
          </div>
          <div class="text-caption text-medium-emphasis mt-2">
            مقاس: {{ formatNum(telemetry.total_sheets || 0) }} ورقة • مراجعة: {{ telemetry.review_rate_pct || 0 }}%
          </div>
        </v-card>
      </v-col>

      <v-col cols="12" sm="6" md="3">
        <v-card class="kpi-card rounded-xl border elevation-0 pa-4 h-100 d-flex flex-column justify-space-between">
          <div class="d-flex align-center justify-space-between mb-2">
            <span class="text-caption text-medium-emphasis">المرحلة الأبطأ</span>
            <v-icon size="16" color="secondary">mdi-timer-sand</v-icon>
          </div>
          <div class="text-body-2 font-weight-bold text-high-emphasis">
            {{ stageLabel(telemetry.bottleneck_stage) }}
          </div>
          <div class="text-caption text-medium-emphasis mt-2">
            {{ telemetry.total_ms?.avg_ms ? `المتوسط: ${telemetry.total_ms.avg_ms} ms` : 'لم تُسجّل قراءات بعد' }}
            <span v-if="telemetry.total_ms?.p95_ms"> • P95: {{ telemetry.total_ms.p95_ms }} ms</span>
          </div>
        </v-card>
      </v-col>
    </v-row>

    <!-- ── Row 2: Ministry Scale Capacity Planner ───────────────────── -->
    <v-card class="rounded-xl border elevation-0 pa-4 mb-4">
      <div class="d-flex align-center justify-space-between flex-wrap ga-2 mb-3">
        <div class="d-flex align-center ga-2">
          <v-icon color="secondary" size="18">mdi-calculator-variant-outline</v-icon>
          <h3 class="text-body-2 font-weight-bold text-high-emphasis mb-0">
            حاسبة الطاقة الاستيعابية للوزارة (500,000 طالب)
          </h3>
        </div>
        <v-chip size="x-small" color="secondary" variant="tonal" label class="font-weight-regular">
          {{ hasLiveThroughput ? 'مبنية على القياس الحي الفعلي' : 'امسح ورقة لتفعيل التقدير الفعلي' }}
        </v-chip>
      </div>

      <v-row dense class="align-center">
        <v-col cols="12" md="4">
          <div class="d-flex align-center justify-space-between text-caption text-medium-emphasis mb-1">
            <span>عدد العمال المتوازيين (Workers)</span>
            <span class="font-mono font-weight-bold text-high-emphasis">{{ workerCount }}</span>
          </div>
          <v-slider
            v-model="workerCount"
            :min="1"
            :max="20"
            :step="1"
            color="primary"
            thumb-label
            hide-details
          />
        </v-col>

        <v-col cols="6" md="2">
          <div class="metric-tile pa-3 rounded-lg border text-center">
            <div class="text-caption text-medium-emphasis mb-1">ورقة / دقيقة</div>
            <div class="text-subtitle-2 font-weight-bold text-high-emphasis font-mono">
              {{ hasLiveThroughput ? formatNum(effectivePerMinute * workerCount) : '—' }}
            </div>
          </div>
        </v-col>

        <v-col cols="6" md="2">
          <div class="metric-tile pa-3 rounded-lg border text-center">
            <div class="text-caption text-medium-emphasis mb-1">ورقة / ساعة</div>
            <div class="text-subtitle-2 font-weight-bold text-high-emphasis font-mono">
              {{ hasLiveThroughput ? formatNum(effectivePerHour * workerCount) : '—' }}
            </div>
          </div>
        </v-col>

        <v-col cols="6" md="2">
          <div class="metric-tile pa-3 rounded-lg border text-center">
            <div class="text-caption text-medium-emphasis mb-1">مادة (500 ألف)</div>
            <div class="text-subtitle-2 font-weight-bold text-high-emphasis font-mono">
              {{ hasLiveThroughput ? hoursFor(500000) : '—' }}
            </div>
          </div>
        </v-col>

        <v-col cols="6" md="2">
          <div class="metric-tile pa-3 rounded-lg border text-center">
            <div class="text-caption text-medium-emphasis mb-1">7 مواد (3.5 مليون)</div>
            <div class="text-subtitle-2 font-weight-bold text-high-emphasis font-mono">
              {{ hasLiveThroughput ? hoursFor(3500000) : '—' }}
            </div>
          </div>
        </v-col>
      </v-row>
    </v-card>

    <!-- ── Row 3: Stage-Level Timing ────────────────────────────────── -->
    <v-card class="rounded-xl border elevation-0 pa-4 mb-4">
      <div class="d-flex align-center justify-space-between flex-wrap ga-2 mb-3">
        <div class="d-flex align-center ga-2">
          <v-icon color="secondary" size="18">mdi-timeline-clock-outline</v-icon>
          <h3 class="text-body-2 font-weight-bold text-high-emphasis mb-0">
            تفصيل زمن كل مرحلة (مللي ثانية)
          </h3>
        </div>
        <span class="text-caption text-medium-emphasis">
          متوسط القصاصات/ورقة: <span class="font-mono text-high-emphasis">{{ telemetry.avg_crops_per_sheet || 0 }}</span>
        </span>
      </div>

      <v-alert v-if="!hasLiveSamples" type="info" variant="tonal" rounded="lg" density="compact">
        لم تُصحَّح أوراق منذ تشغيل الخادم الحالي. عند المسح من <strong>/omr-scanner</strong> تظهر أرقام المراحل الفعلية تلقائياً.
      </v-alert>

      <v-table v-else density="compact" class="rounded-lg border">
        <thead>
          <tr>
            <th class="text-right text-caption font-weight-bold">المرحلة</th>
            <th class="text-center text-caption font-weight-bold">Avg</th>
            <th class="text-center text-caption font-weight-bold">P50</th>
            <th class="text-center text-caption font-weight-bold">P95</th>
            <th class="text-center text-caption font-weight-bold">Max</th>
            <th class="text-center text-caption font-weight-bold" style="min-width: 150px;">النسبة</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="(st, key) in telemetry.stages" :key="key">
            <td class="text-body-2">
              {{ stageLabel(String(key)) }}
              <v-chip
                v-if="key === telemetry.bottleneck_stage"
                size="x-small"
                color="warning"
                variant="tonal"
                label
                class="ms-2 font-weight-regular"
              >
                الأبطأ
              </v-chip>
            </td>
            <td class="text-center font-mono text-body-2">{{ st.avg_ms }} ms</td>
            <td class="text-center font-mono text-body-2">{{ st.p50_ms }} ms</td>
            <td class="text-center font-mono text-body-2">{{ st.p95_ms }} ms</td>
            <td class="text-center font-mono text-body-2">{{ st.max_ms }} ms</td>
            <td class="text-center">
              <div class="d-flex align-center ga-2">
                <v-progress-linear
                  :model-value="st.share_pct"
                  :color="key === telemetry.bottleneck_stage ? 'warning' : 'primary'"
                  height="6"
                  rounded
                />
                <span class="text-caption font-mono">{{ st.share_pct }}%</span>
              </div>
            </td>
          </tr>
        </tbody>
      </v-table>
    </v-card>

    <!-- ── Row 4: Active AI Models (Readable Full-Text Rows) ────────── -->
    <v-row dense>
      <v-col cols="12" md="6">
        <v-card class="rounded-xl border elevation-0 pa-4 h-100">
          <div class="d-flex align-center justify-space-between mb-3">
            <h3 class="text-body-2 font-weight-bold text-high-emphasis mb-0">
              1. Master Unified YOLOv8
            </h3>
            <v-chip size="x-small" color="success" variant="tonal" label class="font-weight-regular">
              الأساسي
            </v-chip>
          </div>
          <div class="spec-list text-caption">
            <div class="spec-row"><span class="text-medium-emphasis">الدور</span><span>التحقق الدفعي للتمييز بين filled / empty / crossed</span></div>
            <div class="spec-row"><span class="text-medium-emphasis">التشغيل الحي</span><span class="font-mono">imgsz={{ yoloRuntime.imgsz || 224 }} • pad={{ yoloRuntime.pad_ratio || 0.8 }} • {{ yoloRuntime.device || hardware.active_device || 'cpu' }}</span></div>
            <div class="spec-row"><span class="text-medium-emphasis">الأوزان</span><span class="font-mono">{{ primaryYoloCard.export_file || 'master_omr_yolo.pt' }}</span></div>
            <div v-if="primaryYoloCard.sha256" class="spec-row"><span class="text-medium-emphasis">SHA-256</span><span class="font-mono text-truncate">{{ primaryYoloCard.sha256 }}</span></div>
          </div>
        </v-card>
      </v-col>

      <v-col cols="12" md="6">
        <v-card class="rounded-xl border elevation-0 pa-4 h-100">
          <div class="d-flex align-center justify-space-between mb-3">
            <h3 class="text-body-2 font-weight-bold text-high-emphasis mb-0">
              2. Certified ResNet CNN v5.1b
            </h3>
            <v-chip size="x-small" color="secondary" variant="tonal" label class="font-weight-regular">
              المساند
            </v-chip>
          </div>
          <div class="spec-list text-caption">
            <div class="spec-row"><span class="text-medium-emphasis">الدور</span><span>تحكيم 5 حالات (فارغ / مظلل / نصف مظلل / ممسوح / مشطوب) مع Grad-CAM</span></div>
            <div class="spec-row"><span class="text-medium-emphasis">بوابة الأمان</span><span>إنتروبيا + كثافة فيزيائية + تحويل أي شك للمراجعة البشرية</span></div>
            <div class="spec-row"><span class="text-medium-emphasis">الأوزان</span><span class="font-mono">{{ auxCnnCard.export_file || 'omr_bubble_cnn_v2.pt' }}</span></div>
            <div v-if="auxCnnCard.sha256" class="spec-row"><span class="text-medium-emphasis">SHA-256</span><span class="font-mono text-truncate">{{ auxCnnCard.sha256 }}</span></div>
          </div>
        </v-card>
      </v-col>
    </v-row>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted, watch } from 'vue'
import { omrTelemetryAPI } from '@/services/omr/endpoints'

const isLoading = ref(false)
const isResetting = ref(false)
const errorMsg = ref('')
const autoRefresh = ref(false)
const workerCount = ref(4)

const metricsData = ref<any>({})
const telemetryData = ref<any>({})
let pollTimer: ReturnType<typeof setInterval> | null = null

const hardware = computed(() => metricsData.value.hardware || {})
const yoloRuntime = computed(() => telemetryData.value.yolo_runtime || metricsData.value.yolo_runtime || {})
const telemetry = computed(() => telemetryData.value.telemetry || metricsData.value.telemetry || {})
const primaryYoloCard = computed(() => metricsData.value.models?.primary_yolo || {})
const auxCnnCard = computed(() => metricsData.value.models?.auxiliary_cnn || {})

const hasLiveSamples = computed(() => Number(telemetry.value.total_sheets || 0) > 0)
const effectiveSps = computed(() => (
  hasLiveSamples.value && Number(telemetry.value.throughput_sheets_per_sec) > 0
    ? Number(telemetry.value.throughput_sheets_per_sec)
    : 0
))
const hasLiveThroughput = computed(() => effectiveSps.value > 0)
const effectivePerMinute = computed(() => Math.round(effectiveSps.value * 60))
const effectivePerHour = computed(() => Math.round(effectiveSps.value * 3600))

const STAGE_LABELS: Record<string, string> = {
  read_ms: '1. قراءة الصورة من القرص',
  qr_detect_ms: '2. فك الـ QR والباركود',
  alignment_ms: '3. محاذاة الزوايا الأربع (OpenCV)',
  crop_ms: '4. تقطيع الدوائر والكثافة الفيزيائية',
  ai_inference_ms: '5. استنتاج الذكاء الاصطناعي (YOLOv8 / CNN)',
  decision_ms: '6. مصفوفة القرار والدرجات',
  rendering_ms: '7. الرسم والتوليد البصري',
  db_commit_ms: '8. الحفظ الدفعي في PostgreSQL',
}

function stageLabel(key: string | null | undefined): string {
  return key ? (STAGE_LABELS[key] || key) : 'بانتظار البيانات'
}

function formatNum(n: number): string {
  return new Intl.NumberFormat('en-US').format(Math.round(n || 0))
}

function hoursFor(totalSheets: number): string {
  const perHour = effectivePerHour.value * Math.max(1, workerCount.value)
  if (!perHour) return '—'
  const hrs = totalSheets / perHour
  if (hrs < 1) return `${Math.round(hrs * 60)} دقيقة`
  if (hrs < 48) return `${hrs.toFixed(1)} ساعة`
  return `${(hrs / 24).toFixed(1)} يوم`
}

async function fetchAll() {
  isLoading.value = true
  errorMsg.value = ''
  try {
    const [mRes, tRes] = await Promise.all([omrTelemetryAPI.getAiMetrics(), omrTelemetryAPI.getTelemetry()])
    metricsData.value = mRes.data || {}
    telemetryData.value = tRes.data || {}
    const hwErr = metricsData.value?.hardware?.error || telemetryData.value?.yolo_runtime?.error
    if (hwErr) {
      errorMsg.value = `تعذر قراءة بعض تفاصيل العتاد/الذكاء الاصطناعي (يعمل بوضع CPU/محدود): ${hwErr}`
    }
  } catch (err: any) {
    const data = err?.response?.data
    const details = data?.details ? ` (${typeof data.details === 'string' ? data.details : JSON.stringify(data.details)})` : ''
    errorMsg.value = `${data?.message || data?.detail || err?.message || 'تعذر الاتصال بخادم المراقبة'}${details}`
  } finally {
    isLoading.value = false
  }
}

async function handleReset() {
  isResetting.value = true
  try {
    await omrTelemetryAPI.resetTelemetry()
    await fetchAll()
  } catch (err: any) {
    errorMsg.value = err?.message || 'تعذر تصفير العدادات'
  } finally {
    isResetting.value = false
  }
}

watch(autoRefresh, (val) => {
  if (pollTimer) { clearInterval(pollTimer); pollTimer = null }
  if (val) pollTimer = setInterval(fetchAll, 3000)
})

onMounted(fetchAll)
onUnmounted(() => { if (pollTimer) clearInterval(pollTimer) })
</script>

<style scoped>
.kpi-card { background: rgb(var(--v-theme-surface)); }
.metric-tile { background: rgb(var(--v-theme-background)); }
.spec-list { display: flex; flex-direction: column; gap: 8px; }
.spec-row { display: grid; grid-template-columns: 92px minmax(0, 1fr); gap: 8px; align-items: start; }
</style>
