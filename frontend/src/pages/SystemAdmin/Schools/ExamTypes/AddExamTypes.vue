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
          rules: [
            this.$numeric,
            (v) =>
              v === null ||
              v === '' ||
              (Number.isInteger(Number(v)) && Number(v) >= 0 && Number(v) <= 9999) ||
              'الترتيب يجب أن يكون رقماً صحيحاً بين 0 و 9999',
          ],
        },
        is_active: {
          default: true,
        },
      };
    },
  },
};
</script>
