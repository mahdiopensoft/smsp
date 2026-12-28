<template>
  <v-dialog
    :model-value="modelValue"
    max-width="660"
    transition="dialog-transition"
    @update:model-value="(val) => emit('update:modelValue', val)"
  >
    <v-card class="rounded-xl border pa-1" elevation="10">
      <!-- Header -->
      <v-card-title class="d-flex align-center justify-space-between pa-4 pb-2">
        <div class="d-flex align-center ga-3 min-w-0">
          <v-avatar color="purple" variant="tonal" size="40" class="rounded-lg flex-shrink-0">
            <v-icon size="22">{{ nodeInfo.icon || 'mdi-chart-box-outline' }}</v-icon>
          </v-avatar>
          <div class="min-w-0">
            <span class="text-subtitle-1 font-weight-bold d-block text-truncate">
              إحصائيات الفرع في الأرشيف
            </span>
            <div class="d-flex align-center flex-wrap ga-1 mt-0.5">
              <span class="text-caption text-medium-emphasis font-weight-medium text-truncate">
                {{ nodeInfo.name || '—' }}
              </span>
              <v-chip v-if="nodeInfo.level_label" size="x-small" color="primary" variant="tonal" label class="font-weight-medium">
                {{ nodeInfo.level_label }}
              </v-chip>
              <v-chip v-if="nodeInfo.code" size="x-small" color="secondary" variant="tonal" label class="font-weight-medium font-mono">
                {{ nodeInfo.code }}
              </v-chip>
            </div>
          </div>
        </div>

        <div class="d-flex align-center ga-1 flex-shrink-0">
          <v-btn icon="mdi-refresh" variant="text" size="small" :loading="loading" @click="loadStats" />
          <v-btn icon="mdi-close" variant="text" size="small" @click="emit('update:modelValue', false)" />
        </div>
      </v-card-title>

      <v-divider class="my-1" />

      <v-card-text class="pa-4 pt-3">
        <!-- Loading State -->
        <div v-if="loading" class="branch-stats-grid">
          <v-skeleton-loader
            v-for="n in 4"
            :key="n"
            type="list-item-two-line"
            class="rounded-lg border"
            height="72"
          />
        </div>

        <!-- Error State -->
        <div v-else-if="error" class="py-6 text-center">
          <v-icon size="42" color="error" class="mb-2">mdi-alert-circle-outline</v-icon>
          <div class="text-body-2 text-medium-emphasis mb-3">تعذر جلب إحصائيات هذا الفرع حالياً.</div>
          <v-btn size="small" color="primary" variant="tonal" prepend-icon="mdi-refresh" @click="loadStats">
            إعادة المحاولة
          </v-btn>
        </div>

        <!-- Content -->
        <template v-else>
          <!-- Total Banner -->
          <div class="pa-3 px-4 rounded-lg border mb-3 d-flex align-center justify-space-between flex-wrap gap-3 bg-surface-light">
            <div class="d-flex align-center ga-3">
              <v-avatar color="primary" variant="tonal" size="40" class="rounded-lg">
                <v-icon size="22">mdi-folder-check-outline</v-icon>
              </v-avatar>
              <div>
                <div class="text-caption text-medium-emphasis font-weight-medium">
                  إجمالي الأوراق المؤرشفة / المستلمة
                </div>
                <div class="text-h5 font-weight-black text-primary lh-1 font-mono">
                  {{ (stats.total_archived || 0).toLocaleString() }}
                  <span class="text-body-2 text-medium-emphasis font-weight-medium">
                    / {{ (stats.total_expected || 0).toLocaleString() }}
                  </span>
                </div>
              </div>
            </div>
            <div style="min-width: 130px;">
              <div class="d-flex justify-space-between text-caption mb-1">
                <span class="text-medium-emphasis">نسبة الإنجاز</span>
                <strong class="font-mono text-primary">{{ stats.completion_pct || 0 }}%</strong>
              </div>
              <v-progress-linear
                :model-value="stats.completion_pct || 0"
                :color="(stats.completion_pct || 0) >= 100 ? 'success' : 'primary'"
                height="7"
                rounded
              />
            </div>
          </div>

          <!-- Empty State -->
          <div v-if="(stats.items || []).length === 0" class="py-6 text-center rounded-lg border border-dashed">
            <v-icon size="38" color="medium-emphasis" class="mb-2">mdi-folder-remove-outline</v-icon>
            <div class="text-body-2 text-medium-emphasis">لا توجد مظاريف معتمدة أسفل هذا الفرع حالياً.</div>
          </div>

          <!-- Dynamic Stat Cards Grid -->
          <div v-else class="branch-stats-grid">
            <v-card
              v-for="card in stats.items"
              :key="card.key"
              elevation="0"
              class="branch-stat-card pa-3 d-flex align-center ga-3"
            >
              <div
                class="branch-stat-icon d-flex align-center justify-center rounded-lg"
                :style="{ backgroundColor: `${card.color}18`, color: card.color }"
              >
                <v-icon :icon="card.icon" size="22" />
              </div>
              <div class="d-flex flex-column overflow-hidden">
                <span class="text-caption text-medium-emphasis font-weight-medium text-truncate">
                  {{ card.label_ar }}
                </span>
                <span class="text-h6 font-weight-black lh-1 font-mono" :style="{ color: card.color }">
                  {{ (card.count ?? 0).toLocaleString() }}
                </span>
              </div>
            </v-card>
          </div>

          <!-- Detailed Breakdown Table -->
          <div v-if="(stats.breakdown || []).length > 0" class="mt-4">
            <div class="text-caption font-weight-bold text-medium-emphasis mb-2 d-flex align-center ga-1">
              <v-icon size="16" color="primary">mdi-table-eye</v-icon>
              <span>التوزيع التفصيلي</span>
            </div>
            <v-table density="compact" class="border rounded-lg text-caption">
              <thead>
                <tr class="bg-surface-light">
                  <th class="text-start font-weight-bold">البند</th>
                  <th class="text-start font-weight-bold">الوصف</th>
                  <th class="text-center font-weight-bold">المظاريف</th>
                  <th class="text-center font-weight-bold">المؤرشف / المستلم</th>
                  <th class="text-center font-weight-bold">العزل</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="(row, idx) in stats.breakdown" :key="idx">
                  <td class="font-weight-medium">{{ row.label }}</td>
                  <td class="text-medium-emphasis">{{ row.subtitle || '—' }}</td>
                  <td class="text-center font-mono">{{ row.envelopes }}</td>
                  <td class="text-center font-mono font-weight-bold text-primary">
                    {{ row.archived }} / {{ row.expected }}
                  </td>
                  <td class="text-center font-mono" :class="row.quarantine > 0 ? 'text-warning font-weight-bold' : 'text-disabled'">
                    {{ row.quarantine }}
                  </td>
                </tr>
              </tbody>
            </v-table>
          </div>
        </template>
      </v-card-text>

      <v-divider />

      <v-card-actions class="pa-3 px-4 d-flex justify-end">
        <v-btn variant="tonal" color="secondary" size="small" @click="emit('update:modelValue', false)">
          إغلاق
        </v-btn>
      </v-card-actions>
    </v-card>
  </v-dialog>
