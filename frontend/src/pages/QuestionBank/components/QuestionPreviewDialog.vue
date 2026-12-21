<template>
  <custom-dialog
    :model-value="modelValue"
    width="980"
    height="auto"
    :showClose="true"
    @update:model-value="$emit('update:modelValue', $event)"
  >
    <template #title>
      <div class="d-flex align-center justify-space-between w-100 flex-wrap gap-2 pe-2">
        <div class="d-flex align-center gap-3">
          <v-avatar size="44" rounded="lg" color="primary" variant="tonal" class="border">
            <v-icon size="24" color="primary">mdi-file-document-check-outline</v-icon>
          </v-avatar>
          <div>
            <div class="d-flex align-center gap-2 flex-wrap">
              <span class="text-h6 font-weight-bold" style="color: rgb(var(--v-theme-on-surface));">{{ title }}</span>
              <v-chip size="small" variant="tonal" color="primary" class="font-weight-medium px-2">
                #{{ question ? question.id : '' }}
              </v-chip>
              <v-chip v-if="question?.version_number" size="x-small" variant="tonal" color="secondary" class="font-weight-medium">
                v{{ question.version_number }}.0
              </v-chip>
              <v-chip
                v-if="isImportedQuestion"
                size="x-small"
                variant="tonal"
                color="info"
                class="font-weight-medium"
              >
                <v-icon start size="12">mdi-file-excel</v-icon>
                مستورد من إكسل
              </v-chip>
            </div>
            <div class="text-caption text-medium-emphasis">
              {{ question ? getTypeText(question.questionType) : '' }}
              <span v-if="question?.institution_type" class="ms-1">• {{ getInstitutionLabel(question.institution_type) }}</span>
            </div>
          </div>
        </div>
      </div>
    </template>

    <template v-if="question">
      <div class="qb-preview-dialog-canvas pa-2">
        <v-progress-linear v-if="question._loading" indeterminate color="primary" class="mb-4 rounded" />

        <!-- Official Calm Specifications Strip -->
        <div class="qb-spec-strip mb-4">
          <div class="qb-spec-cell">
            <span class="qb-spec-label">الحالة</span>
            <v-chip size="x-small" :color="getStatusColor(question.status)" variant="tonal" class="font-weight-medium mt-0.5">
              <v-icon start size="13">{{ getStatusIcon(question.status) }}</v-icon>
              {{ question.status || 'مستورد' }}
            </v-chip>
          </div>
          <div class="qb-spec-cell">
            <span class="qb-spec-label">نوع السؤال</span>
            <span class="qb-spec-val"><v-icon size="15" class="me-1 text-medium-emphasis">mdi-shape-outline</v-icon>{{ getTypeText(question.questionType) }}</span>
          </div>
          <div class="qb-spec-cell">
            <span class="qb-spec-label">الصعوبة</span>
            <span class="qb-spec-val"><v-icon size="15" class="me-1 text-medium-emphasis">{{ getDifficultyIcon(question.difficulty) }}</v-icon>{{ getDifficultyText(question.difficulty) }}</span>
          </div>
          <div v-if="question.bloomLevel" class="qb-spec-cell">
            <span class="qb-spec-label">مستوى بلوم</span>
            <span class="qb-spec-val"><v-icon size="15" class="me-1 text-medium-emphasis">mdi-brain</v-icon>{{ question.bloomLevel }}</span>
          </div>
          <div class="qb-spec-cell">
            <span class="qb-spec-label">الدرجة</span>
            <span class="qb-spec-val font-mono"><v-icon size="15" class="me-1 text-medium-emphasis">mdi-medal-outline</v-icon>{{ question.defaultMark || 1 }} درجة</span>
          </div>
          <div v-if="question.expected_time_minutes" class="qb-spec-cell">
            <span class="qb-spec-label">الزمن المتوقع</span>
            <span class="qb-spec-val font-mono"><v-icon size="15" class="me-1 text-medium-emphasis">mdi-clock-outline</v-icon>{{ question.expected_time_minutes }} دقيقة</span>
          </div>
          <div v-if="isImportedQuestion" class="qb-spec-cell">
            <span class="qb-spec-label">المصدر</span>
            <span class="qb-spec-val"><v-icon size="15" class="me-1 text-medium-emphasis">mdi-file-excel-outline</v-icon>استيراد إكسل</span>
          </div>
        </div>

        <!-- Clean Structured Academic Hierarchy Strip -->
        <div class="qb-hierarchy-strip mb-4">
          <div class="qb-hierarchy-head">
            <div class="d-flex align-center gap-2">
              <v-icon size="16" color="primary">mdi-sitemap-outline</v-icon>
              <span class="text-caption font-weight-bold text-high-emphasis">المسار التعليمي والمنهجي</span>
            </div>
            <v-chip v-if="question.learningOutcome" size="x-small" color="primary" variant="tonal" class="font-weight-medium">
              <v-icon start size="12">mdi-target</v-icon>
              مخرج التعلم: {{ question.learningOutcome.name_ar || question.learningOutcome }}
            </v-chip>
          </div>
          <div class="qb-hierarchy-grid">
            <div v-for="(item, idx) in academicHierarchy" :key="idx" class="qb-hierarchy-cell">
              <span class="qb-spec-label"><v-icon size="13" class="me-1">{{ item.icon }}</v-icon>{{ item.label }}</span>
              <span class="qb-spec-val" :class="{ 'text-warning': item.missing }">{{ item.value }}</span>
            </div>
          </div>
        </div>

        <!-- Unified Official Question & Options Card -->
        <div class="question-paper-card qb-elevated-card mb-4 border pa-5">
          <div v-if="question.description" class="question-idea-box pa-3 px-4 rounded-xl mb-4 border d-flex align-center gap-3">
            <v-avatar size="32" color="amber-lighten-4" class="flex-shrink-0">
              <v-icon size="18" color="amber-darken-3">mdi-lightbulb-on</v-icon>
            </v-avatar>
            <div class="text-body-2">
              <span class="font-weight-bold text-amber-darken-4">فكرة السؤال / المفهوم العلمي: </span>
              <span>{{ question.description }}</span>
            </div>
          </div>

          <div v-if="question.image" class="question-image-frame mb-4 pa-3 rounded-xl text-center border">
            <v-img :src="question.image" max-height="280" class="rounded-lg mx-auto" contain />
            <div class="text-caption text-medium-emphasis mt-2">
              <v-icon size="14">mdi-image-outline</v-icon> شكل / رسم توضيحي مرفق بالسؤال
            </div>
          </div>

          <div
            class="question-body-rendered text-body-1 font-weight-bold"
            style="line-height: 2; font-size: 1.12rem !important;"
            v-html="$sanitizeHtml(parseScientificMarkup(question.content))"
          />

          <v-divider v-if="hasAnswerSection" class="my-4" />

          <!-- Choice Options (2 per row inside same card) -->
          <v-row v-if="question.options && question.options.length" dense>
            <v-col v-for="(answer, i) in question.options" :key="answer.id || i" cols="12" sm="6">
              <div
                class="option-row-card pa-3 rounded-xl d-flex align-center justify-space-between gap-2 border h-100"
                :class="{ 'option-row-correct': answer.isTrue, 'option-row-neutral': !answer.isTrue }"
              >
                <div class="d-flex align-center gap-3 overflow-hidden flex-grow-1">
                  <v-avatar
                    size="32"
                    :color="answer.isTrue ? 'success' : 'secondary'"
                    :variant="answer.isTrue ? 'flat' : 'tonal'"
                    class="font-weight-bold flex-shrink-0"
                  >
                    {{ getOptionLetter(i) }}
                  </v-avatar>
                  <div class="d-flex flex-column flex-grow-1 overflow-hidden">
                    <div class="text-body-2 font-weight-medium" v-html="$sanitizeHtml(parseScientificMarkup(answer.text))" />
                    <v-img v-if="answer.image" :src="answer.image" max-height="110" contain class="mt-2 rounded-lg border" />
                    <div v-if="answer.latex" class="text-caption font-weight-medium mt-1 dir-ltr text-left">
                      <code>{{ answer.latex }}</code>
                    </div>
                  </div>
                </div>
                <v-chip v-if="answer.isTrue" color="success" variant="tonal" size="x-small" class="font-weight-medium flex-shrink-0">
                  <v-icon start size="13">mdi-check-circle</v-icon>
                  صحيحة
                </v-chip>
              </div>
            </v-col>
          </v-row>

          <!-- True / False Dual Option Cards -->
          <v-row v-else-if="question.isTrue !== null && question.isTrue !== undefined" dense>
            <v-col v-for="choice in tfChoices" :key="String(choice.val)" cols="12" sm="6">
              <div
                class="pa-3 rounded-xl border d-flex align-center justify-space-between h-100"
                :class="question.isTrue === choice.val ? 'tf-card-active' : 'tf-card-inactive'"
              >
                <div class="d-flex align-center gap-3">
                  <v-avatar
                    size="32"
                    :color="question.isTrue === choice.val ? 'success' : 'grey-lighten-2'"
                    :variant="question.isTrue === choice.val ? 'flat' : 'tonal'"
                  >
                    <v-icon size="18" :color="question.isTrue === choice.val ? 'white' : 'grey'">{{ choice.icon }}</v-icon>
                  </v-avatar>
                  <span class="text-subtitle-2 font-weight-bold" :class="question.isTrue === choice.val ? 'text-success' : 'text-medium-emphasis'">
                    {{ choice.label }}
                  </span>
                </div>
                <v-chip v-if="question.isTrue === choice.val" color="success" size="x-small" variant="tonal" class="font-weight-medium">
                  الإجابة الصحيحة
                </v-chip>
              </div>
            </v-col>
          </v-row>

          <!-- Essay / Fill-in Model Answer -->
          <div v-else-if="question.answerText" class="model-answer-box pa-4 rounded-xl border">
            <div class="d-flex align-center gap-2 mb-2">
              <v-icon size="18" color="success">mdi-text-box-check-outline</v-icon>
              <span class="text-subtitle-2 font-weight-bold text-success-darken-1">الإجابة النموذجية</span>
            </div>
            <div class="text-body-2 font-weight-medium" style="line-height: 1.9;" v-html="$sanitizeHtml(parseScientificMarkup(question.answerText))" />
          </div>
        </div>
      </div>
    </template>

    <template #actions>
      <slot name="actions">
        <custom-btn type="cancel" :click="() => $emit('update:modelValue', false)" variant="text" label="إغلاق" class="font-weight-bold" />
      </slot>
    </template>
  </custom-dialog>
