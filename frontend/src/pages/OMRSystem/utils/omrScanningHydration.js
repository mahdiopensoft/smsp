export const SCAN_STATUS_LABELS = {
  waiting: 'بانتظار السحب',
  scanned: 'تم المسح والتصحيح',
  needs_review: 'تدقيق بشري',
  missing: 'ورقة مفقودة (عجز)',
}

export const FAILURE_CODE_LABELS_AR = {
  CORRUPTED_IMAGE: 'صورة تالفة أو غير صالحة',
  STORAGE_FAILED: 'تعذر حفظ الصورة',
  DUPLICATE_SEAT_IN_BATCH: 'تكرار رقم الجلوس',
  TEMPLATE_NOT_FOUND: 'ورقة أو قالب غير معرف',
  INVALID_EXAM: 'عدم تطابق الورقة مع الاختبار',
  AI_MODEL_UNAVAILABLE: 'عدم جاهزية محرك القراءة',
  GPU_ERROR: 'انشغال أو خطأ في المعالج',
  DATABASE_ERROR: 'خطأ في حفظ البيانات',
  LOCKED_IN_CONTROL: 'ورقة مقفلة في الكنترول',
  OMR_ENGINE_FAILURE: 'تعذر محاذاة أو قراءة التظليل',
  UNEXPECTED_BUG: 'تعذر معالجة الورقة',
}

export function formatFailureLabel(code) {
  return FAILURE_CODE_LABELS_AR[code] || 'تعذر المعالجة'
}

export function mapSubmissionToSheet(sub) {
  const lr = sub?.layout_result || {}
  const rawSeat = sub?.seat_number || lr.seat_number || ''
  const seatStr = rawSeat && rawSeat !== '-' ? String(rawSeat).trim() : ''
  const rawVersion = sub?.exam_version_code || lr.version_code || ''
  const modelCode = String(rawVersion).replace(/^نموذج\s*/i, '').trim() || 'A'
  const score = sub?.total_score != null ? Number(sub.total_score) : 0
  let maxScore = Number(lr.max_score || 0)
  if (!maxScore && Array.isArray(sub?.omr_result) && sub.omr_result.length > 0) {
    maxScore = sub.omr_result.reduce((acc, q) => acc + Number(q?.max_mark ?? q?.assigned_weight ?? 1), 0)
  }
  if (!maxScore && lr.answer_key_snapshot && typeof lr.answer_key_snapshot === 'object') {
    maxScore = Object.values(lr.answer_key_snapshot).reduce((acc, item) => acc + Number(item?.weight || 1), 0)
  }
  const pct = lr.score_percent != null
    ? Number(lr.score_percent)
    : (maxScore > 0 ? Math.round((score / maxScore) * 100) : 0)
  if (!maxScore && pct > 0 && score > 0) {
    maxScore = Math.round((score / pct) * 100)
  }
  if (!maxScore) {
    maxScore = Number(lr.total_questions || 40)
  }
  const statusLower = String(sub?.status || '').toLowerCase()
  const isReview = (
    statusLower === 'needs_review' ||
    statusLower === 'duplicate_seat_conflict' ||
    Boolean(lr.conflict_reason)
  )
  return {
    id: sub.id,
    seat_number: seatStr,
    student_name: sub.student_name || lr.student_name || 'طالب غير محدد',
    model_code: modelCode,
    score,
    max_score: maxScore,
    percentage: pct,
    status: sub.status || 'completed',
    needs_review: isReview,
    error_message: lr.error_message || lr.conflict_reason || '',
    image_url: sub.original_image || '',
    annotated_url: sub.aligned_image || (sub.id ? `/api/omr/annotated/${sub.id}/` : ''),
    questions: Array.isArray(sub.omr_result) ? sub.omr_result : [],
    source: 'db',
  }
}

export function getEnvelopeCenterKey(env) {
  return String(env?.exam_center_id || env?.examCenterCode || env?.examCenterName || env?.exam_center_name || '')
}

export function buildEnvelopeCenterOptions(envelopes) {
  const map = new Map()
  ;(Array.isArray(envelopes) ? envelopes : []).forEach((env) => {
    const key = getEnvelopeCenterKey(env)
    if (!key || map.has(key)) return
    const name = env.examCenterName || env.exam_center_name || 'مركز غير محدد'
    const code = env.examCenterCode || env.exam_center_code || ''
    map.set(key, { value: key, code, text: code ? `${name} (${code})` : name })
  })
  const sorted = [...map.values()].sort((a, b) => (a.code || a.text).localeCompare(b.code || b.text, 'ar'))
  return [{ value: 'all', text: 'الكل (جميع المراكز)' }, ...sorted.map(({ value, text }) => ({ value, text }))]
}

