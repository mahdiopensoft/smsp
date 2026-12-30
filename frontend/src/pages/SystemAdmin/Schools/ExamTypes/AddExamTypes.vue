<template>
  <drawer :data="data" :getData="getData" :items="items" click="api/academic/school-type-of-grades/">
    <template v-slot>
      <v-row dense>
        <fields
          :data="data"
          url="exam-types"
          :attr="fieldsAttr"
        />
      </v-row>
    </template>
  </drawer>
</template>

<script>
import { strictIntRangeRule } from '@/utils/screenFieldLimits';

export default {
  name: 'AddExamTypes',
  props: {
    data: { type: Object, default: () => ({}) },
    items: { type: [Array, Object], default: () => ({}) },
    getData: { type: Function, default: () => {} },
  },
  computed: {
    fieldsAttr() {
      return {
        category: {
          name_list: 'GradeCategoryChoice',
          add: false,
          default: 2,
        },
        order: {
          inputmode: 'numeric',
          maxLength: 4,
          maxlength: 4,
          counter: 4,
          rules: [strictIntRangeRule({ min: 0, max: 9999, required: false })],
        },
        is_active: {
          default: true,
        },
      };
    },
  },
};
</script>
