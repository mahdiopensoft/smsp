<template>
  <div class="qcs-card" :class="`accent-${toTone}`">
    <div class="qcs-body">
      <div class="qcs-meta-line">
        <span class="qcs-meta-subject">{{ resolvedSubject }}</span>
        <span class="qcs-sep">|</span>
        <span>{{ resolvedType }}</span>
        <span class="qcs-sep">|</span>
        <span class="qcs-meta-diff">
          <span class="qcs-diff-dot" :class="`is-${difficultyTone}`"></span>
          <span>{{ resolvedDifficulty }}</span>
        </span>
        <span class="qcs-sep">|</span>
        <span>{{ question.defaultMark || 1 }} درجة</span>
        <template v-if="question.image">
          <span class="qcs-sep">|</span>
          <span class="qcs-meta-img">
            <v-icon size="13">mdi-image-outline</v-icon>
            <span>مرفق صورة</span>
          </span>
        </template>
      </div>

      <div
        class="qcs-stem"
        v-html="$sanitizeHtml(resolvedStem)"
      />
    </div>

    <div class="qcs-route">
      <div class="qcs-route-node">
        <span class="qcs-route-label">من:</span>
        <span class="qcs-route-val">{{ fromLabel }}</span>
      </div>

      <div class="qcs-route-arrow" aria-hidden="true">
        <span class="qcs-route-track"></span>
        <v-icon size="14">mdi-arrow-left</v-icon>
      </div>

      <div class="qcs-route-node is-target" :class="`is-${toTone}`">
        <span class="qcs-route-label">{{ routeVerb }}:</span>
        <span class="qcs-route-dot"></span>
        <span class="qcs-route-val">{{ toLabel }}</span>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  question: { type: Object, required: true },
  subjectName: { type: String, default: '' },
  routeVerb: { type: String, default: 'إلى' },
  fromLabel: { type: String, default: 'المرحلة الحالية' },
  toLabel: { type: String, required: true },
  toTone: { type: String, default: 'next' }, // 'final' | 'next' | 'warn' | 'danger'
})

const resolvedStem = computed(() => {
  const q = props.question
  if (!q) return ''
  const isTF = q.questionType === 'صح وخطأ' || q.questionType === 'True/False'
  if (!q.content || !String(q.content).trim()) {
    if (isTF) return '[سؤال صواب / خطأ بدون نص]'
    if (q.image) return '[سؤال مصوّر بدون نص كتابي]'
    return 'بدون نص مسجل'
  }
  return q.content
})

const resolvedSubject = computed(() =>
  props.subjectName || props.question?.subject_name || 'عام'
)

const resolvedType = computed(() => {
  const type = props.question?.questionType
  const map = {
    'Single Choice': 'اختيار واحد',
    'Multiple Choice': 'عدة إجابات',
    'True/False': 'صواب / خطأ',
    'Essay': 'مقالي',
    'Fill in the Blanks': 'فراغات',
    'Matching': 'مطابقة',
    'Ordering': 'ترتيب',
  }
  return map[type] || type || '-'
})

const resolvedDifficulty = computed(() => {
  const d = String(props.question?.difficulty ?? '').toLowerCase().trim()
  if (d === '1' || d === 'easy' || d === 'سهل') return 'سهل'
  if (d === '2' || d === 'medium' || d === 'متوسط') return 'متوسط'
  if (d === '3' || d === 'hard' || d === 'صعب') return 'صعب'
  return props.question?.difficulty || '-'
})

const difficultyTone = computed(() => {
  const d = String(props.question?.difficulty ?? '').toLowerCase().trim()
  if (d === '1' || d === 'easy' || d === 'سهل') return 'success'
  if (d === '2' || d === 'medium' || d === 'متوسط') return 'warning'
  if (d === '3' || d === 'hard' || d === 'صعب') return 'error'
  return 'primary'
})
</script>

<style scoped>
.qcs-card {
  border-radius: 10px;
  border: 1px solid rgba(var(--v-border-color), 0.14);
  border-inline-start-width: 3px;
  background: rgb(var(--v-theme-surface));
  overflow: hidden;
}

.qcs-card.accent-final {
  border-inline-start-color: #10b981;
}

.qcs-card.accent-next {
  border-inline-start-color: rgb(var(--v-theme-primary));
}

.qcs-card.accent-warn {
  border-inline-start-color: #d97706;
}

.qcs-card.accent-danger {
  border-inline-start-color: #dc2626;
}

.qcs-body {
  padding: 13px 16px;
}

.qcs-meta-line {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  font-size: 0.75rem !important;
  font-weight: 600;
  color: rgba(var(--v-theme-on-surface), 0.6);
  margin-bottom: 6px;
}

.qcs-meta-line > span {
  font-size: 0.75rem !important;
}

.qcs-meta-subject {
  font-weight: 800;
  color: rgb(var(--v-theme-primary));
}

.qcs-sep {
  color: rgba(var(--v-border-color), 0.32);
}

.qcs-meta-diff {
  display: inline-flex;
  align-items: center;
  gap: 5px;
}

.qcs-meta-diff > span {
  font-size: 0.75rem !important;
}

.qcs-diff-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #64748b;
}

.qcs-diff-dot.is-success {
  background: #10b981;
}

.qcs-diff-dot.is-warning {
  background: #d97706;
}

.qcs-diff-dot.is-error {
  background: #dc2626;
}

.qcs-meta-img {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}

.qcs-stem,
.qcs-stem :deep(*) {
  font-size: 0.95rem !important;
}

.qcs-stem {
  font-weight: 700;
  line-height: 1.75;
  color: rgb(var(--v-theme-on-surface));
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  word-break: break-word;
}

.qcs-stem :deep(p) {
  margin: 0;
}

.qcs-route {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  padding: 9px 16px;
  border-top: 1px solid rgba(var(--v-border-color), 0.1);
  background: rgba(var(--v-theme-on-surface), 0.02);
}

.qcs-route-node {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  min-width: 0;
}

.qcs-route-label {
  font-size: 0.73rem !important;
  font-weight: 700;
  color: rgba(var(--v-theme-on-surface), 0.5);
}

.qcs-route-val {
  font-size: 0.77rem !important;
  font-weight: 700;
  color: rgba(var(--v-theme-on-surface), 0.85);
}

.qcs-route-arrow {
  display: inline-flex;
  align-items: center;
  gap: 2px;
  color: rgba(var(--v-theme-on-surface), 0.36);
}

.qcs-route-track {
  width: 20px;
  height: 1px;
  background: rgba(var(--v-border-color), 0.35);
}

.qcs-route-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  flex-shrink: 0;
}

.qcs-route-node.is-target.is-final .qcs-route-dot {
  background: #10b981;
}

.qcs-route-node.is-target.is-final .qcs-route-val {
  color: #059669;
  font-weight: 800;
}

.qcs-route-node.is-target.is-next .qcs-route-dot {
  background: rgb(var(--v-theme-primary));
}

.qcs-route-node.is-target.is-next .qcs-route-val {
  color: rgb(var(--v-theme-primary));
  font-weight: 800;
}

.qcs-route-node.is-target.is-warn .qcs-route-dot {
  background: #b45309;
}

.qcs-route-node.is-target.is-warn .qcs-route-val {
  color: #b45309;
  font-weight: 800;
}

.qcs-route-node.is-target.is-danger .qcs-route-dot {
  background: #dc2626;
}

.qcs-route-node.is-target.is-danger .qcs-route-val {
  color: #dc2626;
  font-weight: 800;
}
</style>
