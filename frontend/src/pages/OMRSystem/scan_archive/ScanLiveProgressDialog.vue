<template>
  <custom-dialog
    :model-value="modelValue"
    :title="dialogTitle"
    :subTitle="dialogSubTitle"
    width="1240"
    height="88vh"
    @update:model-value="(v) => $emit('update:modelValue', v)"
  >
    <div dir="rtl" class="pa-1 d-flex flex-column overflow-y-auto" style="max-height: calc(88vh - 140px);">
      <!-- شريط التقدم الموحد والمرتب -->
      <div class="rounded-lg border pa-4 mb-3 bg-grey-lighten-5 flex-shrink-0">
        <div class="d-flex align-center justify-space-between flex-wrap gap-2 mb-3">
          <div class="d-flex align-center gap-2">
            <v-progress-circular v-if="isRunning" indeterminate size="15" width="2" color="primary" />
            <v-icon v-else size="18" :color="accentToken">
              {{ status === 'failed' ? 'mdi-close-circle-outline' : (isFinishedOk ? 'mdi-check-circle-outline' : 'mdi-information-outline') }}
            </v-icon>
            <strong class="text-body-2 text-high-emphasis">{{ stageLabel }}</strong>
          </div>
          <div class="d-flex align-center gap-3 text-caption">
            <span class="text-medium-emphasis">{{ stepHint }}</span>
            <span class="font-mono text-body-2 font-weight-bold text-high-emphasis tab-num">{{ displayPercent }}%</span>
          </div>
        </div>

        <v-progress-linear :model-value="displayPercent" :color="accentToken" :indeterminate="isIndeterminateBar" height="7" rounded="pill" bg-opacity="0.14" class="mb-3" />

        <!-- شبكة مؤشرات هادئة ومنظمة بدلاً من الفواصل المزدحمة -->
        <div class="metrics-grid mb-3">
          <div class="metric-cell">
            <span class="metric-label">الأوراق المعالجة</span>
            <span class="metric-value font-mono tab-num">{{ doneSheets }} / {{ totalSheets || '—' }}</span>
          </div>
          <div class="metric-cell">
            <span class="metric-label">المؤرشف فعلياً</span>
            <span class="metric-value font-mono tab-num text-success">{{ archivedCount }}</span>
          </div>
          <div class="metric-cell">
            <span class="metric-label">{{ rejectedCount > 0 ? 'مرفوضة' : (skippedCount > 0 ? 'المتخطّى (مكرر/مقفل)' : 'العزل') }}</span>
            <span class="metric-value font-mono tab-num" :class="rejectedCount > 0 ? 'text-error' : ''">{{ rejectedCount > 0 ? rejectedCount : (skippedCount > 0 ? skippedCount : quarantinedCount) }}</span>
          </div>
          <div class="metric-cell">
            <span class="metric-label">المسارات المتوازية</span>
            <span class="metric-value font-mono tab-num">{{ workers > 0 ? `${workers} عمال` : '—' }}</span>
          </div>
          <div class="metric-cell">
            <span class="metric-label">السرعة / الزمن</span>
            <span class="metric-value font-mono tab-num">{{ sheetsPerSec > 0 ? `${sheetsPerSec} ورقة/ث` : '—' }} · {{ elapsedText }}</span>
          </div>
        </div>

        <div class="steps-rail pt-2">
          <div v-for="(step, idx) in phaseSteps" :key="step.key" class="step-item justify-center" :class="stepClass(idx)">
            <v-icon size="14">{{ idx < activeStepIdx || isFinishedOk ? 'mdi-check-circle' : (idx === activeStepIdx ? 'mdi-circle-slice-8' : 'mdi-circle-outline') }}</v-icon>
            <span>{{ step.label }}</span>
          </div>
        </div>
      </div>

      <!-- قسم المظاريف المكررة بجدول الكور الرسمي -->
      <div v-if="status === 'needs_confirmation' && dupInfo" class="mb-3 flex-shrink-0">
        <v-alert variant="tonal" color="primary" density="compact" class="mb-2 rounded-lg text-caption">
          <div class="d-flex align-center justify-space-between flex-wrap gap-2">
            <span>
              تم اكتشاف <strong>({{ (dupInfo.duplicate_envelopes || []).length }})</strong> مظروف مكرر ({{ dupInfo.duplicate_sheets_count || 0 }} ورقة)
              <template v-if="(dupInfo.new_sheets_count || 0) > 0">— وهناك <strong>{{ dupInfo.new_sheets_count }}</strong> ورقة جديدة جاهزة للأرشفة.</template>
              <template v-else>— لا توجد أوراق جديدة في هذه الدفعة.</template>
              <span v-if="!dupInfo.can_replace_all" class="ms-1 text-medium-emphasis">(المظاريف المصحّحة مقفلة ولا يُسمح باستبدالها.)</span>
            </span>
            <v-btn v-if="replaceableRows.length > 0" size="x-small" variant="text" color="primary" @click="toggleSelectAllReplaceable">
              {{ allReplaceableSelected ? 'إلغاء تحديد الكل' : `تحديد كل القابلة للاستبدال (${replaceableRows.length})` }}
            </v-btn>
          </div>
        </v-alert>

        <div class="dup-table-shell rounded-lg border overflow-hidden bg-surface">
          <custom-data-table
            :key="dupTableKey"
            v-bind="{ items: dupTableItems, getData: loadDupItems, headers: dupHeaders, loading: false }"
            height="auto"
            :showSelect="false"
            :hasFilter="false"
            :search="false"
            :pagination="true"
            :log="false"
            :restore="false"
            :hasInfo="false"
            :ExportToExcel="false"
            :actions="false"
          >
            <template #item-slot="{ item, key }">
              <template v-if="key === 'pick'">
                <div class="d-flex justify-center">
                  <v-checkbox v-if="!item.is_locked" :model-value="selectedReplaceIds.includes(item.envelope_id)" color="primary" density="compact" hide-details @update:model-value="(v) => toggleReplaceId(item.envelope_id, v)" />
                  <v-icon v-else size="16" color="secondary" title="مصحّح / مقفل — غير قابل للاستبدال">mdi-lock-outline</v-icon>
                </div>
              </template>
              <template v-else-if="key === 'envelope_code'">
                <div class="text-center w-100 font-mono text-caption font-weight-bold text-high-emphasis">{{ item.envelope_code }}</div>
              </template>
              <template v-else-if="key === 'center_name'">
                <div class="text-center w-100 text-caption text-high-emphasis">{{ item.center_name }}</div>
              </template>
              <template v-else-if="key === 'duplicate_count'">
                <div class="text-center w-100 font-mono text-caption tab-num text-high-emphasis">{{ item.duplicate_count }}</div>
              </template>
              <template v-else-if="key === 'status_label'">
                <div class="text-center w-100">
                  <span class="tree-status-chip" :class="item.is_locked ? 'chip-neutral' : 'chip-primary'">
                    {{ item.is_locked ? 'مصحّح / مقفل' : 'قابل للاستبدال' }}
                  </span>
                </div>
              </template>
            </template>
          </custom-data-table>
        </div>
      </div>

      <!-- رسالة النتيجة أو الخطأ -->
      <v-alert v-if="status === 'failed' && message" type="error" variant="tonal" density="compact" class="mb-3 rounded-lg flex-shrink-0 text-caption">{{ message }}</v-alert>
      <v-alert v-else-if="isFinishedOk && message" :type="quarantinedCount > 0 ? 'warning' : 'success'" variant="tonal" density="compact" class="mb-3 rounded-lg flex-shrink-0 text-caption">{{ message }}</v-alert>

      <!-- هيكل الأرشفة الحيّ بنفس نظافة شاشة المؤسسات (/organizations) -->
      <div class="rounded-lg border bg-surface flex-grow-1 d-flex flex-column overflow-hidden">
        <div class="tree-toolbar d-flex align-center justify-space-between flex-wrap gap-2 flex-shrink-0">
          <div class="d-flex align-center gap-2">
            <span class="tree-info-icon-wrap">
              <v-icon size="17" color="primary">mdi-file-tree-outline</v-icon>
            </span>
            <span class="text-body-2 font-weight-bold text-high-emphasis">هيكل الأرشفة الحيّ</span>
            <span class="tree-count-badge font-mono tab-num">{{ totalTouchedEnvelopes }}</span>
            <span class="text-caption text-medium-emphasis d-none d-sm-inline">المحافظة ← المديرية ← المركز ← المظروف</span>
          </div>
          <div v-if="visibleTreeNodes.length > 0" class="d-flex align-center gap-2">
            <v-btn size="small" variant="tonal" color="primary" class="tree-toolbar-btn" prepend-icon="mdi-unfold-more-horizontal" @click="collapsed = new Set()">فتح الكل</v-btn>
            <v-btn size="small" variant="text" color="secondary" class="tree-toolbar-btn" prepend-icon="mdi-unfold-less-horizontal" @click="collapseAll">طي الكل</v-btn>
          </div>
        </div>

        <div class="tree-nodes-list px-3 py-2 flex-grow-1 overflow-y-auto">
          <div v-if="visibleTreeNodes.length === 0" class="text-center py-8 text-caption text-medium-emphasis">
            <v-icon size="24" color="secondary" class="mb-1">mdi-folder-clock-outline</v-icon>
            <div>سيظهر هيكل المراكز والمظاريف تلقائياً فور بدء الفرز.</div>
          </div>

          <div
            v-for="node in visibleTreeNodes"
            :key="node.key"
            class="tree-node-row d-flex align-center justify-space-between"
            :class="{ 'tree-node-row--dir': node.isDir }"
            :style="{ paddingInlineStart: `${node.depth * 24 + 8}px` }"
            @click="node.isDir && toggleNode(node.key)"
          >
            <!-- خطوط الربط العمودية الهادئة (مطابقة لـ OrgBuildTree) -->
            <div v-if="node.depth > 0" class="tree-indent-guides" aria-hidden="true">
              <div v-for="d in node.depth" :key="d" class="tree-indent-line" :style="{ right: `${(d - 1) * 24 + 18}px` }" />
            </div>

            <div class="d-flex align-center gap-2 min-w-0">
              <span class="expand-slot">
                <v-icon v-if="node.isDir" size="16" class="text-medium-emphasis">{{ isExpanded(node.key) ? 'mdi-chevron-down' : 'mdi-chevron-left' }}</v-icon>
              </span>
              <v-icon size="17" :color="node.iconColor">{{ node.icon }}</v-icon>
              <span class="text-body-2 text-truncate" :class="node.isDir ? 'font-weight-medium text-high-emphasis' : 'font-mono text-caption text-high-emphasis'">{{ node.name }}</span>
              <span v-if="node.countBadge" class="tree-count-badge font-mono tab-num">({{ node.countBadge }})</span>
              <span v-if="node.sub" class="text-caption text-medium-emphasis text-truncate">{{ node.sub }}</span>
              <span v-if="node.pill" class="tree-status-chip" :class="node.pillClass">{{ node.pill }}</span>
            </div>

            <span v-if="node.rightText" class="text-caption font-mono text-medium-emphasis tab-num pe-2 flex-shrink-0">{{ node.rightText }}</span>
          </div>
        </div>
      </div>
    </div>

    <template #actions>
      <div class="d-flex align-center justify-space-between flex-wrap gap-2 w-100">
        <span class="text-caption text-medium-emphasis">
          <template v-if="isRunning">يمكنك تصغير النافذة وسيستمر السحب في الخلفية.</template>
          <template v-else-if="status === 'needs_confirmation'">اختر الإجراء المطلوب لمتابعة الدفعة دون إعادة رفع الملفات.</template>
          <template v-else>انتهت عملية الدفعة.</template>
        </span>
        <div class="d-flex align-center flex-wrap gap-2">
          <template v-if="status === 'needs_confirmation' && dupInfo">
            <custom-btn type="cancel" variant="outlined" label="إلغاء الدفعة" :loading="busy" :click="() => $emit('decide', 'cancel')" />
            <custom-btn v-if="selectedReplaceIds.length > 0" icon="mdi-swap-horizontal" color="primary" variant="flat" :label="`استبدال المحدد (${selectedReplaceIds.length}) وتخطي البقية`" :loading="busy" :click="() => $emit('decide', 'replace_selected', selectedReplaceIds)" />
            <custom-btn v-else-if="replaceableRows.length > 0" icon="mdi-swap-horizontal" color="primary" :variant="dupInfo.can_skip_and_continue ? 'tonal' : 'flat'" :label="dupInfo.can_replace_all ? 'استبدال الكل وإعادة الفرز' : `استبدال القابلة للاستبدال (${replaceableRows.length})`" :loading="busy" :click="() => $emit('decide', 'replace_unlocked')" />
            <custom-btn v-if="dupInfo.can_skip_and_continue" icon="mdi-skip-next-circle-outline" color="primary" :label="`تخطي المكرر وأرشفة الجديدة (${dupInfo.new_sheets_count})`" :loading="busy" :click="() => $emit('decide', 'skip_duplicates')" />
          </template>
          <template v-else>
            <custom-btn v-if="isFinishedOk" icon="mdi-file-tree-outline" variant="tonal" color="primary" label="عرض في الأرشيف الشجري" :click="() => $emit('open-tree')" />
            <custom-btn type="cancel" variant="outlined" :label="isRunning ? 'تصغير ومتابعة بالخلفية' : 'إغلاق'" :click="() => $emit('update:modelValue', false)" />
          </template>
        </div>
      </div>
    </template>
  </custom-dialog>
