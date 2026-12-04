<template>
  <!-- ═══ MODE A: TRUE / FALSE SECTION (Authentic 2-column: 5.03% + 94.97% = 185.2mm) ═══ -->
  <div v-if="mode === 'tf' && questions.length > 0" class="tf-section-wrapper" :dir="isEnglish ? 'ltr' : 'rtl'">
    <table v-if="bannerText" class="instruction-banner-table w-100">
      <tbody>
        <tr>
          <td class="instruction-banner-text" :class="isEnglish ? 'text-start' : ''">
            {{ bannerText }}
          </td>
          <td v-if="referenceCode" class="instruction-ref-code">{{ referenceCode }}</td>
        </tr>
      </tbody>
    </table>

    <table class="table-tf w-100" :dir="isEnglish ? 'ltr' : 'rtl'">
      <colgroup>
        <col :style="{ width: PAPER_SPECS.COL_PCT_INDEX }">
        <col style="width: auto;">
      </colgroup>
      <tbody>
        <tr v-for="q in questions" :key="`tf-${q.displayOrder}`" class="tf-row">
          <td class="q-index-cell font-mono">{{ q.displayOrder }}</td>

          <!-- Full-Image Ministerial TF Row (700px -> 185.2mm exact, no duplicate parens) -->
          <td v-if="q.renderMode === 'full_image_tf'" class="q-full-image-cell">
            <img
              :src="q.resolvedImage"
              alt="سؤال صح وخطأ"
              class="q-full-image"
              :style="getFullImgStyle(q.resolvedImage)"
              @load="handleImgLoad($event, q.resolvedImage)"
            />
          </td>

          <!-- Standard Text TF Row (with optional attached diagram) -->
          <td v-else class="q-text-cell" :class="isEnglish ? 'text-left' : ''">
            <div v-if="q.resolvedImage" class="q-inline-diagram-wrap">
              <span v-html="formatTfContent(q.content, isEnglish)"></span>
              <img
                :src="q.resolvedImage"
                alt="شكل توضيحي"
                class="q-inline-diagram-img"
                @load="handleImgLoad($event, q.resolvedImage)"
              />
            </div>
            <span v-else v-html="formatTfContent(q.content, isEnglish)"></span>
          </td>
        </tr>
      </tbody>
    </table>
  </div>

  <!-- ═══ MODE B: MCQ SECTION (Exact 700px Ministry 9-column proportions) ═══ -->
  <div v-else-if="mode === 'mcq' && questions.length > 0" class="mcq-section-wrapper" :dir="isEnglish ? 'ltr' : 'rtl'">
    <table v-if="bannerText" class="instruction-banner-table w-100">
      <tbody>
        <tr>
          <td class="instruction-banner-text" :class="isEnglish ? 'text-start' : ''">
            {{ bannerText }}
          </td>
          <td v-if="referenceCode" class="instruction-ref-code">{{ referenceCode }}</td>
        </tr>
      </tbody>
    </table>

    <table class="table-mcq-continuous w-100" :dir="isEnglish ? 'ltr' : 'rtl'">
      <colgroup>
        <col :style="{ width: PAPER_SPECS.COL_PCT_INDEX }">
        <col :style="{ width: PAPER_SPECS.COL_PCT_OPT_NUM }"><col :style="{ width: PAPER_SPECS.COL_PCT_OPT_TEXT }">
        <col :style="{ width: PAPER_SPECS.COL_PCT_OPT_NUM }"><col :style="{ width: PAPER_SPECS.COL_PCT_OPT_TEXT }">
        <col :style="{ width: PAPER_SPECS.COL_PCT_OPT_NUM }"><col :style="{ width: PAPER_SPECS.COL_PCT_OPT_TEXT }">
        <col :style="{ width: PAPER_SPECS.COL_PCT_OPT_NUM }"><col style="width: auto;">
      </colgroup>
      <tbody>
        <template v-for="(q, idx) in questions" :key="`mcq-${q.displayOrder}`">
          <!-- Optional Mid-MCQ Section Banner (e.g. English "B) Choose the best alternative : (2) points each") OR Shared Header -->
          <tr v-if="shouldShowMidBanner(q)" :data-mcq-idx="idx" class="q-mid-banner-row">
            <td :colspan="referenceCode ? 8 : 9" class="q-mid-banner-cell">
              {{ q.resolvedSectionHeader }}
            </td>
            <td v-if="referenceCode" class="q-mid-banner-ref">{{ referenceCode }}</td>
          </tr>
          <tr v-else-if="shouldShowCustomHeader(q)" :data-mcq-idx="idx" class="q-shared-header-row">
            <td colspan="9" class="q-shared-header-cell">
              {{ q.resolvedSectionHeader }}
            </td>
          </tr>

          <!-- Case 1: Full-Image Ministry MCQ Card (Q#-#-#-.PNG: stem + 1|2|3|4 baked into 700px image!) -->
          <tr v-if="q.renderMode === 'full_image_mcq'" :data-mcq-idx="idx" class="q-stem-row">
            <td class="q-num-cell font-mono">{{ q.displayOrder }}</td>
            <td colspan="8" class="q-full-image-cell">
              <img
                :src="q.resolvedImage"
                alt="سؤال اختيار من متعدد"
                class="q-full-image"
                :style="getFullImgStyle(q.resolvedImage)"
                @load="handleImgLoad($event, q.resolvedImage)"
              />
            </td>
          </tr>

          <!-- Case 2: Shared Map / Wide Reference Figure + Text Stem + 4-Column Options -->
          <template v-else-if="q.renderMode === 'shared_figure_mcq'">
            <tr :data-mcq-idx="idx" class="q-shared-figure-row">
              <td colspan="9" class="q-shared-figure-cell">
                <img
                  :src="q.resolvedImage"
                  alt="خريطة / شكل مرجعي"
                  class="q-shared-figure-img"
                  @load="handleImgLoad($event, q.resolvedImage)"
                />
              </td>
            </tr>
            <tr :data-mcq-idx="idx" class="q-stem-row">
              <td rowspan="2" class="q-num-cell font-mono">{{ q.displayOrder }}</td>
              <td colspan="8" class="q-stem-cell" :class="isEnglish ? 'text-left' : ''" v-html="formatQuestionContent(q.content, isEnglish)"></td>
            </tr>
            <tr :data-mcq-idx="idx" class="q-options-row">
              <template v-for="oIdx in 4" :key="oIdx">
                <td class="opt-num-cell font-mono">{{ oIdx }}</td>
                <td class="opt-text-cell" :class="isEnglish ? 'text-start' : ''">
                  <span
                    v-if="q.normalizedOptions[oIdx - 1]?.text"
                    :dir="isLtrText(q.normalizedOptions[oIdx - 1]?.text) ? 'ltr' : 'auto'"
                    class="opt-text-inner"
                    v-html="formatOptionContent(q.normalizedOptions[oIdx - 1]?.text, isEnglish)"
                  ></span>
                  <img
                    v-if="q.normalizedOptions[oIdx - 1]?.image"
                    :src="q.normalizedOptions[oIdx - 1].image"
                    alt="خيار"
                    class="opt-inline-img"
                    @load="handleImgLoad($event, q.normalizedOptions[oIdx - 1].image)"
                  />
                </td>
              </template>
            </tr>
          </template>

          <!-- Case 3: Standard Text MCQ (with optional compact attached diagram) + 4-Column Options -->
          <template v-else>
            <tr :data-mcq-idx="idx" class="q-stem-row">
              <td rowspan="2" class="q-num-cell font-mono">{{ q.displayOrder }}</td>
              <td colspan="8" class="q-stem-cell" :class="isEnglish ? 'text-left' : ''">
                <div v-if="q.resolvedImage" class="q-inline-diagram-wrap">
                  <span v-html="formatQuestionContent(q.content, isEnglish)"></span>
                  <img
                    :src="q.resolvedImage"
                    alt="رسم توضيحي للسؤال"
                    class="q-inline-diagram-img"
                    @load="handleImgLoad($event, q.resolvedImage)"
                  />
                </div>
                <span v-else v-html="formatQuestionContent(q.content, isEnglish)"></span>
              </td>
            </tr>
            <tr :data-mcq-idx="idx" class="q-options-row">
              <template v-for="oIdx in 4" :key="oIdx">
                <td class="opt-num-cell font-mono">{{ oIdx }}</td>
                <td class="opt-text-cell" :class="isEnglish ? 'text-start' : ''">
                  <span
                    v-if="q.normalizedOptions[oIdx - 1]?.text"
                    :dir="isLtrText(q.normalizedOptions[oIdx - 1]?.text) ? 'ltr' : 'auto'"
                    class="opt-text-inner"
                    v-html="formatOptionContent(q.normalizedOptions[oIdx - 1]?.text, isEnglish)"
                  ></span>
                  <img
                    v-if="q.normalizedOptions[oIdx - 1]?.image"
                    :src="q.normalizedOptions[oIdx - 1].image"
                    alt="خيار"
                    class="opt-inline-img"
                    @load="handleImgLoad($event, q.normalizedOptions[oIdx - 1].image)"
                  />
                </td>
              </template>
            </tr>
          </template>
        </template>
      </tbody>
    </table>
  </div>

  <!-- ═══ MODE C: STANDALONE ESSAY / MEMORIZATION / COMPOSITION SECTION ═══ -->
  <div v-else-if="mode === 'essay' && questions.length > 0" class="essay-section-wrapper" :dir="isEnglish ? 'ltr' : 'rtl'">
    <table v-if="bannerText" class="instruction-banner-table w-100">
      <tbody>
        <tr>
          <td class="instruction-banner-text" :class="isEnglish ? 'text-start' : ''">
            {{ bannerText }}
          </td>
          <td v-if="referenceCode" class="instruction-ref-code">{{ referenceCode }}</td>
        </tr>
      </tbody>
    </table>

    <table class="table-essay w-100" :dir="isEnglish ? 'ltr' : 'rtl'">
      <colgroup>
        <col :style="{ width: PAPER_SPECS.COL_PCT_INDEX }">
        <col style="width: auto;">
      </colgroup>
      <tbody>
        <tr v-for="q in questions" :key="`essay-${q.displayOrder}`" class="essay-row">
          <td class="q-num-cell font-mono">{{ q.displayOrder }}</td>

          <!-- Full-Image Memorization/Essay Prompt (e.g. Quran الحفظ 22.PNG) -->
          <td v-if="q.resolvedImage && !hasVisibleEssayText(q)" class="q-full-image-cell">
            <img
              :src="q.resolvedImage"
              alt="سؤال مقالي / حفظ"
              class="q-full-image"
              :style="getFullImgStyle(q.resolvedImage)"
              @load="handleImgLoad($event, q.resolvedImage)"
            />
          </td>

          <!-- Text Essay Prompt (with optional attached image) -->
          <td v-else class="essay-prompt-cell">
            <div v-if="q.content" v-html="formatQuestionContent(q.content)"></div>
            <img
              v-if="q.resolvedImage"
              :src="q.resolvedImage"
              alt="مرفق السؤال المقالي"
              class="q-full-image mt-1"
              :style="getFullImgStyle(q.resolvedImage)"
              @load="handleImgLoad($event, q.resolvedImage)"
            />
          </td>
        </tr>
      </tbody>
    </table>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import {
  PAPER_SPECS,
  type NormalizedPaperQuestion,
  formatTfContent,
  formatQuestionContent,
  formatOptionContent,
  isLtrText,
  stripHtmlTags,
} from './questionPaperEngine'

const props = defineProps<{
  mode: 'tf' | 'mcq' | 'essay'
  questions: NormalizedPaperQuestion[]
  bannerText?: string
  referenceCode?: string
  isEnglish: boolean
  imgScale?: number
  imageAspectMap?: Record<string, number>
  suppressHeaderText?: string
}>()

const emit = defineEmits<{
  (e: 'image-loaded', payload: { src: string; width: number; height: number }): void
}>()

const localAspectMap = ref<Record<string, number>>({})

function getFullImgStyle(src: string): Record<string, string> | undefined {
  const scale = props.imgScale ?? 1
  if (scale >= 0.999) return undefined
  const natRatio = props.imageAspectMap?.[src] ?? localAspectMap.value[src]
  if (!natRatio || natRatio <= 0) return undefined
  const adjustedRatio = Number((natRatio / scale).toFixed(4))
  return { aspectRatio: `${adjustedRatio} / 1` }
}

const GENERIC_MCQ_BANNER_RE = /^(اختر\s+الإجابة\s+الصحيحة|ظلل\s+في\s+ورقة\s+الإجابة)/
const MID_SECTION_BANNER_RE = /^([A-Z]\)\s*Choose|Part\s+(Two|Three|Four|2|3)|Section\s+[A-Z0-9]|ثانياً|ثالثاً|القسم\s+)/i

