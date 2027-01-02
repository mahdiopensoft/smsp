<template>
  <div class="results-page pa-2">
    <div class="results-card pa-3 mb-4">
      <v-row dense align="center">
        <auto-list
          v-model="selectedExamId"
          name="ResultsEligibleExam"
          label="الاختبار المدرسي الوزاري"
          :add="false"
          :resetIcon="true"
          hideDetails="auto"
          cols="5"
          @update:model-value="onExamSelected"
        />
        <auto-list
          v-model="selectedPlanId"
          name="ResultsDistributionPlan"
          label="بند توزيع الامتحان النهائي (من نظام الدرجات)"
          :param="selectedExamId || undefined"
          :add="false"
          :resetIcon="true"
          :disabled="!selectedExamId"
          hideDetails="auto"
          cols="5"
          @itemsShow="onPlansLoaded"
        />
        <v-col cols="12" md="2" class="d-flex justify-end py-2">
          <custom-btn type="filter"
            label="فلترة"

            color="primary"
            :loading="filtering"
            :click="applyFilter"
          />
        </v-col>
      </v-row>

      <template v-if="readiness">
        <div class="readiness-strip mt-3">
          <div class="readiness-cell">
            <span class="cell-label">درجة الاختبار</span>
            <span class="cell-value font-mono">{{ readiness.exam_max_score }}</span>
          </div>
          <div v-if="readiness.plan_max_score !== null" class="readiness-cell">
            <span class="cell-label">درجة البند</span>
            <span
              class="cell-value font-mono d-inline-flex align-center gap-1"
              :class="readiness.score_match_ok ? 'text-primary' : 'text-error'"
            >
              {{ readiness.plan_max_score }}
              <v-icon size="15">
                {{ readiness.score_match_ok ? 'mdi-check-circle-outline' : 'mdi-close-circle-outline' }}
              </v-icon>
            </span>
          </div>
          <div class="readiness-cell">
            <span class="cell-label">المسكّنون</span>
            <span class="cell-value font-mono">{{ readiness.total_registered }}</span>
          </div>
          <div class="readiness-cell">
            <span class="cell-label">لم تُسحب أوراقهم</span>
            <span class="cell-value font-mono" :class="(readiness.unscanned_students_count || 0) > 0 ? 'text-error' : ''">
              {{ readiness.unscanned_students_count || 0 }}
            </span>
            <span v-if="(readiness.unscanned_envelopes_count || 0) > 0" class="text-caption text-medium-emphasis">
              {{ readiness.unscanned_envelopes_count }} مظروف
            </span>
          </div>
          <div class="readiness-cell">
            <span class="cell-label">لم تُصحّح</span>
            <span class="cell-value font-mono" :class="(readiness.ungraded_submissions_count || 0) > 0 ? 'text-warning' : ''">
              {{ readiness.ungraded_submissions_count || 0 }}
            </span>
          </div>
          <div class="readiness-cell">
            <span class="cell-label">أوراق مصححة</span>
            <span class="cell-value font-mono">{{ readiness.completed_submissions }}</span>
          </div>
          <div class="readiness-cell">
            <span class="cell-label">قيد المراجعة</span>
            <span
              class="cell-value font-mono"
              :class="readiness.pending_review_count > 0 ? 'text-warning' : ''"
            >
              {{ readiness.pending_review_count }}
            </span>
          </div>
          <div class="readiness-cell">
            <span class="cell-label">غير مرحّلة</span>
            <span
              class="cell-value font-mono"
              :class="(readiness.not_dispatched_count || 0) > 0 ? 'text-warning' : ''"
            >
              {{ readiness.not_dispatched_count || 0 }}
            </span>
          </div>
          <div class="readiness-cell">
            <span class="cell-label">غير مربوطة</span>
            <span
              class="cell-value font-mono"
              :class="readiness.unmatched_count > 0 ? 'text-error' : ''"
            >
              {{ readiness.unmatched_count }}
            </span>
          </div>
          <div class="readiness-cell">
            <span class="cell-label">الغياب الحقيقي</span>
            <span class="cell-value font-mono">{{ readiness.absent_expected_count }}</span>
          </div>
          <div class="readiness-cell">
            <span class="cell-label">المرصود حالياً</span>
            <span class="cell-value font-mono text-primary">{{ readiness.posted_count }}</span>
          </div>
        </div>

        <div class="readiness-options mt-3 px-3 py-1 d-flex align-center justify-space-between flex-wrap gap-2">
          <v-checkbox
            v-model="includeAbsent"
            label="تضمين الغائبين والحالات الخاصة (غائب / محروم / مؤجل) عند الرصد"
            color="primary"
            density="compact"
            hide-details
            @update:model-value="onIncludeAbsentChange"
          />
          <span v-if="readiness.plan_max_score !== null" class="text-caption text-medium-emphasis">
            {{ readiness.score_match_ok ? 'تطابق تام بين درجة الاختبار وبند التوزيع' : 'عدم تطابق بين درجة الاختبار وبند التوزيع' }}
          </span>
        </div>

        <v-alert
          v-if="readiness.blockers && readiness.blockers.length"
          type="warning"
          variant="tonal"
          density="compact"
          class="mt-3 rounded-lg blocker-alert"
        >
          <div class="text-body-2 font-weight-medium mb-1 blocker-alert-title">متطلبات يجب استيفاؤها قبل الرصد:</div>
          <ul class="ps-4 mb-0 text-caption blocker-alert-list">
            <li v-for="(b, idx) in readiness.blockers" :key="idx">{{ b }}</li>
          </ul>
        </v-alert>
      </template>
    </div>

    <div class="results-card pa-3">
      <custom-data-table
        ref="postingTable"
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
            label="رصد الدرجات في الدفتر الرسمي"
            icon="content-save-check-outline"
            color="primary"
            :loading="posting"
            :disabled="!readiness || !readiness.can_post"
            :click="executePosting"
          />
        </template>

        <template #item-slot="{ item, key }">
          <template v-if="key === 'final_grade'">
            <span class="font-mono text-body-2">
              {{ item.final_grade }} / {{ item.component_max_grade }}
            </span>
          </template>
          <template v-else-if="key === 'subject_status_display'">
            <v-chip
              size="x-small"
              variant="tonal"
              :color="Number(item.subject_status) === 0 ? 'info' : 'warning'"
              class="font-weight-medium"
            >
              {{ item.subject_status_display }}
            </v-chip>
          </template>
          <template v-else-if="key === 'is_pass_label'">
            <v-chip
              size="x-small"
              variant="tonal"
              :color="item.is_pass ? 'success' : 'error'"
              class="font-weight-medium"
            >
              {{ item.is_pass_label }}
            </v-chip>
          </template>
          <template v-else-if="key === 'lifecycle_status_display'">
            <v-chip
              size="x-small"
              variant="tonal"
              :color="lifecycleColor(item.lifecycle_status)"
              class="font-weight-medium"
            >
              {{ item.lifecycle_status_display }}
            </v-chip>
          </template>
        </template>
      </custom-data-table>
    </div>
  </div>
