/**
 * Official Yemeni Ministry Question Paper Layout & Measurement Engine.
 *
 * Calibrated directly against 3,665 authentic Ministry question images (Grades 9 & 12):
 *   - All Ministry images share a master canvas width of 700 px @ 96 DPI = 185.208 mm.
 *   - Question index column = 9.80 mm (5.03% of 195.0 mm table width).
 *   - Question content / full-image column = 185.20 mm (94.97% of 195.0 mm table width).
 *   - Each of the 4 MCQ option blocks occupies exactly 25% of 185.20 mm:
 *       * Option number cell (1..4) = 3.30% of content = 3.13% of total table (6.11 mm)
 *       * Option text cell          = 21.70% of content = 20.61% of total table (40.19 mm)
 *   - Result: vertical dividers in HTML text rows align to 0.0 mm with Ministry image rows.
 */

import QRCode from 'qrcode'
import { sanitizeHtml } from '@/utils/sanitizeHtml'
import { parseScientificMarkup } from '@/utils/scientificRenderer'
import settings from '../../../settings'

export type PaperDensity = 'normal' | 'compact' | 'ultra'

export type QuestionRenderMode =
  | 'full_image_tf'
  | 'text_tf'
  | 'full_image_mcq'
  | 'shared_figure_mcq'
  | 'inline_diagram_mcq'
  | 'text_mcq'
  | 'essay'

export interface PaperOption {
  id?: string | number
  orderIndex?: number
  letter?: string
  arabic_letter?: string
  text?: string
  image?: string | null
  isTrue?: boolean
}

export interface PaperQuestionInput {
  id?: string | number
  orderId?: string | number
  orderIndex: number
  displayOrder?: number
  content?: string | null
  sectionHeader?: string | null
  section_header?: string | null
  questionType?: string | null
  assignedMark?: number | null
  image?: string | null
  figure?: string | null
  options?: PaperOption[]
  isTrue?: boolean | null
  answerText?: string | null
}

export interface NormalizedPaperQuestion extends PaperQuestionInput {
  displayOrder: number
  resolvedImage: string
  resolvedSectionHeader: string
  renderMode: QuestionRenderMode
  normalizedOptions: Array<{
    letter: string
    text: string
    image: string
  }>
  markValue: number
}

export const PAPER_SPECS = Object.freeze({
  A4_WIDTH_MM: 210,
  A4_HEIGHT_MM: 297,
  A3_WIDTH_MM: 420,
  A3_HEIGHT_MM: 297,
  PAGE_MARGIN_Y_MM: 1.5,
  PAGE_MARGIN_X_MM: 2.0,
  A3_GUTTER_MM: 2.5,
  FRAME_INNER_WIDTH_MM: 206.0,
  INDEX_COL_MM: 9.8,
  CONTENT_COL_MM: 185.2,
  // Exact percentages summing to 100% of table width
  COL_PCT_INDEX: '5.03%',
  COL_PCT_OPT_NUM: '3.13%',
  COL_PCT_OPT_TEXT: '20.61%',
  // Available vertical height inside one 294mm A4 panel frame (strict single-sheet A3 guarantee)
  PANEL_USABLE_HEIGHT_MM: 292.5,
})

const AUTO_IMAGE_PLACEHOLDER_RE = /^(سؤال\s+مصو[ّ]?ر|صورة\s+السؤال|question\s+image|image\s+question)(\s*[\(\[]?\s*\d+\s*[\)\]]?)?\s*[:.]?$/i
const PLACEHOLDER_OPT_LABELS = new Set(['أ', 'ب', 'ج', 'د', 'هـ', 'ه', '1', '2', '3', '4', 'a', 'b', 'c', 'd', 'خيار 1', 'خيار 2', 'خيار 3', 'خيار 4'])
const SHARED_FIGURE_HEADER_RE = /(خريط|تأمل|الشكل\s+التالي|الشكل\s+المقابل|الرسم\s+التالي|الجدول\s+التالي|انظر\s+الشكل|figure|map|diagram)/i

/**
 * Resolves any backend/staged/relative media path into a browser-loadable URL,
 * preserving JWT query auth when hitting `/media/`.
 */