</template>

<script>
import { parseScientificMarkup } from '@/utils/scientificRenderer'

const STATUS_COLORS = { معتمد: 'success', مرفوض: 'error', 'قيد المراجعة': 'warning', مسودة: 'grey', مستورد: 'info' }
const STATUS_ICONS = {
  معتمد: 'mdi-check-decagram',
  مرفوض: 'mdi-close-octagon',
  'قيد المراجعة': 'mdi-clock-outline',
  مسودة: 'mdi-pencil-outline',
  مستورد: 'mdi-file-excel-outline',
}
const TYPE_LABELS = {
  'Single Choice': 'اختيار مفرد', 'Multiple Choice': 'اختيار متعدد', 'True/False': 'صواب / خطأ',
  Essay: 'مقالي', 'Fill in the Blanks': 'فراغات', Matching: 'مطابقة', Ordering: 'ترتيب',
  'Case Study': 'دراسة حالة', single_choice: 'اختيار مفرد', multiple_choice: 'اختيار متعدد',
  true_false: 'صواب / خطأ', essay: 'مقالي',
}
const INSTITUTION_LABELS = { school: 'تعليم مدرسي', university: 'تعليم جامعي', institute: 'معاهد وتدريب مهني' }
const OPTION_LETTERS = ['أ', 'ب', 'ج', 'د', 'هـ', 'و', 'ز', 'ح']

