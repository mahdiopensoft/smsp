<template>
  <div
    ref="paperRootRef"
    class="yemeni-official-question-paper bg-white text-black"
    :class="[
      isA3Landscape ? 'a3-spread-mode' : 'a4-portrait-mode',
      `density-${activeDensity}`,
    ]"
    :style="{ '--paper-img-scale': String(autoImgScale) }"
    :dir="isEnglish ? 'ltr' : 'rtl'"
  >
    <!-- ── Print Action & Options Toolbar (Hidden during printing) ────────── -->
    <div v-if="!hideToolbar" class="d-print-none action-bar px-4 py-2 mb-3 rounded-lg border bg-grey-lighten-4 d-flex align-center justify-space-between flex-wrap gap-2">
      <div class="d-flex align-center gap-2">
        <v-avatar color="primary" variant="tonal" size="32" rounded="lg">
          <v-icon size="18">mdi-newspaper-variant-outline</v-icon>
        </v-avatar>
        <span class="text-subtitle-2 font-weight-black">
          ورقة الأسئلة الرسمية المعتمدة — وزارة التربية والتعليم
          <v-chip size="x-small" color="primary" variant="flat" class="ms-2 font-weight-bold">
            {{ isEnglish ? 'Exam in English' : 'نموذج وزاري مطابق بالملي' }}
          </v-chip>
          <v-chip v-if="autoImgScale < 0.99" size="x-small" color="teal" variant="tonal" class="ms-1 font-weight-bold">
            ملاءمة الصور: {{ Math.round(autoImgScale * 100) }}%
          </v-chip>
        </span>
      </div>

      <div class="d-flex align-center gap-2 flex-wrap">
        <v-btn-toggle
          v-model="paperSizeSetting"
          mandatory
          density="compact"
          color="primary"
          variant="outlined"
          rounded="lg"
        >
          <v-btn value="a3" size="small" class="font-weight-bold" prepend-icon="mdi-book-open-page-variant-outline">
            A3 وزاري (عمودان)
          </v-btn>
          <v-btn value="a4" size="small" class="font-weight-bold" prepend-icon="mdi-file-outline">
            A4 (صفحتان)
          </v-btn>
        </v-btn-toggle>

        <custom-btn
          type="show"
          label="طباعة الورقة الرسمية"
          icon="mdi-printer"
          color="primary"
          variant="flat"
          class="font-weight-bold px-4"
          :click="printOfficialPaper"
        />
      </div>
    </div>

    <!-- ── Optional Developer Diagnostics Bar (Hidden during printing) ── -->
    <div v-if="showDiagnostics" class="developer-diagnostics-card d-print-none mb-3 pa-3 rounded-lg border bg-white elevation-1">
      <div class="d-flex align-center justify-space-between flex-wrap gap-2 mb-2">
        <div class="d-flex align-center gap-2">
          <v-icon :color="missingFieldsCount === 0 ? 'success' : 'warning'" size="22">
            {{ missingFieldsCount === 0 ? 'mdi-check-decagram' : 'mdi-alert-circle-outline' }}
          </v-icon>
          <div>
            <div class="text-subtitle-2 font-weight-black">فحص اكتمال بيانات ورقة الأسئلة</div>
            <div class="text-caption text-medium-emphasis">
              {{ missingFieldsCount === 0 ? 'جميع البيانات الامتحانية مكتملة' : `يوجد (${missingFieldsCount}) حقول غير محددة في بيانات الاختبار` }}
            </div>
          </div>
        </div>
        <v-chip :color="missingFieldsCount === 0 ? 'success' : 'error'" variant="flat" size="small" class="font-weight-bold">
          {{ 15 - missingFieldsCount }} / 15 مكتمل
        </v-chip>
      </div>
      <div class="d-flex flex-wrap gap-1">
        <v-chip
          v-for="f in examFieldsReadiness"
          :key="f.key"
          size="x-small"
          :color="f.isAvailable ? 'success' : 'error'"
          :variant="f.isAvailable ? 'tonal' : 'flat'"
          class="font-weight-medium font-mono"
        >
          <v-icon start size="12">{{ f.isAvailable ? 'mdi-check' : 'mdi-close' }}</v-icon>
          {{ f.label }}: {{ f.isAvailable ? f.value : `ناقص [${f.key}]` }}
        </v-chip>
      </div>
    </div>

    <!-- ════════════════════════════════════════════════════════════════════════════ -->
    <!-- ── OFFSCREEN MILLIMETER MEASUREMENT SANDBOX (Removed automatically on print) -->
    <!-- ════════════════════════════════════════════════════════════════════════════ -->
    <div ref="measureSandboxRef" class="measure-sandbox-hidden d-print-none" aria-hidden="true">
      <div ref="mmRulerRef" style="height: 100mm; width: 1px;"></div>
      <div class="sheet-column measure-column-probe" :class="`density-${activeDensity}`">
        <div ref="measureTopRef">
          <QuestionPaperHeader
            :is-english="isEnglish"
            :governorate="displayGovernorate"
            :directorate="displayDirectorate"
            :center-name="displayCenterName"
            :center-code="displayCenterCode"
            :time-line1="displayTimeLine1"
            :time-line2="displayTimeLine2"
            :day-name="displayDayName"
            :stage-line1="displayStageLine1"
            :stage-line2="displayStageLine2"
            :subject-name="displaySubject"
            :envelope-no="displayEnvelopeNo"
            :student-name="displayStudentName"
            :seat-number="displaySeatNumber"
            :secret-number="displaySecretNumber"
            :student-photo="displayStudentPhoto"
            :model-code="String(modelCode || '')"
            :qr-data-url="qrDataUrl"
            :header-photo-style="headerPhotoStyle"
            :show-student-bar="showStudentBar"
            :calculator-policy="effectiveCalculatorPolicy"
          />

          <div v-for="(cUrl, cIdx) in resolvedConstantsImages" :key="`m-const-${cIdx}`" class="constants-banner-box">
            <img :src="cUrl" alt="ثوابت" class="constants-banner-img" @load="scheduleMeasure" />
          </div>

          <QuestionPaperQuestionRows
            mode="tf"
            :questions="tfQuestions"
            :banner-text="tfInstructionText"
            :reference-code="effectiveReferenceCode"
            :is-english="isEnglish"
            :img-scale="autoImgScale"
            :image-aspect-map="imageAspectMap"
            @image-loaded="onQuestionImageLoaded"
          />

          <div v-if="effectiveReadingPassage" class="reading-passage-box">
            <table class="instruction-banner-table w-100">
              <tbody>
                <tr>
                  <td class="instruction-banner-text" :class="isEnglish ? 'text-start' : ''">{{ readingPassageHeader }}</td>
                  <td v-if="effectiveReferenceCode" class="instruction-ref-code">{{ effectiveReferenceCode }}</td>
                </tr>
              </tbody>
            </table>
            <div class="passage-text-content">{{ effectiveReadingPassage }}</div>
          </div>

          <table v-if="mcqQuestions.length > 0 && !effectiveReadingPassage" class="instruction-banner-table w-100">
            <tbody>
              <tr>
                <td class="instruction-banner-text" :class="isEnglish ? 'text-start' : ''">{{ mcqInstructionText }}</td>
                <td v-if="effectiveReferenceCode" class="instruction-ref-code">{{ effectiveReferenceCode }}</td>
              </tr>
            </tbody>
          </table>
        </div>

        <div ref="measureMcqHostRef">
          <QuestionPaperQuestionRows
            mode="mcq"
            :questions="mcqQuestions"
            :reference-code="effectiveReferenceCode"
            :suppress-header-text="autoExtractedPassageRaw"
            :is-english="isEnglish"
            :img-scale="autoImgScale"
            :image-aspect-map="imageAspectMap"
            @image-loaded="onQuestionImageLoaded"
          />
        </div>

        <div ref="measureBottomRef">
          <QuestionPaperQuestionRows
            mode="essay"
            :questions="essayQuestions"
            :banner-text="essayInstructionText"
            :reference-code="effectiveReferenceCode"
            :is-english="isEnglish"
            :img-scale="autoImgScale"
            :image-aspect-map="imageAspectMap"
            @image-loaded="onQuestionImageLoaded"
          />
        </div>
      </div>
    </div>

    <!-- ════════════════════════════════════════════════════════════ -->
    <!-- ── MODE 1: A3 SPREAD MODE (SINGLE SHEET - 2 A4 COLUMNS) ── -->
    <!-- ════════════════════════════════════════════════════════════ -->
    <div v-if="isA3Landscape" class="exam-sheet-frame" :class="hasSecondPage ? 'columns-two' : 'columns-one'">
      <!-- COLUMN 1 (RIGHT): HEADER + CONSTANTS + TF + MCQ PART 1 -->
      <div ref="col1BoxRef" class="sheet-column column-right">
        <!-- Authentic Huge HORIZONTAL Serif Halftone Watermark strictly BELOW the Header (3 stamps) -->
        <div v-if="showWatermark && effectiveWatermarkText" class="paper-watermark-layer" aria-hidden="true">
          <span
            v-for="n in 3"
            :key="`wm1-${n}`"
            class="paper-watermark-item"
            :class="{ 'wm-long': effectiveWatermarkText.length > 6 }"
          >{{ effectiveWatermarkText }}</span>
        </div>

        <div ref="col1FgRef" class="sheet-foreground">
          <QuestionPaperHeader
            :is-english="isEnglish"
            :governorate="displayGovernorate"
            :directorate="displayDirectorate"
            :center-name="displayCenterName"
            :center-code="displayCenterCode"
            :time-line1="displayTimeLine1"
            :time-line2="displayTimeLine2"
            :day-name="displayDayName"
            :stage-line1="displayStageLine1"
            :stage-line2="displayStageLine2"
            :subject-name="displaySubject"
            :envelope-no="displayEnvelopeNo"
            :student-name="displayStudentName"
            :seat-number="displaySeatNumber"
            :secret-number="displaySecretNumber"
            :student-photo="displayStudentPhoto"
            :model-code="String(modelCode || '')"
            :qr-data-url="qrDataUrl"
            :header-photo-style="headerPhotoStyle"
            :show-student-bar="showStudentBar"
            :calculator-policy="effectiveCalculatorPolicy"
          />

          <div v-for="(cUrl, cIdx) in resolvedConstantsImages" :key="`a3-const-${cIdx}`" class="constants-banner-box">
            <img :src="cUrl" alt="ثوابت عامة" class="constants-banner-img" />
          </div>

          <QuestionPaperQuestionRows
            mode="tf"
            :questions="tfQuestions"
            :banner-text="tfInstructionText"
            :reference-code="effectiveReferenceCode"
            :is-english="isEnglish"
            :img-scale="autoImgScale"
            :image-aspect-map="imageAspectMap"
            @image-loaded="onQuestionImageLoaded"
          />

          <div v-if="effectiveReadingPassage" class="reading-passage-box">
            <table class="instruction-banner-table w-100">
              <tbody>
                <tr>
                  <td class="instruction-banner-text" :class="isEnglish ? 'text-start' : ''">{{ readingPassageHeader }}</td>
                  <td v-if="effectiveReferenceCode" class="instruction-ref-code">{{ effectiveReferenceCode }}</td>
                </tr>
              </tbody>
            </table>
            <div class="passage-text-content">{{ effectiveReadingPassage }}</div>
          </div>

          <QuestionPaperQuestionRows
            mode="mcq"
            :questions="col1McqQuestions"
            :banner-text="effectiveReadingPassage ? '' : mcqInstructionText"
            :reference-code="effectiveReferenceCode"
            :suppress-header-text="autoExtractedPassageRaw"
            :is-english="isEnglish"
            :img-scale="autoImgScale"
            :image-aspect-map="imageAspectMap"
            @image-loaded="onQuestionImageLoaded"
          />

          <template v-if="!hasSecondPage">
            <QuestionPaperQuestionRows
              mode="essay"
              :questions="essayQuestions"
              :banner-text="essayInstructionText"
              :reference-code="effectiveReferenceCode"
              :is-english="isEnglish"
              :img-scale="autoImgScale"
            :image-aspect-map="imageAspectMap"
            @image-loaded="onQuestionImageLoaded"
            />
          </template>

          <div v-if="normalizedAllQuestions.length === 0" class="no-questions-placeholder text-center py-8 px-4 my-4 rounded-lg bg-grey-lighten-4" style="border: 2px dashed #9e9e9e;">
            <v-icon color="warning" size="36" class="mb-2">mdi-alert-circle-outline</v-icon>
            <div class="text-subtitle-2 font-weight-bold text-grey-darken-3">
              لا توجد أسئلة مسجلة للنموذج ({{ modelCode || 'M01' }}) في هذا الاختبار
            </div>
          </div>
        </div>
      </div>

      <!-- COLUMN 2 (LEFT): MCQ PART 2 + ESSAY (Strict equal 282mm frame!) -->
      <div v-if="hasSecondPage" class="sheet-column column-left">
        <!-- Authentic Huge HORIZONTAL Serif Halftone Watermark across Page 2 (3 stamps) -->
        <div v-if="showWatermark && effectiveWatermarkText" class="paper-watermark-layer watermark-page-2" aria-hidden="true">
          <span
            v-for="n in 3"
            :key="`wm2-${n}`"
            class="paper-watermark-item"
            :class="{ 'wm-long': effectiveWatermarkText.length > 6 }"
          >{{ effectiveWatermarkText }}</span>
        </div>

        <div class="sheet-foreground">
          <QuestionPaperQuestionRows
            mode="mcq"
            :questions="col2McqQuestions"
            :reference-code="effectiveReferenceCode"
            :suppress-header-text="autoExtractedPassageRaw"
            :is-english="isEnglish"
            :img-scale="autoImgScale"
            :image-aspect-map="imageAspectMap"
            @image-loaded="onQuestionImageLoaded"
          />

          <QuestionPaperQuestionRows
            mode="essay"
            :questions="essayQuestions"
            :banner-text="essayInstructionText"
            :reference-code="effectiveReferenceCode"
            :is-english="isEnglish"
            :img-scale="autoImgScale"
            :image-aspect-map="imageAspectMap"
            @image-loaded="onQuestionImageLoaded"
          />
        </div>
      </div>
    </div>

    <!-- ════════════════════════════════════════════════════════════ -->
    <!-- ── MODE 2: A4 PORTRAIT MODE (TWO SEPARATE A4 PAGES) ────── -->
    <!-- ════════════════════════════════════════════════════════════ -->
    <div v-else class="a4-pages-wrapper">
      <!-- PAGE 1 (A4) -->
      <div class="a4-sheet-page sheet-page-1">
        <div ref="col1BoxRef" class="page-content-wrapper">
          <div v-if="showWatermark && effectiveWatermarkText" class="paper-watermark-layer" aria-hidden="true">
            <span
              v-for="n in 3"
              :key="`wma1-${n}`"
              class="paper-watermark-item"
              :class="{ 'wm-long': effectiveWatermarkText.length > 6 }"
            >{{ effectiveWatermarkText }}</span>
          </div>

          <div ref="col1FgRef" class="sheet-foreground">
            <QuestionPaperHeader
              :is-english="isEnglish"
              :governorate="displayGovernorate"
              :directorate="displayDirectorate"
              :center-name="displayCenterName"
              :center-code="displayCenterCode"
              :time-line1="displayTimeLine1"
              :time-line2="displayTimeLine2"
              :day-name="displayDayName"
              :stage-line1="displayStageLine1"
              :stage-line2="displayStageLine2"
              :subject-name="displaySubject"
              :envelope-no="displayEnvelopeNo"
              :student-name="displayStudentName"
              :seat-number="displaySeatNumber"
              :secret-number="displaySecretNumber"
              :student-photo="displayStudentPhoto"
              :model-code="String(modelCode || '')"
              :qr-data-url="qrDataUrl"
              :header-photo-style="headerPhotoStyle"
              :show-student-bar="showStudentBar"
              :calculator-policy="effectiveCalculatorPolicy"
            />

            <div v-for="(cUrl, cIdx) in resolvedConstantsImages" :key="`a4-const-${cIdx}`" class="constants-banner-box">
              <img :src="cUrl" alt="ثوابت عامة" class="constants-banner-img" />
            </div>

            <QuestionPaperQuestionRows
              mode="tf"
              :questions="tfQuestions"
              :banner-text="tfInstructionText"
              :reference-code="effectiveReferenceCode"
              :is-english="isEnglish"
              :img-scale="autoImgScale"
            :image-aspect-map="imageAspectMap"
            @image-loaded="onQuestionImageLoaded"
            />

            <div v-if="effectiveReadingPassage" class="reading-passage-box">
              <table class="instruction-banner-table w-100">
                <tbody>
                  <tr>
                    <td class="instruction-banner-text" :class="isEnglish ? 'text-start' : ''">{{ readingPassageHeader }}</td>
                    <td v-if="effectiveReferenceCode" class="instruction-ref-code">{{ effectiveReferenceCode }}</td>
                  </tr>
                </tbody>
              </table>
              <div class="passage-text-content">{{ effectiveReadingPassage }}</div>
            </div>

            <QuestionPaperQuestionRows
              mode="mcq"
              :questions="col1McqQuestions"
              :banner-text="effectiveReadingPassage ? '' : mcqInstructionText"
              :reference-code="effectiveReferenceCode"
              :suppress-header-text="autoExtractedPassageRaw"
              :is-english="isEnglish"
              :img-scale="autoImgScale"
            :image-aspect-map="imageAspectMap"
            @image-loaded="onQuestionImageLoaded"
            />

            <template v-if="!hasSecondPage">
              <QuestionPaperQuestionRows
                mode="essay"
                :questions="essayQuestions"
                :banner-text="essayInstructionText"
                :reference-code="effectiveReferenceCode"
                :is-english="isEnglish"
                :img-scale="autoImgScale"
            :image-aspect-map="imageAspectMap"
            @image-loaded="onQuestionImageLoaded"
              />
            </template>

            <div v-if="normalizedAllQuestions.length === 0" class="no-questions-placeholder text-center py-8 px-4 my-4 rounded-lg bg-grey-lighten-4" style="border: 2px dashed #9e9e9e;">
              <v-icon color="warning" size="36" class="mb-2">mdi-alert-circle-outline</v-icon>
              <div class="text-subtitle-2 font-weight-bold text-grey-darken-3">
                لا توجد أسئلة مسجلة للنموذج ({{ modelCode || 'M01' }}) في هذا الاختبار
              </div>
            </div>
          </div>
        </div>

        <div class="a4-page-footer d-print-none d-flex justify-space-between align-center font-weight-bold pt-2 mt-2 border-t">
          <span>{{ isEnglish ? 'English' : examSubject }} • {{ isEnglish ? 'Form' : 'النموذج' }} ({{ modelCode || 'M01' }})</span>
          <span>{{ hasSecondPage ? (isEnglish ? 'Page 1 of 2' : 'الصفحة 1 من 2') : (isEnglish ? 'Page 1 of 1' : 'الصفحة 1 من 1') }}</span>
        </div>
      </div>

      <!-- PAGE 2 (A4) -->
      <div v-if="hasSecondPage" class="a4-sheet-page sheet-page-2 mt-4">
        <div class="page-content-wrapper">
          <div v-if="showWatermark && effectiveWatermarkText" class="paper-watermark-layer watermark-page-2" aria-hidden="true">
            <span
              v-for="n in 3"
              :key="`wma2-${n}`"
              class="paper-watermark-item"
              :class="{ 'wm-long': effectiveWatermarkText.length > 6 }"
            >{{ effectiveWatermarkText }}</span>
          </div>

          <div class="sheet-foreground">
            <QuestionPaperQuestionRows
              mode="mcq"
              :questions="col2McqQuestions"
              :reference-code="effectiveReferenceCode"
              :suppress-header-text="autoExtractedPassageRaw"
              :is-english="isEnglish"
              :img-scale="autoImgScale"
            :image-aspect-map="imageAspectMap"
            @image-loaded="onQuestionImageLoaded"
            />

            <QuestionPaperQuestionRows
              mode="essay"
              :questions="essayQuestions"
              :banner-text="essayInstructionText"
              :reference-code="effectiveReferenceCode"
              :is-english="isEnglish"
              :img-scale="autoImgScale"
            :image-aspect-map="imageAspectMap"
            @image-loaded="onQuestionImageLoaded"
            />
          </div>
        </div>

        <div class="a4-page-footer d-print-none d-flex justify-space-between align-center font-weight-bold pt-2 mt-2 border-t">
          <span>{{ isEnglish ? 'English' : examSubject }} • {{ isEnglish ? 'Form' : 'النموذج' }} ({{ modelCode || 'M01' }})</span>
          <span>{{ isEnglish ? 'Page 2 of 2' : 'الصفحة 2 من 2' }}</span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch, onMounted, onBeforeUnmount, nextTick } from 'vue'
