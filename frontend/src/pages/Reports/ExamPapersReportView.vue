<template>
  <div class="exam-papers-report-page pa-4 pa-md-6">
    <report-page-skeleton v-if="initialLoading" />
    <div v-show="!initialLoading">
    <filter-fields label="معايير التصفية والتقرير" class="main-card border-0 pa-4 rounded-2xl mb-6 elevation-1">
      <template #fields>
        <!-- 1. اختيار نوع المؤسسة التعليمية الموحد -->
        <auto-list
          v-model="filterInstitutionType"
          name="InstitutionType"
          label="نوع المؤسسة التعليمية"
          placeholder="نوع المؤسسة التعليمية"
          cols="3"
          :add="false"
          hide-details="auto"
          @update:model-value="onInstitutionTypeChange"
        />

        <!-- الظهور مشروط باختيار نوع المؤسسة -->
        <template v-if="filterInstitutionType === 'school' || !filterInstitutionType || filterInstitutionType === 'all'">
          <!-- 🏫 فلاتر المدارس -->
          <auto-list
            v-model="filterStage"
            name="Stage"
            placeholder="المرحلة الدراسية"
            cols="3"
            :add="false"
            hide-details="auto"
            @update:model-value="onStageChange"
          />
          <auto-list
            v-model="filterClassTrack"
            name="ClassTrackByStage"
            :param="filterStage"
            placeholder="الصف والمسار"
            cols="3"
            :add="false"
            :disabled="!filterStage"
            hide-details="auto"
            @update:model-value="onClassTrackChange"
          />
          <auto-list
            v-model="filterSubject"
            name="Subject"
            :param="subjectFilterParam"
            placeholder="المادة الدراسية"
            cols="3"
            :add="false"
            :disabled="!filterClassTrack"
            hide-details="auto"
            @update:model-value="onSubjectChange"
          />
        </template>

        <!-- 🎓 فلاتر الجامعات -->
        <template v-if="filterInstitutionType === 'university'">
          <auto-list
            v-model="filterCollege"
            name="College"
            placeholder="الكلية الجامعية"
            cols="3"
            :add="false"
            hide-details="auto"
            @update:model-value="onCollegeChange"
          />
          <auto-list
            v-model="filterDepartment"
            name="DepartmentByCollege"
            :param="filterCollege"
            placeholder="القسم الأكاديمي"
            cols="3"
            :add="false"
            :disabled="!filterCollege"
            hide-details="auto"
            @update:model-value="onDepartmentChange"
          />
          <auto-list
            v-model="filterSpecialization"
            name="Specialization"
            :param="filterDepartment"
            placeholder="التخصص والبرنامج"
            cols="3"
            :add="false"
            :disabled="!filterDepartment"
            hide-details="auto"
            @update:model-value="onSpecializationChange"
          />
          <auto-list
            v-model="filterSemesterSubject"
            name="SemesterSubject"
            :param="filterSpecialization"
            placeholder="مقرر الفصل الجامعي"
            cols="3"
            :add="false"
            :disabled="!filterSpecialization"
            hide-details="auto"
            @update:model-value="onSemesterSubjectChange"
          />
        </template>

        <!-- 🏢 فلاتر المعاهد والتدريب المهني -->
        <template v-if="filterInstitutionType === 'institute'">
          <auto-list
            v-model="filterInstituteField"
            name="InstituteField"
            placeholder="المجال المهني / التقني"
            cols="3"
            :add="false"
            hide-details="auto"
            @update:model-value="onInstituteFieldChange"
          />
          <auto-list
            v-model="filterInstituteEducationSystem"
            name="InstituteEducationSystem"
            :param="filterInstituteField"
            placeholder="نظام التعليم والتدريب"
            cols="3"
            :add="false"
            :disabled="!filterInstituteField"
            hide-details="auto"
            @update:model-value="onInstituteEducationSystemChange"
          />
          <auto-list
            v-model="filterInstituteSpecialization"
            name="InstituteSpecialization"
            :param="instituteSpecParam"
            placeholder="التخصص المهني"
            cols="3"
            :add="false"
            :disabled="!filterInstituteEducationSystem"
            hide-details="auto"
            @update:model-value="onInstituteSpecializationChange"
          />
          <auto-list
            v-model="filterInstituteSubject"
            name="InstituteSubject"
            :param="instituteSubjectParam"
            placeholder="المادة الدراسية للمعهد"
            cols="3"
            :add="false"
            hide-details="auto"
            @update:model-value="onInstituteSubjectChange"
          />
        </template>

        <auto-list
          v-model="filterExamId"
          name="Exam"
          :param="examParam"
          :key="JSON.stringify(examParam)"
          placeholder="الاختبار المستهدف"
          cols="3"
          :add="false"
          hide-details="auto"
        />

        <auto-list
          v-model="filterIsPresent"
          name="LocalTextOption"
          :objects="[
            { text: 'الكل', value: '' },
            { text: 'حاضر', value: 'present' },
            { text: 'حاضر (تم مسح الورقة)', value: 'scanned' },
            { text: 'مُسكَّن (بانتظار الاختبار/الرصد)', value: 'pending' },
            { text: 'مُسكَّن (لم تُطبع ورقته)', value: 'not_printed' },
            { text: 'غائب', value: 'absent' }
          ]"
          cols="3"
          label="حالة الحضور"
          icon="account-check-outline"
          :add="false"
          hide-details="auto"
        />

        <v-col cols="auto" class="d-flex align-center gap-2 py-2">
          <custom-btn type="filter" label="فلترة" color="primary" class="font-weight-bold px-5" :loading="loading" :click="applyFilters" />
          <custom-btn
            icon="filter-off"
            color="error"
            variant="tonal"
            :click="resetFilters"
            label="الغاء فلترة"
            class="font-weight-bold"
          />
        </v-col>
      </template>
    </filter-fields>

    <div class="main-card rounded-2xl overflow-hidden mb-6">
      <custom-data-table
        :items="items"
        :headers="headers"
        :getData="applyFilters"
        :customLoading="loading"
        :hasFilter="false"
        :log="false"
        :restore="false"
        :actions="false"
        :search="true"
        :numbering="true"
        :canPrintReport="true"
        class="bg-transparent"
      >
        <template v-slot:item-slot="{ item, key, index }">
          <template v-if="key === 'numbering'">
            <div class="d-flex justify-center align-center">
              <span class="font-weight-bold text-caption text-medium-emphasis">{{ ((items?.pagination?.current_page || 1) - 1) * (items?.pagination?.page_size || 20) + (index ?? 0) + 1 }}</span>
            </div>
          </template>
          <template v-else-if="key === 'isPresent'">
            <v-chip
              :color="item.attendanceColor || (item.isPresent === true ? 'success' : (item.isPresent === false ? 'error' : 'secondary'))"
              size="small"
              variant="tonal"
            >
              {{ item.attendanceLabel || (item.isPresent === true ? 'حاضر' : (item.isPresent === false ? 'غائب' : 'مُسكَّن (لم تُطبع ورقته)')) }}
            </v-chip>
          </template>
          <template v-else-if="key === 'barcodeHash'">
            <code class="text-caption font-mono">{{ item.barcodeHash }}</code>
          </template>
        </template>
      </custom-data-table>
    </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, getCurrentInstance } from 'vue'
