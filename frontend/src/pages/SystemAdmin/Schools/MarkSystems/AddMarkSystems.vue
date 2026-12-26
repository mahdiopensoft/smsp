<template>
  <drawer :data="data" :getData="getData" :items="items" click="api/academic/school-marks-systems/">
    <template v-slot>
      <v-row dense>
        <custom-text-field
          v-model="data.name"
          label="اسم نظام الدرجات"
          icon="chart-box-outline"
          cols="12" :max-length="250" :counter="250"
          :rules="[$required, $max_length(250)]"
        />
        <custom-text-field
          v-model.number="data.num_number"
          label="عدد بنود التوزيع المسموح بها"
          icon="format-list-numbered"
          type="number"
          min="1"
          max="20"
          cols="12"
          :clearable="false"
          :rules="[$required, $min_value(1)]"
        />
        <custom-text-field
          v-model.number="data.max_grade"
          label="النهاية العظمى للمادة"
          icon="numeric-9-plus-box-outline"
          type="number"
          min="1"
          max="500"
          cols="6"
          :clearable="false"
          :rules="[$required, $min_value(1)]"
        />
        <custom-text-field
          v-model.number="data.min_grade"
          label="النهاية الصغرى للمادة"
          icon="numeric-1-box-outline"
          type="number"
          min="0"
          max="500"
          cols="6"
          :clearable="false"
          :rules="[$required, $min_value(0), minLessThanMaxRule]"
        />
        <custom-check-box
          v-model="data.requires_double_entry"
          label="يتطلب إدخال درجات مزدوج ومطابقة"
          cols="12"
        />
        <custom-check-box
          v-model="data.is_active"
          label="نشط ومفعّل"
          cols="12"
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
  methods: {
    minLessThanMaxRule(v) {
      if (v === null || v === undefined || v === '') return true
      const maxVal = Number(this.data?.max_grade)
      if (!isNaN(maxVal) && Number(v) >= maxVal) {
        return `النهاية الصغرى يجب أن تكون أقل من النهاية العظمى (${maxVal})`
      }
      return true
    },
  },
}
</script>
