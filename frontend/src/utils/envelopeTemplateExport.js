import { resolvePaperMediaUrl } from '@/components/omr_templates/questionPaperEngine'

// In-memory session cache of extracted clean Master Base HTML + slot coordinates.
// Eliminates redundant DOM mounts & image fetches across clicks and envelopes 2..53 of the same exam.
const _VDP_TPL_CACHE = new Map()
const _VDP_TPL_CACHE_MAX = 160

export function getCachedVdpTemplate(cacheKey) {
  if (!cacheKey || !_VDP_TPL_CACHE.has(cacheKey)) return null
  const val = _VDP_TPL_CACHE.get(cacheKey)
  _VDP_TPL_CACHE.delete(cacheKey)
  _VDP_TPL_CACHE.set(cacheKey, val)
  return val
}

export function setCachedVdpTemplate(cacheKey, entry) {
  if (!cacheKey || !entry?.html) return
  if (_VDP_TPL_CACHE.has(cacheKey)) _VDP_TPL_CACHE.delete(cacheKey)
  _VDP_TPL_CACHE.set(cacheKey, entry)
  while (_VDP_TPL_CACHE.size > _VDP_TPL_CACHE_MAX) {
    const oldestKey = _VDP_TPL_CACHE.keys().next().value
    _VDP_TPL_CACHE.delete(oldestKey)
  }
}

export function buildOmrLayoutSignature(totalQuestions, sections) {
  const compactSecs = (Array.isArray(sections) ? sections : []).map((s) => [
    s.type || '',
    Number(s.from_q || 0),
    Number(s.to_q || 0),
    Array.isArray(s.choices) ? s.choices.join(',') : '',
  ])
  return `${Number(totalQuestions || 0)}|${JSON.stringify(compactSecs)}`
}

function measureBoxPct(el, pageRect, align = 'center', scaleFont = 1.0) {
  if (!el || !pageRect || pageRect.width <= 0 || pageRect.height <= 0) return null
  const r = el.getBoundingClientRect()
  if (r.width <= 0 || r.height <= 0) return null
  let fontPx = 13
  if (typeof window !== 'undefined') {
    const cs = window.getComputedStyle(el)
    const parsed = parseFloat(cs.fontSize)
    if (!Number.isNaN(parsed) && parsed > 0) fontPx = parsed * scaleFont
  }
  return {
    left_pct: Math.max(0, ((r.left - pageRect.left) / pageRect.width) * 100),
    top_pct: Math.max(0, ((r.top - pageRect.top) / pageRect.height) * 100),
    width_pct: Math.min(100, (r.width / pageRect.width) * 100),
    height_pct: Math.min(100, (r.height / pageRect.height) * 100),
    font_px: Math.round(fontPx * 100) / 100,
    align,
  }
}

function measureQuestionPaperSlots(livePageEl, isA3) {
  const physicalPages = isA3
    ? [livePageEl.querySelector('.exam-sheet-frame') || livePageEl]
    : Array.from(livePageEl.querySelectorAll('.a4-sheet-page'))
  const firstPage = physicalPages[0] || livePageEl
  const p0Rect = firstPage.getBoundingClientRect()
  // Chromium PDF renders @page mm at 96 CSS px / 25.4mm; normalize preview zoom scale
  const targetWidthPx = ((isA3 ? 420 : 210) / 25.4) * 96
  const fontScale = p0Rect.width > 50 ? targetWidthPx / p0Rect.width : 1.0

  const slots = {}
  const barBold = firstPage.querySelectorAll('.hdr-student-bar .hdr-val-bold')
  const barSecret = firstPage.querySelector('.hdr-student-bar .hdr-val')
  if (barBold[0]) slots.student_name = measureBoxPct(barBold[0], p0Rect, 'center', fontScale)
  if (barBold[1]) slots.seat_number = measureBoxPct(barBold[1], p0Rect, 'center', fontScale)
  if (barSecret) slots.secret_number = measureBoxPct(barSecret, p0Rect, 'center', fontScale)

  const qrCol = firstPage.querySelector('.hdr-qr-col')
  if (qrCol) slots.qr_code = measureBoxPct(qrCol, p0Rect, 'center', fontScale)

  const photoWrap = firstPage.querySelector('.student-photo-wrap')
  if (photoWrap) slots.student_photo = measureBoxPct(photoWrap, p0Rect, 'center', fontScale)

  const envVal = firstPage.querySelector('.hdr-band-3 .hdr-val')
  if (envVal) slots.envelope_no = measureBoxPct(envVal, p0Rect, 'center', fontScale)

  const r1Vals = firstPage.querySelectorAll('.hdr-meta-r1 .hdr-val')
  if (r1Vals[0]) slots.governorate = measureBoxPct(r1Vals[0], p0Rect, 'center', fontScale)
  if (r1Vals[1]) slots.directorate = measureBoxPct(r1Vals[1], p0Rect, 'center', fontScale)

  const r2Vals = firstPage.querySelectorAll('.hdr-meta-r2 .hdr-val')
  if (r2Vals[0]) slots.center_name = measureBoxPct(r2Vals[0], p0Rect, 'center', fontScale)
  if (r2Vals[1]) slots.center_code = measureBoxPct(r2Vals[1], p0Rect, 'center', fontScale)

  Object.keys(slots).forEach((k) => {
    if (!slots[k]) delete slots[k]
  })

  const watermarks = physicalPages.map((pgEl) => {
    const pgRect = pgEl.getBoundingClientRect()
    if (pgRect.width <= 0 || pgRect.height <= 0) return []
    return Array.from(pgEl.querySelectorAll('.paper-watermark-item')).map((wmEl) => {
      const wr = wmEl.getBoundingClientRect()
      const cx = (((wr.left + wr.width / 2) - pgRect.left) / pgRect.width) * 100
      const cy = (((wr.top + wr.height / 2) - pgRect.top) / pgRect.height) * 100
      const cs = typeof window !== 'undefined' ? parseFloat(window.getComputedStyle(wmEl).fontSize) : 26
      return {
        left_pct: Math.round(cx * 100) / 100,
        top_pct: Math.round(cy * 100) / 100,
        font_px: Math.round(((Number.isNaN(cs) ? 26 : cs) * fontScale) * 10) / 10,
      }
    })
  })

  return { slots, watermarks }
}

