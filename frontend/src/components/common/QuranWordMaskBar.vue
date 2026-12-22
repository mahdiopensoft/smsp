<template>
  <div v-if="wordTokens.length > 0" class="word-clipper-box rounded-xl pa-3 mb-3 border">
    <!-- Header + Mode Switch -->
    <div class="d-flex align-center justify-space-between flex-wrap gap-2 mb-2">
      <div class="d-flex align-center gap-2 flex-wrap">
        <v-icon size="18" color="teal-darken-2">
          {{ toolMode === 'mask' ? 'mdi-eye-off-outline' : 'mdi-content-cut' }}
        </v-icon>
        <span class="text-caption font-weight-bold text-teal-darken-3">
          {{ toolMode === 'mask'
            ? 'اضغط على رقم آية لإخفائها بالكامل، أو اضغط على أي كلمة لإخفائها كفراغ:'
            : 'اقتطاع مقطع محدد بالكلمات (اضغط على كلمة البداية ثم النهاية دون المساس بالتشكيل):' }}
        </span>
      </div>

      <div class="d-flex align-center gap-2 flex-wrap">
        <v-btn-toggle
          v-model="toolMode"
          mandatory
          density="compact"
          color="teal-darken-2"
          variant="outlined"
          rounded="lg"
        >
          <v-btn value="clip" size="x-small" prepend-icon="mdi-content-cut">اقتطاع مقطع</v-btn>
          <v-btn value="mask" size="x-small" prepend-icon="mdi-eye-off-outline">إخفاء آية / كلمات</v-btn>
        </v-btn-toggle>

        <v-chip
          v-if="toolMode === 'clip'"
          size="x-small"
          color="secondary"
          variant="tonal"
          label
          class="font-weight-regular"
        >
          محدد: {{ selectedWordsCount }} من {{ wordTokens.length }} كلمة
        </v-chip>
        <v-chip
          v-else
          size="x-small"
          :color="hiddenIndices.length > 0 ? 'warning' : 'secondary'"
          variant="tonal"
          label
          class="font-weight-regular"
        >
          مخفي: {{ hiddenIndices.length }} كلمة
        </v-chip>

        <v-btn
          v-if="toolMode === 'clip' && (wordStart > 0 || wordEnd < wordTokens.length - 1)"
          size="x-small"
          variant="text"
          color="primary"
          prepend-icon="mdi-restore"
          @click="$emit('reset-clip')"
        >
          تحديد كامل الآية
        </v-btn>
        <v-btn
          v-if="toolMode === 'mask' && hiddenIndices.length > 0"
          size="x-small"
          variant="text"
          color="primary"
          prepend-icon="mdi-eye-outline"
          @click="clearHidden"
        >
          إظهار الكل
        </v-btn>
      </div>
    </div>

    <!-- Mask Controls: Whole-Ayah Toggle Pills + Blank Style + Keep Number -->
    <div v-if="toolMode === 'mask'" class="d-flex align-center flex-wrap gap-2 mb-2 px-2 py-2 rounded-lg bg-surface border-subtle-teal">
      <template v-if="ayahGroups.length > 1">
        <span class="text-caption font-weight-bold text-medium-emphasis">إخفاء آية كاملة:</span>
        <button
          v-for="group in ayahGroups"
          :key="`ay-mask-${group.ayahNumber}`"
          type="button"
          class="ayah-toggle-btn"
          :class="{
            'is-hidden': isGroupFullyHidden(group),
            'is-partial': isGroupPartiallyHidden(group),
          }"
          :title="isGroupFullyHidden(group) ? `إظهار آية ${group.ayahNumber}` : `إخفاء آية ${group.ayahNumber}`"
          @click="toggleAyahHidden(group)"
        >
          <v-icon size="13" class="me-1">
            {{ isGroupFullyHidden(group) ? 'mdi-eye-off' : 'mdi-eye-outline' }}
          </v-icon>
          آية {{ group.ayahNumber }}
        </button>
        <v-divider vertical class="mx-1" />
      </template>

      <span class="text-caption font-weight-bold text-medium-emphasis">شكل الفراغ:</span>
      <v-btn-toggle
        :model-value="maskStyle"
        mandatory
        density="compact"
        color="teal-darken-2"
        variant="outlined"
        rounded="lg"
        @update:model-value="$emit('update:maskStyle', $event)"
      >
        <v-btn
          v-for="opt in maskStyleOptions"
          :key="opt.value"
          :value="opt.value"
          size="x-small"
        >
          {{ opt.label }}
        </v-btn>
      </v-btn-toggle>

      <v-checkbox
        v-if="showAyahNumbers && ayahGroups.length > 1"
        :model-value="keepHiddenAyahNumber"
        label="إبقاء رقم الآية المخفية"
        density="compact"
        color="teal"
        hide-details
        class="ms-auto"
        @update:model-value="$emit('update:keepHiddenAyahNumber', $event)"
      />
    </div>

    <!-- Word Chips Flow (Click words to clip range or toggle mask) -->
    <div class="word-chips-flow d-flex flex-wrap gap-1 pa-2 rounded-lg bg-surface">
      <template v-for="(tk, idx) in wordTokens" :key="`w-${idx}`">
        <button
          type="button"
          class="quran-word-chip quran-uthmani-text"
          :class="getChipClasses(idx)"
          :disabled="toolMode === 'mask' && !isInClipRange(idx)"
          @click="onChipClick(idx)"
        >
          {{ tk.word }}
        </button>
        <span
          v-if="tk.isLastInAyah && ayahGroups.length > 1"
          class="ayah-end-marker"
          :class="{ 'is-hidden': isAyahNumberHidden(tk.ayahNumber) }"
          :title="toolMode === 'mask' ? `إخفاء / إظهار آية ${tk.ayahNumber}` : `نهاية آية ${tk.ayahNumber}`"
          @click="onMarkerClick(tk.ayahNumber)"
        >
          ﴿{{ toArabicIndicDigits(tk.ayahNumber) }}﴾
        </span>
      </template>
    </div>
  </div>
