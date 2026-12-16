<template>
  <div class="review-sheet-viewer-container d-flex flex-column h-100">
    <!-- ── شريط أدوات التحكم بالصورة الحقيقية الممسوحة (منظم وبمسافات مريحة) ── -->
    <div class="image-controls-bar d-flex align-center justify-space-between flex-wrap mb-2 px-3 py-2 bg-surface-variant-subtle rounded-xl border" style="gap: 10px;">
      <!-- تبديل نوع الصورة الممسوحة الحقيقية (المصححة بالدوائر vs المحاذاة vs الأصلية) -->
      <div class="d-flex align-center flex-wrap" style="gap: 8px;">
        <span class="text-caption font-weight-bold text-medium-emphasis d-inline-flex align-center" style="gap: 4px;">
          <v-icon size="16" color="primary">mdi-image-search-outline</v-icon>
          <span>العرض:</span>
        </span>
        <v-btn-toggle
          v-model="imageMode"
          mandatory
          density="compact"
          color="primary"
          rounded="lg"
          variant="outlined"
        >
          <v-btn value="annotated" size="x-small" class="font-weight-bold px-3">
            المصححة (AI)
          </v-btn>
          <v-btn value="aligned" size="x-small" class="font-weight-bold px-3">
            المُحاذاة
          </v-btn>
          <v-btn value="original" size="x-small" class="font-weight-bold px-3">
            الأصلية
          </v-btn>
        </v-btn-toggle>
      </div>

      <!-- أدوات التكبير والتدوير والتباين بمسافات واضحة -->
      <div class="d-flex align-center flex-wrap" style="gap: 6px;">
        <custom-btn
          type="show"
          :isIcon="true"
          label="تصغير"
          icon="mdi-magnify-minus-outline"
          variant="tonal"
          title="تصغير (-15%)"
          :disabled="imageZoom <= 0.4"
          :click="() => { zoomImage(-0.15) }"
        />
        <span class="px-2 py-1 rounded-lg border text-caption font-mono font-weight-bold text-primary bg-surface" style="min-width: 48px; text-align: center;">
          {{ Math.round(imageZoom * 100) }}%
        </span>
        <custom-btn
          type="show"
          :isIcon="true"
          label="تكبير"
          icon="mdi-magnify-plus-outline"
          variant="tonal"
          title="تكبير (+15%)"
          :disabled="imageZoom >= 3.0"
          :click="() => { zoomImage(0.15) }"
        />
        <custom-btn
          type="show"
          :isIcon="true"
          label="تدوير 90°"
          icon="mdi-rotate-right"
          variant="tonal"
          title="تدوير 90 درجة"
          :click="() => { rotateImage(90) }"
        />
        <custom-btn
          type="show"
          :isIcon="true"
          label="تباين عالٍ"
          :icon="isHighContrast ? 'mdi-contrast-circle' : 'mdi-contrast'"
          :color="isHighContrast ? 'primary' : undefined"
          variant="tonal"
          title="تعزيز تباين الرصاص الخافت"
          :click="() => { isHighContrast = !isHighContrast }"
        />
        <custom-btn
          type="show"
          :isIcon="true"
          label="إعادة ضبط"
          icon="mdi-restore"
          variant="tonal"
          title="إعادة ضبط الحجم والتدوير"
          :click="resetImageControls"
        />
        <v-btn
          v-if="sheetImageUrl"
          icon="mdi-open-in-new"
          size="x-small"
          variant="tonal"
          density="comfortable"
          rounded="lg"
          title="فتح الصورة بحجمها الكامل"
          :href="sheetImageUrl"
          target="_blank"
        />
      </div>
    </div>

    <!-- ── مساحة عرض الصورة الممسوحة الحقيقية ── -->
    <div
      class="image-viewport rounded-xl border bg-white position-relative overflow-auto d-flex align-center justify-center pa-2 flex-grow-1"
      style="min-height: 480px; max-height: calc(94vh - 230px); user-select: none;"
    >
      <!-- عرض صورة الماسح الضوئي الحقيقية للملف -->
      <img
        v-if="sheetImageUrl && !imageLoadError"
        :src="sheetImageUrl"
        :style="imageTransformStyle"
        alt="ورقة الإجابة الممسوحة الحقيقية"
        class="sheet-img transition-transform"
        @error="handleImageError"
      />

      <!-- حالة تنبيه حقيقية وصادقة عند تعذر وجود أو تحميل ملف الصورة الحقيقي (بدون أي رسم وهمي) -->
      <div v-else class="text-center pa-8 text-medium-emphasis">
        <v-avatar color="primary" variant="tonal" size="64" rounded="xl" class="mb-3">
          <v-icon size="32" color="primary">mdi-image-off-outline</v-icon>
        </v-avatar>
        <div class="font-weight-black text-body-1 mb-1 text-on-surface">
          تعذر تحميل الصورة الممسوحة الحقيقية لهذه الورقة
        </div>
        <p class="text-caption mb-3" style="max-width: 420px; margin: 0 auto;">
          لم يتم العثور على ملف الصورة الحقيقي على خادم المسح الضوئي لهذا التسليم. تأكد من إتمام حفظ ملف المسح الأصلي.
        </p>
        <div v-if="attemptedUrl" class="text-caption font-mono text-medium-emphasis mb-3 bg-surface pa-2 rounded border" style="max-width: 480px; margin: 0 auto; word-break: break-all;">
          المسار المطلوب: {{ attemptedUrl }}
        </div>
        <div class="d-flex align-center justify-center gap-2">
          <custom-btn
            type="show"
            label="إعادة محاولة التحميل"
            icon="mdi-refresh"
            color="primary"
            variant="tonal"
            :click="retryLoadImage"
          />
          <v-chip size="small" variant="tonal" color="indigo" class="font-weight-bold">
            معرف التسليم: #{{ activeReviewSheet?.submission || activeReviewSheet?.id }}
          </v-chip>
        </div>
      </div>
    </div>

    <!-- شريط السؤال المحدد أزيل لتبسيط الواجهة ومنع التكرار مع الجدول -->
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch } from 'vue'
import { resolveSheetImageUrl, getStatusChip } from './reviewUtils'