/**
 * Extracts ONE clean blank HTML template + exact `%` variable slot coordinates
 * per unique `versionId` for true PDF Form XObject Variable Data Printing.
 */
export function buildUniqueVersionTemplatesPayload(containerEl, uniqueStudents, targetStudents, { exam, isA3, extraCss }) {
  const pageEls = Array.from(containerEl.querySelectorAll('.packet-sheet-page:not(.packet-report-sheet)'))
  const templates = {}
  const slotBoxes = {}

  pageEls.forEach((pageEl, idx) => {
    const rep = uniqueStudents[idx]
    if (!rep) return
    const vid = String(rep.versionId)
    slotBoxes[vid] = measureQuestionPaperSlots(pageEl, isA3)

    const cloned = pageEl.cloneNode(true)
    cloned.querySelectorAll('.d-print-none, .measure-sandbox-hidden, .student-preview-strip').forEach((n) => n.remove())

    // Empty variable slots in the Master Base HTML so the shared Form XObject has zero placeholder overlap
    const barBold = cloned.querySelectorAll('.hdr-student-bar .hdr-val-bold')
    if (barBold[0]) barBold[0].textContent = ''
    if (barBold[1]) barBold[1].textContent = ''
    const barSecret = cloned.querySelector('.hdr-student-bar .hdr-val')
    if (barSecret) barSecret.textContent = ''

    const envVal = cloned.querySelector('.hdr-band-3 .hdr-val')
    if (envVal) envVal.textContent = ''
    cloned.querySelectorAll('.hdr-meta-r1 .hdr-val, .hdr-meta-r2 .hdr-val').forEach((el) => {
      el.textContent = ''
    })

    cloned.querySelectorAll('.paper-watermark-item').forEach((wm) => {
      wm.textContent = ''
    })

    const photoWrap = cloned.querySelector('.student-photo-wrap')
    if (photoWrap && photoWrap.querySelector('img')) {
      photoWrap.innerHTML = ''
    }

    const qrCol = cloned.querySelector('.hdr-qr-col')
    if (qrCol) qrCol.innerHTML = ''

    templates[vid] = cloned.outerHTML
  })

  const { reportStartHtml, reportEndHtml } = extractReportSheetsHtml(containerEl)
  return {
    templates,
    slot_boxes: slotBoxes,
    report_start_html: reportStartHtml,
    report_end_html: reportEndHtml,
    extra_css: extraCss,
    width_mm: isA3 ? 420 : 210,
    height_mm: 297,
    _meta: { targetStudents, exam },
  }
}

function omrMmBox(xMm, yMm, wMm, hMm, fontMm, isA4) {
  const scaleMmToPx = ((isA4 ? 297 : 210) / 210) * (96 / 25.4)
  return {
    left_pct: Math.round((xMm / 210) * 10000) / 100,
    top_pct: Math.round((yMm / 148.5) * 10000) / 100,
    width_pct: Math.round((wMm / 210) * 10000) / 100,
    height_pct: Math.round((hMm / 148.5) * 10000) / 100,
    font_px: Math.round(fontMm * scaleMmToPx * 100) / 100,
    align: 'center',
  }
}