</template>

<script setup>
import { ref, computed } from 'vue'
import { QURAN_MASK_STYLES, toArabicIndicDigits } from '@/utils/quranService'

const props = defineProps({
  wordTokens: { type: Array, default: () => [] },
  wordStart: { type: Number, default: 0 },
  wordEnd: { type: Number, default: 0 },
  hiddenIndices: { type: Array, default: () => [] },
  maskStyle: { type: String, default: 'line' },
  keepHiddenAyahNumber: { type: Boolean, default: true },
  showAyahNumbers: { type: Boolean, default: true },
})

const emit = defineEmits([
  'word-click',
  'reset-clip',
  'update:hiddenIndices',
  'update:maskStyle',
  'update:keepHiddenAyahNumber',
])

const toolMode = ref('clip')
const maskStyleOptions = QURAN_MASK_STYLES

const hiddenSet = computed(() => new Set(props.hiddenIndices))

const selectedWordsCount = computed(() =>
  props.wordTokens.length ? Math.max(0, props.wordEnd - props.wordStart + 1) : 0
)

const ayahGroups = computed(() => {
  const map = new Map()
  props.wordTokens.forEach((tk, idx) => {
    if (!map.has(tk.ayahNumber)) {
      map.set(tk.ayahNumber, { ayahNumber: tk.ayahNumber, indices: [] })
    }
    map.get(tk.ayahNumber).indices.push(idx)
  })
  return Array.from(map.values())
})

const isInClipRange = (idx) => idx >= props.wordStart && idx <= props.wordEnd

const isGroupFullyHidden = (group) =>
  group.indices.length > 0 && group.indices.every((i) => hiddenSet.value.has(i))

const isGroupPartiallyHidden = (group) =>
  !isGroupFullyHidden(group) && group.indices.some((i) => hiddenSet.value.has(i))

const isAyahNumberHidden = (ayahNumber) => {
  if (!props.showAyahNumbers || props.keepHiddenAyahNumber) return false
  const group = ayahGroups.value.find((g) => g.ayahNumber === ayahNumber)
  return group ? isGroupFullyHidden(group) : false
}

const getChipClasses = (idx) => {
  if (toolMode.value === 'mask') {
    return {
      'is-masked': hiddenSet.value.has(idx),
      'is-out-of-clip': !isInClipRange(idx),
      'is-in-range': isInClipRange(idx) && !hiddenSet.value.has(idx),
    }
  }
  return {
    'is-in-range': isInClipRange(idx),
    'is-edge': idx === props.wordStart || idx === props.wordEnd,
    'is-masked': hiddenSet.value.has(idx),
  }
}