function shouldShowMidBanner(q: NormalizedPaperQuestion): boolean {
  const h = (q.resolvedSectionHeader || '').trim()
  if (!h) return false
  if (props.suppressHeaderText && h === props.suppressHeaderText.trim()) return false
  return MID_SECTION_BANNER_RE.test(h)
}

function shouldShowCustomHeader(q: NormalizedPaperQuestion): boolean {
  const h = (q.resolvedSectionHeader || '').trim()
  if (!h) return false
  if (props.suppressHeaderText && h === props.suppressHeaderText.trim()) return false
  // Do not repeat the standard Ministry section instruction bar inside individual question rows
  if (GENERIC_MCQ_BANNER_RE.test(h.replace(/^[.\s]+/, ''))) return false
  return true
}

function hasVisibleEssayText(q: NormalizedPaperQuestion): boolean {
  const plain = stripHtmlTags(q.content)
  if (!plain) return false
  // Ignore auto-generated placeholder label when an actual Ministry memorization image exists
  if (/^(سؤال\s+(الحفظ|مقالي|مصو[ّ]?ر)|الحفظ)/i.test(plain) && plain.length < 35 && q.resolvedImage) {
    return false
  }
  return true
}

function handleImgLoad(ev: Event, src: string) {
  const img = ev.target as HTMLImageElement | null
  if (img && img.naturalWidth > 0 && img.naturalHeight > 0) {
    const ratio = img.naturalWidth / img.naturalHeight
    if (Math.abs((localAspectMap.value[src] || 0) - ratio) > 0.002) {
      localAspectMap.value = { ...localAspectMap.value, [src]: ratio }
    }
    emit('image-loaded', { src, width: img.naturalWidth, height: img.naturalHeight })
  }
}
</script>
