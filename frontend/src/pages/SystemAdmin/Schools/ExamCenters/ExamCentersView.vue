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
      width="920"
      height="auto"
      title="اللجان الامتحانية وتوزيع المدارس"
      :subTitle="selectedCenter ? `${selectedCenter.name_ar} (${selectedCenter.code})` : ''"
    >
      <div v-if="selectedCenter" class="pa-4">
        <v-tabs v-model="detailsTab" color="primary" class="mb-4 border-b">
          <v-tab value="committees">اللجان الامتحانية ({{ committeesList.length }})</v-tab>
          <v-tab value="distributions">المدارس الموزعة ({{ distributionsList.length }})</v-tab>
        </v-tabs>

        <v-window v-model="detailsTab">
          <v-window-item value="committees">
            <v-row dense class="mb-3 align-center">
              <v-col cols="12" sm="5">
                <v-text-field v-model="newCommittee.name" label="اسم اللجنة (مثال: لجنة 1)" density="compact" variant="outlined" hide-details />
              </v-col>
              <v-col cols="12" sm="4">
                <v-text-field v-model.number="newCommittee.num_students" label="عدد الطلاب" type="number" density="compact" variant="outlined" hide-details />
              </v-col>
              <v-col cols="12" sm="3">
                <v-btn color="primary" block :loading="savingSubItem" @click="addCommittee">إضافة لجنة</v-btn>
              </v-col>
            </v-row>
            <v-table density="compact" class="border rounded-lg">
              <thead>
                <tr>
                  <th>اسم اللجنة</th>
                  <th class="text-center">عدد الطلاب</th>
                  <th class="text-center">حذف</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="cm in committeesList" :key="cm.id">
                  <td class="font-weight-bold">{{ cm.name }}</td>
                  <td class="text-center">{{ cm.num_students }}</td>
                  <td class="text-center">
                    <v-btn icon="mdi-delete-outline" size="x-small" color="error" variant="text" @click="deleteCommittee(cm.id)" />
                  </td>
                </tr>
                <tr v-if="!committeesList.length">
                  <td colspan="3" class="text-center text-medium-emphasis py-4">لا توجد لجان مضافة بعد</td>
                </tr>
              </tbody>
            </v-table>
          </v-window-item>

          <v-window-item value="distributions">
            <v-row dense class="mb-3 align-center">
              <v-col cols="12" sm="6">
                <auto-list
                  v-model="newDist.organization"
                  name="Organization"
                  :param="{ institution_type: 'school', governorate: selectedCenter.governorate || undefined, directorate: selectedCenter.directorate || undefined }"
                  label="المدرسة"
                  placeholder="اختر المدرسة"
                  cols="12"
                  :add="false"
                />
              </v-col>
              <v-col cols="12" sm="3">
                <v-text-field v-model.number="newDist.students_count" label="عدد الطلاب" type="number" density="compact" variant="outlined" hide-details />
              </v-col>
              <v-col cols="12" sm="3">
                <v-btn color="teal" block :loading="savingSubItem" @click="addDistribution">ربط المدرسة</v-btn>
              </v-col>
            </v-row>
            <v-table density="compact" class="border rounded-lg">
              <thead>
                <tr>
                  <th>المدرسة</th>
                  <th class="text-center">عدد الطلاب</th>
                  <th class="text-center">حذف</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="d in distributionsList" :key="d.id">
                  <td class="font-weight-bold">{{ d.organization_name }}</td>
                  <td class="text-center">{{ d.students_count }}</td>
                  <td class="text-center">
                    <v-btn icon="mdi-delete-outline" size="x-small" color="error" variant="text" @click="deleteDistribution(d.id)" />
                  </td>
                </tr>
                <tr v-if="!distributionsList.length">
                  <td colspan="3" class="text-center text-medium-emphasis py-4">لا توجد مدارس موزعة على هذا المركز بعد</td>
                </tr>
              </tbody>
            </v-table>
          </v-window-item>
        </v-window>
      </div>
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
      committeesList: [],
      distributionsList: [],
      savingSubItem: false,
      newCommittee: { name: "", num_students: 25 },
      newDist: { organization: null, students_count: 0 },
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
      this.detailsDialog = true;
      await this.loadCenterRelations();
    },
    async loadCenterRelations() {
      if (!this.selectedCenter?.id) return;
      const [cmRes, distRes] = await Promise.all([
        this.$axios.get("api/academic/exam-committees/all/", { params: { exam_center: this.selectedCenter.id } }),
        this.$axios.get("api/academic/school-center-distributions/all/", { params: { exam_center: this.selectedCenter.id } }),
      ]);
      this.committeesList = cmRes.data?.results || cmRes.data || [];
      this.distributionsList = distRes.data?.results || distRes.data || [];
    },
    async addCommittee() {
      if (!this.newCommittee.name || !this.selectedCenter?.id) return;
      this.savingSubItem = true;
      try {
        await this.$axios.post("api/academic/exam-committees/", {
          name: this.newCommittee.name,
          num_students: this.newCommittee.num_students || 0,
          exam_center: this.selectedCenter.id,
          academic_year: this.selectedCenter.academic_year,
        });
        this.newCommittee = { name: "", num_students: 25 };
        await this.loadCenterRelations();
      } finally {
        this.savingSubItem = false;
      }
    },
    async deleteCommittee(id) {
      await this.$axios.delete(`api/academic/exam-committees/${id}/`);
      await this.loadCenterRelations();
    },
    async addDistribution() {
      if (!this.newDist.organization || !this.selectedCenter?.id) return;
      this.savingSubItem = true;
      try {
        await this.$axios.post("api/academic/school-center-distributions/", {
          exam_center: this.selectedCenter.id,
          academic_year: this.selectedCenter.academic_year,
          organization: this.newDist.organization,
          students_count: this.newDist.students_count || 0,
        });
        this.newDist = { organization: null, students_count: 0 };
        await this.loadCenterRelations();
      } finally {
        this.savingSubItem = false;
      }
    },
    async deleteDistribution(id) {
      await this.$axios.delete(`api/academic/school-center-distributions/${id}/`);
      await this.loadCenterRelations();
    },
  },
};
</script>
