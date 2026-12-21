<template>
  <v-col :cols="12" :lg="cols" :md="cols" class="py-2">
    <div dir="rtl" class="time-picker-wrapper">
      <v-text-field
        ref="activatorRef"
        :model-value="displayValue"
        :label="label + (isRequired ? '   *' : '')"
        :placeholder="placeholder"
        readonly
        clearable
        variant="outlined"
        density="compact"
        :rules="rules"
        :hide-details="hideDetails"
        class="custom-timepicker-input no-autofill-bg"
        color="primary"
        :disabled="disabled"
        @click:clear.stop="clearTime"
      >
        <template #prepend-inner>
          <v-icon class="timepicker-icon">{{ icon }}</v-icon>
        </template>
        <template #clear="{ props }">
          <v-icon v-bind="props" icon="mdi-close-circle" class="clear-icon" tabindex="-1" />
        </template>
      </v-text-field>

      <v-menu
        v-model="showPicker"
        :activator="activatorRef"
        :close-on-content-click="false"
        location="bottom center"
        offset="8"
        transition="slide-y-transition"
        min-width="300"
        max-width="340"
        :z-index="9999"
      >
        <v-card class="v-time-picker-card" border="0">
          <div class="v-time-picker-header">
            <div class="d-flex align-center justify-space-between w-100 flex-row-reverse">
              <div class="header-sub-text">{{ periodLabel }}</div>
              <div class="header-time-text header-text-active" dir="ltr">
                {{ draftFormatted }}
              </div>
            </div>
          </div>

          <div class="timepicker-container">
            <div class="time-view">
              <div class="time-scroller-container" dir="ltr">
                <div class="time-column">
                  <div class="time-column-label">ساعة</div>
                  <div ref="hourScroller" class="modern-time-scroller" @scroll.passive="handleScroll($event, 'hour')">
                    <div
                      v-for="h in 24"
                      :key="h"
                      class="time-item"
                      :class="{ active: draftHour === h - 1 }"
                      @click="selectTimeItem('hour', h - 1)"
                    >
                      {{ pad(h - 1) }}
                    </div>
                  </div>
                </div>

                <div class="time-separator">:</div>

                <div class="time-column">
                  <div class="time-column-label">دقيقة</div>
                  <div ref="minuteScroller" class="modern-time-scroller" @scroll.passive="handleScroll($event, 'minute')">
                    <div
                      v-for="m in 60"
                      :key="m"
                      class="time-item"
                      :class="{ active: draftMinute === m - 1 }"
                      @click="selectTimeItem('minute', m - 1)"
                    >
                      {{ pad(m - 1) }}
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>

          <div class="actions-bar d-flex align-center justify-space-between gap-2">
            <v-btn variant="text" color="primary" @click="selectNowAndConfirm">الآن</v-btn>
            <div class="d-flex align-center gap-2">
              <v-btn variant="text" color="grey-darken-1" @click="showPicker = false">إلغاء</v-btn>
              <v-btn variant="elevated" color="primary" size="small" class="px-4" @click="confirmSelection">
                موافق
              </v-btn>
            </div>
          </div>
        </v-card>
      </v-menu>
    </div>
  </v-col>
</template>

<script setup>
import { ref, computed, watch, nextTick } from "vue";

const props = defineProps({
  modelValue: { type: String, default: null },
  label: { type: String, default: "" },
  placeholder: { type: String, default: "اختر الوقت" },
  cols: { type: [Number, String], default: 12 },
  rules: { type: Array, default: () => [] },
  hideDetails: { type: [String, Boolean], default: false },
  isRequired: { type: Boolean, default: false },
  icon: { type: String, default: "mdi-clock-outline" },
  disabled: { type: Boolean, default: false },
});

const emit = defineEmits(["update:modelValue"]);

const activatorRef = ref(null);
const showPicker = ref(false);
const hourScroller = ref(null);
const minuteScroller = ref(null);
const draftHour = ref(8);
const draftMinute = ref(0);
let scrollTimer = null;

const pad = (n) => String(n).padStart(2, "0");

function parseTime(val) {
  if (!val || typeof val !== "string") return null;
  const match = val.trim().match(/^(\d{1,2}):(\d{2})/);
  if (!match) return null;
  const h = Math.min(23, Math.max(0, Number(match[1])));
  const m = Math.min(59, Math.max(0, Number(match[2])));
  return { h, m };
}

function formatArabicTime(h, m) {
  const suffix = h < 12 ? "ص" : "م";
  const h12 = h % 12 === 0 ? 12 : h % 12;
  return `${pad(h12)}:${pad(m)} ${suffix}`;
}

const displayValue = computed(() => {
  const parsed = parseTime(props.modelValue);
  return parsed ? formatArabicTime(parsed.h, parsed.m) : "";
});

const draftFormatted = computed(() => `${pad(draftHour.value)}:${pad(draftMinute.value)}`);
const periodLabel = computed(() => (draftHour.value < 12 ? "صباحاً" : "مساءً"));

function scrollToSelected() {
  const itemHeight = 48;
  nextTick(() => {
    setTimeout(() => {
      if (hourScroller.value) hourScroller.value.scrollTop = draftHour.value * itemHeight;
      if (minuteScroller.value) minuteScroller.value.scrollTop = draftMinute.value * itemHeight;
    }, 40);
  });
}

