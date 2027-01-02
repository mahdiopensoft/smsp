<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { EAGLE_OFFICIAL_BASE64 } from '@/assets/eagleBase64'
import { resolveEmblemSrc } from '@/assets/omrEmblems'
import JsBarcode from 'jsbarcode'
import QRCode from 'qrcode'
import { exportSvgSheetImage, exportSvgSheetPdf } from './questionPaperExporter'

const props = withDefaults(
  defineProps<{
    layoutMode?: 'full_a4' | 'compact_a5'
    studentName?: string
    seatNumber?: string | number
    serialNumber?: string | number
    examSubject?: string
    subjectCode?: string | number
    examYear?: string
    centerName?: string
    centerCode?: string | number
    envelopeNo?: string | number
    governorate?: string
    directorate?: string
    barcodeValue?: string
    qrValue?: string
    studentAnswers?: Record<number, any>
    answerKey?: Record<number, string>
    showInspectionOverlay?: boolean
    interactive?: boolean
    hoveredBubbleId?: string
    aiResults?: Record<number, any>
    primaryColor?: string
    absenceStatus?: string // 'غائب' | 'غش' | 'شغب' | 'تلفون' | 'أخرى'
    // Dynamic Bubble Schemes & Customization
    mcqBubbleType?: 'numbers' | 'arabic_letters' | 'english_letters' | 'custom'
    tfBubbleType?: 'arabic' | 'arabic_words' | 'english' | 'symbols'
    customMcqChoices?: string[]
    customTfChoices?: { trueChoice: string; falseChoice: string }
    choicesCount?: number
    bubbleRadius?: number
    // Footer & Student Handwriting Customization
    footerRightText?: string
    footerCenterLogo?: string
    footerLeftText?: string
    documentLabel?: string
    studentSignature?: string
    studentPhoto?: string
    questionDirection?: 'rtl' | 'ltr'
    showSimulatedHandwriting?: boolean
    // Dynamic Header & Institution Customization
    republicName?: string
    ministryName?: string
    sectorName?: string
    committeeName?: string
    examStageTitle?: string
    // Dynamic Emblem / Seal (الطير / شعار المؤسسة)
    emblemType?: 'republic_eagle' | 'university_seal' | 'institute_seal' | 'custom' | 'none' | string
    customLogo?: string
    showEmblem?: boolean
    emblemSrc?: string
    // Dynamic Metadata Labels
    labelSeatNumber?: string
    labelSerialNumber?: string
    labelSubject?: string
    labelGovernorate?: string
    labelDirectorate?: string
    labelCenter?: string
    labelCenterCode?: string
    labelEnvelope?: string
    // Backward compatibility aliases
    modelCode?: string | number
    schoolName?: string
    // Dynamic Instructions
    instruction1?: string
    instruction2?: string
    instruction3?: string
    instruction4?: string
    instructionCorrectLabel?: string
    // Dynamic Questions & Sections
    totalQuestions?: number
    columnsCount?: number
    rowSpacing?: number
    sections?: Array<{
      id?: string
      title?: string
      type?: 'true_false' | 'mcq'
      from_q?: number
      to_q?: number
      choices?: string[]
      mark?: number
    }>
  }>(),
  {
    layoutMode: 'compact_a5',
    studentName: 'عمرو عبدالباسط عبدالله قائد الزمر',
    seatNumber: '418485',
    serialNumber: '148',
    examSubject: 'القرآن الكريم',
    subjectCode: '1',
    examYear: '1444هـ — 2022-2023م',
    centerName: 'سالم قطن — معين',
    centerCode: '164',
    envelopeNo: '2',
    governorate: 'أمانة العاصمة',
    directorate: 'معين',
    barcodeValue: '',
    qrValue: '',
    studentAnswers: () => ({}),
    answerKey: () => ({}),
    showInspectionOverlay: false,
    interactive: false,
    hoveredBubbleId: '',
    aiResults: () => ({}),
    primaryColor: '#000000',
    absenceStatus: '',
    studentPhoto: '',
    questionDirection: 'rtl',
    mcqBubbleType: 'numbers',
    tfBubbleType: 'arabic',
    customMcqChoices: () => ['1', '2', '3', '4'],
    customTfChoices: () => ({ trueChoice: 'صح', falseChoice: 'خطأ' }),
    choicesCount: 4,
    bubbleRadius: 2.1,
    footerRightText: '',
    footerCenterLogo: '',
    footerLeftText: '',
    documentLabel: '',
    studentSignature: '',
    showSimulatedHandwriting: false,
    republicName: 'الجمهورية اليمنية',
    ministryName: 'وزارة التربية والتعليم والبحث العلمي',
    sectorName: 'اللجنة العليا للاختبارات',
    committeeName: 'لجنة المطبعة السرية المركزية',
    examStageTitle: 'اختبار الشهادة الثانوية العامة (القسم العلمي)',
    emblemType: 'republic_eagle',
    customLogo: '',
    showEmblem: true,
    emblemSrc: '',
    labelSeatNumber: 'رقم الجلوس',
    labelSerialNumber: 'رقم تسلسلي',
    labelSubject: 'المادة',
    labelGovernorate: 'المحافظة',
    labelDirectorate: 'مديرية',
    labelCenter: 'المركز',
    labelCenterCode: 'رقم المركز',
    labelEnvelope: 'مظروف',
    instruction1: '1- يجب أن يكون تظليل الدائرة بقلم جاف أزرق أو أسود وبشكل كامل كما في الشكل جانباً.',
    instruction2: '2- احرص على تظليل إجابتك في أماكنها المخصصة.',
    instruction3: '3- لن تقبل الإجابات مالم تسجل على هذه الورقة، امنح نفسك الوقت الكافي لنقل الإجابات.',
    instruction4: '4- التلاعب بورقة الإجابة كـ (استخدام المصحح، ثقب دائرة الإجابة، استخدام القصاصات الورقية فوق دائرة الإجابة) يلغي إجابة السؤال.',
    instructionCorrectLabel: 'المعتمدة',
  }
)

const displaySerialNumber = computed(() => props.serialNumber || props.modelCode || '148')
const displayCenterName = computed(() => props.centerName || props.schoolName || 'سالم قطن — معين')

const isRepublicCalligraphy = computed(() =>
  String(props.republicName || '').includes('الجمهورية اليمنية')
)

const isEnglishSubject = computed(() => {
  if (props.questionDirection === 'ltr' || props.tfBubbleType === 'english') return true
  return /(english|إنجليز|انجليز)/i.test(String(props.examSubject || ''))
})

const resolvedEmblemSrc = computed<string>(() => {
  if (props.showEmblem === false || props.emblemType === 'none') {
    return ''
  }
  if (props.emblemSrc) {
    return props.emblemSrc
  }
  return resolveEmblemSrc(props.emblemType, props.customLogo)
})
const displayExamYear = computed(() => {
  const y = String(props.examYear || '').trim()
  if (!y || y === '-' || y === '1' || y === '0' || y.length < 4) {
    return ''
  }
  return y
})

const displayExamYearFormatted = computed(() => {
  const y = displayExamYear.value
  if (!y) return ''
  const cleaned = y
    .replace(/\s*\/\s*/g, ' - ')
    .replace(/\s*—\s*/g, ' - ')
    .replace(/(\d{4})\s+هـ/g, '$1هـ')
    .replace(/(\d{4})\s+م/g, '$1م')
  if (cleaned.startsWith('العام') || cleaned.startsWith('عام') || cleaned.includes('للعام')) {
    return cleaned
  }
  return `للعام الدراسي ${cleaned}`
})

function fitCellFontSize(text: string | number | undefined, maxChars: number, baseSize: number, minSize = 0.9): number {
  const str = String(text ?? '').trim()
  if (str.length <= maxChars) return baseSize
  const scaled = baseSize * (maxChars / str.length)
  return Math.max(minSize, Number(scaled.toFixed(2)))
}

// ── Real Scannable Barcode & QR Code Engine ──
const computedBarcodeValue = computed(() => {
  if (props.barcodeValue && String(props.barcodeValue).trim()) {
    return String(props.barcodeValue).trim()
  }
  const seat = String(props.seatNumber || '').trim()
  if (!seat) return ''
  return seat
})

const computedQrValue = computed(() => {
  if (props.qrValue && String(props.qrValue).trim()) {
    return String(props.qrValue).trim()
  }
  const seat = String(props.seatNumber || '').trim()
  if (!seat) return ''
  const subjCode = String(props.subjectCode || '1').replace(/\D+/g, '') || '1'
  const rawModel = String(props.modelCode || '1').trim()
  const modelNum = rawModel.replace(/\D+/g, '').replace(/^0+/, '') || rawModel || '1'
  return `${subjCode}P.${modelNum}N${seat}`
})

