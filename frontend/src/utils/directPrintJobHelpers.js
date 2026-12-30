export const EXECUTION_MODE_OPTIONS = [
  { text: 'توليد حزمة مجلدات PDF منظّمة للتنزيل (ZIP)', value: 'master_pdf' },
  { text: 'إرسال مباشر للطابعة على الشبكة المحلية', value: 'direct_printer' },
]

export const PACKAGING_MODE_OPTIONS = [
  { text: 'مجلدات (المحافظة / المديرية / المركز) ← ملف PDF مستقل لكل مظروف', value: 'zip_by_envelope' },
  { text: 'مجلدات (المحافظة / المديرية) ← ملف PDF مجمّع لكل مركز امتحاني', value: 'zip_by_center' },
]

export const DOCUMENT_TRACK_OPTIONS = [
  { text: 'أوراق الأسئلة للطلاب', value: 'questions' },
  { text: 'أوراق التظليل والإجابة (OMR)', value: 'omr_sheets' },
  { text: 'أغلفة المظاريف الرسمية (A3)', value: 'envelope_covers' },
]

export const REPORT_PLACEMENT_OPTIONS = [
  { text: 'تقرير في نهاية كل مظروف', value: 'end' },
  { text: 'تقرير في بداية كل مظروف', value: 'start' },
  { text: 'بدون صفحة تقرير', value: 'none' },
]

export const PAUSE_POLICY_OPTIONS = [
  { text: 'مستمر بدون توقف (مع إزاحة المظاريف)', value: 'none' },
  { text: 'توقف تفاعلي بعد كل مظروف', value: 'each_envelope' },
]

export const CENTER_STATUS_FILTER_OPTIONS = [
  { text: 'جميع الحالات', value: 'all' },
  { text: 'جاري التجهيز', value: 'processing' },
  { text: 'مكتمل', value: 'completed' },
  { text: 'متعثّر', value: 'failed' },
  { text: 'بالانتظار', value: 'pending' },
]

export const JOB_CENTERS_TABLE_HEADERS = [
  { title: 'المركز الامتحاني / المحافظة', key: 'center_name', sortable: false },
  { title: 'المظاريف', key: 'envelopes_count', align: 'center', sortable: false },
  { title: 'نطاق الجلوس', key: 'seat_range', align: 'center', sortable: false },
  { title: 'الأوراق', key: 'total_sheets', align: 'center', sortable: false },
  { title: 'الزمن', key: 'total_elapsed_ms', align: 'center', sortable: false },
  { title: 'الحالة', key: 'status', align: 'center', sortable: false },
]

export const JOB_CENTER_ITEMS_HEADERS = [
  { title: 'رمز المظروف', key: 'envelope_code', sortable: false },
  { title: 'نطاق الجلوس', key: 'seat_range', align: 'center', sortable: false },
  { title: 'الأوراق', key: 'sheets', align: 'center', sortable: false },
  { title: 'الزمن', key: 'elapsed_ms', align: 'center', sortable: false },
  { title: 'الحالة', key: 'status', align: 'center', sortable: false },
]

export function jobStatusColor(st) {
  return {
    queued: 'info', rendering: 'primary', spooling: 'primary',
    paused_checkpoint: 'warning', awaiting_confirmation: 'success',
    completed: 'success', partially_failed: 'error', failed: 'error', cancelled: 'secondary',
  }[st] || 'secondary'
}

export function jobStatusLabel(job) {
  if (!job) return ''
  if (job.status === 'awaiting_confirmation') {
    return job.execution_mode === 'master_pdf'
      ? 'اكتمل التجهيز — بانتظار تأكيد السلامة'
      : 'أُرسل للطابعة — بانتظار تأكيد خروج الأوراق'
  }
  return job.status_display || job.status
}

export function itemStatusColor(st) {
  return {
    pending: 'secondary', processing: 'primary', paused: 'warning', sent_to_printer: 'info',
    pdf_ready: 'info', confirmed: 'success', failed: 'error',
  }[st] || 'secondary'
}

export function itemStatusLabel(st) {
  return {
    pending: 'بالانتظار', processing: 'جاري التجهيز...', paused: 'متوقف مؤقتاً', sent_to_printer: 'أُرسل للطابعة',
    pdf_ready: 'جاهز في الحزمة', confirmed: 'تم التأكيد', failed: 'تعثّر',
  }[st] || st
}

