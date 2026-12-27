<template>
  <custom-dialog
    :model-value="modelValue"
    width="980"
    height="auto"
    title="تقرير عجز الأسئلة المعتمدة"
    subTitle="تحليل مطابقة رصيد بنك الأسئلة مع متطلبات مصفوفة المواصفات"
    :showClose="true"
    @update:model-value="$emit('update:modelValue', $event)"
  >
    <div class="shortage-report-body pa-3">
      <!-- 1. Executive Summary KPI Strip -->
      <div class="shortage-kpi-grid mb-4">
        <div class="shortage-kpi-card">
          <div class="shortage-kpi-head">
            <span class="shortage-kpi-label">إجمالي المطلوب</span>
            <v-icon size="18" color="primary">mdi-clipboard-list-outline</v-icon>
          </div>
          <div class="shortage-kpi-value font-mono text-high-emphasis">
            {{ totalRequired }} <span class="shortage-kpi-unit">سؤال</span>
          </div>
        </div>

        <div class="shortage-kpi-card is-success">
          <div class="shortage-kpi-head">
            <span class="shortage-kpi-label">المتوفر المعتمد</span>
            <v-icon size="18" color="success">mdi-check-decagram-outline</v-icon>
          </div>
          <div class="shortage-kpi-value font-mono text-success">
            {{ totalAvailable }} <span class="shortage-kpi-unit">سؤال</span>
          </div>
        </div>

        <div class="shortage-kpi-card is-error">
          <div class="shortage-kpi-head">
            <span class="shortage-kpi-label">إجمالي العجز</span>
            <v-icon size="18" color="error">mdi-alert-circle-outline</v-icon>
          </div>
          <div class="shortage-kpi-value font-mono text-error">
            {{ totalMissing > 0 ? `-${totalMissing}` : 0 }} <span class="shortage-kpi-unit">سؤال</span>
          </div>
        </div>

        <div class="shortage-kpi-card">
          <div class="shortage-kpi-head">
            <span class="shortage-kpi-label">نسبة التغطية</span>
            <v-icon size="18" :color="coverageColor">mdi-chart-donut</v-icon>
          </div>
          <div class="shortage-kpi-value font-mono" :class="`text-${coverageColor}`">
            {{ coveragePercent }}%
          </div>
          <v-progress-linear
            :model-value="coveragePercent"
            :color="coverageColor"
            bg-color="grey-lighten-2"
            bg-opacity="0.7"
            height="5"
            rounded
            class="mt-2"
          />
        </div>
      </div>

      <!-- 2. Detailed Shortage Table (Core CustomDataTable) -->
      <div class="shortage-section-card mb-4">
        <div class="shortage-section-head">
          <div class="d-flex align-center gap-2">
            <v-icon size="18" color="primary">mdi-table-alert</v-icon>
            <span class="text-subtitle-2 font-weight-bold text-high-emphasis">
              تفاصيل العجز حسب معايير المصفوفة
            </span>
          </div>
          <v-chip
            size="x-small"
            :color="deficitCriteriaCount > 0 ? 'error' : 'warning'"
            variant="tonal"
            label
            class="font-weight-medium"
          >
            <template v-if="deficitCriteriaCount > 0">
              {{ deficitCriteriaCount }} {{ deficitCriteriaCount === 1 ? 'معيار بعجز' : 'معايير بعجز' }}
            </template>
            <template v-else-if="feasibilityConflicts.length">
              تعارض تقاطع الشروط
            </template>
            <template v-else>0 معايير بعجز</template>
          </v-chip>
        </div>

        <div class="shortage-dt">
          <custom-data-table
            :headers="tableHeaders"
            :items="shortageRows"
            :pagination="false"
            :showTop="false"
            :showSelect="false"
            :actions="false"
            :numbering="true"
            :hasFilter="false"
            :search="false"
            :log="false"
            :restore="false"
            :refresh="false"
            :ExportToExcel="false"
            :rowClass="getRowClass"
          >
            <template v-slot:item-slot="{ item, key }">
              <template v-if="key === 'criterion'">
                <div class="d-flex align-center gap-2 py-1">
                  <v-avatar size="28" :color="item.iconColor" variant="tonal" class="rounded-lg flex-shrink-0">
                    <v-icon size="15">{{ item.icon }}</v-icon>
                  </v-avatar>
                  <div class="d-flex flex-column">
                    <span :class="item.isTotal ? 'font-weight-black text-error' : 'font-weight-bold text-high-emphasis'" class="text-body-2">
                      {{ item.criterion }}
                    </span>
                    <span v-if="item.category" class="text-caption text-medium-emphasis">{{ item.category }}</span>
                  </div>
                </div>
              </template>

              <template v-else-if="key === 'required'">
                <span class="font-mono font-weight-bold text-high-emphasis">{{ item.required }}</span>
              </template>

              <template v-else-if="key === 'available'">
                <v-chip size="x-small" color="success" variant="tonal" label class="font-mono font-weight-medium px-2">
                  {{ item.available }}
                </v-chip>
              </template>

              <template v-else-if="key === 'missing'">
                <v-chip size="x-small" color="error" variant="tonal" label class="font-mono font-weight-medium px-2">
                  -{{ item.missing }}
                </v-chip>
              </template>

              <template v-else-if="key === 'coverage'">
                <div class="d-flex align-center justify-center gap-2" style="min-width: 112px;">
                  <div class="shortage-cov-track">
                    <div
                      class="shortage-cov-fill"
                      :class="item.coverage >= 70 ? 'bg-warning' : 'bg-error'"
                      :style="{ width: `${item.coverage}%` }"
                    />
                  </div>
                  <span class="font-mono text-caption font-weight-bold text-medium-emphasis" style="min-width: 32px;">
                    {{ item.coverage }}%
                  </span>
                </div>
              </template>
            </template>
          </custom-data-table>
        </div>
      </div>

      <!-- 3. Multi-dimensional Feasibility Conflicts + Exact Unit Matrix -->
      <FeasibilityBreakdownPanel
        v-if="feasibilityConflicts.length || feasibilityTrace"
        :conflicts="feasibilityConflicts"
        :trace="feasibilityTrace"
        :total-required="totalRequired"
        :relax-difficulty="relaxDifficulty"
        :adjusting="adjusting"
        class="mb-4"
        @update:relax-difficulty="$emit('update:relaxDifficulty', $event)"
        @auto-adjust="$emit('autoAdjust')"
      />

      <!-- 4. Official Governance Notice -->
      <div class="shortage-governance-note">
        <v-avatar size="34" color="error" variant="tonal" class="rounded-lg flex-shrink-0">
          <v-icon size="18">mdi-shield-alert-outline</v-icon>
        </v-avatar>
        <div class="text-body-2 text-high-emphasis" style="line-height: 1.6;">
          <strong class="text-error">تنبيه الحوكمة الامتحانية:</strong>
          لا يمكن متابعة توليد النماذج في حال وجود عجز في رصيد الأسئلة المعتمدة. يرجى تعديل أوزان المصفوفة بما يتناسب مع الرصيد المتاح أو إضافة واعتماد الأسئلة المطلوبة في بنك الأسئلة.
        </div>
      </div>
    </div>

    <template #actions>
      <div class="d-flex align-center justify-space-between w-100 flex-wrap gap-2">
        <custom-btn
          type="show"
          label="إغلاق"
          icon="mdi-close"
          color="secondary"
          variant="outlined"
          class="font-weight-bold px-5"
          :click="() => { $emit('update:modelValue', false) }"
        />
        <div class="d-flex align-center gap-2 flex-wrap">
          <custom-btn
            type="show"
            label="تعديل نسب المصفوفة"
            icon="mdi-tune-variant"
            color="primary"
            variant="tonal"
            class="font-weight-bold px-5"
            :click="() => { $emit('goToMatrix') }"
          />
          <custom-btn
            type="add"
            label="إضافة أسئلة للبنك"
            icon="mdi-plus-circle-outline"
            color="primary"
            variant="flat"
            class="font-weight-bold px-5"
            :click="() => { $emit('goToAddQuestion') }"
          />
        </div>
      </div>
    </template>
  </custom-dialog>