export default {
  name: 'QuestionPreviewDialog',
  props: {
    modelValue: { type: Boolean, default: false },
    question: { type: Object, default: null },
    title: { type: String, default: 'معاينة بطاقة السؤال' },
  },
  emits: ['update:modelValue'],
  data() {
    return {
      tfChoices: [
        { val: true, label: 'صواب (True)', icon: 'mdi-check' },
        { val: false, label: 'خطأ (False)', icon: 'mdi-close' },
      ],
    }
  },
  computed: {
    isImportedQuestion() {
      const q = this.question
      return Boolean(q && (q.is_imported || q.import_session || q.status === 'مستورد'))
    },
    hasAnswerSection() {
      const q = this.question
      if (!q) return false
      return Boolean((q.options && q.options.length) || (q.isTrue !== null && q.isTrue !== undefined) || q.answerText)
    },
    academicHierarchy() {
      const q = this.question
      if (!q) return []
      const parts = []
      if (q.institution_type === 'university') {
        if (q.college_name) parts.push({ label: 'الكلية', value: q.college_name, icon: 'mdi-town-hall' })
        if (q.department_name) parts.push({ label: 'القسم', value: q.department_name, icon: 'mdi-door' })
        if (q.specialization_name) parts.push({ label: 'التخصص', value: q.specialization_name, icon: 'mdi-certificate' })
        if (q.semester_subject_name) parts.push({ label: 'المقرر', value: q.semester_subject_name, icon: 'mdi-book-education' })
        else if (q.subject_name) parts.push({ label: 'المادة', value: q.subject_name, icon: 'mdi-book-education' })
      } else if (q.institution_type === 'institute') {
        if (q.institute_field_name) parts.push({ label: 'المجال', value: q.institute_field_name, icon: 'mdi-tools' })
        if (q.institute_specialization_name) parts.push({ label: 'التخصص', value: q.institute_specialization_name, icon: 'mdi-certificate' })
        if (q.subject_name) parts.push({ label: 'المادة', value: q.subject_name, icon: 'mdi-book-education' })
      } else {
        if (q.stage_name) parts.push({ label: 'المرحلة', value: q.stage_name, icon: 'mdi-stairs' })
        if (q.class_track_name) parts.push({ label: 'الصف والمسار', value: q.class_track_name, icon: 'mdi-google-classroom' })
        if (q.subject_name) parts.push({ label: 'المادة', value: q.subject_name, icon: 'mdi-book-education' })
      }
      if (q.unit_name) parts.push({ label: 'الوحدة', value: q.unit_name, icon: 'mdi-folder-outline' })
      if (q.lesson_name) {
        parts.push({ label: 'الدرس', value: q.lesson_name, icon: 'mdi-bookmark-outline' })
      } else if (q.school_lesson || q.institute_lesson || q.lesson) {
        parts.push({ label: 'الدرس', value: `درس #${q.school_lesson || q.institute_lesson || q.lesson}`, icon: 'mdi-bookmark-outline' })
      } else {
        parts.push({ label: 'الدرس', value: 'غير محدد بعد', icon: 'mdi-bookmark-outline', missing: true })
      }
      return parts
    },
  },
  methods: {
    parseScientificMarkup(raw) { return parseScientificMarkup(raw) },
    getStatusColor(status) { return STATUS_COLORS[status] || 'info' },
    getStatusIcon(status) { return STATUS_ICONS[status] || 'mdi-file-excel-outline' },
    getTypeText(type) { return TYPE_LABELS[type] || type || 'سؤال' },
    getOptionLetter(idx) { return OPTION_LETTERS[idx] || String(idx + 1) },
    getInstitutionLabel(type) { return INSTITUTION_LABELS[type] || 'تعليم مدرسي' },
    getDifficultyText(val) {
      const d = String(val ?? '').toLowerCase().trim()
      if (d === '1' || d === 'easy' || d === 'سهل') return 'سهل'
      if (d === '2' || d === 'medium' || d === 'متوسط') return 'متوسط'
      if (d === '3' || d === 'hard' || d === 'صعب') return 'صعب'
      return 'غير محدد'
    },
    getDifficultyIcon(val) {
      const d = String(val ?? '').toLowerCase().trim()
      if (d === '1' || d === 'easy' || d === 'سهل') return 'mdi-signal-cellular-1'
      if (d === '2' || d === 'medium' || d === 'متوسط') return 'mdi-signal-cellular-2'
      if (d === '3' || d === 'hard' || d === 'صعب') return 'mdi-signal-cellular-3'
      return 'mdi-help-circle-outline'
    },
  },
}
</script>

