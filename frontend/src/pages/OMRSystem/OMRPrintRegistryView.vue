<template>
  <div class="bank-exam-print-center">
    <!-- Unified Filter Bar -->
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
            class="px-6 mb-4"
            :click="applyFilter"
          />
          <custom-btn
            type="cancel_filter"
            icon="filter-off"
            label="الغاء فلترة"
            variant="tonal"
            color="error"
            class="mb-4"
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
        <template #item-slot="{ item, key }">
          <template v-if="key === 'title'">
            <div class="py-1">
              <div class="font-weight-medium text-subtitle-2">{{ item.title }}</div>
              <div class="d-flex align-center gap-2 flex-wrap mt-1">
                <v-chip
                  label
                  size="x-small"
                  :color="item.creation_mode === 'imported_models' ? 'info' : 'secondary'"
                  variant="tonal"
                  class="font-weight-medium"
                >
                  <v-icon start size="12">{{ item.creation_mode === 'imported_models' ? 'mdi-file-excel-outline' : 'mdi-database-check-outline' }}</v-icon>
                  {{ item.creation_mode === 'imported_models' ? 'نماذج جاهزة' : 'بنك الأسئلة' }}
                </v-chip>
                <span class="text-caption font-mono text-medium-emphasis">{{ item.uniqueCode || `#${item.id}` }}</span>
              </div>
            </div>
          </template>

          <template v-else-if="key === 'subjectName'">
            <div style="max-width: 145px;">
              <div class="font-weight-medium text-body-2 text-truncate" :title="item.subjectName">{{ item.subjectName }}</div>
              <div class="text-caption text-medium-emphasis text-truncate" :title="item.classTrackName || item.yearName || ''">{{ item.classTrackName || item.yearName || '—' }}</div>
            </div>
          </template>

          <template v-else-if="key === 'versionsCount'">
            <v-chip label size="small" color="secondary" variant="tonal" class="font-weight-medium font-mono px-2">
              {{ item.versionsCount }} نموذج
            </v-chip>
          </template>

          <template v-else-if="key === 'studentsCount'">
            <v-chip label size="small" :color="item.studentsCount > 0 ? 'success' : 'warning'" variant="tonal" class="font-weight-medium font-mono px-2">
              {{ item.studentsCount }} طالب
            </v-chip>
          </template>

          <template v-else-if="key === 'printStatus'">
            <div class="d-flex flex-column align-center py-1">
              <v-chip
                label
                size="small"
                :color="item.printStatus?.color || 'grey'"
                variant="tonal"
                class="font-weight-medium px-2"
              >
                <v-icon start size="14">{{ item.printStatus?.icon || 'mdi-clock-outline' }}</v-icon>
                {{ item.printStatus?.label || 'قيد الانتظار' }}
              </v-chip>
              <div
                v-if="item.printStatus?.detail"
                class="text-caption text-medium-emphasis mt-1 text-no-wrap"
              >
                {{ item.printStatus.detail }}
              </div>
            </div>
          </template>

          <template v-else-if="key === 'approved_at'">
            <span class="text-body-2 font-mono text-no-wrap">
              {{ item.approved_at ? String(item.approved_at).slice(0, 10) : '—' }}
            </span>
          </template>
        </template>
      </custom-data-table>
    </div>

    <!-- Unified Official Print Dialog (Questions / Answer Key / OMR Sheet) -->
    <ExamOfficialPrintDialog
      v-model="officialPrintDialog"
      :exam="printDialogExam"
      :initial-type="printDialogType"
      :preview-only="printDialogPreviewOnly"
    />
  </div>
</template>

<script>
import { examsService } from '@/services/examsService'
import ExamOfficialPrintDialog from '../ExamGenerator/components/ExamOfficialPrintDialog.vue'

