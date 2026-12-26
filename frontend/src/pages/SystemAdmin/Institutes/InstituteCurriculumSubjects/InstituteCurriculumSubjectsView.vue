<template>
  <div>
    <add-institute-curriculum-subjects v-model="drawer" :data="data" :getData="getData" />

    <!-- Filters Bar -->
    <filter-fields label="خيارات التصفية والبحث" class="main-card border-0 pa-5 rounded-2xl mb-6">
      <v-row dense class="align-center">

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
            class="font-weight-bold flex-grow-1 mb-6"
          />
        </v-col>
      </v-row>
    </filter-fields>

    <!-- Data Table -->
    <custom-data-table
      actionList
      v-bind="{
        headers,
        items,
        getData,
        create: () => (drawer = true),
        delItem: url,
        editItem,
      }"
      :hasFilter="false"
      :log="false"
      :restore="false"
    >
      <template v-slot:item-slot="{ item, key }">
        <span v-if="key === 'is_active'">
          <v-chip
            :color="item.is_active ? 'success' : 'error'"
            size="small"
            class="font-weight-bold"
          >
            {{ item.is_active ? 'مفعل' : 'غير مفعل' }}
          </v-chip>
        </span>
        <span v-else-if="key === 'is_approved' || key === 'is_current' || key === 'is_graduated' || key === 'has_ministerial_exam' || key === 'is_ministerial_exam'">
          <v-chip
            :color="item[key] ? 'primary' : 'grey'"
            size="small"
            class="font-weight-bold"
          >
            {{ item[key] ? 'نعم' : 'لا' }}
          </v-chip>
        </span>
      </template>
    </custom-data-table>
  </div>
</template>

<script>
import shared from "external-components";
import AddInstituteCurriculumSubjects from "./AddInstituteCurriculumSubjects.vue";

export default {
  name: 'InstituteCurriculumSubjectsView',
  components: { AddInstituteCurriculumSubjects },
  data() {
    return {
      url: "api/academic/institutes/curriculum-subjects/",
      data: {},
      items: {},
      drawer: false,
      searchQuery: "",
      filterActive: null,
      activeOptions: [
        { text: "مفعل", value: true },
        { text: "غير مفعل", value: false },
      ],
    };
  },
  computed: {
    headers() {
      return [
        {"title": "الخطة الدراسية", "key": "curriculum_name", "sortable": true},
        {"title": "المادة الدراسية", "key": "subject_name", "sortable": true},
        {"title": "المستوى", "key": "level_name", "align": "center", "width": "120px"},
        {"title": "الفصل", "key": "semester_name", "align": "center", "width": "130px"},
        {"title": "جهة عقد الاختبار", "key": "exam_entity_display", "align": "center", "width": "140px"},
        {"title": "امتحان وزاري", "key": "is_ministerial_exam", "align": "center", "width": "120px"},
        {"title": "العظمى", "key": "max_score", "align": "center", "width": "90px"},
        {"title": "الصغرى", "key": "min_score", "align": "center", "width": "90px"},
        {"title": "الحالة", "key": "is_active", "width": "100px", "align": "center"}
      ];
    },
  },
  methods: {
    async getData(params = {}) {
      const queryParams = {
        ...params,
        search: this.searchQuery || undefined,
        is_active: this.filterActive !== null ? this.filterActive : undefined,
      };
      try {
        const response = await shared.getData({
          path: this.url,
          params: queryParams,
        });
        this.items = response;
      } catch (error) {
        console.error("Error fetching institutes-curriculum-subjects:", error);
      }
    },
    applyFilters() {
      this.getData();
    },
    resetFilters() {
      this.searchQuery = "";
      this.filterActive = null;
      this.getData();
    },
    editItem(item) {
      this.data = { ...item };
      this.drawer = true;
    },
  },
};
</script>

<style scoped>
.gap-2 {
  gap: 8px;
}
</style>
