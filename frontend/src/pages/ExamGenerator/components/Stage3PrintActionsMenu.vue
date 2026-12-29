<template>
  <v-menu
    transition="slide-y-transition"
    location="bottom end"
    offset="6"
    :close-on-content-click="true"
  >
    <template #activator="{ props: menuProps }">
      <div v-bind="disabled ? {} : menuProps" class="d-inline-block">
        <custom-btn
          type="add"
          :label="`إجراءات الطباعة ${scopeLabel}`"
          icon="mdi-chevron-down"
          :disabled="disabled"
        />
      </div>
    </template>

    <v-card elevation="8" rounded="lg" class="border-subtle overflow-hidden" min-width="290">
      <div class="pa-3 border-b d-flex align-center gap-2 menu-header-bg">
        <v-icon color="primary" size="18">mdi-printer-outline</v-icon>
        <span class="text-caption font-weight-bold">إجراءات الطباعة والتغليف {{ scopeLabel }}</span>
      </div>

      <v-list density="compact" class="pa-1 bg-surface">
        <v-list-item rounded="md" @click="$emit('direct-print')">
          <template #prepend>
            <v-icon color="primary" size="18" class="me-2">mdi-printer-wireless</v-icon>
          </template>
          <v-list-item-title class="text-body-2 font-weight-medium">
            طباعة مباشرة / تغليف ZIP سريع
          </v-list-item-title>
          <v-list-item-subtitle class="text-caption">
            مجلدات ZIP عبر Celery أو إرسال مباشر للطابعة
          </v-list-item-subtitle>
        </v-list-item>

        <v-list-item rounded="md" @click="$emit('guided-print')">
          <template #prepend>
            <v-icon color="secondary" size="18" class="me-2">mdi-play-circle-outline</v-icon>
          </template>
          <v-list-item-title class="text-body-2 font-weight-medium">
            الطباعة المتتابعة للمظاريف
          </v-list-item-title>
          <v-list-item-subtitle class="text-caption">
            مظروفاً بمظروف مع نقاط التوقف والاعتماد
          </v-list-item-subtitle>
        </v-list-item>

        <v-divider class="my-1" />

        <v-list-item rounded="md" @click="$emit('print-covers')">
          <template #prepend>
            <v-icon color="secondary" size="18" class="me-2">mdi-file-document-multiple-outline</v-icon>
          </template>
          <v-list-item-title class="text-body-2 font-weight-medium">
            أغلفة الأسئلة الرسمية (A3)
          </v-list-item-title>
        </v-list-item>

        <v-list-item rounded="md" @click="$emit('print-answer-envelopes')">
          <template #prepend>
            <v-icon color="secondary" size="18" class="me-2">mdi-email-outline</v-icon>
          </template>
          <v-list-item-title class="text-body-2 font-weight-medium">
            مظاريف الإجابة (OMR)
          </v-list-item-title>
        </v-list-item>

        <v-list-item v-if="showCenterManifest" rounded="md" @click="$emit('print-center-manifest')">
          <template #prepend>
            <v-icon color="secondary" size="18" class="me-2">mdi-clipboard-list-outline</v-icon>
          </template>
          <v-list-item-title class="text-body-2 font-weight-medium">
            كشف تسليم المركز
          </v-list-item-title>
        </v-list-item>
      </v-list>
    </v-card>
  </v-menu>
</template>

<script setup>
defineProps({
  scopeLabel: { type: String, default: '(الكل)' },
  disabled: { type: Boolean, default: false },
  showCenterManifest: { type: Boolean, default: false },
})

defineEmits([
  'direct-print',
  'guided-print',
  'print-covers',
  'print-answer-envelopes',
  'print-center-manifest',
])
</script>

<style scoped>
.border-subtle { border: 1px solid rgba(var(--v-border-color), 0.16); }
.menu-header-bg { background-color: rgba(var(--v-theme-primary), 0.06); }
.gap-2 { gap: 8px; }
</style>
