<template>
  <custom-dialog
    :model-value="modelValue"
    title="هيكل المجلدات الفعلي على السيرفر"
    width="940"
    height="84vh"
    @update:model-value="$emit('update:modelValue', $event)"
  >
    <div v-if="loading" class="pa-1">
      <div class="d-flex gap-2 mb-3">
        <v-skeleton-loader type="button" width="170" />
        <v-skeleton-loader type="button" width="190" />
      </div>
      <v-skeleton-loader type="list-item-two-line, list-item-two-line, list-item-two-line, list-item-two-line" class="rounded-lg border mb-3" />
    </div>

    <div v-else class="pa-1">
      <div class="d-flex align-center justify-space-between flex-wrap gap-2 mb-3">
        <div class="d-flex align-center gap-2">
          <v-btn :variant="viewMode === 'real' ? 'flat' : 'tonal'" color="primary" density="comfortable" prepend-icon="mdi-harddisk" @click="switchMode('real')">
            الموجود فعلياً على السيرفر
          </v-btn>
          <v-btn :variant="viewMode === 'blueprint' ? 'flat' : 'tonal'" color="warning" density="comfortable" prepend-icon="mdi-sitemap-outline" @click="switchMode('blueprint')">
            معاينة الهيكل الكامل (توضيحي)
          </v-btn>
        </div>
      </div>

      <ArchiveStatsStrip
        v-if="viewMode === 'real'"
        :cards="treeStatCards"
        :selected-key="rootFilter"
        class="mb-3"
        @select="(card) => (rootFilter = card.key)"
      />

      <v-alert v-if="viewMode === 'blueprint'" type="warning" variant="tonal" density="compact" class="mb-3">
        <strong>معاينة توضيحية فقط للمشرف (ليست ملفات محفوظة فعلياً):</strong>
        تعرض الشكل الكامل للشجرة بأسماء المراكز والمظاريف وأرقام الجلوس الحقيقية من قاعدة البيانات عند اكتمال أرشفة كل المظاريف.
      </v-alert>

      <div class="rounded-lg border pa-2 px-3 mb-3 bg-grey-lighten-5 d-flex align-center justify-space-between flex-wrap gap-2">
        <div class="d-flex align-center gap-2" dir="ltr">
          <v-icon size="18" color="primary">mdi-server-outline</v-icon>
          <code class="text-caption font-mono font-weight-bold text-primary">{{ relativeRoot }}</code>
          <v-btn icon size="x-small" variant="text" color="primary" title="نسخ المسار الكامل" @click="copyPath">
            <v-icon size="15">mdi-content-copy</v-icon>
          </v-btn>
        </div>
        <span class="text-caption text-medium-emphasis">
          {{ summary.folders || 0 }} مجلد
          <span v-if="viewMode === 'real' && !fullLoaded" class="ms-1 text-primary">(تحميل فوري حسب الطلب)</span>
        </span>
      </div>

      <div v-if="nodes.length > 0" class="d-flex align-center justify-space-between flex-wrap gap-2 mb-2">
        <v-text-field
          v-model="searchQuery"
          prepend-inner-icon="mdi-magnify"
          placeholder="بحث سريع بالمحافظة / المديرية / المركز / المظروف / رقم الجلوس..."
          variant="solo-filled"
          flat
          density="compact"
          clearable
          hide-details
          :loading="loadingFull"
          style="min-width: 260px; max-width: 420px; flex: 1;"
          @update:model-value="onSearchInput"
        />
        <div class="d-flex align-center gap-2 flex-wrap">
          <v-btn prepend-icon="mdi-unfold-more-horizontal" variant="tonal" color="primary" density="comfortable" :loading="loadingFull" @click="expandAll">فتح الكل</v-btn>
          <v-btn prepend-icon="mdi-unfold-less-horizontal" variant="tonal" color="secondary" density="comfortable" @click="collapseAll">طي الكل</v-btn>
          <v-btn prepend-icon="mdi-refresh" variant="outlined" color="secondary" density="comfortable" @click="reloadRoot">تحديث</v-btn>
        </div>
      </div>

      <v-alert v-if="nodes.length === 0" type="info" variant="tonal" density="compact">
        لم يُنشأ أي مجلد بعد — سيُنشأ الهيكل تلقائياً عند أول عملية رفع.
      </v-alert>

      <div v-else class="disk-tree-box rounded-lg border bg-surface pa-2">
        <div
          v-for="node in visibleNodes"
          :key="node.key"
          class="tree-row"
          :class="{ 'is-dir': node.type === 'dir', 'is-root-group': node.depth === 0 && node.type === 'dir' }"
          :style="{ paddingInlineStart: `${node.depth * 24 + 8}px` }"
          @click="node.type === 'dir' && toggleNode(node)"
        >
          <div v-if="node.depth > 0" class="tree-guide" :style="{ insetInlineStart: `${node.depth * 24 - 4}px` }" />

          <!-- Expand chevron OR per-node lazy spinner -->
          <span v-if="node.type === 'dir'" class="expand-slot">
            <v-progress-circular v-if="loadingKeys.has(node.key)" indeterminate size="15" width="2" color="primary" />
            <v-icon v-else size="16" class="text-medium-emphasis">
              {{ isExpanded(node.key) ? 'mdi-chevron-down' : 'mdi-chevron-left' }}
            </v-icon>
          </span>
          <span v-else class="expand-slot" />

          <v-icon size="17" :color="nodeColor(node)">{{ nodeIcon(node) }}</v-icon>

          <span class="font-mono text-caption" :class="node.type === 'dir' ? 'font-weight-bold text-high-emphasis' : 'text-medium-emphasis'" dir="ltr">
            {{ node.name }}
          </span>

          <span v-if="node.label_ar" class="label-pill text-caption" :class="labelToneClass(node)">
            {{ node.label_ar }}
          </span>

          <div class="ms-auto d-flex align-center gap-2 font-mono text-caption text-medium-emphasis">
            <v-btn
              v-if="statsTargetFor(node)"
              icon
              size="x-small"
              variant="text"
              color="purple"
              title="إحصائيات هذا الفرع"
              @click.stop="openNodeStats(node)"
            >
              <v-icon size="16">mdi-chart-box-outline</v-icon>
            </v-btn>
            <span v-if="node.type === 'dir'" class="text-caption">{{ node.files_inside }} ملف</span>
            <span v-if="node.size_kb !== null" class="size-tag">{{ formatSize(node.size_kb) }}</span>
          </div>
        </div>
      </div>
    </div>

    <ArchiveNodeStatsDialog v-model="statsDialog" :exam-id="examId" :target="statsTarget" />

    <template #actions>
      <div class="d-flex justify-end w-100">
        <custom-btn type="cancel" variant="outlined" label="إغلاق" :click="() => $emit('update:modelValue', false)" />
      </div>
    </template>
  </custom-dialog>
