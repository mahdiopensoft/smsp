<template>
  <drawer :data="data" :getData="getData" :items="items" click="api/academic/school-marks-systems/">
    <template v-slot>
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
export default {
  name: 'AddMarkSystems',
  props: {
    data: { type: Object, default: () => ({}) },
    items: { type: [Array, Object], default: () => ({}) },
    getData: { type: Function, default: () => {} },
  },
  computed: {
    fieldsAttr() {
      return {
        num_number: {
          cols: '12',
          min: 1,
          max: 20,
          clearable: false,
          default: 1,
          rules: [this.$min_value(1)],
        },
        max_grade: {
          cols: '12',
          min: 1,
          max: 500,
          clearable: false,
          default: 100,
          rules: [this.$min_value(1)],
        },
        min_grade: {
          cols: '12',
          min: 0,
          max: 500,
          clearable: false,
          default: 49,
          rules: [this.$min_value(0), this.minLessThanMaxRule],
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
    minLessThanMaxRule(v) {
      if (v === null || v === undefined || v === '') return true;
      const maxVal = Number(this.data?.max_grade);
      if (!isNaN(maxVal) && Number(v) >= maxVal) {
        return `النهاية الصغرى يجب أن تكون أقل من النهاية العظمى (${maxVal})`;
      }
      return true;
    },
  },
};
</script>
