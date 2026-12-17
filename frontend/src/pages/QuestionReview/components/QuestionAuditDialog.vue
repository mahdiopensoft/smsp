<template>
  <CustomDialog
    :model-value="modelValue"
    @update:model-value="$emit('update:modelValue', $event)"
    width="1040"
    height="84vh"
    :showClose="true"
  >
    <template #title>
      <div class="qa-dialog-header d-flex align-center justify-space-between w-100 flex-wrap gap-3 pe-2">
        <div class="d-flex align-center gap-3">
          <div class="qa-header-emblem">
            <v-icon size="22" color="indigo">mdi-shield-check-outline</v-icon>
          </div>
          <div>
            <div class="d-flex align-center gap-2 flex-wrap">
              <span class="qa-header-title">سجل الاعتماد والتدقيق</span>
              <span v-if="question" class="qa-ref-pill font-mono">#{{ question.id }}</span>
              <span v-if="question?.version_number" class="qa-ver-pill">v{{ question.version_number }}.0</span>
              <span
                v-if="question?.status"
                class="qa-status-pill"
                :class="`is-${statusTone}`"
              >
                <span class="qa-status-dot"></span>
                <span>{{ statusText }}</span>
              </span>
            </div>
            <div class="qa-header-sub">
              توثيق زمني كامل لمُعدّ السؤال، التعديلات، المراجعة والاعتماد
            </div>
          </div>
        </div>
      </div>
    </template>

    <template v-if="question">
      <div class="qa-dialog-body">
        <v-progress-linear v-if="loading" indeterminate color="indigo" height="3" rounded class="mb-4" />

        <!-- 3 Custody & Lifecycle Cards -->
        <div class="qa-custody-grid mb-5">
          <!-- 1. Author / Creator -->
          <div class="qa-custody-card">
            <div class="qa-custody-top">
              <div class="qa-custody-icon" :class="isImported ? 'is-teal' : 'is-primary'">
                <v-icon size="20">
                  {{ isImported ? 'mdi-file-excel-outline' : 'mdi-account-edit-outline' }}
                </v-icon>
              </div>
              <div class="qa-custody-meta">
                <div class="qa-custody-label">مُعدّ السؤال (المؤلف)</div>
                <div class="qa-custody-name" :title="resolvedAuthorName">{{ resolvedAuthorName }}</div>
              </div>
            </div>
            <div class="qa-custody-foot">
              <span class="qa-foot-item">
                <v-icon size="13">mdi-clock-outline</v-icon>
                <span class="dir-ltr">{{ formatDate(question.created_at || question.createdAt) }}</span>
              </span>
              <span class="qa-source-pill" :class="isImported ? 'is-teal' : 'is-primary'">
                {{ isImported ? 'مستورد إكسل' : 'إدخال يدوي' }}
              </span>
            </div>
          </div>

          <!-- 2. Last Modifier -->
          <div class="qa-custody-card">
            <div class="qa-custody-top">
              <div class="qa-custody-icon" :class="question.last_modified_by ? 'is-warning' : 'is-neutral'">
                <v-icon size="20">mdi-pencil-clock-outline</v-icon>
              </div>
              <div class="qa-custody-meta">
                <div class="qa-custody-label">آخر تعديل</div>
                <div
                  class="qa-custody-name"
                  :class="{ 'is-muted': !question.last_modified_by }"
                  :title="question.last_modified_by || 'لا توجد تعديلات سابقة'"
                >
                  {{ question.last_modified_by || 'لا توجد تعديلات' }}
                </div>
              </div>
            </div>
            <div class="qa-custody-foot">
              <span class="qa-foot-item">
                <v-icon size="13">mdi-clock-outline</v-icon>
                <span class="dir-ltr">
                  {{ question.last_modified_at ? formatDate(question.last_modified_at) : 'الإصدار الأصلي' }}
                </span>
              </span>
              <span v-if="question.edit_count > 0" class="qa-source-pill is-warning">
                {{ question.edit_count }} تعديل
              </span>
            </div>
          </div>

          <!-- 3. Reviewer / Approver -->
          <div class="qa-custody-card">
            <div class="qa-custody-top">
              <div class="qa-custody-icon" :class="approverToneClass">
                <v-icon size="20">mdi-check-decagram-outline</v-icon>
              </div>
              <div class="qa-custody-meta">
                <div class="qa-custody-label">المراجع / الاعتماد النهائي</div>
                <div
                  class="qa-custody-name"
                  :class="{ 'is-muted': !resolvedReviewerName }"
                  :title="reviewerDisplayText"
                >
                  {{ reviewerDisplayText }}
                </div>
              </div>
            </div>
            <div class="qa-custody-foot">
              <span class="qa-foot-item">
                <v-icon size="13">mdi-calendar-check-outline</v-icon>
                <span class="dir-ltr">
                  {{ question.approved_at ? formatDate(question.approved_at) : 'لم يُعتمد نهائياً بعد' }}
                </span>
              </span>
            </div>
          </div>
        </div>

        <!-- Unified Tab Bar (Audit Log Table vs Approval Track) -->
        <div class="qa-tabs-wrap mb-4">
          <div class="qa-tabs-bar">
            <button
              type="button"
              class="qa-tab-btn"
              :class="{ 'is-active': activeTab === 'timeline' }"
              @click="activeTab = 'timeline'"
            >
              <v-icon size="16">mdi-timeline-text-outline</v-icon>
              <span>سجل العمليات والتدقيق</span>
              <span v-if="auditTableItems?.pagination?.count" class="qa-tab-pill">
                {{ auditTableItems.pagination.count }}
              </span>
            </button>

            <button
              type="button"
              class="qa-tab-btn"
              :class="{ 'is-active': activeTab === 'workflow' }"
              @click="activeTab = 'workflow'"
            >
              <v-icon size="16">mdi-sitemap-outline</v-icon>
              <span>مسار التحكيم والاعتماد</span>
              <span v-if="question.approval_summary?.total_stages" class="qa-tab-pill">
                {{ question.approval_summary.total_stages }} مراحل
              </span>
            </button>
          </div>
        </div>

        <!-- Tab 1: Paginated Operations Audit Table -->
        <div v-show="activeTab === 'timeline'" class="qa-table-panel">
          <custom-data-table
            ref="auditTableRef"
            :key="`audit-table-${question.id}-${openSeq}`"
            :headers="auditHeaders"
            :items="auditTableItems"
            :getData="fetchAuditLogs"
            :customLoading="tableLoading"
            :pagination="true"
            :numbering="true"
            :search="true"
            :refresh="true"
            :hasFilter="false"
            :log="false"
            :restore="false"
            :showSelect="false"
            :actions="false"
            :ExportToExcel="false"
            :select_header="false"
            class="bg-transparent"
          >
            <template v-slot:item-slot="{ item, key, index }">
              <template v-if="key === 'numbering'">
                <div class="d-flex justify-center align-center">
                  <span class="font-mono font-weight-bold text-caption text-medium-emphasis">
                    {{ ((auditTableItems?.pagination?.current_page || 1) - 1) * (auditTableItems?.pagination?.page_size || 10) + (index ?? 0) + 1 }}
                  </span>
                </div>
              </template>

              <template v-else-if="key === 'user_name'">
                <div class="d-flex align-center gap-2 py-1">
                  <span class="qa-actor-dot" :class="`is-${getActionTone(item.action)}`">
                    <v-icon size="14">{{ getActionIcon(item.action) }}</v-icon>
                  </span>
                  <span class="qa-actor-name">{{ item.user_name || item.username || 'مستخدم النظام' }}</span>
                </div>
              </template>

              <template v-else-if="key === 'action'">
                <span class="qa-action-badge" :class="`is-${getActionTone(item.action)}`">
                  {{ item.action }}
                </span>
              </template>

              <template v-else-if="key === 'description'">
                <div class="qa-desc-cell">
                  {{ item.description || 'إجراء مسجل على السؤال' }}
                </div>
              </template>

              <template v-else-if="key === 'created_at'">
                <span class="qa-time-stamp dir-ltr">
                  <v-icon size="13">mdi-clock-time-four-outline</v-icon>
                  <span>{{ formatDate(item.created_at) }}</span>
                </span>
              </template>

              <template v-else>
                {{ item[key] }}
              </template>
            </template>
          </custom-data-table>
        </div>

        <!-- Tab 2: Multi-Stage Approval Track -->
        <div v-show="activeTab === 'workflow'">
          <ApprovalTrackStepper
            v-if="question.approval_summary"
            :summary="question.approval_summary"
            :question-status="question.status"
            :author-name="resolvedAuthorName"
            :fallback-reason="question.returned_reason || question.rejectionReason"
            :show-history="false"
          />

          <div v-else-if="!loading" class="qa-empty-workflow">
            <div class="qa-empty-workflow-icon">
              <v-icon size="26" color="primary">mdi-sitemap-outline</v-icon>
            </div>
            <div class="qa-empty-workflow-title">لا يوجد مسار تحكيم مرتبط بهذا السؤال</div>
            <div class="qa-empty-workflow-sub">لم يتم إسناد مراحل تحكيم مخصصة لهذا السؤال حتى الآن.</div>
          </div>
        </div>
      </div>
    </template>

    <template #actions>
      <div class="d-flex align-center justify-end w-100 gap-2 pa-1">
        <custom-btn
          label="إغلاق"
          color="secondary"
          variant="text"
          class="font-weight-bold px-5"
          :click="() => $emit('update:modelValue', false)"
        />
      </div>
    </template>
  </CustomDialog>
