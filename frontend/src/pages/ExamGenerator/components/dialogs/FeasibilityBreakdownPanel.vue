<template>
  <div class="feasibility-panel">
    <!-- 1. Plain-Arabic Explanation Box -->
    <div v-if="conflicts.length" class="conflict-explain-box mb-3">
      <div class="conflict-explain-title d-flex align-center ga-2 mb-1">
        <v-icon size="18" color="warning">mdi-alert-circle-outline</v-icon>
        <span>لماذا ظهر هذا العجز رغم وفرة الرصيد الإجمالي؟</span>
      </div>
      <ul class="ps-5 mb-2 conflict-explain-list">
        <li v-for="(msg, cIdx) in conflicts" :key="cIdx">{{ msg }}</li>
      </ul>
      <div class="conflict-explain-hint">
        <strong>الحل السريع:</strong> راجع الجدول أدناه لترى ما يوجد فعلياً داخل كل وحدة، أو استخدم الضبط التلقائي أو فعّل مرونة الصعوبة.
      </div>
      <div class="d-flex align-center justify-space-between flex-wrap ga-3 mt-3 pt-2 conflict-actions-row">
        <v-switch
          :model-value="relaxDifficulty"
          density="compact"
          hide-details
          color="primary"
          class="ma-0 pa-0 relax-diff-switch"
          label="السماح بمرونة مستوى الصعوبة عند التعارض (يحافظ على الوحدات والأنواع)"
          @update:model-value="$emit('update:relaxDifficulty', $event)"
        />
        <custom-btn
          type="show"
          label="ضبط التوزيع تلقائياً ليصبح ممكناً"
          icon="mdi-auto-fix"
          color="primary"
          variant="flat"
          size="small"
          class="font-weight-bold px-4"
          :loading="adjusting"
          :click="() => $emit('autoAdjust')"
        />
      </div>
    </div>

    <!-- 2. Unfulfilled Quotas (exact gap left after the best partial match) -->
    <div v-if="unfulfilled.length" class="trace-card mb-3">
      <div class="trace-card-head">
        <div class="d-flex align-center ga-2">
          <v-icon size="17" color="error">mdi-format-list-bulleted-square</v-icon>
          <span>أين توقف التوزيع؟ (المعايير المتبقية بلا تغطية)</span>
        </div>
        <span class="trace-card-meta">
          تم تكوين {{ pickedTotal }} من أصل {{ totalRequired }} سؤال
        </span>
      </div>
      <div class="unfulfilled-grid pa-3">
        <div
          v-for="(item, idx) in unfulfilled"
          :key="`${item.dimension}-${item.key}-${idx}`"
          class="unfulfilled-pill"
        >
          <span class="unfulfilled-dim">{{ item.dimension }}:</span>
          <strong class="unfulfilled-label">{{ item.label }}</strong>
          <span class="unfulfilled-stats font-mono">
            {{ item.filled }} / {{ item.needed }}
            <span class="unfulfilled-miss">(ينقص {{ item.missing }})</span>
          </span>
        </div>
      </div>
    </div>

    <!-- 3. Exact Per-Unit Matrix (required vs picked vs real inventory) -->
    <div v-if="unitMatrix.length" class="trace-card">
      <div class="trace-card-head">
        <div class="d-flex align-center ga-2">
          <v-icon size="17" color="primary">mdi-table-eye</v-icon>
          <span>مخطط المطابقة الفعلي لكل وحدة (المتوفر مقابل ما تم التقاطه)</span>
        </div>
        <span class="trace-card-meta">{{ unitMatrix.length }} وحدات</span>
      </div>
      <div class="trace-table-wrap">
        <table class="trace-table">
          <thead>
            <tr>
              <th>الوحدة</th>
              <th class="text-center" style="width: 78px;">المطلوب</th>
              <th style="min-width: 170px;">ما تم التقاطه في أفضل محاولة</th>
              <th style="min-width: 220px;">الرصيد الفعلي داخل الوحدة (نوع × صعوبة)</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="row in unitMatrix"
              :key="row.unitId"
              :class="{ 'is-short': row.missing > 0 }"
            >
              <td class="unit-name-cell">
                <div class="font-weight-bold text-high-emphasis">{{ row.unitName }}</div>
                <div class="text-caption text-medium-emphasis">إجمالي متوافق: {{ row.availableTotal }} سؤال</div>
              </td>
              <td class="text-center font-mono">
                <div class="font-weight-bold">{{ row.required }}</div>
                <div
                  class="text-caption font-weight-bold"
                  :class="row.missing > 0 ? 'text-error' : 'text-success'"
                >
                  {{ row.missing > 0 ? `ينقص ${row.missing}` : 'مكتمل' }}
                </div>
              </td>
              <td>
                <div v-if="row.pickedItems.length" class="cell-chips">
                  <span
                    v-for="(p, pIdx) in row.pickedItems"
                    :key="pIdx"
                    class="trace-chip is-picked"
                  >
                    ✓ {{ p.count }}× {{ p.typeLabel }} ({{ p.difficultyLabel }})
                  </span>
                </div>
                <span v-else class="text-caption text-error font-weight-medium">
                  لم يُلتقط أي سؤال مطابق للقيود
                </span>
              </td>
              <td>
                <div v-if="row.availableCells.length" class="cell-chips">
                  <span
                    v-for="(c, cIdx) in row.availableCells"
                    :key="cIdx"
                    class="trace-chip"
                  >
                    {{ c.count }}× {{ c.typeLabel }} ({{ c.difficultyLabel }})
                  </span>
                </div>
                <span v-else class="text-caption text-medium-emphasis">
                  لا توجد أسئلة مطابقة لمرشحات الاختبار
                </span>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  conflicts: { type: Array, default: () => [] },
  trace: { type: Object, default: null },
  totalRequired: { type: Number, default: 0 },
  relaxDifficulty: { type: Boolean, default: false },
  adjusting: { type: Boolean, default: false },
})