export function resolvePaperMediaUrl(rawPath?: string | null): string {
  if (!rawPath || typeof rawPath !== 'string') return ''
  const path = rawPath.trim()
  if (!path) return ''
  if (path.startsWith('data:') || path.startsWith('blob:')) return path

  let cleanUrl = path
  if (!path.startsWith('http://') && !path.startsWith('https://')) {
    const normalizedPath = path.startsWith('/media/')
      ? path
      : path.startsWith('media/')
        ? `/${path}`
        : `/media/${path.replace(/^\/+/, '')}`
    const base = (settings?.url || '').replace(/\/+$/, '')
    cleanUrl = base ? `${base}${normalizedPath}` : normalizedPath
  }

  const isSensitiveMedia = /\/media\/(uploads|pages|original)\//i.test(cleanUrl)
  if (typeof window !== 'undefined' && isSensitiveMedia && !cleanUrl.includes('token=')) {
    const token =
      localStorage.getItem('token') ||
      localStorage.getItem('access_token') ||
      sessionStorage.getItem('token') ||
      sessionStorage.getItem('access_token') ||
      ''
    if (token) {
      cleanUrl = `${cleanUrl}${cleanUrl.includes('?') ? '&' : '?'}token=${encodeURIComponent(token)}`
    }
  }
  return cleanUrl
}

export function stripHtmlTags(html?: string | null): string {
  if (!html) return ''
  return String(html)
    .replace(/<[^>]+>/g, ' ')
    .replace(/&nbsp;/gi, ' ')
    .replace(/\s+/g, ' ')
    .trim()
}

export function isTrueFalseType(qType?: string | null): boolean {
  const s = String(qType || '').toLowerCase()
  return s.includes('true') || s.includes('false') || s.includes('صح') || s.includes('خطأ') || s === 'tf'
}

export function isEssayType(qType?: string | null): boolean {
  const s = String(qType || '').toLowerCase()
  return (
    s.includes('essay') ||
    s.includes('short answer') ||
    s.includes('fill') ||
    s.includes('مقالي') ||
    s.includes('حفظ') ||
    s.includes('تعبير') ||
    s.includes('إنشاء') ||
    s.includes('تسميع')
  )
}

function areOptionsPurePlaceholders(options?: PaperOption[]): boolean {
  if (!options || options.length === 0) return true
  return options.every((opt) => {
    if (opt?.image) return false
    const t = stripHtmlTags(opt?.text).toLowerCase()
    return !t || PLACEHOLDER_OPT_LABELS.has(t)
  })
}

/**
 * Classifies a question into one of the 7 exact rendering modes so text, full-image
 * Ministry cards, shared maps, compact diagrams, and essay prompts each render
 * millimeter-accurately with zero duplication.
 */
export function classifyPaperQuestion(
  q: PaperQuestionInput,
  displayOrder: number,
  imageAspectMap?: Record<string, number>
): NormalizedPaperQuestion {
  const resolvedImage = resolvePaperMediaUrl(q.image || q.figure || '')
  const resolvedSectionHeader = String(q.sectionHeader || q.section_header || '').trim()
  const plainText = stripHtmlTags(q.content)
  const hasRealText = plainText.length > 0 && !AUTO_IMAGE_PLACEHOLDER_RE.test(plainText)
  const markValue = Number(q.assignedMark ?? 1) || 1

  const rawOptions = Array.isArray(q.options) ? q.options : []
  const normalizedOptions = rawOptions.slice(0, 4).map((opt, idx) => ({
    letter: opt?.arabic_letter || opt?.letter || String(idx + 1),
    text: opt?.text || '',
    image: resolvePaperMediaUrl(opt?.image || ''),
  }))

  let renderMode: QuestionRenderMode

  if (isEssayType(q.questionType)) {
    renderMode = 'essay'
  } else if (isTrueFalseType(q.questionType)) {
    renderMode = resolvedImage && !hasRealText ? 'full_image_tf' : 'text_tf'
  } else if (resolvedImage && !hasRealText && areOptionsPurePlaceholders(rawOptions)) {
    // Full Ministry positional image card (Q#-#-#-.PNG): stem + 1|2|3|4 options baked inside 700px image
    renderMode = 'full_image_mcq'
  } else if (resolvedImage) {
    const aspect = imageAspectMap?.[resolvedImage] || 0
    const isSharedMap =
      (resolvedSectionHeader && SHARED_FIGURE_HEADER_RE.test(resolvedSectionHeader)) ||
      aspect >= 2.2
    renderMode = isSharedMap ? 'shared_figure_mcq' : 'inline_diagram_mcq'
  } else {
    renderMode = 'text_mcq'
  }

  return {
    ...q,
    displayOrder,
    resolvedImage,
    resolvedSectionHeader,
    renderMode,
    normalizedOptions,
    markValue,
  }
}

