<template>
  <custom-dialog
    :model-value="modelValue"
    :title="`توزيع درجات النظام — ${marksSystem?.name || ''}`"
    width="1020"
    height="auto"
    :showClose="true"
    @update:model-value="$emit('update:modelValue', $event)"
  >
    <div class="pa-2">
      <!-- Live Distribution Metrics Strip -->
      <div class="dist-hint-bar pa-3 px-4 rounded-xl mb-3 d-flex align-center justify-space-between flex-wrap gap-3">
        <div class="d-flex align-center gap-2 text-caption text-medium-emphasis flex-grow-1">
          <v-icon size="18" color="primary">mdi-information-outline</v-icon>
          <span>{{ hintText }}</span>
        </div>

        <div class="d-flex align-center gap-2 flex-wrap">
          <v-chip
            size="small"
            variant="tonal"
            class="font-weight-medium"
            :color="rows.length === targetCount ? 'success' : 'warning'"
          >
            عدد البنود: {{ rows.length }} / {{ targetCount }}
          </v-chip>
          <v-chip
            size="small"
            variant="tonal"
            class="font-weight-medium"
            :color="totalGrade === targetMax ? 'success' : (totalGrade > targetMax ? 'error' : 'warning')"
          >
            الدرجة الكبرى: {{ totalGrade }} / {{ targetMax }}
          </v-chip>
          <v-chip
            v-if="targetMin > 0"
            size="small"
            variant="tonal"
            class="font-weight-medium"
            :color="totalFailGrade === targetMin ? 'success' : (totalFailGrade > targetMin ? 'error' : 'warning')"
          >
            الدرجة الصغرى: {{ totalFailGrade }} / {{ targetMin }}
          </v-chip>
        </div>
      </div>

      <custom-data-table-with-save
        ref="distTable"
        v-bind="{
          headers: tableHeaders,
          getData: loadPlans,
          items: rows,
          top: false,
        }"
        :customLoading="loading || saving"
        :canAdd="canAddRow"
        :canRemove="true"
        :click="savePlans"
      >
        <template #item="{ item, key }">
          <template v-if="key === 'fk_type_of_grade'">
            <auto-list
              v-model="item.fk_type_of_grade"
              name="SchoolTypeOfGrade"
              :add="false"
              cols="12"
              :rules="[typeRule(item)]"
              hide-details="auto"
              style="min-width: 220px"
            />
          </template>

          <template v-else-if="key === 'grade'">
            <custom-text-field
              v-model.number="item.grade"
              type="number"
              min="1"
              max="500"
              step="1"
              :max-length="3"
              cols="12"
              :clearable="false"
              :rules="[gradeRule]"
              hide-details="auto"
              style="min-width: 140px"
            />
          </template>

          <template v-else-if="key === 'fail_grade'">
            <custom-text-field
              v-model.number="item.fail_grade"
              type="number"
              min="0"
              max="500"
              step="1"
              :max-length="3"
              cols="12"
              :clearable="false"
              :rules="[failGradeRule(item)]"
              hide-details="auto"
              style="min-width: 140px"
            />
          </template>

          <template v-else-if="key === 'code'">
            <custom-text-field
              v-model="item.code"
              :max-length="20"
              :counter="20"
              :rules="[$max_length(20), codeRule()]"
              cols="12"
              hide-details="auto"
              style="min-width: 130px"
            />
          </template>

          <template v-else-if="key === 'order'">
            <custom-text-field
              v-model="item.order"
              type="text"
              inputmode="numeric"
              :max-length="4"
              :rules="[orderIntRule]"
              cols="12"
              hide-details="auto"
              style="min-width: 90px"
            />
          </template>
        </template>
      </custom-data-table-with-save>
    </div>
  </custom-dialog>
</template>

<script>
import { codeFormatRule, strictIntRangeRule } from '@/utils/screenFieldLimits'

const orderIntRule = strictIntRangeRule({ min: 0, max: 9999, required: false })

