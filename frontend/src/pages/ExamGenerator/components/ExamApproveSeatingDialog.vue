<template>
  <CustomDialog
    :model-value="modelValue"
    width="680"
    height="auto"
    title="اعتماد الاختبار وتسكين الطلاب"
    :subTitle="dialogSubtitle"
    :showClose="true"
    @update:model-value="onDialogToggle"
  >
    <div class="formal-approval-shell">
      <!-- Unified Official Document Sheet (Single Clean Container) -->
      <div class="doc-sheet rounded-xl border-subtle bg-surface overflow-hidden">
        <!-- Exam Identity Header -->
        <div class="px-5 py-4 d-flex align-center justify-space-between flex-wrap gap-3 border-b">
          <div class="d-flex align-center gap-3 min-w-0">
            <v-avatar size="38" :color="headerAccentColor" variant="tonal" rounded="lg">
              <v-icon size="20" :color="headerAccentColor">{{ headerIcon }}</v-icon>
            </v-avatar>
            <div class="min-w-0">
              <div class="text-subtitle-1 font-weight-bold text-high-emphasis text-truncate">
                {{ exam?.title || statusPayload?.exam_title || 'الاختبار' }}
              </div>
              <div class="text-caption text-medium-emphasis d-flex align-center gap-2 flex-wrap">
                <span v-if="subjectLabel">{{ subjectLabel }}</span>
                <span v-if="subjectLabel && trackLabel">•</span>
                <span v-if="trackLabel">{{ trackLabel }}</span>
              </div>
            </div>
          </div>
          <v-chip v-if="job?.reference_code" label size="small" color="primary" variant="tonal" class="font-mono font-weight-medium">
            {{ job.reference_code }}
          </v-chip>
        </div>

        <!-- Clean 3-Column Spec Strip (Divided by Hairlines, No Nested Boxes) -->
        <div class="spec-strip border-b">
          <div class="spec-cell">
            <div class="spec-label">النماذج النشطة</div>
            <div class="spec-val font-mono">{{ formatCountInt(modelsCount) }} نموذج</div>
          </div>
          <div class="spec-cell">
            <div class="spec-label">الطلاب المؤهلون للتسكين</div>
            <div class="spec-val font-mono d-flex align-center gap-2">
              <v-progress-circular v-if="loadingStatus && eligibleCount === null" indeterminate size="14" width="2" color="primary" />
              <span v-else :class="eligibleCount === 0 ? 'text-error' : 'text-primary'">
                {{ eligibleCount !== null ? `${formatCountInt(eligibleCount)} طالب` : '—' }}
              </span>
            </div>
          </div>
          <div class="spec-cell">
            <div class="spec-label">آلية التنفيذ</div>
            <div class="spec-val">معالجة خلفية آمنة</div>
          </div>
        </div>

        <!-- BODY A: LIVE PROGRESS / COMPLETED / FAILED -->
        <div v-if="showMonitor" class="px-5 py-4">
          <div class="d-flex align-center justify-space-between flex-wrap gap-2 mb-3">
            <v-chip label size="small" :color="statusColor" variant="tonal" class="font-weight-medium">
              <v-progress-circular v-if="isJobActive" indeterminate size="12" width="2" class="me-2" />
              <v-icon v-else-if="isCompleted" size="14" class="me-1">mdi-check-circle-outline</v-icon>
              <v-icon v-else-if="isFailed" size="14" class="me-1">mdi-alert-circle-outline</v-icon>
              {{ statusBadgeText }}
            </v-chip>

            <div class="text-caption font-mono text-medium-emphasis d-flex align-center gap-3">
              <span v-if="job?.elapsed_seconds > 0">المنقضي: {{ formatApprovalDuration(job.elapsed_seconds) }}</span>
              <span v-if="isJobActive && etaText">المتبقي: {{ etaText }}</span>
            </div>
          </div>

          <!-- Official Smooth Progress Bar -->
          <div class="d-flex align-center gap-3 mb-3">
            <v-progress-linear
              :model-value="progressPct"
              :color="statusColor"
              :indeterminate="isJobActive && progressPct <= 1"
              height="10"
              rounded="pill"
              bg-opacity="0.14"
              class="flex-grow-1 job-progress-bar"
              :class="{ 'is-active': isJobActive && progressPct > 1 }"
            />
            <span class="text-subtitle-2 font-mono font-weight-bold progress-pct-label" :class="`text-${statusColor}`">
              {{ progressPct }}%
            </span>
          </div>

          <!-- Crisp Live Telemetry Summary -->
          <div class="telemetry-row text-caption text-medium-emphasis mb-5">
            <span>
              المسكّنون:
              <strong class="font-mono text-high-emphasis">{{ formatCountInt(job?.processed_students || 0) }}</strong>
              / {{ formatCountInt(job?.total_students || eligibleCount || 0) }}
            </span>
            <span class="dot-sep">•</span>
            <span>
              المفاتيح المجمّدة:
              <strong class="font-mono text-high-emphasis">{{ formatCountInt(job?.frozen_models || 0) }}</strong>
              / {{ formatCountInt(job?.total_models || modelsCount) }}
            </span>
            <template v-if="job?.throughput_per_sec > 0">
              <span class="dot-sep">•</span>
              <span>
                السرعة:
                <strong class="font-mono text-high-emphasis">{{ formatCountInt(Math.round(job.throughput_per_sec)) }}</strong>
                طالب/ث
              </span>
            </template>
          </div>

          <!-- Official Connected 4-Step Milestone Track -->
          <div class="stepper-track mb-4">
            <div v-for="step in pipelineSteps" :key="step.key" class="stepper-node" :class="`node-${step.state}`">
              <div class="node-circle">
                <v-progress-circular v-if="step.state === 'active'" indeterminate size="13" width="2" color="primary" />
                <v-icon v-else-if="step.state === 'done'" size="14" color="white">mdi-check</v-icon>
                <v-icon v-else-if="step.state === 'failed'" size="14" color="white">mdi-close</v-icon>
                <span v-else class="font-mono">{{ step.num }}</span>
              </div>
              <div class="node-label">{{ step.label }}</div>
            </div>
          </div>

          <div v-if="isJobActive" class="calm-note d-flex align-center gap-2 text-caption text-medium-emphasis pt-3 border-t">
            <v-icon size="16" color="primary">mdi-shield-check-outline</v-icon>
            <span>تستمر العملية في الخلفية بأمان؛ يمكنك إغلاق النافذة أو تحديث الصفحة والعودة للمتابعة في أي وقت.</span>
          </div>

          <v-alert v-if="isCompleted" type="success" variant="tonal" density="compact" class="rounded-lg mt-2 text-caption">
            {{ job?.stage_label || 'تم اعتماد الاختبار وتسكين جميع الطلاب وتجميد مفاتيح الإجابة بنجاح.' }}
          </v-alert>

          <v-alert v-if="isFailed && job?.error_message" type="error" variant="tonal" density="compact" class="rounded-lg mt-2 text-caption">
            <strong>تفاصيل التعثّر:</strong> {{ job.error_message }}
          </v-alert>
        </div>

        <!-- BODY B: FORMAL PRE-START CONFIRMATION -->
        <div v-else class="px-5 py-4">
          <div class="text-caption font-weight-bold text-medium-emphasis mb-2">الإجراءات المترتبة على الاعتماد والتسكين</div>
          <ol class="clauses-list text-body-2 text-high-emphasis ps-5 mb-4">
            <li>حصر وترتيب الطلاب المؤهلين وفق الصف/المسار والنطاق الجغرافي (المحافظة ← المديرية ← المركز ← اللجنة ← رقم الجلوس).</li>
            <li>توزيع النماذج بالتناوب التسلسلي لمنع تكرار النموذج بين المقاعد المتجاورة وتوليد أرقام الجلوس والأرقام السرية.</li>
            <li>تجميد مفاتيح الإجابة بالبصمة الرقمية (<span class="font-mono">SHA-256</span>) وقفل النماذج والأسئلة ضد أي تعديل أو حذف.</li>
          </ol>

          <v-alert v-if="eligibleCount === 0 && !loadingStatus" type="warning" variant="tonal" density="compact" class="rounded-lg text-caption">
            لا يوجد طلاب نشطون مطابقون لهذا الاختبار حالياً؛ لا يمكن إتمام الاعتماد دون وجود طلاب للتسكين.
          </v-alert>
          <div v-else class="calm-note d-flex align-center gap-2 text-caption text-medium-emphasis pt-3 border-t">
            <v-icon size="16" color="primary">mdi-shield-check-outline</v-icon>
            <span>تُنفّذ العملية في الخلفية ببث عالي السرعة مع شريط تقدم حي دون تجميد المتصفح.</span>
          </div>
        </div>
      </div>
    </div>

    <template #actions>
      <div class="w-100 d-flex align-center justify-end gap-2 flex-wrap">
        <custom-btn v-if="isJobActive" type="show" label="إخفاء والمتابعة في الخلفية" icon="mdi-eye-off-outline" variant="outlined" color="secondary" :click="() => onDialogToggle(false)" />
        <custom-btn v-else-if="isCompleted" type="show" label="إغلاق" icon="mdi-check" color="primary" variant="flat" :click="() => onDialogToggle(false)" />
        <template v-else>
          <custom-btn type="cancel" label="إلغاء" variant="outlined" color="secondary" :click="() => onDialogToggle(false)" />
          <custom-btn type="add" :label="isFailed ? 'إعادة المحاولة الآن' : 'تأكيد الاعتماد وتسكين الطلاب'" icon="mdi-check-decagram" color="primary" :loading="starting" :disabled="loadingStatus || eligibleCount === 0 || modelsCount === 0" :click="startApprovalJob" />
        </template>
      </div>
    </template>
  </CustomDialog>