</template>

<script setup>
import { ref, computed, watch, getCurrentInstance } from 'vue'
import api from '@/services/omr/client.js'
import ArchiveStatsStrip from './ArchiveStatsStrip.vue'
import ArchiveNodeStatsDialog from './ArchiveNodeStatsDialog.vue'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  examId: { type: [Number, String], default: null },
})

defineEmits(['update:modelValue'])
const instance = getCurrentInstance()
const showAlert = (type, payload) => instance?.appContext?.config?.globalProperties?.$alert?.(type, payload)
const showSnack = (type, payload) => (instance?.appContext?.config?.globalProperties?.$snack || showAlert)(type, payload)

const loading = ref(false)
const loadingFull = ref(false)
const fullLoaded = ref(false)
const viewMode = ref('real')
const rootPath = ref('')
const relativeRoot = ref('')
const nodes = ref([])
const summary = ref({})
const expanded = ref(new Set())
const loadedParents = ref(new Set())
const loadingKeys = ref(new Set())
const searchQuery = ref('')
const rootFilter = ref('all')

const statsDialog = ref(false)
const statsTarget = ref(null)

const isExpanded = (key) => expanded.value.has(key)

const statsTargetFor = (n) => {
  if (n.type !== 'dir') return null
  if (n.name.startsWith('gov_') && /^\d+$/.test(n.name.slice(4))) return { level: 'gov', id: Number(n.name.slice(4)), name: n.label_ar }
  if (n.name.startsWith('dir_') && /^\d+$/.test(n.name.slice(4))) return { level: 'dir', id: Number(n.name.slice(4)), name: n.label_ar }
  if (n.name.startsWith('ctr_')) {
    const part = n.name.split('_')[1]
    if (/^\d+$/.test(part || '')) return { level: 'center', id: Number(part), name: n.label_ar }
  }
  return null
}
const openNodeStats = (n) => {
  const t = statsTargetFor(n)
  if (!t) return
  statsTarget.value = t
  statsDialog.value = true
}

const treeStatCards = computed(() => {
  const totalFiles = summary.value.files || 0
  const rootMap = Object.fromEntries(nodes.value.filter((n) => n.depth === 0).map((n) => [n.key, n.files_inside || 0]))
  const qFiles = rootMap._quarantine || 0
  const rFiles = rootMap._raw_batches || 0
  const oFiles = Math.max(0, totalFiles - qFiles - rFiles)
  return [
    { key: 'all', title: `الكل (${summary.value.folders || 0} مجلد • ${summary.value.total_mb || 0} MB)`, count: totalFiles, icon: 'mdi-folder-multiple-outline', color: '#1976D2' },
    { key: 'official', title: 'ملفات الأرشيف الرسمي', count: oFiles, icon: 'mdi-folder-check-outline', color: '#2E7D32' },
    { key: '_quarantine', title: 'ملفات صندوق العزل', count: qFiles, icon: 'mdi-alert-circle-outline', color: qFiles > 0 ? '#ED6C02' : '#64748B' },
    { key: '_raw_batches', title: 'النسخ الأصلية الخام', count: rFiles, icon: 'mdi-archive-outline', color: '#475569' },
  ]
})