const props = defineProps<{
  activeReviewSheet: any
  selectedQuestion: any
}>()

const imageMode = ref<'annotated' | 'aligned' | 'original'>('annotated')
const imageZoom = ref<number>(1.0)
const imageRotation = ref<number>(0)
const isHighContrast = ref<boolean>(false)
const imageLoadError = ref<boolean>(false)
const attemptedUrl = ref<string>('')

const sheetImageUrl = computed(() => {
  if (!props.activeReviewSheet) return ''
  return resolveSheetImageUrl(props.activeReviewSheet, imageMode.value)
})

watch(
  () => sheetImageUrl.value,
  (newUrl) => {
    imageLoadError.value = false
    attemptedUrl.value = newUrl
  },
  { immediate: true }
)

function handleImageError() {
  imageLoadError.value = true
}

function retryLoadImage() {
  imageLoadError.value = false
  // Force re-evaluation by toggling imageMode temporarily if needed
  const curr = imageMode.value
  imageMode.value = curr === 'aligned' ? 'original' : 'aligned'
  setTimeout(() => {
    imageMode.value = curr
  }, 100)
}

function zoomImage(delta: number) {
  imageZoom.value = Math.min(Math.max(0.4, Number((imageZoom.value + delta).toFixed(2))), 3.5)
}

function rotateImage(delta: number = 90) {
  imageRotation.value = (imageRotation.value + delta + 360) % 360
}

function resetImageControls() {
  imageZoom.value = 1.0
  imageRotation.value = 0
}

const imageTransformStyle = computed(() => {
  const filters: string[] = []
  if (isHighContrast.value) {
    filters.push('contrast(180%) brightness(95%) grayscale(100%)')
  }
  return {
    transform: `scale(${imageZoom.value}) rotate(${imageRotation.value}deg)`,
    transformOrigin: 'top center',
    filter: filters.length ? filters.join(' ') : 'none',
    maxWidth: '100%',
    transition: 'transform 0.2s ease-out, filter 0.2s ease-out',
    display: 'block',
    margin: '0 auto',
    boxShadow: '0 4px 16px rgba(0,0,0,0.08)'
  }
})

const statusChipColor = computed(() => {
  if (!props.selectedQuestion) return 'grey'
  return getStatusChip(props.selectedQuestion).color
})

const statusChipIcon = computed(() => {
  if (!props.selectedQuestion) return 'mdi-circle-outline'
  return getStatusChip(props.selectedQuestion).icon
})
</script>

<style scoped>
.review-sheet-viewer-container {
  min-width: 0;
}
.image-viewport {
  background-color: #fafbfc;
}
.sheet-img {
  object-fit: contain;
  cursor: grab;
}
.sheet-img:active {
  cursor: grabbing;
}
.question-spotlight-bar {
  border-color: rgba(var(--v-border-color), 0.12) !important;
}

.center-count-badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  background: rgba(var(--v-theme-surface-variant), 0.35);
  border: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
  border-radius: 6px !important;
  font-size: 0.74rem;
  line-height: 1.2;
}

.unified-badge-primary {
  background: rgba(var(--v-theme-primary), 0.1) !important;
  color: rgb(var(--v-theme-primary)) !important;
  border: 1px solid rgba(var(--v-theme-primary), 0.25) !important;
}

.unified-badge-warning {
  background: rgba(245, 158, 11, 0.12) !important;
  color: #b45309 !important;
  border: 1px solid rgba(245, 158, 11, 0.25) !important;
}

.unified-badge-error {
  background: rgba(239, 68, 68, 0.12) !important;
  color: #dc2626 !important;
  border: 1px solid rgba(239, 68, 68, 0.25) !important;
}

.unified-badge-secondary {
  background: rgba(var(--v-theme-secondary), 0.12) !important;
  color: rgb(var(--v-theme-secondary)) !important;
  border: 1px solid rgba(var(--v-theme-secondary), 0.25) !important;
}

.unified-badge-grey {
  background: rgba(148, 163, 184, 0.14) !important;
  color: #64748b !important;
  border: 1px solid rgba(148, 163, 184, 0.28) !important;
}
</style>
