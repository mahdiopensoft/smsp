<template>
  <div dir="rtl" class="pa-1">
    <!-- شريط هادئ للمهمة السابقة/الجارية لهذا الاختبار -->
    <div v-if="latestExamJob" class="border rounded-xl px-4 py-3 mb-4 bg-surface d-flex align-center justify-space-between flex-wrap gap-2">
      <div class="d-flex flex-column gap-1">
        <div class="d-flex align-center gap-2 flex-wrap">
          <v-chip label size="small" :color="statusColor(latestExamJob.status)" variant="tonal" class="font-weight-medium">
            {{ latestExamJob.status_label }}
          </v-chip>
          <span class="text-caption text-medium-emphasis">
            <strong class="font-mono text-high-emphasis">{{ latestExamJob.reference_code }}</strong>
            • {{ latestExamJob.completed_envelopes }}/{{ latestExamJob.total_envelopes }} مظروف • {{ latestExamJob.progress_pct }}%
          </span>
        </div>
        <span v-if="isBlockingRunning" class="text-caption text-error">
          توجد مهمة تصحيح جارية حالياً لهذا الاختبار — افتح المتابعة أو أوقفها مؤقتاً قبل بدء مهمة جديدة.
        </span>
        <span v-else class="text-caption text-medium-emphasis">
          يمكنك العودة لمتابعة هذه المهمة أو إعداد مهمة تصحيح جديدة للمظاريف الجاهزة.
        </span>
      </div>
      <custom-btn type="show" variant="tonal" color="primary" label="العودة للمتابعة" icon="mdi-arrow-left" :click="() => $emit('attach-job', latestExamJob)" />
    </div>

    <v-alert v-if="regradeRow" type="warning" variant="tonal" density="compact" class="rounded-xl mb-3 text-caption">
      <span style="color: #111827;">
        <strong>إعادة تصحيح المظروف <span class="font-mono">{{ regradeRow.envelope_code }}</span></strong>
        <span v-if="regradeRow.center_name"> — {{ regradeRow.center_name }}</span>
        ({{ regradeSheets }} ورقة): سيتم تحديث نتائج التصحيح السابقة لهذا المظروف وفق الإعدادات التي تختارها أدناه.
      </span>
    </v-alert>

    <filter-fields :label="regradeRow ? 'إعدادات إعادة التصحيح الآلي للمظروف' : 'إعدادات مهمة التصحيح الآلي وتعدد العمال'" class="pa-4 rounded-xl mb-3">
      <v-row dense class="align-center ga-y-1">
        <auto-list v-if="!regradeRow" v-model="localScope" name="LocalTextOption" :objects="scopeOptions" cols="12" label="نطاق المظاريف المطلوب تصحيحها" icon="package-variant-closed" :add="false" :clearable="false" hide-details="auto" />
        <auto-list v-model="localEngineMode" name="LocalTextOption" :objects="engineOptions" cols="6" label="وضع التحليل الذكي" icon="brain" :add="false" :clearable="false" hide-details="auto" />
        <auto-list v-if="!regradeRow" v-model="localWorkers" name="LocalTextOption" :objects="workerOptions" cols="6" label="عدد عمال التصحيح بالتوازي" icon="cpu-64-bit" :add="false" :clearable="false" :disabled="localPausePolicy === 'each_envelope'" hide-details="auto" />
        <auto-list v-model="localDpi" name="LocalTextOption" :objects="dpiOptions" cols="6" label="دقة المعالجة (DPI)" icon="image-size-select-large" :add="false" :clearable="false" hide-details="auto" />
        <auto-list v-if="!regradeRow" v-model="localPausePolicy" name="LocalTextOption" :objects="pauseOptions" cols="6" label="سلوك التوقف بين المظاريف" icon="pause-circle-outline" :add="false" :clearable="false" hide-details="auto" @update:model-value="onPausePolicyChange" />
        <v-col v-if="!regradeRow && gradedNotApprovedRows.length > 0" cols="12" class="pt-1">
          <v-checkbox
            v-model="includeRegrade"
            color="primary"
            density="compact"
            hide-details
            :label="`تضمين المظاريف المصحّحة مسبقاً لإعادة التصحيح (${gradedNotApprovedRows.length} مظروف غير معتمد للتدقيق)`"
          />
        </v-col>
      </v-row>
    </filter-fields>

    <!-- معاينة واختيار المراكز الامتحانية الجاهزة -->
    <div v-if="!regradeRow && displayedCenters.length > 0 && localScope !== 'all_exam'" class="border rounded-xl overflow-hidden bg-surface mb-3">
      <div class="px-3 py-2 bg-grey-lighten-4 border-b d-flex align-center justify-space-between gap-2">
        <div class="text-caption font-weight-medium d-flex align-center gap-2">
          <v-icon size="16" color="primary">mdi-office-building-marker-outline</v-icon>
          <span v-if="localScope === 'pick_centers'">اختر المراكز المراد تصحيحها ({{ pickedCenterIds.length }} من {{ allReadyCenters.length }})</span>
          <span v-else>المراكز المشمولة في المهمة ({{ displayedCenters.length }})</span>
        </div>
        <v-btn v-if="localScope === 'pick_centers'" size="x-small" variant="text" color="primary" @click="toggleAllCenters">
          {{ pickedCenterIds.length === allReadyCenters.length ? 'إلغاء الكل' : 'تحديد كل المراكز' }}
        </v-btn>
      </div>
      <div style="max-height: 175px; overflow-y: auto;">
        <v-table density="compact">
          <tbody>
            <tr
              v-for="ctr in displayedCenters"
              :key="ctr.center_id"
              :class="{ 'cursor-pointer': localScope === 'pick_centers' }"
              @click="localScope === 'pick_centers' && toggleCenter(ctr.center_id)"
            >
              <td v-if="localScope === 'pick_centers'" style="width: 38px;" class="px-1">
                <v-checkbox-btn :model-value="pickedCenterIds.includes(ctr.center_id)" color="primary" density="compact" @click.stop="toggleCenter(ctr.center_id)" />
              </td>
              <td class="py-1">
                <div class="text-caption font-weight-medium">{{ ctr.center_name }}</div>
                <div class="text-caption text-medium-emphasis" style="font-size: 11px;">{{ ctr.governorate_name }} / {{ ctr.directorate_name }}</div>
              </td>
              <td class="text-center font-mono text-caption" style="width: 110px;">
                <v-chip size="x-small" color="secondary" variant="tonal" label>{{ ctr.envelopes }} مظروف</v-chip>
              </td>
              <td class="text-center font-mono text-caption" style="width: 100px;">{{ ctr.sheets }} ورقة</td>
            </tr>
          </tbody>
        </v-table>
      </div>
    </div>

    <v-alert v-if="!regradeRow && targetSummary.envelopes === 0 && localScope !== 'all_exam'" type="warning" variant="tonal" density="compact" class="rounded-lg mb-3 text-caption">
      لا توجد مظاريف جاهزة ضمن هذا النطاق حالياً. اختر مركزاً واحداً على الأقل أو اختر «كل المظاريف الجاهزة على مستوى الاختبار».
    </v-alert>

    <div class="d-flex flex-column gap-1 text-caption text-medium-emphasis px-1">
      <div class="d-flex align-center gap-2">
        <v-icon size="16" color="primary">mdi-information-outline</v-icon>
        <span>
          <template v-if="regradeRow">النطاق المحدد: المظروف <strong class="font-mono">{{ regradeRow.envelope_code }}</strong> • <strong>{{ regradeSheets }}</strong> ورقة لإعادة التصحيح.</template>
          <template v-else-if="localScope === 'all_exam'">سيتم جمع كل المظاريف الجاهزة (المغلق سحبها) على مستوى الاختبار بالكامل وتوزيعها تلقائياً على المراكز.</template>
          <template v-else>النطاق المحدد: <strong>{{ targetSummary.centers }}</strong> مركز • <strong>{{ targetSummary.envelopes }}</strong> مظروف • <strong>{{ targetSummary.sheets }}</strong> ورقة بانتظار التصحيح.</template>
        </span>
      </div>
      <div class="d-flex align-center gap-2">
        <v-icon size="16" color="secondary">mdi-layers-triple-outline</v-icon>
        <span>تستمر المهمة في الخلفية حتى عند تحديث الصفحة، وعند اختيار أكثر من عامل تعمل المراكز والمظاريف معاً بالتوازي مع تنظيم آمن لبطاقة الرسوميات.</span>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'