</template>

<script>
import { bankService } from '@/services/bankService'
import ApprovalTrackStepper from './ApprovalTrackStepper.vue'

export default {
  name: 'QuestionAuditDialog',
  components: {
    ApprovalTrackStepper,
  },
  props: {
    modelValue: { type: Boolean, default: false },
    question: { type: Object, default: null },
    loading: { type: Boolean, default: false },
    source: { type: String, default: 'review' }, // 'review' | 'bank'
  },
  emits: ['update:modelValue'],
  data() {
    return {
      activeTab: 'timeline',
      openSeq: 0,
      requestSeq: 0,
      tableLoading: false,
      lastSearch: '',
      auditTableItems: {
        results: [],
        pagination: {
          count: 0,
          current_page: 1,
          num_pages: 1,
          page_size: 10,
        },
      },
      auditHeaders: [
        { title: 'المنفّذ', key: 'user_name', sortable: true },
        { title: 'الإجراء', key: 'action', sortable: true },
        { title: 'تفاصيل العملية', key: 'description', sortable: false },
        { title: 'التاريخ والوقت', key: 'created_at', sortable: true },
      ],
    }
  },
  watch: {
    modelValue(isOpen) {
      if (isOpen && this.question?.id) {
        this.resetTableState()
      }
    },
    'question.id'(newId, oldId) {
      if (this.modelValue && newId && newId !== oldId) {
        this.resetTableState()
      }
    },
  },
  computed: {
    isImported() {
      return Boolean(
        this.question?.is_imported ||
          this.question?.import_session ||
          this.question?.status === 'مستورد'
      )
    },
    resolvedAuthorName() {
      const q = this.question
      if (!q) return 'مستخدم النظام'
      if (q.author_name && String(q.author_name).trim()) return q.author_name
      if (q.created_by_username && String(q.created_by_username).trim()) return q.created_by_username
      if (q.createdBy && typeof q.createdBy === 'object') {
        const full = `${q.createdBy.first_name || ''} ${q.createdBy.last_name || ''}`.trim()
        return full || q.createdBy.username || 'مستخدم النظام'
      }
      return 'مستخدم النظام'
    },
    resolvedReviewerName() {
      const q = this.question
      if (!q) return ''
      return q.reviewer_name || ''
    },
    reviewerDisplayText() {
      if (this.resolvedReviewerName) return this.resolvedReviewerName
      if (this.question?.status === 'معتمد') return 'اللجنة العلمية المعتمدة'
      return 'بانتظار استكمال المراجعة'
    },
    approverToneClass() {
      if (this.question?.status === 'معتمد' || this.question?.approved_at) return 'is-success'
      if (this.resolvedReviewerName) return 'is-primary'
      return 'is-neutral'
    },
    statusTone() {
      switch (this.question?.status) {
        case 'معتمد':
          return 'success'
        case 'مرفوض':
          return 'error'
        case 'قيد المراجعة':
          return 'warning'
        case 'مسودة':
          return 'info'
        default:
          return 'neutral'
      }
    },
    statusText() {
      switch (this.question?.status) {
        case 'معتمد':
          return 'معتمد'
        case 'مرفوض':
          return 'مُعاد للمُعدّ'
        case 'قيد المراجعة':
          return 'قيد المراجعة'
        case 'مسودة':
          return 'مسودة'
        default:
          return this.question?.status || '—'
      }
    },
  },
  methods: {
    resetTableState() {
      this.activeTab = 'timeline'
      this.lastSearch = ''
      this.auditTableItems = {
        results: [],
        pagination: {
          count: 0,
          current_page: 1,
          num_pages: 1,
          page_size: 10,
        },
      }
      this.openSeq += 1
    },
    async fetchAuditLogs(tableArg = null) {
      if (!this.question?.id) return this.auditTableItems

      const p = tableArg?.params || {}
      const hasSearchProp = Object.prototype.hasOwnProperty.call(p, 'search')
      const rawSearch = hasSearchProp
        ? String(p.search || '').trim()
        : String(this.$refs.auditTableRef?.params?.search || this.lastSearch || '').trim()
      const searchChanged = rawSearch !== this.lastSearch
      this.lastSearch = rawSearch

      let page = Number(p.page || this.auditTableItems?.pagination?.current_page || 1)
      if (searchChanged) {
        page = 1
        if (this.$refs.auditTableRef?.params) {
          this.$refs.auditTableRef.params.page = 1
        }
      }
      const pageSize = Number(p.page_size || p.perPage || this.auditTableItems?.pagination?.page_size || 10)
      const activeSort = this.$refs.auditTableRef?.sortBy
      const sortBy = Array.isArray(activeSort) && activeSort.length && p.sort_by
        ? String(p.sort_by).trim()
        : ''

      const reqId = ++this.requestSeq
      this.tableLoading = true
      try {
        const res = await bankService.getQuestionAuditTrail(
          this.question.id,
          {
            page,
            page_size: pageSize,
            hasPagination: true,
            ...(rawSearch ? { search: rawSearch } : {}),
            ...(sortBy ? { sort_by: sortBy } : {}),
          },
          this.source
        )
        if (reqId !== this.requestSeq) return this.auditTableItems

        const rows = Array.isArray(res?.results) ? res.results : []
        const pagination = res?.pagination || {
          count: rows.length,
          current_page: page,
          num_pages: 1,
          page_size: pageSize,
        }
        this.auditTableItems = { results: rows, pagination }

        if (
          this.$refs.auditTableRef?.params &&
          pagination.current_page &&
          this.$refs.auditTableRef.params.page !== pagination.current_page
        ) {
          this.$refs.auditTableRef.params.page = pagination.current_page
        }
      } catch (err) {
        if (reqId === this.requestSeq) {
          console.error('فشل في جلب السجل الزمني للسؤال:', err)
        }
      } finally {
        if (reqId === this.requestSeq) {
          this.tableLoading = false
        }
      }
      return this.auditTableItems
    },
    formatDate(dateStr) {
      if (!dateStr) return '—'
      try {
        const d = new Date(dateStr)
        if (isNaN(d.getTime())) return dateStr
        const year = d.getFullYear()
        const month = String(d.getMonth() + 1).padStart(2, '0')
        const day = String(d.getDate()).padStart(2, '0')
        const hours = String(d.getHours()).padStart(2, '0')
        const mins = String(d.getMinutes()).padStart(2, '0')
        return `${year}-${month}-${day} ${hours}:${mins}`
      } catch {
        return dateStr
      }
    },
    getActionTone(action) {
      const act = String(action || '').trim()
      if (act === 'إنشاء') return 'primary'
      if (act === 'استيراد جماعي') return 'teal'
      if (act === 'تقديم للمراجعة') return 'info'
      if (act === 'تعديل') return 'warning'
      if (act === 'اعتماد' || act === 'استعادة') return 'success'
      if (act === 'رفض' || act === 'حذف' || act === 'إلغاء اعتماد') return 'error'
      if (act === 'إرجاع للمرحلة السابقة') return 'warning'
      if (act === 'استنساخ' || act === 'إعادة إسناد') return 'indigo'
      if (act === 'إصدار جديد' || act === 'أرشفة') return 'purple'
      return 'neutral'
    },
    getActionIcon(action) {
      const act = String(action || '').trim()
      if (act === 'إنشاء') return 'mdi-plus-circle-outline'
      if (act === 'تعديل') return 'mdi-pencil-outline'
      if (act === 'تقديم للمراجعة') return 'mdi-send-check-outline'
      if (act === 'اعتماد') return 'mdi-check-decagram-outline'
      if (act === 'إرجاع للمرحلة السابقة') return 'mdi-undo-variant'
      if (act === 'رفض' || act === 'إلغاء اعتماد') return 'mdi-close-circle-outline'
      if (act === 'حذف') return 'mdi-trash-can-outline'
      if (act === 'إعادة إسناد') return 'mdi-account-switch-outline'
      if (act === 'استنساخ') return 'mdi-content-copy'
      if (act === 'إصدار جديد') return 'mdi-source-branch'
      if (act === 'أرشفة') return 'mdi-archive-arrow-down-outline'
      if (act === 'استعادة') return 'mdi-archive-arrow-up-outline'
      if (act === 'استيراد جماعي') return 'mdi-file-excel-outline'
      return 'mdi-history'
    },
  },
}
</script>