export default {
  name: 'MarksDistributionDialog',
  props: {
    modelValue: { type: Boolean, default: false },
    marksSystem: { type: Object, default: null },
  },
  emits: ['update:modelValue', 'saved'],
  data() {
    return {
      rows: [],
      loading: false,
      saving: false,
      orderIntRule,
    }
  },
  computed: {
    targetCount() {
      const n = Number(this.marksSystem?.num_number)
      return !isNaN(n) && n > 0 ? n : 1
    },
    targetMax() {
      const n = Number(this.marksSystem?.max_grade)
      return !isNaN(n) && n > 0 ? n : 100
    },
    targetMin() {
      const n = Number(this.marksSystem?.min_grade)
      return !isNaN(n) && n > 0 ? n : 0
    },
    totalGrade() {
      return this.rows.reduce((sum, r) => sum + (Number(r.grade) || 0), 0)
    },
    totalFailGrade() {
      return this.rows.reduce((sum, r) => sum + (Number(r.fail_grade) || 0), 0)
    },
    canAddRow() {
      return this.rows.length < this.targetCount
    },
    hintText() {
      if (this.targetMin > 0) {
        return `يجب توزيع النهاية العظمى (${this.targetMax}) على (${this.targetCount}) بنود بحيث يساوي مجموع الدرجات الكبرى (${this.targetMax}) ومجموع الدرجات الصغرى (${this.targetMin}).`
      }
      return `يجب توزيع النهاية العظمى (${this.targetMax}) على (${this.targetCount}) بنود بحيث يساوي مجموع الدرجات الكبرى (${this.targetMax}).`
    },
    tableHeaders() {
      return [
        {
          title: 'نوع الدرجة',
          key: 'fk_type_of_grade',
          minWidth: '220px',
          field: { name: 'fk_type_of_grade', type: 'ForeignKey', null: false, name_list: 'SchoolTypeOfGrade' },
        },
        {
          title: 'الدرجة الكبرى',
          key: 'grade',
          minWidth: '140px',
          field: { name: 'grade', type: 'PositiveSmallIntegerField', null: false },
        },
        {
          title: 'الدرجة الصغرى',
          key: 'fail_grade',
          minWidth: '140px',
          field: { name: 'fail_grade', type: 'PositiveSmallIntegerField', min_value: 0 },
        },
        {
          title: 'الرمز',
          key: 'code',
          minWidth: '130px',
          field: { name: 'code', type: 'CharField' },
        },
        {
          title: 'الترتيب',
          key: 'order',
          minWidth: '90px',
          field: { name: 'order', type: 'CharField' },
        },
      ]
    },
  },
  watch: {
    modelValue(open) {
      if (open && this.marksSystem?.id) {
        this.loadPlans()
      } else if (!open) {
        this.rows = []
      }
    },
  },
  methods: {
    resolveTypeId(val) {
      return val && typeof val === 'object' ? val.id : val
    },
    typeRule(_item) {
      return (v) => {
        const id = this.resolveTypeId(v)
        if (!id) return 'هذا الحقل مطلوب'
        const dup = this.rows.filter((r) => this.resolveTypeId(r.fk_type_of_grade) == id).length > 1
        return dup ? 'لا يمكن تكرار نوع الدرجة' : true
      }
    },
    gradeRule(v) {
      if (v === null || v === undefined || v === '' || isNaN(Number(v))) return 'هذا الحقل مطلوب'
      if (!Number.isInteger(Number(v))) return 'يجب إدخال عدد صحيح بدون كسور'
      if (Number(v) <= 0 || Number(v) > 500) return 'يجب أن تكون بين 1 و 500'
      if (this.totalGrade > this.targetMax) return `تجاوز الحد الأقصى (${this.targetMax})`
      return true
    },
    failGradeRule(item) {
      return (v) => {
        if (v === null || v === undefined || v === '') return true
        const val = Number(v)
        if (isNaN(val) || !Number.isInteger(val) || val < 0) return 'يجب أن تكون عدداً صحيحاً 0 أو أكبر'
        if (val > Number(item.grade || 0)) return 'لا يمكن أن تتجاوز الكبرى'
        if (this.targetMin === 0 && val > 0) return 'يجب أن تكون صفراً لأن صغرى النظام 0'
        if (this.targetMin > 0 && this.totalFailGrade > this.targetMin) return `تجاوز الصغرى (${this.targetMin})`
        return true
      }
    },
    codeRule() {
      return (v) => {
        if (!v || !String(v).trim()) return true
        const fmt = codeFormatRule(v)
        if (fmt !== true) return fmt
        const key = String(v).trim().toLowerCase()
        const dup = this.rows.filter((r) => String(r.code || '').trim().toLowerCase() === key).length > 1
        return dup ? 'رمز البند مكرر داخل نفس النظام' : true
      }
    },
    async loadPlans() {
      if (!this.marksSystem?.id) {
        this.rows = []
        return
      }
      this.loading = true
      try {
        const res = await this.$axios.get('api/academic/school-marks-distribution-plans/', {
          params: { fk_marks_system: this.marksSystem.id, hasPagination: false },
        })
        const raw = res.data?.data ?? res.data?.results ?? res.data ?? []
        this.rows = Array.isArray(raw) ? raw.map((r) => ({ ...r })) : []
      } catch (err) {
        console.error('Failed to load distribution plans:', err)
        this.rows = []
      } finally {
        this.loading = false
      }
    },
    async savePlans() {
      if (!this.marksSystem?.id) return
      if (this.rows.length !== this.targetCount) {
        this.$alert('errorData', {
          message: `عدد البنود يجب أن يساوي (${this.targetCount})، العدد الحالي (${this.rows.length}).`,
        })
        return
      }
      if (this.rows.some((r) => !this.resolveTypeId(r.fk_type_of_grade) || Number(r.grade) <= 0)) {
        this.$refs.distTable?.$refs?.form?.validate?.()
        this.$alert('errorData', { message: 'يرجى استكمال نوع الدرجة والدرجة الكبرى لكل صف.' })
        return
      }
      const typeIds = this.rows.map((r) => this.resolveTypeId(r.fk_type_of_grade))
      if (new Set(typeIds).size !== typeIds.length) {
        this.$alert('errorData', { message: 'لا يمكن تكرار نفس نوع الدرجة في أكثر من صف.' })
        return
      }
      if (this.rows.some((r) => !Number.isInteger(Number(r.grade)) || !Number.isInteger(Number(r.fail_grade || 0)))) {
        this.$alert('errorData', { message: 'الدرجات الكبرى والصغرى يجب أن تكون أعداداً صحيحة بدون كسور.' })
        return
      }
      const normCodes = this.rows.map((r) => String(r.code || '').trim().toLowerCase()).filter(Boolean)
      if (new Set(normCodes).size !== normCodes.length) {
        this.$alert('errorData', { message: 'لا يمكن تكرار رمز البند داخل نفس نظام الدرجات.' })
        return
      }
      if (this.rows.some((r) => Number(r.fail_grade || 0) > Number(r.grade || 0))) {
        this.$alert('errorData', { message: 'الدرجة الصغرى لأحد البنود تتجاوز درجته الكبرى.' })
        return
      }
      if (this.totalGrade !== this.targetMax) {
        this.$alert('errorData', {
          message: `مجموع الدرجات الكبرى (${this.totalGrade}) يجب أن يساوي النهاية العظمى للنظام (${this.targetMax}).`,
        })
        return
      }
      if (this.targetMin === 0 && this.totalFailGrade !== 0) {
        this.$alert('errorData', { message: 'النهاية الصغرى للنظام تساوي 0؛ يجب أن تكون الدرجة الصغرى لجميع البنود صفراً.' })
        return
      }
      if (this.targetMin > 0 && this.totalFailGrade !== this.targetMin) {
        this.$alert('errorData', {
          message: `مجموع الدرجات الصغرى (${this.totalFailGrade}) يجب أن يساوي النهاية الصغرى للنظام (${this.targetMin}).`,
        })
        return
      }

      this.saving = true
      try {
        const payload = {
          fk_marks_system: this.marksSystem.id,
          type_of_grade_list: this.rows.map((r, idx) => ({
            id: r.id || null,
            fk_type_of_grade: this.resolveTypeId(r.fk_type_of_grade),
            grade: Number(r.grade),
            fail_grade: Number(r.fail_grade || 0),
            code: r.code || '',
            order: r.order || String(idx + 1),
          })),
        }
        const res = await this.$axios.post('api/academic/school-marks-distribution-plans/', payload)
        this.$alert('success', { message: res.data?.message || 'تم حفظ خطة توزيع الدرجات بنجاح.' })
        this.$emit('saved')
        this.$emit('update:modelValue', false)
      } catch (err) {
        const msg = err?.response?.data?.message || 'تعذّر حفظ خطة توزيع الدرجات.'
        this.$alert('errorData', { message: msg })
        console.error('Save distribution plans error:', err?.response?.data || err)
      } finally {
        this.saving = false
      }
    },
  },
}
</script>

<style scoped>
.dist-hint-bar {
  background: rgb(var(--v-theme-surface));
  border: 1px solid rgba(var(--v-theme-on-surface), 0.1);
}
</style>