</template>

<script setup>
import { computed } from 'vue'
import FeasibilityBreakdownPanel from './FeasibilityBreakdownPanel.vue'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  shortageReport: { type: Object, default: () => ({}) },
  relaxDifficulty: { type: Boolean, default: false },
  adjusting: { type: Boolean, default: false },
})

defineEmits(['update:modelValue', 'goToMatrix', 'goToAddQuestion', 'update:relaxDifficulty', 'autoAdjust'])

const tableHeaders = [
  { title: 'المعيار المطلوب', key: 'criterion', sortable: false },
  { title: 'المطلوب', key: 'required', align: 'center', width: '95px', sortable: false },
  { title: 'المتوفر', key: 'available', align: 'center', width: '95px', sortable: false },
  { title: 'العجز', key: 'missing', align: 'center', width: '95px', sortable: false },
  { title: 'التغطية', key: 'coverage', align: 'center', width: '145px', sortable: false },
]

const TYPE_META = {
  single_choice: { label: 'اختيار من متعدد (فردي)', icon: 'mdi-radiobox-marked', color: 'primary' },
  mcq: { label: 'اختيار من متعدد (MCQ)', icon: 'mdi-radiobox-marked', color: 'primary' },
  multiple_choice: { label: 'اختيار من متعدد (أكثر من إجابة)', icon: 'mdi-checkbox-multiple-marked-outline', color: 'indigo' },
  true_false: { label: 'صح وخطأ (True / False)', icon: 'mdi-check-circle-outline', color: 'teal' },
  tf: { label: 'صح وخطأ (True / False)', icon: 'mdi-check-circle-outline', color: 'teal' },
  essay: { label: 'أسئلة مقالية', icon: 'mdi-text-box-outline', color: 'deep-purple' },
  fill_blanks: { label: 'إكمال الفراغ', icon: 'mdi-form-textbox', color: 'cyan' },
}

