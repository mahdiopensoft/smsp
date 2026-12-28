<template>
  <div class="exam-students-roster-tab">
    <!-- Unified Filter Fields for Students (Backend Filtering) -->
    <filter-fields label="خيارات تصفية كشف الطلاب والبيانات الامتحانية" class="main-card border-0 pa-4 rounded-2xl mb-4">
      <template #fields>

        <!-- Model Code -->
        <auto-list
          v-model="filterModelCode"
          name="ExamHubModel"
          :objects="modelFilterOptions"
          label="النموذج الامتحاني"
          cols="3"
          :add="false"
          :clearable="false"
          @update:model-value="clearStudentTable"
        />

        <!-- Exam Center -->
        <auto-list
          v-if="!activeExam?.institution_type || activeExam.institution_type === 'school'"
          v-model="filterCenterId"
          name="ExamHubCenter"
          :objects="centerFilterOptions"
          label="المركز الامتحاني"
          cols="3"
          :add="false"
          :clearable="false"
          @update:model-value="onCenterFilterChange"
        />

        <!-- School Name -->
        <auto-list
          v-model="filterSchoolName"
          name="ExamHubSchool"
          :objects="schoolFilterOptions"
          cols="3"
          :label="schoolFieldLabel"
          :add="false"
          :clearable="false"
          @update:model-value="clearStudentTable"
        />

        <!-- Actions -->
        <v-col cols="auto" class="d-flex align-center gap-2 mb-6">
          <custom-btn
            type="filter"
            label="فلترة"
            color="primary"
            class="font-weight-bold px-5"
            :click="applyStudentFilters"
          />
          <custom-btn
            icon="filter-off"
            :click="resetStudentFilters"
            variant="tonal"
            color="error"
            label="الغاء فلترة"
            class="font-weight-bold"
          />
        </v-col>
      </template>
    </filter-fields>

    <!-- Students Unified Custom Data Table (Server-side Paginated) -->
    <div class="main-card rounded-2xl overflow-hidden mb-4">
      <custom-data-table
        v-bind="{
          items: studentTableItems,
          headers: studentHeaders,
          loading: loadingStudents,
        }"
        :getData="fetchExamStudents"
        :customLoading="loadingStudents"
        :hasFilter="false"
        :log="false"
        :restore="false"
        :showSelect="false"
      >
        <template v-slot:item-slot="{ item, key }">
          <!-- Seat Number -->
          <template v-if="key === 'seat_number'">
            <span class="font-mono text-primary">{{ item.seat_number }}</span>
          </template>

          <!-- Secret Number -->
          <template v-else-if="key === 'secret_number'">
            <span class="font-mono text-caption text-medium-emphasis">
              {{ item.secret_number || '—' }}
            </span>
          </template>

          <!-- Student Name -->
          <template v-else-if="key === 'student_name'">
            <span class="text-body-2">{{ item.student_name }}</span>
          </template>

          <!-- Exam Center (separate column) -->
          <template v-else-if="key === 'center_name'">
            <div class="text-caption">
              <div class="text-primary">{{ item.center_name || '—' }}</div>
              <div v-if="item.committee_name" class="text-medium-emphasis">{{ item.committee_name }}</div>
            </div>
          </template>

          <!-- School (separate column) -->
          <template v-else-if="key === 'school_name'">
            <div class="text-caption">
              <div class="text-on-surface">{{ item.school_name || '—' }}</div>
              <div v-if="item.governorate || item.directorate" class="text-medium-emphasis">{{ item.governorate }} - {{ item.directorate }}</div>
            </div>
          </template>

          <!-- Model Code -->
          <template v-else-if="key === 'model_code'">
            <span class="font-mono text-body-2">النموذج {{ item.model_code }}</span>
          </template>

          <!-- Barcode Value -->
          <template v-else-if="key === 'barcode_val'">
            <span class="font-mono text-caption text-medium-emphasis">{{ item.seat_number }}</span>
          </template>

          <!-- Attendance -->
          <template v-else-if="key === 'is_present'">
            <v-chip label size="x-small" :color="item.attendance_color || (item.is_present === true ? 'success' : (item.is_present === false ? 'error' : 'secondary'))" variant="tonal" class="text-no-wrap">
              {{ item.attendance_label || (item.is_present === true ? 'حاضر' : (item.is_present === false ? 'غائب' : 'مُسكَّن (لم تُطبع)')) }}
            </v-chip>
          </template>

          <!-- Actions -->
          
        </template>
      </custom-data-table>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted } from 'vue'
