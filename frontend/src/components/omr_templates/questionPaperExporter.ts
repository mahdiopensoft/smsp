/**
 * High-Resolution Image (300 DPI PNG) & Exact-Millimeter Print-Ready PDF Exporter
 * for the Official Yemeni Ministry Question Paper.
 *
 * Uses the browser's native Blink/Gecko SVG <foreignObject> rendering engine with
 * embedded Base64 @font-face ('MinistryArabic') and embedded Base64 images so that:
 *   - Arabic RTL shaping, ligatures, diacritics, and mathematical figures are 100% native
 *     (zero html2canvas Arabic disconnection bugs).
 *   - Vector 'yemen_calligraphy.svg', 0.5pt hairlines, 1.35pt banner borders, watermarks,
 *     and edge-to-edge full-question images render at true 300 DPI.
 *   - PDF output carries exact ISO physical /MediaBox dimensions:
 *       * A3 Landscape: 420 × 297 mm (1190.55 × 841.89 pt) — single spread sheet
 *       * A4 Portrait : 210 × 297 mm ( 595.28 × 841.89 pt) — 1 or 2 pages
 */

import { saveAs } from 'file-saver'
import { buildOfficialQuestionPaperSharedCss } from './questionPaperPrintStyles'

export interface PaperExportOptions {
  /** Base filename without extension */
  filenameBase: string
  /** Whether the target paper is an A3 Landscape 2-column spread */
  isA3: boolean
  /** Output resolution in DPI (default: 300 for print-shop & WhatsApp clarity) */
  dpi?: number
}

export interface PaperExportResult {
  pages: number
  widthPx: number
  heightPx: number
  widthMm: number
  heightMm: number
  dpi: number
  formatLabel: string
}

const MM_TO_CSS_PX = 96 / 25.4
const MM_TO_PDF_PT = 72 / 25.4
const DEFAULT_EXPORT_DPI = 300
// Classic Windows Paint rejects 32-bit RGBA bitmaps above ~256 MB (67.1M px) or >8192 px textures
const MAX_SAFE_PNG_PIXELS = 55_000_000
const MAX_SAFE_PNG_DIMENSION = 8192

function clampSafePngDpi(widthMm: number, heightMm: number, requestedDpi: number): number {
  const baseDpi = Math.max(72, Math.round(requestedDpi || DEFAULT_EXPORT_DPI))
  const pxW = Math.round((widthMm * baseDpi) / 25.4)
  const pxH = Math.round((heightMm * baseDpi) / 25.4)
  if (pxW <= MAX_SAFE_PNG_DIMENSION && pxH <= MAX_SAFE_PNG_DIMENSION && pxW * pxH <= MAX_SAFE_PNG_PIXELS) {
    return baseDpi
  }
  const maxSideMm = Math.max(widthMm, heightMm)
  const dimCappedDpi = Math.floor((MAX_SAFE_PNG_DIMENSION * 25.4) / maxSideMm)
  const areaCappedDpi = Math.floor(Math.sqrt(MAX_SAFE_PNG_PIXELS / ((widthMm / 25.4) * (heightMm / 25.4))))
  return Math.max(150, Math.min(baseDpi, dimCappedDpi, areaCappedDpi))
}

const imageDataUrlCache = new Map<string, string>()
const crispInkDataUrlCache = new Map<string, string>()
let cachedFontCssPromise: Promise<{ regularDataUrl: string; boldDataUrl: string; uthmaniDataUrl: string }> | null = null

// Precomputed laser-print crisp-ink tone curve (maps <=105 -> 0 pure black, >=215 -> 255 pure white)
const CRISP_INK_LUT = new Uint8ClampedArray(256)
for (let v = 0; v < 256; v++) {
  if (v <= 105) CRISP_INK_LUT[v] = 0
  else if (v >= 215) CRISP_INK_LUT[v] = 255
  else CRISP_INK_LUT[v] = Math.round(((v - 105) * 255) / (215 - 105))
}

/**
 * Supersamples monochrome Ministry 700px question cards (3x) and snaps fuzzy anti-aliased
 * gray fringes to razor-sharp jet-black ink on pure white paper. Automatically skips colored diagrams.
 */
