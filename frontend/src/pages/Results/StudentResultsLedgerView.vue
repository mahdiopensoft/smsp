<template>
  <div class="results-page pa-2">
    <div class="results-card pa-3 mb-4">
      <v-row dense align="center">
        <auto-list
          v-model="filters.academic_year"
          name="AcademicYear"
          label="العام الدراسي"
          :add="false"
          :resetIcon="true"
          hideDetails="auto"
          cols="3"
        />
        <auto-list
          v-model="filters.exam"
          name="ResultsEligibleExam"
          label="الاختبار"
          :add="false"
          :resetIcon="true"
          hideDetails="auto"
          cols="3"
        />
        <auto-list
          v-model="filters.lifecycle_status"
          name="GradeLifecycleStatus"
          label="حالة الاعتماد"
          :add="false"
          :resetIcon="true"
          hideDetails="auto"
          cols="2"
        />
        <auto-list
          v-model="filters.is_pass"
          name="GradePassResult"
          label="النتيجة"
          :add="false"
          :resetIcon="true"
          hideDetails="auto"
          cols="2"
        />
        <v-col cols="12" md="2" class="d-flex justify-end py-2">
          <custom-btn type="filter"
            label="فلترة"

            color="primary"
            :loading="filtering"
            :click="applyFilters"
          />
        </v-col>
      </v-row>
      <v-alert
        v-if="!filtering && totalCount === 0"
        type="info"
        variant="tonal"
        density="compact"
        class="mt-3 text-caption"
      >
        لا توجد درجات مرصودة مطابقة حالياً. لعرض كشوف الدرجات، يرجى إتمام الرصد أولاً من شاشة «رصد الدرجات».
      </v-alert>
    </div>

    <div class="results-card pa-3">
      <custom-data-table
        ref="ledgerTable"
        v-bind="{ items, getData, headers }"
        :pagination="true"
        :hasFilter="false"
        :log="false"
        :restore="false"
        :canCreate="false"
        :canEdit="false"
        :canDelete="false"
      >
        <template #header-actions>
          <custom-btn
            label="تصدير الكشف (CSV)"
            icon="file-delimited-outline"
            color="primary"
            variant="tonal"
            :loading="exporting"
            :click="exportCsv"
          />
        </template>

        <template #item-slot="{ item, key }">
          <template v-if="key === 'final_grade'">
            <span class="font-mono text-body-2">{{ item.final_grade }} / {{ item.component_max_grade }}</span>
          </template>
          <template v-else-if="key === 'subject_status_display'">
            <v-chip size="x-small" variant="tonal" :color="Number(item.subject_status) === 0 ? 'info' : 'warning'" class="font-weight-medium">
              {{ item.subject_status_display }}
            </v-chip>
          </template>
          <template v-else-if="key === 'is_pass'">
            <v-chip size="x-small" variant="tonal" :color="item.is_pass ? 'success' : 'error'" class="font-weight-medium">
              {{ item.is_pass ? 'ناجح' : 'راسب' }}
            </v-chip>
          </template>
          <template v-else-if="key === 'lifecycle_status_display'">
            <v-chip size="x-small" variant="tonal" :color="lifecycleColor(item.lifecycle_status)" class="font-weight-medium">
              {{ item.lifecycle_status_display }}
            </v-chip>
          </template>
          <template v-else-if="key === 'receipt_code'">
            <span class="font-mono text-caption">{{ item.receipt_code || '—' }}</span>
          </template>
          <template v-else-if="key === 'integrity_hash'">
            <span class="font-mono text-caption text-medium-emphasis">
              {{ (item.integrity_hash || '').slice(0, 12) }}…
            </span>
          </template>
        </template>
      </custom-data-table>
    </div>
  </div>
</template>

<script>
import { extractApiError, resultsService } from '@/services/resultsService'

export default {
  name: 'StudentResultsLedgerView',
  data() {
    return {
      filtering: false,
      exporting: false,
      items: resultsService.emptyPage(),
      filters: {
        academic_year: null,
        exam: null,
        lifecycle_status: null,
        is_pass: null,
      },
      appliedFilters: {
        academic_year: null,
        exam: null,
        lifecycle_status: null,
        is_pass: null,
      },
    }
  },
  computed: {
    totalCount() {
      return this.items?.pagination?.count ?? this.items?.count ?? (Array.isArray(this.items?.results) ? this.items.results.length : 0)
    },
    headers() {
      return [
        { title: 'رقم الجلوس', key: 'seat_number', sortable: true, width: '110px' },
        { title: 'الرقم السري', key: 'secret_number', sortable: true, width: '105px' },
        { title: 'اسم الطالب', key: 'student_name', sortable: true },
        { title: 'الاختبار', key: 'exam_title', sortable: true },
        { title: 'المادة', key: 'subject_name', sortable: false, width: '120px' },
        { title: 'البند', key: 'distribution_plan_name', sortable: false, width: '125px' },
        { title: 'الدرجة', key: 'final_grade', sortable: true, align: 'center', width: '120px' },
        { title: 'حالة المادة', key: 'subject_status_display', sortable: false, align: 'center', width: '105px' },
        { title: 'النتيجة', key: 'is_pass', sortable: true, align: 'center', width: '85px' },
        { title: 'حالة الاعتماد', key: 'lifecycle_status_display', sortable: false, align: 'center', width: '125px' },
        { title: 'إيصال الكنترول', key: 'receipt_code', sortable: false, width: '145px' },
        { title: 'بصمة السلامة', key: 'integrity_hash', sortable: false, width: '115px' },
      ]
    },
  },
  mounted() {
    this.getData({ params: { page: 1, page_size: 10 } })
  },
  methods: {
    lifecycleColor(st) {
      return { POSTED: 'info', APPROVED: 'primary', DISPATCHED: 'success', REOPENED: 'warning' }[st] || 'grey'
    },
    activeParams() {
      const p = {}
      if (this.appliedFilters.academic_year) p.academic_year = this.appliedFilters.academic_year
      if (this.appliedFilters.exam) p.exam = this.appliedFilters.exam
      if (this.appliedFilters.lifecycle_status) p.lifecycle_status = this.appliedFilters.lifecycle_status
      if (this.appliedFilters.is_pass) p.is_pass = this.appliedFilters.is_pass
      return p
    },
    async applyFilters() {
      this.appliedFilters = { ...this.filters }
      this.$refs.ledgerTable?.resetPagination?.()
      this.filtering = true
      try {
        await this.getData({ params: { page: 1, page_size: 10 } })
      } finally {
        this.filtering = false
      }
    },
    async getData(params = this.$params) {
      try {
        const res = await resultsService.listPaged('student-grades/', params, this.activeParams())
        this.items = res?.data || resultsService.emptyPage()
        return res
      } catch (err) {
        this.items = resultsService.emptyPage()
        this.$alert('error', { title: 'تعذر تحميل كشف الدرجات', message: extractApiError(err) })
        return { data: this.items }
      }
    },
    async exportCsv() {
      this.exporting = true
      try {
        await resultsService.downloadGradesCsv(this.activeParams())
      } catch (err) {
        this.$alert('error', { title: 'تعذر تصدير الكشف', message: extractApiError(err) })
      } finally {
        this.exporting = false
      }
    },
  },
}
</script>

<style scoped>
.results-card {
  background: rgb(var(--v-theme-surface));
  border: 1px solid rgba(var(--v-theme-on-surface), 0.08);
  border-radius: 14px;
  box-shadow: 0 2px 10px rgba(15, 23, 42, 0.05);
}
</style>
