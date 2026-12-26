<template>
  <div>
    <add-school-exam-periods v-model="drawer" :data="data" :getData="getData" />

    <!-- Data Table -->
    <custom-data-table
      ref="table"
      actionList
      v-bind="{
        items,
        getData,
        headers,
        delItem: url,
        editItem,
        create: createItem,
      }"
      :hasFilter="false"
      :log="false"
      :restore="false"
    >
      <template v-slot:item-slot="{ item, key }">
        <template v-if="key === 'start_at' || key === 'end_at'">
          <span dir="rtl" class="font-weight-medium">
            {{ formatArabicTime(item[key]) }}
          </span>
        </template>
      </template>
    </custom-data-table>
  </div>
</template>

<script>
import AddSchoolExamPeriods from './AddSchoolExamPeriods.vue';

export default {
  name: 'SchoolExamPeriodsView',
  components: {
    AddSchoolExamPeriods,
  },
  data() {
    return {
      data: {},
      items: {},
      drawer: false,
      url: "api/academic/school-exam-periods/",
    };
  },
  methods: {
    async getData(params = this.$params) {
      const queryParams = {
        ...(params?.params || params || {}),
      };
      return await this.$axios
        .get(this.url, { params: queryParams })
        .then((response) => (this.items = response.data));
    },

    formatArabicTime(val) {
      if (!val || typeof val !== "string") return "-";
      const match = val.trim().match(/^(\d{1,2}):(\d{2})/);
      if (!match) return val;
      const h = Number(match[1]);
      const m = Number(match[2]);
      const suffix = h < 12 ? "ص" : "م";
      const h12 = h % 12 === 0 ? 12 : h % 12;
      return `${String(h12).padStart(2, "0")}:${String(m).padStart(2, "0")} ${suffix}`;
    },

    createItem() {
      this.data = {
        period: null,
        start_at: null,
        end_at: null,
      };
      this.drawer = true;
    },

    editItem(item) {
      this.data = {
        ...item,
        period: item?.period != null ? Number(item.period) : null,
      };
      this.drawer = true;
    },
  },
  computed: {
    headers() {
      return [
        { title: "الفترة", key: "period_display" },
        { title: "وقت البداية", key: "start_at", align: "center" },
        { title: "وقت النهاية", key: "end_at", align: "center" },
      ];
    },
  },
};
</script>