async function enhanceMonochromeQuestionCard(cacheKey: string, dataUrl: string): Promise<{ dataUrl: string; enhanced: boolean }> {
  const cached = crispInkDataUrlCache.get(cacheKey)
  if (cached) return { dataUrl: cached, enhanced: true }
  if (!dataUrl.startsWith('data:image/png') && !dataUrl.startsWith('data:image/jpeg') && !dataUrl.startsWith('data:image/webp')) {
    return { dataUrl, enhanced: false }
  }

  try {
    const img = new Image()
    await new Promise<void>((resolve, reject) => {
      img.onload = () => resolve()
      img.onerror = () => reject(new Error('Image decode failed'))
      img.src = dataUrl
    })
    if (!img.naturalWidth || !img.naturalHeight || img.naturalWidth > 1800) {
      return { dataUrl, enhanced: false }
    }

    // 1. Sample original pixels to verify it's monochrome ink (not a colored diagram/map)
    const probeCanvas = document.createElement('canvas')
    probeCanvas.width = Math.min(img.naturalWidth, 350)
    probeCanvas.height = Math.max(1, Math.round((img.naturalHeight * probeCanvas.width) / img.naturalWidth))
    const pCtx = probeCanvas.getContext('2d', { willReadFrequently: true })
    if (!pCtx) return { dataUrl, enhanced: false }
    pCtx.drawImage(img, 0, 0, probeCanvas.width, probeCanvas.height)
    const pData = pCtx.getImageData(0, 0, probeCanvas.width, probeCanvas.height).data
    let chromaSum = 0
    let sampleCount = 0
    for (let i = 0; i < pData.length; i += 16) {
      const r = pData[i]
      const g = pData[i + 1]
      const b = pData[i + 2]
      chromaSum += Math.abs(r - g) + Math.abs(g - b)
      sampleCount++
    }
    if (sampleCount > 0 && chromaSum / sampleCount > 12) {
      // Colored figure/diagram — preserve natural colors
      return { dataUrl, enhanced: false }
    }

    // 2. Upscale 3x with high-quality interpolation, then apply crisp-ink S-curve LUT
    const scale = 3
    const outW = img.naturalWidth * scale
    const outH = img.naturalHeight * scale
    const canvas = document.createElement('canvas')
    canvas.width = outW
    canvas.height = outH
    const ctx = canvas.getContext('2d', { willReadFrequently: true })
    if (!ctx) return { dataUrl, enhanced: false }

    ctx.fillStyle = '#ffffff'
    ctx.fillRect(0, 0, outW, outH)
    ctx.imageSmoothingEnabled = true
    ctx.imageSmoothingQuality = 'high'
    ctx.drawImage(img, 0, 0, outW, outH)

    const imgData = ctx.getImageData(0, 0, outW, outH)
    const px = imgData.data
    for (let i = 0; i < px.length; i += 4) {
      const lum = (px[i] * 77 + px[i + 1] * 150 + px[i + 2] * 29) >> 8
      const sharp = CRISP_INK_LUT[lum]
      px[i] = sharp
      px[i + 1] = sharp
      px[i + 2] = sharp
      px[i + 3] = 255
    }
    ctx.putImageData(imgData, 0, 0)

    const enhancedUrl = canvas.toDataURL('image/png')
    crispInkDataUrlCache.set(cacheKey, enhancedUrl)
    return { dataUrl: enhancedUrl, enhanced: true }
  } catch {
    return { dataUrl, enhanced: false }
  }
}

function blobToDataUrl(blob: Blob): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onloadend = () => resolve(String(reader.result || ''))
    reader.onerror = () => reject(reader.error || new Error('FileReader failed'))
    reader.readAsDataURL(blob)
  })
}

async function fetchAsDataUrlCached(url: string): Promise<string> {
  if (!url || url.startsWith('data:')) return url
  const fullUrl = url.startsWith('http') ? url : `${window.location.origin}${url.startsWith('/') ? '' : '/'}${url}`
  const existing = imageDataUrlCache.get(fullUrl)
  if (existing) return existing

  try {
    const resp = await fetch(fullUrl)
    if (!resp.ok) return url
    const blob = await resp.blob()
    const dataUrl = await blobToDataUrl(blob)
    if (dataUrl) {
      imageDataUrlCache.set(fullUrl, dataUrl)
      return dataUrl
    }
  } catch (err) {
    console.warn('[questionPaperExporter] Could not inline resource:', fullUrl, err)
  }
  return url
}

async function loadEmbeddedFonts(): Promise<{ regularDataUrl: string; boldDataUrl: string; uthmaniDataUrl: string }> {
  if (!cachedFontCssPromise) {
    cachedFontCssPromise = Promise.all([
      fetchAsDataUrlCached('/fonts/MinistryArabic-Regular.ttf'),
      fetchAsDataUrlCached('/fonts/MinistryArabic-Bold.ttf'),
      fetchAsDataUrlCached('/fonts/UthmanicHafs.ttf'),
    ]).then(([regularDataUrl, boldDataUrl, uthmaniDataUrl]) => ({ regularDataUrl, boldDataUrl, uthmaniDataUrl }))
  }
  return cachedFontCssPromise
}

async function inlineCloneImages(root: HTMLElement): Promise<void> {
  const imgs = Array.from(root.querySelectorAll<HTMLImageElement>('img'))
  const BATCH_SIZE = 10
  for (let i = 0; i < imgs.length; i += BATCH_SIZE) {
    const batch = imgs.slice(i, i + BATCH_SIZE)
    await Promise.all(
      batch.map(async (img) => {
        const src = img.getAttribute('src') || ''
        if (src) {
          let inlined = src.startsWith('data:') ? src : await fetchAsDataUrlCached(src)
          if (img.classList.contains('q-full-image') && inlined.startsWith('data:')) {
            const res = await enhanceMonochromeQuestionCard(src, inlined)
            inlined = res.dataUrl
            if (res.enhanced) {
              img.classList.add('crisp-enhanced')
            }
          }
          img.setAttribute('src', inlined)
        }
        // Remove lazy-loading hints so SVG image decodes immediately
        img.removeAttribute('loading')
      })
    )
  }
}

