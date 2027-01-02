<template>
  <div dir="rtl">
    <filter-fields label="خيارات التصفية والبحث المتقدم" class="main-card border-0 pa-5 rounded-2xl mb-6">
      <v-row dense class="align-center">
        <auto-list v-model="selectedGovId" name="ExamHubGovernorate" :objects="govObjects" label="المحافظة" cols="2" :add="false" :loading="loadingScope" @update:model-value="onGovChanged" />
        <auto-list v-model="selectedDirId" name="ExamHubDirectorate" :objects="dirObjects" label="المديرية" cols="2" :add="false" :loading="loadingScope" @update:model-value="onDirChanged" />
        <auto-list v-model="selectedCenterId" name="ExamHubCenter" :objects="centerObjects" label="المركز الامتحاني" cols="3" :add="false" :loading="loadingScope" @update:model-value="onCenterChanged" />
        <auto-list v-model="selectedExamId" name="ExamHubModel" icon="file-document-outline" :objects="examObjects" label="الاختبار المعتمد *" cols="3" :add="false" :loading="loadingScope" @update:model-value="onExamChanged" />
        <v-col cols="auto" class="d-flex align-center gap-2">
          <custom-btn type="filter" label="فلترة" color="primary" class="font-weight-bold mb-6" :click="applyFilters" />
          <custom-btn icon="filter-off" label="الغاء فلترة" variant="tonal" color="error" class="font-weight-bold mb-6" :click="resetAllFilters" />
          <custom-btn v-if="appliedExamId && summary.total_archived_sheets > 0" icon="mdi-folder-zip-outline" variant="outlined" color="primary" label="ZIP" class="mb-6" :click="downloadFullZip" />
        </v-col>
      </v-row>
    </filter-fields>

    <v-alert v-if="!loadingScope && exams.length === 0" type="info" variant="tonal" density="compact" class="mb-4">
      لا توجد اختبارات معتمد استلام مظاريفها بعد. اعتمد استلام مركز واحد على الأقل من شاشة «استلام المظاريف للتصحيح» لتظهر هنا.
    </v-alert>

    <!-- شريط الإحصائيات + التبويبات الثلاثة (تظهر أسفل الفلاتر الثابتة فلا يقفز مربع الفلاتر أبداً) -->
    <template v-if="appliedExamId">
      <ArchiveStatsStrip
        :cards="headerStatCards"
        :loading="loadingTree"
        :selected-key="selectedStatKey"
        class="mb-4"
        @select="onStatCardSelect"
      />
      <div class="archive-nav-bar mb-4">
        <button
          type="button"
          class="archive-nav-btn"
          :class="{ 'is-active': activeTab === 'upload' }"
          @click="activeTab = 'upload'"
        >
          <span class="step-badge">1</span>
          <v-icon size="18">mdi-file-upload-outline</v-icon>
          <span>سحب ورفع الأوراق</span>
        </button>

        <button
          type="button"
          class="archive-nav-btn"
          :class="{ 'is-active': activeTab === 'tree' }"
          @click="activeTab = 'tree'"
        >
          <span class="step-badge">2</span>
          <v-icon size="18">mdi-file-tree-outline</v-icon>
          <span>مستعرض الأرشيف الشجري</span>
          <v-chip size="x-small" color="primary" variant="tonal" label class="font-weight-medium font-mono ms-1">
            {{ effectiveSummary.total_envelopes || 0 }}
          </v-chip>
        </button>

        <button
          type="button"
          class="archive-nav-btn"
          :class="{ 'is-active': activeTab === 'quarantine' }"
          @click="activeTab = 'quarantine'"
        >
          <span class="step-badge">3</span>
          <v-icon size="18">mdi-alert-circle-outline</v-icon>
          <span>صندوق العزل والمشكلات</span>
          <v-chip
            v-if="(effectiveSummary.total_quarantine_pending || 0) > 0"
            size="x-small"
            color="warning"
            variant="tonal"
            label
            class="font-weight-medium font-mono ms-1"
          >
            {{ effectiveSummary.total_quarantine_pending }}
          </v-chip>
        </button>
      </div>

      <!-- عرض تبويب واحد فقط في كل مرة (v-if يمنع تداخل d-flex) -->
      <div class="rounded-2xl border bg-surface pa-4 pa-md-5 elevation-1">
        <UploadScanTab
          v-if="activeTab === 'upload'"
          :exam-id="appliedExamId"
          :center-id="appliedCenterId === 'all' ? null : appliedCenterId"
          :envelopes="flatEnvelopes"
          @uploaded="refreshAll"
          @open-tree="activeTab = 'tree'"
        />

        <ArchiveTreeTab
          v-else-if="activeTab === 'tree'"
          :exam-id="appliedExamId"
          :governorates="filteredGovernorates"
          :loading="loadingTree"
          :expand-mode="treeExpandMode"
          :expand-trigger="treeExpandTrigger"
          @updated="refreshAll"
          @open-quarantine="onOpenEnvQuarantine"
          @clear-filter="() => { selectedStatKey = ''; treeExpandMode = 'gov'; treeExpandTrigger++ }"
        />

        <QuarantineTab
          v-else-if="activeTab === 'quarantine'"
          ref="quarantineTabRef"
          :exam-id="appliedExamId"
          :initial-search="quarantineSearch"
          @updated="refreshAll"
        />
      </div>
    </template>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, getCurrentInstance } from 'vue'