<style scoped>
.qa-header-emblem {
  width: 44px;
  height: 44px;
  border-radius: 13px;
  background: rgba(99, 102, 241, 0.1);
  border: 1px solid rgba(99, 102, 241, 0.22);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.qa-header-title {
  font-size: 1.08rem;
  font-weight: 800;
  color: rgb(var(--v-theme-on-surface));
  letter-spacing: -0.01em;
}

.qa-header-sub {
  font-size: 0.78rem;
  color: rgba(var(--v-theme-on-surface), 0.62);
  margin-top: 2px;
}

.qa-ref-pill {
  padding: 2px 9px;
  border-radius: 999px;
  background: rgba(var(--v-theme-primary), 0.09);
  color: rgb(var(--v-theme-primary));
  font-size: 0.75rem;
  font-weight: 800;
}

.qa-ver-pill {
  padding: 2px 8px;
  border-radius: 999px;
  background: rgba(148, 163, 184, 0.14);
  color: rgba(var(--v-theme-on-surface), 0.78);
  font-size: 0.72rem;
  font-weight: 700;
}

.qa-status-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 2px 10px;
  border-radius: 999px;
  font-size: 0.72rem;
  font-weight: 800;
  border: 1px solid rgba(148, 163, 184, 0.24);
  background: rgba(148, 163, 184, 0.08);
  color: rgb(var(--v-theme-on-surface));
}