const visibleNodes = computed(() => {
  const q = (searchQuery.value || '').trim().toLowerCase()
  const filter = viewMode.value === 'real' ? rootFilter.value : 'all'
  const scoped = filter === 'all'
    ? nodes.value
    : nodes.value.filter((n) => {
      if (filter === 'official') return !n.key.startsWith('_quarantine') && !n.key.startsWith('_raw_batches')
      return n.key === filter || n.key.startsWith(`${filter}/`)
    })

  if (q) {
    const keepKeys = new Set()
    for (const n of scoped) {
      if (`${n.name} ${n.label_ar || ''} ${n.key}`.toLowerCase().includes(q)) {
        keepKeys.add(n.key)
        let parent = n.parent_key
        while (parent) {
          keepKeys.add(parent)
          const idx = parent.lastIndexOf('/')
          parent = idx > 0 ? parent.slice(0, idx) : ''
        }
      }
    }
    return scoped.filter((n) => keepKeys.has(n.key))
  }

  const out = []
  const byParent = new Map()
  for (const n of scoped) {
    const p = n.parent_key || ''
    if (!byParent.has(p)) byParent.set(p, [])
    byParent.get(p).push(n)
  }
  const emitChildren = (parentKey) => {
    for (const child of byParent.get(parentKey) || []) {
      out.push(child)
      if (child.type === 'dir' && expanded.value.has(child.key)) {
        emitChildren(child.key)
      }
    }
  }
  emitChildren('')
  return out
})

const fetchChildren = async (parentKey) => {
  if (loadedParents.value.has(parentKey)) return
  const nextLoad = new Set(loadingKeys.value)
  nextLoad.add(parentKey)
  loadingKeys.value = nextLoad
  try {
    const resp = await api.get('/api/omr/scan-archive/disk-tree/', {
      params: { exam_id: props.examId, mode: 'real', lazy: 1, parent_key: parentKey },
    })
    const incoming = resp.data?.nodes || []
    const existingKeys = new Set(nodes.value.map((n) => n.key))
    nodes.value = [...nodes.value, ...incoming.filter((n) => !existingKeys.has(n.key))]
    loadedParents.value = new Set([...loadedParents.value, parentKey])
  } catch (err) {
    showAlert('errorData', { message: err?.response?.data?.message || 'تعذر فتح المجلد.' })
  } finally {
    const stopLoad = new Set(loadingKeys.value)
    stopLoad.delete(parentKey)
    loadingKeys.value = stopLoad
  }
}

const toggleNode = async (node) => {
  const next = new Set(expanded.value)
  if (next.has(node.key)) {
    next.delete(node.key)
    expanded.value = next
    return
  }
  if (viewMode.value === 'real' && !fullLoaded.value && !loadedParents.value.has(node.key)) {
    await fetchChildren(node.key)
  }
  next.add(node.key)
  expanded.value = next
}

const ensureFullTree = async () => {
  if (viewMode.value !== 'real' || fullLoaded.value || loadingFull.value) return
  loadingFull.value = true
  try {
    const resp = await api.get('/api/omr/scan-archive/disk-tree/', {
      params: { exam_id: props.examId, mode: 'real' },
    })
    nodes.value = resp.data?.nodes || []
    summary.value = resp.data?.summary || summary.value
    fullLoaded.value = true
  } catch (err) {
    showAlert('errorData', { message: err?.response?.data?.message || 'تعذر تحميل كامل الشجرة.' })
  } finally {
    loadingFull.value = false
  }
}

const onSearchInput = async (val) => {
  if ((val || '').trim() && viewMode.value === 'real' && !fullLoaded.value) {
    await ensureFullTree()
  }
}
const expandAll = async () => {
  if (viewMode.value === 'real' && !fullLoaded.value) await ensureFullTree()
  expanded.value = new Set(nodes.value.filter((n) => n.type === 'dir').map((n) => n.key))
}
const collapseAll = () => { expanded.value = new Set() }

const switchMode = (m) => {
  if (viewMode.value === m) return
  viewMode.value = m
  searchQuery.value = ''
  rootFilter.value = 'all'
  reloadRoot()
}