</template>

<script>
import { extractApiError, resultsService } from '@/services/resultsService'

export default {
  name: 'ResultsPostingView',
  data() {
    return {
      selectedExamId: null,
      selectedPlanId: null,
      appliedExamId: null,
      appliedPlanId: null,
      readiness: null,
      includeAbsent: true,
      filtering: false,
      posting: false,
      items: resultsService.emptyPage(),
    }
  },
  computed: {
    headers() {
      return [
        { title: 'رقم الجلوس', key: 'seat_number', sortable: true, width: '120px' },
        { title: 'الرقم السري', key: 'secret_number', sortable: true, width: '115px' },
        { title: 'اسم الطالب', key: 'student_name', sortable: true },
        { title: 'الخيارات', key: 'raw_mcq_score', sortable: true, align: 'center', width: '95px' },
        { title: 'المقالي', key: 'raw_essay_score', sortable: true, align: 'center', width: '90px' },
        { title: 'الدرجة المرصودة', key: 'final_grade', sortable: true, align: 'center', width: '135px' },
        { title: 'حالة المادة', key: 'subject_status_display', sortable: false, align: 'center', width: '115px' },
        { title: 'النتيجة', key: 'is_pass_label', sortable: false, align: 'center', width: '95px' },
        { title: 'حالة الاعتماد', key: 'lifecycle_status_display', sortable: false, align: 'center', width: '135px' },
      ]
    },
  },
  methods: {
    lifecycleColor(st) {
      return { PREVIEW: 'grey', POSTED: 'info', APPROVED: 'primary', DISPATCHED: 'success', REOPENED: 'warning' }[st] || 'grey'
    },
    onExamSelected() {
      this.selectedPlanId = null
    },
    onPlansLoaded(plans) {
      if (!this.selectedExamId || this.selectedPlanId || !Array.isArray(plans) || !plans.length) return
      const matched = plans.find((p) => p.exact_match) || plans[0]
      if (matched) this.selectedPlanId = matched.id
    },
    async applyFilter() {
      if (!this.selectedExamId) {
        this.$alert('warning', { title: 'تنبيه', message: 'يرجى اختيار الاختبار المدرسي الوزاري أولاً ثم الضغط على تصفية.' })
        return
      }
      this.appliedExamId = this.selectedExamId
      this.appliedPlanId = this.selectedPlanId
      this.$refs.postingTable?.resetPagination?.()
      this.filtering = true
      try {
        await Promise.all([this.loadReadiness(), this.getData({ params: { page: 1, page_size: 10 } })])
      } finally {
        this.filtering = false
      }
    },
    onIncludeAbsentChange() {
      if (this.appliedExamId) this.getData({ params: { page: 1, page_size: 10 } })
    },
    async loadReadiness() {
      if (!this.appliedExamId) return
      try {
        this.readiness = await resultsService.getReadiness(this.appliedExamId, this.appliedPlanId)
      } catch (err) {
        this.$alert('error', { title: 'تعذر فحص الجاهزية', message: extractApiError(err) })
      }
    },
    async executePosting() {
      if (!this.appliedExamId || !this.appliedPlanId) return
      this.posting = true
      try {
        const res = await resultsService.postExamGrades({
          exam_id: this.appliedExamId,
          distribution_plan_id: this.appliedPlanId,
          include_absent: this.includeAbsent,
        })
        this.$alert('success', { title: 'تم الرصد الرسمي', message: res.message })
        await Promise.all([this.loadReadiness(), this.getData({ params: { page: 1, page_size: 10 } })])
      } catch (err) {
        this.$alert('error', { title: 'تعذر رصد الدرجات', message: extractApiError(err) })
      } finally {
        this.posting = false
      }
    },
    async getData(params = this.$params) {
      if (!this.appliedExamId) {
        this.items = resultsService.emptyPage()
        return { data: this.items }
      }
      const res = await resultsService.listPaged('student-grades/posting-preview/', params, {
        exam_id: this.appliedExamId,
        distribution_plan_id: this.appliedPlanId,
        include_absent: this.includeAbsent,
      })
      const rawPage = res?.data || resultsService.emptyPage()
      this.items = {
        ...rawPage,
        results: (rawPage.results || []).map((row) => ({
          ...row,
          is_pass_label: row.is_pass ? 'ناجح' : 'راسب',
        })),
      }
      return { ...res, data: this.items }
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

.readiness-strip {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(115px, 1fr));
  border: 1px solid rgba(var(--v-theme-on-surface), 0.08);
  border-radius: 10px;
  background: rgba(var(--v-theme-on-surface), 0.02);
  overflow: hidden;
}

.readiness-cell {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 10px 12px;
  gap: 3px;
  border-inline-end: 1px solid rgba(var(--v-theme-on-surface), 0.07);
}

.readiness-cell:last-child {
  border-inline-end: none;
}

.cell-label {
  font-size: 0.72rem;
  color: rgba(var(--v-theme-on-surface), 0.76);
}

.blocker-alert {
  border-inline-start: 4px solid rgb(var(--v-theme-warning));
}

.blocker-alert-title,
.blocker-alert-list {
  color: rgba(var(--v-theme-on-surface), 0.92);
}

.cell-value {
  font-size: 0.95rem;
  font-weight: 600;
  color: rgba(var(--v-theme-on-surface), 0.9);
}

.readiness-options {
  border: 1px solid rgba(var(--v-theme-on-surface), 0.07);
  border-radius: 10px;
  background: rgba(var(--v-theme-on-surface), 0.015);
}
</style>