import { printOfficialQuestionPaper } from '@/pages/OMRSystem/utils/omrPrint'
import {
  exportOfficialQuestionPaperImage,
  exportOfficialQuestionPaperPdf,
} from './questionPaperExporter'
import QuestionPaperHeader from './QuestionPaperHeader.vue'
import QuestionPaperQuestionRows from './QuestionPaperQuestionRows.vue'
import { buildOfficialQuestionPaperSharedCss } from './questionPaperPrintStyles'
import {
  PAPER_SPECS,
  type PaperDensity,
  type PaperQuestionInput,
  classifyPaperQuestion,
  resolvePaperMediaUrl,
  buildEssayHeaderTitle,
  generateHeaderQrDataUrl,
  computeAutoFitSplit,
} from './questionPaperEngine'

const SHARED_STYLE_ID = 'yemeni-official-question-paper-shared-css'

function ensureSharedPaperStylesInjected() {
  if (typeof document === 'undefined') return
  let el = document.getElementById(SHARED_STYLE_ID) as HTMLStyleElement | null
  const css = buildOfficialQuestionPaperSharedCss()
  if (!el) {
    el = document.createElement('style')
    el.id = SHARED_STYLE_ID
    el.textContent = css
    document.head.appendChild(el)
  } else if (el.textContent !== css) {
    el.textContent = css
  }
}