export function isLtrText(text?: string | null): boolean {
  if (!text) return false
  const clean = String(text).replace(/^<p>/i, '').replace(/<\/p>$/i, '').trim()
  const hasArabic = /[\u0600-\u06FF]/.test(clean)
  const hasMathOrLatin = /[a-zA-Z0-9^=+\-*/_()\\%π]/.test(clean)
  return !hasArabic && hasMathOrLatin
}

/**
 * Formats True/False question content cleanly for the authentic 2-column Ministry TF table:
 * strips ANY pre-existing leading parens (with spaces, nbsp, or bidi marks) BEFORE formatting,
 * then prepends ONE single crisp `(   )` prefix — guaranteeing zero `( ) ( )` duplication.
 */
export function formatTfContent(content?: string | null, isEnglish = false): string {
  if (!content) return ''
  // Strip outer <p> wrapper and any leading empty parens `(   )` / `(&nbsp;)` / `) (`
  let raw = String(content)
    .replace(/^<p[^>]*>/i, '')
    .replace(/<\/p>$/i, '')
    .replace(/^[\s\u00A0\u200E\u200F\u202A-\u202E]*/, '')
    .replace(/^(?:(?:&nbsp;|\s)*[\(\)][\s\u00A0]*(?:&nbsp;|\s)*[\(\)][\s\u00A0]*)+/i, '')
    .trim()

  const formatted = formatQuestionContent(raw, isEnglish)
  if (!formatted) return ''
  if (isEnglish) {
    return `<span class="tf-inline-paren">(&nbsp;&nbsp;)</span> ${formatted}`
  }
  return `<span class="tf-inline-paren">(&nbsp;&nbsp;&nbsp;)</span> ${formatted}`
}

