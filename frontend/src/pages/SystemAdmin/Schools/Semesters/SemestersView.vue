<template>
  <div>
    <add-semesters v-model="drawer" :data="data" :getData="getData" />

    <!-- Filters Bar -->
    <filter-fields label="خيارات التصفية والبحث" class="main-card border-0 pa-5 rounded-2xl mb-6">
      <v-row dense class="align-start">
        <!-- Current Semester Filter -->
        <auto-list
          v-model="filterCurrent"
          name="LocalTextOption"
          :objects="currentOptions"
          cols="3"
          label="الفصل الحالي"
          icon="star-outline"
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
        <!-- Current Semester Chip -->
        <template v-if="key === 'is_current'">
          <v-chip
            size="small"
            :color="item.is_current ? 'primary' : 'grey'"
            variant="tonal"
            label
            class="font-weight-regular"
          >
            {{ item.is_current ? 'الفصل الحالي' : 'غير محدد' }}
          </v-chip>
        </template>

        <!-- Is Active Status -->
        <template v-else-if="key === 'is_active'">
          <v-chip
            size="small"
            :color="item.is_active ? 'success' : 'error'"
            variant="tonal"
            label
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
import AddSemesters from './AddSemesters.vue';

export default {
  name: 'SemestersView',
  components: {
    AddSemesters,
  },
  data() {
    return {
      data: {},
      items: {},
      drawer: false,
      url: "api/academic/semesters/",

      // Filters
      filterCurrent: null,
      filterActive: null,

      currentOptions: [
        { text: "الفصل الحالي", value: true },
        { text: "فصول أخرى", value: false },
      ],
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
      if (this.filterCurrent !== null && this.filterCurrent !== undefined) queryParams.is_current = this.filterCurrent;
      if (this.filterActive !== null && this.filterActive !== undefined) queryParams.is_active = this.filterActive;

      return await this.$axios
        .get(this.url, { params: queryParams })
        .then((response) => (this.items = response.data))
        .catch((error) => {
          console.error("Error fetching semesters:", error);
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
      this.filterCurrent = null;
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
        console.error("Error fetching next semester order:", err);
      }
      this.data = { order: nextOrder, is_active: true, is_current: false };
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
        { title: "اسم الفصل (عربي)", key: "name_ar" },
        { title: "اسم الفصل (إنجليزي)", key: "name_en" },
        { title: "الترتيب", key: "order" },
        { title: "الفصل الحالي", key: "is_current" },
        { title: "الحالة", key: "is_active" },
        { title: "ملاحظة", key: "note" },
      ];
    },
  },
};
</script>