const props = defineProps({
  latestExamJob: { type: Object, default: null },
  selectedIds: { type: Array, default: () => [] },
  readyRows: { type: Array, default: () => [] },
  allRows: { type: Array, default: () => [] },
  regradeRow: { type: Object, default: null },
})
const emit = defineEmits(['attach-job', 'update:config'])

const rowSheetsCount = (r) => Number(r?.completed_count || 0) + Number(r?.needs_review_count || 0) + Number(r?.failed_count || 0) + Number(r?.archived_pending || 0) || Number(r?.expected_sheets || 0)
const regradeSheets = computed(() => (props.regradeRow ? rowSheetsCount(props.regradeRow) : 0))

const localScope = ref(props.selectedIds.length > 0 ? 'selected' : 'pick_centers')
const localEngineMode = ref('cascade')
const localWorkers = ref(2)
const localDpi = ref(220)
const localPausePolicy = ref('none')
const pickedCenterIds = ref([])
const includeRegrade = ref(false)

const isBlockingRunning = computed(() => ['queued', 'running'].includes(props.latestExamJob?.status))
const statusColor = (st) => ({ completed: 'success', running: 'primary', queued: 'info', paused: 'warning', partially_failed: 'warning', failed: 'error', cancelled: 'secondary' }[st] || 'secondary')
const gradedNotApprovedRows = computed(() => props.allRows.filter((r) => r.status === 'graded' && r.failed_count === 0))
const effectiveRows = computed(() => (includeRegrade.value ? [...props.readyRows, ...gradedNotApprovedRows.value] : props.readyRows))
const sumSheets = (list) => list.reduce((acc, r) => acc + (includeRegrade.value ? rowSheetsCount(r) : Number(r.archived_pending || r.failed_count || 0)), 0)
const groupCenters = (list) => {
  const map = new Map()
  for (const r of list) {
    const cid = r.center_id || 0
    if (!map.has(cid)) {
      map.set(cid, {
        center_id: cid, center_name: r.center_name || 'مركز غير محدد',
        governorate_name: r.governorate_name || '', directorate_name: r.directorate_name || '',
        envelopes: 0, sheets: 0, envelopeIds: [],
      })
    }
    const g = map.get(cid)
    g.envelopes += 1; g.sheets += (includeRegrade.value ? rowSheetsCount(r) : Number(r.archived_pending || r.failed_count || 0)); g.envelopeIds.push(r.id)
  }
  return Array.from(map.values())
}

