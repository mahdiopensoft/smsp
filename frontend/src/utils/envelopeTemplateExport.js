import { generateHeaderQrDataUrl, resolvePaperMediaUrl } from '@/components/omr_templates/questionPaperEngine'

/**
 * Extracts ONE reusable HTML template per unique `versionId` from a rendered
 * packet container, replacing student-specific slots with server-side sentinels.
 */
export function buildUniqueVersionTemplatesPayload(containerEl, uniqueStudents, targetStudents, { exam, isA3, extraCss }) {
  const pageEls = Array.from(containerEl.querySelectorAll('.packet-sheet-page:not(.packet-report-sheet)'))
  const templates = {}

  pageEls.forEach((pageEl, idx) => {
    const rep = uniqueStudents[idx]
    if (!rep) return
    const cloned = pageEl.cloneNode(true)
    cloned.querySelectorAll('.d-print-none, .measure-sandbox-hidden, .student-preview-strip').forEach((n) => n.remove())

    // Student identity bar
    const barBold = cloned.querySelectorAll('.hdr-student-bar .hdr-val-bold')
    if (barBold[0]) barBold[0].textContent = '__ENV_STUDENT_NAME__'
    if (barBold[1]) barBold[1].textContent = '__ENV_SEAT_NUMBER__'
    const barSecret = cloned.querySelector('.hdr-student-bar .hdr-val')
    if (barSecret) barSecret.textContent = '__ENV_SECRET_NUMBER__'

    // Watermark text
    cloned.querySelectorAll('.paper-watermark-item').forEach((wm) => {
      wm.textContent = '__ENV_WATERMARK__'
      wm.classList.remove('wm-long')
    })

    // Photo slot
    const photoWrap = cloned.querySelector('.student-photo-wrap')
    if (photoWrap) {
      photoWrap.innerHTML = '<img src="__ENV_STUDENT_PHOTO__" alt="صورة الطالب" class="student-photo-img" />'
    }

    // QR slot
    const qrCol = cloned.querySelector('.hdr-qr-col')
    if (qrCol) {
      qrCol.innerHTML = '<img src="__ENV_STUDENT_QR__" alt="QR" class="header-qr-img" />'
    }

    templates[String(rep.versionId)] = cloned.outerHTML
  })

  const reportStartEl = containerEl.querySelector('.packet-report-sheet')
  const reportAllEls = Array.from(containerEl.querySelectorAll('.packet-report-sheet'))
  const reportStartHtml = reportStartEl && reportStartEl.previousElementSibling === null
    ? stripNonPrint(reportStartEl)
    : ''
  const reportEndEl = reportAllEls.length > 0 && reportAllEls[reportAllEls.length - 1].nextElementSibling === null
    ? reportAllEls[reportAllEls.length - 1]
    : null
  const reportEndHtml = reportEndEl && reportEndEl !== reportStartEl
    ? stripNonPrint(reportEndEl)
    : (reportEndEl && !reportStartHtml ? stripNonPrint(reportEndEl) : '')

  const widthMm = isA3 ? 420 : 210
  const heightMm = 297

  return {
    templates,
    report_start_html: reportStartHtml,
    report_end_html: reportEndHtml,
    extra_css: extraCss,
    width_mm: widthMm,
    height_mm: heightMm,
    _meta: { targetStudents, exam },
  }
}

function stripNonPrint(el) {
  const cloned = el.cloneNode(true)
  cloned.querySelectorAll('.d-print-none, .measure-sandbox-hidden, .student-preview-strip').forEach((n) => n.remove())
  return cloned.outerHTML
}

const _qrDataUrlCache = new Map()
const _MAX_QR_CACHE_SIZE = 2000

async function getCachedHeaderQrDataUrl(qrPayload) {
  if (!qrPayload) return ''
  const cached = _qrDataUrlCache.get(qrPayload)
  if (cached !== undefined) return cached
  let qrDataUrl = ''
  try {
    qrDataUrl = await generateHeaderQrDataUrl(qrPayload)
  } catch {
    qrDataUrl = ''
  }
  if (_qrDataUrlCache.size >= _MAX_QR_CACHE_SIZE) {
    _qrDataUrlCache.clear()
  }
  _qrDataUrlCache.set(qrPayload, qrDataUrl || '')
  return qrDataUrl || ''
}

export async function buildStudentRosterPayload(targetStudents) {
  const roster = await Promise.all(
    targetStudents.map(async (st) => {
      const seat = String(st.seatNumber || '').trim()
      const secret = String(st.secretNumber || '').trim()
      const qrPayload = String(
        st.qrValue
        || [st.versionCode || '', st.examCenterCode || '', st.envelopeNumber || '', secret, seat]
          .filter(Boolean)
          .join('|')
      )
      const qrDataUrl = await getCachedHeaderQrDataUrl(qrPayload)
      return {
        version_id: String(st.versionId),
        student_name: st.studentName || '',
        seat_number: seat,
        secret_number: secret,
        watermark: seat || String(st.versionCode || ''),
        student_photo: resolvePaperMediaUrl(st.studentPhoto || ''),
        qr_data_url: qrDataUrl,
      }
    })
  )
  return roster
}