const DIFF_SPECS = [
  { key: 'easy', label: 'مستوى سهل', icon: 'mdi-speedometer-slow', color: 'success' },
  { key: 'medium', label: 'مستوى متوسط', icon: 'mdi-speedometer-medium', color: 'warning' },
  { key: 'hard', label: 'مستوى صعب', icon: 'mdi-speedometer', color: 'error' },
]

const calcCoverage = (req, avail) => {
  const r = Number(req) || 0
  return r <= 0 ? 100 : Math.min(100, Math.round(((Number(avail) || 0) / r) * 100))
}

const totalRequired = computed(() => Number(props.shortageReport?.totalRequired) || 0)
const totalAvailable = computed(() => Number(props.shortageReport?.totalAvailable) || 0)
const criteriaMissingMax = computed(() => {
  const r = props.shortageReport || {}
  const tSum = Object.values(r.typesBreakdown || {}).reduce((s, t) => s + (Number(t?.missing) || 0), 0)
  const dSum = ['easy', 'medium', 'hard'].reduce((s, k) => s + (Number(r[k]?.missing) || 0), 0)
  const gMax = (Array.isArray(r.groupsShortage) ? r.groupsShortage : []).reduce((mx, g) => {
    const gm = ['easy', 'medium', 'hard'].reduce((s, k) => s + (Number(g?.[k]?.missing) || 0), 0)
    return Math.max(mx, gm)
  }, 0)
  return Math.max(tSum, dSum, gMax)
})
const totalMissing = computed(() => Math.max(Number(props.shortageReport?.totalMissing) || 0, criteriaMissingMax.value))
const coveragePercent = computed(() => {
  const r = props.shortageReport || {}
  if (typeof r.coveragePercent === 'number' && Number.isFinite(r.coveragePercent)) {
    return Math.max(0, Math.min(100, Math.round(r.coveragePercent)))
  }
  const req = totalRequired.value
  if (req <= 0) return 100
  return Math.max(0, Math.min(100, Math.round((Math.max(0, req - totalMissing.value) / req) * 100)))
})
const coverageColor = computed(() => (coveragePercent.value >= 90 ? 'success' : coveragePercent.value >= 50 ? 'warning' : 'error'))

const buildRow = (id, criterion, category, icon, iconColor, entry, isTotal = false) => ({
  id, criterion, category, icon, iconColor, isTotal,
  required: Number(entry.required) || 0,
  available: Number(entry.available) || 0,
  missing: Number(entry.missing) || 0,
  coverage: calcCoverage(entry.required, entry.available),
})

const shortageRows = computed(() => {
  const r = props.shortageReport || {}
  const rows = []
  let idx = 1

  const breakdown = r.typesBreakdown && Object.keys(r.typesBreakdown).length > 0 ? r.typesBreakdown : null
  if (breakdown) {
    Object.entries(breakdown).forEach(([tKey, info]) => {
      if (info && Number(info.missing) > 0) {
        const meta = TYPE_META[tKey] || { label: info.name || tKey, icon: 'mdi-help-circle-outline', color: 'primary' }
        rows.push(buildRow(`type-${idx++}`, info.name || meta.label, 'نوع السؤال', meta.icon, meta.color, info))
      }
    })
  } else {
    ['mcq', 'tf'].forEach((k) => {
      if (r[k] && Number(r[k].missing) > 0) {
        rows.push(buildRow(`type-${idx++}`, TYPE_META[k].label, 'نوع السؤال', TYPE_META[k].icon, TYPE_META[k].color, r[k]))
      }
    })
  }

  DIFF_SPECS.forEach((d) => {
    if (r[d.key] && Number(r[d.key].missing) > 0) {
      rows.push(buildRow(`diff-${idx++}`, d.label, 'مستوى الصعوبة', d.icon, d.color, r[d.key]))
    }
  })

  if (Array.isArray(r.groupsShortage)) {
    r.groupsShortage.forEach((grp, gIdx) => {
      const gName = grp.name || `المجموعة ${gIdx + 1}`
      DIFF_SPECS.forEach((d) => {
        if (grp[d.key] && Number(grp[d.key].missing) > 0) {
          rows.push(buildRow(`grp-${gIdx}-${d.key}`, `${gName} — ${d.label}`, 'توزيع المجموعات المتقدمة', 'mdi-layers-triple-outline', d.color, grp[d.key]))
        }
      })
    })
  }

  if (totalMissing.value > 0) {
    const isCountShortage = totalAvailable.value < totalRequired.value
    const summaryRow = buildRow(
      'total-summary',
      isCountShortage ? 'إجمالي العجز العام للأسئلة' : 'عجز ناتج عن تقاطع الشروط',
      isCountShortage ? 'ملخص رصيد المادة المختارة' : `إجمالي المتاح (${totalAvailable.value}) كافٍ لكن القيود المطلوبة غير متوفرة معاً`,
      'mdi-sigma',
      isCountShortage ? 'error' : 'warning',
      { required: totalRequired.value, available: totalAvailable.value, missing: totalMissing.value },
      true
    )
    if (!isCountShortage) summaryRow.coverage = coveragePercent.value
    rows.push(summaryRow)
  }

  return rows
})