export function centerStatusLabel(grp) {
  if (grp.failed_count > 0) return `تعثّر (${grp.failed_count})`
  if (grp.status === 'processing') return `جاري (${grp.completed_count}/${grp.envelopes_count})`
  if (grp.status === 'paused') return `متوقف (${grp.completed_count}/${grp.envelopes_count})`
  return itemStatusLabel(grp.status)
}

/** Update rows in place when the same ordered keys are returned (zero flicker on silent polling). */
export function mergeRowsInPlace(targetList, freshRows, keyField) {
  const next = Array.isArray(freshRows) ? freshRows : []
  const sameOrder = targetList.length === next.length
    && targetList.every((row, idx) => row?.[keyField] === next[idx]?.[keyField])
  if (sameOrder) {
    for (let i = 0; i < next.length; i += 1) Object.assign(targetList[i], next[i])
    return targetList
  }
  return next
}

export function formatBytes(b) {
  if (!b) return ''
  if (b < 1024 * 1024) return `${(b / 1024).toFixed(0)} KB`
  return `${(b / (1024 * 1024)).toFixed(1)} MB`
}

export function formatEtaSeconds(sec) {
  if (sec === null || sec === undefined || sec <= 0) return ''
  if (sec < 60) return `${sec} ثانية`
  const m = Math.floor(sec / 60)
  const s = sec % 60
  return s ? `${m} د ${s} ث` : `${m} دقيقة`
}

export function persistExamActivePrintJobId(examId, jobId) {
  if (!examId) return
  const key = `smsp_direct_print_active_job_${examId}`
  try {
    if (jobId) sessionStorage.setItem(key, String(jobId))
    else sessionStorage.removeItem(key)
  } catch (err) {
    console.warn('sessionStorage unavailable:', err)
  }
}

export function buildPaperLayoutOptions(documentTrack) {
  return documentTrack === 'omr_sheets'
    ? [{ text: 'A5 أفقي وزاري', value: 'compact_a5' }, { text: 'A4 أفقي مكبّر', value: 'full_a4' }]
    : [{ text: 'A3 أفقي عمودان (معيار الوزارة)', value: 'a3' }, { text: 'A4 عمودي (صفحتان)', value: 'a4' }]
}

export function buildPrinterOptions(printers) {
  return (printers || []).map((p) => ({
    text: `${p.name} (${p.connection_type === 'os_spooler' ? p.os_printer_name : `${p.host}:${p.port}`})`,
    value: p.id,
  }))
}

export const RUNNING_JOB_STATUSES = ['queued', 'rendering', 'spooling']
export const STOPPED_REPLACEABLE_JOB_STATUSES = ['paused_checkpoint', 'cancelled', 'partially_failed', 'failed']
export const POST_RECEIPT_ENVELOPE_STATUSES = ['received_for_grading', 'scanning', 'scanned', 'grading', 'graded', 'grading_approved', 'review_approved']
export const PRINTED_ENVELOPE_STATUSES = ['printed', 'verified_sealed', 'dispatched', ...POST_RECEIPT_ENVELOPE_STATUSES]

export const REPRINT_REASON_OPTIONS = [
  { text: 'تلف أو تمزق أثناء التغليف', value: 'damaged' },
  { text: 'انحشار ورق في الطابعة', value: 'paper_jam' },
  { text: 'تلطخ حبر أو ضعف جودة', value: 'ink_smudge' },
  { text: 'نقص ورقة عند الجرد', value: 'missing' },
  { text: 'تحديث بيانات طالب أو مركز', value: 'data_correction' },
  { text: 'سبب آخر', value: 'other' },
]

export function detectDirectPrintGovernance({ exam, jobScope, envelope, centerItem, documentTrack }) {
  const gov = exam?.print_status?.governance || {}
  const target = jobScope === 'single_envelope' ? envelope : centerItem
  const targetStatus = target?.status || ''
  const isPostReceiptLocked = (
    POST_RECEIPT_ENVELOPE_STATUSES.includes(targetStatus)
    || Number(target?.post_receipt_envelopes_count || 0) > 0
    || Boolean(gov.is_immutable)
  )
  const trackPrinted = target
    ? (
        (documentTrack === 'questions' && Boolean(target.questions_printed || (target.questions_printed_count || 0) > 0))
        || (documentTrack === 'omr_sheets' && Boolean(target.omr_printed || (target.omr_printed_count || 0) > 0))
        || (documentTrack === 'envelope_covers' && Boolean(target.label_printed || (target.label_printed_count || 0) > 0))
        || Number(target.printed_envelopes_count || 0) > 0
        || PRINTED_ENVELOPE_STATUSES.includes(targetStatus)
      )
    : Boolean(gov.requires_reprint_reason)
  const estimatedCount = target
    ? (Number(target.printed_envelopes_count || 0) || (PRINTED_ENVELOPE_STATUSES.includes(targetStatus) ? Number(target.envelopes_count || 1) : 0))
    : 0
  return {
    isPostReceiptLocked,
    needsReprintReason: !isPostReceiptLocked && trackPrinted,
    estimatedCount,
    lockReason: isPostReceiptLocked
      ? (gov.lock_reason || 'الطباعة مقفلة نهائياً بعد استلام المظاريف لمرحلة المسح والتصحيح (OMR).')
      : '',
  }
}

