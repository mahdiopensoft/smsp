<template>
  <div class="qb-exam-create-v4 exam-dispatch-page position-relative">
    <!-- Main 4-Step Connected Wizard Container (Identical to ExamCreateView) -->
    <div class="main-card rounded-2xl mb-4">
      <ExamWizardStepper
        :current-step="currentStep"
        :wizard-steps="wizardSteps"
        :wizard-progress-percentage="wizardProgressPercentage"
        :exam-title="selectedExam?.title || ''"
        :is-editing="true"
        :get-step-node-classes="getStepNodeClasses"
        :get-step-status="getStepStatus"
        @step-click="handleStepClick"
      />

      <div class="pa-5">
        <v-window v-model="currentStep" class="bg-transparent">
          <!-- STEP 1: SELECT APPROVED EXAM -->
          <v-window-item :value="1">
            <Step1SelectExam
              :institution-type-filter-tabs="institutionTypeFilterTabs"
              v-model:filter-exam-institution-type="filterExamInstitutionType"
              :filtered-available-exams="filteredAvailableExams"
              :wizard-exam-headers="wizardExamHeaders"
              :wizard-exams-table-items="wizardExamsTableItems"
              :get-wizard-exams-data="getWizardExamsData"
              :loading="loadingExams"
              :selected-exam="selectedExam"
              :validated-once="validatedStep1Once"
              :get-exam-active-distribution="getExamActiveDistribution"
              :get-pre-determined-scope-title="getPreDeterminedScopeTitle"
              @select-exam="selectExam"
              @open-live-monitor="openLiveMonitorFromActiveDist"
            />
          </v-window-item>

          <!-- STEP 2: TARGET INSTITUTIONS & SCHOOLS SCOPE -->
          <v-window-item :value="2">
            <Step2TargetScope
              :selected-exam="selectedExam"
              :is-school-target="isSchoolTarget"
              :total-resolved-schools-count="totalResolvedSchoolsCount"
              :governorates-list="governoratesList"
              :directorates-list="directoratesList"
              v-model:step2-filter-governorate="step2FilterGovernorate"
              v-model:step2-filter-directorate="step2FilterDirectorate"
              :school-table-headers="schoolTableHeaders"
              :resolved-schools-table-items="resolvedSchoolsTableItems"
              :get-resolved-schools-data="getResolvedSchoolsData"
              :loading-schools="loadingSchools"
              :get-pre-determined-scope-title="getPreDeterminedScopeTitle"
              @filter="() => getResolvedSchoolsData({ page: 1 })"
              @reset="resetStep2Filters"
            />
          </v-window-item>

          <!-- STEP 3: TIMING MILESTONES & SECURITY POLICIES -->
          <v-window-item :value="3">
            <Step3TimingSecurity
              :selected-exam="selectedExam"
              :total-resolved-schools-count="totalResolvedSchoolsCount"
              :dispatch-form="dispatchForm"
              v-model:active-section="activeStep3Section"
              :get-pre-determined-scope-title="getPreDeterminedScopeTitle"
              :format-date-time="formatDateTime"
              @apply-timing-preset="applyTimingPreset"
              @update-field="onUpdateDispatchField"
            />
          </v-window-item>

          <!-- STEP 4: SCHEDULED DISTRIBUTIONS REGISTRY & LIVE MONITOR -->
          <v-window-item :value="4">
            <Step4DispatchRegistry
              :institution-type-filter-options="institutionTypeFilterOptions"
              :target-level-filter-options="targetLevelFilterOptions"
              :status-filter-options="statusFilterOptions"
              v-model:filter-institution-type="filterInstitutionType"
              v-model:filter-target-level="filterTargetLevel"
              v-model:filter-status="filterStatus"
              :table-headers="tableHeaders"
              :table-items="tableItems"
              :get-data="getData"
              :loading="loading"
              :get-inst-type-label="getInstTypeLabel"
              :get-level-label="getLevelLabel"
              :format-date-time="formatDateTime"
              :get-status-color="getStatusColor"
              :get-status-label="getStatusLabel"
              @apply-filters="applyFilters"
              @reset-filters="resetFilters"
              @open-new-wizard="startNewDispatchFlow"
              @go-to-print="(item) => router.push({ path: '/omr-print-registry', query: { examId: item.exam } })"
              @open-live-monitor="openLiveMonitor"
              @prompt-force-unlock="promptForceUnlock"
              @prompt-cancel-dispatch="promptCancelDispatch"
            />
          </v-window-item>
        </v-window>
      </div>

      <!-- Unified Bottom Wizard Navigation Footer (Identical to ExamCreateView) -->
      <div class="wizard-footer d-flex align-center justify-space-between px-6 py-4 border-t-subtle">
        <custom-btn
          type="show"
          label="السابق"
          icon="mdi-arrow-right"
          color="medium-emphasis"
          variant="tonal"
          class="font-weight-bold px-5"
          :disabled="currentStep === 1 || saving"
          :click="prevStep"
        />

        <div class="d-none d-sm-flex align-center gap-3">
          <span class="text-caption font-weight-bold text-medium-emphasis">
            خطوة {{ currentStep }} من 4
          </span>
          <v-btn
            v-if="currentStep < 4"
            size="small"
            variant="text"
            color="primary"
            prepend-icon="mdi-radar"
            class="font-weight-bold text-caption"
            @click="goToRegistryStep"
          >
            سجل التوزيعات ({{ distributionsList.length }})
          </v-btn>
        </div>

        <custom-btn
          v-if="currentStep < 3"
          type="show"
          label="التالي"
          icon="mdi-arrow-left"
          color="primary"
          variant="flat"
          class="font-weight-bold px-8"
          elevation="2"
          :click="nextStep"
        />

        <custom-btn
          v-else-if="currentStep === 3"
          type="show"
          label="تأكيد وجدولة التصدير الآن"
          icon="mdi-check-decagram"
          color="success"
          variant="flat"
          class="font-weight-bold px-8 shadow-success"
          elevation="3"
          :loading="saving"
          :click="submitDispatch"
        />

        <custom-btn
          v-else
          type="show"
          label="جدولة توزيع جديد"
          icon="mdi-plus"
          color="primary"
          variant="flat"
          class="font-weight-bold px-8"
          elevation="2"
          :click="startNewDispatchFlow"
        />
      </div>
    </div>

    <!-- Operational Dialogs (Live Monitor, Force Unlock, Cancel) -->
    <DispatchDialogs
      v-model:show-live-monitor-dialog="showLiveMonitorDialog"
      :selected-monitor-distribution="selectedMonitorDistribution"
      :live-monitor-data="liveMonitorData"
      v-model:live-monitor-search-query="liveMonitorSearchQuery"
      v-model:live-monitor-filter-status="liveMonitorFilterStatus"
      v-model:show-simulator-panel="showSimulatorPanel"
      :simulator-form="simulatorForm"
      :simulator-result="simulatorResult"
      :simulating="simulating"
      :live-monitor-headers="liveMonitorHeaders"
      :live-monitor-schools-table-items="liveMonitorSchoolsTableItems"
      v-model:show-force-unlock-dialog="showForceUnlockDialog"
      :distribution-to-unlock="distributionToUnlock"
      :unlocking="unlocking"
      v-model:show-cancel-dialog="showCancelDialog"
      :distribution-to-cancel="distributionToCancel"
      v-model:cancel-reason="cancelReason"
      :cancelling="cancelling"
      :format-date-time="formatDateTime"
      @update-simulator-field="onUpdateSimulatorField"
      @clear-simulator-result="simulatorResult = null"
      @run-simulator="runSimulator"
      @export-csv="exportLiveMonitorCsv"
      @refresh-live-monitor="refreshLiveMonitor"
      @confirm-force-unlock="confirmForceUnlock"
      @confirm-cancel="confirmCancelDispatch"
    />
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted, getCurrentInstance } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { examsService } from '@/services/examsService'
import ExamWizardStepper from './components/exam_create/ExamWizardStepper.vue'
import Step1SelectExam from './components/exam_dispatch/Step1SelectExam.vue'
import Step2TargetScope from './components/exam_dispatch/Step2TargetScope.vue'
import Step3TimingSecurity from './components/exam_dispatch/Step3TimingSecurity.vue'
import Step4DispatchRegistry from './components/exam_dispatch/Step4DispatchRegistry.vue'
import DispatchDialogs from './components/exam_dispatch/DispatchDialogs.vue'

