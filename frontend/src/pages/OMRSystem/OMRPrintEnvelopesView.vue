<template>
  <div class="omr-print-envelopes-page">
    <!-- Unified Layout-Matching Skeleton Loader (same pattern as CustomDataTable & SideBar) -->
    <template v-if="loading">
      <div class="main-card rounded-2xl pa-4 mb-5">
        <v-skeleton-loader type="list-item-avatar" class="mb-3 bg-transparent" />
        <v-row dense>
          <v-col v-for="n in 4" :key="n" cols="12" sm="6" md="3">
            <v-skeleton-loader type="list-item-two-line" class="rounded-xl border bg-transparent" />
          </v-col>
        </v-row>
      </div>
      <div class="main-card rounded-2xl overflow-hidden pa-4">
        <v-skeleton-loader type="table-heading, table-row-divider@5" class="bg-transparent" />
      </div>
    </template>

    <!-- Error / Not Found State -->
    <div v-else-if="loadError || !exam" class="main-card rounded-2xl pa-8 text-center">
      <v-icon size="44" color="warning" class="mb-3">mdi-alert-circle-outline</v-icon>
      <div class="text-subtitle-1 font-weight-bold mb-1">{{ loadError || 'تعذّر العثور على الاختبار المطلوب' }}</div>
      <div class="text-caption text-medium-emphasis mb-5">
        تأكد من أن الاختبار معتمد ومجهّز للطباعة ثم أعد المحاولة.
      </div>
      <div class="d-flex align-center justify-center gap-2 flex-wrap">
        <custom-btn type="show" label="العودة لسجل طباعة الاختبارات" icon="mdi-arrow-right" variant="outlined" color="secondary" :click="goBackToRegistry" />
        <custom-btn type="refresh" label="إعادة المحاولة" :click="loadExam" />
      </div>
    </div>

    <!-- Standalone Envelopes & Printing Workstation -->
    <template v-else>
      <ExamPrintEnvelopesWorkspace
        :exam="exam"
        :show-back="true"
        @close="goBackToRegistry"
        @open-questions-print="openOfficialPrint('questions')"
        @open-omr-print="openOfficialPrint('sheets')"
      />

      <ExamOfficialPrintDialog
        v-model="officialPrintDialog"
        :exam="exam"
        :initial-type="printDialogType"
        :preview-only="false"
      />
    </template>
  </div>
</template>

<script setup>
import { computed, getCurrentInstance, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { examsService } from '@/services/examsService'
import ExamPrintEnvelopesWorkspace from '../ExamGenerator/components/ExamPrintEnvelopesWorkspace.vue'
import ExamOfficialPrintDialog from '../ExamGenerator/components/ExamOfficialPrintDialog.vue'

const props = defineProps({
  examId: { type: [String, Number], default: null },
  name_ar: { type: String, default: '' },
  name_en: { type: String, default: '' },
})

const route = useRoute()
const router = useRouter()
const { proxy } = getCurrentInstance()

const loading = ref(true)
const loadError = ref('')
const exam = ref(null)
const officialPrintDialog = ref(false)
const printDialogType = ref('questions')

const resolvedExamId = computed(() => route.query?.examId || route.query?.exam_id || route.params?.examId || props.examId)

async function loadExam() {
  const id = resolvedExamId.value
  if (!id || !/^\d+$/.test(String(id))) {
    exam.value = null
    loadError.value = 'معرّف الاختبار غير صالح.'
    loading.value = false
    return
  }

  loading.value = true
  loadError.value = ''
  try {
    const raw = await examsService.getArchivedExamById(id)
    const data = raw?.data || raw || {}
    const isEligible = data.id && data.is_approved && (
      data.creation_mode === 'imported_models' || Boolean(data.active_distribution)
    )
    if (!isEligible) {
      exam.value = null
      loadError.value = 'هذا الاختبار غير معتمد أو غير جاهز بعد لمرحلة المظاريف والطباعة.'
      return
    }
    exam.value = {
      ...data,
      subjectName: data.subject_name || 'عام',
      yearName: data.year_name || (data.year && data.year.name_ar) || '',
      classTrackName: data.class_track_name || '',
      versionsCount: data.versions_count ?? (data.versions_list || []).length,
      studentsCount: data.students_count ?? 0,
    }
  } catch (err) {
    exam.value = null
    const msg = err?.response?.data?.message || 'تعذّر تحميل بيانات الاختبار من الخادم.'
    loadError.value = msg
    if (proxy?.$alert) proxy.$alert('errorData', { message: msg })
  } finally {
    loading.value = false
  }
}

function goBackToRegistry() {
  router.push({ name: 'omr-print-registry' })
}

function openOfficialPrint(type = 'questions') {
  printDialogType.value = type
  officialPrintDialog.value = true
}

watch(resolvedExamId, () => loadExam(), { immediate: true })
</script>

<style scoped>
.main-card {
  background: rgb(var(--v-theme-surface));
  border: 1px solid rgba(var(--v-border-color), 0.14);
}
.gap-2 { gap: 8px; }
</style>
