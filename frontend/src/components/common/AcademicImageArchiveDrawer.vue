<template>
  <custom-dialog
    :model-value="modelValue"
    @update:model-value="$emit('update:modelValue', $event)"
    title="أرشيف الصور والوسائط الأكاديمية (المادة / الوحدة / الدرس)"
    width="1060"
    height="88vh"
  >
    <div>
      <!-- Top Action Bar -->
      <div class="d-flex align-center justify-space-between flex-wrap gap-2 mb-3">
        <span class="text-caption text-medium-emphasis">
          استعرض صور الدرس والوحدة والمادة، أو أضف صورة جديدة، أو عدّل/استبدل بأمان دون المساس بالاختبارات المعتمدة
        </span>
        <v-btn
          size="small"
          color="primary"
          variant="flat"
          class="font-weight-bold"
          prepend-icon="mdi-cloud-upload-outline"
          @click="showUploadPanel = !showUploadPanel"
        >
          {{ showUploadPanel ? 'إخفاء نموذج الرفع' : 'إضافة صورة جديدة للأرشيف' }}
        </v-btn>
      </div>
        <!-- Quick Add to Archive Panel -->
        <v-expand-transition>
          <div v-if="showUploadPanel" class="upload-box rounded-xl pa-4 mb-4 border">
            <div class="text-subtitle-2 font-weight-bold text-primary mb-3 d-flex align-center gap-2">
              <v-icon size="18" color="primary">mdi-image-plus</v-icon>
              رفع صورة جديدة وحفظها تلقائياً في أرشيف التصنيف الحالي
            </div>
            <v-row dense class="align-center">
              <v-col cols="12" sm="4">
                <v-file-input
                  v-model="uploadFile"
                  label="اختر ملف الصورة (PNG / JPG / SVG / WEBP)"
                  accept="image/*,.svg"
                  variant="outlined"
                  density="compact"
                  prepend-icon=""
                  prepend-inner-icon="mdi-paperclip"
                  hide-details
                  @update:model-value="onUploadFilePicked"
                />
              </v-col>
              <v-col cols="12" sm="3">
                <custom-text-field
                  v-model="uploadForm.title"
                  label="عنوان الصورة (مثال: مقطع الدماغ)" :max-length="255" :counter="255" :rules="[$max_length(255)]"
                />
              </v-col>
              <auto-list
                v-model="uploadForm.asset_type"
                name="LocalTextOption"
                :objects="assetTypeOptions"
                label="نوع الوسيط"
                cols="3"
                :add="false"
              />
              <v-col cols="12" sm="2">
                <custom-btn
                  type="save"
                  label="حفظ وإدراج"
                  color="primary"
                  variant="flat"
                  class="font-weight-bold w-100"
                  :loading="uploading"
                  :disabled="!uploadFile || !uploadForm.title.trim()"
                  :click="submitUpload"
                />
              </v-col>
              <v-col cols="12" sm="7" class="mt-2">
                <custom-text-field
                  v-model="uploadForm.tags"
                  label="وسوم البحث (اختياري — مفصولة بفاصلة، مثال: أعصاب، حبل شوكي، تشريح)"
                />
              </v-col>
              <v-col cols="12" sm="5" class="mt-2 d-flex align-center justify-end gap-2">
                <v-checkbox
                  v-model="insertAfterUpload"
                  label="إدراجها في السؤال مباشرة بعد الرفع"
                  density="compact"
                  color="primary"
                  hide-details
                />
              </v-col>
            </v-row>
          </div>
        </v-expand-transition>

        <!-- Scope Tabs & Search Filter Bar -->
        <div class="d-flex align-center justify-space-between flex-wrap gap-3 mb-4">
          <v-btn-toggle
            v-model="activeScope"
            mandatory
            density="compact"
            color="primary"
            variant="outlined"
            rounded="lg"
          >
            <v-btn value="lesson" :disabled="!academicContext?.lessonId" size="small" class="font-weight-bold">
              صور هذا الدرس
            </v-btn>
            <v-btn value="unit" :disabled="!academicContext?.unitId" size="small" class="font-weight-bold">
              صور هذه الوحدة
            </v-btn>
            <v-btn value="subject" :disabled="!resolvedSubjectId" size="small" class="font-weight-bold">
              كل صور المادة
            </v-btn>
            <v-btn value="all" size="small" class="font-weight-bold">
              كل الأرشيف
            </v-btn>
          </v-btn-toggle>

          <v-row dense class="align-center flex-grow-1" style="max-width: 500px;">
            <v-col cols="12" sm="7">
              <custom-text-field
                v-model="searchQuery"
                label="بحث بالاسم أو الوسوم..."
                icon="magnify"
                clearable
                @update:model-value="debouncedFetch"
              />
            </v-col>
            <auto-list
              v-model="filterAssetType"
              name="LocalTextOption"
              :objects="[{ text: 'كل الأنواع', value: 'all' }, ...assetTypeOptions]"
              label="النوع"
              cols="5"
              :add="false"
              @update:model-value="fetchAssets"
            />
          </v-row>
        </div>

        <!-- Feedback Alert -->
        <v-alert
          v-if="feedbackMsg"
          :type="feedbackType"
          variant="tonal"
          density="compact"
          closable
          class="mb-3 rounded-lg"
          @click:close="feedbackMsg = ''"
        >
          {{ feedbackMsg }}
        </v-alert>

        <!-- Loading -->
        <div v-if="loading" class="pa-10 text-center">
          <v-progress-circular indeterminate color="primary" size="40" class="mb-2" />
          <div class="text-caption font-weight-bold">جاري تحميل صور الأرشيف الأكاديمي...</div>
        </div>

        <!-- Empty State -->
        <div v-else-if="assets.length === 0" class="pa-10 text-center rounded-xl border-dashed">
          <v-icon size="48" color="grey-lighten-1" class="mb-2">mdi-image-off-outline</v-icon>
          <div class="text-subtitle-2 font-weight-bold mb-1">لا توجد صور محفوظة في هذا النطاق حالياً</div>
          <div class="text-caption text-medium-emphasis mb-3">
            يمكنك التوسيع إلى «صور الوحدة» أو «كل صور المادة»، أو رفع صورة جديدة ليتم حفظها وإعادة استخدامها بسهولة.
          </div>
          <v-btn
            color="primary"
            variant="tonal"
            size="small"
            prepend-icon="mdi-cloud-upload-outline"
            @click="showUploadPanel = true"
          >
            إضافة أول صورة لهذا الدرس
          </v-btn>
        </div>

        <!-- Assets Grid -->
        <v-row v-else dense>
          <v-col
            v-for="asset in assets"
            :key="asset.id"
            cols="12"
            sm="6"
            md="4"
          >
            <v-card variant="outlined" rounded="xl" class="asset-card h-100 d-flex flex-column">
              <!-- Thumbnail -->
              <div class="asset-thumb-wrap position-relative cursor-pointer" @click="openPreview(asset)">
                <img :src="asset.file_url" :alt="asset.title" class="asset-thumb-img" />
                <v-chip
                  size="x-small"
                  color="primary"
                  variant="flat"
                  class="position-absolute top-0 end-0 ma-2 font-weight-bold"
                >
                  v{{ asset.version || 1 }}
                </v-chip>
                <v-chip
                  v-if="asset.used_in_approved_exam"
                  size="x-small"
                  color="warning"
                  variant="flat"
                  class="position-absolute top-0 start-0 ma-2 font-weight-bold"
                  prepend-icon="mdi-shield-lock-outline"
                >
                  محمية (اختبار معتمد)
                </v-chip>
              </div>

              <!-- Info -->
              <v-card-text class="pa-3 flex-grow-1">
                <div class="text-body-2 font-weight-bold text-truncate" :title="asset.title">
                  {{ asset.title }}
                </div>
                <div class="d-flex align-center flex-wrap gap-1 mt-1">
                  <v-chip size="x-small" color="secondary" variant="tonal">{{ asset.scope_label }}</v-chip>
                  <v-chip size="x-small" color="teal" variant="tonal">
                    مستخدمة في {{ asset.usage_count || 0 }} سؤال
                  </v-chip>
                </div>
                <div v-if="asset.tags" class="text-caption text-medium-emphasis mt-1 text-truncate">
                  {{ asset.tags }}
                </div>
              </v-card-text>

              <!-- 5 Full Actions -->
              <v-divider />
              <v-card-actions class="pa-2 d-flex align-center justify-space-between">
                <v-btn
                  size="small"
                  color="primary"
                  variant="flat"
                  class="font-weight-bold px-3"
                  prepend-icon="mdi-check"
                  @click="selectAsset(asset)"
                >
                  إدراج
                </v-btn>
                <div class="d-flex align-center gap-1">
                  <v-btn icon="mdi-eye-outline" size="x-small" variant="text" title="معاينة" @click="openPreview(asset)" />
                  <v-btn icon="mdi-pencil-outline" size="x-small" variant="text" color="primary" title="تعديل البيانات" @click="openEditMeta(asset)" />
                  <v-btn icon="mdi-file-replace-outline" size="x-small" variant="text" color="warning" title="استبدال آمن" @click="openReplaceDialog(asset)" />
                  <v-btn icon="mdi-delete-outline" size="x-small" variant="text" color="error" title="حذف آمن" @click="confirmDelete(asset)" />
                </div>
              </v-card-actions>
            </v-card>
          </v-col>
        </v-row>
    </div>

    <template #actions>
      <v-btn variant="text" color="secondary" @click="closeDialog">إغلاق</v-btn>
    </template>

    <!-- Sub-dialog: Preview -->
    <custom-dialog v-model="previewOpen" :title="previewAsset?.title || 'معاينة الصورة'" width="720" height="auto">
      <div class="text-center pa-2">
        <img v-if="previewAsset" :src="previewAsset.file_url" style="max-width: 100%; max-height: 68vh; object-fit: contain;" />
      </div>
    </custom-dialog>

    <!-- Sub-dialog: Edit Metadata -->
    <custom-dialog v-model="editMetaOpen" title="تعديل بيانات الصورة في الأرشيف" width="520" height="auto">
      <v-row dense>
        <v-col cols="12">
          <custom-text-field v-model="editForm.title" label="العنوان" :max-length="255" :counter="255" :rules="[$max_length(255)]" />
        </v-col>
        <v-col cols="12">
          <custom-text-field v-model="editForm.tags" label="وسوم البحث" :max-length="500" :counter="500" :rules="[$max_length(500)]" />
        </v-col>
        <v-col cols="12">
          <custom-text-note v-model="editForm.description" label="الوصف" :rows="2" :max-length="1000" :rules="[$max_length(1000)]" />
        </v-col>
      </v-row>
      <template #actions>
        <v-btn variant="text" color="secondary" class="font-weight-bold" @click="editMetaOpen = false">إلغاء</v-btn>
        <custom-btn type="save" label="حفظ التعديلات" color="primary" variant="flat" :loading="savingEdit" :click="saveEditMeta" />
      </template>
    </custom-dialog>

    <!-- Sub-dialog: Safe Replace -->
    <custom-dialog v-model="replaceOpen" :title="`استبدال الصورة بأمان: ${replaceTarget?.title || ''}`" width="560" height="auto">
      <v-alert
        v-if="replaceTarget?.used_in_approved_exam"
        type="warning"
        variant="tonal"
        density="compact"
        class="mb-3 text-caption"
      >
        هذه الصورة مستخدمة في أسئلة أو اختبارات معتمدة؛ سيقوم النظام بإنشاء <strong>إصدار جديد (v{{ (replaceTarget?.version || 1) + 1 }})</strong> مع الإبقاء على النسخة التاريخية محمية للاختبارات المعتمدة!
      </v-alert>
      <v-file-input
        v-model="replaceFile"
        label="اختر الصورة البديلة الجديدة"
        accept="image/*,.svg"
        variant="outlined"
        density="compact"
        prepend-icon=""
        prepend-inner-icon="mdi-paperclip"
      />
      <v-checkbox
        v-if="replaceTarget?.used_in_approved_exam"
        v-model="replaceUpdateDrafts"
        label="تحديث الأسئلة المسودة (غير المعتمدة) للإصدار الجديد تلقائياً"
        density="compact"
        color="primary"
        hide-details
      />
      <template #actions>
        <v-btn variant="text" @click="replaceOpen = false">إلغاء</v-btn>
        <v-btn color="warning" variant="flat" :loading="replacing" :disabled="!replaceFile" @click="submitReplace">
          تنفيذ الاستبدال الآمن
        </v-btn>
      </template>
    </custom-dialog>
  </custom-dialog>