const paperRootRef = ref<HTMLElement | null>(null)
const measureSandboxRef = ref<HTMLElement | null>(null)
const mmRulerRef = ref<HTMLElement | null>(null)
const measureTopRef = ref<HTMLElement | null>(null)
const measureMcqHostRef = ref<HTMLElement | null>(null)
const measureBottomRef = ref<HTMLElement | null>(null)
const col1BoxRef = ref<HTMLElement | null>(null)
const col1FgRef = ref<HTMLElement | null>(null)
let lastMeasuredMcqHeights: number[] = []
let closedLoopPassCount = 0

const props = withDefaults(
  defineProps<{
    examTitle?: string
    examSubject?: string
    stageTitle?: string
    examYear?: string
    governorate?: string
    directorate?: string
    centerName?: string
    centerCode?: string | number
    examTime?: string
    dayName?: string
    examDate?: string
    envelopeNo?: string | number
    studentName?: string
    seatNumber?: string | number
    secretNumber?: string | number
    modelCode?: string | number
    referenceCode?: string
    studentPhoto?: string
    tfMark?: number
    mcqMark?: number
    totalScore?: number
    readingPassage?: string
    isBlankMode?: boolean
    showDiagnostics?: boolean
    hideToolbar?: boolean
    allowCalculator?: boolean | null
    calculatorPolicy?: 'auto' | 'none' | 'allowed' | 'prohibited'
    showStudentBar?: boolean
    showWatermark?: boolean
    watermarkText?: string
    constantsImages?: Array<string | { image: string; file_name?: string; role?: string }>
    densityOverride?: PaperDensity | 'auto'
    questions?: PaperQuestionInput[]
    defaultLayout?: 'a3' | 'a4' | 'auto'
    headerPhotoStyle?: 'official_print' | 'center_stamp'
  }>(),
  {
    examTitle: '',
    examSubject: '',
    stageTitle: '',
    examYear: '',
    governorate: '',
    directorate: '',
    centerName: '',
    centerCode: '',
    examTime: '',
    dayName: '',
    examDate: '',
    envelopeNo: '',
    studentName: '',
    seatNumber: '',
    secretNumber: '',
    modelCode: 'M01',
    referenceCode: '',
    studentPhoto: '',
    headerPhotoStyle: 'official_print',
    tfMark: 1,
    mcqMark: 2,
    totalScore: 80,
    readingPassage: '',
    isBlankMode: false,
    showDiagnostics: false,
    hideToolbar: false,
    allowCalculator: null,
    calculatorPolicy: 'auto',
    showStudentBar: true,
    showWatermark: true,
    watermarkText: '',
    constantsImages: () => [],
    densityOverride: 'auto',
    questions: () => [],
    defaultLayout: 'a3',
  }
)