import { reportsService } from '@/services/reportsService'
import { useReportPagination } from '@/composables/useReportPagination'
import ReportPageSkeleton from '@/components/common/ReportPageSkeleton.vue'

const instance = getCurrentInstance()
const coreAlert = (type, payload = {}) => {
  const fn = instance?.appContext?.config?.globalProperties?.$alert
  if (typeof fn === 'function') fn(type, payload)
}

const { loading, initialLoading, items, extractParams, setResponse, resetPagination } = useReportPagination(20)

const filterInstitutionType = ref('school')
const filterStage = ref(null)
const filterClassTrack = ref(null)
const filterCollege = ref(null)
const filterDepartment = ref(null)
const filterSpecialization = ref(null)
const filterSemesterSubject = ref(null)
const filterInstituteField = ref(null)
const filterInstituteEducationSystem = ref(null)
const filterInstituteSpecialization = ref(null)
const filterInstituteSubject = ref(null)
const filterSubject = ref(null)
const filterExamId = ref(null)
const filterIsPresent = ref('')
const filterSearch = ref('')

const subjectFilterParam = computed(() => {
  if (filterClassTrack.value) return { class_track: filterClassTrack.value }
  if (filterStage.value) return { stage: filterStage.value }
  return undefined
})

const instituteSpecParam = computed(() => {
  const p = {}
  if (filterInstituteField.value) p.field = filterInstituteField.value
  if (filterInstituteEducationSystem.value) p.education_system = filterInstituteEducationSystem.value
  return Object.keys(p).length ? p : null
})

const instituteSubjectParam = computed(() => {
  const p = {}
  if (filterInstituteField.value) p.field = filterInstituteField.value
  if (filterInstituteEducationSystem.value) p.education_system = filterInstituteEducationSystem.value
  if (filterInstituteSpecialization.value) p.specialization = filterInstituteSpecialization.value
  return Object.keys(p).length ? p : null
})

const examParam = computed(() => {
  const p = {}
  if (filterInstitutionType.value && filterInstitutionType.value !== 'all') p.institution_type = filterInstitutionType.value
  if (filterInstitutionType.value === 'university') {
    if (filterCollege.value) p.college = filterCollege.value
    if (filterDepartment.value) p.department = filterDepartment.value
    if (filterSpecialization.value) p.specialization = filterSpecialization.value
    if (filterSemesterSubject.value) p.semester_subject = filterSemesterSubject.value
  } else if (filterInstitutionType.value === 'institute') {
    if (filterInstituteField.value) p.field = filterInstituteField.value
    if (filterInstituteEducationSystem.value) p.education_system = filterInstituteEducationSystem.value
    if (filterInstituteSpecialization.value) p.specialization = filterInstituteSpecialization.value
    if (filterInstituteSubject.value) p.subject = filterInstituteSubject.value
  } else {
    if (filterStage.value) p.stage = filterStage.value
    if (filterClassTrack.value) p.class_track = filterClassTrack.value
    if (filterSubject.value) p.subject = filterSubject.value
  }
  return Object.keys(p).length ? p : null
})

