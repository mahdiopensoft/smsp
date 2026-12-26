<template>
  <div>
    <add-subjects v-model="drawer" :data="data" :getData="getData" />

    <!-- Filters Bar -->
    <filter-fields label="خيارات التصفية والبحث" class="main-card border-0 pa-5 rounded-2xl mb-6">
      <v-row dense class="align-start">
        <!-- Ministerial Status Filter -->
        <auto-list
          v-model="filterMinisterial"
          name="LocalTextOption"
          :objects="ministerialOptions"
          cols="3"
          label="نوع المادة (وزارية)"
          icon="shield-check-outline"
          :add="false"
        />

        <!-- Detailed Status Filter -->
        <auto-list
          v-model="filterDetailed"
          name="LocalTextOption"
          :objects="detailedOptions"
          cols="3"
          label="تفصيلية (تُفصّل درجاتها)"
          icon="text-box-check-outline"
          :add="false"
        />

        <!-- Active Status Filter -->
        <auto-list
          v-model="filterActive"
          name="LocalTextOption"
          :objects="activeOptions"
          cols="2"
          label="حالة التفعيل"
          icon="check-circle-outline"
          :add="false"
        />

        <!-- Filter Actions -->
        <v-col cols="auto" class="d-flex align-start align-self-start gap-2 py-2">
          <custom-btn
            type="filter"
            label="فلترة"
            color="primary"
            style="height: 40px;"
            :click="applyFilters"
          />
          <custom-btn
            icon="filter-off"
            :click="resetFilters"
            variant="tonal"
            color="error"
            label="الغاء فلترة"
            style="height: 40px;"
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
        <!-- Ministerial Chip -->
        <template v-if="key === 'is_ministerial'">
          <span class="text-body-2 font-weight-medium" :class="item.is_ministerial ? 'text-primary' : 'text-medium-emphasis'">
            {{ item.is_ministerial ? 'وزارية' : 'مدرسية / محلية' }}
          </span>
        </template>

        <!-- Detailed Chip -->
        <template v-else-if="key === 'is_detailed'">
          <v-chip
            size="small"
            :color="item.is_detailed !== false ? 'info' : 'grey'"
            variant="tonal" label
            class="font-weight-regular"
          >
            {{ item.is_detailed !== false ? 'تفصيلي' : 'إجمالي' }}
          </v-chip>
        </template>

        <!-- Is Active Status -->
        <template v-else-if="key === 'is_active'">
          <v-chip
            size="small"
            :color="item.is_active ? 'success' : 'error'"
            variant="tonal" label
            class="font-weight-regular"
          >
            {{ item.is_active ? 'مفعل' : 'غير مفعل' }}
          </v-chip>
        </template>
      </template>
    </custom-data-table>
  </div>
</template>

<script>
import AddSubjects from './AddSubjects.vue';

export default {
  name: 'SubjectsView',
  components: {
    AddSubjects,
  },
  data() {
    return {
      data: {},
      items: {},
      drawer: false,
      url: "api/academic/school-subjects/",

      // Filters
      filterMinisterial: null,
      filterDetailed: null,
      filterActive: null,

      ministerialOptions: [
        { text: "الكل", value: null },
        { text: "وزارية فقط", value: true },
        { text: "مدرسية / غير وزارية", value: false },
      ],
      detailedOptions: [
        { text: "الكل", value: null },
        { text: "تفصيلية", value: true },
        { text: "غير تفصيلية", value: false },
      ],
      activeOptions: [
        { text: "الكل", value: null },
        { text: "مفعل فقط", value: true },
        { text: "غير مفعل فقط", value: false },
      ],
    };
  },
  methods: {
    async getData(params = this.$params) {
      const queryParams = {
        ...(params?.params || params || {}),
      };
      if (this.filterMinisterial !== null && this.filterMinisterial !== undefined) queryParams.is_ministerial = this.filterMinisterial;
      if (this.filterDetailed !== null && this.filterDetailed !== undefined) queryParams.is_detailed = this.filterDetailed;
      if (this.filterActive !== null && this.filterActive !== undefined) queryParams.is_active = this.filterActive;

      return await this.$axios
        .get(this.url, { params: queryParams })
        .then((response) => (this.items = response.data))
        .catch((error) => {
          console.error("Error fetching subjects:", error);
          this.items = { results: [] };
          return this.items;
        });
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
      this.filterMinisterial = null;
      this.filterDetailed = null;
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
        const resp = await this.$axios.get(`${this.url}next-order/`);
        nextOrder = resp?.data?.data?.next_order ?? resp?.data?.next_order ?? null;
      } catch (err) {
        console.error("Error fetching next subject order:", err);
      }
      this.data = { subject_order: nextOrder, is_active: true, is_ministerial: true, is_detailed: true };
      this.drawer = true;
    },

    editItem(data) {
      this.data = { ...data };
      this.drawer = true;
    },
  },
  computed: {
    headers() {
      return [
        { title: "الاسم (عربي)", key: "name_ar" },
        { title: "الاسم (إنجليزي)", key: "name_en" },
        { title: "كود المادة", key: "subject_code" },
        { title: "الترتيب", key: "subject_order" },
        { title: "مادة وزارية", key: "is_ministerial" },
        { title: "تفصيلي", key: "is_detailed" },
        { title: "الحالة", key: "is_active" },
        { title: "ملاحظات", key: "note" },
      ];
    },
  },
};
</script>
