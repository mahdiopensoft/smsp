<template>
  <custom-dialog
    :model-value="modelValue"
    title="تقدّم التصحيح الآلي من الأرشيف"
    width="620"
    :persistent="running"
    @update:model-value="(val) => !running && $emit('update:modelValue', val)"
  >
    <div class="pa-2">
      <!-- أثناء التنفيذ: تقدم حي حقيقي من السيرفر -->
      <div v-if="running" class="py-2">
        <!-- بطاقة المسح الحية (تعكس المرحلة الفعلية والورقة الحالية) -->
        <div class="scan-stage-card rounded-lg border pa-3 mb-3">
          <div class="scan-beam" />
          <div class="d-flex align-center justify-space-between flex-wrap gap-2 mb-2">
            <div class="d-flex align-center gap-2">
              <v-icon size="18" color="primary">mdi-line-scan</v-icon>
              <span class="text-body-2 font-weight-bold">
                {{ progress?.stage_label || 'جاري تصحيح الأوراق مباشرةً من الأرشيف...' }}
              </span>
            </div>
            <v-chip size="x-small" color="primary" variant="tonal" label class="font-mono font-weight-medium">
              {{ pct }}%
            </v-chip>
          </div>
          <div class="text-caption text-medium-emphasis d-flex flex-wrap gap-3">
            <span v-if="progress?.current_envelope_code">
              المظروف: <strong class="font-mono text-primary">{{ progress.current_envelope_code }}</strong>
              <span v-if="progress.total_envelopes > 1" class="font-mono"> ({{ progress.current_envelope_index }}/{{ progress.total_envelopes }})</span>
            </span>
            <span v-if="progress?.current_seat">جلوس: <strong class="font-mono">{{ progress.current_seat }}</strong></span>
            <span v-if="progress?.current_filename" class="font-mono text-truncate" style="max-width: 240px;">{{ progress.current_filename }}</span>
          </div>
        </div>

        <v-progress-linear :model-value="pct" color="primary" height="10" rounded striped />
        <div class="text-caption text-medium-emphasis mt-2 d-flex justify-space-between flex-wrap gap-2">
          <span>المعالَج فعلياً: <strong class="font-mono">{{ doneCount }} / {{ totalCount }}</strong></span>
          <span>
            <strong class="text-success font-mono">{{ progress?.completed || 0 }}</strong> مكتمل •
            <strong class="text-warning font-mono">{{ progress?.needs_review || 0 }}</strong> مراجعة •
            <strong class="text-error font-mono">{{ progress?.failed || 0 }}</strong> فشل
          </span>
          <span v-if="speedLabel" class="font-mono">{{ speedLabel }}</span>
        </div>

        <!-- تتبع كل مظروف على حدة (عند تصحيح مركز كامل أو عدة مظاريف) -->
        <div v-if="envelopesList.length" class="mt-3 d-flex flex-column gap-2" style="max-height: 200px; overflow-y: auto;">
          <div
            v-for="env in envelopesList"
            :key="env.envelope_id"
            class="rounded border px-3 py-2 d-flex align-center gap-3"
            :class="env.status === 'running' ? 'border-primary bg-blue-lighten-5' : ''"
          >
            <v-icon size="16" :color="env.status === 'done' ? 'success' : (env.status === 'running' ? 'primary' : 'grey')">
              {{ env.status === 'done' ? 'mdi-check-circle' : (env.status === 'running' ? 'mdi-progress-clock' : 'mdi-email-outline') }}
            </v-icon>
            <span class="font-mono text-caption font-weight-bold" style="min-width: 120px;">{{ env.envelope_code }}</span>
            <v-progress-linear
              :model-value="env.total ? Math.round((env.done / env.total) * 100) : 0"
              :color="env.status === 'done' ? 'success' : 'primary'"
              height="6"
              rounded
              class="flex-grow-1"
            />
            <span class="font-mono text-caption" style="min-width: 60px; text-align: end;">{{ env.done }}/{{ env.total }}</span>
          </div>
        </div>
      </div>

      <!-- النتيجة الفعلية النهائية -->
      <div v-else-if="result">
        <v-alert
          :type="result.success ? 'success' : (result.batch_status === 'partially_completed' ? 'warning' : 'error')"
          variant="tonal"
          density="compact"
          class="mb-3"
        >
          {{ result.message }}
        </v-alert>

        <div v-if="result.summary" class="summary-grid mb-3">
          <div class="sum-box rounded-lg border pa-3 text-center">
            <div class="text-caption text-medium-emphasis">الإجمالي</div>
            <div class="text-h6 font-weight-bold font-mono text-primary">{{ result.summary.total }}</div>
          </div>
          <div class="sum-box rounded-lg border pa-3 text-center">
            <div class="text-caption text-medium-emphasis">مكتمل</div>
            <div class="text-h6 font-weight-bold font-mono text-success">{{ result.summary.completed }}</div>
          </div>
          <div class="sum-box rounded-lg border pa-3 text-center">
            <div class="text-caption text-medium-emphasis">يحتاج مراجعة</div>
            <div class="text-h6 font-weight-bold font-mono text-warning">{{ result.summary.needs_review }}</div>
          </div>
          <div class="sum-box rounded-lg border pa-3 text-center">
            <div class="text-caption text-medium-emphasis">فشل</div>
            <div class="text-h6 font-weight-bold font-mono text-error">{{ result.summary.failed }}</div>
          </div>
        </div>

        <v-alert v-if="result.errors?.length" type="error" variant="outlined" density="compact" class="mb-3">
          <div class="text-caption font-weight-bold mb-1">تفاصيل الأوراق التي فشلت:</div>
          <ul class="ps-4 text-caption">
            <li v-for="(err, idx) in result.errors.slice(0, 5)" :key="idx">{{ err.message }}</li>
          </ul>
        </v-alert>
      </div>
    </div>

    <template #actions>
      <div class="d-flex justify-space-between align-center flex-wrap gap-2 w-100">
        <custom-btn
          type="cancel"
          variant="outlined"
          label="إغلاق"
          :disabled="running"
          :click="() => $emit('update:modelValue', false)"
        />
        <div v-if="!running && result?.summary" class="d-flex gap-2">
          <v-btn
            v-if="result.summary.needs_review > 0"
            prepend-icon="mdi-account-search-outline"
            color="warning"
            variant="tonal"
            density="comfortable"
            @click="$router.push(`/omr-archive-review?exam=${examId}`)"
          >
            المراجعة والتدقيق
          </v-btn>
          <v-btn
            prepend-icon="mdi-book-education-outline"
            color="success"
            variant="flat"
            density="comfortable"
            @click="$router.push(`/omr-gradebook?exam=${examId}`)"
          >
            كشف الدرجات
          </v-btn>
        </div>
      </div>
    </template>
  </custom-dialog>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  examId: { type: [Number, String], default: null },
  running: { type: Boolean, default: false },
  progress: { type: Object, default: null },
  result: { type: Object, default: null },
})

