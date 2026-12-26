<template>
  <div class="results-page pa-2">
    <grade-adjustment-dialog
      v-model="dialogOpen"
      :grade="selectedGrade"
      @saved="onAdjustmentSaved"
    />

    <div class="results-card pa-3 mb-4">
      <v-row dense align="center">
        <auto-list
          v-model="selectedExamId"
          name="ResultsEligibleExam"
          label="تصفية حسب الاختبار"
          :add="false"
          :resetIcon="true"
          hideDetails="auto"
          cols="6"
        />
        <v-col cols="12" md="2" class="d-flex justify-start py-2">
          <custom-btn type="filter"
            label="فلترة"

            color="primary"
            :loading="filtering"
            :click="applyFilter"
          />
        </v-col>
      </v-row>
      <v-alert
        v-if="appliedExamId && !filtering && gradesCount === 0"
        type="info"
        variant="tonal"
        density="compact"
        class="mt-3 text-caption"
      >
        لا توجد درجات مرصودة لهذا الاختبار بعد. يرجى إتمام الرصد أولاً من شاشة «رصد الدرجات» لتظهر هنا الدرجات القابلة للتظلم والتعديل.
      </v-alert>
    </div>

    <div class="results-card pa-3">
      <div class="tabs-bar mb-3">
        <button
          type="button"
          class="tab-pill"
          :class="{ 'tab-pill--active': activeTab === 'grades' }"
          @click="activeTab = 'grades'"
        >
          <v-icon size="17">mdi-file-document-edit-outline</v-icon>
          <span>فحص وتعديل الدرجات</span>
          <span class="tab-count font-mono">{{ gradesCount }}</span>
        </button>

        <button
          type="button"
          class="tab-pill"
          :class="{ 'tab-pill--active': activeTab === 'logs' }"
          @click="activeTab = 'logs'"
        >
          <v-icon size="17">mdi-history</v-icon>
          <span>سجل التظلمات والتعديلات</span>
          <span class="tab-count font-mono">{{ logsCount }}</span>
        </button>
      </div>

      <div v-show="activeTab === 'grades'">
        <custom-data-table
          ref="gradesTable"
          v-bind="{ items: gradeItems, getData: getGrades, headers: gradeHeaders, actionList: gradeActions }"
          :pagination="true"
          :hasFilter="false"
          :log="false"
          :restore="false"
          :canCreate="false"
          :canEdit="false"
          :canDelete="false"
        >
          <template #item-slot="{ item, key }">
            <template v-if="key === 'final_grade'">
              <span class="font-mono text-body-2">{{ item.final_grade }} / {{ item.component_max_grade }}</span>
            </template>
            <template v-else-if="key === 'lifecycle_status_display'">
              <v-chip size="x-small" variant="tonal" :color="lifecycleColor(item.lifecycle_status)" class="font-weight-medium">
                {{ item.lifecycle_status_display }}
              </v-chip>
            </template>
            <template v-else-if="key === 'adjustments_count'">
              <v-chip size="x-small" variant="tonal" :color="item.adjustments_count > 0 ? 'warning' : 'grey'" class="font-weight-medium">
                {{ item.adjustments_count || 0 }}
              </v-chip>
            </template>
          </template>
        </custom-data-table>
      </div>

      <div v-show="activeTab === 'logs'">
        <custom-data-table
          ref="logsTable"
          v-bind="{ items: logItems, getData: getLogs, headers: logHeaders }"
          :pagination="true"
          :hasFilter="false"
          :log="false"
          :restore="false"
          :canCreate="false"
          :canEdit="false"
          :canDelete="false"
        >
          <template #item-slot="{ item, key }">
            <template v-if="key === 'grade_diff'">
              <span class="font-mono text-body-2">{{ item.old_grade }} ← {{ item.new_grade }}</span>
            </template>
            <template v-else-if="key === 'status_diff'">
              <span class="text-caption">{{ item.old_status_display }} ← {{ item.new_status_display }}</span>
            </template>
            <template v-else-if="key === 'needs_redispatch'">
              <v-chip size="x-small" variant="tonal" :color="item.needs_redispatch ? 'warning' : 'grey'" class="font-weight-medium">
                {{ item.needs_redispatch ? 'يتطلب إعادة ترحيل' : 'قبل الترحيل' }}
              </v-chip>
            </template>
          </template>
        </custom-data-table>
      </div>
    </div>
  </div>
</template>

<script>
import { extractApiError, resultsService } from '@/services/resultsService'
import GradeAdjustmentDialog from './GradeAdjustmentDialog.vue'