import { useRoute } from 'vue-router'
import api from '@/services/omr/client.js'
import UploadScanTab from './scan_archive/UploadScanTab.vue'
import ArchiveTreeTab from './scan_archive/ArchiveTreeTab.vue'
import QuarantineTab from './scan_archive/QuarantineTab.vue'
import ArchiveStatsStrip from './scan_archive/ArchiveStatsStrip.vue'

const route = useRoute()
const instance = getCurrentInstance()
const showAlert = (type, payload) => instance?.appContext?.config?.globalProperties?.$alert?.(type, payload)

const activeTab = ref('upload')
const quarantineSearch = ref('')
const onOpenEnvQuarantine = (code) => {
  quarantineSearch.value = String(code || '')
  activeTab.value = 'quarantine'
}
const loadingScope = ref(false)
const loadingTree = ref(false)
const exams = ref([])
const scopeMeta = ref({ governorates: [], directorates: [], centers: [] })
const selectedGovId = ref('all')
const selectedDirId = ref('all')
const selectedCenterId = ref('all')
const selectedExamId = ref(null)
const appliedGovId = ref('all')
const appliedDirId = ref('all')
const appliedCenterId = ref('all')
const appliedExamId = ref(null)
const allGovernorates = ref([])
const governorates = ref([])
const summary = ref({})
const quarantineTabRef = ref(null)

const filteredGovernorates = computed(() => {
  const gId = appliedGovId.value
  const dId = appliedDirId.value
  return governorates.value
    .filter((g) => gId === 'all' || !gId || Number(g.id) === Number(gId))
    .map((g) => ({
      ...g,
      directorates: (g.directorates || []).filter((d) => dId === 'all' || !dId || Number(d.id) === Number(dId)),
    }))
    .filter((g) => g.directorates.length > 0)
})

const selectedStatKey = ref('')
const treeExpandMode = ref('gov')
const treeExpandTrigger = ref(0)

const isGeoFiltered = computed(() => (
  (appliedGovId.value && appliedGovId.value !== 'all') || (appliedDirId.value && appliedDirId.value !== 'all') || (appliedCenterId.value && appliedCenterId.value !== 'all')
))

const effectiveSummary = computed(() => {
  if (!isGeoFiltered.value) return summary.value
  const ctrs = filteredGovernorates.value.flatMap((g) => (g.directorates || []).flatMap((d) => d.centers || []))
  return {
    total_governorates: filteredGovernorates.value.length,
    total_directorates: filteredGovernorates.value.reduce((s, g) => s + (g.directorates || []).length, 0),
    total_centers: ctrs.length,
    total_envelopes: ctrs.reduce((s, c) => s + (c.envelopes || []).length, 0),
    total_archived_sheets: ctrs.reduce((s, c) => s + Number(c.archived_count || 0), 0),
    total_quarantine_pending: ctrs.reduce((s, c) => s + Number(c.quarantine_pending || 0), 0),
  }
})

