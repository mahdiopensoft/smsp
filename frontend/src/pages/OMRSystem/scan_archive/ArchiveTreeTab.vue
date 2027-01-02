<template>
  <div class="archive-tree-tab">
    <div v-if="loading" class="d-flex flex-column gap-3 py-2">
      <v-skeleton-loader type="heading, table-row@3" class="rounded-lg border" />
    </div>

    <v-alert v-else-if="displayedGovernorates.length === 0" type="info" variant="tonal" density="compact">
      <span v-if="onlyArchived">لا توجد مظاريف تحتوي أوراقاً مؤرشفة فعلياً بعد.</span>
      <span v-else>لا توجد مراكز أو مظاريف معتمدة الاستلام لهذا الاختبار بعد.</span>
    </v-alert>

    <!-- شريط المسار الرسمي + أزرار التحكم بالشجرة -->
    <div v-if="governorates.length > 0" class="rounded-lg border pa-3 mb-3 bg-blue-lighten-5 d-flex align-center justify-space-between flex-wrap gap-2">
      <div class="text-caption d-flex align-center flex-wrap gap-2">
        <strong>المسار الرسمي على السيرفر:</strong>
        <code dir="ltr" style="unicode-bidi: isolate;" class="font-mono px-1">omr_archive/{السنة}/exam_{ID}/gov_{G}/dir_{D}/ctr_{C}/env_{CODE}/raw/</code>
        <v-chip v-if="onlyArchived" size="x-small" color="success" variant="tonal" label class="font-weight-medium" closable @click:close="$emit('clear-filter')">
          عرض المؤرشف فعلياً فقط
        </v-chip>
      </div>
      <div class="d-flex align-center gap-2 flex-wrap">
        <v-btn size="small" prepend-icon="mdi-unfold-more-horizontal" variant="outlined" color="secondary" class="tree-act-btn" @click="expandAll">فتح الكل</v-btn>
        <v-btn size="small" prepend-icon="mdi-unfold-less-horizontal" variant="outlined" color="secondary" class="tree-act-btn" @click="collapseAll">طي الكل</v-btn>
        <v-btn size="small" prepend-icon="mdi-folder-eye-outline" variant="flat" color="primary" class="tree-act-btn" @click="openDiskTree">
          معاينة مجلدات السيرفر الفعلية
        </v-btn>
      </div>
    </div>

    <!-- شجرة قابلة للطي: المحافظة ← المديرية ← المركز ← جدول المظاريف -->
    <div v-for="gov in displayedGovernorates" :key="gov.id || gov.name" class="rounded-lg border bg-surface overflow-hidden mb-3">
      <div class="node-header pa-3 px-4 bg-grey-lighten-4 d-flex align-center justify-space-between flex-wrap gap-2" @click="toggleKey(`g:${gov.id}:${gov.name}`)">
        <div class="d-flex align-center gap-2 font-weight-bold text-body-2">
          <v-icon size="18" color="medium-emphasis">{{ isOpen(`g:${gov.id}:${gov.name}`) ? 'mdi-chevron-down' : 'mdi-chevron-left' }}</v-icon>
          <v-icon size="18" color="primary">mdi-map-marker-outline</v-icon>
          <span>محافظة: {{ gov.name }}</span>
          <v-chip size="x-small" color="primary" variant="tonal" label class="font-weight-medium font-mono">{{ gov.directorates.length }} مديرية</v-chip>
        </div>
        <div class="d-flex align-center gap-2">
          <v-chip size="small" color="primary" variant="tonal" label class="font-weight-medium font-mono tree-meta-chip">
            المؤرشف: {{ gov.archived_count ?? 0 }} / {{ gov.expected_count ?? 0 }}
          </v-chip>
          <v-chip v-if="(gov.quarantine_pending || 0) > 0" size="small" color="warning" variant="tonal" label class="font-weight-medium font-mono tree-meta-chip">
            عزل: {{ gov.quarantine_pending }}
          </v-chip>
          <v-btn icon size="small" variant="outlined" color="secondary" class="tree-icon-btn" title="إحصائيات المحافظة" @click.stop="openStats('gov', gov.id, `محافظة ${gov.name}`)">
            <v-icon size="16">mdi-chart-box-outline</v-icon>
          </v-btn>
        </div>
      </div>

      <template v-if="isOpen(`g:${gov.id}:${gov.name}`)">
        <div v-for="dir in gov.directorates" :key="dir.id || dir.name" class="border-t">
          <div class="node-header pa-2 px-4 d-flex align-center justify-space-between flex-wrap gap-2" @click="toggleKey(`d:${gov.id}:${dir.id}:${dir.name}`)">
            <div class="d-flex align-center gap-2 text-body-2 font-weight-medium">
              <v-icon size="17" color="medium-emphasis">{{ isOpen(`d:${gov.id}:${dir.id}:${dir.name}`) ? 'mdi-chevron-down' : 'mdi-chevron-left' }}</v-icon>
              <v-icon size="17" color="secondary">mdi-city-variant-outline</v-icon>
              <span>مديرية: {{ dir.name }}</span>
              <v-chip size="x-small" color="secondary" variant="tonal" label class="font-weight-medium font-mono">{{ dir.centers.length }} مركز</v-chip>
            </div>
            <div class="d-flex align-center gap-2">
              <v-chip size="small" color="primary" variant="tonal" label class="font-weight-medium font-mono tree-meta-chip">
                المؤرشف: {{ dir.archived_count ?? 0 }} / {{ dir.expected_count ?? 0 }}
              </v-chip>
              <v-btn icon size="small" variant="outlined" color="secondary" class="tree-icon-btn" title="إحصائيات المديرية" @click.stop="openStats('dir', dir.id, `مديرية ${dir.name}`)">
                <v-icon size="16">mdi-chart-box-outline</v-icon>
              </v-btn>
            </div>
          </div>

          <div v-if="isOpen(`d:${gov.id}:${dir.id}:${dir.name}`)" class="px-4 pb-3">
            <div v-for="ctr in dir.centers" :key="ctr.id" class="ms-3 mb-2 rounded-lg border overflow-hidden">
              <div class="node-header pa-2 px-3 bg-blue-lighten-5 d-flex align-center justify-space-between flex-wrap gap-2" @click="toggleKey(`c:${ctr.id}`)">
                <div class="d-flex align-center gap-2 text-body-2 font-weight-bold text-primary">
                  <v-icon size="17" color="primary">{{ isOpen(`c:${ctr.id}`) ? 'mdi-chevron-down' : 'mdi-chevron-left' }}</v-icon>
                  <v-icon size="16" color="primary">mdi-office-building-marker-outline</v-icon>
                  <span>{{ ctr.name }}</span>
                  <span v-if="ctr.code" class="text-caption font-mono text-medium-emphasis">({{ ctr.code }})</span>
                </div>
                <div class="d-flex align-center gap-2 flex-wrap">
                  <v-chip size="small" color="primary" variant="tonal" label class="font-weight-medium font-mono tree-meta-chip">
                    المؤرشف: {{ ctr.archived_count }} / {{ ctr.expected_count }}
                  </v-chip>
                  <v-btn icon size="small" variant="outlined" color="secondary" class="tree-icon-btn" title="إحصائيات المركز" @click.stop="openStats('center', ctr.id, ctr.name, ctr.code)">
                    <v-icon size="16">mdi-chart-box-outline</v-icon>
                  </v-btn>
                  <v-btn size="small" prepend-icon="mdi-folder-zip-outline" variant="outlined" color="primary" class="tree-act-btn" @click.stop="() => downloadZip({ center_id: ctr.id })">
                    ZIP للمركز
                  </v-btn>
                  <v-btn v-if="isCenterScanClosed(ctr)" size="small" variant="flat" color="success" class="tree-act-btn" prepend-icon="mdi-play-circle-outline" @click.stop="$router.push(`/omr-archive-grading?exam=${examId}`)">
                    الانتقال للتصحيح
                  </v-btn>
                  <v-btn v-else-if="canCloseCenter(ctr)" size="small" variant="flat" color="success" class="tree-act-btn" prepend-icon="mdi-check-decagram-outline" @click.stop="promptCloseCenter(ctr)">
                    اعتماد سحب المركز
                  </v-btn>
                </div>
              </div>

              <v-table v-if="isOpen(`c:${ctr.id}`)" density="compact">
                <thead>
                  <tr>
                    <th>المظروف</th>
                    <th>المدرسة</th>
                    <th class="text-center">المؤرشف / المستلم</th>
                    <th class="text-center">عزل معلّق</th>
                    <th class="text-center">الحالة</th>
                    <th>مسار الأرشيف</th>
                    <th class="text-center">إجراءات</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="env in ctr.envelopes" :key="env.id">
                    <td class="font-mono font-weight-medium">{{ env.envelope_code }}</td>
                    <td class="text-caption">{{ env.school_name || '—' }}</td>
                    <td class="text-center font-mono">{{ env.archived_count }} / {{ env.expected_sheets }}</td>
                    <td class="text-center">
                      <v-chip v-if="env.quarantine_pending > 0" size="x-small" color="warning" variant="tonal" label class="font-weight-medium font-mono">{{ env.quarantine_pending }}</v-chip>
                      <span v-else class="text-disabled">0</span>
                    </td>
                    <td class="text-center">
                      <v-chip size="x-small" :color="envStatusColor(env.status)" variant="tonal" label class="font-weight-medium text-no-wrap">{{ env.status_label }}</v-chip>
                    </td>
                    <td class="font-mono text-caption text-medium-emphasis">{{ env.archive_dir }}</td>
                    <td class="text-center">
                      <div class="d-flex align-center justify-center gap-1">
                        <v-btn icon size="small" variant="text" color="secondary" class="tree-icon-btn" title="إحصائيات المظروف" @click="openStats('env', env.id, env.envelope_code, ctr.name)">
                          <v-icon size="17">mdi-chart-box-outline</v-icon>
                        </v-btn>
                        <v-btn icon size="small" variant="text" color="primary" class="tree-icon-btn" title="معاينة الصور" @click="openFilesDialog(env)">
                          <v-icon size="17">mdi-image-multiple-outline</v-icon>
                        </v-btn>
                        <v-btn icon size="small" variant="text" color="primary" class="tree-icon-btn" title="تنزيل ZIP" @click="downloadZip({ envelope_id: env.id })">
                          <v-icon size="17">mdi-download-outline</v-icon>
                        </v-btn>
                        <v-btn v-if="env.status === 'scanning' && env.archived_count > 0" size="small" variant="tonal" color="success" class="tree-act-btn" prepend-icon="mdi-check-circle-outline" title="إغلاق السحب واعتماد المظروف" @click="openCloseDialog(env)">
                          اعتماد المسح
                        </v-btn>
                        <v-btn v-if="env.status === 'scanned'" icon size="small" variant="text" color="success" class="tree-icon-btn" title="الانتقال للتصحيح الآلي من الأرشيف" @click="$router.push(`/omr-archive-grading?exam=${examId}`)">
                          <v-icon size="17">mdi-play-circle-outline</v-icon>
                        </v-btn>
                      </div>
                    </td>
                  </tr>
                </tbody>
              </v-table>
            </div>
          </div>
        </div>
      </template>
    </div>

    <!-- نافذة معاينة صور المظروف المؤرشفة -->
    <custom-dialog v-model="filesDialog" :title="`صور المظروف المؤرشفة — ${activeEnv?.envelope_code || ''}`" width="1100" height="82vh">
      <div v-if="loadingFiles" class="text-center py-8"><v-progress-circular indeterminate color="primary" size="34" /></div>
      <v-alert v-else-if="envFiles.length === 0" type="info" variant="tonal" density="compact">لا توجد أوراق مؤرشفة داخل هذا المظروف حتى الآن.</v-alert>
      <template v-else>
        <div class="d-flex align-center gap-2 mb-3">
          <v-text-field
            v-model="fileSearch"
            label="ابحث برقم الجلوس أو النموذج أو اسم الملف"
            prepend-inner-icon="mdi-magnify"
            variant="outlined"
            density="compact"
            clearable
            hide-details
            style="max-width: 380px;"
          />
          <v-chip size="small" color="primary" variant="tonal" label class="font-weight-medium">
            عرض {{ filteredEnvFiles.length }} من {{ envFiles.length }}
          </v-chip>
        </div>
        <v-alert v-if="filteredEnvFiles.length === 0" type="warning" variant="tonal" density="compact">
          لا توجد ورقة مؤرشفة تطابق البحث "{{ fileSearch }}".
        </v-alert>
        <v-row v-else dense>
          <v-col v-for="f in pagedEnvFiles" :key="f.id" cols="6" sm="4" md="3">
            <div class="rounded-lg border pa-2 bg-surface h-100 d-flex flex-column gap-1">
              <img v-if="blobUrls[f.id]" :src="blobUrls[f.id]" :alt="`seat-${f.seat_number}`" class="rounded border w-100" style="height: 150px; object-fit: contain; background: #f8fafc; cursor: zoom-in;" @click="zoomImgUrl = blobUrls[f.id]; zoomTitle = `رقم الجلوس ${f.seat_number}`" />
              <div v-else class="rounded border w-100 d-flex align-center justify-center bg-grey-lighten-4" style="height: 150px;"><v-progress-circular indeterminate size="20" color="primary" /></div>
              <div class="text-caption font-mono font-weight-bold text-primary">جلوس: {{ f.seat_number || '—' }}</div>
              <div class="text-caption text-medium-emphasis">نموذج: {{ f.model_code || '—' }} • ص {{ f.source_page_number }}</div>
              <div class="text-caption font-mono text-disabled text-truncate" :title="f.sha256">{{ (f.sha256 || '').slice(0, 12) }}</div>
            </div>
          </v-col>
        </v-row>
        <div v-if="filesTotalPages > 1" class="d-flex justify-center mt-3">
          <v-pagination v-model="filesPage" :length="filesTotalPages" :total-visible="7" density="compact" rounded="lg" active-color="primary" />
        </div>
      </template>
    </custom-dialog>

    <custom-dialog v-model="zoomOpen" :title="zoomTitle" width="900" height="88vh">
      <div class="d-flex justify-center pa-2"><img :src="zoomImgUrl" class="rounded border" style="max-width: 100%; max-height: 76vh; object-fit: contain;" /></div>
    </custom-dialog>

    <ArchiveDiskTreeDialog v-model="diskDialog" :exam-id="examId" />
    <ArchiveNodeStatsDialog v-model="statsDialog" :exam-id="examId" :target="statsTarget" />

    <custom-dialog v-model="closeDialog" :title="`إغلاق سحب المظروف — ${activeEnv?.envelope_code || ''}`" width="540">
      <div v-if="activeEnv" class="pa-2">
        <v-alert :type="canCloseActiveEnv ? 'success' : 'error'" variant="tonal" density="compact" class="mb-3">
          المؤرشف: <strong>{{ activeEnv.archived_count }}</strong> من أصل <strong>{{ activeEnv.expected_sheets }}</strong>
          • المتبقي: <strong>{{ activeEnvRemaining }}</strong>
          • عزل معلّق: <strong>{{ activeEnv.quarantine_pending }}</strong>
        </v-alert>
        <v-alert v-if="!canCloseActiveEnv" type="warning" variant="tonal" density="compact" class="mb-3">
          لا يُسمح بإغلاق المظروف قبل اكتمال أرشفة جميع الأوراق المستلمة وحسم كافة حالات العزل المعلّقة.
        </v-alert>
        <v-textarea v-else v-model="closeNotes" label="ملاحظات الإغلاق (اختياري)" rows="2" variant="outlined" density="compact" hide-details="auto" />
      </div>
      <template #actions>
        <div class="d-flex justify-end gap-2 w-100">
          <custom-btn type="cancel" variant="outlined" label="إلغاء" :click="() => (closeDialog = false)" />
          <custom-btn v-if="(activeEnv?.quarantine_pending || 0) > 0" icon="mdi-alert-circle-outline" color="primary" variant="tonal" :label="`عرض المعزول (${activeEnv.quarantine_pending})`" :click="openEnvQuarantine" />
          <custom-btn icon="mdi-check-circle-outline" color="success" label="تأكيد الإغلاق" :disabled="!canCloseActiveEnv" :loading="closing" :click="confirmCloseEnvelope" />
        </div>
      </template>
    </custom-dialog>
    <confirm-dialog v-model="centerCloseOpen" type="success" color="success" icon="check-decagram-outline" title="اعتماد سحب المركز بالكامل" :message="`هل تؤكد اعتماد سحب جميع مظاريف مركز (${centerCloseTarget?.name || ''}) وإتاحتها للتصحيح الآلي؟`" text_right="تأكيد واعتماد" text_left="إلغاء" @confirm="confirmCloseCenter" />
  </div>
