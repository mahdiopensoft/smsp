<template>
  <div>
    <add-exam-centers v-model="drawer" :data="data" :getData="getData" :items="items" />

    <filter-fields label="خيارات تصفية المراكز الامتحانية" class="main-card border-0 pa-5 rounded-2xl mb-6">
      <v-row dense class="align-center mb-1">
        <v-col cols="12" sm="6" md="3">
          <auto-list
            v-model="filterGovernorate"
            name="Governorate"
            placeholder="المحافظة"
            label="المحافظة"
            cols="12"
            :add="false"
            @update:model-value="onGovernorateChange"
          />
        </v-col>

        <v-col cols="12" sm="6" md="3">
          <auto-list
            v-model="filterDirectorate"
            name="Directorate"
            :param="filterGovernorate"
            :placeholder="filterGovernorate ? 'المديرية' : 'اختر المحافظة أولاً'"
            label="المديرية"
            cols="12"
            :add="false"
            :disabled="!filterGovernorate"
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
            type="show"
            label="تصفية"
            color="primary"
            class="font-weight-bold"
            :click="applyFilters"
          />
          <custom-btn
            type="cancel_filter"
            :click="resetFilters"
            variant="tonal"
            color="error"
            label="تفريغ"
            class="font-weight-bold"
          />
        </v-col>
      </v-row>
    </filter-fields>

    <custom-data-table
      v-bind="{
        headers,
        items,
        getData,
        create: createCenter,
        delItem: url,
        editItem,
      }"
      :hasFilter="false"
      :log="false"
      :restore="false"
      :actionList="(item) => ([
        { label: 'اللجان وتوزيع المدارس', icon: 'account-group-outline', color: 'teal', onClick: () => openDetailsDialog(item) },
        { label: 'تعديل المركز', icon: 'pencil-outline', color: 'primary', onClick: () => editItem(item) },
      ]).map((a) => ({ title_ar: a.label, title_en: a.label, click: a.onClick }))"
    >
      <template v-slot:item-slot="{ item, key }">
        <template v-if="key === 'name_ar'">
          <div class="font-weight-bold text-primary">{{ item.name_ar || '-' }}</div>
          <div class="text-caption text-medium-emphasis" v-if="item.organization_name">
            المقر: {{ item.organization_name }}
          </div>
        </template>

        <template v-else-if="key === 'code'">
          <span class="font-mono font-weight-bold">{{ item.code }}</span>
        </template>

        <template v-else-if="key === 'directorate_name'">
          <div>{{ item.directorate_name || item.governorate_name || '-' }}</div>
          <div class="text-caption text-medium-emphasis" v-if="item.directorate_name && item.governorate_name">
            {{ item.governorate_name }}
          </div>
        </template>

        <template v-else-if="key === 'is_active'">
          <v-chip size="small" :color="item.is_active ? 'success' : 'error'" variant="tonal" class="font-weight-bold">
            {{ item.is_active ? 'مفعل' : 'معطل' }}
          </v-chip>
        </template>
      </template>
    </custom-data-table>

    <custom-dialog
      v-model="detailsDialog"
      width="980"
      height="82vh"
      title="اللجان الامتحانية وتوزيع المدارس"
      :subTitle="selectedCenter ? `${selectedCenter.name_ar} (${selectedCenter.code})` : ''"
    >
      <div v-if="selectedCenter" class="pa-4">
        <v-tabs v-model="detailsTab" color="primary" class="mb-4 border-b">
          <v-tab value="committees">
            اللجان الامتحانية ({{ committeesItems.pagination?.count ?? committeesItems.count ?? committeesItems.results?.length ?? 0 }})
          </v-tab>
          <v-tab value="distributions">
            المدارس الموزعة ({{ distributionsItems.pagination?.count ?? distributionsItems.count ?? distributionsItems.results?.length ?? 0 }})
          </v-tab>
        </v-tabs>

        <v-window v-model="detailsTab">
          <v-window-item value="committees">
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
                  <span class="font-weight-bold">{{ item.name || '-' }}</span>
                </template>
                <template v-else-if="key === 'num_students'">
                  <v-chip size="small" color="primary" variant="tonal" class="font-weight-bold">
                    {{ item.num_students ?? 0 }}
                  </v-chip>
                </template>
              </template>
            </custom-data-table>
          </v-window-item>

          <v-window-item value="distributions">
            <custom-data-table
              ref="distributionsTable"
              v-bind="{
                headers: distributionHeaders,
                items: distributionsItems,
                getData: getDistributionsData,
                create: openAddDistributionDialog,
                editItem: openEditDistributionDialog,
                delItem: 'api/academic/school-center-distributions/',
              }"
              :customLoading="loadingDistributions"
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
                <template v-if="key === 'organization_name'">
                  <span class="font-weight-bold">{{ item.organization_name || '-' }}</span>
                </template>
                <template v-else-if="key === 'students_count'">
                  <v-chip size="small" color="primary" variant="tonal" class="font-weight-bold">
                    {{ item.students_count ?? 0 }}
                  </v-chip>
                </template>
              </template>
            </custom-data-table>
          </v-window-item>
        </v-window>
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
              label="اسم اللجنة (مثال: لجنة 1) *"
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

    <!-- Add / Edit School Distribution Sub-Dialog -->
    <custom-dialog
      v-model="distributionFormDialog"
      width="540"
      height="auto"
      :title="distributionForm.id ? 'تعديل توزيع المدرسة' : 'ربط مدرسة بالمركز الامتحاني'"
      :subTitle="selectedCenter ? `${selectedCenter.name_ar} (${selectedCenter.code})` : ''"
    >
      <div v-if="selectedCenter" class="pa-4">
        <v-row dense>
          <v-col cols="12" class="mb-2">
            <auto-list
              v-model="distributionForm.organization"
              name="Organization"
              :param="{ institution_type: 'school', governorate: selectedCenter.governorate || undefined, directorate: selectedCenter.directorate || undefined }"
              label="المدرسة *"
              placeholder="اختر المدرسة"
              cols="12"
              :add="false"
            />
          </v-col>
          <v-col cols="12">
            <v-text-field
              v-model.number="distributionForm.students_count"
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
          :click="() => distributionFormDialog = false"
        />
        <custom-btn
          type="add"
          :label="distributionForm.id ? 'حفظ التعديلات' : 'ربط المدرسة'"
          color="primary"
          variant="flat"
          :loading="savingSubItem"
          :click="saveDistribution"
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
      filterGovernorate: null,
      filterDirectorate: null,
      filterAcademicYear: null,
      filterActive: null,
      activeOptions: [
        { text: "الكل", value: null },
        { text: "مفعل فقط", value: true },
        { text: "معطل فقط", value: false },
      ],
      detailsDialog: false,
      selectedCenter: null,
      detailsTab: "committees",
      committeesItems: { count: 0, results: [], pagination: { count: 0, current_page: 1, num_pages: 0 } },
      distributionsItems: { count: 0, results: [], pagination: { count: 0, current_page: 1, num_pages: 0 } },
      loadingCommittees: false,
      loadingDistributions: false,
      savingSubItem: false,
      committeeFormDialog: false,
      committeeForm: { id: null, name: "", num_students: 25 },
      distributionFormDialog: false,
      distributionForm: { id: null, organization: null, students_count: 0 },
    };
  },
  computed: {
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
    distributionHeaders() {
      return [
        { title: "المدرسة", key: "organization_name", sortable: false },
        { title: "عدد الطلاب", key: "students_count", align: "center", sortable: true },
      ];
    },
  },
  created() {
    this.getData();
  },
  methods: {
    async getData(params = this.$params) {
      this.loading = true;
      const queryParams = { ...(params?.params || params || {}) };
      if (this.filterGovernorate) queryParams.governorate = this.filterGovernorate;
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
    },
    applyFilters() {
      this.getData();
    },
    resetFilters() {
      this.filterGovernorate = null;
      this.filterDirectorate = null;
      this.filterAcademicYear = null;
      this.filterActive = null;
      this.getData();
    },
    createCenter() {
      this.data = {};
      this.drawer = true;
    },
    editItem(item) {
      this.data = { ...item };
      this.drawer = true;
    },
    async openDetailsDialog(center) {
      this.selectedCenter = center;
      this.detailsTab = "committees";
      this.committeesItems = { count: 0, results: [], pagination: { count: 0, current_page: 1, num_pages: 0 } };
      this.distributionsItems = { count: 0, results: [], pagination: { count: 0, current_page: 1, num_pages: 0 } };
      this.detailsDialog = true;
      await Promise.all([
        this.getCommitteesData(),
        this.getDistributionsData(),
      ]);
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
    async getDistributionsData(params = null) {
      if (!this.selectedCenter?.id) return;
      this.loadingDistributions = true;
      const queryParams = {
        page: 1,
        page_size: 10,
        hasPagination: true,
        ...(params?.params || params || {}),
        exam_center: this.selectedCenter.id,
      };
      try {
        const res = await this.$axios.get("api/academic/school-center-distributions/", { params: queryParams });
        this.distributionsItems = this.normalizeTablePayload(res);
      } catch (err) {
        this.distributionsItems = { count: 0, results: [], pagination: { count: 0, current_page: 1, num_pages: 0 } };
      } finally {
        this.loadingDistributions = false;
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
    openAddDistributionDialog() {
      this.distributionForm = { id: null, organization: null, students_count: 0 };
      this.distributionFormDialog = true;
    },
    openEditDistributionDialog(item) {
      if (!item?.id) return;
      this.distributionForm = {
        id: item.id,
        organization: item.organization ?? null,
        students_count: item.students_count ?? 0,
      };
      this.distributionFormDialog = true;
    },
    async saveDistribution() {
      const orgId = typeof this.distributionForm.organization === "object"
        ? (this.distributionForm.organization?.id ?? this.distributionForm.organization?.value)
        : this.distributionForm.organization;
      if (!orgId || !this.selectedCenter?.id) return;
      this.savingSubItem = true;
      const payload = {
        exam_center: this.selectedCenter.id,
        academic_year: this.selectedCenter.academic_year,
        organization: orgId,
        students_count: this.distributionForm.students_count || 0,
      };
      try {
        if (this.distributionForm.id) {
          await this.$axios.patch(`api/academic/school-center-distributions/${this.distributionForm.id}/`, payload);
        } else {
          await this.$axios.post("api/academic/school-center-distributions/", payload);
        }
        this.distributionFormDialog = false;
        if (this.$refs.distributionsTable?.fetchData) {
          await this.$refs.distributionsTable.fetchData();
        } else {
          await this.getDistributionsData();
        }
      } catch (err) {
        const msg = err?.response?.data?.message || err?.response?.data?.non_field_errors?.[0] || "تعذر حفظ توزيع المدرسة";
        this.$alert?.("errorData", { message: msg, title: "خطأ" });
      } finally {
        this.savingSubItem = false;
      }
    },
  },
};
</script>
