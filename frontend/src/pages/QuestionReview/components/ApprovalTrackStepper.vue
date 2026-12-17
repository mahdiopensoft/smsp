<template>
  <div class="approval-track-box">
    <!-- Header Bar -->
    <div class="approval-track-head">
      <div class="d-flex align-center gap-2">
        <v-icon size="17" color="primary">mdi-sitemap-outline</v-icon>
        <span class="approval-track-title">
          مسار التحكيم والاعتماد
          <template v-if="summary?.workflow_name"> — {{ summary.workflow_name }}</template>
        </span>
      </div>
      <span v-if="summary?.stage_badge_text" class="approval-stage-pill" :class="pillStateClass">
        {{ summary.stage_badge_text }}
      </span>
    </div>

    <!-- Return Alert Banner (When question was returned to current reviewer or author) -->
    <div v-if="returnBannerText" class="approval-return-banner">
      <v-icon size="18" class="me-2 flex-shrink-0" color="warning">mdi-undo-variant</v-icon>
      <div class="flex-grow-1">
        <div class="font-weight-bold text-caption">
          ملاحظة الإرجاع
          <template v-if="summary?.returned_by_name"> من ({{ summary.returned_by_name }})</template>
          <template v-if="summary?.returned_at"> • {{ formatDate(summary.returned_at) }}</template>
        </div>
        <div class="text-body-2 mt-0.5">{{ returnBannerText }}</div>
      </div>
    </div>

    <!-- Horizontal Multi-Stage Chain -->
    <div v-if="stagesList.length" class="approval-chain-scroll">
      <div class="approval-chain-row">
        <!-- Step 0: Author -->
        <div class="chain-node" :class="authorNodeClass">
          <div class="chain-dot">
            <v-icon size="13">{{ authorIcon }}</v-icon>
          </div>
          <div class="chain-meta">
            <div class="chain-name">المُعدّ</div>
            <div class="chain-user">{{ authorName || 'مُعدّ السؤال' }}</div>
          </div>
        </div>

        <template v-for="(st, idx) in stagesList" :key="st.id || idx">
          <div class="chain-arrow">
            <v-icon size="15">mdi-arrow-left</v-icon>
          </div>
          <div class="chain-node" :class="`is-${st.state || 'upcoming'}`">
            <div class="chain-dot">
              <v-icon v-if="st.state === 'completed'" size="13">mdi-check</v-icon>
              <v-icon v-else-if="st.state === 'returned'" size="13">mdi-undo-variant</v-icon>
              <span v-else>{{ st.position || idx + 1 }}</span>
            </div>
            <div class="chain-meta">
              <div class="chain-name">{{ st.name }}</div>
              <div class="chain-user">{{ st.assigned_user_name || 'غير مُسند' }}</div>
            </div>
          </div>
        </template>

        <div class="chain-arrow">
          <v-icon size="15">mdi-arrow-left</v-icon>
        </div>

        <!-- Final Node: Bank Approved -->
        <div class="chain-node" :class="isFinalApproved ? 'is-completed' : 'is-upcoming'">
          <div class="chain-dot">
            <v-icon size="13">{{ isFinalApproved ? 'mdi-check-decagram' : 'mdi-lock-outline' }}</v-icon>
          </div>
          <div class="chain-meta">
            <div class="chain-name">الاعتماد النهائي</div>
            <div class="chain-user">{{ isFinalApproved ? 'مدرج في البنك' : 'بانتظار الاجتياز' }}</div>
          </div>
        </div>
      </div>
    </div>

    <!-- Chronological Approval & Return Ledger -->
    <div v-if="showHistory && history && history.length" class="approval-ledger">
      <div class="approval-ledger-title">
        <v-icon size="15" class="me-1">mdi-history</v-icon>
        سجل حركات الاعتماد والإرجاع ({{ history.length }})
      </div>
      <div class="approval-ledger-list">
        <div v-for="(act, aIdx) in history" :key="act.id || aIdx" class="ledger-item">
          <div class="d-flex align-center justify-space-between flex-wrap gap-2">
            <div class="d-flex align-center gap-2 flex-wrap">
              <span class="ledger-badge" :class="actionBadgeClass(act.action)">
                {{ act.action_display || act.action }}
              </span>
              <span class="text-body-2 font-weight-bold">{{ act.actor_name }}</span>
              <span class="text-caption text-medium-emphasis">
                ({{ act.from_stage_name || 'المُعدّ' }} ← {{ act.to_stage_name || 'معتمد نهائياً' }})
              </span>
            </div>
            <span class="text-caption text-disabled font-mono">{{ formatDate(act.created_at) }}</span>
          </div>
          <div v-if="act.comment" class="ledger-comment">
            {{ act.comment }}
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script>
export default {
  name: 'ApprovalTrackStepper',
  props: {
    summary: { type: Object, default: null },
    stagesOverride: { type: Array, default: null },
    history: { type: Array, default: () => [] },
    questionStatus: { type: String, default: '' },
    authorName: { type: String, default: '' },
    fallbackReason: { type: String, default: '' },
    showHistory: { type: Boolean, default: true },
  },
  computed: {
    stagesList() {
      if (Array.isArray(this.stagesOverride) && this.stagesOverride.length) {
        return this.stagesOverride
      }
      return this.summary?.stages_chain || []
    },
    isFinalApproved() {
      return this.questionStatus === 'معتمد'
    },
    isReturnedToAuthor() {
      return this.questionStatus === 'مرفوض'
    },
    authorNodeClass() {
      if (this.isReturnedToAuthor) return 'is-returned'
      if (this.questionStatus === 'مسودة' || !this.questionStatus) return 'is-current'
      return 'is-completed'
    },
    authorIcon() {
      if (this.isReturnedToAuthor) return 'mdi-undo-variant'
      if (this.questionStatus === 'مسودة' || !this.questionStatus) return 'mdi-pencil-outline'
      return 'mdi-check'
    },
    pillStateClass() {
      if (this.isFinalApproved) return 'is-ok'
      if (this.isReturnedToAuthor || this.summary?.is_returned) return 'is-warn'
      if (this.questionStatus === 'قيد المراجعة') return 'is-active'
      return ''
    },
    returnBannerText() {
      return this.summary?.returned_reason || (this.isReturnedToAuthor ? this.fallbackReason : '') || ''
    },
  },
  methods: {
    formatDate(val) {
      if (!val) return ''
      try {
        return new Date(val).toLocaleString('ar-YE', {
          year: 'numeric',
          month: '2-digit',
          day: '2-digit',
          hour: '2-digit',
          minute: '2-digit',
        })
      } catch {
        return String(val)
      }
    },
    actionBadgeClass(action) {
      if (action === 'FINAL_APPROVE' || action === 'APPROVE_STAGE') return 'is-approve'
      if (
        action === 'RETURN_TO_PREVIOUS'
        || action === 'RETURN_TO_AUTHOR'
        || action === 'REVOKE_FINAL_APPROVAL'
      ) {
        return 'is-return'
      }
      return 'is-submit'
    },
  },
}
</script>