</template>

<script setup>
import { ref, computed, watch, onBeforeUnmount, getCurrentInstance } from 'vue'
import api from '@/services/omr/client.js'
import ArchiveDiskTreeDialog from './ArchiveDiskTreeDialog.vue'
import ArchiveNodeStatsDialog from './ArchiveNodeStatsDialog.vue'

const props = defineProps({
  examId: { type: [Number, String], default: null },
  governorates: { type: Array, default: () => [] },
  loading: { type: Boolean, default: false },
  expandMode: { type: String, default: 'gov' },
  expandTrigger: { type: Number, default: 0 },
})
const emit = defineEmits(['updated', 'clear-filter', 'open-quarantine'])
const openEnvQuarantine = () => {
  const code = activeEnv.value?.envelope_code || ''
  closeDialog.value = false
  if (code) emit('open-quarantine', code)
}
const instance = getCurrentInstance()
const showAlert = (type, payload) => instance?.appContext?.config?.globalProperties?.$alert?.(type, payload)
const showSnack = (type, payload) => (instance?.appContext?.config?.globalProperties?.$snack || showAlert)(type, payload)

const onlyArchived = computed(() => props.expandMode === 'archived')
const displayedGovernorates = computed(() => {
  if (!onlyArchived.value) return props.governorates
  return props.governorates
    .map((g) => ({ ...g, directorates: (g.directorates || []).map((d) => ({ ...d, centers: (d.centers || []).map((c) => ({ ...c, envelopes: (c.envelopes || []).filter((e) => (e.archived_count || 0) > 0) })).filter((c) => c.envelopes.length > 0) })).filter((d) => d.centers.length > 0) }))
    .filter((g) => g.directorates.length > 0)
})