const selectedRows = computed(() => effectiveRows.value.filter((r) => props.selectedIds.includes(r.id)))
const allReadyCenters = computed(() => groupCenters(effectiveRows.value))
const selectedCenterRows = computed(() => effectiveRows.value.filter((r) => pickedCenterIds.value.includes(r.center_id || 0)))
const displayedCenters = computed(() => (localScope.value === 'pick_centers' ? allReadyCenters.value : groupCenters(targetList.value)))

const scopeOptions = computed(() => {
  const opts = []
  if (selectedRows.value.length > 0) {
    opts.push({ text: `المظاريف المحددة من الجدول (${selectedRows.value.length} مظروف • ${sumSheets(selectedRows.value)} ورقة)`, value: 'selected' })
  }
  if (allReadyCenters.value.length > 0) {
    opts.push({ text: `اختيار مراكز محددة (${allReadyCenters.value.length} مركز متاح)`, value: 'pick_centers' })
  }
  opts.push({ text: `كل المظاريف المتاحة ضمن الفلتر الحالي (${effectiveRows.value.length} مظروف • ${sumSheets(effectiveRows.value)} ورقة)`, value: 'ready_filtered' })
  opts.push({ text: 'كل المظاريف الجاهزة على مستوى الاختبار كاملاً', value: 'all_exam' })
  return opts
})
const engineOptions = [
  { text: 'تحليل هرمي ذكي (الأسرع 3× — موصى به للإنتاج)', value: 'cascade' },
  { text: 'مزدوج كامل (فحص شامل للنموذجين على كل دائرة)', value: 'dual' },
  { text: 'النموذج الأول فقط (5 أصناف)', value: 'cnn_only' },
  { text: 'النموذج الثاني فقط (3 أصناف)', value: 'yolo_only' },
]
const workerOptions = [
  { text: 'مظروف واحد بالتتابع (مستقر)', value: 1 },
  { text: 'مظروفان/مركزان معاً عبر خط GPU موحّد (موصى به)', value: 2 },
  { text: '3 مظاريف متوازية عبر خط GPU موحّد', value: 3 },
  { text: '4 مظاريف متوازية عبر خط GPU موحّد', value: 4 },
]
const dpiOptions = [150, 200, 220, 300].map((v) => ({ text: `${v} DPI`, value: v }))
const pauseOptions = [
  { text: 'تصحيح متواصل بدون توقف', value: 'none' },
  { text: 'إيقاف مؤقت تلقائي بعد كل مظروف', value: 'each_envelope' },
]