</template>

<script setup>
import { ref, computed, watch } from 'vue'
import api from '@/services/api'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  academicContext: { type: Object, default: () => ({}) },
})

const emit = defineEmits(['update:modelValue', 'select'])

const loading = ref(false)
const assets = ref([])
const activeScope = ref('lesson')
const searchQuery = ref('')
const filterAssetType = ref('all')

const showUploadPanel = ref(false)
const uploadFile = ref(null)
const uploading = ref(false)
const insertAfterUpload = ref(true)
const uploadForm = ref({
  title: '',
  tags: '',
  asset_type: 'image',
})

const feedbackMsg = ref('')
const feedbackType = ref('success')

// Sub-dialogs
const previewOpen = ref(false)
const previewAsset = ref(null)

const editMetaOpen = ref(false)
const editTarget = ref(null)
const editForm = ref({ title: '', tags: '', description: '' })
const savingEdit = ref(false)

const replaceOpen = ref(false)
const replaceTarget = ref(null)
const replaceFile = ref(null)
const replaceUpdateDrafts = ref(true)
const replacing = ref(false)

const assetTypeOptions = [
  { text: 'صورة تعليمية', value: 'image' },
  { text: 'مخطط فيزيائي 2D', value: 'physics_diagram' },
  { text: 'صيغة كيميائية 2D', value: 'chem_structure' },
  { text: 'رسم أحياء مؤشّر', value: 'annotated_bio' },
  { text: 'لقطة ثلاثية الأبعاد 3D', value: '3d_snapshot' },
  { text: 'رسم متجهي SVG', value: 'svg_diagram' },
]