export default {
  name: 'OMRPrintRegistryView',

  components: {
    ExamOfficialPrintDialog,
  },

  data() {
    return {
      loading: false,
      officialPrintDialog: false,
      printDialogExam: null,
      printDialogType: 'questions',
      printDialogPreviewOnly: false,
      filterCreationMode: 'all',
      appliedCreationMode: 'all',
      creationModeOptions: [
        { text: 'الكل (النماذج الجاهزة + بنك الأسئلة الموزّع)', value: 'all' },
        { text: 'النماذج الجاهزة (بعد الاعتماد مباشرة)', value: 'imported_models' },
        { text: 'اختبارات بنك الأسئلة (بعد الاعتماد والتوزيع)', value: 'bank_generated' },
      ],
      tableItems: { results: [], pagination: { count: 0, num_pages: 1, current_page: 1, page_size: 10 } },
      headers: [
        { title: 'الاختبار', key: 'title', sortable: true, width: '175px' },
        { title: 'المادة / الصف', key: 'subjectName', sortable: false, width: '145px' },
        { title: 'النماذج', key: 'versionsCount', align: 'center', sortable: false, width: '80px' },
        { title: 'الطلاب', key: 'studentsCount', align: 'center', sortable: false, width: '85px' },
        { title: 'حالة الطباعة', key: 'printStatus', align: 'center', sortable: false, width: '155px' },
        { title: 'الاعتماد', key: 'approved_at', align: 'center', sortable: true, width: '95px' },
      ],
    }
  },

  created() {
    const qExamId = this.$route?.query?.examId || this.$route?.query?.exam_id
    if (qExamId && /^\d+$/.test(String(qExamId))) {
      this.$router.replace({ name: 'omr-print-envelopes', query: { examId: String(qExamId) } })
    }
  },

  methods: {
    async getData(tableParams = null) {
      this.loading = true
      try {
        const queryParams = tableParams?.params
          ? { ...tableParams.params, hasPagination: true }
          : { page: 1, page_size: 10, hasPagination: true }
        // CustomDataTable defaults to sort_by='id' (oldest first); flip default to newest added first
        if (!queryParams.sort_by || queryParams.sort_by === 'id') {
          queryParams.sort_by = '-id'
        }
        queryParams.ready_for_print = 'true'
        if (this.appliedCreationMode && this.appliedCreationMode !== 'all') {
          queryParams.creation_mode = this.appliedCreationMode
        }

        const raw = await examsService.getArchivedExams(queryParams)
        const list = raw?.results || (raw?.data && raw.data.results) || []
        const enriched = list.map((exam) => ({
          ...exam,
          subjectName: exam.subject_name || 'عام',
          yearName: exam.year_name || (exam.year && exam.year.name_ar) || '',
          classTrackName: exam.class_track_name || '',
          versionsCount: exam.versions_count ?? (exam.versions_list || []).length,
          studentsCount: exam.students_count ?? 0,
          printStatus: exam.print_status || null,
        }))

        this.tableItems = {
          ...raw,
          results: enriched,
          pagination: raw?.pagination || (raw?.data && raw.data.pagination) || {
            count: enriched.length,
            num_pages: 1,
            current_page: queryParams.page || 1,
            page_size: queryParams.page_size || queryParams.perPage || 10,
          },
        }
      } catch (err) {
        if (this.$alert) this.$alert('errorData', { message: err?.response?.data?.message || 'تعذّر تحميل سجل الاختبارات الجاهزة للطباعة.' })
        this.tableItems = { results: [], pagination: { count: 0, num_pages: 1, current_page: 1, page_size: 10 } }
      } finally {
        this.loading = false
      }
    },

    applyFilter() {
      this.appliedCreationMode = this.filterCreationMode || 'all'
      this.getData({ params: { page: 1, page_size: 10 } })
    },

    resetFilter() {
      this.filterCreationMode = 'all'
      this.appliedCreationMode = 'all'
      this.getData({ params: { page: 1, page_size: 10 } })
    },

    getRowActions(item) {
      const code = item.printStatus?.code || 'pending'
      const gov = item.printStatus?.governance || {}
      const primaryLabels = {
        pending: 'توليد المظاريف وبدء الطباعة',
        awaiting_confirmation: 'متابعة وتأكيد خروج الأوراق',
        failed: 'متابعة وإعادة محاولة الطباعة',
        printing: 'متابعة سير الطباعة',
        paused: 'استئناف مهمة الطباعة',
        printed: 'استعراض المظاريف / إعادة طباعة بسبب',
        sealed: 'استعراض المظاريف المختومة / إعادة طباعة',
        dispatched: 'استعراض المظاريف المُسلّمة / إعادة طباعة',
      }
      const isReadOnlyMaster = Boolean(gov.is_immutable) || ['printed', 'sealed', 'dispatched'].includes(code)
      return [
        {
          title_ar: gov.is_immutable ? 'استعراض سجل المظاريف (للقراءة فقط)' : (primaryLabels[code] || 'فتح المظاريف والطباعة'),
          title_en: 'Open Envelopes & Print',
          click: (blank = false) => {
            const target = { name: 'omr-print-envelopes', query: { examId: String(item.id) } }
            if (blank) {
              const resolved = this.$router.resolve(target)
              window.open(resolved.href, '_blank')
              return
            }
            this.$router.push(target)
          },
        },
        {
          title_ar: isReadOnlyMaster ? 'معاينة النماذج والمفتاح (للقراءة فقط)' : 'طباعة الأسئلة والمفتاح وOMR',
          title_en: 'Print Questions, Key & OMR',
          click: () => this.openOfficialPrint(item, 'questions', isReadOnlyMaster),
        },
      ]
    },

    openOfficialPrint(exam, type = 'questions', previewOnly = false) {
      if (!exam?.id) return
      this.printDialogExam = exam
      this.printDialogType = type
      this.printDialogPreviewOnly = Boolean(previewOnly)
      this.officialPrintDialog = true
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
</style>
