<template>
  <div class="bank-exam-print-center">
    <!-- ════════════════════════════════════════════════════════════ -->
    <!-- VIEW 1: DIRECT APPROVED BANK-GENERATED EXAMS LIST            -->
    <!-- ════════════════════════════════════════════════════════════ -->
    <div v-if="!selectedExam">
      <!-- Official Screen Header -->
      <div class="main-card rounded-2xl pa-4 px-5 mb-5">
        <div class="d-flex flex-column flex-md-row align-start align-md-center justify-space-between gap-3">
          <div class="d-flex align-center gap-3">
            <v-avatar color="primary" variant="tonal" size="44" class="rounded-xl">
              <v-icon size="24">mdi-printer-pos-outline</v-icon>
            </v-avatar>
            <div>
              <h1 class="text-h6 font-weight-black mb-0">طباعة أوراق الاختبار والإجابة</h1>
              <div class="text-caption text-medium-emphasis mt-0.5">
                النماذج الجاهزة تصل هنا تلقائياً بعد <strong>الاعتماد</strong>، والاختبارات المولّدة من بنك الأسئلة تصل هنا بعد <strong>الاعتماد والتوزيع</strong>.
              </div>
            </div>
          </div>

          <div class="d-flex align-center gap-2 flex-wrap">
            <custom-btn
              type="show"
              label="إعدادات الطباعة والمظاريف"
              icon="mdi-printer-settings"
              variant="outlined"
              color="primary"
              class="font-weight-bold"
              :click="() => $router.push('/exam-print-settings')"
            />
            <custom-btn
              type="show"
              label="النماذج الجاهزة"
              icon="mdi-file-excel-outline"
              variant="tonal"
              color="teal-darken-1"
              class="font-weight-bold"
              :click="() => $router.push('/ready-exams-archive')"
            />
            <custom-btn
              type="show"
              label="توزيع اختبارات البنك"
              icon="mdi-send-clock-outline"
              variant="tonal"
              color="secondary"
              class="font-weight-bold"
              :click="() => $router.push('/exam-dispatch')"
            />
          </div>
        </div>

        <!-- Quick Visual Roadmap Strip -->
        <div class="d-flex align-center gap-2 flex-wrap mt-3 pt-3 border-t border-slate-200 text-caption">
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

      <!-- Unified Filter Bar (No complex office/directorate/school tabs) -->
      <filter-fields label="بحث وتصفية الاختبارات الجاهزة للطباعة" class="main-card border-0 pa-5 rounded-2xl mb-6">
        <v-row dense class="align-center">
          <auto-list
            v-model="filterCreationMode"
            name="LocalTextOption"
            :objects="creationModeOptions"
            cols="3"
            label="مصدر الاختبار"
            icon="filter-variant"
            :add="false"
            @update:model-value="applyFilter"
          />
          <v-col cols="12" sm="6" md="4">
            <v-text-field
              v-model="searchQuery"
              label="بحث باسم الاختبار أو المادة أو الرمز"
              prepend-inner-icon="mdi-magnify"
              variant="outlined"
              density="compact"
              clearable
              hide-details
              class="mb-4"
              @keyup.enter="applyFilter"
              @click:clear="resetFilter"
            />
          </v-col>
          <v-col cols="auto" class="d-flex align-center gap-2 flex-wrap">
            <custom-btn
              type="show"
              label="عرض"
              color="primary"
              class="font-weight-bold px-6 mb-4"
              :click="applyFilter"
            />
            <custom-btn
              type="cancel_filter"
              label="إلغاء الفلترة"
              variant="tonal"
              color="error"
              class="font-weight-bold mb-4"
              :click="resetFilter"
            />
          </v-col>
        </v-row>
      </filter-fields>

      <!-- Unified Custom Data Table -->
      <div class="main-card rounded-2xl overflow-hidden mb-8">
        <custom-data-table
          :headers="headers"
          :items="tableItems"
          :getData="getData"
          :customLoading="loading"
          :hasFilter="false"
          :log="false"
          :restore="false"
          :showSelect="false"
          class="bg-transparent"
          :actionList="(item) => [
            { title_ar: 'فتح المظاريف والطباعة', title_en: 'Open Envelopes & Print', click: () => openExamWorkspace(item) },
            { title_ar: 'طباعة ورقة الأسئلة (600 DPI)', title_en: 'Print Question Paper', click: () => $router.push({ path: '/exams-print-questions', query: { examId: item.id } }) },
            { title_ar: 'طباعة أوراق التظليل (OMR)', title_en: 'Print OMR Sheets', click: () => $router.push({ path: '/exams-print-sheets', query: { examId: item.id } }) },
            { title_ar: 'طباعة مفتاح الإجابة', title_en: 'Print Answer Key', click: () => $router.push({ path: '/exams-print-key', query: { examId: item.id } }) },
          ]"
        >
          <template v-slot:item-slot="{ item, key }">
            <template v-if="key === 'title'">
              <div class="py-1 cursor-pointer" @click="openExamWorkspace(item)">
                <div class="d-flex align-center gap-2 flex-wrap">
                  <span class="font-weight-bold text-subtitle-2 text-primary">{{ item.title }}</span>
                  <v-chip
                    size="x-small"
                    :color="item.creation_mode === 'imported_models' ? 'teal-darken-1' : 'indigo'"
                    variant="tonal"
                    class="font-weight-bold"
                  >
                    <v-icon start size="12">{{ item.creation_mode === 'imported_models' ? 'mdi-file-excel-outline' : 'mdi-database-check-outline' }}</v-icon>
                    {{ item.creation_mode === 'imported_models' ? 'نماذج جاهزة (معتمد)' : 'بنك الأسئلة (موزّع)' }}
                  </v-chip>
                </div>
                <div class="text-caption font-mono text-medium-emphasis">{{ item.uniqueCode || `#${item.id}` }}</div>
              </div>
            </template>

            <template v-else-if="key === 'subjectName'">
              <div>
                <div class="font-weight-bold text-body-2">{{ item.subjectName }}</div>
                <div class="text-caption text-medium-emphasis">{{ item.classTrackName || item.yearName || '—' }}</div>
              </div>
            </template>

            <template v-else-if="key === 'versionsCount'">
              <v-chip size="x-small" color="indigo" variant="tonal" class="font-weight-bold font-mono">
                {{ item.versionsCount }} نموذج
              </v-chip>
            </template>

            <template v-else-if="key === 'studentsCount'">
              <v-chip size="x-small" :color="item.studentsCount > 0 ? 'success' : 'warning'" variant="tonal" class="font-weight-bold">
                {{ item.studentsCount }} طالب
              </v-chip>
            </template>

            <template v-else-if="key === 'approved_at'">
              <span class="font-mono text-caption text-medium-emphasis">
                {{ item.approved_at ? String(item.approved_at).slice(0, 10) : '—' }}
              </span>
            </template>

            <template v-else>
              {{ item[key] }}
            </template>
          </template>
        </custom-data-table>
      </div>
    </div>

    <!-- ════════════════════════════════════════════════════════════ -->
    <!-- VIEW 2: EXAM DIRECT PRINT & ENVELOPES WORKSTATION            -->
    <!-- ════════════════════════════════════════════════════════════ -->
    <div v-else>
      <div class="main-card rounded-2xl pa-5 mb-5">
        <div class="d-flex flex-column flex-md-row align-start align-md-center justify-space-between gap-3">
          <div class="d-flex align-center gap-3">
            <back-to class="rounded-xl" @click="closeExamWorkspace" />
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

          <!-- Direct Quick Print Actions (Unified custom-btn) -->
          <div class="d-flex align-center gap-2 flex-wrap">
            <custom-btn
              type="add"
              label="ورقة الأسئلة (600 DPI)"
              icon="mdi-file-document-outline"
              variant="tonal"
              color="primary"
              class="font-weight-bold"
              :click="goPrintQuestions"
            />
            <custom-btn
              type="add"
              label="أوراق التظليل (OMR)"
              icon="mdi-checkbox-multiple-marked-outline"
              variant="tonal"
              color="teal-darken-1"
              class="font-weight-bold"
              :click="goPrintOmrSheets"
            />
            <custom-btn
              type="add"
              label="مفتاح الإجابة"
              icon="mdi-key-variant"
              variant="tonal"
              color="success"
              class="font-weight-bold"
              :click="goPrintKey"
            />
            <custom-btn
              type="show"
              label="التصحيح الآلي (OMR)"
              icon="mdi-scanner"
              color="purple-darken-1"
              class="font-weight-bold text-white"
              :click="() => $router.push(`/omr-exams?open_exam_id=${selectedExam.id}`)"
            />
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
      filterCreationMode: 'all',
      creationModeOptions: [
        { text: 'الكل (النماذج الجاهزة + بنك الأسئلة الموزّع)', value: 'all' },
        { text: 'النماذج الجاهزة (بعد الاعتماد مباشرة)', value: 'imported_models' },
        { text: 'اختبارات بنك الأسئلة (بعد الاعتماد والتوزيع)', value: 'bank_generated' },
      ],
      tableItems: { results: [], pagination: { count: 0, num_pages: 1, current_page: 1, page_size: 12 } },
      selectedExam: null,
      headers: [
        { title: 'الاختبار الجاهز للطباعة', key: 'title', sortable: true },
        { title: 'المادة / الصف', key: 'subjectName', sortable: false },
        { title: 'النماذج', key: 'versionsCount', align: 'center', sortable: false },
        { title: 'الطلاب المسكّنون', key: 'studentsCount', align: 'center', sortable: false },
        { title: 'تاريخ الاعتماد', key: 'approved_at', align: 'center', sortable: true },
      ],
    }
  },

  async created() {
    await this.getData()
    const qExamId = this.$route?.query?.examId || this.$route?.query?.exam_id
    if (qExamId) {
      let match = (this.tableItems.results || []).find(e => String(e.id) === String(qExamId))
      if (!match) {
        try {
          const res = await this.$axios.get(`api/exams/exam-archive/${qExamId}/`)
          const exam = res.data || {}
          const isEligible = exam.id && exam.is_approved && (
            exam.creation_mode === 'imported_models' || Boolean(exam.active_distribution)
          )
          if (isEligible) {
            match = {
              ...exam,
              subjectName: exam.subject_name || 'عام',
              yearName: exam.year_name || (exam.year && exam.year.name_ar) || '',
              classTrackName: exam.class_track_name || '',
              versionsCount: exam.versions_count ?? (exam.versions_list || []).length,
              studentsCount: exam.students_count ?? 0,
            }
          }
        } catch (err) {
          console.error('Failed fetching target approved exam by id:', err)
        }
      }
      if (match) this.selectedExam = match
    }
  },

  methods: {
    async getData(tableParams = null) {
      this.loading = true
      try {
        let queryParams = {}
        if (tableParams && tableParams.params) {
          queryParams = { ...tableParams.params, hasPagination: true }
        } else {
          queryParams = { page: 1, perPage: 12, hasPagination: true }
        }
        queryParams.ready_for_print = 'true'
        if (this.filterCreationMode && this.filterCreationMode !== 'all') {
          queryParams.creation_mode = this.filterCreationMode
        }
        if (this.searchQuery && this.searchQuery.trim()) {
          queryParams.search = this.searchQuery.trim()
        }

        const response = await this.$axios.get('api/exams/exam-archive/', { params: queryParams })
        const raw = response.data || {}
        const list = raw.results || (raw.data && raw.data.results) || []
        const enriched = list.map(exam => ({
          ...exam,
          subjectName: exam.subject_name || 'عام',
          yearName: exam.year_name || (exam.year && exam.year.name_ar) || '',
          classTrackName: exam.class_track_name || '',
          versionsCount: exam.versions_count ?? (exam.versions_list || []).length,
          studentsCount: exam.students_count ?? 0,
        }))

        this.tableItems = {
          ...raw,
          results: enriched,
          pagination: raw.pagination || (raw.data && raw.data.pagination) || {
            count: enriched.length,
            num_pages: 1,
            current_page: queryParams.page || 1,
            page_size: queryParams.perPage || 12,
          },
        }
      } catch (err) {
        console.error('Failed loading approved bank exams for print center:', err)
        this.tableItems = { results: [], pagination: { count: 0, num_pages: 1, current_page: 1, page_size: 12 } }
      } finally {
        this.loading = false
      }
    },

    applyFilter() {
      this.getData({ params: { page: 1, perPage: 12 } })
    },

    resetFilter() {
      this.searchQuery = ''
      this.filterCreationMode = 'all'
      this.getData({ params: { page: 1, perPage: 12 } })
    },

    openExamWorkspace(exam) {
      this.selectedExam = exam
    },

    closeExamWorkspace() {
      this.selectedExam = null
      this.getData()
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

.gap-2 { gap: 8px; }
.gap-3 { gap: 12px; }
</style>
