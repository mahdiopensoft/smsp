<template>
  <drawer :data="data" :getData="getData" click="api/academic/school-exam-periods/" :items="items">
    <template v-slot>
      <v-row>
        <fields
          :data="data"
          url="school-exam-periods"
          :attr="{
            academic_year: {
              name_list: 'AcademicYear',
              label: 'السنة الدراسية (اختياري)',
              add: false,
            },
            code: {
              null: false,
            },
            name_ar: {
              null: false,
            },
            order: {
              default: 1,
            },
            is_active: {
              default: true,
            },
          }"
        />
      </v-row>
    </template>
  </drawer>
</template>

<script>
export default {
  name: 'AddSchoolExamPeriods',
  props: {
    data: Object,
    items: [Array, Object],
    getData: Function,
  },
  data() {
    return {};
  },
  created() {},
  methods: {},
};
</script>