.qa-status-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: currentColor;
}

.qa-status-pill.is-success {
  border-color: rgba(16, 185, 129, 0.3);
  background: rgba(16, 185, 129, 0.1);
  color: #059669;
}

.qa-status-pill.is-warning {
  border-color: rgba(245, 158, 11, 0.32);
  background: rgba(245, 158, 11, 0.1);
  color: #b45309;
}

.qa-status-pill.is-error {
  border-color: rgba(239, 68, 68, 0.3);
  background: rgba(239, 68, 68, 0.09);
  color: #dc2626;
}

.qa-status-pill.is-info {
  border-color: rgba(var(--v-theme-primary), 0.28);
  background: rgba(var(--v-theme-primary), 0.09);
  color: rgb(var(--v-theme-primary));
}

.qa-dialog-body {
  padding: 6px 8px;
}

.qa-custody-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
}

@media (max-width: 760px) {
  .qa-custody-grid {
    grid-template-columns: 1fr;
  }
}

.qa-custody-card {
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 10px;
  padding: 14px 16px;
  border-radius: 16px;
  border: 1px solid rgba(var(--v-border-color), 0.11);
  background: rgba(var(--v-theme-on-surface), 0.018);
  transition: transform 0.18s ease, border-color 0.18s ease, box-shadow 0.18s ease;
}