const nodeIcon = (n) => (n.type === 'dir' ? (isExpanded(n.key) ? 'mdi-folder-open' : 'mdi-folder') : (n.name.endsWith('.json') ? 'mdi-file-document-outline' : 'mdi-file-image-outline'))
const levelStyle = (n) => {
  if (n.key.includes('_quarantine')) return ['warning', 'tone-warning']
  if (n.key.includes('_raw_batches')) return ['blue-grey', 'tone-neutral']
  if (n.name === 'raw') return ['success', 'tone-success']
  if (/^\d{4}$/.test(n.name)) return ['indigo-darken-1', 'tone-indigo']
  if (n.name.startsWith('exam_')) return ['deep-purple-darken-1', 'tone-purple']
  if (n.name.startsWith('dir_')) return ['teal-darken-1', 'tone-teal']
  if (n.name.startsWith('ctr_')) return ['cyan-darken-2', 'tone-cyan']
  if (n.name.startsWith('env_')) return ['amber-darken-3', 'tone-amber']
  return ['primary', 'tone-primary']
}
const nodeColor = (n) => (n.type === 'file' ? (n.name.endsWith('.json') ? 'info' : 'blue-grey') : levelStyle(n)[0])
const labelToneClass = (n) => levelStyle(n)[1]
const formatSize = (kb) => (kb >= 1024 ? `${(kb / 1024).toFixed(2)} MB` : `${kb} KB`)

const copyPath = async () => {
  try {
    await navigator.clipboard.writeText(rootPath.value || relativeRoot.value)
    showSnack('success', { title: 'تم النسخ', message: 'تم نسخ مسار المجلد إلى الحافظة.' })
  } catch (err) {
    showAlert('errorData', { message: 'تعذر نسخ المسار تلقائياً.' })
  }
}

const reloadRoot = async () => {
  if (!props.examId) return
  loading.value = true
  fullLoaded.value = false
  loadedParents.value = new Set()
  expanded.value = new Set()
  try {
    const params = viewMode.value === 'real'
      ? { exam_id: props.examId, mode: 'real', lazy: 1, parent_key: '' }
      : { exam_id: props.examId, mode: 'blueprint' }
    const resp = await api.get('/api/omr/scan-archive/disk-tree/', { params })
    rootPath.value = resp.data?.root_path || ''
    relativeRoot.value = resp.data?.relative_root || ''
    nodes.value = resp.data?.nodes || []
    summary.value = resp.data?.summary || {}
    if (viewMode.value === 'blueprint') {
      fullLoaded.value = true
      expanded.value = new Set(nodes.value.filter((n) => n.type === 'dir' && n.depth <= 2).map((n) => n.key))
    }
  } catch (err) {
    showAlert('errorData', { message: err?.response?.data?.message || 'تعذر قراءة هيكل المجلدات.' })
  } finally {
    loading.value = false
  }
}

watch(() => [props.modelValue, props.examId], ([open]) => {
  if (open) reloadRoot()
})
</script>

<style scoped>
.disk-tree-box { max-height: 58vh; overflow-y: auto; }
.tree-row { position: relative; display: flex; align-items: center; gap: 8px; padding: 6px 10px; border-radius: 7px; transition: background 0.15s ease; }
.tree-row.is-dir { cursor: pointer; }
.tree-row:hover { background: rgba(var(--v-theme-primary), 0.05); }
.tree-row.is-root-group { margin-top: 4px; background: rgba(var(--v-theme-on-surface), 0.025); }
.expand-slot { width: 18px; display: inline-flex; align-items: center; justify-content: center; flex-shrink: 0; }
.tree-guide { position: absolute; top: 0; bottom: 0; width: 1px; background: rgba(var(--v-border-color), 0.25); }
.label-pill { padding: 2px 10px; border-radius: 6px; white-space: nowrap; font-weight: 500; }
.tone-primary { background: rgba(var(--v-theme-primary), 0.1); color: rgb(var(--v-theme-primary)); }
.tone-indigo { background: rgba(57, 73, 171, 0.1); color: #283593; }
.tone-purple { background: rgba(94, 53, 177, 0.1); color: #4527a0; }
.tone-teal { background: rgba(0, 137, 123, 0.1); color: #00695c; }
.tone-cyan { background: rgba(0, 151, 167, 0.1); color: #00838f; }
.tone-amber { background: rgba(245, 158, 11, 0.14); color: #92400e; }
.tone-warning { background: rgba(var(--v-theme-warning), 0.14); color: #9a5b00; }
.tone-neutral { background: rgba(100, 116, 139, 0.12); color: #334155; }
.tone-success { background: rgba(var(--v-theme-success), 0.12); color: #166534; }
.size-tag { min-width: 68px; text-align: end; color: rgba(var(--v-theme-on-surface), 0.5); }
</style>