import api from '@/services/omr/client.js'

const props = defineProps({
  activeExam: { type: Object, default: () => ({}) },
  examDetails: { type: Object, default: () => ({}) },
  centerId: { type: [Number, String], default: null },
  directorateId: { type: [Number, String], default: null },
})

const loadingStudents = ref(false)
const totalStudentsCount = ref(0)
const availableSchools = ref([])
const availableCenters = ref([])
const schoolsByCenter = ref({})
const studentTableData = ref({ results: [], pagination: {} })

const studentSearchQuery = ref('')
const filterModelCode = ref('all')
const filterCenterId = ref(props.centerId ? String(props.centerId) : 'all')
const filterSchoolName = ref('all')

const schoolFieldLabel = computed(() => {
  const t = props.activeExam?.institution_type
  if (t === 'university') return 'الكلية / القسم'
  if (t === 'institute') return 'المعهد / التخصص'
  return 'المدرسة'
})

const centerFilterOptions = computed(() => {
  const opts = [{ title: 'كافة المراكز الامتحانية', value: 'all' }]
  availableCenters.value.forEach(c => {
    const label = c.code ? `${c.name} (${c.code})` : c.name
    opts.push({ title: label, value: String(c.id) })
  })
  return opts
})

const onCenterFilterChange = () => {
  if (filterCenterId.value && filterCenterId.value !== 'all') {
    const allowed = schoolsByCenter.value[String(filterCenterId.value)] || []
    if (filterSchoolName.value !== 'all' && !allowed.includes(filterSchoolName.value)) {
      filterSchoolName.value = 'all'
    }
  }
  clearStudentTable()
}

const modelFilterOptions = computed(() => {
  const opts = [{ title: 'كافة النماذج', value: 'all' }]
  if (props.examDetails?.versions && Array.isArray(props.examDetails.versions)) {
    props.examDetails.versions.forEach(v => {
      opts.push({ title: `النموذج ${v.versionCode}`, value: v.versionCode })
    })
  }
  return opts
})

const schoolFilterOptions = computed(() => {
  const opts = [{ title: 'كافة المدارس', value: 'all' }]
  if (filterCenterId.value && filterCenterId.value !== 'all') {
    const scoped = schoolsByCenter.value[String(filterCenterId.value)] || []
    scoped.forEach(s => opts.push({ title: s, value: s }))
    return opts
  }
  if (availableSchools.value && availableSchools.value.length) {
    availableSchools.value.forEach(s => opts.push({ title: s, value: s }))
  } else if (props.examDetails?.registered_students && Array.isArray(props.examDetails.registered_students)) {
    const set = new Set()
    props.examDetails.registered_students.forEach(st => {
      if (st.school_name) set.add(st.school_name)
    })
    set.forEach(s => opts.push({ title: s, value: s }))
  }
  return opts
})

const studentHeaders = computed(() => {
  const isSchool = !props.activeExam?.institution_type || props.activeExam.institution_type === 'school'
  const cols = [
    { title: 'رقم الجلوس', key: 'seat_number', sortable: false, width: '110px' },
    { title: 'الرقم السري', key: 'secret_number', sortable: false, width: '100px' },
    { title: 'اسم الطالب', key: 'student_name', sortable: false },
  ]
  if (isSchool) {
    cols.push({ title: 'المركز الامتحاني', key: 'center_name', sortable: false })
  }
  cols.push(
    { title: schoolFieldLabel.value, key: 'school_name', sortable: false },
    { title: 'النموذج', key: 'model_code', sortable: false, width: '95px' },
    { title: 'الباركود', key: 'barcode_val', sortable: false, width: '90px' },
    { title: 'حالة الحضور', key: 'is_present', sortable: false, width: '165px' },
  )
  return cols
})