const paperSizeSetting = ref<'a3' | 'a4'>('a3')
const qrDataUrl = ref<string>('')
const imageAspectMap = ref<Record<string, number>>({})
const autoDensity = ref<PaperDensity>('normal')
const autoImgScale = ref<number>(1)
const measuredSplitIndex = ref<number | null>(null)
let measureTimer: number | null = null
let refinePassCount = 0

watch(
  () => [props.defaultLayout, (props.questions || []).length],
  () => {
    if (props.defaultLayout === 'a4') {
      paperSizeSetting.value = 'a4'
    } else if (props.defaultLayout === 'a3') {
      paperSizeSetting.value = 'a3'
    } else {
      paperSizeSetting.value = (props.questions || []).length > 18 ? 'a3' : 'a4'
    }
  },
  { immediate: true }
)

const isA3Landscape = computed(() => paperSizeSetting.value === 'a3')
const activeDensity = computed<PaperDensity>(() =>
  props.densityOverride && props.densityOverride !== 'auto' ? props.densityOverride : autoDensity.value
)

const isEnglish = computed(() => {
  const subj = (props.examSubject || '').trim().toLowerCase()
  if (subj.includes('english') || subj.includes('انجليز') || subj.includes('إنجليز')) return true
  const qs = props.questions || []
  if (qs.length > 0) {
    let latinCount = 0
    let arabicCount = 0
    for (const q of qs) {
      const text = (q.content || '') + ' ' + (q.options || []).map((o: any) => (typeof o === 'object' ? (o?.text || '') : String(o || ''))).join(' ')
      latinCount += (text.match(/[a-zA-Z]/g) || []).length
      arabicCount += (text.match(/[\u0600-\u06FF]/g) || []).length
    }
    if (latinCount > 50 && arabicCount < 15) return true
  }
  return false
})

