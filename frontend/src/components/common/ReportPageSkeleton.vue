<template>
  <div class="report-page-skeleton" aria-busy="true" aria-label="جاري تحميل التقرير">
    <!-- 1. Filter Bar Card Skeleton -->
    <div class="main-card border-0 pa-4 rounded-2xl mb-6 elevation-1">
      <v-skeleton-loader type="text" width="210" color="transparent" class="mb-3 skeleton-title" />
      <v-row dense class="align-center">
        <v-col v-for="n in filterCols" :key="n" cols="12" sm="6" md="3">
          <v-skeleton-loader type="button" color="transparent" class="skeleton-input" />
        </v-col>
        <v-col cols="auto" class="d-flex align-center gap-2 py-2">
          <v-skeleton-loader type="button" width="96" color="transparent" class="skeleton-action-btn" />
          <v-skeleton-loader type="button" width="112" color="transparent" class="skeleton-action-btn" />
        </v-col>
      </v-row>
    </div>

    <!-- 2. Report Table Card Skeleton -->
    <div class="main-card rounded-2xl overflow-hidden mb-6">
      <div class="report-page-skeleton__toolbar d-flex align-center px-4 py-3 border-b gap-2">
        <v-skeleton-loader type="button" width="38" color="transparent" class="skeleton-icon-btn" />
        <v-skeleton-loader type="text" width="240" color="transparent" class="skeleton-search" />
        <v-skeleton-loader type="button" width="38" color="transparent" class="skeleton-icon-btn" />
        <v-skeleton-loader type="button" width="38" color="transparent" class="skeleton-icon-btn" />
      </div>
      <div class="pa-3">
        <v-skeleton-loader :type="tableSkeletonType" color="transparent" />
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  filterCols: {
    type: Number,
    default: 6,
  },
  rows: {
    type: Number,
    default: 7,
  },
})

const tableSkeletonType = computed(() => `table-heading, divider, table-row-divider@${props.rows}, table-tfoot`)
</script>

<style scoped>
.report-page-skeleton {
  width: 100%;
}

.report-page-skeleton__toolbar {
  min-height: 64px;
  border-color: rgba(var(--v-theme-primary), 0.1) !important;
}

.skeleton-title :deep(.v-skeleton-loader__text) {
  margin: 0 !important;
  height: 16px !important;
  border-radius: 6px !important;
}

.skeleton-input :deep(.v-skeleton-loader__button) {
  margin: 0 !important;
  width: 100% !important;
  max-width: 100% !important;
  height: 40px !important;
  border-radius: 8px !important;
}

.skeleton-action-btn :deep(.v-skeleton-loader__button) {
  margin: 0 !important;
  width: 100% !important;
  height: 40px !important;
  border-radius: 8px !important;
}

.skeleton-icon-btn :deep(.v-skeleton-loader__button) {
  margin: 0 !important;
  width: 38px !important;
  min-width: 38px !important;
  height: 38px !important;
  border-radius: 8px !important;
}

.skeleton-search :deep(.v-skeleton-loader__text) {
  margin: 0 !important;
  height: 38px !important;
  border-radius: 8px !important;
}

.gap-2 {
  gap: 8px;
}
</style>