const { proxy } = getCurrentInstance()
const route = useRoute()
const router = useRouter()

// Wizard State
const currentStep = ref(1)
const activeStep3Section = ref(1)
const validatedStep1Once = ref(false)
const loading = ref(false)
const loadingExams = ref(false)
const loadingSchools = ref(false)
const saving = ref(false)

const wizardSteps = [
  { value: 1, title: 'اختيار الاختبار المعتمد', subtitle: 'تحديد القطاع والاختبار الجاهز', icon: 'mdi-file-document-check-outline' },
  { value: 2, title: 'نطاق المؤسسات المستهدفة', subtitle: 'حصر وتصفية المدارس والفروع', icon: 'mdi-domain' },
  { value: 3, title: 'جدول المواعيد والأمان', subtitle: 'المحطات الزمنية وسياسات التشفير', icon: 'mdi-shield-lock-outline' },
  { value: 4, title: 'سجل ومتابعة مهام التوزيع', subtitle: 'المتابعة الميدانية والطباعة', icon: 'mdi-radar' },
]

const wizardProgressPercentage = computed(() => ((currentStep.value - 1) / (wizardSteps.length - 1)) * 100)

// Registry Filters
const filterInstitutionType = ref(null)
const filterTargetLevel = ref(null)
const filterStatus = ref(null)