const SCIENTIFIC_OR_QURAN_RE = /(\[\[quran|﴿|\$[^$\n]+\$|\$\$[\s\S]+\$\$|```)/

export function formatQuestionContent(content?: string | null, isEnglish = false): string {
  if (!content) return ''
  let clean = String(content).replace(/^<p[^>]*>/i, '').replace(/<\/p>$/i, '').trim()
  if (SCIENTIFIC_OR_QURAN_RE.test(clean)) {
    return parseScientificMarkup(clean)
  }
  if (isEnglish) {
    return sanitizeHtml(clean)
  }
  // Require at least one Latin letter or digit inside (...) so empty spaces `(    )` are never wrapped
  clean = clean.replace(
    /\(([A-Za-z0-9\s,._+\-*/%&]*[A-Za-z0-9][A-Za-z0-9\s,._+\-*/%&]*)\)/g,
    '&rlm;<span class="latin-term" dir="ltr">($1)</span>&rlm;'
  )
  clean = clean.replace(/([A-Za-z0-9\)\}\]»”"]|<\/strong>|<\/b>|<\/span>)\s*(؟|\?)/g, '$1&rlm;&nbsp;؟&rlm;')
  return sanitizeHtml(clean)
}

export function formatOptionContent(text?: string | null, isEnglish = false): string {
  if (!text) return ''
  let clean = String(text).replace(/^<p[^>]*>/i, '').replace(/<\/p>$/i, '').trim()
  if (SCIENTIFIC_OR_QURAN_RE.test(clean)) {
    return parseScientificMarkup(clean)
  }
  if (isEnglish) {
    return sanitizeHtml(clean)
  }
  clean = clean.replace(
    /\(([A-Za-z0-9\s,._+\-*/%&]*[A-Za-z0-9][A-Za-z0-9\s,._+\-*/%&]*)\)/g,
    '&rlm;<span class="latin-term" dir="ltr">($1)</span>&rlm;'
  )
  return sanitizeHtml(clean)
}

/**
 * Formats the authentic Ministry essay header bar (e.g. `سؤال الحفظ : درجة السؤال ( 4 درجات ) .`).
 */
export function buildEssayHeaderTitle(essayQuestions: NormalizedPaperQuestion[], subjectName = '', isEnglish = false): string {
  const totalEssayMarks = essayQuestions.reduce((sum, q) => sum + (Number(q.markValue) || 0), 0)
  const firstHeader = essayQuestions[0]?.resolvedSectionHeader || ''
  if (firstHeader && firstHeader.length >= 6) {
    return firstHeader
  }
  if (isEnglish) {
    return `Essay Question : (${totalEssayMarks} points)`
  }
  const sub = subjectName.toLowerCase()
  const label = sub.includes('قرآن') || sub.includes('قران')
    ? 'سؤال الحفظ'
    : sub.includes('عربي') || sub.includes('لغة')
      ? 'سؤال التعبير'
      : 'السؤال المقالي'
  const markWord = totalEssayMarks === 1 ? 'درجة واحدة' : totalEssayMarks === 2 ? 'درجتان' : `${totalEssayMarks} درجات`
  return `${label} : درجة السؤال ( ${markWord} ) .`
}

/**
 * Generates a crisp black-on-white QR code Data URL for the official Ministry header.
 */
export async function generateHeaderQrDataUrl(payload: string): Promise<string> {
  const text = (payload || 'MOE-YE-EXAM').trim()
  try {
    return await QRCode.toDataURL(text, {
      width: 140,
      margin: 1,
      errorCorrectionLevel: 'M',
      color: { dark: '#000000', light: '#ffffff' },
    })
  } catch {
    return ''
  }
}

/**
 * Computes exact split index between Page 1 (Right column) and Page 2 (Left column)
 * using real measured DOM heights of every block and every MCQ question.
 */
export function computeAutoFitSplit(params: {
  usablePageHeightPx: number
  page1FixedTopPx: number
  mcqHeightsPx: number[]
  page2FixedBottomPx: number
}): { splitIndex: number; recommendedDensity: PaperDensity; fitsTwoPages: boolean; totalOverflowRatio: number } {
  const { usablePageHeightPx, page1FixedTopPx, mcqHeightsPx, page2FixedBottomPx } = params
  const totalMcq = mcqHeightsPx.length
  if (totalMcq === 0) {
    return { splitIndex: 0, recommendedDensity: 'normal', fitsTwoPages: true, totalOverflowRatio: 1 }
  }

  // Can everything fit comfortably on Page 1 alone?
  const allMcqPx = mcqHeightsPx.reduce((a, b) => a + b, 0)
  if (page1FixedTopPx + allMcqPx + page2FixedBottomPx <= usablePageHeightPx) {
    return { splitIndex: totalMcq, recommendedDensity: 'normal', fitsTwoPages: true, totalOverflowRatio: 1 }
  }

  // Pack Page 1 up to its exact physical millimeter budget (leave 2px safety margin)
  const safetyBufferPx = 2
  const p1Budget = Math.max(0, usablePageHeightPx - page1FixedTopPx - safetyBufferPx)

  let acc1 = 0
  let splitIdx = 0
  for (let i = 0; i < totalMcq; i++) {
    const h = mcqHeightsPx[i] || 32
    if (acc1 + h <= p1Budget) {
      acc1 += h
      splitIdx = i + 1
    } else {
      break
    }
  }

  // Measure Page 2 height with the remaining MCQs + essay
  const acc2 = mcqHeightsPx.slice(splitIdx).reduce((a, b) => a + b, 0) + page2FixedBottomPx
  const fitsTwoPages = acc2 <= usablePageHeightPx - safetyBufferPx
  const totalContentPx = page1FixedTopPx + allMcqPx + page2FixedBottomPx
  const totalOverflowRatio = totalContentPx / Math.max(1, 2 * (usablePageHeightPx - safetyBufferPx))

  let recommendedDensity: PaperDensity = 'normal'
  if (!fitsTwoPages) {
    recommendedDensity = totalOverflowRatio > 1.08 ? 'ultra' : 'compact'
  }

  return { splitIndex: splitIdx, recommendedDensity, fitsTwoPages, totalOverflowRatio }
}