// ── Metadata Display Getters ─────────────────────────────────────────────────
const displayGovernorate = computed(() => props.governorate?.trim() || '')
const displayDirectorate = computed(() => props.directorate?.trim() || '')
const displayCenterName = computed(() => props.centerName?.trim() || '')
const displayCenterCode = computed(() => (props.centerCode !== undefined && props.centerCode !== null && String(props.centerCode).trim() !== '') ? String(props.centerCode).trim() : '')
const displaySubject = computed(() => props.examSubject?.trim() || '')
const displayEnvelopeNo = computed(() => (props.envelopeNo !== undefined && props.envelopeNo !== null && String(props.envelopeNo).trim() !== '') ? String(props.envelopeNo).trim() : '')
const displayDayName = computed(() => props.dayName?.trim() || '')

const displayTimeLine1 = computed(() => {
  if (props.examTime?.trim()) {
    const t = props.examTime.trim()
    if (t.includes('وحتى')) return t.split('وحتى')[0].trim() + (isEnglish.value ? ' to' : ' وحتى')
    return t
  }
  return ''
})

const displayTimeLine2 = computed(() => {
  const t = props.examTime?.trim() || ''
  const d = props.examDate?.trim() || ''
  if (t.includes('وحتى')) {
    const afterUntil = t.split('وحتى')[1].trim()
    return d ? `${afterUntil} - ${d}` : afterUntil
  }
  return d
})

const displayStageLine1 = computed(() => {
  const st = props.stageTitle?.trim() || props.examTitle?.trim() || ''
  const yr = props.examYear?.trim() || ''
  if (!st && !yr) return ''
  if (!st) return yr ? `للعام الدراسي ${yr}` : ''
  if (st.includes('للعام') || st.includes('144') || st.includes('202')) return st
  const hijriMatch = yr.match(/(\d{4}\s*هـ?)/)
  const hijriStr = hijriMatch ? hijriMatch[1].replace('ه', '') + 'هـ' : ''
  if (hijriStr) {
    return `${st} للعام الدراسي ${hijriStr}`
  }
  return st
})

const displayStageLine2 = computed(() => {
  const yr = props.examYear?.trim() || ''
  if (!yr) return ''
  const gregMatch = yr.match(/(\d{4}\s*[-/]\s*\d{4}\s*م?)/)
  if (gregMatch) {
    let g = gregMatch[1].trim()
    if (!g.endsWith('م')) g += 'م'
    if (!g.startsWith('-')) g = '-' + g
    return g
  }
  if (yr.includes('م') || yr.includes('-')) return yr
  return ''
})

const isBlankMode = computed(() => props.isBlankMode || props.studentName === '__BLANK__' || !props.studentName)
const displayStudentName = computed(() => isBlankMode.value ? '' : (props.studentName?.trim() || ''))
const displaySeatNumber = computed(() => isBlankMode.value ? '' : ((props.seatNumber !== undefined && props.seatNumber !== null && String(props.seatNumber).trim() !== '') ? String(props.seatNumber).trim() : ''))
const displaySecretNumber = computed(() => isBlankMode.value ? '' : ((props.secretNumber !== undefined && props.secretNumber !== null && String(props.secretNumber).trim() !== '') ? String(props.secretNumber).trim() : ''))
const displayStudentPhoto = computed(() => resolvePaperMediaUrl(props.studentPhoto || ''))

const effectiveReferenceCode = computed(() => {
  if (props.referenceCode?.trim()) return props.referenceCode.trim()
  if (props.modelCode) return String(props.modelCode).trim()
  return ''
})

const effectiveWatermarkText = computed(() => {
  if (props.watermarkText?.trim()) return props.watermarkText.trim()
  if (!isBlankMode.value && props.seatNumber) return String(props.seatNumber).trim()
  return effectiveReferenceCode.value
})

const effectiveCalculatorPolicy = computed<'none' | 'allowed' | 'prohibited'>(() => {
  if (props.calculatorPolicy && props.calculatorPolicy !== 'auto') return props.calculatorPolicy
  if (props.allowCalculator === true) return 'allowed'
  if (props.allowCalculator === false) return 'none'
  const s = `${displaySubject.value} ${props.examTitle || ''}`.toLowerCase()
  if (/(كيمياء|فيزياء|chemistry|physics)/i.test(s)) return 'allowed'
  if (/(تفاضل|جبر|رياضيات|calculus|algebra|math)/i.test(s)) return 'prohibited'
  return 'none'
})

const resolvedConstantsImages = computed(() => {
  const list = props.constantsImages || []
  return list
    .map((item) => (typeof item === 'string' ? resolvePaperMediaUrl(item) : resolvePaperMediaUrl(item?.image || '')))
    .filter(Boolean)
})

watch(
  () => [
    props.modelCode,
    props.referenceCode,
    props.seatNumber,
    props.centerCode,
    props.envelopeNo,
    props.secretNumber,
  ],
  async () => {
    const refPart = (effectiveReferenceCode.value || '').trim()
    const modelPart = (props.modelCode || 'M01').trim()
    const payload = !isBlankMode.value && props.seatNumber
      ? [
          String(props.seatNumber).trim(),
          refPart && refPart !== modelPart ? refPart : '',
          modelPart,
          props.centerCode ? String(props.centerCode).trim() : '',
          props.envelopeNo ? String(props.envelopeNo).trim() : '',
          props.secretNumber ? String(props.secretNumber).trim() : '',
        ]
          .filter(Boolean)
          .join('-')
      : [refPart && refPart !== modelPart ? refPart : '', modelPart].filter(Boolean).join('-')
    qrDataUrl.value = await generateHeaderQrDataUrl(payload)
  },
  { immediate: true }
)

