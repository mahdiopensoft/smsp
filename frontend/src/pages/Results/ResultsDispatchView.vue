<template>
  <div class="results-page pa-2">
    <div class="results-card pa-3 mb-4">
      <v-row dense align="center">
        <auto-list
          v-model="selectedExamId"
          name="ResultsEligibleExam"
          label="اختر الاختبار للاعتماد والترحيل"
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

      <div v-if="summary" class="summary-strip mt-3">
        <div class="summary-cell">
          <span class="cell-label">إجمالي الدفتر</span>
          <span class="cell-value font-mono">{{ summary.total || 0 }}</span>
        </div>
        <div class="summary-cell">
          <span class="cell-label">مرصود بانتظار الاعتماد</span>
          <span class="cell-value font-mono">{{ pendingApprovalCount }}</span>
        </div>
        <div class="summary-cell">
          <span class="cell-label">معتمد ومقفل</span>
          <span class="cell-value font-mono text-primary">{{ summary.approved || 0 }}</span>
        </div>
        <div class="summary-cell">
          <span class="cell-label">مُرحّل للكنترول</span>
          <span class="cell-value font-mono">{{ summary.dispatched || 0 }}</span>
        </div>
        <div class="summary-cell">
          <span class="cell-label">نسبة النجاح</span>
          <span class="cell-value font-mono">{{ summary.pass_rate || 0 }}%</span>
        </div>
        <div class="summary-cell">
          <span class="cell-label">المتوسط</span>
          <span class="cell-value font-mono">{{ summary.avg_grade || 0 }}</span>
        </div>
      </div>

      <v-alert
        v-if="appliedExamId && summary && !summary.total"
        type="info"
        variant="tonal"
        density="compact"
        class="mt-3 text-caption"
      >
        لا توجد درجات مرصودة لهذا الاختبار بعد. يرجى إتمام الرصد أولاً من شاشة «رصد الدرجات» لتظهر هنا بيانات الاعتماد والترحيل.
      </v-alert>
    </div>

    <div class="results-card pa-3">
      <custom-data-table
        ref="dispatchTable"
        v-bind="{ items, getData, headers, actionList }"
        :pagination="true"
        :hasFilter="false"
        :log="false"
        :restore="false"
        :canCreate="false"
        :canEdit="false"
        :canDelete="false"
      >
        <template #header-actions>
          <div class="d-flex align-center gap-2">
            <custom-btn
              :label="`اعتماد وقفل الدرجات (${pendingApprovalCount})`"
              icon="lock-check-outline"
              color="primary"
              variant="tonal"
              :loading="approving"
              :disabled="!appliedExamId || !canApprove"
              :click="() => (confirmApproveDialog = true)"
            />
            <custom-btn
              :label="`ترحيل رسمي للكنترول (${summary?.approved || 0})`"
              icon="send-check-outline"
              color="primary"
              :loading="dispatching"
              :disabled="!appliedExamId || !canDispatch"
              :click="openDispatchDialog"
            />
          </div>
        </template>

        <template #item-slot="{ item, key }">
          <template v-if="key === 'receipt_code'">
            <span class="font-mono text-body-2">{{ item.receipt_code }}</span>
          </template>
          <template v-else-if="key === 'counts'">
            <span class="text-caption">
              {{ item.students_count }} طالب (حاضر: {{ item.present_count }} | غائب: {{ item.absent_count }})
            </span>
          </template>
          <template v-else-if="key === 'batch_checksum'">
            <span class="font-mono text-caption text-medium-emphasis">
              {{ (item.batch_checksum || '').slice(0, 14) }}…
            </span>
          </template>
          <template v-else-if="key === 'status_display'">
            <v-chip
              size="x-small"
              variant="tonal"
              :color="item.status === 'DISPATCHED' ? 'success' : (item.status === 'ROLLED_BACK' ? 'error' : 'info')"
              class="font-weight-medium"
            >
              {{ item.status_display }}
            </v-chip>
          </template>
        </template>
      </custom-data-table>
    </div>

    <!-- Confirm Approve Dialog -->
    <custom-dialog v-model="confirmApproveDialog" title="تأكيد اعتماد وقفل الدرجات" width="520" height="auto" :showClose="true">
      <div class="pa-3">
        <p class="text-body-2 mb-4">
          سيتم اعتماد وقفل <strong>{{ pendingApprovalCount }}</strong> درجة رسمية لهذا الاختبار ومنع التعديل المباشر عليها إلا عبر شاشة التظلمات الرسمية. هل تريد المتابعة؟
        </p>
        <div class="d-flex justify-end gap-2">
          <custom-btn label="إلغاء" color="grey" variant="tonal" :click="() => (confirmApproveDialog = false)" />
          <custom-btn label="تأكيد الاعتماد والقفل" icon="lock-check-outline" color="primary" :loading="approving" :click="executeApprove" />
        </div>
      </div>
    </custom-dialog>

    <!-- Dispatch Dialog -->
    <custom-dialog v-model="dispatchDialog" title="ترحيل رسمي للكنترول" width="560" height="auto" :showClose="true">
      <div class="pa-3">
        <p class="text-body-2 mb-3">
          سيتم إصدار إيصال ترحيل رسمي برقم تسلسلي وبصمة SHA-256 لعدد <strong>{{ summary?.approved || 0 }}</strong> درجة معتمدة ومقفلة.
        </p>
        <custom-text-note v-model="dispatchNotes" label="ملاحظات الترحيل (اختياري)" cols="12" :max-length="1000" :rules="[$max_length(1000)]" />
        <div class="d-flex justify-end gap-2 mt-4">
          <custom-btn label="إلغاء" color="grey" variant="tonal" :click="() => (dispatchDialog = false)" />
          <custom-btn label="إصدار إيصال الترحيل" icon="send-check-outline" color="primary" :loading="dispatching" :click="executeDispatch" />
        </div>
      </div>
    </custom-dialog>

    <!-- Rollback Dialog -->
    <custom-dialog v-model="rollbackDialog" title="إلغاء ترحيل دفعة (Rollback)" width="560" height="auto" :showClose="true">
      <v-form ref="rollbackForm" class="pa-3" @submit.prevent="executeRollback">
        <p class="text-body-2 mb-3">
          إلغاء ترحيل الدفعة <span class="font-mono">{{ selectedBatch?.receipt_code }}</span> سيعيد فتح درجاتها بحالة «مفتوح للتعديل» مع توثيق السبب في السجل الرسمي.
        </p>
        <custom-text-note
          v-model="rollbackReason"
          label="مبرر إلغاء الترحيل الإلزامي *"
          :rules="[$required]"
          cols="12"
        />
        <div class="d-flex justify-end gap-2 mt-4">
          <custom-btn label="إلغاء" color="grey" variant="tonal" :click="() => (rollbackDialog = false)" />
          <custom-btn label="تأكيد إلغاء الترحيل" icon="undo-variant" color="error" :loading="rollingBack" :click="executeRollback" />
        </div>
      </v-form>
    </custom-dialog>
  </div>