const institutionTypeFilterOptions = [
  { value: 'school', label: 'مدارس (التعليم العام)', icon: 'mdi-school-outline' },
  { value: 'university', label: 'جامعات (التعليم الجامعي)', icon: 'mdi-town-hall' },
  { value: 'institute', label: 'معاهد (التعليم المهني)', icon: 'mdi-tools' },
]
const targetLevelFilterOptions = [
  { value: 'ministry', label: 'الوزارة (شامل)' },
  { value: 'governorate', label: 'المحافظات' },
  { value: 'directorate', label: 'المديريات' },
  { value: 'school', label: 'مدارس محددة' },
]
const statusFilterOptions = [
  { value: 'scheduled', label: 'مجدول' },
  { value: 'dispatched', label: 'تم الإرسال' },
  { value: 'accessible', label: 'متاح للطباعة' },
  { value: 'in_progress', label: 'جاري الاختبار' },
  { value: 'completed', label: 'مكتمل' },
]

// Core Data
const distributionsList = ref([])
const availableExams = ref([])
const selectedExam = ref(null)
const filterExamInstitutionType = ref('school')
const selectedTargetLevel = ref('ministry')
const selectedOrgIds = ref([])
const resolvedSchools = ref([])
const totalResolvedSchoolsCount = ref(0)
const allResolvedSchoolIds = ref([])
const step2FilterGovernorate = ref(null)
const step2FilterDirectorate = ref(null)
const educationalOrgsList = ref([])

const dispatchForm = ref({
  title: '',
  dispatch_at: '',
  accessible_from: '',
  exam_start_at: '',
  exam_end_at: '',
  is_encrypted: true,
  auto_unlock: true,
  delivery_mode: 'printed_omr',
  notes: '',
})

const isSchoolTarget = computed(() => (selectedExam.value?.institution_type || filterExamInstitutionType.value || 'school') === 'school')

const filteredAvailableExams = computed(() =>
  availableExams.value.filter(e => (e.institution_type || 'school') === filterExamInstitutionType.value)
)

const institutionTypeFilterTabs = computed(() => [
  { value: 'school', label: 'المدارس', icon: 'mdi-school', count: availableExams.value.filter(e => (e.institution_type || 'school') === 'school').length },
  { value: 'university', label: 'الجامعات', icon: 'mdi-town-hall', count: availableExams.value.filter(e => e.institution_type === 'university').length },
  { value: 'institute', label: 'المعاهد', icon: 'mdi-tools', count: availableExams.value.filter(e => e.institution_type === 'institute').length },
])

const wizardExamHeaders = [
  { title: 'تحديد', key: 'select', sortable: false, width: '90px', align: 'center' },
  { title: 'الاختبار المعتمد', key: 'title', sortable: true },
  { title: 'المادة والعام', key: 'subject_name', sortable: true, width: '155px' },
  { title: 'النطاق والتفاصيل', key: 'target_scope_level', sortable: false, width: '140px' },
  { title: 'حالة التوزيع', key: 'distribution_status', sortable: false, width: '115px' },
]

const wizardExamsTableItems = computed(() => ({
  results: filteredAvailableExams.value,
  count: filteredAvailableExams.value.length,
  pagination: { count: filteredAvailableExams.value.length, current_page: 1, num_pages: 1 },
}))

const schoolTableHeaders = computed(() => {
  const cols = [
    { title: isSchoolTarget.value ? 'اسم المدرسة' : 'اسم المعهد / الجامعة', key: 'name_ar', sortable: true },
    { title: 'رقم الفرع', key: 'branch_no', sortable: true, width: '130px' },
    { title: 'المحافظة', key: 'governorate', sortable: true, width: '150px' },
  ]
  if (isSchoolTarget.value) cols.push({ title: 'المديرية', key: 'directorate', sortable: true, width: '150px' })
  cols.push({ title: 'حالة الجاهزية', key: 'status', sortable: false, width: '130px' })
  return cols
})

const resolvedSchoolsPagination = ref({ count: 0, current_page: 1, num_pages: 1, page_size: 10 })
const resolvedSchoolsTableItems = ref({ results: [], count: 0, pagination: { count: 0, current_page: 1, num_pages: 1, page_size: 10 } })

const tableHeaders = [
  { title: 'المهمة والاختبار', key: 'title', sortable: true },
  { title: 'القطاع', key: 'institution_type', sortable: true, width: '85px' },
  { title: 'المستوى', key: 'target_level', sortable: true, width: '115px' },
  { title: 'تقدم الاستلام', key: 'targeted_schools_count', sortable: true, width: '140px' },
  { title: 'الإتاحة والامتحان', key: 'accessible_from', sortable: true, width: '150px' },
  { title: 'الحالة', key: 'status', sortable: true, width: '105px' },
]

const liveMonitorHeaders = [
  { title: 'المدرسة المستهدفة', key: 'school_name_ar', sortable: true },
  { title: 'كود الفرع', key: 'school_branch_no', sortable: true },
  { title: 'المحافظة', key: 'governorate_name', sortable: true },
  { title: 'حالة الاستلام', key: 'is_received', sortable: true },
  { title: 'وقت الاستلام', key: 'received_at', sortable: true },
  { title: 'كراسات الأسئلة', key: 'printed_booklets_count', sortable: true },
  { title: 'أوراق OMR', key: 'printed_sheets_count', sortable: true },
  { title: 'الطلاب الحاضرين', key: 'students_attended_count', sortable: true },
  { title: 'رفع النتائج', key: 'results_synced_back', sortable: true },
]

