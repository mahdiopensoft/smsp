<template>
  <div class="canvas-toolbar pa-3 px-4 rounded-xl border bg-surface mb-3 d-flex justify-space-between align-center flex-wrap gap-2 elevation-1">
    <div class="d-flex align-center gap-2 flex-wrap">
      <!-- View Mode -->
      <v-btn-toggle
        :model-value="zoomMode"
        mandatory
        density="compact"
        color="primary"
        variant="outlined"
        rounded="lg"
        class="me-1"
        @update:model-value="$emit('update:zoomMode', $event)"
      >
        <v-btn value="fit" size="small" class="font-weight-bold" prepend-icon="mdi-fit-to-screen-outline">
          ملاءمة الصفحة
        </v-btn>
        <v-btn value="actual" size="small" class="font-weight-bold" prepend-icon="mdi-image-size-select-actual">
          الحجم الفعلي 100%
        </v-btn>
      </v-btn-toggle>

      <!-- Proportional Zoom -->
      <div class="d-flex align-center rounded-lg px-1 border" style="background: rgba(var(--v-theme-surface-variant), 0.3);">
        <custom-btn
          type="show"
          :isIcon="true"
          icon="mdi-magnify-minus-outline"
          variant="text"
          :disabled="zoomLevel <= 0.4"
          :click="() => { $emit('zoom-out') }"
        />
        <span class="text-caption font-weight-bold px-2 font-mono" style="min-width: 44px; text-align: center;">
          {{ Math.round(currentZoomDisplay * 100) }}%
        </span>
        <custom-btn
          type="show"
          :isIcon="true"
          icon="mdi-magnify-plus-outline"
          variant="text"
          :disabled="zoomLevel >= 3.0"
          :click="() => { $emit('zoom-in') }"
        />
        <custom-btn
          type="show"
          :isIcon="true"
          label="إعادة ضبط"
          icon="mdi-refresh"
          variant="text"
          title="إعادة ضبط"
          :click="() => { $emit('reset-zoom') }"
        />
      </div>

      <!-- Shading Simulator Buttons -->
      <custom-btn
        type="show"
        label="تظليل تجريبي"
        icon="mdi-dice-5-outline"
        color="info"
        variant="tonal"
        class="font-weight-bold"
        :click="() => { $emit('random-shade') }"
      />
      <custom-btn
        type="show"
        label="مسح"
        icon="mdi-delete-sweep-outline"
        color="error"
        variant="text"
        v-if="hasSimulatedAnswers"
        class="font-weight-bold"
        :click="() => { $emit('clear-shade') }"
      />

      <!-- Presentation / Layout Mode Switcher -->
      <v-btn-toggle
        :model-value="presentationMode"
        mandatory
        density="compact"
        color="primary"
        variant="flat"
        rounded="lg"
        class="ms-2"
        @update:model-value="$emit('update:presentationMode', $event)"
      >
        <v-btn value="audit_a4" size="small" class="font-weight-bold" prepend-icon="mdi-file-document-check-outline">
          النموذج الرسمي الشامل (A4 المعتمد)
        </v-btn>
        <v-btn value="compact_a5" size="small" class="font-weight-bold" prepend-icon="mdi-file-outline">
          ورقة إجابة الطالب (A5 للاختبار)
        </v-btn>
        <v-btn value="university_180" size="small" class="font-weight-bold" prepend-icon="mdi-school-outline">
          نموذج الجامعات (180 سؤال)
        </v-btn>
      </v-btn-toggle>
    </div>

    <div class="d-flex align-center gap-2">
      <custom-btn
        type="show"
        label="تصدير JSON"
        icon="mdi-code-json"
        color="indigo"
        variant="tonal"
        class="font-weight-bold"
        :click="() => { $emit('export-json') }"
      />
      <custom-btn
        type="show"
        label="طباعة"
        icon="mdi-printer"
        color="secondary"
        variant="tonal"
        class="font-weight-bold"
        :click="() => { $emit('print') }"
      />
      <custom-btn
        type="show"
        label="تنزيل صورة (600 DPI)"
        icon="mdi-file-image-outline"
        color="teal-darken-1"
        variant="tonal"
        class="font-weight-bold"
        :click="() => { $emit('export-png') }"
      />
      <custom-btn
        type="show"
        label="تنزيل PDF"
        icon="mdi-file-pdf-box"
        color="deep-orange-darken-1"
        variant="tonal"
        class="font-weight-bold"
        :click="() => { $emit('export-pdf') }"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
defineProps<{
  zoomMode: 'fit' | 'actual' | 'custom'
  zoomLevel: number
  currentZoomDisplay: number
  presentationMode: 'audit_a4' | 'compact_a5' | 'university_180'
  hasSimulatedAnswers: boolean
}>()

defineEmits<{
  (e: 'update:zoomMode', val: 'fit' | 'actual' | 'custom'): void
  (e: 'update:presentationMode', val: 'audit_a4' | 'compact_a5' | 'university_180'): void
  (e: 'zoom-in'): void
  (e: 'zoom-out'): void
  (e: 'reset-zoom'): void
  (e: 'random-shade'): void
  (e: 'clear-shade'): void
  (e: 'save'): void
  (e: 'export-json'): void
  (e: 'print'): void
  (e: 'export-png'): void
  (e: 'export-pdf'): void
}>()
</script>
