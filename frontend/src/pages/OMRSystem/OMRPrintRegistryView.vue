<template>
  <div class="bank-exam-print-center pa-4 pa-md-6">
    <!-- ════════════════════════════════════════════════════════════ -->
    <!-- VIEW 1: DIRECT APPROVED BANK-GENERATED EXAMS LIST            -->
    <!-- ════════════════════════════════════════════════════════════ -->
    <div v-if="!selectedExam">
      <!-- Official Screen Header -->
      <div class="main-card rounded-2xl pa-5 mb-5">
        <div class="d-flex flex-column flex-md-row align-start align-md-center justify-space-between gap-3">
          <div class="d-flex align-center gap-3">
            <v-avatar color="primary" variant="tonal" size="46" class="rounded-xl">
              <v-icon size="24">mdi-printer-pos-outline</v-icon>
            </v-avatar>
            <div>
              <h1 class="text-h5 font-weight-black mb-0">طباعة أوراق الاختبار والإجابة</h1>
              <div class="text-caption text-medium-emphasis mt-1">
                الاختبارات المعتمدة المولّدة من بنك الأسئلة مباشرة — اختر الاختبار لتنفيذ مراحل: <strong>الإعدادات ← المظاريف ← الطباعة والتوقف عند المراكز ← التالف</strong>.
              </div>
            </div>
          </div>

          <div class="d-flex align-center gap-2 flex-wrap">
            <v-btn
              variant="outlined"
              color="primary"
              rounded="lg"
              class="font-weight-bold"
              prepend-icon="mdi-printer-settings"
              @click="$router.push('/exam-print-settings')"
            >
              إعدادات الطباعة والمظاريف
            </v-btn>
            <v-btn
              variant="tonal"
              color="secondary"
              rounded="lg"
              class="font-weight-bold"
              prepend-icon="mdi-archive-check-outline"
              @click="$router.push('/exams-archive')"
            >
              أرشيف الاختبارات
            </v-btn>
          </div>
        </div>

        <!-- Quick Visual Roadmap Strip -->
        <div class="d-flex align-center gap-2 flex-wrap mt-4 pt-3 border-t border-slate-200 text-caption">
          <span class="font-weight-black text-slate-700">مسار العمل:</span>
          <v-chip size="x-small" color="primary" variant="tonal" class="font-weight-bold">1. اختيار الاختبار المعتمد</v-chip>
          <v-icon size="14" color="grey">mdi-chevron-left</v-icon>
          <v-chip size="x-small" color="indigo" variant="tonal" class="font-weight-bold">2. ضبط إعدادات المظاريف</v-chip>
          <v-icon size="14" color="grey">mdi-chevron-left</v-icon>
          <v-chip size="x-small" color="teal-darken-1" variant="tonal" class="font-weight-bold">3. توليد المظاريف والملصقات</v-chip>
          <v-icon size="14" color="grey">mdi-chevron-left</v-icon>
          <v-chip size="x-small" color="success" variant="tonal" class="font-weight-bold">4. طباعة الأسئلة وOMR بنقاط التوقف</v-chip>
        </div>
      </div>

      <!-- Simple Search Toolbar (No complex office/directorate/school tabs) -->
      <div class="main-card rounded-2xl pa-4 mb-5">
        <div class="d-flex align-center justify-space-between flex-wrap gap-3">
          <v-text-field
            v-model="searchQuery"
            placeholder="ابحث باسم الاختبار أو المادة أو الرمز..."
            prepend-inner-icon="mdi-magnify"
            variant="outlined"
            density="compact"
            hide-details
            clearable
            style="max-width: 380px;"
            @keyup.enter="loadApprovedBankExams"
            @click:clear="() => { searchQuery = ''; loadApprovedBankExams() }"
          />
          <div class="d-flex align-center gap-2">
            <v-chip size="small" color="success" variant="tonal" class="font-weight-bold">
              {{ exams.length }} اختبار معتمد جاهز للطباعة
            </v-chip>
            <v-btn
              variant="tonal"
              color="primary"
              rounded="lg"
              class="font-weight-bold"
              prepend-icon="mdi-refresh"
              :loading="loading"
              @click="loadApprovedBankExams"
            >
              تحديث
            </v-btn>
          </div>
        </div>
      </div>

      <!-- Direct Approved Bank-Generated Exams Table -->
      <div class="main-card rounded-2xl overflow-hidden">
        <v-progress-linear v-if="loading" indeterminate color="primary" height="2" />

        <v-table density="comfortable" class="official-print-table bg-transparent">
          <thead>
            <tr>
              <th class="text-center" style="width: 52px;">م</th>
              <th>الاختبار المعتمد (بنك الأسئلة)</th>
              <th>المادة / الصف</th>
              <th class="text-center">النماذج</th>
              <th class="text-center">الطلاب المسكّنون</th>
              <th class="text-center">تاريخ الاعتماد</th>
              <th class="text-end">الإجراء</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="(exam, idx) in exams"
              :key="exam.id"
              class="exam-row cursor-pointer"
              @click="openExamWorkspace(exam)"
            >
              <td class="text-center font-mono font-weight-bold text-medium-emphasis">{{ idx + 1 }}</td>
              <td>
                <div class="font-weight-black text-subtitle-2 text-primary">{{ exam.title }}</div>
                <div class="text-caption font-mono text-medium-emphasis">{{ exam.uniqueCode || `#${exam.id}` }}</div>
              </td>
              <td>
                <div class="font-weight-bold text-body-2">{{ exam.subjectName }}</div>
                <div class="text-caption text-medium-emphasis">{{ exam.classTrackName || exam.yearName || '—' }}</div>
              </td>
              <td class="text-center">
                <v-chip size="x-small" color="indigo" variant="tonal" class="font-weight-bold font-mono">
                  {{ exam.versionsCount }} نموذج
                </v-chip>
              </td>
              <td class="text-center">
                <v-chip size="x-small" :color="exam.studentsCount > 0 ? 'success' : 'warning'" variant="tonal" class="font-weight-bold">
                  {{ exam.studentsCount }} طالب
                </v-chip>
              </td>
              <td class="text-center font-mono text-caption text-medium-emphasis">
                {{ exam.approved_at ? String(exam.approved_at).slice(0, 10) : '—' }}
              </td>
              <td class="text-end" @click.stop>
                <v-btn
                  size="small"
                  variant="flat"
                  color="primary"
                  rounded="lg"
                  class="font-weight-bold text-white"
                  prepend-icon="mdi-printer-pos-outline"
                  @click="openExamWorkspace(exam)"
                >
                  المظاريف والطباعة
                </v-btn>
              </td>
            </tr>
            <tr v-if="!loading && !exams.length">
              <td colspan="7" class="text-center pa-10">
                <v-icon size="42" color="grey-lighten-1" class="mb-2">mdi-printer-off-outline</v-icon>
                <div class="font-weight-bold text-body-1 mb-1">لا توجد اختبارات معتمدة مولّدة من بنك الأسئلة حالياً</div>
                <div class="text-caption text-medium-emphasis mb-3">
                  اعتمد الاختبار وسكّن طلابه من «أرشيف الاختبارات» ليظهر هنا فوراً للطباعة، أما النماذج الجاهزة فلها شاشتها المستقلة «أرشيف وإدارة النماذج الجاهزة».
                </div>
                <div class="d-flex justify-center gap-2 flex-wrap">
                  <v-btn size="small" variant="flat" color="primary" rounded="lg" @click="$router.push('/exams-archive')">
                    فتح أرشيف الاختبارات
                  </v-btn>
                  <v-btn size="small" variant="tonal" color="teal-darken-1" rounded="lg" @click="$router.push('/ready-exams-archive')">
                    الانتقال لأرشيف النماذج الجاهزة
                  </v-btn>
                </div>
              </td>
            </tr>
          </tbody>
        </v-table>
      </div>
    </div>

    <!-- ════════════════════════════════════════════════════════════ -->
    <!-- VIEW 2: EXAM DIRECT PRINT & ENVELOPES WORKSTATION            -->
    <!-- ════════════════════════════════════════════════════════════ -->
    <div v-else>
      <div class="main-card rounded-2xl pa-5 mb-5">
        <div class="d-flex flex-column flex-md-row align-start align-md-center justify-space-between gap-3">
          <div class="d-flex align-center gap-3">
            <v-btn
              variant="tonal"
              color="secondary"
              rounded="xl"
              prepend-icon="mdi-arrow-right"
              class="font-weight-bold"
              @click="closeExamWorkspace"
            >
              قائمة الاختبارات
            </v-btn>
            <div>
              <div class="d-flex align-center gap-2 flex-wrap mb-1">
                <v-chip size="x-small" color="primary" variant="tonal" class="font-weight-bold">{{ selectedExam.subjectName }}</v-chip>
                <v-chip size="x-small" color="success" variant="flat" class="font-weight-bold">
                  <v-icon start size="12">mdi-check-decagram</v-icon>
                  معتمد ومسكّن ({{ selectedExam.studentsCount }} طالب)
                </v-chip>
                <v-chip size="x-small" color="indigo" variant="tonal" class="font-weight-bold font-mono">
                  {{ selectedExam.versionsCount }} نموذج
                </v-chip>
              </div>
              <h2 class="text-h5 font-weight-black mb-0">{{ selectedExam.title }}</h2>
            </div>
          </div>

          <!-- Direct Quick Print Actions -->
          <div class="d-flex align-center gap-2 flex-wrap">
            <v-btn
              size="small"
              variant="tonal"
              color="primary"
              rounded="lg"
              class="font-weight-bold"
              prepend-icon="mdi-file-document-outline"
              @click="goPrintQuestions"
            >
              ورقة الأسئلة (600 DPI)
            </v-btn>
            <v-btn
              size="small"
              variant="tonal"
              color="teal-darken-1"
              rounded="lg"
              class="font-weight-bold"
              prepend-icon="mdi-checkbox-multiple-marked-outline"
              @click="goPrintOmrSheets"
            >
              أوراق التظليل (OMR)
            </v-btn>
            <v-btn
              size="small"
              variant="tonal"
              color="success"
              rounded="lg"
              class="font-weight-bold"
              prepend-icon="mdi-key-variant"
              @click="goPrintKey"
            >
              مفتاح الإجابة
            </v-btn>
            <v-btn
              size="small"
              variant="flat"
              color="purple-darken-1"
              rounded="lg"
              class="font-weight-bold text-white"
              prepend-icon="mdi-scanner"
              :to="`/omr-exams?open_exam_id=${selectedExam.id}`"
            >
              التصحيح الآلي (OMR)
            </v-btn>
          </div>
        </div>
      </div>

      <!-- Shared Clean 4-Step Envelopes, Settings, Guided Pause Printing & Reprints Workspace -->
      <div class="main-card rounded-2xl pa-5">
        <ExamPrintEnvelopesWorkspace
          :exam="selectedExam"
          @open-questions-print="goPrintQuestions"
          @open-omr-print="goPrintOmrSheets"
        />
      </div>
    </div>
  </div>
