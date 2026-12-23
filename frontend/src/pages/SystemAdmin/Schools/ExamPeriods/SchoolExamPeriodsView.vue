<template>
  <div>
    <add-school-exam-periods v-model="drawer" :data="data" :getData="getData" />

    <!-- Filters Bar -->
    <filter-fields label="خيارات التصفية والبحث" class="main-card border-0 pa-5 rounded-2xl mb-6">
      <v-row dense class="align-center">
        <!-- Academic Year Filter -->
        <auto-list
          v-model="filterAcademicYear"
          name="AcademicYear"
          cols="3"
          label="السنة الدراسية"
          icon="calendar-clock"
          :add="false"
        />

        <!-- Active Status Filter -->
        <auto-list
          v-model="filterActive"
          name="LocalTextOption"
          :objects="activeOptions"
          cols="3"
          label="حالة التفعيل"
          icon="check-circle-outline"
          :add="false"
        />

        <!-- Filter Actions -->
        <v-col cols="auto" class="d-flex align-center gap-2">
          <custom-btn
            type="filter"
            label="فلترة"
            color="primary"
            class="font-weight-bold flex-grow-1 mb-6"
            :click="applyFilters"
          />
          <custom-btn
            icon="filter-off"
            :click="resetFilters"
            variant="tonal"
            color="error"
            label="الغاء فلترة"
            class="font-weight-bold mb-6"
          />
        </v-col>
      </v-row>
    </filter-fields>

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
        <!-- Is Active Status -->
        <template v-if="key === 'is_active'">
          <v-chip
            size="small"
            :color="item.is_active ? 'success' : 'error'"
            variant="tonal"
            label
            class="font-weight-regular"
          >
            {{ item.is_active ? 'مفعل' : 'معطل' }}
          </v-chip>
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

      // Filters
      filterAcademicYear: null,
      filterActive: null,
      activeOptions: [
        { text: "مفعل", value: true },
        { text: "غير مفعل", value: false },
      ],
    };
  },
  methods: {
    async getData(params = this.$params) {
      const queryParams = {
        ...(params?.params || params || {}),
      };
      if (this.filterAcademicYear) queryParams.academic_year = this.filterAcademicYear;
      if (this.filterActive !== null && this.filterActive !== undefined) queryParams.is_active = this.filterActive;

      return await this.$axios
        .get(this.url, { params: queryParams })
        .then((response) => (this.items = response.data));
    },

    applyFilters() {
      if (this.$refs.table) {
        this.$refs.table.params.page = 1;
        this.$refs.table.fetchData();
      } else {
        this.getData();
      }
    },

    resetFilters() {
      this.filterAcademicYear = null;
      this.filterActive = null;
      if (this.$refs.table) {
        this.$refs.table.params.search = "";
        this.$refs.table.params.page = 1;
        this.$refs.table.fetchData();
      } else {
        this.getData();
      }
    },

    async createItem() {
      let nextOrder = null;
      try {
        const params = {};
        if (this.filterAcademicYear) params.academic_year = this.filterAcademicYear;
        const resp = await this.$axios.get(`${this.url}next-order/`, { params });
        nextOrder = resp?.data?.data?.next_order ?? resp?.data?.next_order ?? null;
      } catch (err) {
        console.error("Error fetching next exam period order:", err);
      }
      this.data = {
        order: nextOrder,
        is_active: true,
        academic_year: this.filterAcademicYear || null,
      };
      this.drawer = true;
    },

    editItem(data) {
      this.data = {
        ...data,
      };
      this.drawer = true;
    },
  },
  computed: {
    headers() {
      return [
        { title: "كود الفترة", key: "code", align: "center" },
        { title: "الاسم (عربي)", key: "name_ar" },
        { title: "الاسم (إنجليزي)", key: "name_en" },
        { title: "السنة الدراسية", key: "academic_year_name" },
        { title: "وقت البداية", key: "start_at", align: "center" },
        { title: "وقت النهاية", key: "end_at", align: "center" },
        { title: "الترتيب", key: "order", align: "center" },
        { title: "الحالة", key: "is_active", align: "center" },
      ];
    },
  },
};
</script>