export function buildReplaceStoppedJobMessage(job) {
  return job
    ? `توجد مهمة طباعة سابقة موقفة/غير مكتملة (${job.reference_code} — ${job.document_track_display || ''} • ${job.completed_envelopes}/${job.total_envelopes} مظروف). عند بدء المهمة الجديدة سيتم حذف المهمة السابقة وجميع ملفاتها نهائياً. هل تريد المتابعة؟`
    : 'سيتم حذف المهمة السابقة الموقفة وجميع ملفاتها نهائياً عند بدء المهمة الجديدة. هل تريد المتابعة؟'
}

export function buildDirectPrintSubmitPayload({
  examId, executionMode, packagingMode, jobScope, documentTrack, paperLayout,
  reportPlacement, pausePolicy, replaceStopped, selectedPrinterId, tplBundle,
  envelope, centerItem, scopeFilters, reprintReason, reprintNotes,
}) {
  const payload = {
    exam_id: examId, execution_mode: executionMode, packaging_mode: packagingMode,
    job_scope: jobScope, document_track: documentTrack, paper_layout: paperLayout,
    report_placement: reportPlacement, pause_policy: pausePolicy,
    replace_stopped: Boolean(replaceStopped),
    printer_id: executionMode === 'direct_printer' ? selectedPrinterId : null,
    templates: tplBundle.templates, slot_boxes: tplBundle.slot_boxes, extra_css: tplBundle.extra_css,
    width_mm: tplBundle.width_mm, height_mm: tplBundle.height_mm,
  }
  if (reprintNotes && String(reprintNotes).trim()) {
    payload.reprint_reason = reprintReason || 'damaged'
    payload.reprint_notes = String(reprintNotes).trim()
  }
  if (jobScope === 'single_envelope' && envelope?.id) payload.envelope_ids = [envelope.id]
  else if (centerItem) payload.exam_center_id = centerItem.site_key ?? centerItem.exam_center_id ?? centerItem.id
  else if (scopeFilters) Object.assign(payload, scopeFilters)
  return payload
}

export function resolveDirectPrintDialogHeading({ activeJob, loadingInitialJob, initialJobId, userChoseNewSetup, jobScope, envelope, centerItem, exam }) {
  if (activeJob) {
    const modeTag = activeJob.execution_mode === 'master_pdf'
      ? (activeJob.packaging_mode === 'zip_by_center' ? 'مجلدات حسب المراكز (ZIP)' : 'مجلدات حسب المظاريف (ZIP)')
      : (activeJob.printer_name ? `الطابعة: ${activeJob.printer_name}` : 'طباعة مباشرة')
    return {
      title: 'متابعة مهمة الطباعة والتغليف',
      subtitle: [activeJob.reference_code, activeJob.document_track_display, modeTag].filter(Boolean).join(' • '),
    }
  }
  if (!userChoseNewSetup && (loadingInitialJob || initialJobId)) {
    return { title: 'متابعة مهمة الطباعة والتغليف', subtitle: exam?.title || 'جاري تحميل حالة المراكز والمظاريف...' }
  }
  if (jobScope === 'single_envelope' && envelope) {
    return { title: `إعداد طباعة المظروف — ${envelope.envelope_code}`, subtitle: `${envelope.examCenterName || ''} • ${envelope.students_count || 0} ورقة` }
  }
  if (centerItem) {
    return {
      title: `إعداد طباعة وتغليف المركز — ${centerItem.examCenterName || 'المركز'}`,
      subtitle: `${centerItem.envelopes_count || 1} مظاريف • إجمالي ${centerItem.total_sheets || centerItem.students_count || 0} ورقة`,
    }
  }
  return {
    title: 'إعداد مهمة طباعة وتغليف جديدة',
    subtitle: exam?.title || 'تجهيز وتغليف ملفات المظاريف والطباعة الرسمية',
  }
}