const resolvedSubjectId = computed(() => {
  const ctx = props.academicContext || {}
  if (ctx.institution_type === 'university') return ctx.semesterSubjectId || ctx.subjectId
  if (ctx.institution_type === 'institute') return ctx.instituteSubjectId || ctx.subjectId
  return ctx.subjectId
})

let searchTimer = null
const debouncedFetch = () => {
  clearTimeout(searchTimer)
  searchTimer = setTimeout(fetchAssets, 260)
}

watch(
  () => props.modelValue,
  (opened) => {
    if (!opened) return
    feedbackMsg.value = ''
    const ctx = props.academicContext || {}
    if (ctx.lessonId) activeScope.value = 'lesson'
    else if (ctx.unitId) activeScope.value = 'unit'
    else if (resolvedSubjectId.value) activeScope.value = 'subject'
    else activeScope.value = 'all'
    fetchAssets()
  }
)

watch(activeScope, () => {
  if (props.modelValue) fetchAssets()
})

async function fetchAssets() {
  loading.value = true
  try {
    const ctx = props.academicContext || {}
    const params = {
      scope: activeScope.value,
      institution_type: ctx.institution_type || 'school',
    }
    if (ctx.lessonId) params.lesson_id = ctx.lessonId
    if (ctx.unitId) params.unit_id = ctx.unitId
    if (ctx.institution_type === 'university' && ctx.semesterSubjectId) {
      params.semester_subject_id = ctx.semesterSubjectId
    } else if (resolvedSubjectId.value) {
      params.subject_id = resolvedSubjectId.value
    }
    if (filterAssetType.value && filterAssetType.value !== 'all') {
      params.asset_type = filterAssetType.value
    }
    if (searchQuery.value && searchQuery.value.trim()) {
      params.search = searchQuery.value.trim()
    }
    const resp = await api.get('/api/bank/media-assets/', { params })
    const raw = resp?.data
    assets.value = Array.isArray(raw) ? raw : (raw?.results || raw?.data || [])
  } catch (err) {
    feedbackType.value = 'error'
    feedbackMsg.value = 'تعذر تحميل أرشيف الصور الأكاديمي'
  } finally {
    loading.value = false
  }
}

