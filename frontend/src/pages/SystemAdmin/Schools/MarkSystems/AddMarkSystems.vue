<template>
  <drawer :data="data" :getData="getData" :items="items" click="api/academic/school-marks-systems/">
    <template v-slot>
      <v-alert
        v-if="hasExistingPlans"
        type="warning"
        variant="tonal"
        density="compact"
        class="mb-3 rounded-lg text-caption"
      >
        يحتوي هذا النظام حالياً على ({{ data.plans_count }}) بنود توزيع درجات؛ يُسمح بالتعديل، ولكن عند تغيير عدد البنود أو النهاية العظمى أو الصغرى يلزم مراجعة خطة التوزيع وإعادة مطابقتها.
      </v-alert>
      <v-row dense>
        <fields
          :data="data"
          url="mark-systems"
          :attr="fieldsAttr"
        />
      </v-row>
    </template>
  </drawer>
</template>

<script>
import { strictIntRangeRule } from '@/utils/screenFieldLimits';

export default {
  name: 'AddMarkSystems',
  props: {
    data: { type: Object, default: () => ({}) },
    items: { type: [Array, Object], default: () => ({}) },
    getData: { type: Function, default: () => {} },
  },
  computed: {
    hasExistingPlans() {
      return Boolean(this.data?.id && Number(this.data?.plans_count || 0) > 0);
    },
    fieldsAttr() {
      return {
        num_number: {
          cols: '12',
          type: 'number',
          min: 1,
          max: 20,
          step: 1,
          maxLength: 2,
          clearable: false,
          default: 1,
          rules: [strictIntRangeRule({ min: 1, max: 20, required: true })],
        },
        max_grade: {
          cols: '12',
          type: 'number',
          min: 1,
          max: 500,
          step: 1,
          maxLength: 3,
          clearable: false,
          default: 100,
          rules: [strictIntRangeRule({ min: 1, max: 500, required: true }), this.maxGreaterThanMinRule],
        },
        min_grade: {
          cols: '12',
          type: 'number',
          min: 0,
          max: 499,
          step: 1,
          maxLength: 3,
          clearable: false,
          default: 49,
          rules: [strictIntRangeRule({ min: 0, max: 499, required: true }), this.minLessThanMaxRule],
        },
        requires_double_entry: {
          default: true,
        },
        is_active: {
          default: true,
        },
      };
    },
  },
  methods: {
    maxGreaterThanMinRule(v) {
      if (v === null || v === undefined || v === '') return true;
      const minVal = Number(this.data?.min_grade);
      if (this.data?.min_grade !== '' && this.data?.min_grade != null && !isNaN(minVal) && Number(v) <= minVal) {
        return `النهاية العظمى يجب أن تكون أكبر من النهاية الصغرى (${minVal})`;
      }
      return true;
    },
    minLessThanMaxRule(v) {
      if (v === null || v === undefined || v === '') return true;
      const maxVal = Number(this.data?.max_grade);
      if (this.data?.max_grade !== '' && this.data?.max_grade != null && !isNaN(maxVal) && Number(v) >= maxVal) {
        return `النهاية الصغرى يجب أن تكون أقل من النهاية العظمى (${maxVal})`;
      }
      return true;
    },
  },
};
</script>