const filteredDistributions = computed(() =>
  distributionsList.value.filter(d => {
    const instType = d.institution_type || d.target_system || d.exam?.institution_type || 'school'
    if (filterInstitutionType.value && instType !== filterInstitutionType.value) return false
    if (filterTargetLevel.value && d.target_level !== filterTargetLevel.value) return false
    if (filterStatus.value && d.status !== filterStatus.value) return false
    return true
  })
)

const tableItems = computed(() => ({
  results: filteredDistributions.value,
  count: filteredDistributions.value.length,
  pagination: { count: filteredDistributions.value.length, current_page: 1, num_pages: 1 },
}))

const governoratesList = computed(() =>
  educationalOrgsList.value
    .filter(org => Number(org.company_level) === 30)
    .map(org => ({ id: org.id, name: org.name_ar || org.name || org.name_en || '', name_ar: org.name_ar || org.name || '' }))
)

const directoratesList = computed(() =>
  educationalOrgsList.value
    .filter(org => {
      if (Number(org.company_level) !== 40) return false
      if (!step2FilterGovernorate.value) return true
      const pid = typeof org.fk_parent_organization === 'object' ? org.fk_parent_organization?.id : org.fk_parent_organization
      return Number(pid) === Number(step2FilterGovernorate.value)
    })
    .map(org => ({ id: org.id, name: org.name_ar || org.name || org.name_en || '', name_ar: org.name_ar || org.name || '' }))
)

// Dialog States
const showLiveMonitorDialog = ref(false)
const selectedMonitorDistribution = ref(null)
const liveMonitorData = ref(null)
const liveMonitorSearchQuery = ref('')
const liveMonitorFilterStatus = ref('all')
const showSimulatorPanel = ref(false)
const simulatorResult = ref(null)
const simulating = ref(false)
const simulatorForm = ref({ school_id: null, action_type: 'full_sync', printed_booklets: 120, printed_sheets: 120, attended_students: 118, sync_results: false })
const showForceUnlockDialog = ref(false)
const distributionToUnlock = ref(null)
const unlocking = ref(false)
const showCancelDialog = ref(false)
const distributionToCancel = ref(null)
const cancelReason = ref('')
const cancelling = ref(false)

const liveMonitorSchoolsTableItems = computed(() => {
  let list = liveMonitorData.value?.schools || []
  if (liveMonitorFilterStatus.value === 'received') list = list.filter(s => s.is_received)
  else if (liveMonitorFilterStatus.value === 'pending') list = list.filter(s => !s.is_received)
  if (liveMonitorSearchQuery.value) {
    const q = liveMonitorSearchQuery.value.toLowerCase().trim()
    list = list.filter(s =>
      (s.school_name_ar && s.school_name_ar.toLowerCase().includes(q)) ||
      (s.school_branch_no && String(s.school_branch_no).includes(q)) ||
      (s.governorate_name && s.governorate_name.toLowerCase().includes(q))
    )
  }
  return { results: list, count: list.length, pagination: { count: list.length, current_page: 1, num_pages: 1 } }
})

// Stepper Status Helpers (Identical visual contract to ExamCreateView)
const isExamReady = computed(() => Boolean(selectedExam.value) && !getExamActiveDistribution(selectedExam.value))

function getStepStatus(sVal) {
  if (sVal === 1) {
    if (currentStep.value === 1) {
      if (validatedStep1Once.value && !isExamReady.value) return { type: 'error', text: 'يرجى اختيار اختبار جاهز' }
      return { type: 'active', text: isExamReady.value ? 'تم التحديد (جاهز)' : 'اختر الاختبار المعتمد' }
    }
    return isExamReady.value ? { type: 'completed', text: 'تم اختيار الاختبار' } : { type: 'pending', text: 'في الانتظار' }
  }
  if (sVal === 2) {
    if (currentStep.value === 2) return { type: 'active', text: `${totalResolvedSchoolsCount.value} مؤسسة محصورة` }
    if (currentStep.value > 2 && isExamReady.value && totalResolvedSchoolsCount.value > 0) return { type: 'completed', text: `${totalResolvedSchoolsCount.value} مؤسسة جاهزة` }
    return { type: 'pending', text: 'في الانتظار' }
  }
  if (sVal === 3) {
    if (currentStep.value === 3) return { type: 'active', text: 'ضبط المواعيد والأمان' }
    if (currentStep.value > 3 && isExamReady.value) return { type: 'completed', text: 'جاهز للاعتماد' }
    return { type: 'pending', text: 'في الانتظار' }
  }
  if (currentStep.value === 4) return { type: 'active', text: `${distributionsList.value.length} مهمة مسجلة` }
  return { type: 'pending', text: `${distributionsList.value.length} مهمة` }
}