const getActualFile = (val) => (Array.isArray(val) ? val[0] : val)

const onUploadFilePicked = (val) => {
  const f = getActualFile(val)
  if (f && !uploadForm.value.title.trim()) {
    uploadForm.value.title = f.name.replace(/\.[^.]+$/, '')
  }
}

async function submitUpload() {
  const f = getActualFile(uploadFile.value)
  if (!f) return
  uploading.value = true
  feedbackMsg.value = ''
  try {
    const fd = new FormData()
    fd.append('file', f)
    fd.append('title', uploadForm.value.title.trim() || f.name)
    fd.append('tags', uploadForm.value.tags || '')
    fd.append('asset_type', uploadForm.value.asset_type || 'image')

    const ctx = props.academicContext || {}
    const inst = ctx.institution_type || 'school'
    fd.append('institution_type', inst)
    if (inst === 'school') {
      if (ctx.subjectId) fd.append('school_subject', ctx.subjectId)
      if (ctx.unitId) fd.append('school_unit', ctx.unitId)
      if (ctx.lessonId) fd.append('school_lesson', ctx.lessonId)
    } else if (inst === 'university') {
      if (ctx.semesterSubjectId) fd.append('university_semester_subject', ctx.semesterSubjectId)
      if (ctx.unitId) fd.append('university_unit', ctx.unitId)
      if (ctx.lessonId) fd.append('university_lesson', ctx.lessonId)
    } else if (inst === 'institute') {
      if (ctx.instituteSubjectId) fd.append('institute_subject', ctx.instituteSubjectId)
      if (ctx.unitId) fd.append('institute_unit', ctx.unitId)
      if (ctx.lessonId) fd.append('institute_lesson', ctx.lessonId)
    }

    const resp = await api.post('/api/bank/media-assets/', fd, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
    const created = resp?.data?.data || resp?.data
    feedbackType.value = resp?.data?.deduplicated ? 'info' : 'success'
    feedbackMsg.value = resp?.data?.message || 'تمت إضافة الصورة للأرشيف بنجاح'

    uploadFile.value = null
    uploadForm.value = { title: '', tags: '', asset_type: 'image' }
    showUploadPanel.value = false
    await fetchAssets()

    if (insertAfterUpload.value && created?.id) {
      selectAsset(created)
    }
  } catch (err) {
    feedbackType.value = 'error'
    feedbackMsg.value = err?.response?.data?.message || 'فشل رفع الصورة للأرشيف'
  } finally {
    uploading.value = false
  }
}

const selectAsset = (asset) => {
  emit('select', asset)
  closeDialog()
}

const openPreview = (asset) => {
  previewAsset.value = asset
  previewOpen.value = true
}

const openEditMeta = (asset) => {
  editTarget.value = asset
  editForm.value = {
    title: asset.title || '',
    tags: asset.tags || '',
    description: asset.description || '',
  }
  editMetaOpen.value = true
}

async function saveEditMeta() {
  if (!editTarget.value) return
  savingEdit.value = true
  try {
    await api.patch(`/api/bank/media-assets/${editTarget.value.id}/`, editForm.value)
    editMetaOpen.value = false
    feedbackType.value = 'success'
    feedbackMsg.value = 'تم تحديث بيانات الصورة بنجاح'
    await fetchAssets()
  } catch {
    feedbackType.value = 'error'
    feedbackMsg.value = 'تعذر حفظ تعديلات الصورة'
  } finally {
    savingEdit.value = false
  }
}

const openReplaceDialog = (asset) => {
  replaceTarget.value = asset
  replaceFile.value = null
  replaceUpdateDrafts.value = true
  replaceOpen.value = true
}

async function submitReplace() {
  const f = getActualFile(replaceFile.value)
  if (!replaceTarget.value || !f) return
  replacing.value = true
  try {
    const fd = new FormData()
    fd.append('file', f)
    fd.append('update_drafts', replaceUpdateDrafts.value ? 'true' : 'false')
    const resp = await api.post(`/api/bank/media-assets/${replaceTarget.value.id}/replace/`, fd, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
    replaceOpen.value = false
    feedbackType.value = 'success'
    feedbackMsg.value = resp?.data?.message || 'تم استبدال الصورة بنجاح'
    await fetchAssets()
  } catch {
    feedbackType.value = 'error'
    feedbackMsg.value = 'تعذر استبدال الصورة'
  } finally {
    replacing.value = false
  }
}

async function confirmDelete(asset) {
  const warn = asset.usage_count > 0
    ? `هذه الصورة مستخدمة في (${asset.usage_count}) سؤال؛ سيتم إخفاؤها من الأرشيف (حذف ناعم آمن) مع إبقائها سليمة في الأسئلة المرتبطة. هل تريد المتابعة؟`
    : `هل أنت متأكد من حذف الصورة «${asset.title}» من الأرشيف؟`
  if (!window.confirm(warn)) return
  try {
    const resp = await api.delete(`/api/bank/media-assets/${asset.id}/`)
    feedbackType.value = 'success'
    feedbackMsg.value = resp?.data?.message || 'تم حذف الصورة من الأرشيف'
    await fetchAssets()
  } catch {
    feedbackType.value = 'error'
    feedbackMsg.value = 'تعذر حذف الصورة'
  }
}

const closeDialog = () => emit('update:modelValue', false)
</script>

<style scoped>
.upload-box {
  background: rgba(var(--v-theme-primary), 0.035);
  border-color: rgba(var(--v-theme-primary), 0.25) !important;
}

.border-dashed {
  border: 1.5px dashed rgba(var(--v-border-color), 0.35);
}

.asset-thumb-wrap {
  height: 155px;
  background: #f8fafc;
  display: flex;
  align-items: center;
  justify-content: center;
  overflow: hidden;
  border-bottom: 1px solid rgba(var(--v-border-color), 0.14);
}

.asset-thumb-img {
  max-width: 100%;
  max-height: 100%;
  object-fit: contain;
}
</style>