<style scoped>
.approval-track-box {
  border: 1px solid rgba(var(--v-border-color), 0.12);
  border-radius: 16px;
  background: rgb(var(--v-theme-surface));
  box-shadow: 0 2px 12px -4px rgba(15, 23, 42, 0.04);
  overflow: hidden;
}

.approval-track-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px;
  padding: 12px 16px;
  background: rgba(var(--v-theme-on-surface), 0.025);
  border-bottom: 1px solid rgba(var(--v-border-color), 0.09);
}

.approval-track-title {
  font-size: 0.82rem;
  font-weight: 800;
  color: rgb(var(--v-theme-on-surface));
}

.approval-stage-pill {
  font-size: 0.72rem;
  font-weight: 700;
  padding: 3px 11px;
  border-radius: 999px;
  border: 1px solid rgba(148, 163, 184, 0.25);
  background: rgba(148, 163, 184, 0.08);
  color: rgb(var(--v-theme-on-surface));
}

.approval-stage-pill.is-ok {
  border-color: rgba(16, 185, 129, 0.3);
  background: rgba(16, 185, 129, 0.1);
  color: #059669;
}

.approval-stage-pill.is-active {
  border-color: rgba(var(--v-theme-primary), 0.3);
  background: rgba(var(--v-theme-primary), 0.09);
  color: rgb(var(--v-theme-primary));
}