function getStepNodeClasses(sVal) {
  const status = getStepStatus(sVal).type
  return { 'is-active': status === 'active', 'is-completed': status === 'completed', 'is-error': status === 'error', 'is-pending': status === 'pending' }
}

function notify(message, type = 'success', title = '') {
  if (proxy?.$snack) {
    proxy.$snack(type === 'error' ? 'error' : (type === 'warning' ? 'warning' : 'add'), { message })
  } else if (proxy?.$alert) {
    proxy.$alert(type === 'error' ? 'errorData' : type, { title: title || 'توزيع الاختبارات', message })
  }
}

function handleStepClick(stepVal) {
  if (stepVal === 4) {
    goToRegistryStep()
    return
  }
  if (stepVal === 1) {
    currentStep.value = 1
    return
  }
  if (stepVal === 2) {
    validatedStep1Once.value = true
    if (!isExamReady.value) {
      notify('يرجى اختيار اختبار معتمد غير مجدول مسبقاً للمتابعة.', 'warning')
      return
    }
    currentStep.value = 2
    return
  }
  if (stepVal === 3) {
    validatedStep1Once.value = true
    if (!isExamReady.value) {
      notify('يرجى اختيار اختبار معتمد أولاً.', 'warning')
      return
    }
    if (totalResolvedSchoolsCount.value === 0) {
      notify('لا توجد مؤسسات محصورة ضمن النطاق المحدد حالياً.', 'warning')
      return
    }
    currentStep.value = 3
  }
}

function nextStep() {
  handleStepClick(currentStep.value + 1)
}

function prevStep() {
  if (currentStep.value === 4 && !isExamReady.value) {
    currentStep.value = 1
    return
  }
  if (currentStep.value > 1) currentStep.value -= 1
}

function goToRegistryStep() {
  currentStep.value = 4
  getData()
}

async function startNewDispatchFlow() {
  validatedStep1Once.value = false
  activeStep3Section.value = 1
  currentStep.value = 1
  if (availableExams.value.length === 0) await loadAuxiliaryData()
  const typed = availableExams.value.filter(e => (e.institution_type || 'school') === filterExamInstitutionType.value)
  const ready = typed.find(e => !getExamActiveDistribution(e)) || typed[0] || null
  if (ready) selectExam(ready)
  else {
    selectedExam.value = null
    dispatchForm.value.title = ''
  }
}

function onUpdateDispatchField({ key, value }) {
  dispatchForm.value[key] = value
}

function onUpdateSimulatorField({ key, value }) {
  simulatorForm.value[key] = value
}

// Lifecycle & Watchers
watch(filterExamInstitutionType, (newType) => {
  const matching = availableExams.value.filter(e => (e.institution_type || 'school') === newType)
  if (matching.length > 0) {
    const firstReady = matching.find(e => !getExamActiveDistribution(e)) || matching[0]
    if (!selectedExam.value || (selectedExam.value.institution_type || 'school') !== newType) {
      selectExam(firstReady)
    }
  } else {
    selectedExam.value = null
    dispatchForm.value.title = ''
  }
})

onMounted(async () => {
  initDefaultTimings()
  await Promise.all([loadAuxiliaryData(), loadEducationalHierarchy(), getData()])
  const preselectId = route.query?.examId ? Number(route.query.examId) : null
  if (preselectId) {
    const matched = availableExams.value.find(e => Number(e.id) === preselectId)
    if (matched) {
      filterExamInstitutionType.value = matched.institution_type || 'school'
      currentStep.value = 1
      selectExam(matched)
      return
    }
  }
  const typed = availableExams.value.filter(e => (e.institution_type || 'school') === filterExamInstitutionType.value)
  const firstReady = typed.find(e => !getExamActiveDistribution(e)) || typed[0] || null
  if (firstReady) selectExam(firstReady)
})

// API & Business Logic
async function getWizardExamsData() {
  return wizardExamsTableItems.value
}