/**
 * Extracts ONE clean blank OMR SVG Master Template per unique `versionId` plus
 * exact millimeter-derived `%` slot coordinates matching `YemeniMinistrySheet.vue`.
 */
export function buildUniqueOmrTemplatesPayload(containerEl, uniqueStudents, { isA4, extraCss }) {
  const pageEls = Array.from(containerEl.querySelectorAll('.packet-sheet-page:not(.packet-report-sheet)'))
  const templates = {}
  const slotBoxes = {}

  const fixedOmrSlots = {
    slots: {
      top_left_barcode: omrMmBox(17.0, 6.8, 44.0, 4.4, 2.0, isA4),
      top_right_barcode: omrMmBox(108.0, 6.8, 54.0, 4.4, 2.0, isA4),
      governorate: omrMmBox(172.2, 45.7, 14.6, 3.6, 1.55, isA4),
      directorate: omrMmBox(136.3, 45.7, 23.4, 3.6, 1.55, isA4),
      center_name: omrMmBox(136.4, 49.7, 50.2, 3.6, 1.7, isA4),
      center_code: omrMmBox(164.3, 53.7, 22.4, 3.6, 2.1, isA4),
      envelope_no: omrMmBox(136.3, 53.7, 13.4, 3.6, 2.1, isA4),
      student_name: omrMmBox(136.5, 58.2, 50.0, 10.2, 2.2, isA4),
      seat_number: omrMmBox(136.5, 73.2, 43.0, 7.0, 5.2, isA4),
      secret_number: omrMmBox(136.4, 80.8, 21.2, 4.4, 2.5, isA4),
      student_photo: omrMmBox(180.5, 69.5, 17.0, 15.5, 2.0, isA4),
      qr_code: omrMmBox(179.25, 112.75, 18.0, 18.0, 2.0, isA4),
    },
    watermarks: [],
  }

  pageEls.forEach((pageEl, idx) => {
    const rep = uniqueStudents[idx]
    if (!rep) return
    const vid = String(rep.versionId)
    slotBoxes[vid] = fixedOmrSlots

    const cloned = pageEl.cloneNode(true)
    cloned.querySelectorAll('.d-print-none, .student-preview-strip').forEach((n) => n.remove())

    // Remove dynamic barcodes & QR images from cloned OMR Master SVG
    const topBarcodes = cloned.querySelector('#top-barcodes-a5')
    if (topBarcodes) topBarcodes.innerHTML = ''
    cloned.querySelectorAll('g[transform*="178.5"] image').forEach((img) => img.remove())
    cloned.querySelectorAll('#student-info-card-a5 > image').forEach((img) => {
      const x = parseFloat(img.getAttribute('x') || '0')
      const y = parseFloat(img.getAttribute('y') || '0')
      if (x >= 180 && y >= 69) img.remove()
    })

    // Clear variable student/center <text> values inside #student-info-card-a5 by exact (x, y) coordinates
    const varCoords = [
      [179.5, 48.2], [148.0, 48.2], [161.5, 52.2], [175.5, 56.2],
      [143.0, 56.2], [161.5, 64.2], [158.0, 78.8], [147.0, 84.2],
    ]
    cloned.querySelectorAll('#student-info-card-a5 > text').forEach((tEl) => {
      const tx = parseFloat(tEl.getAttribute('x') || '0')
      const ty = parseFloat(tEl.getAttribute('y') || '0')
      if (varCoords.some(([vx, vy]) => Math.abs(tx - vx) < 0.4 && Math.abs(ty - vy) < 0.4)) {
        tEl.textContent = ''
      }
    })

    templates[vid] = cloned.outerHTML
  })

  const { reportStartHtml, reportEndHtml } = extractReportSheetsHtml(containerEl)
  return {
    templates,
    slot_boxes: slotBoxes,
    report_start_html: reportStartHtml,
    report_end_html: reportEndHtml,
    extra_css: extraCss,
    width_mm: isA4 ? 297 : 210,
    height_mm: isA4 ? 210 : 148.5,
  }
}

/**
 * Plans minimal uncached DOM staging + compact `@alias:` deduplicated payload
 * for both EnvelopePacketPrintDialog and DirectCenterPrintDialog.
 */
export function planVdpStagingReps(uniqueReps, { examId, isOmr, layoutKey, getOmrSig }) {
  const keyToPrimaryVid = new Map()
  const vidToCacheKey = new Map()
  const missingReps = []
  const seenMissingKeys = new Set()

  for (const rep of uniqueReps) {
    const vid = String(rep.versionId || '')
    if (!vid) continue
    const cacheKey = isOmr
      ? `omr|${examId}|${layoutKey}|${getOmrSig(rep)}`
      : `q|${examId}|${layoutKey}|${vid}`
    vidToCacheKey.set(vid, cacheKey)
    if (!keyToPrimaryVid.has(cacheKey)) keyToPrimaryVid.set(cacheKey, vid)
    if (!getCachedVdpTemplate(cacheKey) && !seenMissingKeys.has(cacheKey)) {
      seenMissingKeys.add(cacheKey)
      missingReps.push({ ...rep, _vdpCacheKey: cacheKey })
    }
  }
  return { missingReps, vidToCacheKey, keyToPrimaryVid }
}