const openKeys = ref(new Set())
const hasInitializedTree = ref(false)
const lastExamId = ref(props.examId)
const isOpen = (k) => openKeys.value.has(k)
const toggleKey = (k) => {
  const next = new Set(openKeys.value)
  if (next.has(k)) next.delete(k)
  else next.add(k)
  openKeys.value = next
}
const applyExpandMode = (mode) => {
  const next = new Set(); const list = displayedGovernorates.value
  if (mode === 'gov') { if (list.length === 1) return applyExpandMode('env'); openKeys.value = next; return }
  for (const g of list) {
    next.add(`g:${g.id}:${g.name}`); if (mode === 'dir') continue
    for (const d of g.directorates || []) {
      next.add(`d:${g.id}:${d.id}:${d.name}`); if (mode === 'center') continue
      for (const c of d.centers || []) next.add(`c:${c.id}`)
    }
  }
  openKeys.value = next
}
const expandAll = () => applyExpandMode('env')
const collapseAll = () => { openKeys.value = new Set() }

watch(() => [props.expandMode, props.expandTrigger, props.examId], ([, , nextExam]) => {
  if (nextExam !== lastExamId.value) {
    lastExamId.value = nextExam
    hasInitializedTree.value = false
  }
  applyExpandMode(props.expandMode)
  if (displayedGovernorates.value.length > 0) hasInitializedTree.value = true
})
watch(() => props.governorates, (list) => {
  if (!hasInitializedTree.value && (list || []).length > 0) {
    applyExpandMode(props.expandMode)
    hasInitializedTree.value = true
  }
}, { immediate: true })

