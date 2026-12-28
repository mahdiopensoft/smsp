<template>
  <div class="bank-exam-print-center">
    <!-- ════════════════════════════════════════════════════════════ -->
    <!-- VIEW 1: DIRECT APPROVED BANK-GENERATED EXAMS LIST            -->
    <!-- ════════════════════════════════════════════════════════════ -->
    <div v-if="!selectedExam">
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
            :clearable="false"
          />
          <v-col cols="auto" class="d-flex align-center gap-2 flex-wrap">
            <custom-btn
              type="filter"
              label="فلترة"
              color="primary"
              class="font-weight-bold px-6 mb-4"
              :click="applyFilter"
            />
            <custom-btn
              icon="filter-off"
              label="الغاء فلترة"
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
          :actions="true"
          class="bg-transparent"
          :actionList="(item) => getRowActions(item)"
        >
          <template v-slot:item-slot="{ item, key }">
            <template v-if="key === 'title'">
              <div class="py-1">
                <div class="d-flex align-center gap-2 flex-wrap">
                  <span class="font-weight-bold text-subtitle-2">{{ item.title }}</span>
                  <v-chip
                    size="x-small"
                    :color="item.creation_mode === 'imported_models' ? 'info' : 'primary'"
                    variant="tonal"
                    class="font-weight-medium"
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
              <v-chip size="x-small" color="primary" variant="tonal" class="font-weight-medium font-mono">
                {{ item.versionsCount }} نموذج
              </v-chip>
            </template>

            <template v-else-if="key === 'studentsCount'">
              <v-chip size="x-small" :color="item.studentsCount > 0 ? 'success' : 'warning'" variant="tonal" class="font-weight-medium">
                {{ item.studentsCount }} طالب
              </v-chip>
            </template>

            <template v-else-if="key === 'approved_at'">
              <span class="text-body-2 font-weight-medium">
                {{ item.approved_at ? String(item.approved_at).slice(0, 10) : '—' }}
              </span>
            </template>
          </template>
        </custom-data-table>
      </div>
    </div>

    <!-- ════════════════════════════════════════════════════════════ -->
    <!-- VIEW 2: EXAM DIRECT PRINT & ENVELOPES WORKSTATION            -->
    <!-- ════════════════════════════════════════════════════════════ -->
    <div v-else>
      <ExamPrintEnvelopesWorkspace
        :exam="selectedExam"
        :show-back="true"
        @close="closeExamWorkspace"
        @open-questions-print="openOfficialPrint(selectedExam, 'questions')"
        @open-omr-print="openOfficialPrint(selectedExam, 'sheets')"
      />
    </div>

    <!-- Unified Official Print Dialog (Questions / Answer Key / OMR Sheet — Print & Export Enabled) -->
    <ExamOfficialPrintDialog
      v-model="officialPrintDialog"
      :exam="printDialogExam"
      :initial-type="printDialogType"
      :preview-only="false"
    />
  </div>
</template>

<script>
import ExamPrintEnvelopesWorkspace from '../ExamGenerator/components/ExamPrintEnvelopesWorkspace.vue'
import ExamOfficialPrintDialog from '../ExamGenerator/components/ExamOfficialPrintDialog.vue'

export default {
  name: 'OMRPrintRegistryView',

  components: {
    ExamPrintEnvelopesWorkspace,
    ExamOfficialPrintDialog,
  },

  data() {
    return {
      loading: false,
      officialPrintDialog: false,
      printDialogExam: null,
      printDialogType: 'questions',
      filterCreationMode: 'all',
      appliedCreationMode: 'all',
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
        if (this.appliedCreationMode && this.appliedCreationMode !== 'all') {
          queryParams.creation_mode = this.appliedCreationMode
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
      this.appliedCreationMode = this.filterCreationMode || 'all'
      this.getData({ params: { page: 1, perPage: 12 } })
    },

    resetFilter() {
      this.filterCreationMode = 'all'
      this.appliedCreationMode = 'all'
      this.getData({ params: { page: 1, perPage: 12 } })
    },

    getRowActions(item) {
      return [
        {
          title_ar: 'فتح المظاريف والطباعة',
          title_en: 'Open Envelopes & Print',
          click: (blank = false) => {
            if (blank) {
              const resolved = this.$router.resolve({ path: '/omr-print-registry', query: { examId: item.id } })
              window.open(resolved.href, '_blank')
              return
            }
            this.openExamWorkspace(item)
          },
        },
        {
          title_ar: 'طباعة الأسئلة والمفتاح وOMR',
          title_en: 'Print Questions, Key & OMR',
          click: () => this.openOfficialPrint(item, 'questions'),
        },
      ]
    },

    openOfficialPrint(exam, type = 'questions') {
      if (!exam?.id) return
      this.printDialogExam = exam
      this.printDialogType = type
      this.officialPrintDialog = true
    },

    openExamWorkspace(exam) {
      this.selectedExam = exam
    },

    closeExamWorkspace() {
      this.selectedExam = null
      this.officialPrintDialog = false
      this.getData()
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