function selectTimeItem(kind, val) {
  if (kind === "hour") draftHour.value = val;
  else draftMinute.value = val;
  scrollToSelected();
}

function handleScroll(event, kind) {
  const el = event.target;
  clearTimeout(scrollTimer);
  scrollTimer = setTimeout(() => {
    const idx = Math.round(el.scrollTop / 48);
    if (kind === "hour") draftHour.value = Math.min(23, Math.max(0, idx));
    else draftMinute.value = Math.min(59, Math.max(0, idx));
  }, 60);
}

function confirmSelection() {
  emit("update:modelValue", `${pad(draftHour.value)}:${pad(draftMinute.value)}:00`);
  showPicker.value = false;
}

function selectNowAndConfirm() {
  const now = new Date();
  draftHour.value = now.getHours();
  draftMinute.value = now.getMinutes();
  confirmSelection();
}

function clearTime() {
  emit("update:modelValue", null);
}

watch(showPicker, (open) => {
  if (!open) return;
  const parsed = parseTime(props.modelValue);
  if (parsed) {
    draftHour.value = parsed.h;
    draftMinute.value = parsed.m;
  } else {
    draftHour.value = 8;
    draftMinute.value = 0;
  }
  scrollToSelected();
});
</script>

<style scoped>
.time-picker-wrapper { position: relative; z-index: 10; width: 100%; }
.timepicker-icon { opacity: 0.5; font-size: 1.2rem; transition: opacity 0.2s ease, color 0.2s ease; }
.no-autofill-bg :deep(.v-field--focused .timepicker-icon) { opacity: 1; color: rgb(var(--v-theme-primary)); }
.no-autofill-bg :deep(.v-label) { font-size: 0.875rem; font-weight: 500; letter-spacing: 0.1px; }
.no-autofill-bg :deep(.v-field__input) { font-size: 0.9rem; line-height: 1.5; }
.clear-icon { opacity: 0.4; transition: opacity 0.2s ease, color 0.2s ease; }
.clear-icon:hover { opacity: 1; color: rgb(var(--v-theme-error)); }
.v-time-picker-card { border-radius: var(--radius-lg, 16px) !important; overflow: hidden; box-shadow: var(--shadow-lg, 0 20px 40px -12px rgba(0, 0, 0, 0.2)) !important; border: none !important; }
.v-time-picker-header { position: relative; padding: 18px 22px; color: #fff; background: linear-gradient(135deg, rgb(var(--v-theme-primary)) 0%, var(--color-primary-darken, rgb(var(--v-theme-primary))) 100%) !important; }
.v-time-picker-header::after { content: ""; position: absolute; inset: 0; background: radial-gradient(circle at top right, rgba(255, 255, 255, 0.15) 0%, transparent 70%); pointer-events: none; }
.header-sub-text { font-size: 0.85rem; font-weight: 700; opacity: 0.85; }
.header-time-text { font-size: 1.75rem; font-weight: 700; opacity: 1; letter-spacing: 1px; }
.timepicker-container { padding: 16px; }
.time-view { height: 240px; display: flex; align-items: center; justify-content: center; background: var(--color-surface, rgb(var(--v-theme-surface))); overflow: hidden; }
.time-scroller-container { display: flex; align-items: flex-end; gap: 28px; position: relative; z-index: 1; padding: 0 18px; }
.time-scroller-container::before { content: ""; position: absolute; bottom: 76px; left: 0; right: 0; height: 48px; background: rgba(var(--v-theme-primary), 0.05); border-top: 1px solid rgba(var(--v-theme-primary), 0.12); border-bottom: 1px solid rgba(var(--v-theme-primary), 0.12); border-radius: var(--radius-md, 10px); pointer-events: none; z-index: -1; }
.time-column { display: flex; flex-direction: column; align-items: center; width: 64px; }
.time-column-label { font-size: 0.7rem; font-weight: 700; color: rgb(var(--v-theme-primary)); margin-bottom: 8px; opacity: 0.7; }
.modern-time-scroller { height: 200px; width: 100%; overflow-y: auto; scrollbar-width: none; -ms-overflow-style: none; padding: 76px 0; scroll-snap-type: y mandatory; scroll-behavior: smooth; mask-image: linear-gradient(to bottom, transparent 0%, black 25%, black 75%, transparent 100%); -webkit-mask-image: linear-gradient(to bottom, transparent 0%, black 25%, black 75%, transparent 100%); }
.modern-time-scroller::-webkit-scrollbar { display: none; }
.time-item { height: 48px; display: flex; align-items: center; justify-content: center; font-size: 1.2rem; color: rgba(var(--v-theme-on-surface), 0.45); cursor: pointer; font-weight: 500; border-radius: var(--radius-sm, 8px); scroll-snap-align: center; transition: all 0.15s ease; }
.time-item:hover:not(.active) { color: rgba(var(--v-theme-on-surface), 0.8); }
.time-item.active { font-size: 1.75rem; font-weight: 800; color: rgb(var(--v-theme-primary)); opacity: 1; }
.time-separator { font-size: 1.8rem; font-weight: 300; color: rgb(var(--v-theme-primary)); opacity: 0.5; height: 200px; display: flex; align-items: center; }
.actions-bar { padding: 14px 20px; border-top: 1px solid rgba(var(--v-theme-on-surface), 0.08); }
</style>