</template>

<script setup>
import { ref, computed, watch } from 'vue'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  state: { type: Object, default: () => ({}) },
  uploadPercent: { type: Number, default: 0 },
  uploadingHttp: { type: Boolean, default: false },
  busy: { type: Boolean, default: false },
})
defineEmits(['update:modelValue', 'decide', 'open-tree'])

const collapsed = ref(new Set())
const toggleNode = (key) => {
  const next = new Set(collapsed.value)
  if (next.has(key)) next.delete(key); else next.add(key)
  collapsed.value = next
}
const isExpanded = (key) => !collapsed.value.has(key)
const collapseAll = () => {
  const keys = new Set()
  for (const g of liveTree.value) keys.add(`g:${g.name}`)
  collapsed.value = keys
}

const phaseSteps = [
  { key: 'saving_raw', label: 'حفظ الأصل' },
  { key: 'extracting_qr', label: 'قراءة الـ QR' },
  { key: 'checking_duplicates', label: 'مطابقة المكرر' },
  { key: 'archiving', label: 'بناء الهيكل والأرشفة' },
]
const dupHeaders = [
  { title: 'تحديد', key: 'pick', align: 'center', sortable: false, width: '68px' },
  { title: 'رمز المظروف', key: 'envelope_code', align: 'center', sortable: false, width: '160px' },
  { title: 'المركز الامتحاني', key: 'center_name', align: 'center', sortable: false },
  { title: 'الأوراق المكررة', key: 'duplicate_count', align: 'center', sortable: false, width: '130px' },
  { title: 'الحالة', key: 'status_label', align: 'center', sortable: false, width: '150px' },
]

