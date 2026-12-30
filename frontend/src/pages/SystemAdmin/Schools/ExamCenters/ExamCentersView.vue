<template>
  <div>
    <add-exam-centers v-model="drawer" :data="data" :getData="getData" :items="items" />

    <filter-fields label="خيارات تصفية المراكز الامتحانية" class="main-card border-0 pa-5 rounded-2xl mb-6">
      <v-form ref="filterForm" @submit.prevent="applyFilters">
      <v-row dense class="align-start mb-1">
        <v-col cols="12" sm="6" md="3">
          <auto-list
            v-model="filterGovernorate"
            name="LocalTextOption"
            :objects="governorateOptions"
            placeholder="المحافظة"
            label="المحافظة"
            icon="map-marker-outline"
            cols="12"
            :add="false"
            :rules="[$required]"
            hide-details="auto"
            @update:model-value="onGovernorateChange"
          />
        </v-col>

        <v-col cols="12" sm="6" md="3">
          <auto-list
            v-model="filterDirectorate"
            name="Directorate"
            :param="isRealGovernorate ? filterGovernorate : undefined"
            :placeholder="isRealGovernorate ? 'المديرية' : 'اختر محافظة محددة أولاً'"
            label="المديرية"
            cols="12"
            :add="false"
            :disabled="!isRealGovernorate"
          />
        </v-col>

        <v-col cols="12" sm="6" md="3">
          <auto-list
            v-model="filterAcademicYear"
            name="AcademicYear"
            placeholder="العام الدراسي"
            label="العام الدراسي"
            cols="12"
            :add="false"
          />
        </v-col>

        <auto-list
          v-model="filterActive"
          name="LocalTextOption"
          :objects="activeOptions"
          cols="3"
          label="حالة التفعيل"
          icon="check-circle-outline"
          :add="false"
        />

        <v-col cols="auto" class="d-flex align-center gap-2">
          <custom-btn
            type="filter"
            label="فلترة"
            color="primary"
            class="font-weight-bold"
            :click="applyFilters"
          />
          <custom-btn
            icon="filter-off"
            :click="resetFilters"
            variant="tonal"
            color="error"
            label="الغاء فلترة"
            class="font-weight-bold"
          />
        </v-col>
      </v-row>
      </v-form>
    </filter-fields>

    <v-alert
      v-if="!hasAppliedFilter"
      type="info"
      variant="tonal"
      density="compact"
      border="start"
      icon="mdi-information-outline"
      class="mb-4 rounded-xl text-body-2"
    >
      حدّد <strong>المحافظة</strong> (أو اختر <strong>«الكل»</strong>) ثم اضغط <strong>«فلترة»</strong> لعرض المراكز الامتحانية.
    </v-alert>

    <custom-data-table
      ref="table"
      v-bind="{
        headers,
        items: displayedItems,
        getData,
        create: createCenter,
        delItem: url,
        editItem,
      }"
      :hasFilter="false"
      :log="false"
      :actionList="(item) => ([
        { label: 'اللجان الامتحانية', icon: 'account-group-outline', color: 'teal', onClick: () => openDetailsDialog(item) },
      ]).map((a) => ({ title_ar: a.label, title_en: a.label, click: a.onClick }))"
    >
      <template v-slot:item-slot="{ item, key }">
        <template v-if="key === 'name_ar'">
          <div>{{ item.name_ar || '-' }}</div>
          <div class="text-caption text-medium-emphasis" v-if="item.organization_name">
            المقر: {{ item.organization_name }}
          </div>
        </template>

        <template v-else-if="key === 'code'">
          <span class="font-mono">{{ item.code }}</span>
        </template>

        <template v-else-if="key === 'directorate_name'">
          <div>{{ item.directorate_name || item.governorate_name || '-' }}</div>
          <div class="text-caption text-medium-emphasis" v-if="item.directorate_name && item.governorate_name">
            {{ item.governorate_name }}
          </div>
        </template>

        <template v-else-if="key === 'is_active'">
          <v-chip size="small" :color="item.is_active ? 'success' : 'error'" variant="tonal" label class="font-weight-medium">
            {{ item.is_active ? 'مفعل' : 'غير مفعل' }}
          </v-chip>
        </template>
      </template>
    </custom-data-table>

    <exam-committees-dialog v-model="detailsDialog" :center="selectedCenter" />
  </div>
</template>

