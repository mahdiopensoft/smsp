<template>
  <div v-if="job" class="import-job-sheet rounded-xl border-subtle bg-surface overflow-hidden mb-5">
    <!-- Top Identity & Timing Row -->
    <div class="px-5 py-3.5 d-flex align-center justify-space-between flex-wrap gap-2 border-b">
      <div class="d-flex align-center gap-2 flex-wrap">
        <v-chip label size="small" :color="statusColor" variant="tonal" class="font-weight-medium">
          <v-progress-circular v-if="isActive" indeterminate size="12" width="2" class="me-2" />
          <v-icon v-else-if="isCompleted" size="14" class="me-1">mdi-check-circle-outline</v-icon>
          <v-icon v-else-if="isFailed" size="14" class="me-1">mdi-alert-circle-outline</v-icon>
          {{ statusBadgeLabel }}
        </v-chip>
        <span class="text-body-2 font-weight-bold text-high-emphasis">
          {{ job.exam_title || 'استيراد النماذج الجاهزة' }}
        </span>
        <v-chip v-if="job.reference_code" label size="x-small" color="primary" variant="tonal" class="font-mono font-weight-medium">
          {{ job.reference_code }}
        </v-chip>
      </div>

      <div class="d-flex align-center gap-3 text-caption font-mono text-medium-emphasis">
        <span v-if="isActive && job.current_model_code">النموذج الحالي: {{ job.current_model_code }}</span>
        <span v-if="job.elapsed_seconds > 0">المنقضي: {{ formatDuration(job.elapsed_seconds) }}</span>
        <custom-btn
          v-if="!isActive"
          type="show"
          label="إخفاء"
          icon="mdi-close"
          variant="text"
          color="secondary"
          :click="() => $emit('dismiss')"
        />
      </div>
    </div>

    <!-- Body: Official Progress Bar + Telemetry + 3-Step Track -->
    <div class="px-5 py-4">
      <div class="d-flex align-center gap-3 mb-3">
        <v-progress-linear
          :model-value="progressPct"
          :color="statusColor"
          :indeterminate="isActive && progressPct <= 2"
          height="10"
          rounded="pill"
          bg-opacity="0.14"
          class="flex-grow-1 job-progress-bar"
          :class="{ 'is-active': isActive && progressPct > 2 }"
        />
        <span class="text-subtitle-2 font-mono font-weight-bold progress-pct-label" :class="`text-${statusColor}`">
          {{ progressPct }}%
        </span>
      </div>

      <div class="d-flex align-center flex-wrap gap-2 text-caption text-medium-emphasis mb-4">
        <span>
          النماذج المحفوظة:
          <strong class="font-mono text-high-emphasis">{{ formatInt(job.processed_models) }}</strong>
          / {{ formatInt(job.total_models) }}
        </span>
        <span class="dot-sep">•</span>
        <span>
          الأسئلة المحفوظة:
          <strong class="font-mono text-high-emphasis">{{ formatInt(job.processed_questions) }}</strong>
          / {{ formatInt(job.total_questions) }}
        </span>
      </div>

      <!-- 3-Step Official Connected Milestone Track -->
      <div class="stepper-track mb-3">
        <div v-for="step in steps" :key="step.key" class="stepper-node" :class="`node-${step.state}`">
          <div class="node-circle">
            <v-progress-circular v-if="step.state === 'active'" indeterminate size="13" width="2" color="primary" />
            <v-icon v-else-if="step.state === 'done'" size="14" color="white">mdi-check</v-icon>
            <v-icon v-else-if="step.state === 'failed'" size="14" color="white">mdi-close</v-icon>
            <span v-else class="font-mono">{{ step.num }}</span>
          </div>
          <div class="node-label">{{ step.label }}</div>
        </div>
      </div>

      <div v-if="isActive" class="d-flex align-center gap-2 text-caption text-medium-emphasis pt-3 border-t">
        <v-icon size="16" color="primary">mdi-shield-check-outline</v-icon>
        <span>تستمر عملية الاستيراد والحفظ في الخلفية بأمان؛ تم قفل «تصفير الكل» و«تفريغ السلة» مؤقتاً لحين الاكتمال.</span>
      </div>

      <v-alert v-if="isFailed && job.error_message" type="error" variant="tonal" density="compact" class="rounded-lg mt-2 text-caption">
        <strong>تفاصيل التعثّر:</strong> {{ job.error_message }}
      </v-alert>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  job: { type: Object, default: null },
})

defineEmits(['dismiss'])

const isActive = computed(() => Boolean(props.job?.is_active))
const isCompleted = computed(() => props.job?.status === 'completed')
const isFailed = computed(() => props.job?.status === 'failed')
const progressPct = computed(() => (isCompleted.value ? 100 : Math.max(0, Math.min(100, Number(props.job?.progress_percent || 0)))))
const statusColor = computed(() => (isCompleted.value ? 'success' : (isFailed.value ? 'error' : 'primary')))