const barcodeDataUrl = ref('')
const topLeftBarcodeDataUrl = ref('')
const qrDataUrl = ref('')
const svgSheetRef = ref<SVGSVGElement | null>(null)

async function exportHighResImage(dpi = 300) {
  const isA4 = props.layoutMode === 'full_a4'
  return exportSvgSheetImage(svgSheetRef.value, {
    filenameBase: `ورقة_الإجابة_${props.examSubject || 'الاختبار'}_${props.seatNumber || props.modelCode || 'نموذج'}`,
    widthMm: isA4 ? 297 : 210,
    heightMm: isA4 ? 210 : 148.5,
    dpi,
  })
}

async function exportOfficialPdf(dpi = 300) {
  const isA4 = props.layoutMode === 'full_a4'
  return exportSvgSheetPdf(svgSheetRef.value, {
    filenameBase: `ورقة_الإجابة_${props.examSubject || 'الاختبار'}_${props.seatNumber || props.modelCode || 'نموذج'}`,
    widthMm: isA4 ? 297 : 210,
    heightMm: isA4 ? 210 : 148.5,
    dpi,
  })
}

defineExpose({
  exportHighResImage,
  exportOfficialPdf,
})

const updateBarcodeAndQr = async () => {
  const bcVal = computedBarcodeValue.value
  const qrVal = computedQrValue.value

  // 1. Generate real Code-128 Barcodes via JsBarcode (Bottom + Top-Right = Seat/Barcode, Top-Left = Sheet/Model Code)
  if (typeof document !== 'undefined') {
    if (bcVal) {
      try {
        const canvas = document.createElement('canvas')
        JsBarcode(canvas, bcVal, {
          format: 'CODE128',
          displayValue: false,
          margin: 6,
          lineColor: '#000000',
          background: '#ffffff',
          width: 2.2,
          height: 54,
        })
        barcodeDataUrl.value = canvas.toDataURL('image/png')
      } catch (bcErr) {
        console.warn('JsBarcode generation failed:', bcErr)
        barcodeDataUrl.value = ''
      }
    } else {
      barcodeDataUrl.value = ''
    }

    if (qrVal) {
      try {
        const canvas2 = document.createElement('canvas')
        JsBarcode(canvas2, qrVal, {
          format: 'CODE128',
          displayValue: false,
          margin: 6,
          lineColor: '#000000',
          background: '#ffffff',
          width: 2.2,
          height: 54,
        })
        topLeftBarcodeDataUrl.value = canvas2.toDataURL('image/png')
      } catch (bcErr2) {
        console.warn('Top-left JsBarcode generation failed:', bcErr2)
        topLeftBarcodeDataUrl.value = ''
      }
    } else {
      topLeftBarcodeDataUrl.value = ''
    }
  }

  // 2. Generate real 2D QR Code via QRCode
  try {
    qrDataUrl.value = await QRCode.toDataURL(qrVal, {
      margin: 1,
      width: 256,
      errorCorrectionLevel: 'M',
      color: {
        dark: '#000000',
        light: '#ffffff',
      },
    })
  } catch (qrErr) {
    console.warn('QRCode generation failed:', qrErr)
    qrDataUrl.value = ''
  }
}

watch([computedBarcodeValue, computedQrValue], () => {
  updateBarcodeAndQr()
}, { immediate: true })

const emit = defineEmits<{
  (e: 'bubble-click', question: number, choice: string): void
  (e: 'bubble-hover', question: number, choice: string): void
  (e: 'bubble-leave'): void
  (e: 'absence-click', status: string): void
}>()

// Fiducials for Full A4 (10mm margins)
const fiducialsA4 = [
  { id: 'TL', x: 10, y: 10 },
  { id: 'TR', x: 194, y: 10 },
  { id: 'BL', x: 10, y: 281 },
  { id: 'BR', x: 194, y: 281 },
]

// Fiducials for Compact A5 (6mm margins on 210x148.5)
const fiducialsA5 = [
  { id: 'TL', x: 6, y: 6 },
  { id: 'TR', x: 198.5, y: 6 },
  { id: 'BL', x: 6, y: 137 },
  { id: 'BR', x: 198.5, y: 137 },
]

interface ChoicePos {
  choice: string
  label: string
  x: number
}

interface ColumnDef {
  id: string
  title: string
  type: 'true_false' | 'mcq'
  startQ: number
  endQ: number
  totalQuestions: number
  x: number
  qNumX: number
  headers: Array<{ label: string; x: number }>
  choicePositions: ChoicePos[]
}

const activeMcqChoices = computed<string[]>(() => {
  const count = Math.max(2, Math.min(5, props.choicesCount || 4))
  const bType = props.mcqBubbleType || 'numbers'
  if (bType === 'arabic_letters') {
    return ['أ', 'ب', 'ج', 'د', 'هـ'].slice(0, count)
  }
  if (bType === 'english_letters' || (bType as string) === 'letters') {
    return ['A', 'B', 'C', 'D', 'E'].slice(0, count)
  }
  if (bType === 'custom' && props.customMcqChoices && props.customMcqChoices.length > 0) {
    return props.customMcqChoices.slice(0, count)
  }
  return ['1', '2', '3', '4', '5'].slice(0, count)
})

const activeTfChoices = computed(() => {
  const bType = props.tfBubbleType || (isEnglishSubject.value ? 'english' : 'arabic')
  if (bType === 'english' || (isEnglishSubject.value && bType === 'arabic')) {
    return {
      keys: ['T', 'F'],
      labels: { T: 'T', F: 'F' } as Record<string, string>,
      headerLabels: ['False', 'True'] as [string, string],
    }
  }
  if (bType === 'symbols') {
    return {
      keys: ['✓', '✗'],
      labels: { '✓': '✓', '✗': '✗' } as Record<string, string>,
      headerLabels: ['✗', '✓'] as [string, string],
    }
  }
  if (bType === 'arabic_words') {
    return {
      keys: ['صح', 'خطأ'],
      labels: { 'صح': 'صح', 'خطأ': 'خطأ' } as Record<string, string>,
      headerLabels: ['خطأ', 'صح'] as [string, string],
    }
  }
  // Default: 'arabic' -> labels inside bubble: 'ص' and 'خ', headers: 'خطأ' and 'صح'
  return {
    keys: ['صح', 'خطأ'],
    labels: { 'صح': 'ص', 'خطأ': 'خ' } as Record<string, string>,
    headerLabels: ['خطأ', 'صح'] as [string, string],
  }
})

function createMcqColumn(id: string, title: string, startQ: number, endQ: number, colX: number): ColumnDef {
  const choices = activeMcqChoices.value
  const n = choices.length
  const isLtr = props.questionDirection === 'ltr'
  const qNumX = isLtr ? 2.5 : 23.5
  const totalQuestions = endQ - startQ + 1

  // Distribute choices inside column width (26mm wide)
  // RTL: choice[0] closest to qNumX (right) -> choice[n-1] (left)
  // LTR: Q on far left (2.5), choice[0] closest to Q -> choice[n-1] (far right)
  const choicePositions: ChoicePos[] = []
  
  if (n === 4) {
    const xs = isLtr ? [7.0, 12.5, 18.0, 23.5] : [19.0, 13.5, 8.0, 2.5]
    for (let i = 0; i < 4; i++) {
      choicePositions.push({ choice: choices[i], label: choices[i], x: xs[i] })
    }
  } else if (n === 5) {
    const xs = isLtr ? [6.0, 10.5, 15.0, 19.5, 24.0] : [20.0, 15.5, 11.0, 6.5, 2.0]
    for (let i = 0; i < 5; i++) {
      choicePositions.push({ choice: choices[i], label: choices[i], x: xs[i] })
    }
  } else if (n === 3) {
    const xs = isLtr ? [8.0, 15.0, 22.0] : [18.0, 11.0, 4.0]
    for (let i = 0; i < 3; i++) {
      choicePositions.push({ choice: choices[i], label: choices[i], x: xs[i] })
    }
  } else {
    const step = 18.0 / (n || 1)
    for (let i = 0; i < n; i++) {
      const rawX = isLtr ? (qNumX + 4.5 + i * step) : (qNumX - 4.5 - i * step)
      choicePositions.push({ choice: choices[i], label: choices[i], x: Math.round(rawX * 10) / 10 })
    }
  }

  const headers = isLtr
    ? [{ label: isEnglishSubject.value ? 'Q' : 'س', x: qNumX }, ...choicePositions.map(cp => ({ label: cp.label, x: cp.x }))]
    : [...[...choicePositions].reverse().map(cp => ({ label: cp.label, x: cp.x })), { label: isEnglishSubject.value ? 'Q' : 'س', x: qNumX }]

  return {
    id,
    title,
    type: 'mcq',
    startQ,
    endQ,
    totalQuestions,
    x: colX,
    qNumX,
    headers,
    choicePositions,
  }
}