</template>

<script>
import { extractApiError, resultsService } from '@/services/resultsService'

export default {
  name: 'ResultsDispatchView',
  data() {
    return {
      selectedExamId: null,
      appliedExamId: null,
      summary: null,
      filtering: false,
      approving: false,
      dispatching: false,
      rollingBack: false,
      confirmApproveDialog: false,
      dispatchDialog: false,
      rollbackDialog: false,
      dispatchNotes: '',
      selectedBatch: null,
      rollbackReason: '',
      items: resultsService.emptyPage(),
    }
  },
  computed: {
    pendingApprovalCount() {
      return (this.summary?.posted || 0) + (this.summary?.reopened || 0)
    },
    canApprove() {
      return this.pendingApprovalCount > 0
    },
    canDispatch() {
      return (this.summary?.approved || 0) > 0
    },
    headers() {
      return [
        { title: 'رقم الإيصال', key: 'receipt_code', sortable: true, width: '175px' },
        { title: 'الاختبار', key: 'exam_title', sortable: true },
        { title: 'المادة', key: 'subject_name', sortable: false, width: '130px' },
        { title: 'بند التوزيع', key: 'distribution_plan_name', sortable: false, width: '140px' },
        { title: 'إحصائية الدفعة', key: 'counts', sortable: false, width: '190px' },
        { title: 'بصمة السلامة', key: 'batch_checksum', sortable: false, width: '145px' },
        { title: 'الحالة', key: 'status_display', sortable: false, align: 'center', width: '130px' },
        { title: 'المُرحّل', key: 'dispatched_by_name', sortable: false, width: '125px' },
      ]
    },
  },
  mounted() {
    this.refreshAll()
  },
  methods: {
    actionList(item) {
      const actions = [
        {
          title_ar: 'تصدير كشف الكنترول (CSV)',
          title_en: 'Export Control CSV',
          click: () => this.exportBatch(item),
        },
      ]
      if (item.status === 'DISPATCHED') {
        actions.push({
          title_ar: 'إلغاء الترحيل (Rollback)',
          title_en: 'Rollback Dispatch',
          click: () => this.openRollback(item),
        })
      }
      return actions
    },
    async refreshAll() {
      await this.getData({ params: { page: 1, page_size: 10 } })
      if (this.appliedExamId) await this.loadSummary()
    },
    async applyFilter() {
      this.appliedExamId = this.selectedExamId || null
      this.$refs.dispatchTable?.resetPagination?.()
      this.filtering = true
      try {
        await Promise.all([this.loadSummary(), this.getData({ params: { page: 1, page_size: 10 } })])
      } finally {
        this.filtering = false
      }
    },
    async loadSummary() {
      if (!this.appliedExamId) {
        this.summary = null
        return
      }
      try {
        this.summary = await resultsService.getExamSummary({ exam: this.appliedExamId })
      } catch (err) {
        this.$alert('error', { title: 'تعذر تحميل الملخص', message: extractApiError(err) })
      }
    },
    async executeApprove() {
      this.approving = true
      try {
        const res = await resultsService.approveExamGrades(this.appliedExamId)
        this.confirmApproveDialog = false
        this.$alert('success', { title: 'تم الاعتماد والقفل', message: res.message })
        await this.refreshAll()
      } catch (err) {
        this.$alert('error', { title: 'تعذر الاعتماد', message: extractApiError(err) })
      } finally {
        this.approving = false
      }
    },
    openDispatchDialog() {
      this.dispatchNotes = ''
      this.dispatchDialog = true
    },
    async executeDispatch() {
      this.dispatching = true
      try {
        const res = await resultsService.dispatchExamGrades(this.appliedExamId, this.dispatchNotes)
        this.dispatchDialog = false
        this.$alert('success', { title: 'تم الترحيل الرسمي', message: res.message })
        await this.refreshAll()
      } catch (err) {
        this.$alert('error', { title: 'تعذر الترحيل', message: extractApiError(err) })
      } finally {
        this.dispatching = false
      }
    },
    openRollback(item) {
      this.selectedBatch = item
      this.rollbackReason = ''
      this.rollbackDialog = true
    },
    async executeRollback() {
      const check = await this.$refs.rollbackForm?.validate()
      if (check && !check.valid) return
      this.rollingBack = true
      try {
        const res = await resultsService.rollbackBatch(this.selectedBatch.id, this.rollbackReason)
        this.rollbackDialog = false
        this.$alert('success', { title: 'تم إلغاء الترحيل', message: res.message })
        await this.refreshAll()
      } catch (err) {
        this.$alert('error', { title: 'تعذر إلغاء الترحيل', message: extractApiError(err) })
      } finally {
        this.rollingBack = false
      }
    },
    async exportBatch(item) {
      try {
        await resultsService.downloadBatchCsv(item.id, item)
      } catch (err) {
        this.$alert('error', { title: 'تعذر التصدير', message: extractApiError(err) })
      }
    },
    async getData(params = this.$params) {
      const extra = this.appliedExamId ? { exam: this.appliedExamId } : {}
      try {
        const res = await resultsService.listPaged('dispatch-batches/', params, extra)
        this.items = res?.data || resultsService.emptyPage()
        return res
      } catch (err) {
        this.items = resultsService.emptyPage()
        this.$alert('error', { title: 'تعذر تحميل الدفعات', message: extractApiError(err) })
        return { data: this.items }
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

.summary-strip {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(125px, 1fr));
  border: 1px solid rgba(var(--v-theme-on-surface), 0.08);
  border-radius: 10px;
  background: rgba(var(--v-theme-on-surface), 0.02);
  overflow: hidden;
}

.summary-cell {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 10px 12px;
  gap: 3px;
  border-inline-end: 1px solid rgba(var(--v-theme-on-surface), 0.07);
}

.summary-cell:last-child {
  border-inline-end: none;
}

.cell-label {
  font-size: 0.72rem;
  color: rgba(var(--v-theme-on-surface), 0.62);
}

.cell-value {
  font-size: 0.95rem;
  font-weight: 600;
  color: rgba(var(--v-theme-on-surface), 0.9);
}
</style>