</template>

<script>
import ExamPrintEnvelopesWorkspace from '../ExamGenerator/components/ExamPrintEnvelopesWorkspace.vue'

export default {
  name: 'OMRPrintRegistryView',

  components: {
    ExamPrintEnvelopesWorkspace,
  },

  data() {
    return {
      loading: false,
      searchQuery: '',
      exams: [],
      selectedExam: null,
    }
  },

  async created() {
    await this.loadApprovedBankExams()
    const qExamId = this.$route?.query?.examId || this.$route?.query?.exam_id
    if (qExamId) {
      const match = this.exams.find(e => String(e.id) === String(qExamId))
      if (match) this.selectedExam = match
    }
  },

  methods: {
    async loadApprovedBankExams() {
      this.loading = true
      try {
        const params = {
          creation_mode: 'bank_generated',
          is_approved: 'true',
          page: 1,
          perPage: 100,
          hasPagination: true,
        }
        if (this.searchQuery && this.searchQuery.trim()) {
          params.search = this.searchQuery.trim()
        }
        const response = await this.$axios.get('api/exams/exam-archive/', { params })
        const raw = response.data || {}
        const list = raw.results || (raw.data && raw.data.results) || []
        this.exams = list.map(exam => ({
          ...exam,
          subjectName: exam.subject_name || 'عام',
          yearName: exam.year_name || (exam.year && exam.year.name_ar) || '',
          classTrackName: exam.class_track_name || '',
          versionsCount: exam.versions_count ?? (exam.versions_list || []).length,
          studentsCount: exam.students_count ?? 0,
        }))
      } catch (err) {
        console.error('Failed loading approved bank exams for print center:', err)
        this.exams = []
      } finally {
        this.loading = false
      }
    },

    openExamWorkspace(exam) {
      this.selectedExam = exam
    },

    closeExamWorkspace() {
      this.selectedExam = null
      this.loadApprovedBankExams()
    },

    goPrintQuestions() {
      if (!this.selectedExam?.id) return
      this.$router.push({ path: '/exams-print-questions', query: { examId: this.selectedExam.id } })
    },

    goPrintOmrSheets() {
      if (!this.selectedExam?.id) return
      this.$router.push({ path: '/exams-print-sheets', query: { examId: this.selectedExam.id } })
    },

    goPrintKey() {
      if (!this.selectedExam?.id) return
      this.$router.push({ path: '/exams-print-key', query: { examId: this.selectedExam.id } })
    },
  },
}
</script>

<style scoped>
.main-card {
  background: rgb(var(--v-theme-surface)) !important;
  border: 1px solid rgba(var(--v-border-color), 0.14);
  box-shadow: 0 4px 14px rgba(0, 0, 0, 0.03);
}

.official-print-table th {
  background: rgba(148, 163, 184, 0.08) !important;
  font-size: 0.8rem !important;
  font-weight: 800 !important;
}

.exam-row:hover {
  background: rgba(var(--v-theme-primary), 0.04) !important;
}

.gap-2 { gap: 8px; }
.gap-3 { gap: 12px; }
</style>