const targetList = computed(() => {
  if (localScope.value === 'selected') return selectedRows.value
  if (localScope.value === 'pick_centers') return selectedCenterRows.value
  return effectiveRows.value
})
const targetSummary = computed(() => ({
  centers: new Set(targetList.value.map((r) => r.center_id).filter(Boolean)).size,
  envelopes: targetList.value.length,
  sheets: sumSheets(targetList.value),
}))

const toggleCenter = (cid) => {
  pickedCenterIds.value = pickedCenterIds.value.includes(cid)
    ? pickedCenterIds.value.filter((x) => x !== cid)
    : [...pickedCenterIds.value, cid]
}
const toggleAllCenters = () => {
  pickedCenterIds.value = pickedCenterIds.value.length === allReadyCenters.value.length
    ? []
    : allReadyCenters.value.map((c) => c.center_id)
}
const onPausePolicyChange = (val) => { if (val === 'each_envelope') localWorkers.value = 1 }

watch(allReadyCenters, (list) => {
  const valid = new Set(list.map((c) => c.center_id))
  const kept = pickedCenterIds.value.filter((id) => valid.has(id))
  pickedCenterIds.value = kept.length > 0 ? kept : list.map((c) => c.center_id)
}, { immediate: true })

watch(includeRegrade, (on) => {
  if (on && localScope.value === 'ready_filtered' && allReadyCenters.value.length > 0) localScope.value = 'pick_centers'
})

watch(() => props.selectedIds, (ids) => {
  localScope.value = (ids || []).length > 0 ? 'selected' : (allReadyCenters.value.length > 0 ? 'pick_centers' : 'ready_filtered')
}, { immediate: true })

watch([() => props.regradeRow, isBlockingRunning, includeRegrade, localScope, localEngineMode, localWorkers, localDpi, localPausePolicy, pickedCenterIds, targetSummary], () => {
  if (props.regradeRow?.id) {
    emit('update:config', {
      scopeMode: 'single_regrade',
      job_scope: 'single_envelope',
      engine_mode: localEngineMode.value,
      parallel_workers: 1,
      dpi: Number(localDpi.value || 220),
      pause_policy: 'none',
      envelope_ids: [props.regradeRow.id],
      force_regrade: true,
      canStart: !isBlockingRunning.value,
      targetSummary: { centers: 1, envelopes: 1, sheets: regradeSheets.value },
    })
    return
  }
  const envIds = localScope.value === 'all_exam' ? [] : targetList.value.map((r) => r.id)
  const jobScope = localScope.value === 'all_exam'
    ? 'multi_center'
    : (localScope.value === 'pick_centers' ? (pickedCenterIds.value.length === 1 ? 'exam_center' : 'multi_center') : (envIds.length === 1 ? 'single_envelope' : 'selected_envelopes'))
  emit('update:config', {
    scopeMode: localScope.value,
    job_scope: jobScope,
    engine_mode: localEngineMode.value,
    parallel_workers: localPausePolicy.value === 'each_envelope' ? 1 : Number(localWorkers.value || 1),
    dpi: Number(localDpi.value || 220),
    pause_policy: localPausePolicy.value,
    envelope_ids: envIds,
    force_regrade: includeRegrade.value,
    canStart: !isBlockingRunning.value && (localScope.value === 'all_exam' || targetSummary.value.envelopes > 0),
    targetSummary: targetSummary.value,
  })
}, { immediate: true })
</script>