</template>

<script setup>
import { computed, getCurrentInstance, onBeforeUnmount, ref, watch } from 'vue'
import { examApprovalJobService } from '@/services/examApprovalJobService'
import {
  APPROVAL_STATUS_BADGES,
  buildApprovalPipelineSteps,
  formatApprovalDuration,
  formatCountInt,
} from '@/utils/examApprovalJobHelpers'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  exam: { type: Object, default: null },
})

const emit = defineEmits(['update:modelValue', 'approved', 'job-updated'])
const { proxy } = getCurrentInstance()

const loadingStatus = ref(false)
const starting = ref(false)
const statusPayload = ref(null)
const cachedEligibleCount = ref(null)
const job = ref(null)
const alreadyNotifiedJobId = ref(null)
let pollTimer = null
let pollInFlight = false

const examId = computed(() => props.exam?.id || null)
const modelsCount = computed(() => {
  if (statusPayload.value?.models_count != null) return Number(statusPayload.value.models_count)
  if (Array.isArray(props.exam?.versions)) return props.exam.versions.length
  if (Array.isArray(props.exam?.versionsList)) return props.exam.versionsList.length
  return Number(props.exam?.versionsCount || 0)
})
const eligibleCount = computed(() => {
  if (Number(job.value?.total_students || 0) > 0) return Number(job.value.total_students)
  if (statusPayload.value?.eligible_students_count != null) return Number(statusPayload.value.eligible_students_count)
  return cachedEligibleCount.value
})
const subjectLabel = computed(() => props.exam?.subject_name || props.exam?.subjectName || props.exam?.subject?.name_ar || '')
const trackLabel = computed(() => props.exam?.class_track_name || props.exam?.classTrackName || props.exam?.classTrack?.name || props.exam?.stageName || '')
const dialogSubtitle = computed(() => (
  props.exam?.uniqueCode
    ? `الرمز المرجعي للاختبار: ${props.exam.uniqueCode}`
    : 'توثيق النماذج وتسكين الطلاب بالتناوب'
))