export default {
  name: 'ResultsAdjustmentsView',
  components: { GradeAdjustmentDialog },
  data() {
    return {
      activeTab: 'grades',
      selectedExamId: null,
      appliedExamId: null,
      filtering: false,
      gradeItems: resultsService.emptyPage(),
      logItems: resultsService.emptyPage(),
      dialogOpen: false,
      selectedGrade: null,
    }
  },
  computed: {
    gradesCount() {
      return (
        this.gradeItems?.pagination?.count ??
        this.gradeItems?.count ??
        (Array.isArray(this.gradeItems?.results) ? this.gradeItems.results.length : 0)
      )
    },
    logsCount() {
      return (
        this.logItems?.pagination?.count ??
        this.logItems?.count ??
        (Array.isArray(this.logItems?.results) ? this.logItems.results.length : 0)
      )
    },
    gradeHeaders() {
      return [
        { title: 'رقم الجلوس', key: 'seat_number', sortable: true, width: '115px' },
        { title: 'اسم الطالب', key: 'student_name', sortable: true },
        { title: 'الاختبار', key: 'exam_title', sortable: true },
        { title: 'الدرجة المرصودة', key: 'final_grade', sortable: true, align: 'center', width: '130px' },
        { title: 'حالة المادة', key: 'subject_status_display', sortable: false, align: 'center', width: '110px' },
        { title: 'حالة الاعتماد', key: 'lifecycle_status_display', sortable: false, align: 'center', width: '130px' },
        { title: 'تعديلات', key: 'adjustments_count', sortable: false, align: 'center', width: '85px' },
      ]
    },
    logHeaders() {
      return [
        { title: 'رقم المحضر / القرار', key: 'decree_reference', sortable: true, width: '150px' },
        { title: 'رقم الجلوس', key: 'seat_number', sortable: true, width: '110px' },
        { title: 'اسم الطالب', key: 'student_name', sortable: false },
        { title: 'نوع التعديل', key: 'adjustment_type_display', sortable: false, width: '150px' },
        { title: 'تغيّر الدرجة', key: 'grade_diff', sortable: false, align: 'center', width: '130px' },
        { title: 'تغيّر الحالة', key: 'status_diff', sortable: false, width: '140px' },
        { title: 'السبب', key: 'reason', sortable: false },
        { title: 'إعادة الترحيل', key: 'needs_redispatch', sortable: false, align: 'center', width: '135px' },
        { title: 'المعدّل', key: 'changed_by_name', sortable: false, width: '115px' },
      ]
    },
  },
  mounted() {
    this.getLogs({ params: { page: 1, page_size: 10 } })
  },
  methods: {
    lifecycleColor(st) {
      return { POSTED: 'info', APPROVED: 'primary', DISPATCHED: 'success', REOPENED: 'warning' }[st] || 'grey'
    },
    gradeActions(item) {
      return [
        {
          title_ar: 'فحص الورقة وتعديل (تظلم)',
          title_en: 'Inspect & Adjust Grade',
          click: () => {
            this.selectedGrade = { ...item }
            this.dialogOpen = true
          },
        },
      ]
    },
    async applyFilter() {
      if (!this.selectedExamId && this.activeTab === 'grades') {
        this.$alert('warning', { title: 'تنبيه', message: 'يرجى اختيار الاختبار أولاً ثم الضغط على تصفية.' })
        return
      }
      this.appliedExamId = this.selectedExamId || null
      this.$refs.gradesTable?.resetPagination?.()
      this.$refs.logsTable?.resetPagination?.()
      this.filtering = true
      try {
        await Promise.all([
          this.getGrades({ params: { page: 1, page_size: 10 } }),
          this.getLogs({ params: { page: 1, page_size: 10 } }),
        ])
      } finally {
        this.filtering = false
      }
    },
    async getGrades(params = this.$params) {
      if (!this.appliedExamId) {
        this.gradeItems = resultsService.emptyPage()
        return { data: this.gradeItems }
      }
      try {
        const res = await resultsService.listPaged('student-grades/', params, { exam: this.appliedExamId })
        this.gradeItems = res?.data || resultsService.emptyPage()
        return res
      } catch (err) {
        this.gradeItems = resultsService.emptyPage()
        this.$alert('error', { title: 'تعذر تحميل الدرجات', message: extractApiError(err) })
        return { data: this.gradeItems }
      }
    },
    async getLogs(params = this.$params) {
      const extra = this.appliedExamId ? { exam: this.appliedExamId } : {}
      try {
        const res = await resultsService.listPaged('adjustments/', params, extra)
        this.logItems = res?.data || resultsService.emptyPage()
        return res
      } catch (err) {
        this.logItems = resultsService.emptyPage()
        this.$alert('error', { title: 'تعذر تحميل سجل التظلمات', message: extractApiError(err) })
        return { data: this.logItems }
      }
    },
    onAdjustmentSaved() {
      this.getGrades()
      this.getLogs()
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

.tabs-bar {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 4px;
  border-radius: 10px;
  background: rgba(var(--v-theme-on-surface), 0.04);
  border: 1px solid rgba(var(--v-theme-on-surface), 0.07);
}

.tab-pill {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 7px 14px;
  border-radius: 8px;
  border: none;
  background: transparent;
  color: rgba(var(--v-theme-on-surface), 0.72);
  font-size: 0.84rem;
  font-weight: 500;
  cursor: pointer;
  transition: background 0.18s ease, color 0.18s ease, box-shadow 0.18s ease;
}

.tab-pill:hover {
  color: rgba(var(--v-theme-on-surface), 0.95);
}

.tab-pill--active {
  background: rgb(var(--v-theme-surface));
  color: rgb(var(--v-theme-primary));
  box-shadow: 0 1px 4px rgba(15, 23, 42, 0.08);
}

.tab-count {
  font-size: 0.74rem;
  padding: 1px 7px;
  border-radius: 999px;
  background: rgba(var(--v-theme-on-surface), 0.07);
  color: rgba(var(--v-theme-on-surface), 0.75);
}

.tab-pill--active .tab-count {
  background: rgba(var(--v-theme-primary), 0.12);
  color: rgb(var(--v-theme-primary));
}
</style>