const studentTableItems = computed(() => {
  return studentTableData.value
})

const clearStudentTable = () => {
  studentTableData.value = { results: [], pagination: { count: 0, total: 0, num_pages: 1, current_page: 1, page_size: 10 } }
  totalStudentsCount.value = 0
}

const applyStudentFilters = () => {
  fetchExamStudents({ page: 1 })
}

const resetStudentFilters = () => {
  studentSearchQuery.value = ''
  filterModelCode.value = 'all'
  filterCenterId.value = 'all'
  filterSchoolName.value = 'all'
  fetchExamStudents({ page: 1 })
}

const fetchExamStudents = async (tableParams = null) => {
  if (!props.activeExam?.id) return
  loadingStudents.value = true
  try {
    let queryParams = {}
    if (tableParams && tableParams.params) {
      queryParams = { ...tableParams.params }
    } else if (tableParams && typeof tableParams === 'object' && ('page' in tableParams || 'page_size' in tableParams || 'perPage' in tableParams)) {
      queryParams = { ...tableParams }
    } else {
      queryParams = { page: 1, page_size: 10 }
    }

    if (studentSearchQuery.value && studentSearchQuery.value.trim()) {
      queryParams.search = studentSearchQuery.value.trim()
    }
    if (filterModelCode.value && filterModelCode.value !== 'all') {
      queryParams.version = filterModelCode.value
    }
    if (filterCenterId.value && filterCenterId.value !== 'all') {
      queryParams.center_id = filterCenterId.value
    }
    if (filterSchoolName.value && filterSchoolName.value !== 'all') {
      queryParams.school = filterSchoolName.value
    }
    if (props.directorateId) {
      queryParams.directorate_id = props.directorateId
    }

    const resp = await api.get(`/api/omr/exam-linking/${props.activeExam.id}/students/`, { params: queryParams })
    const data = resp.data || {}
    const results = data.results || data.students || []
    const pagination = data.pagination || {
      count: data.count || results.length,
      current_page: queryParams.page || 1,
      num_pages: Math.ceil((data.count || results.length) / (queryParams.page_size || queryParams.perPage || 10)) || 1,
      page_size: queryParams.page_size || queryParams.perPage || 10,
      total: data.count || results.length,
    }

    studentTableData.value = {
      ...data,
      results,
      pagination,
    }
    totalStudentsCount.value = pagination.count || data.count || 0

    if (data.schools && Array.isArray(data.schools) && data.schools.length) {
      availableSchools.value = data.schools
    }
    if (data.centers && Array.isArray(data.centers)) {
      availableCenters.value = data.centers
    }
    if (data.schools_by_center && typeof data.schools_by_center === 'object') {
      schoolsByCenter.value = data.schools_by_center
    }
    return studentTableData.value
  } catch (err) {
    console.error('Failed to load exam students from backend:', err)
  } finally {
    loadingStudents.value = false
  }
}

watch(() => props.centerId, (val) => {
  filterCenterId.value = val ? String(val) : 'all'
  filterSchoolName.value = 'all'
  if (props.activeExam?.id) fetchExamStudents({ page: 1 })
})

onMounted(() => {
  if (props.activeExam?.id) {
    fetchExamStudents({ page: 1 })
  }
})

defineExpose({
  fetchExamStudents,
  totalStudentsCount,
})
</script>

<style scoped>
.main-card {
  background: rgb(var(--v-theme-surface)) !important;
  border: 1px solid rgba(var(--v-border-color), 0.12);
  box-shadow: 0 4px 15px rgba(0, 0, 0, 0.03);
}
.unified-table-chip {
  border-radius: 6px !important;
  font-weight: 700 !important;
}
.font-mono {
  font-family: monospace, monospace;
}
.gap-1 { gap: 4px; }
.gap-2 { gap: 8px; }
.gap-3 { gap: 12px; }
</style>