export function extractAndCacheVdpReps(containerEl, missingReps, { isOmr, isA3, isA4, exam, targetStudents = [], extraCss }) {
  if (!containerEl) return { reportStartHtml: '', reportEndHtml: '' }
  if (!missingReps.length) return extractReportSheetsHtml(containerEl)
  const extracted = isOmr
    ? buildUniqueOmrTemplatesPayload(containerEl, missingReps, { isA4, extraCss })
    : buildUniqueVersionTemplatesPayload(containerEl, missingReps, targetStudents, { exam, isA3, extraCss })
  missingReps.forEach((rep) => {
    const vid = String(rep.versionId)
    if (extracted.templates[vid]) {
      setCachedVdpTemplate(rep._vdpCacheKey, { html: extracted.templates[vid], slotBoxes: extracted.slot_boxes[vid] })
    }
  })
  return { reportStartHtml: extracted.report_start_html, reportEndHtml: extracted.report_end_html }
}

export function assembleVdpTemplatesFromCache(uniqueReps, plan, { isOmr, isA3, isA4, extraCss, reportStartHtml = '', reportEndHtml = '' }) {
  const templates = {}
  const slotBoxes = {}
  const emittedPrimaryByKey = new Map()

  for (const rep of uniqueReps) {
    const vid = String(rep.versionId || '')
    const cacheKey = plan.vidToCacheKey.get(vid)
    const cached = getCachedVdpTemplate(cacheKey)
    if (!cached) continue
    const primaryVid = emittedPrimaryByKey.get(cacheKey)
    if (primaryVid) {
      templates[vid] = `@alias:${primaryVid}`
      slotBoxes[vid] = cached.slotBoxes
    } else {
      templates[vid] = cached.html
      slotBoxes[vid] = cached.slotBoxes
      emittedPrimaryByKey.set(cacheKey, vid)
    }
  }

  return {
    templates,
    slot_boxes: slotBoxes,
    report_start_html: reportStartHtml,
    report_end_html: reportEndHtml,
    extra_css: extraCss,
    width_mm: isOmr ? (isA4 ? 297 : 210) : (isA3 ? 420 : 210),
    height_mm: isOmr ? (isA4 ? 210 : 148.5) : 297,
  }
}

function stripNonPrint(el) {
  const cloned = el.cloneNode(true)
  cloned.querySelectorAll('.d-print-none, .measure-sandbox-hidden, .student-preview-strip').forEach((n) => n.remove())
  return cloned.outerHTML
}

export function extractReportSheetsHtml(containerEl) {
  if (!containerEl) return { reportStartHtml: '', reportEndHtml: '' }
  const reportAllEls = Array.from(containerEl.querySelectorAll('.packet-report-sheet'))
  const firstEl = reportAllEls[0] || null
  const reportStartHtml = firstEl && firstEl.previousElementSibling === null ? stripNonPrint(firstEl) : ''
  const lastEl = reportAllEls.length > 0 ? reportAllEls[reportAllEls.length - 1] : null
  const reportEndHtml = lastEl && lastEl.nextElementSibling === null && lastEl !== (reportStartHtml ? firstEl : null)
    ? stripNonPrint(lastEl)
    : ''
  return { reportStartHtml, reportEndHtml }
}

export async function buildStudentRosterPayload(targetStudents) {
  return targetStudents.map((st) => {
    const seat = String(st.seatNumber || '').trim()
    const secret = String(st.secretNumber || '').trim()
    const qrPayload = String(
      st.qrValue
      || [st.versionCode || '', st.examCenterCode || '', st.envelopeNumber || '', secret, seat]
        .filter(Boolean)
        .join('|')
    )
    return {
      version_id: String(st.versionId),
      student_name: st.studentName || '',
      seat_number: seat,
      secret_number: secret || String(st.versionCode || ''),
      envelope_no: String(st.envelopeNumber || ''),
      center_name: st.examCenterName || '',
      center_code: st.examCenterCode || '',
      governorate_name: st.governorateName || '',
      directorate_name: st.directorateName || '',
      watermark: seat || String(st.versionCode || ''),
      student_photo: resolvePaperMediaUrl(st.studentPhoto || ''),
      qr_value: qrPayload,
      barcode_value: String(st.barcodeValue || ''),
    }
  })
}