function initDefaultTimings() {
  const now = new Date()
  const pad = (n) => String(n).padStart(2, '0')
  const toISO = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`
  dispatchForm.value.dispatch_at = toISO(new Date(now.getTime() + 10 * 60000))
  dispatchForm.value.accessible_from = toISO(new Date(now.getTime() + 60 * 60000))
  dispatchForm.value.exam_start_at = toISO(new Date(now.getTime() + 90 * 60000))
  dispatchForm.value.exam_end_at = toISO(new Date(now.getTime() + 210 * 60000))
}

async function getData(tableParams = null) {
  loading.value = true
  try {
    const queryParams = tableParams?.params ? { ...tableParams.params } : {}
    if (filterInstitutionType.value) queryParams.institution_type = filterInstitutionType.value
    if (filterTargetLevel.value) queryParams.target_level = filterTargetLevel.value
    if (filterStatus.value) queryParams.status = filterStatus.value
    const distData = await examsService.getDistributions(queryParams)
    distributionsList.value = distData.results || distData || []
    return tableItems.value
  } catch (err) {
    console.error('Error fetching distributions:', err)
    return { results: [], count: 0, pagination: { count: 0, current_page: 1, num_pages: 1 } }
  } finally {
    loading.value = false
  }
}

async function loadAuxiliaryData() {
  loadingExams.value = true
  try {
    const examsRes = await examsService.getArchivedExams({ limit: 100, page_size: 100, creation_mode: 'bank_generated', is_approved: 'true' })
    const rawList = examsRes.results || examsRes || []
    availableExams.value = rawList.filter(e => (e.is_approved === true || e.isApproved === true) && (e.creation_mode || 'bank_generated') === 'bank_generated')
  } catch (err) {
    console.error('Error loading approved exams:', err)
  } finally {
    loadingExams.value = false
  }
}

async function loadEducationalHierarchy() {
  try {
    const res = await examsService.getEducationalHierarchy()
    const data = res?.data || res?.results || (Array.isArray(res) ? res : [])
    educationalOrgsList.value = Array.isArray(data) ? data : []
  } catch (err) {
    console.error('Error loading educational hierarchy:', err)
  }
}

function selectExam(exam) {
  selectedExam.value = exam
  dispatchForm.value.title = `تصدير اختبار: ${exam.title}`
  step2FilterGovernorate.value = null
  step2FilterDirectorate.value = null

  if (exam.target_scope_level && exam.target_scope_level !== 'all') {
    selectedTargetLevel.value = exam.target_scope_level
    const scopes = exam.target_scopes_data || []
    if (scopes.length > 0) {
      if (exam.target_scope_level === 'governorate') selectedOrgIds.value = scopes.filter(s => s.governorate).map(s => s.governorate)
      else if (exam.target_scope_level === 'directorate') selectedOrgIds.value = scopes.filter(s => s.directorate).map(s => s.directorate)
      else if (exam.target_scope_level === 'school') selectedOrgIds.value = scopes.filter(s => s.organization).map(s => s.organization)
    } else if (exam.governorate) {
      selectedTargetLevel.value = 'governorate'
      selectedOrgIds.value = [exam.governorate]
    } else if (exam.directorate) {
      selectedTargetLevel.value = 'directorate'
      selectedOrgIds.value = [exam.directorate]
    } else {
      selectedOrgIds.value = []
    }
  } else if (exam.governorate) {
    selectedTargetLevel.value = 'governorate'
    selectedOrgIds.value = [exam.governorate]
  } else {
    selectedTargetLevel.value = 'ministry'
    selectedOrgIds.value = []
  }
  getResolvedSchoolsData({ page: 1 })
}

function resetStep2Filters() {
  step2FilterGovernorate.value = null
  step2FilterDirectorate.value = null
  getResolvedSchoolsData({ page: 1 })
}

async function getResolvedSchoolsData(tableParams = null) {
  loadingSchools.value = true
  try {
    const p = tableParams?.params || tableParams || {}
    const page = Number(p.page) || 1
    const pageSize = Number(p.page_size || p.limit || p.itemsPerPage) || resolvedSchoolsPagination.value.page_size || 10
    const payload = {
      target_level: selectedTargetLevel.value || 'ministry',
      selected_org_ids: selectedOrgIds.value || [],
      institution_type: selectedExam.value?.institution_type || filterExamInstitutionType.value || 'school',
      page,
      page_size: pageSize,
      limit: pageSize,
    }
    if (selectedExam.value?.id) payload.exam_id = selectedExam.value.id
    if (step2FilterGovernorate.value) payload.filter_governorate = step2FilterGovernorate.value
    if (isSchoolTarget.value && step2FilterDirectorate.value) payload.filter_directorate = step2FilterDirectorate.value

    const res = await examsService.resolveDistributionHierarchy(payload)
    const results = res?.results || res?.schools || (Array.isArray(res) ? res : [])
    const count = res?.count ?? res?.total_schools ?? results.length
    const numPages = res?.num_pages ?? Math.max(1, Math.ceil(count / pageSize))
    const currentPage = res?.current_page ?? page

    resolvedSchools.value = results
    totalResolvedSchoolsCount.value = count
    if (Array.isArray(res?.all_school_ids)) allResolvedSchoolIds.value = res.all_school_ids
    else if (results.length > 0) allResolvedSchoolIds.value = results.map(s => s.id)

    resolvedSchoolsPagination.value = { count, current_page: currentPage, num_pages: numPages, page_size: pageSize }
    resolvedSchoolsTableItems.value = { results, count, pagination: { count, current_page: currentPage, num_pages: numPages, page_size: pageSize } }
    return resolvedSchoolsTableItems.value
  } catch (err) {
    console.error('Error resolving target hierarchy:', err)
    resolvedSchoolsTableItems.value = { results: [], count: 0, pagination: { count: 0, current_page: 1, num_pages: 1, page_size: 10 } }
    return resolvedSchoolsTableItems.value
  } finally {
    loadingSchools.value = false
  }
}

function applyFilters() {
  return getData()
}

function resetFilters() {
  filterInstitutionType.value = null
  filterTargetLevel.value = null
  filterStatus.value = null
  return getData()
}

async function submitDispatch() {
  if (!selectedExam.value) return
  saving.value = true
  try {
    const payload = {
      exam_id: selectedExam.value.id,
      title: dispatchForm.value.title,
      target_level: selectedTargetLevel.value,
      target_system: selectedExam.value.institution_type || filterExamInstitutionType.value || 'school',
      delivery_mode: dispatchForm.value.delivery_mode,
      dispatch_at: dispatchForm.value.dispatch_at,
      accessible_from: dispatchForm.value.accessible_from,
      exam_start_at: dispatchForm.value.exam_start_at,
      exam_end_at: dispatchForm.value.exam_end_at,
      is_encrypted: dispatchForm.value.is_encrypted,
      auto_unlock: dispatchForm.value.auto_unlock,
      notes: dispatchForm.value.notes,
      selected_school_ids: allResolvedSchoolIds.value.length > 0 ? allResolvedSchoolIds.value : resolvedSchools.value.map(s => s.id),
    }
    const dispatchedExamId = selectedExam.value.id
    await examsService.createDispatch(payload)
    await getData()
    currentStep.value = 4
    notify('تمت جدولة التوزيع بنجاح — انتقل الاختبار تلقائياً إلى مركز الطباعة والمظاريف.', 'success')
    router.push({ path: '/omr-print-registry', query: { examId: dispatchedExamId } })
  } catch (err) {
    console.error('Error creating dispatch:', err)
    notify(err.response?.data?.message || err.message || 'فشل جدولة مهمة التوزيع', 'error')
  } finally {
    saving.value = false
  }
}

function applyTimingPreset(type) {
  const now = new Date()
  const pad = (n) => String(n).padStart(2, '0')
  const toISO = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`
  if (type === 'now') {
    dispatchForm.value.dispatch_at = toISO(now)
    dispatchForm.value.accessible_from = toISO(now)
    dispatchForm.value.exam_start_at = toISO(new Date(now.getTime() + 5 * 60000))
    dispatchForm.value.exam_end_at = toISO(new Date(now.getTime() + 125 * 60000))
  } else if (type === '2hours') {
    dispatchForm.value.dispatch_at = toISO(now)
    dispatchForm.value.accessible_from = toISO(new Date(now.getTime() + 60 * 60000))
    dispatchForm.value.exam_start_at = toISO(new Date(now.getTime() + 120 * 60000))
    dispatchForm.value.exam_end_at = toISO(new Date(now.getTime() + 240 * 60000))
  } else if (type === 'tomorrow_morning') {
    const tomorrow = new Date(now)
    tomorrow.setDate(tomorrow.getDate() + 1)
    const dispatchTime = new Date(now)
    dispatchTime.setHours(22, 0, 0, 0)
    const accessibleTime = new Date(tomorrow)
    accessibleTime.setHours(7, 0, 0, 0)
    const examStart = new Date(tomorrow)
    examStart.setHours(8, 0, 0, 0)
    const examEnd = new Date(tomorrow)
    examEnd.setHours(10, 0, 0, 0)
    dispatchForm.value.dispatch_at = toISO(dispatchTime)
    dispatchForm.value.accessible_from = toISO(accessibleTime)
    dispatchForm.value.exam_start_at = toISO(examStart)
    dispatchForm.value.exam_end_at = toISO(examEnd)
  }
}