const status = computed(() => props.state?.status || 'running')
const isRunning = computed(() => props.uploadingHttp || status.value === 'running')
const isFinishedOk = computed(() => ['completed', 'partially_completed'].includes(status.value))
const batchId = computed(() => props.state?.batch_id || null)
const workers = computed(() => Number(props.state?.workers || 0))
const totalSheets = computed(() => Number(props.state?.total_sheets || 0))
const doneSheets = computed(() => Number(props.state?.done_sheets || 0))
const archivedCount = computed(() => Number(props.state?.archived_count || 0))
const skippedCount = computed(() => Number(props.state?.skipped_count || 0))
const quarantinedCount = computed(() => Number(props.state?.quarantined_count || 0))
const rejectedCount = computed(() => Number(props.state?.rejected_count || 0))
const sheetsPerSec = computed(() => Number(props.state?.sheets_per_sec || 0))
const liveTree = computed(() => props.state?.live_tree || [])
const message = computed(() => props.state?.message || '')
const dupInfo = computed(() => props.state?.duplicate_info || null)

const dupPage = ref(1)
const dupPageSize = ref(10)
const dupTableItems = computed(() => {
  const all = dupInfo.value?.duplicate_envelopes || []
  const total = all.length
  const pageSize = Math.max(1, Number(dupPageSize.value) || 10)
  const numPages = Math.max(1, Math.ceil(total / pageSize))
  const curPage = Math.min(Math.max(1, Number(dupPage.value) || 1), numPages)
  const start = (curPage - 1) * pageSize
  return {
    results: all.slice(start, start + pageSize),
    count: total,
    pagination: { count: total, total, num_pages: numPages, current_page: curPage, page_size: pageSize },
  }
})
const selectedReplaceIds = ref([])
const replaceableRows = computed(() => (dupInfo.value?.duplicate_envelopes || []).filter((r) => !r.is_locked))
const allReplaceableSelected = computed(() => replaceableRows.value.length > 0 && replaceableRows.value.every((r) => selectedReplaceIds.value.includes(r.envelope_id)))
const toggleReplaceId = (id, checked) => {
  selectedReplaceIds.value = checked ? [...new Set([...selectedReplaceIds.value, id])] : selectedReplaceIds.value.filter((x) => x !== id)
}
const toggleSelectAllReplaceable = () => {
  selectedReplaceIds.value = allReplaceableSelected.value ? [] : replaceableRows.value.map((r) => r.envelope_id)
}
const dupTableKey = computed(() => `${batchId.value || 0}-${(dupInfo.value?.duplicate_envelopes || []).length}`)
watch(dupTableKey, () => { dupPage.value = 1; selectedReplaceIds.value = [] })
const loadDupItems = async (params = {}) => {
  const p = params?.params || params || {}
  if (p.page) dupPage.value = Number(p.page) || 1
  if (p.page_size || p.perPage) dupPageSize.value = Number(p.page_size || p.perPage) || 10
  return dupTableItems.value
}