const isJobActive = computed(() => Boolean(job.value?.is_active))
const isCompleted = computed(() => job.value?.status === 'completed')
const isFailed = computed(() => job.value?.status === 'failed')
const showMonitor = computed(() => isJobActive.value || isCompleted.value || isFailed.value)
const progressPct = computed(() => (isCompleted.value ? 100 : Math.max(0, Math.min(100, Number(job.value?.progress_percent || 0)))))
const statusColor = computed(() => (isCompleted.value ? 'success' : (isFailed.value ? 'error' : 'primary')))
const headerAccentColor = computed(() => statusColor.value)
const headerIcon = computed(() => (isCompleted.value ? 'mdi-check-decagram' : (isFailed.value ? 'mdi-alert-circle-outline' : 'mdi-shield-check-outline')))
const statusBadgeText = computed(() => APPROVAL_STATUS_BADGES[job.value?.status] || 'قيد المعالجة')
const pipelineSteps = computed(() => buildApprovalPipelineSteps(job.value))
const etaText = computed(() => formatApprovalDuration(job.value?.eta_seconds))

function stopPolling() {
  if (pollTimer) {
    clearInterval(pollTimer)
    pollTimer = null
  }
}

function startPolling() {
  stopPolling()
  pollTimer = setInterval(() => fetchStatus({ includeEligible: false, silent: true }), 1000)
}