// ── Question Classification (Zero-Mix Preserving Exact Order) ────────────────
const normalizedAllQuestions = computed(() => {
  const raw = [...(props.questions || [])].sort((a, b) => (a.orderIndex || 0) - (b.orderIndex || 0))
  return raw.map((q, idx) => classifyPaperQuestion(q, q.displayOrder || q.orderIndex || idx + 1, imageAspectMap.value))
})

const tfQuestions = computed(() =>
  normalizedAllQuestions.value.filter((q) => q.renderMode === 'full_image_tf' || q.renderMode === 'text_tf')
)

const essayQuestions = computed(() =>
  normalizedAllQuestions.value.filter((q) => q.renderMode === 'essay')
)

const mcqQuestions = computed(() =>
  normalizedAllQuestions.value.filter(
    (q) =>
      q.renderMode === 'full_image_mcq' ||
      q.renderMode === 'shared_figure_mcq' ||
      q.renderMode === 'inline_diagram_mcq' ||
      q.renderMode === 'text_mcq'
  )
)

const fullImageQuestionsCount = computed(() =>
  normalizedAllQuestions.value.filter(
    (q) => q.renderMode === 'full_image_tf' || q.renderMode === 'full_image_mcq'
  ).length
)

const effectiveTfMark = computed(() => {
  if (tfQuestions.value.length > 0 && tfQuestions.value[0].markValue) return tfQuestions.value[0].markValue
  return props.tfMark || 1
})

const effectiveMcqMark = computed(() => {
  if (mcqQuestions.value.length > 0 && mcqQuestions.value[0].markValue) return mcqQuestions.value[0].markValue
  return props.mcqMark || 2
})

const tfInstructionText = computed(() => {
  if (isEnglish.value) {
    const m = effectiveTfMark.value
    return `Part One: Mark (T/True) for the true statements and (F/False) for the false ones. (${m}) ${m === 1 ? 'point' : 'points'} each`
  }
  const m = effectiveTfMark.value
  const markText = m === 1 ? 'درجة لكل فقرة.' : (m === 2 ? 'درجتان لكل فقرة.' : `${m} درجات لكل فقرة.`)
  return `ظلل في ورقة الإجابة الدائرة التي تحتوي على الحرف (ص) للإجابة الصحيحة والحرف (خ) للإجابة الخطأ بحسب رقم الفقرة لكل مما يأتي: ${markText}`
})

const mcqInstructionText = computed(() => {
  if (isEnglish.value) {
    const m = effectiveMcqMark.value
    return `Part two: Choose the best alternative : (${m}) ${m === 1 ? 'point' : 'points'} each`
  }
  const m = effectiveMcqMark.value
  const markText = m === 1 ? 'درجة لكل فقرة.' : (m === 2 ? 'درجتان لكل فقرة.' : (m === 3 ? 'ثلاث درجات لكل فقرة.' : `${m} درجات لكل فقرة.`))
  return `اختر الإجابة الصحيحة ثم ظلل في ورقة الإجابة الدائرة بحسب الإختيار ورقم الفقرة لكل مما يأتي: ${markText}`
})

const essayInstructionText = computed(() =>
  buildEssayHeaderTitle(essayQuestions.value, displaySubject.value || props.examTitle || '', isEnglish.value)
)

const readingPassageHeader = computed(() => {
  const m = effectiveMcqMark.value
  return isEnglish.value
    ? `Part two: A) Read the following passage then choose the best answer to the questions below: (${m}) ${m === 1 ? 'point' : 'points'} each`
    : `اقرأ النص التالي بعناية ثم أجب عن الأسئلة الآتية: (${m}) درجات لكل فقرة`
})

// Auto-extract an English Reading Passage if it was stored in Q21's sectionHeader when no explicit readingPassage prop was passed
const autoExtractedPassageRaw = computed(() => {
  if ((props.readingPassage || '').trim()) return ''
  const firstMcq = mcqQuestions.value[0]
  if (!firstMcq) return ''
  const h = (firstMcq.resolvedSectionHeader || '').trim()
  if (h.length >= 140 && !/^B\)\s*Choose/i.test(h)) return h
  return ''
})

const effectiveReadingPassage = computed(() => {
  const explicit = (props.readingPassage || '').trim()
  if (explicit) return explicit
  if (!autoExtractedPassageRaw.value) return ''
  // Strip redundant "Part two: A) Read the following passage..." prefix if embedded above the passage body
  return autoExtractedPassageRaw.value
    .replace(/^Part\s+two\s*:\s*A\)\s*Read\s+the\s+following\s+passage[^:\n]*[:.]?\s*(?:\(\d+\)\s*points?\s*each)?\s*/i, '')
    .trim()
})

// ── Fallback & Live DOM-Measured Split Between Page 1 and Page 2 ────────────
const fallbackSplitIndex = computed(() => {
  const mcq = mcqQuestions.value
  if (mcq.length === 0) return 0
  if (normalizedAllQuestions.value.length <= 16 && !effectiveReadingPassage.value) return mcq.length
  if (tfQuestions.value.length >= 12) return Math.min(mcq.length, effectiveReadingPassage.value ? 6 : 9)
  return Math.ceil(mcq.length * 0.42)
})

const activeSplitIndex = computed(() =>
  measuredSplitIndex.value !== null ? measuredSplitIndex.value : fallbackSplitIndex.value
)

const hasSecondPage = computed(() => {
  if (mcqQuestions.value.length > activeSplitIndex.value) return true
  if (essayQuestions.value.length > 0 && normalizedAllQuestions.value.length > 18) return true
  return false
})

const col1McqQuestions = computed(() =>
  hasSecondPage.value ? mcqQuestions.value.slice(0, activeSplitIndex.value) : mcqQuestions.value
)

const col2McqQuestions = computed(() =>
  hasSecondPage.value ? mcqQuestions.value.slice(activeSplitIndex.value) : []
)

