<template>
  <drawer :data="data" :getData="getData" click="api/academic/school-units/" :items="items">
    <template v-slot>
      <v-row>
        <fields
          :data="data"
          url="units"
          :attr="{
            class_subject: {
              selectObject: onClassSubjectSelect,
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
  name: 'AddUnits',
  props: {
    data: Object,
    items: [Array, Object],
    getData: Function,
  },
  data() {
    return {};
  },
  created() { },
  methods: {
    onClassSubjectSelect(val, obj) {
      if (!this.data || !obj) return;
      const subjId = obj.school_subject || obj.subject || null;
      if (subjId && !this.data.school_subject) {
        this.data.school_subject = subjId;
      }
    },
  },
};
</script>