const statusBadgeLabel = computed(() => ({
  queued: 'في طابور المعالجة',
  validating: 'التحقق من النماذج',
  persisting_models: 'جاري حفظ النماذج والأسئلة',
  finalizing: 'التوثيق النهائي',
  completed: 'اكتمل الاستيراد بنجاح',
  failed: 'تعثّر الاستيراد',
}[props.job?.status] || 'جاري المعالجة'))

const STAGE_ORDER = ['validating', 'persisting_models', 'finalizing']
const steps = computed(() => {
  const defs = [
    { key: 'validating', num: 1, label: 'التحقق والتدقيق' },
    { key: 'persisting_models', num: 2, label: 'حفظ النماذج والأسئلة' },
    { key: 'finalizing', num: 3, label: 'التوثيق النهائي' },
  ]
  const s = props.job?.status
  const curIdx = STAGE_ORDER.indexOf(s)
  return defs.map((d, idx) => {
    let state = 'pending'
    if (s === 'completed') state = 'done'
    else if (s === 'failed') state = idx < Math.max(1, curIdx) ? 'done' : 'failed'
    else if (s === 'queued') state = idx === 0 ? 'active' : 'pending'
    else if (curIdx > idx) state = 'done'
    else if (curIdx === idx) state = 'active'
    return { ...d, state }
  })
})

function formatInt(val) {
  const n = Number(val || 0)
  return Number.isFinite(n) ? n.toLocaleString('en-US') : '0'
}

function formatDuration(sec) {
  const total = Math.round(Number(sec || 0))
  if (total <= 0) return ''
  if (total < 60) return `${total} ث`
  const mins = Math.floor(total / 60)
  const rem = total % 60
  return rem > 0 ? `${mins} د ${rem} ث` : `${mins} د`
}
</script>

<style scoped>
.border-subtle { border: 1px solid rgba(var(--v-border-color), 0.16); }
.dot-sep { opacity: 0.4; }
.gap-2 { gap: 8px; }
.gap-3 { gap: 12px; }
.progress-pct-label { min-width: 46px; text-align: end; font-variant-numeric: tabular-nums; }
.stepper-track { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 8px; position: relative; }
.stepper-node { display: flex; flex-direction: column; align-items: center; text-align: center; gap: 6px; position: relative; }
.stepper-node::before { content: ''; position: absolute; top: 13px; inset-inline-start: calc(50% + 16px); width: calc(100% - 24px); height: 2px; background: rgba(var(--v-border-color), 0.18); }
.stepper-node:last-child::before { display: none; }
.stepper-node.node-done::before { background: rgba(var(--v-theme-success), 0.55); }
.node-circle { width: 26px; height: 26px; border-radius: 50%; display: flex; align-items: center; justify-content: center; font-size: 0.75rem; font-weight: 700; border: 1.5px solid rgba(var(--v-border-color), 0.3); background: rgb(var(--v-theme-surface)); color: rgba(var(--v-theme-on-surface), 0.6); position: relative; z-index: 1; }
.node-done .node-circle { background: rgb(var(--v-theme-success)); border-color: rgb(var(--v-theme-success)); color: #fff; }
.node-active .node-circle { border-color: rgb(var(--v-theme-primary)); background: rgba(var(--v-theme-primary), 0.08); }
.node-failed .node-circle { background: rgb(var(--v-theme-error)); border-color: rgb(var(--v-theme-error)); color: #fff; }
.node-label { font-size: 0.75rem; color: rgba(var(--v-theme-on-surface), 0.65); }
.node-active .node-label { color: rgb(var(--v-theme-primary)); font-weight: 700; }
.node-done .node-label { color: rgba(var(--v-theme-on-surface), 0.85); font-weight: 500; }
.node-failed .node-label { color: rgb(var(--v-theme-error)); font-weight: 600; }
.job-progress-bar :deep(.v-progress-linear__determinate) { transition: width 0.65s cubic-bezier(0.22, 1, 0.36, 1) !important; position: relative; overflow: hidden; border-radius: 999px; }
.job-progress-bar.is-active :deep(.v-progress-linear__determinate)::after { content: ''; position: absolute; inset: 0; width: 45%; background: linear-gradient(90deg, transparent 0%, rgba(255, 255, 255, 0.42) 50%, transparent 100%); animation: progressSweepRtl 1.8s ease-in-out infinite; }
@keyframes progressSweepRtl { 0% { right: -45%; } 100% { right: 110%; } }
@media (prefers-reduced-motion: reduce) { .job-progress-bar.is-active :deep(.v-progress-linear__determinate)::after { animation: none; } }
</style>