// Live Monitor, Force Unlock & Cancel Actions
async function openLiveMonitor(item) {
  selectedMonitorDistribution.value = item
  showLiveMonitorDialog.value = true
  await refreshLiveMonitor()
}

function openLiveMonitorFromActiveDist(activeDist) {
  if (!activeDist) return
  const target = distributionsList.value.find(d => d.id === activeDist.id) || {
    id: activeDist.id,
    title: activeDist.title,
    status: activeDist.status,
    exam_unique_code: selectedExam.value?.uniqueCode || selectedExam.value?.unique_code,
  }
  openLiveMonitor(target)
}

async function refreshLiveMonitor() {
  if (!selectedMonitorDistribution.value) return liveMonitorSchoolsTableItems.value
  try {
    liveMonitorData.value = await examsService.getDistributionLiveStatus(selectedMonitorDistribution.value.id)
  } catch (err) {
    console.error('Error loading live monitor:', err)
  }
  return liveMonitorSchoolsTableItems.value
}

function promptForceUnlock(item) {
  distributionToUnlock.value = item
  showForceUnlockDialog.value = true
}

async function confirmForceUnlock() {
  if (!distributionToUnlock.value) return
  unlocking.value = true
  try {
    await examsService.forceUnlockDistribution(distributionToUnlock.value.id)
    showForceUnlockDialog.value = false
    notify('تم فك حجب الأسئلة بنجاح وإتاحتها للطباعة فوراً.', 'success')
    await getData()
    if (selectedMonitorDistribution.value?.id === distributionToUnlock.value.id) await refreshLiveMonitor()
  } catch (err) {
    console.error('Error in force unlock:', err)
    notify(`فشل فك الحجب: ${err.response?.data?.message || err.message}`, 'error')
  } finally {
    unlocking.value = false
  }
}