.qa-custody-card:hover {
  transform: translateY(-2px);
  border-color: rgba(var(--v-theme-primary), 0.22);
  box-shadow: 0 6px 18px -8px rgba(15, 23, 42, 0.1);
}

.qa-custody-top {
  display: flex;
  align-items: center;
  gap: 11px;
  min-width: 0;
}

.qa-custody-icon {
  width: 40px;
  height: 40px;
  border-radius: 12px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.qa-custody-icon.is-primary {
  background: rgba(var(--v-theme-primary), 0.1);
  color: rgb(var(--v-theme-primary));
}

.qa-custody-icon.is-teal {
  background: rgba(20, 184, 166, 0.12);
  color: #0d9488;
}

.qa-custody-icon.is-warning {
  background: rgba(245, 158, 11, 0.12);
  color: #d97706;
}

.qa-custody-icon.is-success {
  background: rgba(16, 185, 129, 0.12);
  color: #059669;
}

.qa-custody-icon.is-neutral {
  background: rgba(148, 163, 184, 0.12);
  color: rgba(var(--v-theme-on-surface), 0.55);
}

.qa-custody-meta {
  min-width: 0;
  flex: 1;
}

.qa-custody-label {
  font-size: 0.72rem;
  font-weight: 700;
  color: rgba(var(--v-theme-on-surface), 0.56);
}

.qa-custody-name {
  font-size: 0.88rem;
  font-weight: 800;
  color: rgb(var(--v-theme-on-surface));
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  margin-top: 2px;
}

.qa-custody-name.is-muted {
  color: rgba(var(--v-theme-on-surface), 0.58);
  font-weight: 600;
}

.qa-custody-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 6px;
  padding-top: 9px;
  border-top: 1px dashed rgba(var(--v-border-color), 0.12);
}