const statsDialog = ref(false)
const statsTarget = ref(null)
const openStats = (level, id, name, code = '') => {
  statsTarget.value = { level, id, name, code }
  statsDialog.value = true
}

const filesDialog = ref(false)
const loadingFiles = ref(false)
const activeEnv = ref(null)
const envFiles = ref([])
const fileSearch = ref('')
const filesPage = ref(1)
const FILES_PER_PAGE = 12
const filteredEnvFiles = computed(() => {
  const q = (fileSearch.value || '').trim().toLowerCase()
  if (!q) return envFiles.value
  if (/^\d+$/.test(q)) {
    return envFiles.value.filter((f) =>
      String(f.seat_number || '').includes(q) || String(f.source_page_number || '') === q
    )
  }
  return envFiles.value.filter((f) =>
    [f.seat_number, f.model_code, f.source_filename, f.source_page_number, f.sha256]
      .some((v) => String(v || '').toLowerCase().includes(q))
  )
})
const filesTotalPages = computed(() => Math.max(1, Math.ceil(filteredEnvFiles.value.length / FILES_PER_PAGE)))
const pagedEnvFiles = computed(() => filteredEnvFiles.value.slice((filesPage.value - 1) * FILES_PER_PAGE, filesPage.value * FILES_PER_PAGE))
const loadVisiblePreviews = () => { pagedEnvFiles.value.forEach((f) => { if (!blobUrls.value[f.id]) fetchArchivedPreview(f.id) }) }
watch(fileSearch, () => { filesPage.value = 1 })
watch([pagedEnvFiles, filesDialog], ([, open]) => { if (open) loadVisiblePreviews() })
const blobUrls = ref({}); const zoomImgUrl = ref(''); const zoomTitle = ref('')
const zoomOpen = computed({ get: () => Boolean(zoomImgUrl.value), set: (v) => { if (!v) zoomImgUrl.value = '' } })
const closeDialog = ref(false); const closeNotes = ref(''); const closing = ref(false)
const activeEnvRemaining = computed(() => Math.max(0, Number(activeEnv.value?.expected_sheets || 0) - Number(activeEnv.value?.archived_count || 0)))
const canCloseActiveEnv = computed(() => Boolean(activeEnv.value) && activeEnvRemaining.value === 0 && Number(activeEnv.value?.quarantine_pending || 0) === 0)
const diskDialog = ref(false); const openDiskTree = () => { if (props.examId) diskDialog.value = true }