.approval-stage-pill.is-warn {
  border-color: rgba(245, 158, 11, 0.35);
  background: rgba(245, 158, 11, 0.1);
  color: #b45309;
}

.approval-return-banner {
  display: flex;
  align-items: flex-start;
  padding: 11px 16px;
  background: rgba(245, 158, 11, 0.07);
  border-bottom: 1px solid rgba(245, 158, 11, 0.18);
  color: rgb(var(--v-theme-on-surface));
}

.approval-chain-scroll {
  overflow-x: auto;
  padding: 14px 16px;
}

.approval-chain-row {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: max-content;
}

.chain-node {
  display: flex;
  align-items: center;
  gap: 9px;
  padding: 8px 13px;
  border-radius: 12px;
  border: 1px solid rgba(var(--v-border-color), 0.11);
  background: rgba(var(--v-theme-on-surface), 0.02);
  transition: all 0.18s ease;
}

.chain-dot {
  width: 24px;
  height: 24px;
  border-radius: 50%;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 0.72rem;
  font-weight: 800;
  background: rgba(148, 163, 184, 0.16);
  color: rgba(var(--v-theme-on-surface), 0.72);
  flex-shrink: 0;
}

.chain-name {
  font-size: 0.76rem;
  font-weight: 800;
  color: rgb(var(--v-theme-on-surface));
  line-height: 1.25;
}

.chain-user {
  font-size: 0.7rem;
  font-weight: 600;
  color: rgba(var(--v-theme-on-surface), 0.58);
  margin-top: 2px;
}

.chain-node.is-completed {
  border-color: rgba(16, 185, 129, 0.28);
  background: rgba(16, 185, 129, 0.06);
}

.chain-node.is-completed .chain-dot {
  background: #10b981;
  color: #ffffff;
}

.chain-node.is-current {
  border-color: rgba(var(--v-theme-primary), 0.55);
  background: rgba(var(--v-theme-primary), 0.075);
  box-shadow: 0 2px 10px -4px rgba(var(--v-theme-primary), 0.25);
}

.chain-node.is-current .chain-dot {
  background: rgb(var(--v-theme-primary));
  color: #ffffff;
}

.chain-node.is-returned {
  border-color: rgba(245, 158, 11, 0.55);
  background: rgba(245, 158, 11, 0.08);
}

.chain-node.is-returned .chain-dot {
  background: #d97706;
  color: #ffffff;
}

.chain-arrow {
  color: rgba(var(--v-theme-on-surface), 0.38);
  display: inline-flex;
  align-items: center;
}

.approval-ledger {
  border-top: 1px solid rgba(148, 163, 184, 0.22);
  padding: 10px 14px 12px;
  background: rgba(148, 163, 184, 0.025);
}

.approval-ledger-title {
  font-size: 0.76rem;
  font-weight: 800;
  color: rgba(var(--v-theme-on-surface), 0.75);
  margin-bottom: 8px;
  display: flex;
  align-items: center;
}

.approval-ledger-list {
  display: flex;
  flex-direction: column;
  gap: 7px;
  max-height: 240px;
  overflow-y: auto;
}

.ledger-item {
  padding: 8px 11px;
  border-radius: 8px;
  border: 1px solid rgba(148, 163, 184, 0.22);
  background: rgb(var(--v-theme-surface));
}

.ledger-badge {
  font-size: 0.7rem;
  font-weight: 800;
  padding: 2px 8px;
  border-radius: 5px;
}

.ledger-badge.is-approve {
  background: rgba(22, 163, 74, 0.12);
  color: #15803d;
}

.ledger-badge.is-return {
  background: rgba(217, 119, 6, 0.14);
  color: #b45309;
}

.ledger-badge.is-submit {
  background: rgba(var(--v-theme-primary), 0.12);
  color: rgb(var(--v-theme-primary));
}

.ledger-comment {
  margin-top: 5px;
  padding-top: 5px;
  border-top: 1px dashed rgba(148, 163, 184, 0.25);
  font-size: 0.78rem;
  color: rgba(var(--v-theme-on-surface), 0.82);
}
</style>