const headerStatCards = computed(() => [
  { key: 'governorates', title: 'المحافظات', count: effectiveSummary.value.total_governorates || 0, icon: 'mdi-map-marker-outline', color: '#0F766E' },
  { key: 'directorates', title: 'المديريات', count: effectiveSummary.value.total_directorates || 0, icon: 'mdi-city-variant-outline', color: '#D97706' },
  { key: 'centers', title: 'المراكز المعتمدة', count: effectiveSummary.value.total_centers || 0, icon: 'mdi-office-building-marker-outline', color: '#7C3AED' },
  { key: 'envelopes', title: 'المظاريف المعتمدة', count: effectiveSummary.value.total_envelopes || 0, icon: 'mdi-package-variant-closed', color: '#1976D2' },
  { key: 'archived', title: 'المؤرشف فعلياً', count: effectiveSummary.value.total_archived_sheets || 0, icon: 'mdi-folder-check-outline', color: '#2E7D32' },
  { key: 'quarantine', title: 'العزل المعلّق', count: effectiveSummary.value.total_quarantine_pending || 0, icon: 'mdi-alert-circle-outline', color: (effectiveSummary.value.total_quarantine_pending || 0) > 0 ? '#ED6C02' : '#64748B' },
])

const onStatCardSelect = (card) => {
  selectedStatKey.value = card.key
  if (card.key === 'quarantine') {
    activeTab.value = 'quarantine'
    return
  }
  const modeMap = {
    governorates: 'gov',
    directorates: 'dir',
    centers: 'center',
    envelopes: 'env',
    archived: 'archived',
  }
  treeExpandMode.value = modeMap[card.key] || 'gov'
  treeExpandTrigger.value += 1
  activeTab.value = 'tree'
}

const examObjects = computed(() =>
  exams.value.map((e) => ({
    value: e.id,
    title: `${e.title}${e.subject_name ? ` — ${e.subject_name}` : ''}`,
  }))
)

const flatEnvelopes = computed(() => {
  const out = []
  for (const g of filteredGovernorates.value) {
    for (const d of g.directorates || []) {
      for (const c of d.centers || []) {
        for (const env of c.envelopes || []) {
          out.push({ ...env, governorate_name: g.name, directorate_name: d.name, exam_center_name: c.name })
        }
      }
    }
  }
  return out
})

const govObjects = computed(() => [{ value: 'all', title: 'كل المحافظات المستلمة' }, ...(scopeMeta.value.governorates || []).map((g) => ({ value: g.id, title: g.name }))])
const dirObjects = computed(() => [{ value: 'all', title: 'كل المديريات المستلمة' }, ...(scopeMeta.value.directorates || []).map((d) => ({ value: d.id, title: d.name }))])
const centerObjects = computed(() => [{ value: 'all', title: 'كل المراكز المستلمة' }, ...(scopeMeta.value.centers || []).map((c) => ({ value: c.id, title: c.name }))])

const fetchScope = async () => {
  loadingScope.value = true
  try {
    const params = {}
    if (selectedGovId.value && selectedGovId.value !== 'all') params.governorate_id = selectedGovId.value
    if (selectedDirId.value && selectedDirId.value !== 'all') params.directorate_id = selectedDirId.value
    if (selectedCenterId.value && selectedCenterId.value !== 'all') params.center_id = selectedCenterId.value
    const resp = await api.get('/api/omr/scan-archive/scope-options/', { params })
    scopeMeta.value = { governorates: resp.data?.governorates || [], directorates: resp.data?.directorates || [], centers: resp.data?.centers || [] }
    exams.value = resp.data?.exams || []
    if (selectedExamId.value && !exams.value.some((e) => Number(e.id) === Number(selectedExamId.value))) {
      selectedExamId.value = exams.value.length === 1 ? exams.value[0].id : null
    }
  } catch (err) {
    showAlert('errorData', { message: err?.response?.data?.message || 'تعذر جلب خيارات التصفية.' })
  } finally {
    loadingScope.value = false
  }
}

const onGovChanged = async () => { selectedDirId.value = 'all'; selectedCenterId.value = 'all'; await fetchScope() }
const onDirChanged = async () => { selectedCenterId.value = 'all'; await fetchScope() }
const onCenterChanged = async () => { await fetchScope() }
const onExamChanged = () => {}