const deficitCriteriaCount = computed(() => shortageRows.value.filter(row => !row.isTotal).length)
const feasibilityConflicts = computed(() => {
  const f = props.shortageReport?.feasibility
  if (!f || f.feasible !== false || !Array.isArray(f.conflicts)) return []
  return f.conflicts
})
const feasibilityTrace = computed(() => {
  const f = props.shortageReport?.feasibility
  return f && f.feasible === false && f.trace ? f.trace : null
})
const getRowClass = (item) => (item?.isTotal ? 'shortage-total-row' : '')
</script>

<style scoped>
.shortage-kpi-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
}
.shortage-kpi-card {
  background: rgb(var(--v-theme-surface));
  border: 1px solid rgba(var(--v-theme-on-surface), 0.09);
  border-radius: 14px;
  padding: 12px 14px;
  box-shadow: 0 4px 14px -4px rgba(15, 23, 42, 0.06);
}
.shortage-kpi-card.is-success {
  border-color: rgba(var(--v-theme-success), 0.24);
  background: linear-gradient(180deg, rgba(var(--v-theme-success), 0.04) 0%, rgb(var(--v-theme-surface)) 100%);
}
.shortage-kpi-card.is-error {
  border-color: rgba(var(--v-theme-error), 0.28);
  background: linear-gradient(180deg, rgba(var(--v-theme-error), 0.05) 0%, rgb(var(--v-theme-surface)) 100%);
}
.shortage-kpi-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 6px;
}
.shortage-kpi-label {
  font-size: 0.76rem;
  font-weight: 700;
  color: rgba(var(--v-theme-on-surface), 0.65);
}
.shortage-kpi-value {
  font-size: 1.35rem;
  font-weight: 900;
  line-height: 1.2;
}
.shortage-kpi-unit {
  font-size: 0.74rem;
  font-weight: 600;
  color: rgba(var(--v-theme-on-surface), 0.55);
  margin-inline-start: 3px;
}
.shortage-section-card {
  background: rgb(var(--v-theme-surface));
  border: 1px solid rgba(var(--v-theme-on-surface), 0.1);
  border-radius: 16px;
  overflow: hidden;
  box-shadow: 0 4px 16px -4px rgba(15, 23, 42, 0.07);
}
.shortage-section-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px 16px;
  background: rgba(var(--v-theme-primary), 0.03);
  border-bottom: 1px solid rgba(var(--v-theme-on-surface), 0.08);
}
.shortage-dt :deep(.custom-data-table-toolbar) {
  display: none !important;
}
.shortage-dt :deep(.v-card.mb-10) {
  margin-bottom: 0 !important;
  border: none !important;
  border-radius: 0 !important;
}
.shortage-dt :deep(.shortage-total-row) {
  background: rgba(var(--v-theme-error), 0.06) !important;
}
.shortage-cov-track {
  width: 64px;
  height: 6px;
  flex: 0 0 64px;
  border-radius: 999px;
  background: rgba(var(--v-theme-on-surface), 0.12);
  overflow: hidden;
}
.shortage-cov-fill {
  height: 100%;
  border-radius: 999px;
  transition: width 0.25s ease;
}
.shortage-governance-note {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  padding: 12px 16px;
  border-radius: 14px;
  background: rgba(var(--v-theme-error), 0.045);
  border: 1px solid rgba(var(--v-theme-error), 0.2);
  border-inline-start: 4px solid rgb(var(--v-theme-error));
}
@media (max-width: 720px) {
  .shortage-kpi-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