const envPillMeta = (st, skipped) => {
  if (st === 'complete') return ['مكتمل', 'chip-success']
  if (st === 'locked_skipped') return [`مقفل (${skipped})`, 'chip-neutral']
  if (st === 'skipped') return [`مكرر (${skipped})`, 'chip-warning']
  if (st === 'partial') return ['جزئي', 'chip-warning']
  return ['جاري الفرز', 'chip-primary']
}

const totalTouchedEnvelopes = computed(() =>
  liveTree.value.reduce((acc, g) => acc + g.directorates.reduce((a2, d) => a2 + d.centers.reduce((a3, c) => a3 + c.envelopes.length, 0), 0), 0)
)

const visibleTreeNodes = computed(() => {
  const out = []
  for (const g of liveTree.value) {
    const gk = `g:${g.name}`
    const gRight = [g.archived_now > 0 ? `+${g.archived_now}` : '', g.skipped_now > 0 ? `تخطّي ${g.skipped_now}` : ''].filter(Boolean).join(' · ')
    out.push({ key: gk, depth: 0, isDir: true, name: `محافظة ${g.name}`, countBadge: g.directorates.length, icon: 'mdi-office-building-outline', iconColor: 'primary', rightText: gRight })
    if (!isExpanded(gk)) continue
    for (const d of g.directorates) {
      const dk = `${gk}/d:${d.name}`
      out.push({ key: dk, depth: 1, isDir: true, name: `مديرية ${d.name}`, countBadge: d.centers.length, icon: 'mdi-city-variant-outline', iconColor: 'secondary', rightText: '' })
      if (!isExpanded(dk)) continue
      for (const c of d.centers) {
        const ck = `${dk}/c:${c.id}`
        const cRight = [c.archived_now > 0 ? `+${c.archived_now}` : '', c.skipped_now > 0 ? `تخطّي ${c.skipped_now}` : ''].filter(Boolean).join(' · ')
        out.push({ key: ck, depth: 2, isDir: true, name: c.name, countBadge: c.envelopes.length, icon: 'mdi-school-outline', iconColor: 'teal-darken-1', rightText: cRight })
        if (!isExpanded(ck)) continue
        for (const e of c.envelopes) {
          const [pill, pillClass] = envPillMeta(e.status, e.skipped_now)
          out.push({ key: `${ck}/e:${e.envelope_id}`, depth: 3, isDir: false, name: e.envelope_code, sub: e.school_name || '', icon: 'mdi-email-outline', iconColor: 'medium-emphasis', pill, pillClass, rightText: `${e.archived_total} / ${e.expected_sheets}` })
        }
      }
    }
  }
  return out
})

