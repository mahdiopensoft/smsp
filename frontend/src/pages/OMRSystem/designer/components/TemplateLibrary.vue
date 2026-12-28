<template>
  <div class="template-library">
    <!-- ── Filters Bar (Exact same layout & standard as students-master) ───────── -->
    <TemplateFilters
      v-model:search-query="searchQuery"
      v-model:filter-category="filterCategory"
      v-model:filter-questions="filterQuestions"
      v-model:filter-active="filterActive"
      :category-options="categoryOptions"
      :question-count-options="questionCountOptions"
      :active-options="activeOptions"
      @apply="applyFilters"
      @reset="resetFilters"
    />

    <!-- ── Loading State ─────────────────────────────────────────── -->
    <div v-if="isLoading && templates.length === 0" class="py-16 text-center">
      <v-progress-circular indeterminate color="primary" size="48" width="4" />
      <div class="text-subtitle-1 font-weight-bold text-medium-emphasis mt-4">
        جاري مزامنة وجلب القوالب المعتمدة من الخادم...
      </div>
    </div>

    <!-- ── TABLE VIEW (Direct Standard Data Table) ────────────────── -->
    <div v-else>
      <TemplateTable
        :table-items="tableItems"
        :headers="headers"
        :is-loading="isLoading"
        :get-data="getData"
        :get-category-color="getCategoryColor"
        :get-category-icon="getCategoryIcon"
        :get-category-label="getCategoryLabel"
        :get-questions-count="getQuestionsCount"
        :get-columns-count="getColumnsCount"
        :get-choices-count="getChoicesCount"
        :get-paper-size="getPaperSize"
        @create-new="emit('create-new')"
        @edit="emit('edit', $event)"
        @scan="emit('scan', $event)"
        @preview="emit('preview', $event)"
        @duplicate="emit('duplicate', $event)"
        @print="emit('print', $event)"
        @confirm-delete="confirmDeleteTemplate"
      />
    </div>

    <!-- ── Delete Confirmation Dialog ────────────────────────────── -->
    <TemplateDeleteDialog
      v-model="showDeleteDialog"
      :template-to-delete="templateToDelete"
      :is-deleting="isDeleting"
      @confirm="executeDelete"
    />
  </div>
</template>

<script setup lang="ts">
import TemplateFilters from './library/TemplateFilters.vue'
import TemplateTable from './library/TemplateTable.vue'
import TemplateDeleteDialog from './library/TemplateDeleteDialog.vue'
import { useTemplateLibrary } from '../composables/useTemplateLibrary'

const props = defineProps<{
  templates: any[]
  isLoading?: boolean
}>()

const emit = defineEmits<{
  (e: 'create-new'): void
  (e: 'edit', t: any): void
  (e: 'scan', id: number | string): void
  (e: 'preview', t: any): void
  (e: 'duplicate', t: any): void
  (e: 'print', t: any): void
  (e: 'delete', id: number | string): void
  (e: 'refresh'): void
}>()

const {
  viewMode,
  searchQuery,
  filterCategory,
  filterQuestions,
  filterActive,
  showDeleteDialog,
  templateToDelete,
  isDeleting,
  categoryOptions,
  questionCountOptions,
  activeOptions,
  headers,
  filteredTemplates,
  tableItems,
  getData,
  applyFilters,
  resetFilters,
  getQuestionsCount,
  getColumnsCount,
  getChoicesCount,
  getPaperSize,
  getCategoryLabel,
  getCategoryColor,
  getCategoryIcon,
  confirmDeleteTemplate,
} = useTemplateLibrary(props, () => emit('refresh'))

async function executeDelete() {
  if (!templateToDelete.value) return
  isDeleting.value = true
  try {
    emit('delete', templateToDelete.value.id)
    showDeleteDialog.value = false
    templateToDelete.value = null
  } finally {
    isDeleting.value = false
  }
}
</script>

<style scoped>
.main-card {
  background: rgb(var(--v-theme-surface)) !important;
  border: 1px solid rgba(var(--v-border-color), 0.12);
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.04), 0 4px 12px rgba(0, 0, 0, 0.02);
}
</style>
