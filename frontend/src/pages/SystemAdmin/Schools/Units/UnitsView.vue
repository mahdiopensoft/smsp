<template>
  <div>
    <add-units v-model="drawer" :data="data" :getData="getData" />

    <!-- Filters Bar -->
    <filter-fields label="خيارات التصفية والبحث المتقدم" class="main-card border-0 pa-5 rounded-2xl mb-6">
      <v-form ref="filterForm" @submit.prevent="applyFilters">
      <v-row dense class="align-start">
        <!-- Stage Filter -->
        <auto-list
          v-model="filterStage"
          name="Stage"
          label="المرحلة الدراسية"
          placeholder="المرحلة الدراسية"
          cols="3"
          :add="false"
          :rules="[$required]"
          hide-details="auto"
          @update:model-value="onStageChange"
        />

        <!-- ClassTrack (Level - Track) Filter -->
        <auto-list
          :key="`unit-ct-${filterStage || 'none'}`"
          v-model="filterClassTrack"
          name="ClassTrackByStage"
          :param="filterStage"
          label="الصف والمسار"
          placeholder="الصف والمسار"
          cols="3"
          :add="false"
          :disabled="!filterStage"
          :rules="[$required]"
          :error-messages="validationAttempted && !filterClassTrack ? 'يرجى اختيار الصف والمسار' : ''"
          hide-details="auto"
          @update:model-value="onClassTrackChange"
        />

        <!-- Subject Filter -->
        <auto-list
          :key="`unit-subj-${filterClassTrack || 'none'}`"
          v-model="filterSubject"
          name="SubjectByClassTrack"
          :param="filterClassTrack"
          label="المادة الدراسية"
          placeholder="المادة الدراسية"
          cols="3"
          :add="false"
          :disabled="!filterClassTrack"
          :rules="[$required]"
          :error-messages="validationAttempted && !filterSubject ? 'يرجى اختيار المادة الدراسية' : ''"
          hide-details="auto"
          @update:model-value="onSubjectChange"
        />

        <!-- Semester Filter -->
        <auto-list
          v-model="filterSemester"
          name="Semester"
          label="الفصل الدراسي"
          placeholder="الفصل الدراسي"
          cols="3"
          :add="false"
          :disabled="!filterSubject"
          hide-details="auto"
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
          hide-details="auto"
        />

        <!-- Filter Actions -->
        <v-col cols="auto" class="d-flex align-center gap-2 py-2">
          <custom-btn
            type="filter"
            label="فلترة"
            color="primary"
            class="font-weight-bold flex-grow-1"
            style="height: 40px;"
            :click="applyFilters"
          />
          <custom-btn
            icon="filter-off"
            :click="resetFilters"
            variant="tonal"
            color="error"
            label="الغاء فلترة"
            class="font-weight-bold"
            style="height: 40px;"
          />
        </v-col>
      </v-row>
      </v-form>
    </filter-fields>

    <!-- Subtle Guidance Strip (before filtering) -->
    <v-alert
      v-if="!hasAppliedFilter"
      type="info"
      variant="tonal"
      density="compact"
      border="start"
      icon="mdi-information-outline"
      class="mb-4 rounded-xl text-body-2"
    >
      حدّد <strong>المرحلة الدراسية ← الصف والمسار ← المادة الدراسية</strong> ثم اضغط <strong>«فلترة»</strong> لعرض الوحدات.
    </v-alert>

    <!-- Data Table (Always visible in normal layout) -->
    <custom-data-table
      actionList
      ref="table"
      v-bind="{
        items: displayedItems,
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
      hasAppliedFilter: false,
      validationAttempted: false,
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
      if (!this.hasAppliedFilter || !this.filterSubject) {
        this.items = { count: 0, results: [] };
        return this.items;
      }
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
      this.filterSubject = null;
      this.filterSemester = null;
      this.hasAppliedFilter = false;
      this.items = { count: 0, results: [] };
      this.$refs.filterForm?.resetValidation?.();
    },

    onClassTrackChange() {
      this.filterSubject = null;
      this.filterSemester = null;
      this.hasAppliedFilter = false;
      this.items = { count: 0, results: [] };
      this.$refs.filterForm?.resetValidation?.();
    },

    onSubjectChange() {
      this.filterSemester = null;
      this.$refs.filterForm?.resetValidation?.();
    },

    onSemesterChange() {
    },

    async applyFilters() {
      this.validationAttempted = true;
      const validation = await this.$refs.filterForm?.validate?.();
      if (validation && !validation.valid) return;
      if (!this.filterStage || !this.filterClassTrack || !this.filterSubject) return;
      this.validationAttempted = false;
      this.hasAppliedFilter = true;
      await this.$nextTick();
      if (this.$refs.table) {
        this.$refs.table.params.page = 1;
        this.$refs.table.fetchData();
      } else {
        await this.getData();
      }
    },

    resetFilters() {
      this.filterStage = null;
      this.filterClassTrack = null;
      this.filterSubject = null;
      this.filterSemester = null;
      this.filterActive = null;
      this.hasAppliedFilter = false;
      this.validationAttempted = false;
      this.items = { count: 0, results: [] };
      if (this.$refs.table) {
        this.$refs.table.params.search = "";
        this.$refs.table.params.page = 1;
      }
      this.$refs.filterForm?.resetValidation?.();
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
    displayedItems() {
      return this.hasAppliedFilter ? this.items : { count: 0, results: [], pagination: {} };
    },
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
