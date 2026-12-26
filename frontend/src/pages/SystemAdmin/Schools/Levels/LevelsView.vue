<template>
  <div>
    <add-levels v-model="drawer" :data="data" :getData="getData" />

    <!-- Filters Bar -->
    <filter-fields label="خيارات التصفية والبحث المتقدم" class="main-card border-0 pa-5 rounded-2xl mb-6">
      <v-row dense class="align-center">
        <!-- Stage Filter -->
        <auto-list
          v-model="filterStage"
          name="ClassPhase"
          placeholder="المرحلة الدراسية"
          cols="3"
          :add="false"
        />

        <!-- Level Type Filter -->
        <auto-list
          v-model="filterLevelType"
          name="ClassType"
          placeholder="نوع الصف"
          cols="2"
          :add="false"
        />

        <!-- Ministerial Filter -->
        <auto-list
          v-model="filterMinisterial"
          name="LocalTextOption"
          :objects="ministerialOptions"
          cols="2"
          label="صف وزاري"
          icon="shield-check-outline"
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
        <v-col cols="auto" class="d-flex align-center gap-2">
          <custom-btn
            type="filter"
            label="فلترة"
            color="primary"
            class="font-weight-bold mb-6"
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
        <!-- Level Code -->
        <template v-if="key === 'code'">
          <span class="font-mono">{{ item.code || '-' }}</span>
        </template>

        <!-- Level Name -->
        <template v-else-if="key === 'name_ar'">
          <span>{{ item.name_ar || '-' }}</span>
        </template>

        <!-- Stage Name -->
        <template v-else-if="key === 'stage_name'">
          <span>{{ item.stage_name || '-' }}</span>
        </template>

        <!-- Level Type Name -->
        <template v-else-if="key === 'level_type_name'">
          <v-chip
            size="small"
            :color="item.level_type === 2 ? 'warning' : 'info'"
            variant="tonal"
            class="font-weight-bold"
          >
            {{ item.level_type_name || '-' }}
          </v-chip>
        </template>

        <!-- Ministerial Status -->
        <template v-else-if="key === 'ministerial'">
          <v-chip
            size="small"
            :color="item.ministerial ? 'primary' : 'grey'"
            variant="tonal"
            class="font-weight-bold"
          >
            {{ item.ministerial ? 'وزاري' : 'غير وزاري' }}
          </v-chip>
        </template>

        <!-- Is Active Status -->
        <template v-else-if="key === 'is_active'">
          <v-chip
            size="small"
            :color="item.is_active ? 'success' : 'error'"
            variant="tonal"
            class="font-weight-bold"
          >
            {{ item.is_active ? 'مفعل' : 'غير مفعل' }}
          </v-chip>
        </template>
      </template>
    </custom-data-table>
  </div>
</template>

<script>
import AddLevels from './AddLevels.vue';

export default {
  name: 'LevelsView',
  components: {
    AddLevels,
  },
  data() {
    return {
      data: {},
      items: {},
      drawer: false,
      url: "api/academic/levels/",

      // Filters
      filterStage: null,
      filterLevelType: null,
      filterMinisterial: null,
      filterActive: null,

      ministerialOptions: [
        { text: "وزاري", value: true },
        { text: "غير وزاري", value: false },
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
      if (this.filterStage) queryParams.stage = this.filterStage;
      if (this.filterLevelType) queryParams.level_type = this.filterLevelType;
      if (this.filterMinisterial !== null && this.filterMinisterial !== undefined) {
        queryParams.ministerial = this.filterMinisterial;
      }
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
      this.filterStage = null;
      this.filterLevelType = null;
      this.filterMinisterial = null;
      this.filterActive = null;
      if (this.$refs.table) {
        this.$refs.table.params.search = "";
        this.$refs.table.params.page = 1;
        this.$refs.table.fetchData();
      } else {
        this.getData();
      }
    },

    createItem() {
      this.data = { level_type: 1, is_active: true };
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
        { title: "رمز الصف", key: "code" },
        { title: "الاسم (عربي)", key: "name_ar" },
        { title: "الاسم (إنجليزي)", key: "name_en" },
        { title: "المرحلة التعليمية", key: "stage_name" },
        { title: "نوع الصف", key: "level_type_name" },
        { title: "الترتيب", key: "order" },
        { title: "وزاري؟", key: "ministerial" },
        { title: "الحالة", key: "is_active" },
        { title: "ملاحظات", key: "note" },
      ];
    },
  },
};
</script>
