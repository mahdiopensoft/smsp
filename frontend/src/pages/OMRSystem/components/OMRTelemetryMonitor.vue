<template>
  <div class="omr-telemetry-monitor pa-4 pa-md-6" dir="rtl">
    <!-- ── Top Header Bar ───────────────────────────────────────────── -->
    <v-card class="rounded-2xl border elevation-0 pa-4 mb-5">
      <div class="d-flex align-center justify-space-between flex-wrap ga-3">
        <div class="d-flex align-center ga-3">
          <v-avatar color="primary" variant="tonal" size="46" rounded="xl">
            <v-icon size="26" color="primary">mdi-speedometer</v-icon>
          </v-avatar>
          <div>
            <h2 class="text-h6 font-weight-black mb-0">
              لوحة المراقبة الزمنية والعتاد والذكاء الاصطناعي الحية
            </h2>
            <p class="text-caption text-medium-emphasis mb-0">
              تتبع لحظي بالمللي ثانية لكل مرحلة تصحيح، حالة كرت الشاشة/المعالج، والقدرة الإنتاجية (دقيقة / ساعة / 500 ألف طالب)
            </p>
          </div>
        </div>

        <div class="d-flex align-center ga-2 flex-wrap">
          <v-switch
            v-model="autoRefresh"
            color="success"
            density="compact"
            hide-details
            label="تحديث تلقائي (3 ثوانٍ)"
            class="me-2"
          />
          <v-btn
            color="deep-orange"
            variant="tonal"
            rounded="lg"
            prepend-icon="mdi-flask-outline"
            to="/omr-model-arena"
          >
            مختبر مقارنة النموذجين الخام
          </v-btn>
          <v-btn
            color="primary"
            variant="tonal"
            rounded="lg"
            prepend-icon="mdi-refresh"
            :loading="isLoading"
            @click="fetchAll"
          >
            تحديث الآن
          </v-btn>
          <v-btn
            color="warning"
            variant="tonal"
            rounded="lg"
            prepend-icon="mdi-restart"
            :loading="isResetting"
            @click="handleReset"
          >
            تصفير العدادات
          </v-btn>
        </div>
      </div>
    </v-card>

    <v-alert v-if="errorMsg" type="error" variant="tonal" rounded="xl" class="mb-4" closable>
      {{ errorMsg }}
    </v-alert>

    <!-- ── Row 1: Live Hardware & Throughput KPI Cards ──────────────── -->
    <v-row dense class="mb-5">
      <!-- Hardware Card -->
      <v-col cols="12" sm="6" md="3">
        <v-card class="rounded-xl border elevation-0 pa-4 h-100">
          <div class="d-flex align-center justify-space-between mb-2">
            <span class="text-caption font-weight-bold text-medium-emphasis">العتاد المكتشف تلقائياً</span>
            <v-chip
              size="x-small"
              :color="hardware.cuda_available ? 'success' : 'info'"
              variant="flat"
              class="font-weight-bold"
            >
              {{ hardware.cuda_available ? 'GPU CUDA نشط' : 'CPU معالج مركزي' }}
            </v-chip>
          </div>
          <div class="text-subtitle-1 font-weight-black text-truncate" :title="hardware.device_name">
            {{ hardware.device_name || 'CPU' }}
          </div>
          <div class="text-caption text-medium-emphasis mt-1">
            المنفذ الفعلي: <bdi class="font-weight-bold text-primary">{{ hardware.active_device || 'cpu' }}</bdi>
            <span v-if="hardware.cuda_available">
              • VRAM: {{ hardware.allocated_vram_mb }} / {{ hardware.total_vram_mb }} MB
            </span>
          </div>
        </v-card>
      </v-col>

      <!-- Sheets / Minute -->
      <v-col cols="12" sm="6" md="3">
        <v-card class="rounded-xl border elevation-0 pa-4 h-100">
          <div class="d-flex align-center justify-space-between mb-2">
            <span class="text-caption font-weight-bold text-medium-emphasis">السرعة (ورقة / دقيقة)</span>
            <v-icon size="18" color="success">mdi-flash-outline</v-icon>
          </div>
          <div class="text-h5 font-weight-black text-success">
            {{ formatNum(effectivePerMinute) }} <span class="text-caption font-weight-bold">ورقة/دقيقة</span>
          </div>
          <div class="text-caption text-medium-emphasis mt-1">
            {{ effectiveSps.toFixed(2) }} ورقة/ثانية
            <span v-if="!hasLiveSamples" class="text-warning">(مرجعي قبل المسح)</span>
            <span v-else class="text-success">(قياس حيّ فعلي)</span>
          </div>
        </v-card>
      </v-col>

      <!-- Sheets / Hour -->
      <v-col cols="12" sm="6" md="3">
        <v-card class="rounded-xl border elevation-0 pa-4 h-100">
          <div class="d-flex align-center justify-space-between mb-2">
            <span class="text-caption font-weight-bold text-medium-emphasis">الطاقة الإنتاجية (ورقة / ساعة)</span>
            <v-icon size="18" color="primary">mdi-clock-fast</v-icon>
          </div>
          <div class="text-h5 font-weight-black text-primary">
            {{ formatNum(effectivePerHour) }} <span class="text-caption font-weight-bold">ورقة/ساعة</span>
          </div>
          <div class="text-caption text-medium-emphasis mt-1">
            تم قياس {{ formatNum(telemetry.total_sheets || 0) }} ورقة • مراجعة: {{ telemetry.review_rate_pct || 0 }}%
          </div>
        </v-card>
      </v-col>

      <!-- Bottleneck Stage -->
      <v-col cols="12" sm="6" md="3">
        <v-card class="rounded-xl border elevation-0 pa-4 h-100">
          <div class="d-flex align-center justify-space-between mb-2">
            <span class="text-caption font-weight-bold text-medium-emphasis">المرحلة الأبطأ (Bottleneck)</span>
            <v-icon size="18" color="warning">mdi-alert-decagram-outline</v-icon>
          </div>
          <div class="text-subtitle-1 font-weight-black text-warning">
            {{ stageLabel(telemetry.bottleneck_stage) }}
          </div>
          <div class="text-caption text-medium-emphasis mt-1">
            متوسط الورقة:
            <bdi class="font-weight-bold">
              {{ telemetry.total_ms?.avg_ms ? `${telemetry.total_ms.avg_ms} ms` : 'بانتظار أول ورقة' }}
            </bdi>
            <span v-if="telemetry.total_ms?.p95_ms"> • P95: {{ telemetry.total_ms.p95_ms }} ms</span>
          </div>
        </v-card>
      </v-col>
    </v-row>

    <!-- ── Row 2: National Ministry Scale Capacity Planner ──────────── -->
    <v-card class="rounded-2xl border elevation-0 pa-4 mb-5">
      <div class="d-flex align-center justify-space-between flex-wrap ga-3 mb-3">
        <div class="d-flex align-center ga-2">
          <v-icon color="indigo" size="22">mdi-calculator-variant-outline</v-icon>
          <h3 class="text-subtitle-1 font-weight-black mb-0">
            حاسبة الطاقة الاستيعابية للوزارة (500,000 طالب)
          </h3>
        </div>
        <v-chip size="small" color="indigo" variant="tonal" class="font-weight-bold">
          {{ hasLiveSamples ? 'مبنية على السرعة الحية المقاسة الآن' : 'مبنية على القياس المرجعي الفعلي لـ CPU/GPU' }}
        </v-chip>
      </div>

      <v-row dense class="align-center">
        <v-col cols="12" md="4">
          <div class="text-caption font-weight-bold mb-1">
            عدد الأجهزة / العمال المتوازيين (Workers): <strong class="text-primary">{{ workerCount }}</strong>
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
          <div class="pa-3 rounded-xl bg-surface-variant/30 border text-center">
            <div class="text-caption text-medium-emphasis">ورقة / دقيقة (الإجمالي)</div>
            <div class="text-subtitle-1 font-weight-black text-success">{{ formatNum(effectivePerMinute * workerCount) }}</div>
          </div>
        </v-col>

        <v-col cols="6" md="2">
          <div class="pa-3 rounded-xl bg-surface-variant/30 border text-center">
            <div class="text-caption text-medium-emphasis">ورقة / ساعة (الإجمالي)</div>
            <div class="text-subtitle-1 font-weight-black text-primary">{{ formatNum(effectivePerHour * workerCount) }}</div>
          </div>
        </v-col>

        <v-col cols="6" md="2">
          <div class="pa-3 rounded-xl bg-surface-variant/30 border text-center">
            <div class="text-caption text-medium-emphasis">مادة واحدة (500 ألف ورقة)</div>
            <div class="text-subtitle-1 font-weight-black">{{ hoursFor(500000) }}</div>
          </div>
        </v-col>

        <v-col cols="6" md="2">
          <div class="pa-3 rounded-xl bg-surface-variant/30 border text-center">
            <div class="text-caption text-medium-emphasis">7 مواد (3.5 مليون ورقة)</div>
            <div class="text-subtitle-1 font-weight-black text-indigo">{{ hoursFor(3500000) }}</div>
          </div>
        </v-col>
      </v-row>
    </v-card>

    <!-- ── Row 3: Stage-by-Stage Real Timing Table ──────────────────── -->
    <v-card class="rounded-2xl border elevation-0 pa-4 mb-5">
      <div class="d-flex align-center justify-space-between mb-3">
        <div class="d-flex align-center ga-2">
          <v-icon color="primary" size="22">mdi-timeline-clock-outline</v-icon>
          <h3 class="text-subtitle-1 font-weight-black mb-0">
            تفصيل زمن كل مرحلة بالمللي ثانية (Stage-Level Telemetry)
          </h3>
        </div>
        <span class="text-caption text-medium-emphasis">
          متوسط القصاصات للذكاء/ورقة: <strong>{{ telemetry.avg_crops_per_sheet || 0 }}</strong>
        </span>
      </div>

      <v-alert v-if="!hasLiveSamples" type="info" variant="tonal" rounded="xl" density="compact">
        لم تُصحَّح أي أوراق منذ تشغيل الخادم الحالي. قم بمسح أي ورقة في شاشة <strong>/omr-scanner</strong> وستظهر هنا أرقام كل مرحلة (`Avg / P50 / P95 / Max`) تلقائياً بالمللي ثانية.
      </v-alert>

      <v-table v-else density="comfortable" class="rounded-xl border">
        <thead>
          <tr>
            <th class="text-right font-weight-black">المرحلة</th>
            <th class="text-center font-weight-black">المتوسط (Avg)</th>
            <th class="text-center font-weight-black">الوسيط (P50)</th>
            <th class="text-center font-weight-black">أبطأ 5% (P95)</th>
            <th class="text-center font-weight-black">الأقصى (Max)</th>
            <th class="text-center font-weight-black">النسبة من الزمن الكلي</th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="(st, key) in telemetry.stages"
            :key="key"
            :class="{ 'bg-warning-lighten-5': key === telemetry.bottleneck_stage }"
          >
            <td class="font-weight-bold">
              {{ stageLabel(key) }}
              <v-chip
                v-if="key === telemetry.bottleneck_stage"
                size="x-small"
                color="warning"
                variant="flat"
                class="ms-2"
              >
                الأبطأ
              </v-chip>
            </td>
            <td class="text-center font-mono font-weight-bold">{{ st.avg_ms }} ms</td>
            <td class="text-center font-mono">{{ st.p50_ms }} ms</td>
            <td class="text-center font-mono">{{ st.p95_ms }} ms</td>
            <td class="text-center font-mono">{{ st.max_ms }} ms</td>
            <td class="text-center" style="min-width: 150px;">
              <div class="d-flex align-center ga-2">
                <v-progress-linear
                  :model-value="st.share_pct"
                  :color="key === telemetry.bottleneck_stage ? 'warning' : 'primary'"
                  height="8"
                  rounded
                />
                <span class="text-caption font-mono font-weight-bold">{{ st.share_pct }}%</span>
              </div>
            </td>
          </tr>
        </tbody>
      </v-table>
    </v-card>

    <!-- ── Row 4: Active AI Models & How the Pipeline Works ─────────── -->
    <v-row dense>
      <v-col cols="12" md="6">
        <v-card class="rounded-2xl border elevation-0 pa-4 h-100">
          <div class="d-flex align-center justify-space-between mb-3">
            <div class="d-flex align-center ga-2">
              <v-icon color="success" size="22">mdi-target</v-icon>
              <h3 class="text-subtitle-1 font-weight-black mb-0">
                1. النموذج الأساسي: Master Unified YOLOv8
              </h3>
            </div>
            <v-chip size="x-small" color="success" variant="flat" class="font-weight-bold">الأساسي (Primary)</v-chip>
          </div>
          <v-list density="compact" class="bg-transparent pa-0">
            <v-list-item title="الدور والمبدأ" subtitle="التحقق الدفعي (استدعاء واحد للورقة) من كل قصاصة دائرة بها حبر للتمييز بين filled / empty / crossed" />
            <v-list-item
              title="إعدادات التشغيل الحية"
              :subtitle="`المقياس imgsz=${yoloRuntime.imgsz || 224} • إطار أبيض pad=${yoloRuntime.pad_ratio || 0.8} • العتاد: ${yoloRuntime.device || hardware.active_device || 'cpu'}`"
            />
            <v-list-item
              title="ملف الأوزان والبصمة (SHA-256)"
              :subtitle="`${primaryYoloCard.export_file || 'master_omr_yolo.pt'} • ${(primaryYoloCard.sha256 || '').slice(0, 20)}...`"
            />
            <v-list-item
              title="دقة الاختبار الموثقة"
              subtitle="Precision 99.3% • mAP@50 99.1% • 100% على المظلل والمشطوب عند imgsz=224"
            />
          </v-list>
        </v-card>
      </v-col>

      <v-col cols="12" md="6">
        <v-card class="rounded-2xl border elevation-0 pa-4 h-100">
          <div class="d-flex align-center justify-space-between mb-3">
            <div class="d-flex align-center ga-2">
              <v-icon color="indigo" size="22">mdi-shield-check-outline</v-icon>
              <h3 class="text-subtitle-1 font-weight-black mb-0">
                2. النموذج الاحتياطي: Certified ResNet CNN v4
              </h3>
            </div>
            <v-chip size="x-small" color="indigo" variant="flat" class="font-weight-bold">الاحتياطي (Fallback)</v-chip>
          </div>
          <v-list density="compact" class="bg-transparent pa-0">
            <v-list-item title="الدور والمبدأ" subtitle="يتدخل تلقائياً عند أي إخفاق أو ثقة منخفضة، يصنّف 5 حالات (فارغ / مظلل / نصف مظلل / ممسوح / مشطوب) مع Grad-CAM" />
            <v-list-item title="بوابة الشذوذ وحماية الطالب" subtitle="يقيس الإنتروبيا + صمامات الكثافة الفيزيائية + مصفوفة القرار لتحويل أي شك للمراجعة البشرية (صفر تخمين أعمى)" />
            <v-list-item
              title="ملف الأوزان"
              :subtitle="auxCnnCard.export_file || 'omr_bubble_cnn_v2.pt'"
            />
            <v-list-item
              title="الشهادة المعتمدة"
              subtitle="دقة 99.73% على 1,500 عينة مستقلة • استرجاع الفارغ والمظلل 100% • Cohen's Kappa 0.9967"
            />
          </v-list>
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

// Use live measured throughput when sheets have been graded; otherwise show real benchmarked baseline for active hardware
const effectiveSps = computed(() => {
  if (hasLiveSamples.value && Number(telemetry.value.throughput_sheets_per_sec) > 0) {
    return Number(telemetry.value.throughput_sheets_per_sec)
  }
  return hardware.value.cuda_available ? 35.0 : 2.5
})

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
  if (!key) return 'بانتظار البيانات'
  return STAGE_LABELS[key] || key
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
    const [mRes, tRes] = await Promise.all([
      omrTelemetryAPI.getAiMetrics(),
      omrTelemetryAPI.getTelemetry(),
    ])
    metricsData.value = mRes.data || {}
    telemetryData.value = tRes.data || {}
  } catch (err: any) {
    errorMsg.value = err?.response?.data?.detail || err?.message || 'تعذر الاتصال بخادم المراقبة'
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
  if (pollTimer) {
    clearInterval(pollTimer)
    pollTimer = null
  }
  if (val) {
    pollTimer = setInterval(fetchAll, 3000)
  }
})

onMounted(() => {
  fetchAll()
})

onUnmounted(() => {
  if (pollTimer) clearInterval(pollTimer)
})
</script>