const onChipClick = (idx) => {
  if (toolMode.value === 'clip') {
    emit('word-click', idx)
    return
  }
  if (!isInClipRange(idx)) return
  const next = new Set(hiddenSet.value)
  if (next.has(idx)) {
    next.delete(idx)
  } else {
    next.add(idx)
  }
  emit('update:hiddenIndices', Array.from(next).sort((a, b) => a - b))
}

const toggleAyahHidden = (group) => {
  const next = new Set(hiddenSet.value)
  if (isGroupFullyHidden(group)) {
    group.indices.forEach((i) => next.delete(i))
  } else {
    group.indices.forEach((i) => {
      if (isInClipRange(i)) next.add(i)
    })
  }
  emit('update:hiddenIndices', Array.from(next).sort((a, b) => a - b))
}

const onMarkerClick = (ayahNumber) => {
  if (toolMode.value !== 'mask') return
  const group = ayahGroups.value.find((g) => g.ayahNumber === ayahNumber)
  if (group) toggleAyahHidden(group)
}

const clearHidden = () => {
  emit('update:hiddenIndices', [])
}
</script>

<style scoped>
.word-clipper-box {
  background: rgba(15, 118, 110, 0.04);
  border-color: rgba(15, 118, 110, 0.25) !important;
}

.border-subtle-teal {
  border: 1px solid rgba(15, 118, 110, 0.16);
}

.word-chips-flow {
  max-height: 165px;
  overflow-y: auto;
  border: 1px solid rgba(var(--v-border-color), 0.14);
  align-items: center;
}

.ayah-toggle-btn {
  display: inline-flex;
  align-items: center;
  padding: 2px 9px;
  border-radius: 6px;
  border: 1px solid rgba(15, 118, 110, 0.28);
  background: rgb(var(--v-theme-surface));
  color: rgb(var(--v-theme-on-surface));
  font-size: 12px;
  cursor: pointer;
  transition: all 0.14s ease;
}

.ayah-toggle-btn:hover {
  border-color: #0f766e;
  background: rgba(15, 118, 110, 0.08);
}

.ayah-toggle-btn.is-partial {
  border-color: #b45309;
  border-style: dashed;
  background: rgba(245, 158, 11, 0.1);
  color: #92400e;
}

.ayah-toggle-btn.is-hidden {
  border-color: #b45309;
  background: rgba(245, 158, 11, 0.2);
  color: #78350f;
}

.quran-word-chip {
  padding: 4px 10px;
  border-radius: 8px;
  border: 1px solid rgba(15, 118, 110, 0.2);
  background: rgba(var(--v-theme-surface), 1);
  color: rgba(var(--v-theme-on-surface), 0.72);
  font-size: 1.18rem;
  line-height: 1.85;
  cursor: pointer;
  transition: all 0.14s ease;
}

.quran-word-chip:hover:not(:disabled) {
  border-color: #0f766e;
  background: rgba(15, 118, 110, 0.08);
}

.quran-word-chip.is-in-range {
  background: rgba(15, 118, 110, 0.14);
  border-color: #0f766e;
  color: rgba(var(--v-theme-on-surface), 0.96);
}

.quran-word-chip.is-edge {
  background: #0f766e;
  color: #ffffff;
  border-color: #115e59;
}

.quran-word-chip.is-masked {
  background: rgba(245, 158, 11, 0.14);
  border: 1px dashed #b45309;
  color: rgba(var(--v-theme-on-surface), 0.42);
  text-decoration: line-through;
}

.quran-word-chip.is-out-of-clip {
  opacity: 0.35;
  cursor: not-allowed;
}

.ayah-end-marker {
  display: inline-flex;
  align-items: center;
  padding: 0 5px;
  font-size: 12px;
  color: #0f766e;
  background: rgba(15, 118, 110, 0.09);
  border-radius: 6px;
  cursor: pointer;
  user-select: none;
}

.ayah-end-marker.is-hidden {
  opacity: 0.4;
  text-decoration: line-through;
}
</style>