<script>
import ExamCommitteesDialog from "./ExamCommitteesDialog.vue";

export default {
  name: "ExamCentersView",
  components: { ExamCommitteesDialog },
  data() {
    return {
      url: "api/academic/exam-centers/",
      drawer: false,
      data: {},
      items: { count: 0, results: [] },
      loading: false,
      hasAppliedFilter: false,
      governorateOptions: [{ id: 'all', name_ar: 'الكل', text: 'الكل', value: 'all' }],
      filterGovernorate: null,
      filterDirectorate: null,
      filterAcademicYear: null,
      filterActive: null,
      activeOptions: [
        { text: "الكل", value: null },
        { text: "مفعل", value: true },
        { text: "غير مفعل", value: false },
      ],
      detailsDialog: false,
      selectedCenter: null,
    };
  },
  computed: {
    displayedItems() {
      return this.hasAppliedFilter ? this.items : { count: 0, results: [], pagination: {} };
    },
    isRealGovernorate() {
      return Boolean(this.filterGovernorate && this.filterGovernorate !== 'all');
    },
    headers() {
      return [
        { title: "رمز المركز", key: "code", sortable: true },
        { title: "المركز الامتحاني", key: "name_ar", sortable: true },
        { title: "العام الدراسي", key: "year_name", align: "center" },
        { title: "المحافظة والمديرية", key: "directorate_name" },
        { title: "مدير المركز", key: "manager_name" },
        { title: "السعة", key: "students_capacity", align: "center" },
        { title: "اللجان", key: "committees_num", align: "center" },
        { title: "الحالة", key: "is_active", align: "center" },
      ];
    },
  },
  mounted() {
    this.loadGovernorateOptions();
  },
  methods: {
    async loadGovernorateOptions() {
      try {
        const res = await this.$axios.get("api/common/governorate/all/", {
          params: { paginate: true, hasPagination: true, page: 1, page_size: 100 },
        });
        const list = Array.isArray(res?.data) ? res.data : (res?.data?.results || res?.data?.data || []);
        this.governorateOptions = [
          { id: "all", name_ar: "الكل", text: "الكل", value: "all" },
          ...list.map((g) => ({
            ...g,
            text: g.name_ar || g.name_en || g.name || String(g.id),
            value: g.id,
          })),
        ];
      } catch (err) {
        console.error("Failed to load governorates:", err);
      }
    },
    async getData(params = this.$params) {
      if (!this.hasAppliedFilter || !this.filterGovernorate) {
        this.items = { count: 0, results: [], pagination: {} };
        return this.items;
      }
      this.loading = true;
      const queryParams = { ...(params?.params || params || {}) };
      if (this.isRealGovernorate) queryParams.governorate = this.filterGovernorate;
      if (this.filterDirectorate) queryParams.directorate = this.filterDirectorate;
      if (this.filterAcademicYear) queryParams.academic_year = this.filterAcademicYear;
      if (this.filterActive !== null && this.filterActive !== undefined) queryParams.is_active = this.filterActive;
      try {
        const res = await this.$axios.get(this.url, { params: queryParams });
        this.items = res.data;
      } catch (err) {
        console.error("Failed to load exam centers:", err);
        this.items = { count: 0, results: [] };
      } finally {
        this.loading = false;
      }
    },
    onGovernorateChange() {
      this.filterDirectorate = null;
      this.$refs.filterForm?.resetValidation?.();
    },
    async applyFilters() {
      if (this.$refs.filterForm?.validate) {
        const { valid } = await this.$refs.filterForm.validate();
        if (!valid) return;
      }
      if (!this.filterGovernorate) return;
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
      this.filterGovernorate = null;
      this.filterDirectorate = null;
      this.filterAcademicYear = null;
      this.filterActive = null;
      this.hasAppliedFilter = false;
      this.items = { count: 0, results: [], pagination: {} };
      this.$refs.filterForm?.resetValidation?.();
      if (this.$refs.table) {
        this.$refs.table.params.search = "";
        this.$refs.table.params.page = 1;
      }
    },
    createCenter() {
      this.data = { is_active: true, is_backup: false, use_reserve_capacity: false };
      this.drawer = true;
    },
    editItem(item) {
      this.data = { ...item };
      this.drawer = true;
    },
    openDetailsDialog(center) {
      this.selectedCenter = center;
      this.detailsDialog = true;
    },
  },
};
</script>