export function filterStudentsByCenter(students, centerKey, centerEnvelopes = []) {
  const all = Array.isArray(students) ? students : []
  if (!centerKey || centerKey === 'all') return all
  const key = String(centerKey)
  const envNames = new Set(
    (Array.isArray(centerEnvelopes) ? centerEnvelopes : [])
      .map((e) => String(e.examCenterName || e.exam_center_name || '').trim())
      .filter(Boolean)
  )
  return all.filter((st) => {
    if (st?.exam_center_id != null && st.exam_center_id !== '') {
      return String(st.exam_center_id) === key
    }
    const stCode = String(st?.center_code || '').trim()
    const stName = String(st?.center_name || st?.school_name || '').trim()
    return Boolean((stCode && stCode === key) || (stName && (stName === key || envNames.has(stName))))
  })
}

export function filterSubmissionsByCenterSeats(submissions, centerStudents) {
  const all = Array.isArray(submissions) ? submissions : []
  const seatSet = new Set(
    (Array.isArray(centerStudents) ? centerStudents : [])
      .map((s) => String(s?.seat_number || '').trim())
      .filter(Boolean)
  )
  return seatSet.size > 0 ? all.filter((s) => seatSet.has(String(s?.seat_number || '').trim())) : []
}

export function filterStudentsByEnvelope(students, env) {
  const all = Array.isArray(students) ? students : []
  if (!env) return all
  const envId = env.id != null && env.id !== '' ? String(env.id) : ''
  const envCode = String(env.envelope_code || '').trim()
  const hasEnvelopeLinks = all.some((st) => st?.envelope_id != null || Boolean(st?.envelope_code))
  if (hasEnvelopeLinks) {
    return all.filter((st) => {
      if (envId && st?.envelope_id != null && String(st.envelope_id) === envId) return true
      return Boolean(envCode && st?.envelope_code && String(st.envelope_code).trim() === envCode)
    })
  }
  const cKey = getEnvelopeCenterKey(env)
  const centerPool = cKey ? filterStudentsByCenter(all, cKey, [env]) : all
  const sFrom = Number(env.seat_from)
  const sTo = Number(env.seat_to)
  if (!Number.isNaN(sFrom) && !Number.isNaN(sTo) && sFrom > 0 && sTo >= sFrom) {
    return centerPool.filter((st) => {
      const seat = Number(st.seat_number)
      return !Number.isNaN(seat) && seat >= sFrom && seat <= sTo
    })
  }
  return centerPool
}

export function filterSubmissionsByEnvelope(submissions, env, envelopeStudents = []) {
  const all = Array.isArray(submissions) ? submissions : []
  if (!env) return all
  if (Array.isArray(envelopeStudents) && envelopeStudents.length > 0) {
    return filterSubmissionsByCenterSeats(all, envelopeStudents)
  }
  const sFrom = Number(env.seat_from)
  const sTo = Number(env.seat_to)
  if (!Number.isNaN(sFrom) && !Number.isNaN(sTo) && sFrom > 0 && sTo >= sFrom) {
    return all.filter((s) => {
      const seat = Number(s.seat_number)
      return !Number.isNaN(seat) && seat >= sFrom && seat <= sTo
    })
  }
  return all
}

export function mergeDisplaySheets(liveSheets, persistedSheets) {
  const live = Array.isArray(liveSheets) ? liveSheets : []
  const persisted = Array.isArray(persistedSheets) ? persistedSheets : []
  if (live.length === 0) return persisted
  if (persisted.length === 0) return live
  const merged = [...live]
  const seenIds = new Set(live.map((s) => s.id).filter(Boolean).map(String))
  const seenSeats = new Set(
    live
      .filter((s) => s.status !== 'duplicate_seat_conflict')
      .map((s) => String(s.seat_number || '').trim())
      .filter(Boolean)
  )
  for (const dbSheet of persisted) {
    const idStr = dbSheet.id != null ? String(dbSheet.id) : ''
    const seatStr = String(dbSheet.seat_number || '').trim()
    if ((idStr && seenIds.has(idStr)) || (seatStr && seenSeats.has(seatStr))) continue
    merged.push(dbSheet)
  }
  return merged
}