defineEmits(['update:relaxDifficulty', 'autoAdjust'])

const pickedTotal = computed(() => Number(props.trace?.pickedTotal) || 0)
const unfulfilled = computed(() => (Array.isArray(props.trace?.unfulfilled) ? props.trace.unfulfilled : []))
const unitMatrix = computed(() => (Array.isArray(props.trace?.unitMatrix) ? props.trace.unitMatrix : []))
</script>

<style scoped>
.conflict-explain-box {
  background: #fffbeb;
  border: 1px solid #f59e0b;
  border-inline-start: 4px solid #b45309;
  border-radius: 12px;
  padding: 12px 16px;
  color: #451a03;
  font-size: 0.84rem;
  line-height: 1.75;
}
.conflict-explain-title { font-weight: 800; color: #92400e; font-size: 0.88rem; }
.conflict-explain-list { margin: 0; }
.conflict-explain-list li { margin-bottom: 4px; font-weight: 500; }
.conflict-explain-hint { color: #78350f; padding-top: 8px; border-top: 1px dashed rgba(180, 83, 9, 0.35); }
.conflict-actions-row { border-top: 1px dashed rgba(180, 83, 9, 0.3); }
.relax-diff-switch :deep(.v-label) { font-size: 0.8rem; font-weight: 700; opacity: 1; color: #78350f; }
:global(.v-theme--dark) .relax-diff-switch :deep(.v-label) { color: #fde68a; }

.trace-card {
  background: rgb(var(--v-theme-surface));
  border: 1px solid rgba(var(--v-theme-on-surface), 0.12);
  border-radius: 12px;
  overflow: hidden;
}
.trace-card-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 10px 14px;
  font-size: 0.83rem;
  font-weight: 700;
  background: rgba(var(--v-theme-on-surface), 0.035);
  border-bottom: 1px solid rgba(var(--v-theme-on-surface), 0.09);
}
.trace-card-meta {
  font-size: 0.76rem;
  font-weight: 600;
  color: rgba(var(--v-theme-on-surface), 0.65);
}
.unfulfilled-grid {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
.unfulfilled-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 5px 10px;
  border-radius: 8px;
  background: #fef2f2;
  border: 1px solid #fecaca;
  color: #7f1d1d;
  font-size: 0.78rem;
}
.unfulfilled-dim { opacity: 0.8; }
.unfulfilled-miss { color: #b91c1c; font-weight: 700; }

.trace-table-wrap { overflow-x: auto; }
.trace-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.8rem;
}
.trace-table th {
  text-align: start;
  padding: 8px 12px;
  font-weight: 700;
  font-size: 0.76rem;
  color: rgba(var(--v-theme-on-surface), 0.7);
  background: rgba(var(--v-theme-on-surface), 0.02);
  border-bottom: 1px solid rgba(var(--v-theme-on-surface), 0.09);
}
.trace-table td {
  padding: 9px 12px;
  vertical-align: top;
  border-bottom: 1px solid rgba(var(--v-theme-on-surface), 0.07);
}
.trace-table tr:last-child td { border-bottom: none; }
.trace-table tr.is-short td { background: rgba(220, 38, 38, 0.045); }
.unit-name-cell { min-width: 185px; }
.cell-chips { display: flex; flex-wrap: wrap; gap: 4px; }
.trace-chip {
  display: inline-block;
  padding: 2px 7px;
  border-radius: 6px;
  font-size: 0.73rem;
  font-weight: 600;
  background: rgba(var(--v-theme-on-surface), 0.06);
  color: rgba(var(--v-theme-on-surface), 0.85);
}
.trace-chip.is-picked {
  background: #ecfdf5;
  border: 1px solid #a7f3d0;
  color: #065f46;
}

:global(.v-theme--dark) .conflict-explain-box { background: rgba(180, 83, 9, 0.16); border-color: #d97706; color: #fef3c7; }
:global(.v-theme--dark) .conflict-explain-title { color: #fcd34d; }
:global(.v-theme--dark) .conflict-explain-hint { color: #fde68a; border-top-color: rgba(251, 191, 36, 0.35); }
:global(.v-theme--dark) .unfulfilled-pill { background: rgba(185, 28, 28, 0.18); border-color: rgba(248, 113, 113, 0.45); color: #fecaca; }
:global(.v-theme--dark) .unfulfilled-miss { color: #fca5a5; }
:global(.v-theme--dark) .trace-chip.is-picked { background: rgba(5, 150, 105, 0.2); border-color: rgba(52, 211, 153, 0.4); color: #a7f3d0; }
</style>