.qa-foot-item {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 0.72rem;
  font-weight: 600;
  color: rgba(var(--v-theme-on-surface), 0.58);
  font-variant-numeric: tabular-nums;
}

.qa-source-pill {
  padding: 2px 8px;
  border-radius: 999px;
  font-size: 0.68rem;
  font-weight: 800;
}

.qa-source-pill.is-primary {
  background: rgba(var(--v-theme-primary), 0.09);
  color: rgb(var(--v-theme-primary));
}

.qa-source-pill.is-teal {
  background: rgba(20, 184, 166, 0.11);
  color: #0d9488;
}

.qa-source-pill.is-warning {
  background: rgba(245, 158, 11, 0.12);
  color: #b45309;
}

.qa-table-panel {
  border-radius: 18px;
  border: 1px solid rgba(var(--v-border-color), 0.11);
  background: rgb(var(--v-theme-surface));
  overflow: hidden;
}

.qa-table-panel :deep(.v-card.border-sm) {
  border: none !important;
  margin-bottom: 0 !important;
  box-shadow: none !important;
}

.qa-actor-dot {
  width: 26px;
  height: 26px;
  border-radius: 8px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.qa-actor-dot.is-primary {
  background: rgba(var(--v-theme-primary), 0.1);
  color: rgb(var(--v-theme-primary));
}

.qa-actor-dot.is-info {
  background: rgba(14, 165, 233, 0.11);
  color: #0284c7;
}

.qa-actor-dot.is-success {
  background: rgba(16, 185, 129, 0.11);
  color: #059669;
}

.qa-actor-dot.is-warning {
  background: rgba(245, 158, 11, 0.12);
  color: #d97706;
}

.qa-actor-dot.is-error {
  background: rgba(239, 68, 68, 0.1);
  color: #dc2626;
}

.qa-actor-dot.is-teal {
  background: rgba(20, 184, 166, 0.11);
  color: #0d9488;
}

.qa-actor-dot.is-indigo {
  background: rgba(99, 102, 241, 0.11);
  color: #4f46e5;
}

.qa-actor-dot.is-purple {
  background: rgba(168, 85, 247, 0.11);
  color: #9333ea;
}

.qa-actor-dot.is-neutral {
  background: rgba(148, 163, 184, 0.14);
  color: rgba(var(--v-theme-on-surface), 0.7);
}

.qa-actor-name {
  font-size: 0.83rem;
  font-weight: 700;
  color: rgb(var(--v-theme-on-surface));
  white-space: nowrap;
}

.qa-action-badge {
  display: inline-flex;
  align-items: center;
  padding: 2px 10px;
  border-radius: 999px;
  font-size: 0.72rem;
  font-weight: 800;
  white-space: nowrap;
}

.qa-action-badge.is-primary {
  background: rgba(var(--v-theme-primary), 0.1);
  color: rgb(var(--v-theme-primary));
}

.qa-action-badge.is-info {
  background: rgba(14, 165, 233, 0.11);
  color: #0284c7;
}

.qa-action-badge.is-success {
  background: rgba(16, 185, 129, 0.11);
  color: #059669;
}

.qa-action-badge.is-warning {
  background: rgba(245, 158, 11, 0.12);
  color: #b45309;
}

.qa-action-badge.is-error {
  background: rgba(239, 68, 68, 0.1);
  color: #dc2626;
}

.qa-action-badge.is-teal {
  background: rgba(20, 184, 166, 0.11);
  color: #0d9488;
}

.qa-action-badge.is-indigo {
  background: rgba(99, 102, 241, 0.11);
  color: #4f46e5;
}

.qa-action-badge.is-purple {
  background: rgba(168, 85, 247, 0.11);
  color: #9333ea;
}

.qa-action-badge.is-neutral {
  background: rgba(148, 163, 184, 0.14);
  color: rgba(var(--v-theme-on-surface), 0.75);
}

.qa-desc-cell {
  font-size: 0.8rem;
  line-height: 1.55;
  color: rgba(var(--v-theme-on-surface), 0.8);
  white-space: normal;
  min-width: 220px;
  max-width: 440px;
  padding: 4px 0;
}

.qa-time-stamp {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 0.74rem;
  font-weight: 600;
  color: rgba(var(--v-theme-on-surface), 0.62);
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}

.qa-tabs-wrap {
  display: flex;
  align-items: center;
}

.qa-tabs-bar {
  display: inline-flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  padding: 5px;
  border-radius: 13px;
  background: rgba(var(--v-theme-on-surface), 0.04);
  border: 1px solid rgba(var(--v-border-color), 0.09);
}

.qa-tab-btn {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 8px 14px;
  border-radius: 9px;
  border: none;
  background: transparent;
  color: rgba(var(--v-theme-on-surface), 0.68);
  font-size: 0.82rem;
  font-weight: 700;
  cursor: pointer;
  transition: all 0.18s ease;
}

.qa-tab-btn:hover {
  color: rgb(var(--v-theme-on-surface));
  background: rgba(var(--v-theme-on-surface), 0.04);
}

.qa-tab-btn.is-active {
  background: rgb(var(--v-theme-surface));
  color: rgb(var(--v-theme-primary));
  box-shadow: 0 2px 8px -2px rgba(15, 23, 42, 0.09);
}

.qa-tab-pill {
  padding: 1px 7px;
  border-radius: 999px;
  background: rgba(var(--v-theme-primary), 0.1);
  color: rgb(var(--v-theme-primary));
  font-size: 0.7rem;
  font-weight: 800;
}

.qa-empty-workflow {
  padding: 36px 20px;
  text-align: center;
  border-radius: 16px;
  border: 1px dashed rgba(var(--v-border-color), 0.16);
  background: rgba(var(--v-theme-on-surface), 0.015);
}

.qa-empty-workflow-icon {
  width: 52px;
  height: 52px;
  margin: 0 auto 10px;
  border-radius: 50%;
  background: rgba(var(--v-theme-primary), 0.08);
  display: flex;
  align-items: center;
  justify-content: center;
}

.qa-empty-workflow-title {
  font-size: 0.9rem;
  font-weight: 800;
  color: rgb(var(--v-theme-on-surface));
}

.qa-empty-workflow-sub {
  font-size: 0.78rem;
  color: rgba(var(--v-theme-on-surface), 0.58);
  margin-top: 4px;
}
</style>