function uint8ToBase64(bytes: Uint8Array): string {
  const CHUNK = 0x8000
  let binary = ''
  for (let i = 0; i < bytes.length; i += CHUNK) {
    const slice = bytes.subarray(i, Math.min(i + CHUNK, bytes.length))
    binary += String.fromCharCode.apply(null, Array.from(slice))
  }
  return btoa(binary)
}

function utf8ToBase64(str: string): string {
  const bytes = new TextEncoder().encode(str)
  return uint8ToBase64(bytes)
}

function dataUrlToUint8Array(dataUrl: string): Uint8Array {
  if (!dataUrl || dataUrl === 'data:,' || !dataUrl.includes(',')) {
    throw new Error('Failed to encode canvas image payload')
  }
  const commaIdx = dataUrl.indexOf(',')
  const base64 = dataUrl.slice(commaIdx + 1)
  if (!base64) {
    throw new Error('Empty canvas image payload')
  }
  const binary = atob(base64)
  const out = new Uint8Array(binary.length)
  for (let i = 0; i < binary.length; i++) {
    out[i] = binary.charCodeAt(i)
  }
  return out
}

function buildExportEmbeddedCss(opts: {
  isA3: boolean
  isLtr: boolean
  regularFontUrl: string
  boldFontUrl: string
  uthmaniFontUrl?: string
}): string {
  const { isA3, isLtr, regularFontUrl, boldFontUrl, uthmaniFontUrl = '' } = opts
  let shared = buildOfficialQuestionPaperSharedCss()
  if (regularFontUrl.startsWith('data:')) {
    shared = shared.replace(/url\(['"]?\/fonts\/MinistryArabic-Regular\.ttf['"]?\)/g, `url('${regularFontUrl}')`)
  }
  if (boldFontUrl.startsWith('data:')) {
    shared = shared.replace(/url\(['"]?\/fonts\/MinistryArabic-Bold\.ttf['"]?\)/g, `url('${boldFontUrl}')`)
  }
  if (uthmaniFontUrl.startsWith('data:')) {
    shared = shared.replace(/url\(['"]?\/fonts\/UthmanicHafs\.ttf['"]?\)/g, `url('${uthmaniFontUrl}')`)
  }

  return `
    *, *::before, *::after {
      box-sizing: border-box;
      -webkit-print-color-adjust: exact !important;
      print-color-adjust: exact !important;
    }
    html, body {
      margin: 0 !important;
      padding: 0 !important;
      background: #ffffff !important;
      color: #000000 !important;
      direction: ${isLtr ? 'ltr' : 'rtl'};
    }
    .export-sheet-root {
      width: ${isA3 ? '420mm' : '210mm'} !important;
      height: 297mm !important;
      padding: 1.5mm 2mm !important;
      margin: 0 !important;
      background: #ffffff !important;
      overflow: hidden !important;
      direction: ${isLtr ? 'ltr' : 'rtl'};
    }
    .d-print-none, .measure-sandbox-hidden, .action-bar, .developer-diagnostics-card, .a4-page-footer, button, .v-btn {
      display: none !important;
    }
    .yemeni-official-question-paper {
      width: 100% !important;
      max-width: 100% !important;
      margin: 0 !important;
      padding: 0 !important;
      box-shadow: none !important;
      background: #ffffff !important;
    }
    .exam-sheet-frame {
      width: 100% !important;
      height: 294mm !important;
      max-height: 294mm !important;
      display: grid !important;
      grid-template-columns: ${isA3 ? '1fr 1fr' : '1fr'} !important;
      gap: 2.5mm !important;
      align-items: stretch !important;
      overflow: hidden !important;
    }
    .exam-sheet-frame.columns-one {
      display: block !important;
      width: 100% !important;
      margin: 0 auto !important;
    }
    .a4-pages-wrapper {
      display: block !important;
      gap: 0 !important;
      width: 100% !important;
    }
    .a4-sheet-page {
      width: 100% !important;
      height: 294mm !important;
      max-height: 294mm !important;
      padding: 0 !important;
      margin: 0 !important;
      border: none !important;
      box-shadow: none !important;
      display: flex !important;
      flex-direction: column !important;
      overflow: hidden !important;
      background: #ffffff !important;
    }
    .text-center { text-align: center !important; }
    .text-start { text-align: start !important; }
    .text-end { text-align: end !important; }
    .font-weight-bold { font-weight: 700 !important; }
    .font-weight-black { font-weight: 900 !important; }
    .font-mono { font-family: Arial, monospace, sans-serif !important; }
    .w-100 { width: 100% !important; }
    ${shared}
  `
}

async function renderPageNodeToCanvas(params: {
  pageNode: HTMLElement
  embeddedCss: string
  widthMm: number
  heightMm: number
  dpi: number
  isLtr: boolean
}): Promise<HTMLCanvasElement> {
  const { pageNode, embeddedCss, widthMm, heightMm, dpi, isLtr } = params
  const logicalPxW = Math.round(widthMm * MM_TO_CSS_PX)
  const logicalPxH = Math.round(heightMm * MM_TO_CSS_PX)
  const targetPxW = Math.round((widthMm * dpi) / 25.4)
  const targetPxH = Math.round((heightMm * dpi) / 25.4)

  // Wrap cloned sheet inside a strictly sized XHTML container matching exact mm dimensions
  const xhtmlWrapper = document.createElement('div')
  xhtmlWrapper.setAttribute('xmlns', 'http://www.w3.org/1999/xhtml')
  xhtmlWrapper.setAttribute('dir', isLtr ? 'ltr' : 'rtl')
  xhtmlWrapper.setAttribute('lang', isLtr ? 'en' : 'ar')
  xhtmlWrapper.className = 'export-sheet-root'
  xhtmlWrapper.appendChild(pageNode)

  const serializer = new XMLSerializer()
  let serializedBody = serializer.serializeToString(xhtmlWrapper)
  // Guard against accidental invalid control chars inside text nodes
  // eslint-disable-next-line no-control-regex
  serializedBody = serializedBody.replace(/[\x00-\x08\x0B\x0C\x0E-\x1F]/g, '')

  const safeCss = embeddedCss.replace(/]]>/g, ']]&gt;')

  const svgMarkup = [
    `<svg xmlns="http://www.w3.org/2000/svg" width="${targetPxW}" height="${targetPxH}" viewBox="0 0 ${logicalPxW} ${logicalPxH}">`,
    `<foreignObject x="0" y="0" width="${logicalPxW}" height="${logicalPxH}">`,
    `<div xmlns="http://www.w3.org/1999/xhtml" style="width:${logicalPxW}px;height:${logicalPxH}px;margin:0;padding:0;background:#ffffff;overflow:hidden;">`,
    `<style><![CDATA[${safeCss}]]></style>`,
    serializedBody,
    `</div>`,
    `</foreignObject>`,
    `</svg>`,
  ].join('')

  const svgDataUrl = `data:image/svg+xml;base64,${utf8ToBase64(svgMarkup)}`

  const img = new Image()
  img.decoding = 'sync'
  await new Promise<void>((resolve, reject) => {
    img.onload = () => resolve()
    img.onerror = (err) => reject(new Error(`Failed to render high-resolution SVG sheet: ${String(err)}`))
    img.src = svgDataUrl
  })
  if (typeof img.decode === 'function') {
    try {
      await img.decode()
    } catch {
      // Already loaded via onload
    }
  }
  // Allow embedded base64 sub-images and @font-face inside foreignObject one paint cycle to settle
  await new Promise((r) => setTimeout(r, 90))

  const canvas = document.createElement('canvas')
  canvas.width = targetPxW
  canvas.height = targetPxH
  const ctx = canvas.getContext('2d')
  if (!ctx) throw new Error('Canvas 2D context is unavailable')

  ctx.fillStyle = '#ffffff'
  ctx.fillRect(0, 0, targetPxW, targetPxH)
  ctx.imageSmoothingEnabled = true
  ctx.imageSmoothingQuality = 'high'
  ctx.drawImage(img, 0, 0, targetPxW, targetPxH)

  return canvas
}

async function renderOfficialPaperCanvases(
  targetEl: HTMLElement,
  options: PaperExportOptions
): Promise<{
  canvases: HTMLCanvasElement[]
  widthMm: number
  heightMm: number
  dpi: number
  formatLabel: string
}> {
  const dpi = options.dpi ?? DEFAULT_EXPORT_DPI
  const isLtr = (targetEl.getAttribute('dir') || '').toLowerCase() === 'ltr'
  const isA3 = options.isA3 === true
  const widthMm = isA3 ? 420 : 210
  const heightMm = 297
  const formatLabel = isA3 ? 'A3 عرضي (420×297 مم)' : 'A4 طولي (210×297 مم)'

  const clonedRoot = targetEl.cloneNode(true) as HTMLElement
  clonedRoot
    .querySelectorAll('.d-print-none, .measure-sandbox-hidden, .action-bar, .a4-page-footer, button, .v-btn')
    .forEach((el) => el.remove())

  // Load fonts & inline all images in parallel
  const [{ regularDataUrl, boldDataUrl, uthmaniDataUrl }] = await Promise.all([
    loadEmbeddedFonts(),
    inlineCloneImages(clonedRoot),
  ])

  const embeddedCss = buildExportEmbeddedCss({
    isA3,
    isLtr,
    regularFontUrl: regularDataUrl,
    boldFontUrl: boldDataUrl,
    uthmaniFontUrl: uthmaniDataUrl,
  })

  const pageNodes: HTMLElement[] = []

  if (isA3) {
    pageNodes.push(clonedRoot)
  } else {
    const a4Pages = Array.from(clonedRoot.querySelectorAll<HTMLElement>('.a4-sheet-page'))
    if (a4Pages.length > 0) {
      for (const pageEl of a4Pages) {
        // Recreate root wrapper with exact classes & inline CSS vars (--paper-img-scale)
        const pageShell = document.createElement('div')
        pageShell.className = clonedRoot.className
        pageShell.setAttribute('dir', clonedRoot.getAttribute('dir') || (isLtr ? 'ltr' : 'rtl'))
        const rootStyle = clonedRoot.getAttribute('style')
        if (rootStyle) pageShell.setAttribute('style', rootStyle)

        const wrapper = document.createElement('div')
        wrapper.className = 'a4-pages-wrapper'
        wrapper.appendChild(pageEl)
        pageShell.appendChild(wrapper)
        pageNodes.push(pageShell)
      }
    } else {
      pageNodes.push(clonedRoot)
    }
  }

  const canvases: HTMLCanvasElement[] = []
  for (const node of pageNodes) {
    const canvas = await renderPageNodeToCanvas({
      pageNode: node,
      embeddedCss,
      widthMm,
      heightMm,
      dpi,
      isLtr,
    })
    canvases.push(canvas)
  }

  return { canvases, widthMm, heightMm, dpi, formatLabel }
}

/**
 * Pure standards-compliant ISO 32000-1 PDF 1.4 builder embedding JPEG pages
 * at exact physical millimeter dimensions (/MediaBox in PDF points).
 */
function buildExactSizePdfFromCanvases(
  canvases: HTMLCanvasElement[],
  widthMm: number,
  heightMm: number,
  jpegQuality = 0.96
): Uint8Array {
  const encoder = new TextEncoder()
  const wPt = (widthMm * MM_TO_PDF_PT).toFixed(2)
  const hPt = (heightMm * MM_TO_PDF_PT).toFixed(2)

  const pageJpegs = canvases.map((canvas) => {
    if (!canvas.width || !canvas.height) {
      throw new Error('Cannot build PDF from an empty canvas page')
    }
    const jpegUrl = canvas.toDataURL('image/jpeg', jpegQuality)
    if (!jpegUrl.startsWith('data:image/jpeg')) {
      throw new Error('Browser did not return valid JPEG page data for PDF')
    }
    const bytes = dataUrlToUint8Array(jpegUrl)
    if (bytes.length < 4 || bytes[0] !== 0xff || bytes[1] !== 0xd8) {
      throw new Error('Invalid JPEG stream header generated for PDF')
    }
    return {
      width: canvas.width,
      height: canvas.height,
      bytes,
    }
  })

  const chunks: Uint8Array[] = []
  let byteOffset = 0
  const pushBytes = (arr: Uint8Array) => {
    chunks.push(arr)
    byteOffset += arr.length
  }
  const pushStr = (s: string) => pushBytes(encoder.encode(s))

  // PDF 1.4 binary header
  pushBytes(new Uint8Array([0x25, 0x50, 0x44, 0x46, 0x2d, 0x31, 0x2e, 0x34, 0x0a, 0x25, 0xe2, 0xe3, 0xcf, 0xd3, 0x0a]))

  const offsets: number[] = [0] // index 0 = free entry
  const totalObjects = 2 + pageJpegs.length * 3
  const kidsRefs = pageJpegs.map((_, idx) => `${3 + idx * 3} 0 R`).join(' ')

  // Object 1: Catalog
  offsets.push(byteOffset)
  pushStr(`1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n`)

  // Object 2: Pages tree
  offsets.push(byteOffset)
  pushStr(`2 0 obj\n<< /Type /Pages /Count ${pageJpegs.length} /Kids [ ${kidsRefs} ] >>\nendobj\n`)

  // Page objects (3 objects per page: Page, Content stream, Image XObject)
  pageJpegs.forEach((img, idx) => {
    const pageObj = 3 + idx * 3
    const contentObj = pageObj + 1
    const imgObj = pageObj + 2

    // Page
    offsets.push(byteOffset)
    pushStr(
      `${pageObj} 0 obj\n` +
        `<< /Type /Page /Parent 2 0 R /MediaBox [0 0 ${wPt} ${hPt}] ` +
        `/Resources << /ProcSet [ /PDF /ImageC ] /XObject << /Im0 ${imgObj} 0 R >> >> /Contents ${contentObj} 0 R >>\n` +
        `endobj\n`
    )

    // Content stream (draw image filling 100% of exact physical MediaBox)
    const contentStream = `q\n${wPt} 0 0 ${hPt} 0 0 cm\n/Im0 Do\nQ\n`
    const contentBytes = encoder.encode(contentStream)
    offsets.push(byteOffset)
    pushStr(`${contentObj} 0 obj\n<< /Length ${contentBytes.length} >>\nstream\n`)
    pushBytes(contentBytes)
    pushStr(`endstream\nendobj\n`)

    // JPEG Image XObject (/DCTDecode lossless passthrough of JPEG bytes)
    offsets.push(byteOffset)
    pushStr(
      `${imgObj} 0 obj\n` +
        `<< /Type /XObject /Subtype /Image /Width ${img.width} /Height ${img.height} ` +
        `/ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length ${img.bytes.length} >>\n` +
        `stream\n`
    )
    pushBytes(img.bytes)
    pushStr(`\nendstream\nendobj\n`)
  })

  // XRef table
  const xrefOffset = byteOffset
  pushStr(`xref\n0 ${totalObjects + 1}\n`)
  pushStr(`0000000000 65535 f \n`)
  for (let i = 1; i <= totalObjects; i++) {
    const offStr = String(offsets[i]).padStart(10, '0')
    pushStr(`${offStr} 00000 n \n`)
  }

  // Trailer
  pushStr(
    `trailer\n<< /Size ${totalObjects + 1} /Root 1 0 R >>\n` +
      `startxref\n${xrefOffset}\n%%EOF\n`
  )

  // Concatenate into single Uint8Array
  const totalLen = chunks.reduce((sum, c) => sum + c.length, 0)
  const pdf = new Uint8Array(totalLen)
  let pos = 0
  for (const c of chunks) {
    pdf.set(c, pos)
    pos += c.length
  }
  return pdf
}

function canvasToPngBlob(canvas: HTMLCanvasElement): Promise<Blob> {
  return new Promise((resolve, reject) => {
    canvas.toBlob((blob) => {
      if (blob) resolve(blob)
      else reject(new Error('Failed to encode high-resolution PNG image'))
    }, 'image/png')
  })
}

function sanitizeFilename(name: string): string {
  return (name || 'ورقة_الأسئلة')
    .replace(/[\\/:*?"<>|]+/g, '_')
    .replace(/\s+/g, '_')
    .replace(/_+/g, '_')
    .replace(/^_|_$/g, '')
}

/**
 * Download Official Question Paper as Ultra-High-Resolution PNG (300 DPI).
 * - A3 mode: downloads 1 single full spread image (4961 × 3508 px).
 * - A4 mode: downloads each A4 page cleanly at 2480 × 3508 px.
 */
export async function exportOfficialQuestionPaperImage(
  targetEl: HTMLElement | null,
  options: PaperExportOptions
): Promise<PaperExportResult> {
  if (!targetEl) throw new Error('Target question paper element was not found')

  const isA3 = options.isA3 === true
  const safeDpi = clampSafePngDpi(isA3 ? 420 : 210, 297, options.dpi ?? DEFAULT_EXPORT_DPI)
  const { canvases, widthMm, heightMm, dpi, formatLabel } = await renderOfficialPaperCanvases(targetEl, {
    ...options,
    dpi: safeDpi,
  })
  const safeBase = sanitizeFilename(options.filenameBase)
  const sizeTag = options.isA3 ? 'A3' : 'A4'

  for (let i = 0; i < canvases.length; i++) {
    const blob = await canvasToPngBlob(canvases[i])
    const suffix = canvases.length > 1 ? `_صفحة_${i + 1}` : ''
    saveAs(blob, `${safeBase}_${sizeTag}${suffix}_${dpi}DPI.png`)
    if (i < canvases.length - 1) {
      await new Promise((r) => setTimeout(r, 320))
    }
  }

  return {
    pages: canvases.length,
    widthPx: canvases[0]?.width || 0,
    heightPx: canvases[0]?.height || 0,
    widthMm,
    heightMm,
    dpi,
    formatLabel,
  }
}

/**
 * Download Official Question Paper as a Print-Ready PDF sized to the exact
 * physical paper dimensions (A3 Landscape 420×297 mm OR A4 Portrait 210×297 mm) at 300 DPI.
 */
export async function exportOfficialQuestionPaperPdf(
  targetEl: HTMLElement | null,
  options: PaperExportOptions
): Promise<PaperExportResult> {
  if (!targetEl) throw new Error('Target question paper element was not found')

  const { canvases, widthMm, heightMm, dpi, formatLabel } = await renderOfficialPaperCanvases(targetEl, options)
  const pdfBytes = buildExactSizePdfFromCanvases(canvases, widthMm, heightMm, 0.97)
  const safeBase = sanitizeFilename(options.filenameBase)
  const sizeTag = options.isA3 ? 'A3' : 'A4'

  saveAs(new Blob([pdfBytes], { type: 'application/pdf' }), `${safeBase}_${sizeTag}.pdf`)

  return {
    pages: canvases.length,
    widthPx: canvases[0]?.width || 0,
    heightPx: canvases[0]?.height || 0,
    widthMm,
    heightMm,
    dpi,
    formatLabel,
  }
}

export interface SvgSheetExportOptions {
  filenameBase: string
  widthMm: number
  heightMm: number
  dpi?: number
}

async function renderSvgSheetToCanvas(
  svgEl: SVGSVGElement,
  options: SvgSheetExportOptions
): Promise<{ canvas: HTMLCanvasElement; widthMm: number; heightMm: number; dpi: number; formatLabel: string }> {
  const dpi = options.dpi ?? DEFAULT_EXPORT_DPI
  const { widthMm, heightMm } = options
  const targetPxW = Math.round((widthMm * dpi) / 25.4)
  const targetPxH = Math.round((heightMm * dpi) / 25.4)
  const formatLabel =
    Math.abs(widthMm - 210) < 2 && Math.abs(heightMm - 148.5) < 2
      ? 'A5 عرضي (210×148.5 مم)'
      : Math.abs(widthMm - 297) < 2 && Math.abs(heightMm - 210) < 2
        ? 'A4 عرضي (297×210 مم)'
        : `${widthMm}×${heightMm} مم`

  const clone = svgEl.cloneNode(true) as SVGSVGElement
  clone.setAttribute('xmlns', 'http://www.w3.org/2000/svg')
  clone.setAttribute('xmlns:xlink', 'http://www.w3.org/1999/xlink')
  clone.setAttribute('width', String(targetPxW))
  clone.setAttribute('height', String(targetPxH))
  if (!clone.getAttribute('viewBox')) {
    clone.setAttribute('viewBox', `0 0 ${widthMm} ${heightMm}`)
  }

  // Inline all <image> href/xlink:href (e.g. /yemen_calligraphy.svg, emblem, photo, QR, barcode)
  const svgImgs = Array.from(clone.querySelectorAll('image'))
  const [{ regularDataUrl, boldDataUrl, uthmaniDataUrl }] = await Promise.all([
    loadEmbeddedFonts(),
    Promise.all(
      svgImgs.map(async (imgEl) => {
        const rawHref = imgEl.getAttribute('href') || imgEl.getAttribute('xlink:href') || ''
        if (rawHref && !rawHref.startsWith('data:')) {
          const inlined = await fetchAsDataUrlCached(rawHref)
          imgEl.setAttribute('href', inlined)
          imgEl.setAttribute('xlink:href', inlined)
        }
      })
    ),
  ])

  // Inject embedded MinistryArabic + UthmanicHafs @font-face inside <defs><style> so SVG rasterizes crisp Arabic & Quran
  const fontStyle = document.createElementNS('http://www.w3.org/2000/svg', 'style')
  fontStyle.textContent = `
    @font-face {
      font-family: 'MinistryArabic';
      src: url('${regularDataUrl}') format('truetype');
      font-weight: 400;
      font-style: normal;
    }
    @font-face {
      font-family: 'MinistryArabic';
      src: url('${boldDataUrl}') format('truetype');
      font-weight: 700;
      font-style: normal;
    }
    @font-face {
      font-family: 'UthmanicHafs';
      src: url('${uthmaniDataUrl}') format('truetype');
      font-weight: 400;
      font-style: normal;
    }
  `
  clone.insertBefore(fontStyle, clone.firstChild)

  const serializer = new XMLSerializer()
  let svgStr = serializer.serializeToString(clone)
  // eslint-disable-next-line no-control-regex
  svgStr = svgStr.replace(/[\x00-\x08\x0B\x0C\x0E-\x1F]/g, '')

  const img = new Image()
  img.decoding = 'sync'
  await new Promise<void>((resolve, reject) => {
    img.onload = () => resolve()
    img.onerror = (err) => reject(new Error(`Failed to rasterize SVG sheet: ${String(err)}`))
    img.src = `data:image/svg+xml;base64,${utf8ToBase64(svgStr)}`
  })
  if (typeof img.decode === 'function') {
    try {
      await img.decode()
    } catch {
      // Already decoded
    }
  }
  await new Promise((r) => setTimeout(r, 80))

  const canvas = document.createElement('canvas')
  canvas.width = targetPxW
  canvas.height = targetPxH
  const ctx = canvas.getContext('2d')
  if (!ctx) throw new Error('Canvas 2D context is unavailable')
  ctx.fillStyle = '#ffffff'
  ctx.fillRect(0, 0, targetPxW, targetPxH)
  ctx.imageSmoothingEnabled = true
  ctx.imageSmoothingQuality = 'high'
  ctx.drawImage(img, 0, 0, targetPxW, targetPxH)

  return { canvas, widthMm, heightMm, dpi, formatLabel }
}

/**
 * Download an SVG Answer Sheet (OMR A5/A4) as High-Resolution PNG (300 DPI).
 */
export async function exportSvgSheetImage(
  svgEl: SVGSVGElement | null,
  options: SvgSheetExportOptions
): Promise<PaperExportResult> {
  if (!svgEl) throw new Error('Target SVG sheet element was not found')
  const safeDpi = clampSafePngDpi(options.widthMm, options.heightMm, options.dpi ?? DEFAULT_EXPORT_DPI)
  const { canvas, widthMm, heightMm, dpi, formatLabel } = await renderSvgSheetToCanvas(svgEl, {
    ...options,
    dpi: safeDpi,
  })
  const blob = await canvasToPngBlob(canvas)
  const safeBase = sanitizeFilename(options.filenameBase)
  const sizeTag = Math.abs(heightMm - 148.5) < 2 ? 'A5' : 'A4'
  saveAs(blob, `${safeBase}_${sizeTag}_${dpi}DPI.png`)
  return {
    pages: 1,
    widthPx: canvas.width,
    heightPx: canvas.height,
    widthMm,
    heightMm,
    dpi,
    formatLabel,
  }
}

/**
 * Download an SVG Answer Sheet (OMR A5/A4) as an exact-millimeter ISO 32000-1 Print-Ready PDF (300 DPI).
 */
export async function exportSvgSheetPdf(
  svgEl: SVGSVGElement | null,
  options: SvgSheetExportOptions
): Promise<PaperExportResult> {
  if (!svgEl) throw new Error('Target SVG sheet element was not found')
  const { canvas, widthMm, heightMm, dpi, formatLabel } = await renderSvgSheetToCanvas(svgEl, options)
  const pdfBytes = buildExactSizePdfFromCanvases([canvas], widthMm, heightMm, 0.97)
  const safeBase = sanitizeFilename(options.filenameBase)
  const sizeTag = Math.abs(heightMm - 148.5) < 2 ? 'A5' : 'A4'
  saveAs(new Blob([pdfBytes], { type: 'application/pdf' }), `${safeBase}_${sizeTag}.pdf`)
  return {
    pages: 1,
    widthPx: canvas.width,
    heightPx: canvas.height,
    widthMm,
    heightMm,
    dpi,
    formatLabel,
  }
}

export interface BatchExportProgress {
  onProgress?: (done: number, total: number) => void
}

/**
 * Render and merge multiple Official Question Paper DOM elements into ONE single multi-page PDF file.
 * Ideal for downloading N student/model question papers (e.g. 5 sheets) in a single print-ready PDF.
 */
export async function exportBatchQuestionPapersPdf(
  paperEls: HTMLElement[],
  options: PaperExportOptions & BatchExportProgress
): Promise<PaperExportResult> {
  const validEls = (paperEls || []).filter(Boolean)
  if (validEls.length === 0) throw new Error('لم يتم العثور على أوراق أسئلة لتصديرها')

  const dpi = options.dpi ?? 300
  const isA3 = options.isA3 === true
  const widthMm = isA3 ? 420 : 210
  const heightMm = 297
  const formatLabel = isA3 ? 'A3 عرضي (420×297 مم)' : 'A4 طولي (210×297 مم)'

  const allCanvases: HTMLCanvasElement[] = []
  for (let i = 0; i < validEls.length; i++) {
    const { canvases } = await renderOfficialPaperCanvases(validEls[i], {
      ...options,
      dpi,
      isA3,
    })
    allCanvases.push(...canvases)
    options.onProgress?.(i + 1, validEls.length)
  }

  const pdfBytes = buildExactSizePdfFromCanvases(allCanvases, widthMm, heightMm, 0.94)
  const safeBase = sanitizeFilename(options.filenameBase)
  const sizeTag = isA3 ? 'A3' : 'A4'
  saveAs(new Blob([pdfBytes], { type: 'application/pdf' }), `${safeBase}_${validEls.length}_أوراق_${sizeTag}.pdf`)

  return {
    pages: allCanvases.length,
    widthPx: allCanvases[0]?.width || 0,
    heightPx: allCanvases[0]?.height || 0,
    widthMm,
    heightMm,
    dpi,
    formatLabel,
  }
}

/**
 * Render and merge multiple SVG OMR Answer Sheets (A5 or A4) into ONE single multi-page PDF file.
 */
export async function exportBatchSvgSheetsPdf(
  svgEls: SVGSVGElement[],
  options: SvgSheetExportOptions & BatchExportProgress
): Promise<PaperExportResult> {
  const validSvgs = (svgEls || []).filter(Boolean)
  if (validSvgs.length === 0) throw new Error('لم يتم العثور على أوراق إجابة لتصديرها')

  const dpi = options.dpi ?? 300
  const { widthMm, heightMm } = options
  const sizeTag = Math.abs(heightMm - 148.5) < 2 ? 'A5' : 'A4'
  const formatLabel =
    sizeTag === 'A5'
      ? 'A5 عرضي (210×148.5 مم)'
      : Math.abs(widthMm - 297) < 2
        ? 'A4 عرضي (297×210 مم)'
        : 'A4 طولي (210×297 مم)'

  const allCanvases: HTMLCanvasElement[] = []
  for (let i = 0; i < validSvgs.length; i++) {
    const { canvas } = await renderSvgSheetToCanvas(validSvgs[i], {
      ...options,
      dpi,
    })
    allCanvases.push(canvas)
    options.onProgress?.(i + 1, validSvgs.length)
  }

  const pdfBytes = buildExactSizePdfFromCanvases(allCanvases, widthMm, heightMm, 0.95)
  const safeBase = sanitizeFilename(options.filenameBase)
  saveAs(new Blob([pdfBytes], { type: 'application/pdf' }), `${safeBase}_${validSvgs.length}_أوراق_${sizeTag}.pdf`)

  return {
    pages: allCanvases.length,
    widthPx: allCanvases[0]?.width || 0,
    heightPx: allCanvases[0]?.height || 0,
    widthMm,
    heightMm,
    dpi,
    formatLabel,
  }
}

/**
 * Helper: render one Official Question Paper element to canvas(es) for incremental multi-model PDF export.
 */
export async function captureOfficialQuestionPaperCanvases(
  targetEl: HTMLElement | null,
  options: PaperExportOptions
): Promise<HTMLCanvasElement[]> {
  if (!targetEl) return []
  const { canvases } = await renderOfficialPaperCanvases(targetEl, options)
  return canvases
}

/**
 * Helper: render one SVG OMR Answer Sheet to canvas for incremental multi-model PDF export.
 */
export async function captureSvgSheetCanvas(
  svgEl: SVGSVGElement | null,
  options: SvgSheetExportOptions
): Promise<HTMLCanvasElement | null> {
  if (!svgEl) return null
  const { canvas } = await renderSvgSheetToCanvas(svgEl, options)
  return canvas
}

/**
 * Helper: finalize an array of canvases into ONE exact-millimeter PDF download.
 */
export function downloadCanvasesAsPdf(params: {
  canvases: HTMLCanvasElement[]
  widthMm: number
  heightMm: number
  filenameBase: string
  sizeTag: string
  jpegQuality?: number
}): void {
  const { canvases, widthMm, heightMm, filenameBase, sizeTag, jpegQuality = 0.94 } = params
  if (!canvases.length) throw new Error('لا توجد صفحات لتصديرها')
  const pdfBytes = buildExactSizePdfFromCanvases(canvases, widthMm, heightMm, jpegQuality)
  const safeBase = sanitizeFilename(filenameBase)
  saveAs(new Blob([pdfBytes], { type: 'application/pdf' }), `${safeBase}_${sizeTag}.pdf`)
}
