<template>
  <div class="questions-detail-report-page pa-4 pa-md-6">
    <report-page-skeleton v-if="initialLoading" :filter-cols="8" />
    <div v-show="!initialLoading">
    <filter-fields label="معايير التصفية والبحث في بنك الأسئلة التفصيلي" class="main-card border-0 pa-4 rounded-2xl mb-6 elevation-1">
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

        <!-- الظهور مشروط باختيار نوع المؤسسة: إما مدارس أو جامعات أو معاهد -->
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
          <auto-list
            v-model="filterUnit"
            name="UnitBySubject"
            :param="unitFilterParam"
            placeholder="الوحدة الدراسية"
            cols="3"
            :add="false"
            :disabled="!filterSubject"
            hide-details="auto"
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
          <auto-list
            v-model="filterUnit"
            name="UnitBySubject"
            :param="unitFilterParam"
            placeholder="مفردة / موضوع المقرر"
            cols="3"
            :add="false"
            :disabled="!filterSemesterSubject"
            hide-details="auto"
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
          <auto-list
            v-model="filterUnit"
            name="UnitBySubject"
            :param="unitFilterParam"
            placeholder="الوحدة / التدريب العملي"
            cols="3"
            :add="false"
            :disabled="!filterInstituteSubject"
            hide-details="auto"
          />
        </template>

        <!-- خصائص السؤال المشتركة -->
        <auto-list
          v-model="filterQuestionType"
          name="LocalTextOption"
          :objects="questionTypeOptions"
          cols="3"
          label="نوع السؤال"
          icon="format-list-checks"
          :add="false"
          hide-details="auto"
        />

        <auto-list
          v-model="filterDifficulty"
          name="LocalTextOption"
          :objects="difficultyOptions"
          cols="3"
          label="مستوى الصعوبة"
          icon="speedometer"
          :add="false"
          hide-details="auto"
        />

        <auto-list
          v-model="filterBloomLevel"
          name="LocalTextOption"
          :objects="bloomOptions"
          cols="3"
          label="مستوى بلوم"
          icon="brain"
          :add="false"
          hide-details="auto"
        />

        <auto-list
          v-model="filterStatus"
          name="LocalTextOption"
          :objects="statusOptions"
          cols="3"
          label="حالة السؤال"
          icon="check-circle-outline"
          :add="false"
          hide-details="auto"
        />

        <!-- فلاتر التواريخ باستخدام CustomDate الموحد -->
        <custom-date
          v-model="filterDateFrom"
          label="من تاريخ"
          cols="3"
          hide-details="auto"
        />

        <custom-date
          v-model="filterDateTo"
          label="إلى تاريخ"
          cols="3"
          hide-details="auto"
        />

        <!-- أزرار الإجراءات الموحدة -->
        <v-col cols="auto" class="d-flex align-center gap-2 py-2">
          <custom-btn
            type="filter"
            label="فلترة"
            color="primary"
            class="font-weight-bold px-5"
            :loading="loading"
            :click="applyFilters"
          />
          <custom-btn
            icon="filter-off"
            variant="tonal"
            color="error"
            label="الغاء فلترة"
            class="font-weight-bold"
            :click="resetFilters"
          />
        </v-col>
      </template>
    </filter-fields>

    <!-- جدول بنك الأسئلة التفصيلي -->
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
          <template v-else-if="key === 'status'">
            <v-chip
              size="small"
              :color="getStatusColor(item.status)"
              variant="tonal"
              class="font-weight-medium"
            >
              {{ item.status || 'غير محدد' }}
            </v-chip>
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

const {
  loading,
  initialLoading,
  items,
  extractParams,
  setResponse,
  resetPagination
} = useReportPagination(20)

// خيارات نوع المؤسسة التعليمية - بدون خيار "الكل"
const filterInstitutionType = ref('school')

// خيارات أنواع الأسئلة والصعوبة وبلوم والحالة
const filterQuestionType = ref('')
const questionTypeOptions = [
  { text: 'جميع الأنواع', value: '' },
  { text: 'اختيار من متعدد', value: 'Single Choice' },
  { text: 'اختيار متعدد الإجابات', value: 'Multiple Choice' },
  { text: 'صح وخطأ', value: 'True/False' },
  { text: 'مقالي', value: 'Essay' },
  { text: 'ملء الفراغ', value: 'Fill in the Blanks' },
  { text: 'توافق', value: 'Matching' },
  { text: 'ترتيب', value: 'Ordering' },
  { text: 'دراسة حالة', value: 'Case Study' },
]

