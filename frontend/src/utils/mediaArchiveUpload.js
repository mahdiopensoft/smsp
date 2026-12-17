import api from '@/services/api'

/**
 * Shared helper for Scientific Studios (REQ-14, REQ-15, REQ-16, REQ-18):
 * Uploads a generated 300-DPI PNG Blob directly into AcademicMediaAsset (REQ-17)
 * bound to the current Subject / Unit / Lesson, and returns the created asset.
 */
export async function uploadStudioImageToArchive({
  blob,
  filename = 'diagram.png',
  title = 'رسم علمي',
  assetType = 'image',
  tags = '',
  sourceMetadata = {},
  academicContext = {},
}) {
  const fd = new FormData()
  fd.append('file', blob, filename)
  fd.append('title', title)
  fd.append('asset_type', assetType)
  fd.append('tags', tags)
  fd.append('source_metadata', JSON.stringify(sourceMetadata || {}))
  fd.append('allow_duplicate', 'true')

  const unwrapId = (v) => (v && typeof v === 'object' ? (v.id ?? v.value ?? '') : v)
  const inst = academicContext?.institution_type || 'school'
  fd.append('institution_type', inst)
  if (inst === 'school') {
    const sId = unwrapId(academicContext.subjectId)
    const uId = unwrapId(academicContext.unitId)
    const lId = unwrapId(academicContext.lessonId)
    if (sId) fd.append('school_subject', String(sId))
    if (uId) fd.append('school_unit', String(uId))
    if (lId) fd.append('school_lesson', String(lId))
  } else if (inst === 'university') {
    const ssId = unwrapId(academicContext.semesterSubjectId)
    const uId = unwrapId(academicContext.unitId)
    const lId = unwrapId(academicContext.lessonId)
    if (ssId) fd.append('university_semester_subject', String(ssId))
    if (uId) fd.append('university_unit', String(uId))
    if (lId) fd.append('university_lesson', String(lId))
  } else if (inst === 'institute') {
    const isId = unwrapId(academicContext.instituteSubjectId)
    const uId = unwrapId(academicContext.unitId)
    const lId = unwrapId(academicContext.lessonId)
    if (isId) fd.append('institute_subject', String(isId))
    if (uId) fd.append('institute_unit', String(uId))
    if (lId) fd.append('institute_lesson', String(lId))
  }

  const resp = await api.post('/api/bank/media-assets/', fd, {
    headers: { 'Content-Type': 'multipart/form-data' },
  })
  return resp?.data?.data || resp?.data
}

/**
 * Rasterize an SVG element cleanly to a crisp high-DPI white-background PNG Blob for laser exam printing.
 */
export function svgElementToPngBlob(svgEl, width = 1400, height = 840) {
  return new Promise((resolve, reject) => {
    try {
      const clone = svgEl.cloneNode(true)
      clone.setAttribute('xmlns', 'http://www.w3.org/2000/svg')
      clone.setAttribute('width', String(width))
      clone.setAttribute('height', String(height))
      // Remove editor-only selection halos or grid lines marked data-editor-only
      clone.querySelectorAll('[data-editor-only="true"]').forEach((el) => el.remove())

      const svgStr = new XMLSerializer().serializeToString(clone)
      const svgBlob = new Blob([svgStr], { type: 'image/svg+xml;charset=utf-8' })
      const url = URL.createObjectURL(svgBlob)
      const img = new Image()
      img.onload = () => {
        const canvas = document.createElement('canvas')
        canvas.width = width
        canvas.height = height
        const ctx = canvas.getContext('2d')
        ctx.fillStyle = '#ffffff'
        ctx.fillRect(0, 0, width, height)
        ctx.drawImage(img, 0, 0, width, height)
        URL.revokeObjectURL(url)
        canvas.toBlob((pngBlob) => {
          if (pngBlob) resolve(pngBlob)
          else reject(new Error('Failed to export PNG'))
        }, 'image/png', 1.0)
      }
      img.onerror = (err) => {
        URL.revokeObjectURL(url)
        reject(err)
      }
      img.src = url
    } catch (e) {
      reject(e)
    }
  })
}