function createTfColumn(id: string, title: string, startQ: number, endQ: number, colX: number): ColumnDef {
  const tf = activeTfChoices.value
  const isLtr = props.questionDirection === 'ltr'
  const qNumX = isLtr ? 2.5 : 19.0
  const trueX = isLtr ? 10.0 : 11.5
  const falseX = isLtr ? 18.0 : 3.5
  const totalQuestions = endQ - startQ + 1

  const choicePositions: ChoicePos[] = [
    { choice: tf.keys[0], label: tf.labels[tf.keys[0]], x: trueX },
    { choice: tf.keys[1], label: tf.labels[tf.keys[1]], x: falseX },
  ]

  const qLbl = isEnglishSubject.value ? 'Q' : 'س'
  const headers = isLtr
    ? [{ label: qLbl, x: qNumX }, { label: tf.headerLabels[1], x: trueX }, { label: tf.headerLabels[0], x: falseX }]
    : [{ label: tf.headerLabels[0], x: falseX }, { label: tf.headerLabels[1], x: trueX }, { label: qLbl, x: qNumX }]

  return {
    id,
    title,
    type: 'true_false',
    startQ,
    endQ,
    totalQuestions,
    x: colX,
    qNumX,
    headers,
    choicePositions,
  }
}

function allocateSectionColumns(
  sections: Array<{
    id?: string
    title?: string
    type?: 'true_false' | 'mcq'
    from_q?: number
    to_q?: number
    choices?: string[]
    mark?: number
  }>,
  targetCols: number,
): Array<{
  type: 'true_false' | 'mcq'
  startQ: number
  endQ: number
  totalQuestions: number
}> {
  const nSecs = sections.length
  const meta = sections.map((sec) => {
    const fromQ = sec.from_q || 1
    const toQ = sec.to_q || fromQ
    const count = Math.max(1, toQ - fromQ + 1)
    const isTf =
      sec.type === 'true_false' ||
      (Array.isArray(sec.choices) &&
        sec.choices.length === 2 &&
        (sec.choices.includes('صح') || sec.choices.includes('T')))
    return { sec, fromQ, toQ, count, isTf }
  })

  const tfIndices = meta.map((m, idx) => (m.isTf ? idx : -1)).filter((idx) => idx !== -1)
  const mcqIndices = meta.map((m, idx) => (!m.isTf ? idx : -1)).filter((idx) => idx !== -1)
  const secColsCount = new Array<number>(nSecs).fill(1)

  if (tfIndices.length > 0 && mcqIndices.length > 0) {
    // Authentic Ministry rule:
    // - True/False columns hold 10 questions per column (e.g., 16 TF -> 10 + 6; 20 TF -> 10 + 10)
    // - Guarantee MCQ sections keep at least ceil(count / 22) columns (e.g., 31 MCQ -> 2 cols of 16 + 15)
    let minMcqColsSum = mcqIndices.reduce((acc, idx) => acc + Math.max(1, Math.ceil(meta[idx].count / 22)), 0)
    if (minMcqColsSum + tfIndices.length > targetCols) {
      minMcqColsSum = mcqIndices.length
    }
    const tfBudget = Math.max(tfIndices.length, targetCols - minMcqColsSum)

    // Start each TF section with 1 col, expand up to ceil(count / 10) within tfBudget
    let tfAllocated = tfIndices.length
    while (tfAllocated < tfBudget) {
      let bestIdx = -1
      let bestRatio = 10
      for (const idx of tfIndices) {
        const desired = Math.max(1, Math.ceil(meta[idx].count / 10))
        if (secColsCount[idx] < desired) {
          const ratio = meta[idx].count / secColsCount[idx]
          if (ratio > bestRatio) {
            bestRatio = ratio
            bestIdx = idx
          }
        }
      }
      if (bestIdx === -1) break
      secColsCount[bestIdx]++
      tfAllocated++
    }

    // Distribute remaining columns proportionally across MCQ sections
    const mcqBudget = Math.max(mcqIndices.length, targetCols - tfAllocated)
    const totalMcqQ = mcqIndices.reduce((acc, idx) => acc + meta[idx].count, 0) || 1
    let mcqAllocated = 0
    for (const idx of mcqIndices) {
      const c = Math.max(1, Math.round((meta[idx].count / totalMcqQ) * mcqBudget))
      secColsCount[idx] = c
      mcqAllocated += c
    }
    while (mcqAllocated > mcqBudget) {
      let maxIdx = mcqIndices[0]
      for (const idx of mcqIndices) {
        if (secColsCount[idx] > secColsCount[maxIdx]) maxIdx = idx
      }
      if (secColsCount[maxIdx] > 1) {
        secColsCount[maxIdx]--
        mcqAllocated--
      } else {
        break
      }
    }
    while (mcqAllocated < mcqBudget) {
      let maxRatioIdx = mcqIndices[0]
      let maxRatio = -1
      for (const idx of mcqIndices) {
        const ratio = meta[idx].count / secColsCount[idx]
        if (ratio > maxRatio) {
          maxRatio = ratio
          maxRatioIdx = idx
        }
      }
      secColsCount[maxRatioIdx]++
      mcqAllocated++
    }
  } else {
    // Single-type sheet (all TF or all MCQ)
    const totalQ = meta.reduce((acc, m) => acc + m.count, 0) || 1
    let allocatedCols = 0
    for (let i = 0; i < nSecs; i++) {
      const c = meta[i].isTf
        ? Math.max(1, Math.min(targetCols, Math.ceil(meta[i].count / 10)))
        : Math.max(1, Math.round((meta[i].count / totalQ) * targetCols))
      secColsCount[i] = c
      allocatedCols += c
    }
    while (allocatedCols > targetCols) {
      let maxIdx = 0
      for (let i = 1; i < nSecs; i++) {
        if (secColsCount[i] > secColsCount[maxIdx]) maxIdx = i
      }
      if (secColsCount[maxIdx] > 1) {
        secColsCount[maxIdx]--
        allocatedCols--
      } else {
        break
      }
    }
    if (mcqIndices.length > 0) {
      while (allocatedCols < targetCols) {
        let maxRatioIdx = 0
        let maxRatio = 0
        for (let i = 0; i < nSecs; i++) {
          const ratio = meta[i].count / secColsCount[i]
          if (ratio > maxRatio) {
            maxRatio = ratio
            maxRatioIdx = i
          }
        }
        secColsCount[maxRatioIdx]++
        allocatedCols++
      }
    }
  }

  const result: Array<{
    type: 'true_false' | 'mcq'
    startQ: number
    endQ: number
    totalQuestions: number
  }> = []

  for (let i = 0; i < nSecs; i++) {
    const { fromQ, count: secTotalQ, isTf } = meta[i]
    const numCols = secColsCount[i]
    const useTenPerTfCol = isTf && secTotalQ > 10 && numCols * 10 >= secTotalQ
    const basePerCol = Math.floor(secTotalQ / numCols)
    const remainder = secTotalQ % numCols

    let curFrom = fromQ
    let remaining = secTotalQ
    for (let c = 0; c < numCols; c++) {
      if (remaining <= 0) break
      const countForCol = useTenPerTfCol
        ? Math.min(10, remaining)
        : basePerCol + (c < remainder ? 1 : 0)
      const startQ = curFrom
      const endQ = startQ + countForCol - 1
      curFrom = endQ + 1
      remaining -= countForCol

      result.push({
        type: isTf ? 'true_false' : 'mcq',
        startQ,
        endQ,
        totalQuestions: countForCol,
      })
    }
  }

  return result
}