const activeStepIdx = computed(() => (props.uploadingHttp ? 0 : Number(props.state?.phase_index ?? 0)))
const stepHint = computed(() => (isFinishedOk.value ? 'مكتمل' : `الخطوة ${Math.min(4, activeStepIdx.value + 1)} من 4`))
const displayPercent = computed(() => (props.uploadingHttp ? Math.min(99, Math.round(props.uploadPercent || 0)) : Math.min(100, Math.round(Number(props.state?.percent || 0)))))
const elapsedText = computed(() => {
  const sec = Math.max(0, Math.floor(Number(props.state?.elapsed_ms || 0) / 1000))
  return `${String(Math.floor(sec / 60)).padStart(2, '0')}:${String(sec % 60).padStart(2, '0')}`
})
const dialogTitle = computed(() => (batchId.value ? `متابعة السحب والأرشفة — دفعة #${batchId.value}` : 'متابعة السحب والأرشفة'))
const dialogSubTitle = computed(() => (isRunning.value ? 'فرز متوازٍ وبناء حي لهيكل المراكز والمظاريف' : (status.value === 'needs_confirmation' ? 'توجد مظاريف مكررة تحتاج قرارك للمتابعة' : 'ملخص نتيجة الدفعة')))
const isIndeterminateBar = computed(() => (props.uploadingHttp && props.uploadPercent >= 100) || (isRunning.value && displayPercent.value === 0))
const stageLabel = computed(() => {
  if (props.uploadingHttp) {
    return props.uploadPercent >= 100
      ? 'اكتمل الإرسال — جاري استلام وحفظ الملفات الأصلية على السيرفر...'
      : `جاري رفع الملفات إلى السيرفر (${Math.round(props.uploadPercent || 0)}%)`
  }
  return props.state?.stage_label || 'جاري المعالجة...'
})
const accentToken = computed(() => (status.value === 'failed' ? 'error' : (status.value === 'completed' ? 'success' : 'primary')))
const stepClass = (idx) => (isFinishedOk.value || idx < activeStepIdx.value ? 'is-done' : (idx === activeStepIdx.value ? 'is-active' : ''))
</script>