const applyFilters = async () => {
  appliedGovId.value = selectedGovId.value
  appliedDirId.value = selectedDirId.value
  appliedCenterId.value = selectedCenterId.value
  appliedExamId.value = selectedExamId.value
  await refreshAll()
}

const loadExams = async () => {
  await fetchScope()
  const qExam = Number(route.query.exam || route.query.exam_id || 0)
  if (qExam && exams.value.some((e) => Number(e.id) === qExam)) { selectedExamId.value = qExam; await applyFilters() }
  else if (!selectedExamId.value && exams.value.length === 1) { selectedExamId.value = exams.value[0].id; await applyFilters() }
}

const loadTree = async () => {
  if (!appliedExamId.value) {
    allGovernorates.value = []
    governorates.value = []
    summary.value = {}
    return
  }
  loadingTree.value = true
  try {
    const params = { exam_id: appliedExamId.value }
    if (appliedCenterId.value && appliedCenterId.value !== 'all') {
      params.center_id = appliedCenterId.value
    }
    const resp = await api.get('/api/omr/scan-archive/tree/', { params })
    governorates.value = resp.data?.governorates || []
    if (!params.center_id) allGovernorates.value = governorates.value
    summary.value = resp.data?.summary || {}
  } catch (err) {
    showAlert('errorData', { message: err?.response?.data?.message || 'تعذر تحميل شجرة الأرشيف.' })
  } finally {
    loadingTree.value = false
  }
}

const refreshAll = async () => {
  await loadTree()
  if (quarantineTabRef.value?.fetchItems) {
    await quarantineTabRef.value.fetchItems()
  }
}

const resetAllFilters = async () => {
  selectedGovId.value = 'all'
  selectedDirId.value = 'all'
  selectedCenterId.value = 'all'
  selectedExamId.value = null
  appliedGovId.value = 'all'
  appliedDirId.value = 'all'
  appliedCenterId.value = 'all'
  appliedExamId.value = null
  selectedStatKey.value = 'all'
  allGovernorates.value = []
  governorates.value = []
  summary.value = {}
  await fetchScope()
}

const downloadFullZip = async () => {
  if (!appliedExamId.value) return
  try {
    const params = { exam_id: appliedExamId.value }
    if (appliedCenterId.value && appliedCenterId.value !== 'all') {
      params.center_id = appliedCenterId.value
    }
    const resp = await api.get('/api/omr/scan-archive/export-zip/', { params, responseType: 'blob' })
    const url = window.URL.createObjectURL(new Blob([resp.data]))
    const a = document.createElement('a')
    a.href = url
    a.download = `archive_exam_${appliedExamId.value}.zip`
    document.body.appendChild(a)
    a.click()
    a.remove()
    window.URL.revokeObjectURL(url)
  } catch (err) {
    showAlert('errorData', { message: err?.response?.data?.message || 'تعذر تنزيل أرشيف ZIP.' })
  }
}

onMounted(loadExams)
</script>

<style scoped>
.archive-nav-bar {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
}
.archive-nav-btn {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  padding: 12px 16px;
  border-radius: 12px;
  border: 1px solid rgba(var(--v-border-color), 0.16);
  background: rgb(var(--v-theme-surface));
  color: rgba(var(--v-theme-on-surface), 0.78);
  font-weight: 600;
  font-size: 0.9rem;
  cursor: pointer;
  transition: all 0.2s ease;
}
.archive-nav-btn:hover {
  border-color: rgba(var(--v-theme-primary), 0.4);
}
.archive-nav-btn.is-active {
  border-color: rgb(var(--v-theme-primary));
  background: rgba(var(--v-theme-primary), 0.08);
  color: rgb(var(--v-theme-primary));
}
.step-badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 22px;
  height: 22px;
  border-radius: 6px;
  background: rgba(var(--v-theme-on-surface), 0.08);
  font-size: 0.75rem;
  font-weight: 700;
}
.archive-nav-btn.is-active .step-badge {
  background: rgb(var(--v-theme-primary));
  color: #fff;
}
@media (max-width: 768px) {
  .archive-nav-bar { grid-template-columns: 1fr; }
}
</style>