// Columns for Compact A5 (210 x 148.5)
const columnsConfig = computed<ColumnDef[]>(() => {
  const targetCols = props.columnsCount || 4

  if (props.sections && props.sections.length > 0) {
    const allocated = allocateSectionColumns(props.sections, targetCols)
    const cols: ColumnDef[] = allocated.map((item, idx) => {
      const colId = `col-dyn-${idx + 1}`
      const title = `س${item.startQ} إلى س${item.endQ}`
      return item.type === 'true_false'
        ? createTfColumn(colId, title, item.startQ, item.endQ, 0)
        : createMcqColumn(colId, title, item.startQ, item.endQ, 0)
    })

    // Position columns across the questions area (RTL: 102→12 for Arabic; LTR: 12→102 for English)
    const isLtr = props.questionDirection === 'ltr'
    const nCols = cols.length
    if (nCols === 1) {
      cols[0].x = 57
    } else if (nCols === 2) {
      cols[0].x = isLtr ? 32 : 82
      cols[1].x = isLtr ? 82 : 32
    } else if (nCols === 3) {
      cols[0].x = isLtr ? 12 : 102
      cols[1].x = 57
      cols[2].x = isLtr ? 102 : 12
    } else if (nCols === 4) {
      cols[0].x = isLtr ? 12 : 102
      cols[1].x = isLtr ? 42 : 72
      cols[2].x = isLtr ? 72 : 42
      cols[3].x = isLtr ? 102 : 12
    } else {
      const step = (102 - 12) / (nCols - 1)
      for (let i = 0; i < nCols; i++) {
        cols[i].x = Math.round((isLtr ? (12 + i * step) : (102 - i * step)) * 10) / 10
      }
    }

    return cols
  }

  // Default fallback: detect strictly from totalQuestions prop
  const total = props.totalQuestions || 50

  if (total <= 10) {
    // 10 questions: 1 column only (Q1 to Q10) - centered
    return [
      createMcqColumn('col-1', `س1 إلى س${total}`, 1, total, 57),
    ]
  }

  if (total <= 20) {
    // Up to 20 questions: 2 columns - balanced across page
    const half = Math.ceil(total / 2)
    return [
      createMcqColumn('col-2', `س${half + 1} إلى س${total}`, half + 1, total, 32),
      createMcqColumn('col-1', `س1 إلى س${half}`, 1, half, 82),
    ]
  }

  if (total <= 30) {
    // Up to 30 questions: 3 columns - balanced across page
    const perCol = Math.ceil(total / 3)
    const q1_end = perCol
    const q2_end = Math.min(total, perCol * 2)
    return [
      createMcqColumn('col-3', `س${q2_end + 1} إلى س${total}`, q2_end + 1, total, 12),
      createMcqColumn('col-2', `س${q1_end + 1} إلى س${q2_end}`, q1_end + 1, q2_end, 57),
      createMcqColumn('col-1', `س1 إلى س${q1_end}`, 1, q1_end, 102),
    ]
  }

  if (total <= 40 || total >= 60) {
    const isLtr = props.questionDirection === 'ltr'
    const perCol = Math.ceil(total / 4)
    const [c1, c2, c3] = [perCol, Math.min(total, perCol * 2), Math.min(total, perCol * 3)]
    const xs = isLtr ? [12, 42, 72, 102] : [102, 72, 42, 12]
    const cols = [
      createTfColumn('col-1', `س1 إلى س${c1}`, 1, c1, xs[0]),
      createTfColumn('col-2', `س${c1 + 1} إلى س${c2}`, c1 + 1, c2, xs[1]),
      createMcqColumn('col-3', `س${c2 + 1} إلى س${c3}`, c2 + 1, c3, xs[2]),
      createMcqColumn('col-4', `س${c3 + 1} إلى س${total}`, c3 + 1, total, xs[3]),
    ]
    return isLtr ? cols : cols.reverse()
  }

  if (total === 50) {
    const isLtr = props.questionDirection === 'ltr'
    const xs = isLtr ? [12, 42, 72, 102] : [102, 72, 42, 12]
    const cols = [
      createTfColumn('col-1', 'س1 إلى س10', 1, 10, xs[0]),
      createTfColumn('col-2', 'س11 إلى س20', 11, 20, xs[1]),
      createMcqColumn('col-3', 'س21 إلى س35', 21, 35, xs[2]),
      createMcqColumn('col-4', 'س36 إلى س50', 36, 50, xs[3]),
    ]
    return isLtr ? cols : cols.reverse()
  }

  // Fallback for any other count
  const perCol = Math.ceil(total / 4)
  const c1 = perCol
  const c2 = Math.min(total, perCol * 2)
  const c3 = Math.min(total, perCol * 3)
  return [
    createMcqColumn('col-4', `س${c3 + 1} إلى س${total}`, c3 + 1, total, 12),
    createMcqColumn('col-3', `س${c2 + 1} إلى س${c3}`, c2 + 1, c3, 42),
    createTfColumn('col-2', `س${c1 + 1} إلى س${c2}`, c1 + 1, c2, 72),
    createTfColumn('col-1', `س1 إلى س${c1}`, 1, c1, 102),
  ]
})


// Columns for Full A4 (210 x 297)
const columnsConfigA4 = computed<ColumnDef[]>(() => {
  const targetCols = props.columnsCount || 4

  if (props.sections && props.sections.length > 0) {
    const allocated = allocateSectionColumns(props.sections, targetCols)
    const cols: ColumnDef[] = allocated.map((item, idx) => {
      const colId = `col-a4-dyn-${idx + 1}`
      const title = `س${item.startQ} إلى س${item.endQ}`
      return item.type === 'true_false'
        ? createTfColumn(colId, title, item.startQ, item.endQ, 0)
        : createMcqColumn(colId, title, item.startQ, item.endQ, 0)
    })

    const nCols = cols.length
    if (nCols === 1) {
      cols[0].x = 40.5
    } else if (nCols === 2) {
      cols[0].x = 65
      cols[1].x = 15
    } else if (nCols === 3) {
      cols[0].x = 81
      cols[1].x = 40.5
      cols[2].x = 0
    } else if (nCols === 4) {
      cols[0].x = 81
      cols[1].x = 54
      cols[2].x = 27
      cols[3].x = 0
    } else {
      const step = 81 / (nCols - 1)
      for (let i = 0; i < nCols; i++) {
        cols[i].x = Math.round((81 - i * step) * 10) / 10
      }
    }

    return cols
  }

  const total = props.totalQuestions || 50

  if (total <= 10) {
    return [
      createMcqColumn('col-1-a4', `س1 إلى س${total}`, 1, total, 40.5),
    ]
  }

  if (total <= 20) {
    const half = Math.ceil(total / 2)
    return [
      createMcqColumn('col-2-a4', `س${half + 1} إلى س${total}`, half + 1, total, 15),
      createMcqColumn('col-1-a4', `س1 إلى س${half}`, 1, half, 65),
    ]
  }

  if (total <= 30) {
    const perCol = Math.ceil(total / 3)
    const q1_end = perCol
    const q2_end = Math.min(total, perCol * 2)
    return [
      createMcqColumn('col-3-a4', `س${q2_end + 1} إلى س${total}`, q2_end + 1, total, 0),
      createMcqColumn('col-2-a4', `س${q1_end + 1} إلى س${q2_end}`, q1_end + 1, q2_end, 40.5),
      createMcqColumn('col-1-a4', `س1 إلى س${q1_end}`, 1, q1_end, 81),
    ]
  }

  if (total <= 40) {
    const perCol = Math.ceil(total / 4)
    const c1 = perCol
    const c2 = Math.min(total, perCol * 2)
    const c3 = Math.min(total, perCol * 3)
    return [
      createMcqColumn('col-4-a4', `س${c3 + 1} إلى س${total}`, c3 + 1, total, 0),
      createMcqColumn('col-3-a4', `س${c2 + 1} إلى س${c3}`, c2 + 1, c3, 27),
      createTfColumn('col-2-a4', `س${c1 + 1} إلى س${c2}`, c1 + 1, c2, 54),
      createTfColumn('col-1-a4', `س1 إلى س${c1}`, 1, c1, 81),
    ]
  }

  return [
    createMcqColumn('col-4-a4', 'س36 إلى س50', 36, 50, 0),
    createMcqColumn('col-3-a4', 'س21 إلى س35', 21, 35, 27),
    createTfColumn('col-2-a4', 'س11 إلى س20', 11, 20, 54),
    createTfColumn('col-1-a4', 'س1 إلى س10', 1, 10, 81),
  ]
})

const effectiveRowSpacing = computed(() => {
  if (props.rowSpacing && props.rowSpacing > 0 && props.rowSpacing < 6.5) {
    const maxRows = Math.max(...columnsConfig.value.map(c => c.totalQuestions), 10)
    if (maxRows * props.rowSpacing > 105) {
      return Math.max(3.8, Math.floor((105 / maxRows) * 10) / 10)
    }
    return props.rowSpacing
  }
  const maxRows = Math.max(...columnsConfig.value.map(c => c.totalQuestions), 10)
  return Math.max(3.8, Math.min(5.4, Math.floor((100 / maxRows) * 10) / 10))
})

const effectiveRowSpacingA4 = computed(() => {
  const maxRows = Math.max(...columnsConfigA4.value.map(c => c.totalQuestions), 10)
  return Math.max(4.5, Math.min(12.8, Math.floor((210 / maxRows) * 10) / 10))
})

const absenceOptions = [
  { label: 'غائب', x: 192 },
  { label: 'غش', x: 179 },
  { label: 'شغب', x: 166 },
  { label: 'تلفون', x: 153 },
  { label: 'أخرى', x: 140 },
]