const filterDifficulty = ref('')
const difficultyOptions = [
  { text: 'جميع المستويات', value: '' },
  { text: 'سهل', value: '1' },
  { text: 'متوسط', value: '2' },
  { text: 'صعب', value: '3' },
]

const filterBloomLevel = ref('')
const bloomOptions = [
  { text: 'جميع المستويات', value: '' },
  { text: 'تذكر', value: 'تذكر' },
  { text: 'فهم', value: 'فهم' },
  { text: 'تطبيق', value: 'تطبيق' },
  { text: 'تحليل', value: 'تحليل' },
  { text: 'تقييم', value: 'تقييم' },
  { text: 'ابتكار', value: 'ابتكار' },
]

const filterStatus = ref('')
const statusOptions = [
  { text: 'جميع الحالات', value: '' },
  { text: 'مسودة', value: 'مسودة' },
  { text: 'قيد المراجعة', value: 'قيد المراجعة' },
  { text: 'معتمد', value: 'معتمد' },
  { text: 'مرفوض', value: 'مرفوض' },
  { text: 'مؤرشف', value: 'مؤرشف' },
  { text: 'غير مفعل', value: 'معطل' },
]

// فلاتر المدارس
const filterStage = ref(null)
const filterClassTrack = ref(null)

// فلاتر الجامعات
const filterCollege = ref(null)
const filterDepartment = ref(null)
const filterSpecialization = ref(null)
const filterSemesterSubject = ref(null)

// فلاتر المعاهد
const filterInstituteField = ref(null)
const filterInstituteEducationSystem = ref(null)
const filterInstituteSpecialization = ref(null)
const filterInstituteSubject = ref(null)

// فلاتر مشتركة
const filterSubject = ref(null)
const filterUnit = ref(null)
const filterDateFrom = ref(null)
const filterDateTo = ref(null)

// Computed Params for AutoLists (undefined loads all school subjects)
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

const unitFilterParam = computed(() => {
  if (filterInstitutionType.value === 'university') {
    return filterSemesterSubject.value ? { semester_subject: filterSemesterSubject.value } : null
  }
  if (filterInstitutionType.value === 'institute') {
    return filterInstituteSubject.value ? { institution_type: 'institute', institute_subject: filterInstituteSubject.value } : null
  }
  return filterSubject.value || null
})

// دوال تغيير وتصفير الفلاتر التابعة
const onInstitutionTypeChange = () => {
  filterStage.value = null
  filterClassTrack.value = null
  filterCollege.value = null
  filterDepartment.value = null
  filterSpecialization.value = null
  filterSemesterSubject.value = null
  filterInstituteField.value = null
  filterInstituteEducationSystem.value = null
  filterInstituteSpecialization.value = null
  filterInstituteSubject.value = null
  filterSubject.value = null
  filterUnit.value = null
}

const onStageChange = () => { filterClassTrack.value = null; filterSubject.value = null; filterUnit.value = null }
const onClassTrackChange = () => { filterSubject.value = null; filterUnit.value = null }
const onSubjectChange = () => { filterUnit.value = null }
const onCollegeChange = () => { filterDepartment.value = null; filterSpecialization.value = null; filterSemesterSubject.value = null; filterUnit.value = null }
const onDepartmentChange = () => { filterSpecialization.value = null; filterSemesterSubject.value = null; filterUnit.value = null }
const onSpecializationChange = () => { filterSemesterSubject.value = null; filterUnit.value = null }
const onSemesterSubjectChange = () => { filterUnit.value = null }
const onInstituteFieldChange = () => { filterInstituteEducationSystem.value = null; filterInstituteSpecialization.value = null; filterInstituteSubject.value = null; filterUnit.value = null }
const onInstituteEducationSystemChange = () => { filterInstituteSpecialization.value = null; filterInstituteSubject.value = null; filterUnit.value = null }
const onInstituteSpecializationChange = () => { filterInstituteSubject.value = null; filterUnit.value = null }
const onInstituteSubjectChange = () => { filterUnit.value = null }

// ألوان الحالة
const getStatusColor = (status) => {
  if (status === 'معتمد') return 'success'
  if (status === 'قيد المراجعة') return 'warning'
  if (status === 'مرفوض') return 'error'
  return 'default'
}

