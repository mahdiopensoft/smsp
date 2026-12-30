export const APPROVAL_STAGE_ORDER = ['preparing', 'freezing_keys', 'seating_students', 'finalizing']

export const APPROVAL_STATUS_BADGES = {
  queued: 'في طابور المعالجة',
  preparing: 'التحقق وحصر الطلاب',
  freezing_keys: 'تجميد مفاتيح الإجابة',
  seating_students: 'جاري تسكين الطلاب',
  finalizing: 'الاعتماد النهائي',
  completed: 'مكتمل ومعتمد رسمياً',
  failed: 'تعثّرت عملية الاعتماد',
}

export const APPROVAL_PIPELINE_STEPS = [
  { key: 'preparing', num: 1, label: 'التحقق والحصر' },
  { key: 'freezing_keys', num: 2, label: 'تجميد المفاتيح' },
  { key: 'seating_students', num: 3, label: 'تسكين الطلاب' },
  { key: 'finalizing', num: 4, label: 'الاعتماد النهائي' },
]

export function formatCountInt(val) {
  const n = Number(val || 0)
  return Number.isFinite(n) ? n.toLocaleString('en-US') : '0'
}

export function formatApprovalDuration(sec) {
  if (sec == null || !Number.isFinite(Number(sec)) || Number(sec) <= 0) return ''
  const total = Math.round(Number(sec))
  if (total < 60) return `${total} ث`
  const mins = Math.floor(total / 60)
  const rem = total % 60
  return rem > 0 ? `${mins} د ${rem} ث` : `${mins} د`
}

export function buildApprovalPipelineSteps(job) {
  const curStatus = job?.status
  const curIdx = APPROVAL_STAGE_ORDER.indexOf(curStatus)
  return APPROVAL_PIPELINE_STEPS.map((step, idx) => {
    let state = 'pending'
    if (curStatus === 'completed') state = 'done'
    else if (curStatus === 'failed') {
      state = idx === 0 && (job?.progress_percent || 0) <= 5
        ? 'failed'
        : (idx < Math.max(1, curIdx) ? 'done' : 'failed')
    } else if (curStatus === 'queued') state = idx === 0 ? 'active' : 'pending'
    else if (curIdx > idx) state = 'done'
    else if (curIdx === idx) state = 'active'
    return { ...step, state }
  })
}
