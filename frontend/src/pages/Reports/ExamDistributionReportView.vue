<template>
  <div class="exam-distribution-report-page pa-4 pa-md-6">
    <report-page-skeleton v-if="initialLoading" :filter-cols="4" />
    <div v-show="!initialLoading">
    <filter-fields label="معايير التصفية والبحث في توزيع وإرسال الاختبارات" class="main-card border-0 pa-4 rounded-2xl mb-6 elevation-1">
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

        <auto-list
          v-model="filterExam"
          name="Exam"
          :param="examParam"
          placeholder="الاختبار"
          cols="3"
          :add="false"
          hide-details="auto"
        />

        <auto-list
          v-model="filterStatus"
          name="LocalTextOption"
          :objects="[
            { text: 'جميع الحالات', value: '' },
            { text: 'مسودة', value: 'draft' },
            { text: 'مجدول', value: 'scheduled' },
            { text: 'تم الإرسال', value: 'dispatched' },
            { text: 'متاح للطباعة', value: 'accessible' },
            { text: 'جاري حالياً', value: 'in_progress' },
            { text: 'مكتمل', value: 'completed' },
            { text: 'ملغي', value: 'cancelled' }
          ]"
          cols="3"
          label="الحالة"
          icon="check-circle-outline"
          :add="false"
          hide-details="auto"
        />

        <auto-list
          v-model="filterDeliveryMode"
          name="LocalTextOption"
          :objects="[
            { text: 'جميع الطرق', value: '' },
            { text: 'إلكتروني', value: 'cbt_online' },
            { text: 'ورقي (مطبوع OMR)', value: 'printed_omr' },
            { text: 'مدمج', value: 'hybrid' }
          ]"
          cols="3"
          label="طريقة التسليم"
          icon="truck-delivery-outline"
          :add="false"
          hide-details="auto"
        />

        <custom-date
          v-model="filterDateFrom"
          cols="3"
          label="من تاريخ الإرسال"
          hide-details="auto"
        />

        <custom-date
          v-model="filterDateTo"
          cols="3"
          label="إلى تاريخ الإرسال"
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
          <template v-else-if="key === 'status'">
            <v-chip
              :color="getStatusColor(item.status)"
              size="small"
              variant="tonal"
            >
              {{ getStatusLabel(item.status) }}
            </v-chip>
          </template>
          <template v-else-if="key === 'deliveryMode'">
            <span>{{ getDeliveryLabel(item.deliveryMode) }}</span>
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

// خيارات نوع المؤسسة بدون "الكل"
const filterInstitutionType = ref('school')

const filterExam = ref(null)
const filterStatus = ref('')
const filterDeliveryMode = ref('')
const filterDateFrom = ref(null)
const filterDateTo = ref(null)

const headers = [
  { title: 'عنوان الإرسال', key: 'title', sortable: true },
  { title: 'الاختبار', key: 'examTitle', sortable: true },
  { title: 'المادة', key: 'subject', sortable: true },
  { title: 'المستوى المستهدف', key: 'targetLevel', sortable: true, align: 'center' },
  { title: 'طريقة التسليم', key: 'deliveryMode', sortable: true, align: 'center' },
  { title: 'الحالة', key: 'status', sortable: true, align: 'center' },
  { title: 'تاريخ الإرسال', key: 'dispatchAt', sortable: true, align: 'center' },
  { title: 'بدء الاختبار', key: 'examStartAt', sortable: true, align: 'center' },
  { title: 'نهاية الاختبار', key: 'examEndAt', sortable: true, align: 'center' },
]

const examParam = computed(() => (filterInstitutionType.value && filterInstitutionType.value !== 'all') ? { institution_type: filterInstitutionType.value } : undefined)

const getStatusColor = (status) => {
  const map = { draft: 'grey', scheduled: 'info', dispatched: 'primary', accessible: 'info', in_progress: 'warning', completed: 'success', cancelled: 'error' }
  return map[status] || 'default'
}

const getStatusLabel = (status) => {
  const map = { draft: 'مسودة', scheduled: 'مجدول', dispatched: 'تم الإرسال', accessible: 'متاح للطباعة', in_progress: 'جاري حالياً', completed: 'مكتمل', cancelled: 'ملغي' }
  return map[status] || status
}

const getDeliveryLabel = (mode) => {
  const map = { cbt_online: 'إلكتروني', printed_omr: 'ورقي (مطبوع OMR)', online: 'إلكتروني', paper: 'ورقي', hybrid: 'مدمج' }
  return map[mode] || mode
}

const onInstitutionTypeChange = () => {
  filterExam.value = null
}

const buildParams = () => {
  const p = {}
  if (filterInstitutionType.value && filterInstitutionType.value !== 'all') {
    p.institution_type = filterInstitutionType.value
  }
  if (filterExam.value) p.exam = filterExam.value
  if (filterStatus.value) p.status = filterStatus.value
  if (filterDeliveryMode.value) p.delivery_mode = filterDeliveryMode.value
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

    const res = await reportsService.getExamDistributionReport(query)
    setResponse(res)
  } catch (e) {
    setResponse({ results: [], count: 0 })
    coreAlert('errorData', { message: e?.response?.data?.message || e?.response?.data?.detail || 'تعذر تحميل تقرير توزيع الاختبارات' })
  } finally {
    loading.value = false
  }
}

const resetFilters = () => {
  filterInstitutionType.value = 'school'
  filterExam.value = null
  filterStatus.value = ''
  filterDeliveryMode.value = ''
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