<style scoped>
.tab-num { font-variant-numeric: tabular-nums; }
.metrics-grid { display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 8px; }
.metric-cell { display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 2px; padding: 8px 10px; border-radius: 8px; background: rgb(var(--v-theme-surface)); border: 1px solid rgba(var(--v-border-color), 0.14); text-align: center; }
.metric-label { font-size: 0.72rem; color: rgba(var(--v-theme-on-surface), 0.6); }
.metric-value { font-size: 0.88rem; font-weight: 700; color: rgba(var(--v-theme-on-surface), 0.92); }
.steps-rail { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 8px; border-top: 1px solid rgba(var(--v-border-color), 0.14); }
.step-item { display: flex; align-items: center; gap: 5px; font-size: 0.74rem; color: rgba(var(--v-theme-on-surface), 0.45); }
.step-item.is-active { color: rgb(var(--v-theme-primary)); font-weight: 600; }
.step-item.is-done { color: #166534; font-weight: 500; }
.tree-toolbar { min-height: 46px; padding: 8px 16px; background: linear-gradient(180deg, rgba(var(--v-theme-primary), 0.035) 0%, rgba(var(--v-theme-surface), 0.98) 100%); border-bottom: 1px solid rgba(var(--v-theme-on-surface), 0.08); }
.tree-info-icon-wrap { display: inline-flex; align-items: center; justify-content: center; width: 30px; height: 30px; border-radius: 8px; background: rgba(var(--v-theme-primary), 0.09); border: 1px solid rgba(var(--v-theme-primary), 0.16); flex-shrink: 0; }
.tree-count-badge { display: inline-flex; align-items: center; justify-content: center; padding: 1px 7px; border-radius: 12px; font-weight: 600; font-size: 0.72rem; background: rgba(var(--v-theme-primary), 0.1); color: rgb(var(--v-theme-primary)); line-height: 1.3; }
.tree-toolbar-btn { height: 30px !important; font-size: 0.76rem !important; border-radius: 8px !important; text-transform: none !important; }
.dup-table-shell :deep(.v-table), .dup-table-shell :deep(.v-table__wrapper) { min-height: 0 !important; height: auto !important; max-height: 220px !important; }
.tree-nodes-list { min-height: 220px; }
.tree-node-row { position: relative; min-height: 40px; border-radius: 6px; margin-bottom: 2px; transition: background-color 0.15s ease; }
.tree-node-row--dir { cursor: pointer; user-select: none; }
.tree-node-row:hover { background-color: rgba(var(--v-theme-on-surface), 0.04); }
.tree-indent-guides { position: absolute; inset: 0; pointer-events: none; }
.tree-indent-line { position: absolute; top: 0; bottom: 0; width: 1px; background-color: rgba(var(--v-border-color), 0.3); }
.expand-slot { width: 18px; display: inline-flex; align-items: center; justify-content: center; flex-shrink: 0; }
.tree-status-chip { display: inline-flex; align-items: center; height: 20px; padding: 0 8px; border-radius: 9999px; font-size: 0.7rem; font-weight: 600; border: 1px solid transparent; white-space: nowrap; }
.chip-primary { background: rgba(var(--v-theme-primary), 0.1); color: rgb(var(--v-theme-primary)); border-color: rgba(var(--v-theme-primary), 0.2); }
.chip-success { background: rgba(var(--v-theme-success), 0.12); color: #166534; border-color: rgba(var(--v-theme-success), 0.22); }
.chip-warning { background: rgba(var(--v-theme-warning), 0.12); color: #854d0e; border-color: rgba(var(--v-theme-warning), 0.25); }
.chip-neutral { background: rgba(100, 116, 139, 0.1); color: #475569; border-color: rgba(100, 116, 139, 0.2); }
.gap-2 { gap: 8px; }
.gap-3 { gap: 12px; }
@media (max-width: 900px) { .metrics-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
@media (max-width: 768px) { .steps-rail { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
</style>
