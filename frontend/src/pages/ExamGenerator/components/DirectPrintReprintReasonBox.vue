<template>
  <filter-fields label="توثيق سبب إعادة الطباعة الأمني (إلزامي بعد تأكيد الطباعة)" class="pa-3 rounded-xl mb-3 reprint-audit-box">
    <div class="d-flex align-center gap-2 text-caption text-warning font-weight-medium mb-2 px-1">
      <v-icon size="16" color="warning">mdi-shield-alert-outline</v-icon>
      <span>
        {{ countLabel }} — يُسمح بإعادة الطباعة الكاملة للمركز/المظاريف فقط بعد كتابة سبب واضح يُسجَّل في سجل الرقابة الأمنية.
      </span>
    </div>
    <v-row dense class="align-start">
      <auto-list
        :model-value="reason"
        name="LocalTextOption"
        :objects="reasonOptions"
        cols="5"
        label="سبب إعادة الطباعة *"
        icon="clipboard-alert-outline"
        :add="false"
        :clearable="false"
        hide-details="auto"
        @update:model-value="(v) => $emit('update:reason', v)"
      />
      <custom-text-field
        :model-value="notes"
        cols="7"
        label="تفاصيل ومبرّر إعادة الطباعة *"
        placeholder="مثال: تلف أوراق المركز بسبب عطل الطابعة أو انحشار الورق..."
        icon="text-box-edit-outline"
        :maxLength="300"
        hideDetails="auto"
        :rules="[(v) => (String(v || '').trim().length >= 5) || 'يرجى كتابة سبب واضح (5 أحرف على الأقل)']"
        @update:model-value="(v) => $emit('update:notes', v)"
      />
    </v-row>
  </filter-fields>
</template>

<script setup>
import { computed } from 'vue'
import { REPRINT_REASON_OPTIONS as reasonOptions } from '@/utils/directPrintJobHelpers'

const props = defineProps({
  reason: { type: String, default: 'damaged' },
  notes: { type: String, default: '' },
  envelopesCount: { type: Number, default: 0 },
})
defineEmits(['update:reason', 'update:notes'])

const countLabel = computed(() =>
  props.envelopesCount > 0
    ? `توجد (${props.envelopesCount}) مظاريف سبق تأكيد طباعتها ضمن هذا النطاق`
    : 'هذا المركز/المظروف سبق تأكيد طباعته'
)
</script>

<style scoped>
.reprint-audit-box {
  border-color: rgba(var(--v-theme-warning), 0.45) !important;
  background: rgba(var(--v-theme-warning), 0.04);
}
.gap-2 { gap: 8px; }
</style>
