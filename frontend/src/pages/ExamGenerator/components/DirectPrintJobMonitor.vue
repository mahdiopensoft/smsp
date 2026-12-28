<template>
  <div class="border-subtle rounded-xl pa-4">
    <div class="d-flex align-center justify-space-between flex-wrap gap-2 mb-3">
      <div>
        <div class="d-flex align-center gap-2">
          <span class="font-weight-black text-subtitle-1 font-mono">{{ job.reference_code }}</span>
          <v-chip size="small" :color="jobStatusColor(job.status)" variant="tonal" class="font-weight-medium">
            {{ job.status_display }}
          </v-chip>
        </div>
        <div class="text-caption text-medium-emphasis mt-1">
          {{ job.document_track_display }} •
          {{ job.completed_envelopes }} / {{ job.total_envelopes }} مظروف •
          {{ job.processed_sheets }} / {{ job.total_sheets }} ورقة
          <span v-if="job.printer_name"> • الطابعة: {{ job.printer_name }}</span>
        </div>
      </div>

      <div class="d-flex align-center gap-2 flex-wrap">
        <custom-btn
          v-if="job.has_download_pdf"
          type="show"
          label="تنزيل ملف PDF الموحّد"
          icon="mdi-file-pdf-box"
          :loading="downloadingPdf"
          :click="() => $emit('download-pdf')"
        />
        <custom-btn
          v-if="['paused_checkpoint', 'partially_failed', 'failed'].includes(job.status)"
          type="add"
          label="استئناف المظاريف المتبقية"
          icon="mdi-play"
          :loading="actionBusy"
          :click="() => $emit('resume')"
        />
        <custom-btn
          v-if="['queued', 'rendering', 'spooling', 'paused_checkpoint'].includes(job.status)"
          type="del"
          label="إيقاف المهمة"
          icon="mdi-stop-circle-outline"
          :loading="actionBusy"
          :click="() => $emit('cancel')"
        />
      </div>
    </div>

    <v-progress-linear
      :model-value="job.progress_pct || 0"
      :color="jobStatusColor(job.status)"
      height="10"
      rounded
      class="mb-3"
    />

    <!-- Explicit Operator Confirmation Banner (Keeps envelopes in PRINTING until clicked) -->
    <v-alert v-if="job.status === 'awaiting_confirmation'" type="warning" variant="tonal" class="rounded-xl mb-3">
      <div class="d-flex align-center justify-space-between flex-wrap gap-2">
        <div class="text-body-2 font-weight-bold">
          اكتمل تجهيز/إرسال ({{ job.completed_envelopes }}) مظروف ({{ job.processed_sheets }} ورقة).
          المظاريف حالياً بحالة <strong>«قيد الطباعة»</strong> — بعد التحقق من خروج الأوراق سليمة اضغط التأكيد.
        </div>
        <custom-btn type="save" label="تأكيد خروج الأوراق سليمة" :loading="confirming" :click="() => $emit('confirm')" />
      </div>
    </v-alert>

    <v-alert v-if="job.error_message" type="error" variant="tonal" density="compact" class="rounded-xl mb-3 text-caption">
      <strong>سبب التعثّر:</strong> {{ job.error_message }}
    </v-alert>

    <div class="envelopes-progress-list rounded-xl border-subtle overflow-hidden">
      <div
        v-for="it in (job.items_progress || [])"
        :key="it.envelope_id"
        class="env-prog-row d-flex align-center justify-space-between px-3 py-2 flex-wrap gap-2"
      >
        <div>
          <span class="font-mono font-weight-bold text-body-2 me-2">{{ it.envelope_code }}</span>
          <span class="text-caption text-medium-emphasis">
            {{ it.center_name }} • جلوس {{ it.seat_from }} ← {{ it.seat_to }} ({{ it.sheets }} ورقة)
          </span>
          <div v-if="it.error" class="text-caption text-error mt-0.5">{{ it.error }}</div>
        </div>

        <div class="d-flex align-center gap-2">
          <span v-if="it.elapsed_ms" class="text-caption font-mono text-medium-emphasis">
            {{ (it.elapsed_ms / 1000).toFixed(1) }}s
          </span>
          <v-chip size="x-small" :color="itemStatusColor(it.status)" variant="tonal" class="font-weight-medium">
            {{ itemStatusLabel(it.status) }}
          </v-chip>
          <custom-btn
            v-if="it.status === 'failed'"
            type="refresh"
            is-icon
            label="إعادة محاولة هذا المظروف"
            :click="() => $emit('retry-envelope', it.envelope_id)"
          />
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
defineProps({
  job: { type: Object, required: true },
  actionBusy: { type: Boolean, default: false },
  confirming: { type: Boolean, default: false },
  downloadingPdf: { type: Boolean, default: false },
})

defineEmits(['download-pdf', 'resume', 'cancel', 'confirm', 'retry-envelope'])

function jobStatusColor(st) {
  return {
    queued: 'info', rendering: 'primary', spooling: 'primary',
    paused_checkpoint: 'warning', awaiting_confirmation: 'warning',
    completed: 'success', partially_failed: 'error', failed: 'error', cancelled: 'secondary',
  }[st] || 'secondary'
}

function itemStatusColor(st) {
  return {
    pending: 'secondary', processing: 'primary', sent_to_printer: 'info',
    pdf_ready: 'info', confirmed: 'success', failed: 'error',
  }[st] || 'secondary'
}

function itemStatusLabel(st) {
  return {
    pending: 'بالانتظار', processing: 'جاري التجهيز...', sent_to_printer: 'أُرسل للطابعة (قيد الطباعة)',
    pdf_ready: 'جاهز في PDF', confirmed: 'تم التأكيد ✓', failed: 'تعثّر',
  }[st] || st
}
</script>

<style scoped>
.border-subtle { border: 1px solid rgba(var(--v-border-color), 0.16); }
.envelopes-progress-list { max-height: 270px; overflow-y: auto; }
.env-prog-row + .env-prog-row { border-top: 1px solid rgba(var(--v-border-color), 0.12); }
.gap-2 { gap: 8px; }
</style>
