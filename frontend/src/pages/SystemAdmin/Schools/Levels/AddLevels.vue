<template>
  <drawer :data="data" :getData="getData" click="api/academic/levels/" :items="items">
    <template v-slot>
      <v-row>
        <fields
          :data="data"
          url="levels"
          :attr="{
            stage: {
              name_list: 'ClassPhase',
              add: false,
              null: false,
            },
            name_ar: {
              null: false,
            },
            level_type: {
              name_list: 'ClassType',
              add: false,
              default: 1,
              null: false,
            },
            order: {
              null: false,
            },
          }"
        />
      </v-row>
    </template>
  </drawer>
</template>

<script>
export default {
  name: 'AddLevels',
  props: {
    data: Object,
    items: [Array, Object],
    getData: Function,
  },
  data() {
    return {};
  },
  created() { },
  methods: {},
};
</script>
