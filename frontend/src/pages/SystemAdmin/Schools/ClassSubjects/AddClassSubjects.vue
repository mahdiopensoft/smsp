<template>
  <drawer :data="data" :getData="getData" click="api/academic/class-subjects/" :items="items">
    <template v-slot>
      <v-row>
        <fields
          :data="data"
          url="class-subjects"
          :attr="{
            class_track: { name_list: 'SchoolClassTrack' },
            school_subject: { name_list: 'SchoolSubject' },
            marks_system: { name_list: 'SchoolMarksSystem' },
            added_to_total: { default: true },
            optional: { default: false },
            is_core_subject: { default: false },
            priority_weight: { default: 1 },
            is_active: { default: true },
          }"
        />
      </v-row>
    </template>
  </drawer>
</template>

<script>
export default {
  name: 'AddClassSubjects',
  props: {
    data: Object,
    items: [Array, Object],
    getData: Function,
  },
  data() {
    return {};
  },
};
</script>