function getBubbleState(q: number, choice: string): string {
  const ans = props.studentAnswers[q]
  if (ans === undefined || ans === null || ans === '') return 'empty'

  if (typeof ans === 'string') {
    if (ans === choice) return 'filled'

    // Equivalency mapping across numbering schemes:
    const numIdx = ['1', '2', '3', '4', '5'].indexOf(choice)
    const arIdx = ['أ', 'ب', 'ج', 'د', 'هـ'].indexOf(choice)
    const enIdx = ['A', 'B', 'C', 'D', 'E'].indexOf(choice)
    const choiceIdx = numIdx !== -1 ? numIdx : (arIdx !== -1 ? arIdx : enIdx)

    const ansNumIdx = ['1', '2', '3', '4', '5'].indexOf(ans)
    const ansArIdx = ['أ', 'ب', 'ج', 'د', 'هـ'].indexOf(ans)
    const ansEnIdx = ['A', 'B', 'C', 'D', 'E'].indexOf(ans)
    const ansIdx = ansNumIdx !== -1 ? ansNumIdx : (ansArIdx !== -1 ? ansArIdx : ansEnIdx)

    if (choiceIdx !== -1 && choiceIdx === ansIdx) return 'filled'

    // True/False equivalency:
    const trueVariants = ['صح', 'ص', 'T', 'True', 'true', '1', '✓']
    const falseVariants = ['خطأ', 'خ', 'F', 'False', 'false', '2', '✗']
    if (trueVariants.includes(choice) && trueVariants.includes(ans)) return 'filled'
    if (falseVariants.includes(choice) && falseVariants.includes(ans)) return 'filled'

    return 'empty'
  }

  if (typeof ans === 'object') {
    if (ans[choice] === 'filled' || ans[choice] === true) return 'filled'
    for (const [k, v] of Object.entries(ans)) {
      if (v === 'filled' || v === true) {
        if (k === choice) return 'filled'
      }
    }
  }

  return 'empty'
}

function isCorrectChoice(q: number, choice: string): boolean {
  if (!props.showInspectionOverlay) return false
  const correct = props.answerKey[q]
  if (!correct) return false
  if (correct === choice) return true

  const numIdx = ['1', '2', '3', '4', '5'].indexOf(choice)
  const arIdx = ['أ', 'ب', 'ج', 'د', 'هـ'].indexOf(choice)
  const enIdx = ['A', 'B', 'C', 'D', 'E'].indexOf(choice)
  const choiceIdx = numIdx !== -1 ? numIdx : (arIdx !== -1 ? arIdx : enIdx)

  const corrNumIdx = ['1', '2', '3', '4', '5'].indexOf(correct)
  const corrArIdx = ['أ', 'ب', 'ج', 'د', 'هـ'].indexOf(correct)
  const corrEnIdx = ['A', 'B', 'C', 'D', 'E'].indexOf(correct)
  const corrIdx = corrNumIdx !== -1 ? corrNumIdx : (corrArIdx !== -1 ? corrArIdx : corrEnIdx)

  if (choiceIdx !== -1 && choiceIdx === corrIdx) return true

  const trueVariants = ['صح', 'ص', 'T', 'True', 'true', '1', '✓']
  const falseVariants = ['خطأ', 'خ', 'F', 'False', 'false', '2', '✗']
  if (trueVariants.includes(choice) && trueVariants.includes(correct)) return true
  if (falseVariants.includes(choice) && falseVariants.includes(correct)) return true

  return false
}

function isBubbleCorrect(q: number, choice: string): boolean | null {
  if (!props.showInspectionOverlay) return null
  const state = getBubbleState(q, choice)
  if (state === 'filled') {
    return isCorrectChoice(q, choice)
  }
  return null
}

function handleBubbleClick(q: number, choice: string) {
  if (props.interactive) {
    emit('bubble-click', q, choice)
  }
}
</script>

