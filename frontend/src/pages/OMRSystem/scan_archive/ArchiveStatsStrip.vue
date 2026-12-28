<template>
  <div v-if="loading && cards.length === 0" class="archive-stats-grid">
    <v-skeleton-loader
      v-for="n in 4"
      :key="n"
      type="list-item-two-line"
      class="rounded-lg border"
      height="68"
    />
  </div>
  <div v-else-if="cards.length > 0" class="archive-stats-grid">
    <div
      v-for="card in cards"
      :key="card.key"
      class="archive-stat-card pa-3 d-flex align-center gap-3"
      :class="{ 'is-selected': selectedKey === card.key, 'is-clickable': card.clickable !== false }"
      :style="cardStyle(card)"
      role="button"
      tabindex="0"
      @click="card.clickable !== false && $emit('select', card)"
      @keydown.enter="card.clickable !== false && $emit('select', card)"
    >
      <div
        class="archive-stat-icon d-flex align-center justify-center rounded-lg flex-shrink-0"
        :style="{ backgroundColor: `${card.color}18`, color: card.color }"
      >
        <v-icon :icon="card.icon" size="22" />
      </div>
      <div class="d-flex flex-column overflow-hidden">
        <span class="text-caption text-medium-emphasis text-truncate">{{ card.title }}</span>
        <span class="text-h6 font-weight-bold lh-1" :style="{ color: card.color }">
          {{ card.count }}
        </span>
      </div>
    </div>
  </div>
</template>

<script setup>
const props = defineProps({
  cards: { type: Array, default: () => [] },
  loading: { type: Boolean, default: false },
  selectedKey: { type: String, default: '' },
})
defineEmits(['select'])

const cardStyle = (card) => ({
  '--stat-color': card.color,
  borderColor: props.selectedKey === card.key ? card.color : undefined,
  backgroundColor: props.selectedKey === card.key ? `${card.color}10` : undefined,
})
</script>

<style scoped>
.archive-stats-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(175px, 1fr));
  gap: 10px;
}
.archive-stat-card {
  border: 1px solid rgba(var(--v-theme-on-surface), 0.1);
  border-radius: 10px;
  background: rgb(var(--v-theme-surface));
  transition: transform 0.18s ease, box-shadow 0.18s ease, border-color 0.18s ease, background-color 0.18s ease;
  user-select: none;
  outline: none;
}
.archive-stat-card.is-clickable { cursor: pointer; }
.archive-stat-card.is-clickable:hover {
  transform: translateY(-2px);
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.06);
  border-color: var(--stat-color);
}
.archive-stat-card.is-selected {
  border-width: 1.5px;
  box-shadow: 0 2px 10px rgba(0, 0, 0, 0.06);
}
.archive-stat-icon { width: 42px; height: 42px; }
.lh-1 { line-height: 1.25; }
</style>