defineEmits(['update:modelValue'])

const totalCount = computed(() => Number(props.progress?.total_sheets || props.progress?.total_pages || props.progress?.source_total_pages || 0))
const doneCount = computed(() => Number(props.progress?.done_sheets ?? props.progress?.processed_pages ?? props.progress?.completed ?? 0))
const pct = computed(() => {
  if (props.progress?.percent !== undefined && props.progress?.percent !== null) return Math.round(Number(props.progress.percent))
  if (totalCount.value > 0) return Math.min(100, Math.round((doneCount.value / totalCount.value) * 100))
  return 0
})
const envelopesList = computed(() => Array.isArray(props.progress?.envelopes_progress) ? props.progress.envelopes_progress : [])
const speedLabel = computed(() => {
  const s = Number(props.progress?.sheets_per_sec || 0)
  return s > 0 ? `${s.toFixed(1)} ورقة/ث` : ''
})
</script>

<style scoped>
.scan-stage-card {
  position: relative;
  overflow: hidden;
  background: rgb(var(--v-theme-surface));
}
.scan-beam {
  position: absolute;
  top: 0;
  bottom: 0;
  width: 60px;
  background: linear-gradient(90deg, transparent, rgba(var(--v-theme-primary), 0.14), transparent);
  animation: omr-scan-sweep 1.8s ease-in-out infinite;
  pointer-events: none;
}
@keyframes omr-scan-sweep {
  0% { right: -60px; }
  100% { right: calc(100% + 60px); }
}
.summary-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 8px;
}
.sum-box { background: rgb(var(--v-theme-surface)); }
@media (max-width: 600px) {
  .summary-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
</style>