// أعمدة الجدول
const headers = [
  { title: 'نص السؤال (مختصر)', key: 'contentPreview', sortable: false },
  { title: 'نوع السؤال', key: 'questionType', sortable: true, align: 'center' },
  { title: 'الصعوبة', key: 'difficultyLabel', sortable: true, align: 'center' },
  { title: 'مستوى بلوم', key: 'bloomLevel', sortable: true, align: 'center' },
  { title: 'الحالة', key: 'status', sortable: true, align: 'center' },
  { title: 'المادة', key: 'subject', sortable: true },
  { title: 'الوحدة', key: 'unit', sortable: true },
  { title: 'الدرس', key: 'lesson', sortable: true },
  { title: 'المؤلف', key: 'author', sortable: true },
  { title: 'تاريخ الإنشاء', key: 'createdAt', sortable: true },
  { title: 'تاريخ الاعتماد', key: 'approvedAt', sortable: true },
]

// بناء معايير الفلترة وإرسال ما يخص النوع المحدد فقط
const buildParams = () => {
  const p = {}
  if (filterInstitutionType.value && filterInstitutionType.value !== 'all') {
    p.institution_type = filterInstitutionType.value
  }

  if (filterInstitutionType.value === 'school' || !filterInstitutionType.value || filterInstitutionType.value === 'all') {
    if (filterStage.value) p.stage = filterStage.value
    if (filterClassTrack.value) p.class_track = filterClassTrack.value
    if (filterSubject.value) p.subject = filterSubject.value
    if (filterUnit.value) p.unit = filterUnit.value
  } else if (filterInstitutionType.value === 'university') {
    if (filterCollege.value) p.college = filterCollege.value
    if (filterDepartment.value) p.department = filterDepartment.value
    if (filterSpecialization.value) p.specialization = filterSpecialization.value
    if (filterSemesterSubject.value) p.semester_subject = filterSemesterSubject.value
    if (filterUnit.value) p.unit = filterUnit.value
  } else if (filterInstitutionType.value === 'institute') {
    if (filterInstituteField.value) p.institute_field = filterInstituteField.value
    if (filterInstituteEducationSystem.value) p.institute_education_system = filterInstituteEducationSystem.value
    if (filterInstituteSpecialization.value) p.institute_specialization = filterInstituteSpecialization.value
    if (filterInstituteSubject.value) p.institute_subject = filterInstituteSubject.value
    if (filterUnit.value) p.unit = filterUnit.value
  }

  if (filterQuestionType.value) p.question_type = filterQuestionType.value
  if (filterDifficulty.value) p.difficulty = filterDifficulty.value
  if (filterBloomLevel.value) p.bloom_level = filterBloomLevel.value
  if (filterStatus.value) p.status = filterStatus.value
  if (filterDateFrom.value) p.date_from = filterDateFrom.value
  if (filterDateTo.value) p.date_to = filterDateTo.value
  return p
}

const applyFilters = async (tableParams = {}) => {
  const p = extractParams(tableParams)
  loading.value = true
  try {
    const query = {
      ...buildParams(),
      page: p.page,
      page_size: p.page_size,
    }
    if (p.search) query.search = p.search
    if (p.sort_by) query.sort_by = p.sort_by

    const res = await reportsService.getQuestionsDetailReport(query)
    setResponse(res)
  } catch (e) {
    setResponse({ results: [], count: 0 })
    coreAlert('errorData', { message: e?.response?.data?.message || e?.response?.data?.detail || 'تعذر تحميل تقرير الأسئلة التفصيلي' })
  } finally {
    loading.value = false
  }
}

const resetFilters = () => {
  filterInstitutionType.value = 'school'
  filterStage.value = null
  filterClassTrack.value = null
  filterCollege.value = null
  filterDepartment.value = null
  filterSpecialization.value = null
  filterSemesterSubject.value = null
  filterInstituteField.value = null
  filterInstituteEducationSystem.value = null
  filterInstituteSpecialization.value = null
  filterInstituteSubject.value = null
  filterSubject.value = null
  filterUnit.value = null
  filterQuestionType.value = ''
  filterDifficulty.value = ''
  filterBloomLevel.value = ''
  filterStatus.value = ''
  filterDateFrom.value = null
  filterDateTo.value = null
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
