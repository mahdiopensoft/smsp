<template>
  <custom-btn
    v-if="latestJob"
    type="show"
    :label="buttonLabel"
    :icon="isRunning(latestJob) ? 'mdi-progress-clock' : 'mdi-eye-outline'"
    :variant="isRunning(latestJob) ? 'tonal' : 'outlined'"
    :color="isRunning(latestJob) ? 'primary' : 'secondary'"
    :click="() => $emit('open-job', latestJob.id)"
  />
</template>

<script setup>
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { directPrintService } from '@/services/directPrintService'

const props = defineProps({
  examId: { type: [Number, String], default: null },
})

defineEmits(['open-job'])

const jobs = ref([])
let pollTimer = null

const latestJob = computed(() => {
  const active = jobs.value.find((j) =>
    isRunning(j) || j.status === 'awaiting_confirmation' || j.status === 'paused_checkpoint'
  )
  return active || jobs.value[0] || null
})

const buttonLabel = computed(() => {
  const j = latestJob.value
  if (!j) return 'متابعة المراكز والتقدم'
  return isRunning(j) ? `متابعة المراكز والتقدم (${j.progress_pct || 0}%)` : 'متابعة المراكز والتقدم'
})

function isRunning(j) {
  return ['queued', 'rendering', 'spooling'].includes(j?.status)
}

function stopPoll() {
  if (pollTimer) { clearTimeout(pollTimer); pollTimer = null }
}

async function loadJobs() {
  stopPoll()
  if (!props.examId) { jobs.value = []; return }
  try {
    const res = await directPrintService.getPrintJobs({ exam_id: props.examId, limit: 6 })
    jobs.value = res?.results || []
    if (jobs.value.some(isRunning)) pollTimer = setTimeout(loadJobs, 2500)
  } catch (err) {
    console.warn('Failed loading print jobs status:', err)
  }
}

watch(() => props.examId, () => loadJobs(), { immediate: true })
defineExpose({ reload: loadJobs })
onBeforeUnmount(stopPoll)
</script>