function handleJobPayload(payload) {
  statusPayload.value = payload
  if (payload?.eligible_students_count != null) {
    cachedEligibleCount.value = Number(payload.eligible_students_count)
  }
  const nextJob = payload?.active_job || payload?.job || null
  job.value = (nextJob && nextJob.status === 'completed' && !payload?.is_approved) ? null : nextJob
  if (Number(job.value?.total_students || 0) > 0) {
    cachedEligibleCount.value = Number(job.value.total_students)
  }
  emit('job-updated', { examId: examId.value, job: job.value, payload })

  if (job.value?.is_active) {
    if (!pollTimer) startPolling()
    return
  }
  stopPolling()
  if (job.value?.status === 'completed' && payload?.is_approved && alreadyNotifiedJobId.value !== job.value.id) {
    alreadyNotifiedJobId.value = job.value.id
    if (proxy?.$alert) {
      proxy.$alert('successData', {
        title: 'تم اعتماد الاختبار وتسكين الطلاب',
        message: job.value.stage_label || `تم تسكين (${formatCountInt(job.value.processed_students)}) طالب وتجميد المفاتيح بنجاح.`,
      })
    }
    emit('approved', {
      examId: examId.value,
      studentsCount: job.value.processed_students,
      approved_at: payload.approved_at,
      approved_by_name: payload.approved_by_name,
      job: job.value,
    })
  }
}

async function fetchStatus({ includeEligible = true, silent = false } = {}) {
  if (!examId.value || (silent && pollInFlight)) return
  if (silent) pollInFlight = true
  else loadingStatus.value = true
  try {
    handleJobPayload(await examApprovalJobService.getStatus(examId.value, { includeEligible }))
  } catch (err) {
    if (!silent && proxy?.$alert) {
      proxy.$alert('errorData', { message: err?.response?.data?.message || 'تعذّر جلب حالة الاعتماد والتسكين.' })
    }
  } finally {
    if (silent) pollInFlight = false
    else loadingStatus.value = false
  }
}

async function startApprovalJob() {
  if (!examId.value || starting.value) return
  starting.value = true
  try {
    const res = await examApprovalJobService.startJob(examId.value)
    if (res?.already_approved) {
      if (proxy?.$alert) proxy.$alert('successData', { message: res.message })
      emit('approved', { examId: examId.value, studentsCount: res.studentsCount })
      onDialogToggle(false)
      return
    }
    if (res?.job) {
      job.value = res.job
      emit('job-updated', { examId: examId.value, job: res.job })
      if (res.job.is_active) startPolling()
    }
  } catch (err) {
    const data = err?.response?.data
    if (data?.job) job.value = data.job
    if (proxy?.$alert) {
      proxy.$alert('errorData', { message: data?.message || 'تعذّر بدء مهمة الاعتماد والتسكين في الخلفية.' })
    }
  } finally {
    starting.value = false
  }
}

function onDialogToggle(val) {
  if (!val) stopPolling()
  emit('update:modelValue', val)
}

watch(() => [props.modelValue, examId.value], ([open, id]) => {
  if (open && id) {
    alreadyNotifiedJobId.value = null
    cachedEligibleCount.value = null
    job.value = null
    statusPayload.value = null
    fetchStatus({ includeEligible: true, silent: false })
  } else {
    stopPolling()
  }
}, { immediate: true })

onBeforeUnmount(stopPolling)
</script>

<style scoped>
.border-subtle { border: 1px solid rgba(var(--v-border-color), 0.16); }
.spec-strip { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); background: rgba(var(--v-theme-on-surface), 0.02); }
.spec-cell { padding: 12px 16px; border-inline-end: 1px solid rgba(var(--v-border-color), 0.12); }
.spec-cell:last-child { border-inline-end: 0; }
.spec-label { font-size: 0.72rem; color: rgba(var(--v-theme-on-surface), 0.6); margin-bottom: 3px; }
.spec-val { font-size: 0.88rem; font-weight: 700; }
.telemetry-row { display: flex; align-items: center; flex-wrap: wrap; gap: 8px; }
.dot-sep { opacity: 0.4; }
.clauses-list li { margin-bottom: 8px; line-height: 1.7; }
.clauses-list li:last-child { margin-bottom: 0; }
.gap-2 { gap: 8px; }
.gap-3 { gap: 12px; }
.progress-pct-label { min-width: 46px; text-align: end; font-variant-numeric: tabular-nums; }
.stepper-track { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 8px; position: relative; }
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
@media (max-width: 599px) { .spec-strip { grid-template-columns: 1fr; } .spec-cell { border-inline-end: 0; border-bottom: 1px solid rgba(var(--v-border-color), 0.12); } .stepper-node::before { display: none; } }
@media (prefers-reduced-motion: reduce) { .job-progress-bar.is-active :deep(.v-progress-linear__determinate)::after { animation: none; } }
</style>
