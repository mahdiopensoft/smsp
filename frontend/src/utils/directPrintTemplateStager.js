import { examsService } from '@/services/examsService'
import { buildOfficialQuestionPaperPrintCss } from '@/components/omr_templates/questionPaperPrintStyles'

export function isTrueFalseQ(q) {
  const t = String(q?.questionType || q?.question_type || q?.type || '').toLowerCase()
  if (t.includes('true') || t.includes('false') || t.includes('صح') || t.includes('خطأ') || t === 'tf') {
    return true
  }
  const opts = Array.isArray(q?.options) ? q.options : []
  if (opts.length === 2) {
    return opts.some((o) => ['صح', 'صواب', 'true', 't'].includes(String(o.text || o.content || '').trim().toLowerCase()))
  }
  return false
}

export function isObjectiveOmrQ(q) {
  const t = String(q?.questionType || q?.question_type || '').toLowerCase().trim()
  return !(
    t.includes('essay') || t.includes('short') || t.includes('fill') || t.includes('match') ||
    t.includes('مقالي') || t.includes('إنشائي') || t.includes('انشائي') || t.includes('أكمل') || t.includes('توصيل')
  )
}

export function buildOmrSectionsForQuestions(questions) {
  const objQs = (questions || []).filter(isObjectiveOmrQ)
  if (!objQs.length) {
    return [{ id: 'sec1', title: 'أسئلة الاختيار من متعدد', type: 'mcq', from_q: 1, to_q: 20, choices: ['1', '2', '3', '4'], mark: 1 }]
  }
  const sorted = [...objQs].sort((a, b) => Number(a.orderIndex || 0) - Number(b.orderIndex || 0))
  const groups = []
  sorted.forEach((q, idx) => {
    const qNum = idx + 1
    const qType = isTrueFalseQ(q) ? 'true_false' : 'mcq'
    const mark = parseFloat(q.assignedMark || q.defaultMark || q.mark) || 1
    const last = groups[groups.length - 1]
    if (last && last.type === qType) {
      last.to_q = qNum
      last.marksSum += mark
      last.count += 1
    } else {
      groups.push({ type: qType, from_q: qNum, to_q: qNum, marksSum: mark, count: 1 })
    }
  })
  return groups.map((g, i) => ({
    id: `sec_${i + 1}`,
    title: g.type === 'true_false' ? 'أسئلة الصواب والخطأ' : 'أسئلة الاختيار من متعدد',
    type: g.type,
    from_q: g.from_q,
    to_q: g.to_q,
    choices: g.type === 'true_false' ? ['صح', 'خطأ'] : ['1', '2', '3', '4'],
    mark: Math.round((g.marksSum / Math.max(1, g.count)) * 10) / 10,
  }))
}

export function resolveExamPrintHeaderMeta(exam) {
  const e = exam || {}
  const subjectName = e.subjectName || e.subject_name || 'المادة الدراسية'
  const subjectCode = String(e.subject_id || (typeof e.subject === 'object' ? e.subject?.id : e.subject) || '1')
  const track = String(e.classTrackName || e.class_track_name || e.level_name || '').trim()
  const stage = String(e.stage_name || e.stageName || '').trim()
  let stageTitle = e.title || 'اختبار الشهادة العامة'
  if (track.includes('التاسع') || stage.includes('أساس') || stage.includes('اساس')) {
    stageTitle = track ? `اختبار الشهادة الأساسية (${track})` : 'اختبار الشهادة الأساسية'
  } else if (track.includes('ثانوي') || track.includes('علمي') || track.includes('أدبي') || stage.includes('ثانوي')) {
    stageTitle = track ? `اختبار الشهادة الثانوية العامة (${track})` : 'اختبار الشهادة الثانوية العامة'
  } else if (stage && track) {
    stageTitle = `اختبار ${stage} (${track})`
  } else if (track) {
    stageTitle = `اختبار ${track}`
  } else if (stage) {
    stageTitle = `اختبار ${stage}`
  }
  const rawYear = e.yearName || e.year_name || ''
  const examYear = rawYear && rawYear !== '-' ? String(rawYear) : ''
  const inst = e.institution_type || 'school'
  const emblemType = inst === 'university' ? 'university_seal' : (inst === 'institute' ? 'institute_seal' : 'republic_eagle')
  const ministryName = inst === 'university'
    ? 'وزارة التعليم العالي والبحث العلمي'
    : (inst === 'institute' ? 'وزارة التعليم الفني والتدريب المهني' : 'وزارة التربية والتعليم والبحث العلمي')
  return { subjectName, subjectCode, stageTitle, examYear, emblemType, ministryName }
}

