<template>
  <v-menu transition="slide-y-transition" location="bottom end" offset="8">
    <template #activator="{ props }">
      <custom-btn
        v-bind="props"
        is-icon
        icon="dots-vertical"
        color="secondary"
        variant="text"
      />
    </template>

    <v-card
      elevation="24"
      rounded="lg"
      class="premium-menu-card border-thin overflow-hidden"
      style="min-width: 220px"
    >
      <div
        class="pa-3 border-b d-flex align-center"
        style="background-color: rgba(var(--v-theme-primary), 0.08)"
      >
        <v-icon color="primary" class="me-2" size="20">mdi-dots-horizontal-circle-outline</v-icon>
        <div class="text-caption font-weight-bold" style="color: rgb(var(--v-theme-on-surface))">
          {{ title }}
        </div>
      </div>

      <v-card-text class="pa-1">
        <v-list density="compact" class="bg-transparent pa-0">
          <v-list-subheader class="modern-subheader px-2 mt-1 mb-1">
            {{ subheader }}
          </v-list-subheader>

          <v-list-item
            v-for="(act, idx) in actions"
            :key="idx"
            class="premium-list-item"
            :class="act.danger ? 'text-error' : ''"
            @click="act.click()"
          >
            <template #prepend>
              <v-icon size="18" :color="act.danger ? 'error' : (act.color || 'primary')" class="me-2">
                {{ act.icon || 'mdi-cog-play-outline' }}
              </v-icon>
            </template>
            <v-list-item-title
              class="text-caption font-weight-medium"
              :style="act.danger ? '' : 'color: rgba(var(--v-theme-on-surface), 0.7)'"
            >
              {{ act.title }}
            </v-list-item-title>
          </v-list-item>
        </v-list>
      </v-card-text>
    </v-card>
  </v-menu>
</template>

<script setup>
defineProps({
  actions: { type: Array, default: () => [] },
  title: { type: String, default: "إجراءات السجل" },
  subheader: { type: String, default: "إدارة السجل" },
});
</script>

<style scoped>
.modern-subheader {
  min-height: 26px !important;
  font-size: 0.7rem !important;
  font-weight: 700 !important;
  opacity: 0.65;
}
.premium-list-item {
  border-radius: 8px;
  margin: 2px 4px;
}
</style>
