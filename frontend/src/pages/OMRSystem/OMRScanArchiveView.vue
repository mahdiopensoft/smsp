<template>
  <div class="pa-4 pa-md-6" dir="rtl">
    <!-- مربع الفلاتر الموحّد (ثابت الموضع تماماً — لا يقفز أثناء التحميل أو الاختيار) -->
    <div class="rounded-2xl border bg-surface pa-4 mb-4 elevation-1">
      <filter-fields label="تصفية المحافظات والمراكز والاختبارات المعتمدة استلامها">
        <v-row dense class="align-center">
          <v-col cols="12" sm="6" md="2">
            <auto-list v-model="selectedGovId" name="ExamHubGovernorate" :objects="govObjects" label="1. المحافظة" cols="12" :add="false" :hide-details="true" :loading="loadingScope" @update:model-value="onGovChanged" />
          </v-col>
          <v-col cols="12" sm="6" md="2">
            <auto-list v-model="selectedDirId" name="ExamHubDirectorate" :objects="dirObjects" label="2. المديرية" cols="12" :add="false" :hide-details="true" :loading="loadingScope" @update:model-value="onDirChanged" />
          </v-col>
          <v-col cols="12" sm="6" md="2">
            <auto-list v-model="selectedCenterId" name="ExamHubCenter" :objects="centerObjects" label="3. المركز الامتحاني" cols="12" :add="false" :hide-details="true" :loading="loadingScope" @update:model-value="onCenterChanged" />
          </v-col>
          <v-col cols="12" sm="6" md="4">
            <auto-list v-model="selectedExamId" name="ExamHubModel" icon="file-document-outline" :objects="examObjects" label="4. الاختبار المعتمد *" cols="12" :add="false" :hide-details="true" :loading="loadingScope" @update:model-value="onExamChanged" />
          </v-col>
          <v-col cols="12" md="2" class="d-flex justify-end gap-2">
            <custom-btn icon="mdi-refresh" variant="tonal" label="تحديث" :loading="loadingTree || loadingScope" :click="refreshAll" />
            <custom-btn icon="mdi-folder-zip-outline" variant="outlined" color="primary" label="ZIP" :disabled="!selectedExamId || !(summary.total_archived_sheets > 0)" :click="downloadFullZip" />
          </v-col>
        </v-row>
      </filter-fields>

      <v-alert v-if="!loadingScope && exams.length === 0" type="info" variant="tonal" density="compact" class="mt-3">
        لا توجد اختبارات معتمد استلام مظاريفها بعد. اعتمد استلام مركز واحد على الأقل من شاشة «استلام المظاريف للتصحيح» لتظهر هنا.
      </v-alert>
    </div>

    <!-- شريط الإحصائيات + التبويبات الثلاثة (تظهر أسفل الفلاتر الثابتة فلا يقفز مربع الفلاتر أبداً) -->
    <template v-if="selectedExamId">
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
            {{ summary.total_envelopes || 0 }}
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
            v-if="(summary.total_quarantine_pending || 0) > 0"
            size="x-small"
            color="warning"
            variant="tonal"
            label
            class="font-weight-medium font-mono ms-1"
          >
            {{ summary.total_quarantine_pending }}
          </v-chip>
        </button>
      </div>

      <!-- عرض تبويب واحد فقط في كل مرة (v-if يمنع تداخل d-flex) -->
      <div class="rounded-2xl border bg-surface pa-4 pa-md-5 elevation-1">
        <UploadScanTab
          v-if="activeTab === 'upload'"
          :exam-id="selectedExamId"
          :center-id="selectedCenterId === 'all' ? null : selectedCenterId"
          :envelopes="flatEnvelopes"
          @uploaded="refreshAll"
        />

        <ArchiveTreeTab
          v-else-if="activeTab === 'tree'"
          :exam-id="selectedExamId"
          :governorates="filteredGovernorates"
          :loading="loadingTree"
          :expand-mode="treeExpandMode"
          :expand-trigger="treeExpandTrigger"
          @updated="refreshAll"
          @clear-filter="() => { selectedStatKey = ''; treeExpandMode = 'gov'; treeExpandTrigger++ }"
        />

        <QuarantineTab
          v-else-if="activeTab === 'quarantine'"
          ref="quarantineTabRef"
          :exam-id="selectedExamId"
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
const loadingScope = ref(false)
const loadingTree = ref(false)
const exams = ref([])
const scopeMeta = ref({ governorates: [], directorates: [], centers: [] })
const selectedGovId = ref('all')
const selectedDirId = ref('all')
const selectedCenterId = ref('all')
const selectedExamId = ref(null)
const allGovernorates = ref([])
const governorates = ref([])
const summary = ref({})
const quarantineTabRef = ref(null)