export async function loadAllExamVersionsForStaging(examId) {
  const vRes = await examsService.getAllExamVersions({ exam: examId })
  const rawVersions = Array.isArray(vRes) ? vRes : (vRes?.data || vRes?.results || [])
  const seenIds = new Set()
  const versions = rawVersions.filter((v) => {
    if (!v?.id || seenIds.has(v.id)) return false
    seenIds.add(v.id)
    return true
  })
  if (!versions.length) return []
  const vIds = versions.map((v) => v.id)
  let versionsMap = {}
  try {
    const bulkRes = await examsService.getExamVersionsQuestionsBulk(examId, vIds)
    versionsMap = bulkRes?.versions || {}
  } catch (bulkErr) {
    console.warn('Bulk exam versions questions load failed, falling back to per-version fetch:', bulkErr)
    await Promise.all(
      versions.map(async (v) => {
        const res = await examsService.getExamVersionQuestions(examId, v.id)
        versionsMap[String(v.id)] = res || {}
      })
    )
  }
  return versions.map((v) => {
    const entry = versionsMap[String(v.id)] || versionsMap[v.id] || {}
    const qs = entry.questions || []
    const totalMarks = entry.total_marks ?? qs.reduce((s, q) => s + (Number(q.assignedMark) || 1), 0)
    const omrSections = buildOmrSectionsForQuestions(qs)
    const omrCount = qs.filter(isObjectiveOmrQ).length || 20
    return {
      versionId: v.id,
      versionCode: v.versionCode || String(v.id),
      questions: qs,
      totalMarks,
      omrSections,
      omrCount,
    }
  })
}

export function buildCenterVdpExtraCss(exam, documentTrack, paperLayout) {
  const isOmr = documentTrack === 'omr_sheets'
  if (isOmr) {
    const isOmrA4 = paperLayout === 'full_a4'
    const omrW = isOmrA4 ? '297mm' : '210mm'
    const omrH = isOmrA4 ? '210mm' : '148.5mm'
    return `
      @font-face { font-family: 'MinistryArabic'; src: url('/fonts/MinistryArabic-Regular.ttf') format('truetype'); font-weight: 400; font-style: normal; }
      @font-face { font-family: 'MinistryArabic'; src: url('/fonts/MinistryArabic-Bold.ttf') format('truetype'); font-weight: 700 900; font-style: normal; }
      @page { size: ${omrW} ${omrH}; margin: 0 !important; }
      html, body, #print-root, .packet-print-inner { margin: 0 !important; padding: 0 !important; background: #fff !important; }
      .d-print-none, .student-preview-strip, .measure-sandbox-hidden { display: none !important; }
      .packet-sheet-page { page-break-after: always !important; break-after: page !important; margin: 0 !important; padding: 0 !important; width: ${omrW} !important; height: ${omrH} !important; overflow: hidden !important; }
      .omr-sheet-frame, .omr-sheet-frame svg { width: ${omrW} !important; height: ${omrH} !important; display: block !important; margin: 0 !important; border: none !important; box-shadow: none !important; }
    `
  }
  const isA3 = paperLayout !== 'a4'
  const subj = (exam?.subjectName || exam?.subject_name || '').toLowerCase()
  const isLtr = subj.includes('english')
  const baseCss = buildOfficialQuestionPaperPrintCss({ isA3, isLtr })
  return `
    ${baseCss}
    @font-face { font-family: 'MinistryArabic'; src: url('/fonts/MinistryArabic-Bold.ttf') format('truetype'); font-weight: 700 900; font-style: normal; }
    @page { size: ${isA3 ? 'A3 landscape' : 'A4 portrait'}; margin: 1.5mm 2mm !important; }
    #print-root, .packet-print-inner { margin: 0 !important; padding: 0 !important; width: 100% !important; background: #fff !important; }
    .d-print-none, .student-preview-strip, .measure-sandbox-hidden { display: none !important; }
    .packet-sheet-page { page-break-after: always !important; break-after: page !important; margin: 0 !important; padding: 0 !important; width: 100% !important; }
    .question-paper-frame, .a3-spread-mode { box-shadow: none !important; border: none !important; padding: 0 !important; margin: 0 !important; width: 100% !important; max-width: none !important; }
    .a3-spread-mode .exam-sheet-frame.columns-two { display: grid !important; grid-template-columns: 1fr 1fr !important; gap: 2.5mm !important; width: 100% !important; height: 294mm !important; max-height: 294mm !important; align-items: stretch !important; }
  `
}