const clearAcademicFilters = () => {
  filterStage.value = null; filterClassTrack.value = null
  filterCollege.value = null; filterDepartment.value = null
  filterSpecialization.value = null; filterSemesterSubject.value = null
  filterInstituteField.value = null; filterInstituteEducationSystem.value = null
  filterInstituteSpecialization.value = null; filterInstituteSubject.value = null
  filterSubject.value = null; filterExamId.value = null
}
const onInstitutionTypeChange = clearAcademicFilters
const onStageChange = () => { filterClassTrack.value = null; filterSubject.value = null; filterExamId.value = null }
const onClassTrackChange = () => { filterSubject.value = null; filterExamId.value = null }
const onSubjectChange = () => { filterExamId.value = null }
const onCollegeChange = () => { filterDepartment.value = null; filterSpecialization.value = null; filterSemesterSubject.value = null; filterExamId.value = null }
const onDepartmentChange = () => { filterSpecialization.value = null; filterSemesterSubject.value = null; filterExamId.value = null }
const onSpecializationChange = () => { filterSemesterSubject.value = null; filterExamId.value = null }
const onSemesterSubjectChange = () => { filterExamId.value = null }
const onInstituteFieldChange = () => { filterInstituteEducationSystem.value = null; filterInstituteSpecialization.value = null; filterInstituteSubject.value = null; filterExamId.value = null }
const onInstituteEducationSystemChange = () => { filterInstituteSpecialization.value = null; filterInstituteSubject.value = null; filterExamId.value = null }
const onInstituteSpecializationChange = () => { filterInstituteSubject.value = null; filterExamId.value = null }
const onInstituteSubjectChange = () => { filterExamId.value = null }

const headers = [
  { title: 'اسم الطالب', key: 'studentName', sortable: true },
  { title: 'رقم الجلوس / الرقم الأكاديمي', key: 'studentCode', sortable: true },
  { title: 'الاختبار', key: 'examTitle', sortable: true },
  { title: 'النموذج', key: 'versionLabel', sortable: true, align: 'center' },
  { title: 'المادة والصف', key: 'academicInfo', sortable: false },
  { title: 'عدد الأسئلة', key: 'totalQuestions', sortable: true, align: 'center' },
  { title: 'الدرجة الكلية', key: 'totalMarks', sortable: true, align: 'center' },
  { title: 'حاضر؟', key: 'isPresent', sortable: true, align: 'center' },
  { title: 'الباركود', key: 'barcodeHash', sortable: false },
]

const buildParams = () => {
  const p = {}
  if (filterInstitutionType.value && filterInstitutionType.value !== 'all') p.institution_type = filterInstitutionType.value
  if (filterInstitutionType.value === 'university') {
    if (filterCollege.value) p.college = filterCollege.value
    if (filterDepartment.value) p.department = filterDepartment.value
    if (filterSpecialization.value) p.specialization = filterSpecialization.value
    if (filterSemesterSubject.value) p.semester_subject = filterSemesterSubject.value
  } else if (filterInstitutionType.value === 'institute') {
    if (filterInstituteField.value) p.field = filterInstituteField.value
    if (filterInstituteEducationSystem.value) p.education_system = filterInstituteEducationSystem.value
    if (filterInstituteSpecialization.value) p.specialization = filterInstituteSpecialization.value
    if (filterInstituteSubject.value) p.subjectId = filterInstituteSubject.value
  } else {
    if (filterStage.value) p.stageId = filterStage.value
    if (filterClassTrack.value) p.classTrackId = filterClassTrack.value
    if (filterSubject.value) p.subjectId = filterSubject.value
  }
  if (filterExamId.value) p.examId = filterExamId.value
  if (filterIsPresent.value && filterIsPresent.value !== 'all') p.is_present = filterIsPresent.value
  if (filterSearch.value) p.search = filterSearch.value
  return p
}

const applyFilters = async (tableParams = {}) => {
  const p = extractParams(tableParams)
  loading.value = true
  try {
    const query = { ...buildParams(), page: p.page, page_size: p.page_size }
    if (p.search) query.search = p.search
    if (p.sort_by) query.sort_by = p.sort_by
    const res = await reportsService.getExamQualityReport(query)
    setResponse(res)
  } catch (e) {
    setResponse({ results: [], count: 0 })
    coreAlert('errorData', { message: e?.response?.data?.message || e?.response?.data?.detail || 'تعذر تحميل بيانات تقرير جودة الاختبار' })
  } finally {
    loading.value = false
  }
}

const resetFilters = () => {
  filterInstitutionType.value = 'school'
  clearAcademicFilters()
  filterIsPresent.value = ''
  filterSearch.value = ''
  resetPagination()
  applyFilters()
}

onMounted(applyFilters)
</script>

<style scoped>
.gap-2 {
  gap: 8px;
}
</style>
