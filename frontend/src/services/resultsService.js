import api from './api'

const BASE = 'api/results/'

function sanitizeFilenamePart(text) {
  return String(text || '')
    .trim()
    .replace(/[\\/:*?"<>|]+/g, '')
    .replace(/\s+/g, '_')
}

function todayStamp() {
  return new Date().toISOString().slice(0, 10)
}

function triggerBlobDownload(blobData, filename) {
  const blob = new Blob([blobData], { type: 'text/csv;charset=utf-8;' })
  const url = window.URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.setAttribute('download', filename)
  document.body.appendChild(link)
  link.click()
  link.remove()
  window.URL.revokeObjectURL(url)
}

export function extractApiError(err, fallback = 'حدث خطأ أثناء تنفيذ العملية.') {
  const data = err?.response?.data
  if (!data) return err?.message || fallback
  if (typeof data === 'string') return data
  return (
    data.detail ||
    data.details?.detail ||
    data.details?.message ||
    data.message ||
    fallback
  )
}

export const resultsService = {
  emptyPage(pageSize = 10) {
    return {
      results: [],
      count: 0,
      pagination: {
        count: 0,
        current_page: 1,
        num_pages: 1,
        page_size: pageSize,
        has_next: false,
        has_previous: false,
      },
    }
  },

  async listPaged(endpoint, tableParams = {}, extraFilters = {}) {
    const raw = tableParams?.params && typeof tableParams.params === 'object' ? tableParams.params : tableParams
    const base = typeof raw === 'object' && raw ? { ...raw } : {}
    if (!base.page_size && base.perPage) {
      base.page_size = base.perPage
    }
    delete base.perPage
    delete base.hasPagination
    if (base.filters && typeof base.filters === 'object' && Object.keys(base.filters).length === 0) {
      delete base.filters
    }
    const merged = { page: 1, page_size: 10, ...base, ...extraFilters }
    if (!merged.search && merged.txt_search) {
      merged.search = merged.txt_search
    }
    delete merged.txt_search
    const cleanParams = Object.fromEntries(
      Object.entries(merged).filter(([, v]) => v !== null && v !== undefined && v !== '')
    )
    return api.get(`${BASE}${endpoint}`, { params: cleanParams })
  },

  async getEligibleExams() {
    const { data } = await api.get(`${BASE}student-grades/eligible-exams/`)
    return data?.results || []
  },

  async getReadiness(examId, distributionPlanId) {
    const params = { exam_id: examId }
    if (distributionPlanId) params.distribution_plan_id = distributionPlanId
    const { data } = await api.get(`${BASE}student-grades/readiness/`, { params })
    return data
  },

  async postExamGrades(payload) {
    const { data } = await api.post(`${BASE}student-grades/post-exam/`, payload)
    return data
  },

  async approveExamGrades(examId) {
    const { data } = await api.post(`${BASE}student-grades/approve-exam/`, { exam_id: examId })
    return data
  },

  async dispatchExamGrades(examId, notes = '') {
    const { data } = await api.post(`${BASE}student-grades/dispatch-exam/`, { exam_id: examId, notes })
    return data
  },

  async getExamSummary(params = {}) {
    const { data } = await api.get(`${BASE}student-grades/summary/`, { params })
    return data
  },

  async getGradeInspection(gradeId) {
    const { data } = await api.get(`${BASE}student-grades/${gradeId}/inspection/`)
    return data
  },

  async adjustGrade(gradeId, payload) {
    const { data } = await api.post(`${BASE}student-grades/${gradeId}/adjust/`, payload)
    return data
  },

  async rollbackBatch(batchId, reason) {
    const { data } = await api.post(`${BASE}dispatch-batches/${batchId}/rollback/`, { reason })
    return data
  },

  async downloadGradesCsv(params = {}, filename = '') {
    const { data } = await api.get(`${BASE}student-grades/export-csv/`, {
      params,
      responseType: 'blob',
    })
    const safeName = filename || `سجل_كشوف_درجات_الطلاب_${todayStamp()}.csv`
    triggerBlobDownload(data, safeName)
  },

  async downloadBatchCsv(batchId, batchInfo = {}) {
    const { data } = await api.get(`${BASE}dispatch-batches/${batchId}/export-csv/`, {
      responseType: 'blob',
    })
    const examPart = sanitizeFilenamePart(batchInfo?.exam_title)
    const subjPart = sanitizeFilenamePart(batchInfo?.subject_name)
    const parts = ['كشف_درجات_الكنترول', examPart, subjPart, todayStamp()].filter(Boolean)
    triggerBlobDownload(data, `${parts.join('_')}.csv`)
  },
}

export default resultsService
