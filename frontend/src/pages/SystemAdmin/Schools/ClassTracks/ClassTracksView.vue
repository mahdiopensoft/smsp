<template>
  <div>
    <add-class-tracks v-model="drawer" :data="data" :getData="getData" />

    <!-- Filters Bar -->
    <filter-fields label="خيارات التصفية والبحث المتقدم" class="main-card border-0 pa-5 rounded-2xl mb-6">
      <v-row dense class="align-center">
        <!-- Stage Filter -->
        <auto-list
          v-model="filterStage"
          name="ClassPhase"
          placeholder="المرحلة الدراسية"
          cols="2"
          :add="false"
          @update:model-value="onStageChange"
        />

        <!-- Level Filter (cascades by selected stage) -->
        <auto-list
          :key="`lvl-${filterStage ?? 'all'}`"
          v-model="filterLevel"
          name="SchoolLevel"
          :param="levelFilterParam"
          placeholder="الصف الدراسي"
          cols="3"
          :add="false"
          :disabled="filterStage === null || filterStage === undefined || filterStage === ''"
        />

        <!-- Track Filter -->
        <auto-list
          v-model="filterTrack"
          name="SchoolTrack"
          placeholder="المسار التعليمي"
          cols="2"
          :add="false"
        />

        <!-- Is Default Filter -->
        <auto-list
          v-model="filterDefault"
          name="LocalTextOption"
          :objects="defaultOptions"
          cols="2"
          label="المسار الافتراضي"
          icon="star-outline"
          :add="false"
        />

        <!-- Active Status Filter -->
        <auto-list
          v-model="filterActive"
          name="LocalTextOption"
          :objects="activeOptions"
          cols="2"
          label="الحالة"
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
        <!-- Stage Name -->
        <template v-if="key === 'level_stage_name'">
          <span>{{ item.level_stage_name || '-' }}</span>
        </template>

        <!-- Level Name -->
        <template v-else-if="key === 'level_name'">
          <span>{{ item.level_name || '-' }}</span>
        </template>

        <!-- Track Name -->
        <template v-else-if="key === 'track_name'">
          <span>{{ item.track_name || '-' }}</span>
        </template>

        <!-- Is Default -->
        <template v-else-if="key === 'is_default'">
          <v-chip
            size="small"
            :color="item.is_default ? 'primary' : 'grey'"
            variant="tonal"
            class="font-weight-bold"
          >
            {{ item.is_default ? 'افتراضي' : 'فرعي / اختياري' }}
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
import AddClassTracks from './AddClassTracks.vue';

export default {
  name: 'ClassTracksView',
  components: {
    AddClassTracks,
  },
  data() {
    return {
      data: {},
      items: {},
      drawer: false,
      url: "api/academic/class-tracks/",

      // Filters
      filterStage: null,
      filterLevel: null,
      filterTrack: null,
      filterDefault: null,
      filterActive: null,

      defaultOptions: [
        { text: "افتراضي", value: true },
        { text: "فرعي / اختياري", value: false },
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
      if (this.filterLevel) queryParams.level = this.filterLevel;
      if (this.filterTrack) queryParams.track = this.filterTrack;
      if (this.filterDefault !== null && this.filterDefault !== undefined) queryParams.is_default = this.filterDefault;
      if (this.filterActive !== null && this.filterActive !== undefined) queryParams.is_active = this.filterActive;

      return await this.$axios
        .get(this.url, { params: queryParams })
        .then((response) => (this.items = response.data));
    },

    onStageChange() {
      this.filterLevel = null;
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
      this.filterLevel = null;
      this.filterTrack = null;
      this.filterDefault = null;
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
      this.data = { is_active: true, is_default: false };
      this.drawer = true;
    },

    editItem(data) {
      this.data = { ...data };
      this.drawer = true;
    },
  },
  computed: {
    levelFilterParam() {
      return this.filterStage !== null && this.filterStage !== undefined && this.filterStage !== ''
        ? { stage: this.filterStage }
        : {};
    },
    headers() {
      return [
        { title: "المرحلة الدراسية", key: "level_stage_name" },
        { title: "الصف الدراسي", key: "level_name" },
        { title: "المسار التعليمي", key: "track_name" },
        { title: "المسار الافتراضي", key: "is_default" },
        { title: "الحالة", key: "is_active" },
        { title: "ملاحظة", key: "note" },
      ];
    },
  },
};
</script>

<style scoped>
.gap-2 {
  gap: 8px;
}
</style>
