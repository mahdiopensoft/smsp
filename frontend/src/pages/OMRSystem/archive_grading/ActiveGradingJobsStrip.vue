<template>
  <custom-btn
    v-if="latestJob"
    type="show"
    :label="buttonLabel"
    :icon="isActive(latestJob) ? 'mdi-progress-clock' : 'mdi-eye-outline'"
    :variant="isActive(latestJob) ? 'tonal' : 'outlined'"
    :color="isActive(latestJob) ? 'primary' : 'secondary'"
    :click="() => $emit('open-job', latestJob.id)"
  />
</template>

<script setup>
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import api from '@/services/omr/client.js'

const props = defineProps({ examId: { type: [Number, String], default: null } })
defineEmits(['open-job'])

const jobs = ref([])
let pollTimer = null
const isActive = (j) => ['queued', 'running'].includes(j?.status)
const latestJob = computed(() => jobs.value.find((j) => isActive(j) || j.status === 'paused') || jobs.value[0] || null)
const buttonLabel = computed(() => {
  const j = latestJob.value
  if (!j) return 'متابعة المراكز والتقدم'
  return isActive(j) ? `متابعة المراكز والتقدم (${Math.round(j.progress_pct || 0)}%)` : 'متابعة المراكز والتقدم'
})

function stopPoll() {
  if (pollTimer) { clearTimeout(pollTimer); pollTimer = null }
}

async function loadJobs() {
  stopPoll()
  if (!props.examId) { jobs.value = []; return }
  try {
    const resp = await api.get('/api/omr/grading-jobs/', { params: { exam_id: props.examId, limit: 6 } })
    jobs.value = resp.data?.results || []
    if (jobs.value.some(isActive)) pollTimer = setTimeout(loadJobs, 4000)
  } catch (err) {
    console.warn('Failed loading grading jobs status:', err)
  }
}

watch(() => props.examId, () => loadJobs(), { immediate: true })
defineExpose({ reload: loadJobs })
onBeforeUnmount(stopPoll)
</script>
