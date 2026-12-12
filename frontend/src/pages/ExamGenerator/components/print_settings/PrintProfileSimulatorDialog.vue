<template>
  <CustomDialog
    :model-value="modelValue"
    width="560"
    title="محاكاة توزيع المظاريف"
    :subTitle="profile ? `الملف: ${profile.name}` : ''"
    @update:model-value="$emit('update:modelValue', $event)"
  >
    <div v-if="profile" class="px-6 py-4">
      <v-row class="mb-3">
        <custom-text-field
          v-model="studentsCount"
          type="number"
          cols="12"
          label="عدد طلاب المركز التجريبي"
          icon="account-group-outline"
          :clearable="false"
          hide-details
          min="1"
          max="5000"
        />
      </v-row>

      <div class="d-flex flex-wrap gap-2 mb-5">
        <v-chip
          v-for="preset in [85, 230, 450, 780]"
          :key="preset"
          size="small"
          :color="Number(studentsCount) === preset ? 'primary' : 'secondary'"
          :variant="Number(studentsCount) === preset ? 'flat' : 'tonal'"
          class="cursor-pointer font-weight-bold"
          @click="studentsCount = preset"
        >
          {{ preset }} طالب
        </v-chip>
      </div>

      <!-- Summary Counters -->
      <div class="sim-summary-grid mb-5">
        <div class="sim-stat-box">
          <div class="text-h6 font-weight-black text-primary">{{ chunks.length }}</div>
          <div class="text-caption text-medium-emphasis">عدد المظاريف</div>
        </div>
        <div class="sim-stat-box">
          <div class="text-h6 font-weight-black text-success">{{ totalSheets }}</div>
          <div class="text-caption text-medium-emphasis">إجمالي الأوراق</div>
        </div>
        <div class="sim-stat-box">
          <div class="text-h6 font-weight-black text-warning">+{{ totalReserve }}</div>
          <div class="text-caption text-medium-emphasis">أوراق الاحتياط</div>
        </div>
      </div>

      <!-- Clean Envelope Table -->
      <div class="sim-envelopes-list rounded-xl overflow-hidden mb-4">
        <div
          v-for="(chunk, idx) in chunks.slice(0, 8)"
          :key="idx"
          class="sim-envelope-row d-flex align-center justify-space-between px-4 py-3"
        >
          <span class="font-weight-bold text-body-2">مظروف رقم {{ idx + 1 }}</span>
          <div class="d-flex align-center gap-2">
            <v-chip size="x-small" color="primary" variant="tonal" class="font-weight-bold">
              {{ chunk.students }} أساسي
            </v-chip>
            <v-chip v-if="chunk.reserve > 0" size="x-small" color="warning" variant="tonal" class="font-weight-bold">
              +{{ chunk.reserve }} احتياط
            </v-chip>
          </div>
        </div>
        <div v-if="chunks.length > 8" class="text-center text-caption text-medium-emphasis py-2">
          + {{ chunks.length - 8 }} مظاريف إضافية بنفس التوزيع
        </div>
      </div>

      <v-alert type="info" variant="tonal" density="compact" class="rounded-xl text-caption">
        {{ boundaryHint }}
      </v-alert>
    </div>

    <template #actions>
      <custom-btn
        type="ok"
        label="إغلاق"
        variant="tonal"
        color="secondary"
        :click="() => $emit('update:modelValue', false)"
      />
    </template>
  </CustomDialog>
</template>

<script>
export default {
  name: 'PrintProfileSimulatorDialog',
  props: {
    modelValue: {
      type: Boolean,
      default: false,
    },
    profile: {
      type: Object,
      default: null,
    },
  },
  emits: ['update:modelValue'],
  data() {
    return {
      studentsCount: 230,
    }
  },
  computed: {
    chunks() {
      const p = this.profile || {}
      const total = Math.max(1, Number(this.studentsCount) || 0)
      let cap = Math.max(1, Number(p.envelope_capacity) || 110)
      const resVal = Math.max(0, Number(p.reserve_value) || 0)
      if (
        p.reserve_counted_inside_capacity &&
        p.reserve_mode === 'fixed_per_envelope' &&
        resVal < cap
      ) {
        cap = Math.max(1, cap - resVal)
      }
      let sizes = []
      if (total <= cap) {
        sizes = [total]
      } else if (p.remainder_policy === 'balanced_split') {
        const k = Math.ceil(total / cap)
        const base = Math.floor(total / k)
        const extra = total % k
        for (let i = 0; i < k; i++) sizes.push(base + (i < extra ? 1 : 0))
      } else {
        let rem = total
        while (rem > 0) {
          sizes.push(Math.min(cap, rem))
          rem -= cap
        }
        if (
          p.remainder_policy === 'merge_if_small' &&
          sizes.length >= 2 &&
          sizes[sizes.length - 1] <= Math.max(0, Number(p.remainder_merge_threshold) || 0)
        ) {
          sizes[sizes.length - 2] += sizes.pop()
        }
      }

      return sizes.map((students, idx) => {
        const isLast = idx === sizes.length - 1
        let reserve = 0
        if (p.reserve_mode === 'fixed_per_envelope') reserve = resVal
        else if (p.reserve_mode === 'percent_per_envelope') {
          reserve = resVal > 0 ? Math.max(1, Math.ceil((students * resVal) / 100)) : 0
        } else if (p.reserve_mode === 'fixed_per_center') reserve = isLast ? resVal : 0
        return { students, reserve }
      })
    },
    totalReserve() {
      return this.chunks.reduce((sum, c) => sum + c.reserve, 0)
    },
    totalSheets() {
      return this.chunks.reduce((sum, c) => sum + c.students + c.reserve, 0)
    },
    boundaryHint() {
      const map = {
        pause_at_each_center: 'تتوقف الطباعة تلقائياً عند نهاية المركز وتظهر نافذة تأكيد قبل المركز التالي.',
        pause_at_each_envelope: 'تتوقف الطباعة تلقائياً عند نهاية كل مظروف للتغليف والمراجعة.',
        pause_at_each_directorate: 'تتوقف الطباعة عند نهاية كل مكتب مديرية.',
        continuous_with_separator: 'طباعة متتالية مع إدراج ورقة فاصلة واضحة بين المراكز.',
      }
      return map[this.profile?.center_boundary_mode] || ''
    },
  },
}
</script>

<style scoped>
.sim-summary-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 12px;
}

.sim-stat-box {
  text-align: center;
  padding: 12px 8px;
  border-radius: 12px;
  border: 1px solid rgba(var(--v-border-color), 0.16);
  background: rgba(var(--v-theme-on-surface), 0.02);
}

.sim-envelopes-list {
  border: 1px solid rgba(var(--v-border-color), 0.14);
}

.sim-envelope-row + .sim-envelope-row {
  border-top: 1px solid rgba(var(--v-border-color), 0.1);
}

.gap-2 {
  gap: 8px;
}
</style>
