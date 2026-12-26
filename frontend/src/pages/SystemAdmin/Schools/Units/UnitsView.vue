<template>
  <div>
    <add-units v-model="drawer" :data="data" :getData="getData" />

    <!-- Filters Bar -->
    <filter-fields label="خيارات التصفية والبحث المتقدم" class="main-card border-0 pa-5 rounded-2xl mb-6">
      <v-row dense class="align-center">
        <!-- Stage Filter -->
        <auto-list
          v-model="filterStage"
          name="Stage"
          placeholder="المرحلة الدراسية"
          cols="3"
          :add="false"
          @update:model-value="onStageChange"
        />

        <!-- ClassTrack (Level - Track) Filter -->
        <auto-list
          v-model="filterClassTrack"
          name="ClassTrackByStage"
          :param="filterStage"
          placeholder="الصف والمسار"
          cols="3"
          :add="false"
          :disabled="!filterStage"
          @update:model-value="onClassTrackChange"
        />

        <!-- Subject Filter -->
        <auto-list
          v-model="filterSubject"
          name="Subject"
          :param="filterClassTrack"
          placeholder="المادة الدراسية"
          cols="3"
          :add="false"
          @update:model-value="onSubjectChange"
        />

        <!-- Semester Filter -->
        <auto-list
          v-model="filterSemester"
          name="Semester"
          placeholder="الفصل الدراسي"
          cols="3"
          :add="false"
          @update:model-value="onSemesterChange"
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
      actionList
      ref="table"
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
      :customLoading="loading"
    >
      <template v-slot:item-slot="{ item, key }">
        <!-- Subject Name -->
        <template v-if="key === 'subject_name'">
          <span v-if="item.subject_name">{{ item.subject_name }}</span>
          <span v-else class="text-medium-emphasis">-</span>
        </template>

        <!-- Semester Name -->
        <template v-else-if="key === 'semester_name'">
          <span v-if="item.semester_name">{{ item.semester_name }}</span>
          <span v-else class="text-medium-emphasis">-</span>
        </template>


        <template v-else-if="key === 'class_track_name'">
          <span v-if="item.class_track_name">{{ item.class_track_name }}</span>
          <span v-else class="text-medium-emphasis">-</span>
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
import AddUnits from './AddUnits.vue';

export default {
  name: 'UnitsView',
  components: {
    AddUnits,
  },
  data() {
    return {
      data: {},
      items: {},
      drawer: false,
      url: "api/academic/school-units/",
      loading: false,

      // Filters
      filterStage: null,
      filterClassTrack: null,
      filterSubject: null,
      filterSemester: null,
      filterActive: null,

      activeOptions: [
        { text: "الكل", value: null },
        { text: "مفعل فقط", value: true },
        { text: "غير مفعل فقط", value: false },
      ],
    };
  },
  methods: {
    async getData(params = this.$params) {
      this.loading = true;
      try {
        const queryParams = {
          ...(params?.params || params || {}),
        };
        if (this.filterStage) queryParams.stage = this.filterStage;
        if (this.filterClassTrack) queryParams.class_track = this.filterClassTrack;
        if (this.filterSubject) queryParams.subject = this.filterSubject;
        if (this.filterSemester) queryParams.semester = this.filterSemester;
        if (this.filterActive !== null && this.filterActive !== undefined) queryParams.is_active = this.filterActive;

        return await this.$axios
          .get(this.url, { params: queryParams })
          .then((response) => (this.items = response.data));
      } finally {
        this.loading = false;
      }
    },

    onStageChange() {
      this.filterClassTrack = null;
    },

    onClassTrackChange() {
    },

    onSubjectChange() {
    },

    onSemesterChange() {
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
      this.filterClassTrack = null;
      this.filterSubject = null;
      this.filterSemester = null;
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
        console.error("Error fetching next unit order:", err);
      }
      this.data = {
        order: nextOrder,
        is_active: true,
        class_track: this.filterClassTrack || null,
        school_subject: this.filterSubject || null,
        semester: this.filterSemester || null,
      };
      this.drawer = true;
    },

    editItem(data) {
      this.data = {
        ...data,
        class_track: data.class_track ?? null,
        school_subject: data.school_subject ?? null,
        semester: data.semester ?? null,
        is_active: data.is_active !== undefined ? data.is_active : true,
      };
      this.drawer = true;
    },
  },
  computed: {
    headers() {
      return [
        { title: "الاسم (عربي)", key: "name_ar" },
        { title: "الاسم (إنجليزي)", key: "name_en" },
        { title: "الصف والمسار", key: "class_track_name" },
        { title: "المادة الدراسية", key: "subject_name" },
        { title: "الفصل الدراسي", key: "semester_name" },
        { title: "الترتيب", key: "order" },
        { title: "الحالة", key: "is_active" },
      ];
    },
  },
};
</script>