// ── Real DOM Millimeter Measurement Engine (Handles both Text & 40-Image Calculus Sheets!) ──
function runDomMeasurement() {
  if (!mmRulerRef.value || !measureTopRef.value || !measureMcqHostRef.value || !measureBottomRef.value) {
    return
  }
  // Ensure cached full-question images always have their exact natural aspect ratio recorded
  let aspectUpdated = false
  const nextAspects = { ...imageAspectMap.value }
  const sandboxImgs = [
    ...Array.from(measureTopRef.value.querySelectorAll<HTMLImageElement>('img.q-full-image')),
    ...Array.from(measureMcqHostRef.value.querySelectorAll<HTMLImageElement>('img.q-full-image')),
    ...Array.from(measureBottomRef.value.querySelectorAll<HTMLImageElement>('img.q-full-image')),
  ]
  for (const imgEl of sandboxImgs) {
    const src = imgEl.getAttribute('src') || ''
    if (src && imgEl.complete && imgEl.naturalWidth > 0 && imgEl.naturalHeight > 0) {
      const ratio = imgEl.naturalWidth / imgEl.naturalHeight
      if (Math.abs((nextAspects[src] || 0) - ratio) > 0.002) {
        nextAspects[src] = ratio
        aspectUpdated = true
      }
    }
  }
  if (aspectUpdated) {
    imageAspectMap.value = nextAspects
    nextTick(() => scheduleMeasure())
    return
  }

  const rulerPx = mmRulerRef.value.getBoundingClientRect().height
  if (!rulerPx || rulerPx < 50) return

  const mmToPx = rulerPx / 100
  const usablePageHeightPx = PAPER_SPECS.PANEL_USABLE_HEIGHT_MM * mmToPx
  const page1FixedTopPx = measureTopRef.value.getBoundingClientRect().height
  const page2FixedBottomPx = measureBottomRef.value.getBoundingClientRect().height

  const mcqCount = mcqQuestions.value.length
  // Measure exact vertical span (maxBottom - minTop) per question so <td rowspan="2"> never double-counts the options row!
  const mcqTops: number[] = new Array(mcqCount).fill(Infinity)
  const mcqBottoms: number[] = new Array(mcqCount).fill(-Infinity)
  const rows = measureMcqHostRef.value.querySelectorAll('tr[data-mcq-idx]')
  rows.forEach((tr) => {
    const idx = Number(tr.getAttribute('data-mcq-idx'))
    if (!Number.isNaN(idx) && idx >= 0 && idx < mcqCount) {
      const rect = tr.getBoundingClientRect()
      if (rect.height > 0) {
        if (rect.top < mcqTops[idx]) mcqTops[idx] = rect.top
        if (rect.bottom > mcqBottoms[idx]) mcqBottoms[idx] = rect.bottom
      }
    }
  })
  const mcqHeightsPx: number[] = mcqTops.map((top, i) =>
    Number.isFinite(top) && Number.isFinite(mcqBottoms[i]) ? Math.max(0, mcqBottoms[i] - top) : 0
  )

  const { splitIndex, recommendedDensity, fitsTwoPages, totalOverflowRatio } = computeAutoFitSplit({
    usablePageHeightPx,
    page1FixedTopPx,
    mcqHeightsPx,
    page2FixedBottomPx,
  })

  lastMeasuredMcqHeights = mcqHeightsPx
  closedLoopPassCount = 0
  measuredSplitIndex.value = splitIndex
  nextTick(() => window.requestAnimationFrame(verifyRealCol1Fit))

  if (fitsTwoPages || refinePassCount >= 3) return

  // 1. If heavy full-image sheet (e.g. Calculus 40 images = 621mm > 560mm), auto-scale images smoothly so ALL 40 fit cleanly on 2 pages!
  if (fullImageQuestionsCount.value >= 12 && totalOverflowRatio > 1.01) {
    const targetScale = Math.max(0.76, Math.min(0.98, Number((autoImgScale.value / (totalOverflowRatio * 1.03)).toFixed(3))))
    if (targetScale < autoImgScale.value - 0.01) {
      refinePassCount += 1
      autoImgScale.value = targetScale
      nextTick(() => scheduleMeasure())
      return
    }
  }

  // 2. For text-heavy sheets, tighten density tier gently once
  if ((!props.densityOverride || props.densityOverride === 'auto') && recommendedDensity !== autoDensity.value) {
    const rank: Record<PaperDensity, number> = { normal: 0, compact: 1, ultra: 2 }
    if (rank[recommendedDensity] > rank[autoDensity.value]) {
      refinePassCount += 1
      autoDensity.value = recommendedDensity
      nextTick(() => scheduleMeasure())
    }
  }
}

/**
 * Closed-loop verification against the ACTUAL rendered Page 1 box:
 * pulls in any remaining MCQ that physically fits or backs off 1 row if overflowing.
 */
function verifyRealCol1Fit() {
  if (!col1BoxRef.value || !col1FgRef.value || measuredSplitIndex.value === null) return
  if (closedLoopPassCount >= 6) return
  const boxH = col1BoxRef.value.clientHeight
  const fgH = col1FgRef.value.getBoundingClientRect().height
  if (!boxH || boxH < 200 || !fgH) return

  const curSplit = measuredSplitIndex.value
  const totalMcq = mcqQuestions.value.length
  const slackPx = boxH - fgH

  // If overflowing the actual 294mm box, back off 1 question
  if (slackPx < -1 && curSplit > 1) {
    closedLoopPassCount += 1
    measuredSplitIndex.value = curSplit - 1
    nextTick(() => window.requestAnimationFrame(verifyRealCol1Fit))
    return
  }

  // If next question cleanly fits inside actual remaining slack, pull it into Page 1
  if (curSplit < totalMcq) {
    const nextH = lastMeasuredMcqHeights[curSplit] || 0
    if (nextH > 0 && slackPx >= nextH + 2) {
      closedLoopPassCount += 1
      measuredSplitIndex.value = curSplit + 1
      nextTick(() => window.requestAnimationFrame(verifyRealCol1Fit))
    }
  }
}

function scheduleMeasure() {
  if (measureTimer !== null) window.clearTimeout(measureTimer)
  measureTimer = window.setTimeout(() => {
    measureTimer = null
    window.requestAnimationFrame(runDomMeasurement)
  }, 55)
}

function onQuestionImageLoaded(payload: { src: string; width: number; height: number }) {
  if (payload.src && payload.height > 0) {
    const ratio = payload.width / payload.height
    if (Math.abs((imageAspectMap.value[payload.src] || 0) - ratio) > 0.002) {
      imageAspectMap.value = { ...imageAspectMap.value, [payload.src]: ratio }
    }
  }
  scheduleMeasure()
}

watch(
  () => [props.questions, props.constantsImages, props.allowCalculator, props.calculatorPolicy, props.showStudentBar, props.densityOverride, paperSizeSetting.value],
  () => {
    autoDensity.value = 'normal'
    autoImgScale.value = 1
    refinePassCount = 0
    measuredSplitIndex.value = null
    nextTick(() => scheduleMeasure())
  },
  { deep: false }
)