<template>
  <!-- ══════════════════════════════════════════════════════════════════════════════ -->
  <!-- ── AUTHENTIC YEMENI MINISTRY ANSWER SHEET (A5: 210×148.5mm | A4: 297×210mm) ── -->
  <!-- ── Exact same ISO 1:√2 authentic design; A4 Landscape prints 1:1 on standard  ── -->
  <!-- ── A4 printers and grades seamlessly via 4-corner Homography in OpenCV OMR!   ── -->
  <!-- ══════════════════════════════════════════════════════════════════════════════ -->
  <svg
    ref="svgSheetRef"
    xmlns="http://www.w3.org/2000/svg"
    xmlns:xlink="http://www.w3.org/1999/xlink"
    viewBox="0 0 210 148.5"
    :width="layoutMode === 'full_a4' ? '297mm' : '210mm'"
    :height="layoutMode === 'full_a4' ? '210mm' : '148.5mm'"
    class="yemeni-ministry-sheet-svg"
    :class="layoutMode === 'full_a4' ? 'a4-landscape-sheet' : 'a5-sheet'"
    dir="rtl"
    style="background: #ffffff; display: block; margin: 0 auto; user-select: none; max-width: 100%; aspect-ratio: 210 / 148.5;"
  >
    <!-- Outer Printable Border (Crisp Hairline Ministry Frame) -->
    <rect x="4" y="4" width="202" height="140.5" fill="#ffffff" stroke="#000000" stroke-width="0.4" />

    <!-- Four Corner Optical Fiducials (Authentic Ministry Hollow-Center 5.5x5.5mm Squares: 85.4% fill, 100% OpenCV compatible) -->
    <g class="fiducial-marks">
      <g v-for="f in fiducialsA5" :key="f.id">
        <rect :x="f.x" :y="f.y" width="5.5" height="5.5" fill="#000000" />
        <rect :x="f.x + 1.7" :y="f.y + 1.7" width="2.1" height="2.1" fill="#ffffff" />
      </g>
    </g>

    <!-- Top Dual Real Scannable Code-128 Barcodes (Exact Original Ministry Positions along Top Edge) -->
    <g id="top-barcodes-a5">
      <!-- Top-Left Barcode: Encodes Sheet/Model Code (e.g. 7P.1N300001) -->
      <image
        v-if="topLeftBarcodeDataUrl"
        :href="topLeftBarcodeDataUrl"
        x="17.0"
        y="6.8"
        width="44.0"
        height="4.4"
        preserveAspectRatio="none"
      />
      <!-- Top-Right Barcode: Encodes Seat / Full Barcode Value -->
      <image
        v-if="barcodeDataUrl"
        :href="barcodeDataUrl"
        x="108.0"
        y="6.8"
        width="54.0"
        height="4.4"
        preserveAspectRatio="none"
      />
    </g>

    <!-- ── Right Side: Authentic Student Information Card (Crisp Hairline 0.25mm Ministry Borders — Zero Double-Thick Stacking!) ── -->
    <g id="student-info-card-a5">
      <!-- Single Unified Outer Frame for Entire Card (x=136..198, y=19.5..85.5) -->
      <rect x="136" y="19.5" width="62" height="66.0" fill="#ffffff" stroke="#000000" stroke-width="0.32" />

      <!-- 1. Header Band (y=19.5..35.0) -->
      <line x1="136" y1="35.0" x2="198" y2="35.0" stroke="#000000" stroke-width="0.24" />
      <template v-if="resolvedEmblemSrc">
        <line x1="176" y1="19.5" x2="176" y2="35.0" stroke="#000000" stroke-width="0.22" />
        <!-- Emblem (Right Side: x=176 to 198, width=22mm) -->
        <image :href="resolvedEmblemSrc" :xlink:href="resolvedEmblemSrc" x="177.2" y="20.2" width="19.6" height="14.0" preserveAspectRatio="xMidYMid meet" />
        <!-- Ministry / Institution Official Calligraphy & Lines (Left Side: x=136 to 176, width=40mm, center=156) -->
        <image
          v-if="isRepublicCalligraphy"
          href="/yemen_calligraphy.svg"
          xlink:href="/yemen_calligraphy.svg"
          x="139.0"
          y="19.9"
          width="34.0"
          height="4.8"
          preserveAspectRatio="xMidYMid meet"
        />
        <text v-else x="156.0" y="23.4" :font-size="fitCellFontSize(republicName, 22, 2.6, 1.5)" font-weight="700" text-anchor="middle" font-family="'MinistryArabic', 'Cairo', 'Tajawal', sans-serif">{{ republicName }}</text>
        <text x="156.0" y="27.8" :font-size="fitCellFontSize(ministryName, 36, 2.55, 1.6)" font-weight="700" text-anchor="middle" font-family="'MinistryArabic', 'Cairo', 'Tajawal', sans-serif">{{ ministryName }}</text>
        <text x="156.0" y="30.9" :font-size="fitCellFontSize(sectorName, 30, 2.35, 1.55)" font-weight="700" text-anchor="middle" font-family="'MinistryArabic', 'Cairo', 'Tajawal', sans-serif">{{ sectorName }}</text>
        <text x="156.0" y="34.0" :font-size="fitCellFontSize(committeeName, 30, 2.35, 1.55)" font-weight="700" text-anchor="middle" font-family="'MinistryArabic', 'Cairo', 'Tajawal', sans-serif">{{ committeeName }}</text>
      </template>
      <template v-else>
        <!-- Full-width Official Text without Emblem (x=136 to 198, centered at 167.0) -->
        <image
          v-if="isRepublicCalligraphy"
          href="/yemen_calligraphy.svg"
          xlink:href="/yemen_calligraphy.svg"
          x="147.0"
          y="19.9"
          width="40.0"
          height="5.0"
          preserveAspectRatio="xMidYMid meet"
        />
        <text v-else x="167.0" y="23.4" :font-size="fitCellFontSize(republicName, 32, 2.7, 1.6)" font-weight="700" text-anchor="middle" font-family="'MinistryArabic', 'Cairo', 'Tajawal', sans-serif">{{ republicName }}</text>
        <text x="167.0" y="27.8" :font-size="fitCellFontSize(ministryName, 40, 2.7, 1.7)" font-weight="700" text-anchor="middle" font-family="'MinistryArabic', 'Cairo', 'Tajawal', sans-serif">{{ ministryName }}</text>
        <text x="167.0" y="30.9" :font-size="fitCellFontSize(sectorName, 40, 2.45, 1.6)" font-weight="700" text-anchor="middle" font-family="'MinistryArabic', 'Cairo', 'Tajawal', sans-serif">{{ sectorName }}</text>
        <text x="167.0" y="34.0" :font-size="fitCellFontSize(committeeName, 40, 2.45, 1.6)" font-weight="700" text-anchor="middle" font-family="'MinistryArabic', 'Cairo', 'Tajawal', sans-serif">{{ committeeName }}</text>
      </template>

      <!-- 2. Title Banner Band (y=35.0..41.5) -->
      <line x1="136" y1="41.5" x2="198" y2="41.5" stroke="#000000" stroke-width="0.24" />
      <text
        x="167.0"
        y="38.15"
        :font-size="fitCellFontSize(examStageTitle, 40, 2.55, 1.85)"
        font-weight="700"
        stroke="#000000"
        stroke-width="0.11"
        paint-order="stroke fill"
        text-anchor="middle"
        font-family="'MinistryArabic', 'Cairo', 'Tajawal', sans-serif"
      >
        {{ examStageTitle }}
      </text>
      <text
        x="167.0"
        y="40.7"
        :font-size="fitCellFontSize(displayExamYearFormatted, 38, 2.15, 1.6)"
        font-weight="700"
        stroke="#000000"
        stroke-width="0.08"
        paint-order="stroke fill"
        text-anchor="middle"
        font-family="'MinistryArabic', 'Cairo', 'Tajawal', sans-serif"
      >
        {{ displayExamYearFormatted }}
      </text>

      <!-- 3. Metadata Table (4 Rows: y=41.5..57.5) -->
      <line x1="187" y1="41.5" x2="187" y2="69.0" stroke="#000000" stroke-width="0.22" />
      <line x1="136" y1="45.5" x2="198" y2="45.5" stroke="#000000" stroke-width="0.22" />
      <line x1="136" y1="49.5" x2="198" y2="49.5" stroke="#000000" stroke-width="0.22" />
      <line x1="136" y1="53.5" x2="198" y2="53.5" stroke="#000000" stroke-width="0.22" />
      <line x1="136" y1="57.5" x2="198" y2="57.5" stroke="#000000" stroke-width="0.24" />

      <!-- Row 1: المادة -->
      <text x="192.5" y="44.2" :font-size="fitCellFontSize(labelSubject, 6, 1.5, 0.9)" font-weight="bold" text-anchor="middle" font-family="'MinistryArabic', 'Cairo', Arial, sans-serif">{{ labelSubject }}</text>
      <text x="161.5" y="44.3" :font-size="fitCellFontSize(examSubject, 24, 2.2, 1.2)" font-weight="bold" text-anchor="middle" font-family="'MinistryArabic', 'Cairo', Arial, sans-serif">{{ examSubject }}</text>

      <!-- Row 2: المحافظة والمديرية -->
      <text x="192.5" y="48.2" :font-size="fitCellFontSize(labelGovernorate, 6, 1.4, 0.9)" font-weight="bold" text-anchor="middle" font-family="'MinistryArabic', 'Cairo', Arial, sans-serif">{{ labelGovernorate }}</text>
      <text x="179.5" y="48.2" :font-size="fitCellFontSize(governorate, 8, 1.6, 1.0)" text-anchor="middle" font-family="'MinistryArabic', 'Cairo', Arial, sans-serif">{{ governorate }}</text>
      <line x1="172" y1="45.5" x2="172" y2="49.5" stroke="#000000" stroke-width="0.22" />
      <text x="166.0" y="48.2" :font-size="fitCellFontSize(labelDirectorate, 6, 1.4, 0.9)" font-weight="bold" text-anchor="middle" font-family="'MinistryArabic', 'Cairo', Arial, sans-serif">{{ labelDirectorate }}</text>
      <line x1="160" y1="45.5" x2="160" y2="49.5" stroke="#000000" stroke-width="0.22" />
      <text x="148.0" y="48.2" :font-size="fitCellFontSize(directorate, 15, 1.6, 1.0)" text-anchor="middle" font-family="'MinistryArabic', 'Cairo', Arial, sans-serif">{{ directorate }}</text>

      <!-- Row 3: المركز -->
      <text x="192.5" y="52.2" :font-size="fitCellFontSize(labelCenter, 6, 1.4, 0.9)" font-weight="bold" text-anchor="middle" font-family="'MinistryArabic', 'Cairo', Arial, sans-serif">{{ labelCenter }}</text>
      <text x="161.5" y="52.2" :font-size="fitCellFontSize(displayCenterName, 26, 1.8, 1.1)" text-anchor="middle" font-family="'MinistryArabic', 'Cairo', Arial, sans-serif">{{ displayCenterName }}</text>

      <!-- Row 4: رقم المركز والمظروف -->
      <text x="192.5" y="56.2" :font-size="fitCellFontSize(labelCenterCode, 6, 1.3, 0.85)" font-weight="bold" text-anchor="middle" font-family="'MinistryArabic', 'Cairo', Arial, sans-serif">{{ labelCenterCode }}</text>
      <text x="175.5" y="56.2" :font-size="fitCellFontSize(centerCode, 10, 2.2, 1.2)" font-weight="bold" text-anchor="middle" font-family="'Courier New', monospace">{{ centerCode }}</text>
      <line x1="164" y1="53.5" x2="164" y2="57.5" stroke="#000000" stroke-width="0.22" />
      <text x="157.0" y="56.2" :font-size="fitCellFontSize(labelEnvelope, 6, 1.3, 0.85)" font-weight="bold" text-anchor="middle" font-family="'MinistryArabic', 'Cairo', Arial, sans-serif">{{ labelEnvelope }}</text>
      <line x1="150" y1="53.5" x2="150" y2="57.5" stroke="#000000" stroke-width="0.22" />
      <text x="143.0" y="56.2" :font-size="fitCellFontSize(envelopeNo, 6, 2.2, 1.2)" font-weight="bold" text-anchor="middle" font-family="'Courier New', monospace">{{ envelopeNo }}</text>

      <!-- 4. Student Name Row (y=57.5..69.0) -->
      <line x1="136" y1="69.0" x2="198" y2="69.0" stroke="#000000" stroke-width="0.24" />
      <text x="192.5" y="64.2" font-size="1.75" font-weight="bold" text-anchor="middle" font-family="'MinistryArabic', 'Cairo', Arial, sans-serif">الاسم:</text>
      <text x="161.5" y="64.2" :font-size="fitCellFontSize(studentName, 26, 2.35, 1.45)" font-weight="bold" text-anchor="middle" font-family="'MinistryArabic', 'Cairo', Arial, sans-serif">
        {{ studentName }}
      </text>

      <!-- 5. Seat Number + Serial Number (x=136..180) | Student Photo Box (x=180..198) -->
      <line x1="180" y1="69.0" x2="180" y2="85.5" stroke="#000000" stroke-width="0.24" />
      <line x1="136" y1="80.5" x2="180" y2="80.5" stroke="#000000" stroke-width="0.22" />
      <line x1="158" y1="80.5" x2="158" y2="85.5" stroke="#000000" stroke-width="0.22" />

      <text x="158.0" y="72.4" :font-size="fitCellFontSize(labelSeatNumber, 18, 2.0, 1.3)" font-weight="bold" text-anchor="middle" font-family="'MinistryArabic', 'Cairo', Arial, sans-serif">{{ labelSeatNumber }}</text>
      <text x="158.0" y="78.8" font-size="5.6" font-weight="bold" font-family="'Arial', sans-serif" letter-spacing="0.8" text-anchor="middle">
        {{ seatNumber }}
      </text>

      <text x="169.0" y="84.1" :font-size="fitCellFontSize(labelSerialNumber, 12, 1.9, 1.2)" font-weight="bold" text-anchor="middle" font-family="'MinistryArabic', 'Cairo', Arial, sans-serif">{{ labelSerialNumber }}</text>
      <text x="147.0" y="84.2" font-size="2.7" font-weight="bold" text-anchor="middle" font-family="'Courier New', monospace">{{ displaySerialNumber }}</text>

      <!-- Right Photo / Marker Box (x=180..198, y=69.0..85.5) -->
      <image
        v-if="studentPhoto"
        :href="studentPhoto"
        :xlink:href="studentPhoto"
        x="180.5"
        y="69.5"
        width="17"
        height="15.5"
        preserveAspectRatio="xMidYMid slice"
      />
      <polygon v-else points="181.5,84.5 187.5,84.5 181.5,78.5" fill="#000000" />

      <!-- 8. Absence Status Circles (Cleanly below the card, y: 88 to 95) -->
      <g id="absence-status-row">
        <g
          v-for="status in absenceOptions"
          :key="status.label"
          class="cursor-pointer"
          @click="emit('absence-click', status.label)"
        >
          <circle
            :cx="status.x"
            cy="90.5"
            r="2.1"
            fill="#ffffff"
            stroke="#000000"
            stroke-width="0.5"
          />
          <circle
            v-if="absenceStatus === status.label"
            :cx="status.x"
            cy="90.5"
            r="1.5"
            fill="#000000"
          />
          <text
            :x="status.x"
            y="94.6"
            font-size="1.7"
            text-anchor="middle"
            font-family="'Cairo', Arial, sans-serif"
          >
            {{ status.label }}
          </text>
        </g>
      </g>
    </g>

    <!-- ── Left Side: Dynamic Unbordered Question Columns (Matches Official Scan) ── -->
    <g id="omr-questions-grid-a5">
      <g
        v-for="col in columnsConfig"
        :key="col.id"
        :transform="`translate(${col.x}, 20)`"
      >
        <!-- Column Header Labels (Pure Typography, Open Style, RTL Order) -->
        <text
          v-for="h in col.headers"
          :key="h.label + '-' + h.x"
          :x="h.x"
          y="0"
          font-size="2.4"
          font-weight="bold"
          text-anchor="middle"
          dominant-baseline="central"
          alignment-baseline="central"
          font-family="'Cairo', Arial, sans-serif"
          fill="#000000"
        >
          {{ h.label }}
        </text>

        <!-- Question Rows (Uniform 5.0mm Pitch, No Table Outlines) -->
        <g
          v-for="rowIdx in col.totalQuestions"
          :key="col.startQ + rowIdx - 1"
          :transform="`translate(0, ${rowIdx * effectiveRowSpacing})`"
        >
          <!-- Question Number on the RIGHT -->
          <text
            :x="col.qNumX"
            y="0"
            font-size="2.5"
            font-weight="bold"
            text-anchor="middle"
            dominant-baseline="central"
            alignment-baseline="central"
            font-family="'Cairo', Arial, sans-serif"
            fill="#000000"
          >
            {{ col.startQ + rowIdx - 1 }}
          </text>

          <!-- Choice Bubbles -->
          <g
            v-for="cp in col.choicePositions"
            :key="cp.choice"
            :transform="`translate(${cp.x}, 0)`"
            class="bubble-group"
            :class="{ 'cursor-pointer': interactive }"
            @click="handleBubbleClick(col.startQ + rowIdx - 1, cp.choice)"
          >
            <!-- Filled / Shaded Bubble: Solid Black Circle -->
            <circle
              v-if="getBubbleState(col.startQ + rowIdx - 1, cp.choice) === 'filled'"
              cx="0"
              cy="0"
              :r="bubbleRadius"
              fill="#000000"
            />
            <!-- Empty Bubble: Thin Circle with Number or Letter perfectly centered -->
            <g v-else>
              <circle
                cx="0"
                cy="0"
                :r="bubbleRadius"
                fill="#ffffff"
                stroke="#000000"
                stroke-width="0.5"
              />
              <text
                x="0"
                y="0"
                :font-size="cp.label.length > 1 ? 1.5 : (bubbleRadius * 0.95)"
                font-weight="bold"
                text-anchor="middle"
                dominant-baseline="central"
                alignment-baseline="central"
                font-family="'Cairo', Arial, sans-serif"
                fill="#000000"
                style="user-select: none; pointer-events: none;"
              >
                {{ cp.label }}
              </text>
            </g>

            <!-- Inspection Feedback Overlay -->
            <circle
              v-if="isBubbleCorrect(col.startQ + rowIdx - 1, cp.choice) === true"
              cx="0"
              cy="0"
              :r="bubbleRadius + 0.6"
              fill="none"
              stroke="#10b981"
              stroke-width="0.8"
            />
            <circle
              v-else-if="isBubbleCorrect(col.startQ + rowIdx - 1, cp.choice) === false"
              cx="0"
              cy="0"
              :r="bubbleRadius + 0.6"
              fill="none"
              stroke="#ef4444"
              stroke-width="0.8"
            />
          </g>
        </g>
      </g>
    </g>

    <!-- ── Bottom Control Zone: Authentic Ministry Bar (Single Divider Only — Matches Real Scan 100%) ── -->
    <g id="bottom-instructions-barcodes-a5">
      <!-- Outer Rectangle (Crisp Hairline Ministry Frame: 0.30mm) -->
      <rect x="12" y="111.5" width="163" height="21.5" fill="#ffffff" stroke="#000000" stroke-width="0.3" />

      <!-- LEFT HALF (x=12 to 96, NO internal divider between Barcode/No-Phone and 'غير المعتمدة') -->
      <!-- Far Left (x=13.5..48.5): No-Mobile-Phone Icon ON TOP + Long Horizontal 1D Barcode ON BOTTOM -->
      <g transform="translate(13.5, 112.5)">
        <!-- Authentic No-Mobile-Phone Icon centered above the barcode -->
        <g transform="translate(17.0, 6.8)">
          <circle cx="0" cy="0" r="5.3" fill="#ffffff" stroke="#000000" stroke-width="1.25" />
          <!-- Phone Body -->
          <rect x="-1.9" y="-3.2" width="3.8" height="6.4" rx="0.55" fill="#000000" />
          <rect x="-1.3" y="-2.3" width="2.6" height="4.1" fill="#ffffff" />
          <circle cx="0" cy="2.45" r="0.34" fill="#ffffff" />
          <!-- Diagonal Prohibition Slash -->
          <line x1="-3.7" y1="-3.7" x2="3.7" y2="3.7" stroke="#000000" stroke-width="1.35" />
        </g>
        <!-- Long Horizontal 1D Linear Barcode at bottom (exact real Ministry proportions) -->
        <image
          v-if="barcodeDataUrl"
          :href="barcodeDataUrl"
          x="0.5"
          y="13.5"
          width="33.0"
          height="5.6"
          preserveAspectRatio="none"
        />
      </g>

      <!-- 'غير المعتمدة' 8 Invalid Shading Examples (2 Rows × 4 Columns, x=49.5 to 95.0) -->
      <text x="72.2" y="114.6" font-size="1.95" font-weight="bold" text-anchor="middle" font-family="'MinistryArabic', 'Cairo', Arial, sans-serif">غـير المعـــــــــتمدة</text>

      <!-- Top Row (y=119.3): الخطأ | الصح | المصغر | الجزئي (left to right — crisp vector X overlapping bottom-left rim!) -->
      <g transform="translate(54.5, 119.2)">
        <circle cx="0" cy="0" r="2.0" fill="#ffffff" stroke="#000000" stroke-width="0.28" />
        <line x1="-0.9" y1="-0.9" x2="0.9" y2="0.9" stroke="#000000" stroke-width="0.45" stroke-linecap="round" />
        <line x1="0.9" y1="-0.9" x2="-0.9" y2="0.9" stroke="#000000" stroke-width="0.45" stroke-linecap="round" />
        <!-- Bold Vector Reject X -->
        <path d="M -2.5 0.5 L -0.9 2.1 M -0.9 0.5 L -2.5 2.1" stroke="#000000" stroke-width="0.5" stroke-linecap="round" />
        <text x="0" y="3.55" font-size="1.25" font-weight="bold" text-anchor="middle" font-family="'MinistryArabic', Arial, sans-serif">الخطأ</text>
      </g>
      <g transform="translate(66.2, 119.2)">
        <circle cx="0" cy="0" r="2.0" fill="#ffffff" stroke="#000000" stroke-width="0.28" />
        <path d="M -0.95 0.1 L -0.15 0.95 L 1.15 -0.85" fill="none" stroke="#000000" stroke-width="0.48" stroke-linecap="round" stroke-linejoin="round" />
        <path d="M -2.5 0.5 L -0.9 2.1 M -0.9 0.5 L -2.5 2.1" stroke="#000000" stroke-width="0.5" stroke-linecap="round" />
        <text x="0" y="3.55" font-size="1.25" font-weight="bold" text-anchor="middle" font-family="'MinistryArabic', Arial, sans-serif">الصح</text>
      </g>
      <g transform="translate(77.9, 119.2)">
        <circle cx="0" cy="0" r="2.0" fill="#ffffff" stroke="#000000" stroke-width="0.28" />
        <circle cx="0" cy="0" r="0.88" fill="#000000" />
        <path d="M -2.5 0.5 L -0.9 2.1 M -0.9 0.5 L -2.5 2.1" stroke="#000000" stroke-width="0.5" stroke-linecap="round" />
        <text x="0" y="3.55" font-size="1.25" font-weight="bold" text-anchor="middle" font-family="'MinistryArabic', Arial, sans-serif">المصغر</text>
      </g>
      <g transform="translate(89.6, 119.2)">
        <circle cx="0" cy="0" r="2.0" fill="#ffffff" stroke="#000000" stroke-width="0.28" />
        <!-- Bottom Crescent Fill -->
        <path d="M -1.8 0.55 A 2.0 2.0 0 0 0 1.8 0.55 A 2.1 1.4 0 0 0 -1.8 0.55 Z" fill="#000000" />
        <path d="M -2.5 0.5 L -0.9 2.1 M -0.9 0.5 L -2.5 2.1" stroke="#000000" stroke-width="0.5" stroke-linecap="round" />
        <text x="0" y="3.55" font-size="1.25" font-weight="bold" text-anchor="middle" font-family="'MinistryArabic', Arial, sans-serif">الجزئي</text>
      </g>

      <!-- Bottom Row (y=127.5): المثقوبة | بالمصحح | القصاصات | الجزئي (left to right) -->
      <g transform="translate(54.5, 127.5)">
        <circle cx="0" cy="0" r="2.0" fill="#ffffff" stroke="#000000" stroke-width="0.28" />
        <!-- Punctured Hole Tear -->
        <polygon points="0,-1.45 1.35,-0.25 0.7,1.35 -0.95,1.2 -1.35,-0.45" fill="#374151" stroke="#000000" stroke-width="0.22" />
        <path d="M -2.5 0.5 L -0.9 2.1 M -0.9 0.5 L -2.5 2.1" stroke="#000000" stroke-width="0.5" stroke-linecap="round" />
        <text x="0" y="3.55" font-size="1.25" font-weight="bold" text-anchor="middle" font-family="'MinistryArabic', Arial, sans-serif">المثقوبة</text>
      </g>
      <g transform="translate(66.2, 127.5)">
        <circle cx="0" cy="0" r="2.0" fill="#ffffff" stroke="#000000" stroke-width="0.28" stroke-dasharray="2.5 1.8" />
        <path d="M -2.5 0.5 L -0.9 2.1 M -0.9 0.5 L -2.5 2.1" stroke="#000000" stroke-width="0.5" stroke-linecap="round" />
        <text x="0" y="3.55" font-size="1.25" font-weight="bold" text-anchor="middle" font-family="'MinistryArabic', Arial, sans-serif">بالمصحح</text>
      </g>
      <g transform="translate(77.9, 127.5)">
        <circle cx="0" cy="0" r="2.0" fill="#d1d5db" stroke="#000000" stroke-width="0.28" />
        <path d="M -1.5 -0.6 L 1.4 0.9 M -1.4 0.7 L 1.5 -0.8 M -0.8 -1.4 L 0.9 1.4 M -1.2 1.2 L 1.2 -1.2" stroke="#111827" stroke-width="0.25" />
        <path d="M -2.5 0.5 L -0.9 2.1 M -0.9 0.5 L -2.5 2.1" stroke="#000000" stroke-width="0.5" stroke-linecap="round" />
        <text x="0" y="3.55" font-size="1.25" font-weight="bold" text-anchor="middle" font-family="'MinistryArabic', Arial, sans-serif">القصاصات</text>
      </g>
      <g transform="translate(89.6, 127.5)">
        <circle cx="0" cy="0" r="2.0" fill="#ffffff" stroke="#000000" stroke-width="0.28" />
        <!-- Right Side Crescent Fill -->
        <path d="M 0.45 -1.9 A 2.0 2.0 0 0 1 0.45 1.9 A 1.5 2.0 0 0 1 0.45 -1.9 Z" fill="#000000" />
        <path d="M -2.5 0.5 L -0.9 2.1 M -0.9 0.5 L -2.5 2.1" stroke="#000000" stroke-width="0.5" stroke-linecap="round" />
        <text x="0" y="3.55" font-size="1.25" font-weight="bold" text-anchor="middle" font-family="'MinistryArabic', Arial, sans-serif">الجزئي</text>
      </g>

      <!-- SINGLE INTERNAL VERTICAL DIVIDER (Crisp Hairline 0.26mm) -->
      <line x1="96.0" y1="111.5" x2="96.0" y2="133.0" stroke="#000000" stroke-width="0.26" />

      <!-- RIGHT HALF (x=96 to 175, NO divider between 'المعتمدة' and Instructions!) -->
      <!-- 'المعتمدة' Large Filled Circle (x=97..111) -->
      <text x="104.0" y="115.4" font-size="2.0" font-weight="bold" text-anchor="middle" font-family="'MinistryArabic', 'Cairo', Arial, sans-serif">{{ instructionCorrectLabel || 'المعتمدة' }}</text>
      <circle cx="104.0" cy="124.2" r="4.8" fill="#000000" />
      <circle cx="104.0" cy="124.2" r="5.6" fill="none" stroke="#000000" stroke-width="0.38" />

      <!-- 4 Official Numbered Ministry Instructions (Balanced Vertical & Horizontal Padding — Zero Border Touch!) -->
      <foreignObject x="111.5" y="113.5" width="62.5" height="18.8" style="overflow: visible;">
        <div
          xmlns="http://www.w3.org/1999/xhtml"
          dir="rtl"
          style="font-family: 'MinistryArabic', 'Cairo', Tahoma, sans-serif; font-size: 1.8px; font-weight: 700; line-height: 1.38; color: #000000; text-align: right; margin: 0; padding: 0.4px 2.2px 0.4px 1.0px; box-sizing: border-box;"
        >
          <div>{{ instruction1 }}</div>
          <div>{{ instruction2 }}</div>
          <div>{{ instruction3 }}</div>
          <div>{{ instruction4 }}</div>
        </div>
      </foreignObject>

      <!-- Standalone Enlarged 2D QR Code on the Far Right (x=178.5 to 198, y=112.0 to 131.5) -->
      <g transform="translate(178.5, 112.0)">
        <rect x="0" y="0" width="19.5" height="19.5" fill="#ffffff" stroke="#000000" stroke-width="0.45" />
        <image
          v-if="qrDataUrl"
          :href="qrDataUrl"
          x="0.75"
          y="0.75"
          width="18.0"
          height="18.0"
          preserveAspectRatio="xMidYMid meet"
        />
      </g>
    </g>
  </svg>
</template>

<style>
@font-face {
  font-family: 'MinistryArabic';
  src: url('/fonts/MinistryArabic-Regular.ttf') format('truetype');
  font-weight: 400;
  font-style: normal;
  font-display: swap;
}
@font-face {
  font-family: 'MinistryArabic';
  src: url('/fonts/MinistryArabic-Bold.ttf') format('truetype');
  font-weight: 700;
  font-style: normal;
  font-display: swap;
}
</style>

<style scoped>
.yemeni-ministry-sheet-svg {
  filter: drop-shadow(0 6px 18px rgba(0,0,0,0.12));
  max-width: 100%;
}
.yemeni-ministry-sheet-svg.a5-sheet {
  width: 210mm;
  height: 148.5mm;
  aspect-ratio: 210 / 148.5;
}
.yemeni-ministry-sheet-svg.a4-landscape-sheet {
  width: 297mm;
  height: 210mm;
  aspect-ratio: 297 / 210;
}
.cursor-pointer {
  cursor: pointer;
}
.bubble-group:hover circle {
  filter: brightness(0.9);
}
</style>