const envStatusColor = (st) => (['scanned', 'grading', 'graded', 'grading_approved', 'review_approved'].includes(st) ? 'success' : st === 'scanning' ? 'info' : st === 'received_for_grading' ? 'primary' : 'warning')
const revokeAllBlobs = () => { Object.values(blobUrls.value).forEach((u) => { if (u) window.URL.revokeObjectURL(u) }); blobUrls.value = {} }
const fetchArchivedPreview = async (id) => {
  try { const resp = await api.get('/api/omr/scan-archive/file-preview/', { params: { kind: 'archived', id }, responseType: 'blob' }); blobUrls.value = { ...blobUrls.value, [id]: window.URL.createObjectURL(new Blob([resp.data])) } }
  catch (err) { console.warn('Failed to load archived preview:', err) }
}
const downloadZip = async (params) => {
  try {
    const resp = await api.get('/api/omr/scan-archive/export-zip/', { params: { exam_id: props.examId, ...params }, responseType: 'blob' })
    const url = window.URL.createObjectURL(new Blob([resp.data])); const a = document.createElement('a')
    a.href = url; a.download = params.envelope_id ? `envelope_${params.envelope_id}.zip` : `center_${params.center_id || props.examId}.zip`
    document.body.appendChild(a); a.click(); a.remove(); window.URL.revokeObjectURL(url)
  } catch (err) { showAlert('errorData', { message: err?.response?.data?.message || 'تعذر تنزيل ملف الأرشيف ZIP.' }) }
}
const openFilesDialog = async (env) => {
  activeEnv.value = env; filesDialog.value = true; loadingFiles.value = true; fileSearch.value = ''; filesPage.value = 1; revokeAllBlobs(); envFiles.value = []
  try { const resp = await api.get('/api/omr/scan-archive/envelope-files/', { params: { envelope_id: env.id } }); envFiles.value = resp.data?.results || []; loadVisiblePreviews() }
  catch (err) { showAlert('errorData', { message: err?.response?.data?.message || 'تعذر جلب صور المظروف.' }) }
  finally { loadingFiles.value = false }
}
const CLOSED_SCAN = new Set(['scanned', 'grading', 'graded', 'grading_approved', 'review_approved'])
const isCenterScanClosed = (ctr) => (ctr.envelopes || []).length > 0 && (ctr.envelopes || []).every((e) => CLOSED_SCAN.has(e.status))
const canCloseCenter = (ctr) => (ctr.envelopes || []).length > 0 && !isCenterScanClosed(ctr) && (ctr.envelopes || []).every((e) => (e.expected_sheets || 0) > 0 && (e.archived_count || 0) >= (e.expected_sheets || 0) && (e.quarantine_pending || 0) === 0)
const centerCloseOpen = ref(false)
const centerCloseTarget = ref(null)
const promptCloseCenter = (ctr) => { centerCloseTarget.value = ctr; centerCloseOpen.value = true }
const confirmCloseCenter = async () => {
  const ctr = centerCloseTarget.value
  centerCloseOpen.value = false
  if (!ctr?.id) return
  try {
    const resp = await api.post('/api/omr/scan-archive/close-center/', { exam_id: props.examId, center_id: ctr.id })
    showSnack('success', { title: 'تم اعتماد المركز', message: resp.data?.message || 'أصبح المركز جاهزاً للتصحيح الآلي.' })
    emit('updated')
  } catch (err) {
    showAlert('errorData', { message: err?.response?.data?.message || 'تعذر اعتماد سحب المركز.' })
  }
}
const openCloseDialog = (env) => { activeEnv.value = env; closeNotes.value = ''; closeDialog.value = true }
const confirmCloseEnvelope = async () => {
  if (!activeEnv.value) return
  closing.value = true
  try {
    const resp = await api.post('/api/omr/scan-archive/close-envelope/', { envelope_id: activeEnv.value.id, notes: closeNotes.value || '' })
    showSnack('success', { title: 'تم إغلاق السحب', message: resp.data?.message || 'المظروف جاهز للتصحيح.' })
    closeDialog.value = false; emit('updated')
  } catch (err) {
    showAlert('errorData', { message: err?.response?.data?.message || 'تعذر إغلاق سحب المظروف.' })
  } finally {
    closing.value = false
  }
}
watch(filesDialog, (open) => { if (!open) revokeAllBlobs() })
onBeforeUnmount(revokeAllBlobs)
</script>

<style scoped>
.node-header { cursor: pointer; transition: background 0.15s ease; }
.node-header:hover { filter: brightness(0.97); }
.tree-act-btn { height: 30px !important; border-radius: 8px !important; font-weight: 500; text-transform: none; }
.tree-icon-btn { width: 30px !important; height: 30px !important; min-width: 30px !important; border-radius: 8px !important; }
.tree-meta-chip { height: 30px !important; padding: 0 10px !important; border-radius: 8px !important; }
</style>