</template>

<script setup>
import { ref, computed, watch, onUnmounted } from 'vue'
import api from '@/services/omr/client.js'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  examId: { type: [Number, String], default: null },
  target: { type: Object, default: null }, // { level: 'gov'|'dir'|'center'|'env', id, name?, code? }
})

const emit = defineEmits(['update:modelValue'])

const loading = ref(false)
const error = ref(false)
const stats = ref({ node: null, total_expected: 0, total_archived: 0, total_quarantine: 0, completion_pct: 0, items: [], breakdown: [] })

let abortController = null
const abortPending = () => {
  if (abortController) {
    abortController.abort()
    abortController = null
  }
}

const nodeInfo = computed(() => stats.value.node || props.target || {})

const loadStats = async () => {
  if (!props.examId || !props.target?.level || props.target?.id === undefined || props.target?.id === null) return
  abortPending()
  const controller = new AbortController()
  abortController = controller
  loading.value = true
  error.value = false
  try {
    const resp = await api.get('/api/omr/scan-archive/node-stats/', {
      params: { exam_id: props.examId, level: props.target.level, id: props.target.id },
      signal: controller.signal,
    })
    stats.value = resp.data || {}
  } catch (err) {
    if (err?.code === 'ERR_CANCELED' || err?.name === 'CanceledError') return
    console.error('Failed to fetch archive node stats:', err)
    error.value = true
  } finally {
    if (abortController === controller) {
      abortController = null
      loading.value = false
    }
  }
}

watch(
  () => [props.modelValue, props.examId, props.target?.level, props.target?.id],
  ([open]) => {
    if (open) loadStats()
    else abortPending()
  },
)
onUnmounted(abortPending)
</script>

<style scoped>
.branch-stats-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(175px, 1fr));
  gap: 10px;
}
.branch-stat-card {
  border-radius: 10px !important;
  background: rgb(var(--v-theme-surface)) !important;
  border: 1px solid rgba(var(--v-theme-on-surface), 0.08) !important;
  min-height: 68px;
}
.branch-stat-icon {
  width: 40px;
  height: 40px;
  flex-shrink: 0;
}
.lh-1 { line-height: 1.2; }
</style>