const filteredGovernorates = computed(() => {
  const gId = selectedGovId.value
  const dId = selectedDirId.value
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

const headerStatCards = computed(() => [
  { key: 'governorates', title: 'المحافظات', count: summary.value.total_governorates || 0, icon: 'mdi-map-marker-outline', color: '#0F766E' },
  { key: 'directorates', title: 'المديريات', count: summary.value.total_directorates || 0, icon: 'mdi-city-variant-outline', color: '#D97706' },
  { key: 'centers', title: 'المراكز المعتمدة', count: summary.value.total_centers || 0, icon: 'mdi-office-building-marker-outline', color: '#7C3AED' },
  { key: 'envelopes', title: 'المظاريف المعتمدة', count: summary.value.total_envelopes || 0, icon: 'mdi-package-variant-closed', color: '#1976D2' },
  { key: 'archived', title: 'المؤرشف فعلياً', count: summary.value.total_archived_sheets || 0, icon: 'mdi-folder-check-outline', color: '#2E7D32' },
  { key: 'quarantine', title: 'العزل المعلّق', count: summary.value.total_quarantine_pending || 0, icon: 'mdi-alert-circle-outline', color: (summary.value.total_quarantine_pending || 0) > 0 ? '#ED6C02' : '#64748B' },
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
  for (const g of governorates.value) {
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

const onGovChanged = async () => { selectedDirId.value = 'all'; selectedCenterId.value = 'all'; await fetchScope(); if (selectedExamId.value) await loadTree(); else { governorates.value = []; summary.value = {} } }
const onDirChanged = async () => { selectedCenterId.value = 'all'; await fetchScope(); if (selectedExamId.value) await loadTree(); else { governorates.value = []; summary.value = {} } }
const onCenterChanged = async () => { await fetchScope(); if (selectedExamId.value) await loadTree(); else { governorates.value = []; summary.value = {} } }
const onExamChanged = async () => { await loadTree() }

const loadExams = async () => {
  await fetchScope()
  const qExam = Number(route.query.exam || route.query.exam_id || 0)
  if (qExam && exams.value.some((e) => Number(e.id) === qExam)) { selectedExamId.value = qExam; await loadTree() }
  else if (!selectedExamId.value && exams.value.length === 1) { selectedExamId.value = exams.value[0].id; await loadTree() }
}

const loadTree = async () => {
  if (!selectedExamId.value) {
    allGovernorates.value = []
    governorates.value = []
    summary.value = {}
    return
  }
  loadingTree.value = true
  try {
    const params = { exam_id: selectedExamId.value }
    if (selectedCenterId.value && selectedCenterId.value !== 'all') {
      params.center_id = selectedCenterId.value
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

const downloadFullZip = async () => {
  if (!selectedExamId.value) return
  try {
    const params = { exam_id: selectedExamId.value }
    if (selectedCenterId.value && selectedCenterId.value !== 'all') {
      params.center_id = selectedCenterId.value
    }
    const resp = await api.get('/api/omr/scan-archive/export-zip/', { params, responseType: 'blob' })
    const url = window.URL.createObjectURL(new Blob([resp.data]))
    const a = document.createElement('a')
    a.href = url
    a.download = `archive_exam_${selectedExamId.value}.zip`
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
