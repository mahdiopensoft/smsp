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
      :restore="false"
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
          <v-chip size="small" :color="item.is_active ? 'success' : 'error'" variant="tonal" class="font-weight-bold">
            {{ item.is_active ? 'مفعل' : 'غير مفعل' }}
          </v-chip>
        </template>
      </template>
    </custom-data-table>

    <custom-dialog
      v-model="detailsDialog"
      width="980"
      height="82vh"
      title="اللجان الامتحانية"
      :subTitle="selectedCenter ? `${selectedCenter.name_ar} (${selectedCenter.code})` : ''"
    >
      <div v-if="selectedCenter" class="pa-4 committees-dialog-body">
        <custom-data-table
          ref="committeesTable"
          v-bind="{
            headers: committeeHeaders,
            items: committeesItems,
            getData: getCommitteesData,
            create: openAddCommitteeDialog,
            editItem: openEditCommitteeDialog,
            delItem: 'api/academic/exam-committees/',
          }"
          :customLoading="loadingCommittees"
          :search="true"
          :hasFilter="false"
          :log="false"
          :restore="false"
          :showSelect="false"
          :hasInfo="false"
          :ExportToExcel="false"
          :delRefresh="true"
        >
          <template v-slot:item-slot="{ item, key }">
            <template v-if="key === 'name'">
              <span class="font-weight-regular">{{ item.name || '-' }}</span>
            </template>
            <template v-else-if="key === 'num_students'">
              <v-chip size="small" color="primary" variant="tonal">
                {{ item.num_students ?? 0 }}
              </v-chip>
            </template>
          </template>
        </custom-data-table>
      </div>
    </custom-dialog>

    <!-- Add / Edit Committee Sub-Dialog -->
    <custom-dialog
      v-model="committeeFormDialog"
      width="480"
      height="auto"
      :title="committeeForm.id ? 'تعديل اللجنة الامتحانية' : 'إضافة لجنة امتحانية'"
      :subTitle="selectedCenter ? `${selectedCenter.name_ar} (${selectedCenter.code})` : ''"
    >
      <div class="pa-4">
        <v-row dense>
          <v-col cols="12" class="mb-2">
            <v-text-field
              v-model="committeeForm.name"
              label="اسم اللجنة (مثال: لجنة 1) *" :maxlength="100" :counter="100" :rules="[$required, $max_length(100)]"
              density="compact"
              variant="outlined"
              hide-details="auto"
              autofocus
            />
          </v-col>
          <v-col cols="12">
            <v-text-field
              v-model.number="committeeForm.num_students"
              label="عدد الطلاب"
              type="number"
              min="0"
              density="compact"
              variant="outlined"
              hide-details
            />
          </v-col>
        </v-row>
      </div>
      <template #actions>
        <custom-btn
          label="إلغاء"
          variant="outlined"
          color="primary"
          :click="() => committeeFormDialog = false"
        />
        <custom-btn
          type="add"
          :label="committeeForm.id ? 'حفظ التعديلات' : 'إضافة اللجنة'"
          color="primary"
          variant="flat"
          :loading="savingSubItem"
          :click="saveCommittee"
        />
      </template>
    </custom-dialog>
  </div>
</template>

<script>
export default {
  name: "ExamCentersView",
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
      committeesItems: { count: 0, results: [], pagination: { count: 0, current_page: 1, num_pages: 0 } },
      loadingCommittees: false,
      savingSubItem: false,
      committeeFormDialog: false,
      committeeForm: { id: null, name: "", num_students: 25 },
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
    committeeHeaders() {
      return [
        { title: "اسم اللجنة", key: "name", sortable: true },
        { title: "عدد الطلاب", key: "num_students", align: "center", sortable: true },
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
    async openDetailsDialog(center) {
      this.selectedCenter = center;
      this.committeesItems = { count: 0, results: [], pagination: { count: 0, current_page: 1, num_pages: 0 } };
      this.detailsDialog = true;
      await this.getCommitteesData();
    },
    normalizeTablePayload(res) {
      const d = res?.data;
      if (d && Array.isArray(d.results)) {
        return {
          ...d,
          pagination: d.pagination || { count: d.count ?? d.results.length, current_page: 1, num_pages: d.results.length ? 1 : 0 },
        };
      }
      if (d?.data && Array.isArray(d.data.results)) {
        return {
          ...d.data,
          pagination: d.data.pagination || { count: d.data.count ?? d.data.results.length, current_page: 1, num_pages: d.data.results.length ? 1 : 0 },
        };
      }
      const arr = Array.isArray(d) ? d : (Array.isArray(d?.data) ? d.data : []);
      return {
        count: arr.length,
        results: arr,
        pagination: { count: arr.length, current_page: 1, num_pages: arr.length ? 1 : 0 },
      };
    },
    async getCommitteesData(params = null) {
      if (!this.selectedCenter?.id) return;
      this.loadingCommittees = true;
      const queryParams = {
        page: 1,
        page_size: 10,
        hasPagination: true,
        ...(params?.params || params || {}),
        exam_center: this.selectedCenter.id,
      };
      try {
        const res = await this.$axios.get("api/academic/exam-committees/", { params: queryParams });
        this.committeesItems = this.normalizeTablePayload(res);
      } catch (err) {
        this.committeesItems = { count: 0, results: [], pagination: { count: 0, current_page: 1, num_pages: 0 } };
      } finally {
        this.loadingCommittees = false;
      }
    },
    openAddCommitteeDialog() {
      this.committeeForm = { id: null, name: "", num_students: 25 };
      this.committeeFormDialog = true;
    },
    openEditCommitteeDialog(item) {
      if (!item?.id) return;
      this.committeeForm = {
        id: item.id,
        name: item.name || "",
        num_students: item.num_students ?? 0,
      };
      this.committeeFormDialog = true;
    },
    async saveCommittee() {
      if (!this.committeeForm.name || !this.selectedCenter?.id) return;
      this.savingSubItem = true;
      const payload = {
        name: this.committeeForm.name,
        num_students: this.committeeForm.num_students || 0,
        exam_center: this.selectedCenter.id,
        academic_year: this.selectedCenter.academic_year,
      };
      try {
        if (this.committeeForm.id) {
          await this.$axios.patch(`api/academic/exam-committees/${this.committeeForm.id}/`, payload);
        } else {
          await this.$axios.post("api/academic/exam-committees/", payload);
        }
        this.committeeFormDialog = false;
        if (this.$refs.committeesTable?.fetchData) {
          await this.$refs.committeesTable.fetchData();
        } else {
          await this.getCommitteesData();
        }
      } catch (err) {
        const msg = err?.response?.data?.message || err?.response?.data?.name?.[0] || "تعذر حفظ بيانات اللجنة";
        this.$alert?.("errorData", { message: msg, title: "خطأ" });
      } finally {
        this.savingSubItem = false;
      }
    },
  },
};
</script>
<style scoped>
.committees-dialog-body :deep(.custom-data-table .v-data-table__th),
.committees-dialog-body :deep(.custom-data-table .v-data-table__th *),
.committees-dialog-body :deep(.custom-data-table tbody td),
.committees-dialog-body :deep(.custom-data-table tbody td span) { font-weight: 400 !important; }
</style>