let rootResizeObserver: ResizeObserver | null = null

onMounted(() => {
  ensureSharedPaperStylesInjected()
  nextTick(() => scheduleMeasure())
  if (typeof document !== 'undefined' && (document as any).fonts) {
    Promise.allSettled([
      (document as any).fonts.load('400 12px MinistryArabic'),
      (document as any).fonts.load('700 12px MinistryArabic'),
      (document as any).fonts.ready,
    ]).then(() => scheduleMeasure())
  }
  if (typeof ResizeObserver !== 'undefined' && paperRootRef.value) {
    rootResizeObserver = new ResizeObserver((entries) => {
      const rect = entries[0]?.contentRect
      if (rect && rect.width > 100 && rect.height > 100) {
        scheduleMeasure()
      }
    })
    rootResizeObserver.observe(paperRootRef.value)
  }
})

onBeforeUnmount(() => {
  if (measureTimer !== null) window.clearTimeout(measureTimer)
  if (rootResizeObserver) {
    rootResizeObserver.disconnect()
    rootResizeObserver = null
  }
})

// ── Diagnostics Readiness ────────────────────────────────────────────────────
const examFieldsReadiness = computed(() => [
  { key: 'subject_name', label: 'المادة', value: displaySubject.value, isAvailable: !!displaySubject.value },
  { key: 'stage_name', label: 'المرحلة والصف', value: displayStageLine1.value, isAvailable: !!displayStageLine1.value },
  { key: 'year_name', label: 'العام الدراسي', value: props.examYear?.trim() || '', isAvailable: !!(props.examYear?.trim()) },
  { key: 'governorate', label: 'المحافظة', value: displayGovernorate.value, isAvailable: !!displayGovernorate.value },
  { key: 'directorate', label: 'المديرية', value: displayDirectorate.value, isAvailable: !!displayDirectorate.value },
  { key: 'center_name', label: 'المركز الاختباري', value: displayCenterName.value, isAvailable: !!displayCenterName.value },
  { key: 'center_code', label: 'رقم المركز', value: displayCenterCode.value, isAvailable: !!displayCenterCode.value },
  { key: 'time_allowed', label: 'الزمن', value: displayTimeLine1.value, isAvailable: !!displayTimeLine1.value },
  { key: 'day_name', label: 'اليوم', value: displayDayName.value, isAvailable: !!displayDayName.value },
  { key: 'exam_date', label: 'التاريخ', value: displayTimeLine2.value, isAvailable: !!displayTimeLine2.value },
  { key: 'envelope_no', label: 'رقم المظروف', value: displayEnvelopeNo.value, isAvailable: !!displayEnvelopeNo.value },
  { key: 'student_name', label: 'اسم الطالب', value: isBlankMode.value ? 'نموذج خام' : displayStudentName.value, isAvailable: isBlankMode.value || !!displayStudentName.value },
  { key: 'seat_number', label: 'رقم الجلوس', value: isBlankMode.value ? 'نموذج خام' : displaySeatNumber.value, isAvailable: isBlankMode.value || !!displaySeatNumber.value },
  { key: 'secret_number', label: 'الرقم السري', value: isBlankMode.value ? 'نموذج خام' : displaySecretNumber.value, isAvailable: isBlankMode.value || !!displaySecretNumber.value },
  { key: 'student_photo', label: 'الصورة الشخصية', value: displayStudentPhoto.value ? 'متوفرة' : (isBlankMode.value ? 'ختم المركز' : ''), isAvailable: isBlankMode.value || !!displayStudentPhoto.value },
])
const missingFieldsCount = computed(() => examFieldsReadiness.value.filter((f) => !f.isAvailable).length)

async function printOfficialPaper() {
  await printOfficialQuestionPaper(paperRootRef.value, {
    title: `ورقة_أسئلة_${props.examSubject || 'اختبار'}_النموذج_${props.modelCode || 'M01'}`,
    isA3: isA3Landscape.value && hasSecondPage.value,
  })
}

async function exportHighResImage(dpi = 300) {
  return exportOfficialQuestionPaperImage(paperRootRef.value, {
    filenameBase: `ورقة_أسئلة_${props.examSubject || 'اختبار'}_النموذج_${props.modelCode || 'M01'}`,
    isA3: isA3Landscape.value && hasSecondPage.value,
    dpi,
  })
}

async function exportOfficialPdf(dpi = 300) {
  return exportOfficialQuestionPaperPdf(paperRootRef.value, {
    filenameBase: `ورقة_أسئلة_${props.examSubject || 'اختبار'}_النموذج_${props.modelCode || 'M01'}`,
    isA3: isA3Landscape.value && hasSecondPage.value,
    dpi,
  })
}

defineExpose({
  printOfficialPaper,
  exportHighResImage,
  exportOfficialPdf,
  paperRootRef,
  activeDensity,
  autoImgScale,
  hasSecondPage,
})
</script>

<style scoped>
/* Only screen-wrapper layout rules live here; all paper internals come from the single-source buildOfficialQuestionPaperSharedCss()! */
.measure-sandbox-hidden {
  position: absolute;
  top: 0;
  inset-inline-start: 0;
  width: 1px;
  height: 1px;
  overflow: hidden;
  visibility: hidden;
  pointer-events: none;
  z-index: -1;
}

.a3-spread-mode {
  width: 420mm;
  min-height: 297mm;
  padding: 1.5mm 2mm;
  margin: 0 auto;
  box-shadow: 0 6px 24px rgba(0, 0, 0, 0.12);
}
.a3-spread-mode .exam-sheet-frame.columns-two {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 2.5mm;
  width: 100%;
  align-items: stretch;
}
.a3-spread-mode .exam-sheet-frame.columns-one {
  display: block;
  width: 206mm;
  margin: 0 auto;
}

.a4-portrait-mode {
  width: 100%;
  max-width: 210mm;
  margin: 0 auto;
}
.a4-pages-wrapper {
  display: flex;
  flex-direction: column;
  gap: 10mm;
  width: 100%;
  align-items: center;
}
.a4-sheet-page {
  width: 210mm;
  min-height: 297mm;
  padding: 1.5mm 2mm;
  margin: 0 auto;
  background-color: #ffffff;
  border: 1px solid #d4d4d8;
  box-shadow: 0 4px 16px rgba(0, 0, 0, 0.08);
  display: flex;
  flex-direction: column;
  justify-content: space-between;
}
.a4-page-footer {
  font-size: 8.5pt;
  border-top: 1px solid #000000;
  padding-top: 3px;
  margin-top: 4px;
}
</style>