function promptCancelDispatch(item) {
  distributionToCancel.value = item
  cancelReason.value = ''
  showCancelDialog.value = true
}

async function confirmCancelDispatch() {
  if (!distributionToCancel.value) return
  cancelling.value = true
  try {
    await examsService.cancelDistribution(distributionToCancel.value.id, cancelReason.value)
    showCancelDialog.value = false
    notify('تم إلغاء مهمة التوزيع وحجب الأسئلة بنجاح.', 'success')
    await getData()
    if (selectedMonitorDistribution.value?.id === distributionToCancel.value.id) await refreshLiveMonitor()
  } catch (err) {
    console.error('Error cancelling dispatch:', err)
    notify(`فشل إلغاء المهمة: ${err.response?.data?.message || err.message}`, 'error')
  } finally {
    cancelling.value = false
  }
}

async function runSimulator() {
  if (!selectedMonitorDistribution.value || !simulatorForm.value.school_id) return
  simulating.value = true
  simulatorResult.value = null
  try {
    const res = await examsService.simulateSchoolSync(selectedMonitorDistribution.value.id, simulatorForm.value)
    simulatorResult.value = res
    notify(res.message || 'تمت محاكاة تفاعل المدرسة بنجاح.', 'success')
    await refreshLiveMonitor()
  } catch (err) {
    console.error('Error running simulator:', err)
    notify(`فشل تنفيذ المحاكاة: ${err.response?.data?.message || err.message}`, 'error')
  } finally {
    simulating.value = false
  }
}

function exportLiveMonitorCsv() {
  if (!liveMonitorData.value?.schools?.length) return
  const headers = ['اسم المدرسة', 'رقم الفرع', 'المحافظة', 'حالة الاستلام', 'وقت الاستلام', 'كراسات الأسئلة', 'أوراق OMR', 'الطلاب الحاضرين', 'رفع النتائج']
  const rows = liveMonitorData.value.schools.map(s => [
    `"${s.school_name_ar}"`, `"${s.school_branch_no}"`, `"${s.governorate_name}"`,
    s.is_received ? 'مستلم' : 'بانتظار السحب', s.received_at ? formatDateTime(s.received_at) : '-',
    s.printed_booklets_count || 0, s.printed_sheets_count || 0, s.students_attended_count || 0, s.results_synced_back ? 'نعم' : 'لا',
  ])
  const csv = '\uFEFF' + [headers.join(','), ...rows.map(r => r.join(','))].join('\n')
  const url = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8;' }))
  const a = document.createElement('a')
  a.href = url
  a.download = `live_dispatch_monitor_${selectedMonitorDistribution.value?.id || 'report'}.csv`
  a.click()
  URL.revokeObjectURL(url)
}

// Formatting Helpers
function getPreDeterminedScopeTitle(exam) {
  if (!exam) return '-'
  if (exam.target_scope_level === 'governorate') return 'محافظات محددة'
  if (exam.target_scope_level === 'directorate') return 'إدارات مديريات محددة'
  if (exam.target_scope_level === 'school') return 'مؤسسات / مدارس محددة'
  if (exam.governorate_name) {
    const gov = String(exam.governorate_name).trim()
    if (gov.includes('جميع') || gov.includes('كل') || gov.startsWith('محافظة')) return gov
    return `محافظة ${gov}`
  }
  return 'نطاق شامل (كافة مؤسسات الجمهورية)'
}

function getExamActiveDistribution(exam) {
  if (!exam) return null
  const activeStatuses = ['scheduled', 'dispatched', 'accessible', 'in_progress']
  if (exam.active_distribution && activeStatuses.includes(exam.active_distribution.status)) return exam.active_distribution
  const found = distributionsList.value.find(d => (d.exam === exam.id || d.exam_id === exam.id) && activeStatuses.includes(d.status))
  return found ? { id: found.id, title: found.title, status: found.status, status_display: getStatusLabel(found.status) } : null
}

function getInstTypeLabel(item) {
  const type = item.institution_type || item.target_system || item.exam?.institution_type || 'school'
  if (type === 'university') return 'جامعات'
  if (type === 'institute') return 'معاهد'
  return 'مدارس'
}

function getLevelLabel(level) {
  return { ministry: 'الوزارة (شامل)', governorate: 'المحافظات', directorate: 'المديريات', school: 'مدارس محددة' }[level] || level
}

function getStatusLabel(status) {
  return { draft: 'مسودة', scheduled: 'مجدول', dispatched: 'تم الإرسال', accessible: 'متاح للطباعة', in_progress: 'جاري الاختبار', completed: 'مكتمل', cancelled: 'ملغي' }[status] || status
}

function getStatusColor(status) {
  return { draft: 'secondary', scheduled: 'warning', dispatched: 'info', accessible: 'primary', in_progress: 'info', completed: 'success', cancelled: 'error' }[status] || 'secondary'
}

function formatDateTime(val) {
  if (!val) return '-'
  return new Date(val).toLocaleString('ar-YE', { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' })
}
</script>

<style lang="scss" src="./styles/exam_create.scss">
</style>