<style scoped>
.qb-preview-dialog-canvas { font-family: inherit; color: rgb(var(--v-theme-on-surface)); }
.qb-spec-strip, .qb-hierarchy-strip {
  background: rgb(var(--v-theme-surface));
  border: 1px solid rgba(var(--v-theme-on-surface), 0.09); border-radius: 14px; overflow: hidden;
  box-shadow: 0 6px 20px -4px rgba(15, 23, 42, 0.07), 0 2px 6px -1px rgba(15, 23, 42, 0.04);
}
.qb-spec-strip { display: flex; flex-wrap: wrap; align-items: stretch; }
.qb-spec-cell {
  flex: 1 1 115px; display: flex; flex-direction: column; justify-content: center; gap: 3px;
  padding: 10px 14px; border-inline-end: 1px solid rgba(var(--v-theme-on-surface), 0.07);
}
.qb-spec-cell:last-child, .qb-hierarchy-cell:last-child { border-inline-end: none; }
.qb-spec-label { font-size: 0.72rem; color: rgba(var(--v-theme-on-surface), 0.56); font-weight: 500; }
.qb-spec-val { font-size: 0.84rem; font-weight: 700; color: rgb(var(--v-theme-on-surface)); display: inline-flex; align-items: center; }
.qb-hierarchy-head {
  display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 8px;
  padding: 8px 14px; background: rgba(var(--v-theme-on-surface), 0.025);
  border-bottom: 1px solid rgba(var(--v-theme-on-surface), 0.07);
}
.qb-hierarchy-grid { display: flex; flex-wrap: wrap; }
.qb-hierarchy-cell {
  flex: 1 1 150px; display: flex; flex-direction: column; gap: 3px;
  padding: 10px 14px; border-inline-end: 1px solid rgba(var(--v-theme-on-surface), 0.07);
}
.question-paper-card { background: rgb(var(--v-theme-surface)) !important; border: 1px solid rgba(var(--v-border-color), 0.14) !important; }
.qb-elevated-card {
  background: rgb(var(--v-theme-surface)); border-radius: 14px !important;
  box-shadow: 0 6px 20px -4px rgba(15, 23, 42, 0.07), 0 2px 6px -1px rgba(15, 23, 42, 0.04);
}
.question-idea-box { background: rgba(245, 158, 11, 0.07); border: 1px solid rgba(245, 158, 11, 0.28) !important; }
.question-image-frame { background: rgb(var(--v-theme-surface)) !important; border: 1px solid rgba(var(--v-border-color), 0.14) !important; }
.question-body-rendered { color: rgb(var(--v-theme-on-surface)); letter-spacing: -0.01em; }
.question-body-rendered :deep(p) { margin-bottom: 0.5rem; }
.option-row-card { transition: all 0.2s cubic-bezier(0.4, 0, 0.2, 1); }
.option-row-correct {
  background: rgba(16, 185, 129, 0.08) !important; border: 2px solid #10b981 !important;
  box-shadow: 0 4px 12px -2px rgba(16, 185, 129, 0.18);
}
.option-row-neutral { background: rgb(var(--v-theme-surface)) !important; border: 1px solid rgba(var(--v-border-color), 0.14) !important; }
.option-row-neutral:hover { background: rgba(var(--v-theme-primary), 0.03) !important; border-color: rgba(var(--v-theme-primary), 0.35) !important; }
.tf-card-active { background: rgba(16, 185, 129, 0.08) !important; border: 2px solid #10b981 !important; }
.tf-card-inactive { background: rgb(var(--v-theme-surface)) !important; border: 1px solid rgba(var(--v-border-color), 0.14) !important; opacity: 0.75; }
.model-answer-box { background: rgba(16, 185, 129, 0.05); border: 1px solid rgba(16, 185, 129, 0.3) !important; border-right: 5px solid #10b981 !important; }
</style>
