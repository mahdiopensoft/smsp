import api from './api'

const BASE = 'api/exams/'

function resolveApiBaseUrl() {
  return String(api?.defaults?.baseURL || '').replace(/\/+$/, '')
}

export const directPrintService = {
  // ── 1. إدارة وفحص طابعات الشبكة المحلية والطابور المباشر (api/exams/printers/) ──
  async getPrinters(params = {}) {
    const { data } = await api.get(`${BASE}printers/`, { params })
    return data
  },

  async createPrinter(payload) {
    const { data } = await api.post(`${BASE}printers/`, payload)
    return data
  },

  async updatePrinter(id, payload) {
    const { data } = await api.patch(`${BASE}printers/${id}/`, payload)
    return data
  },

  async deletePrinter(id) {
    await api.delete(`${BASE}printers/${id}/`)
  },

  async setDefaultPrinter(id) {
    const { data } = await api.post(`${BASE}printers/${id}/set-default/`)
    return data
  },

  async discoverLocalPrinters() {
    const { data } = await api.get(`${BASE}printers/discover-local/`)
    return data
  },

  async testPrinterConnection(id) {
    const { data } = await api.post(`${BASE}printers/${id}/test-connection/`)
    return data
  },

  async printCalibrationPage(id) {
    const { data } = await api.post(`${BASE}printers/${id}/print-test-page/`)
    return data
  },

  // ── 2. طابور مهام الطباعة المباشرة وتغليف المظاريف (api/exams/print-jobs/) ──
  async getPrintJobs(params = {}) {
    const { data } = await api.get(`${BASE}print-jobs/`, { params })
    return data
  },

  async submitPrintJob(payload) {
    const { data } = await api.post(`${BASE}print-jobs/submit/`, payload, {
      timeout: 120000,
    })
    return data
  },

  async getPrintJobSummary(jobId) {
    const { data } = await api.get(`${BASE}print-jobs/${jobId}/summary/`)
    return data
  },

  async getPrintJobProgress(jobId) {
    const { data } = await api.get(`${BASE}print-jobs/${jobId}/summary/`)
    return data
  },

  async getPrintJobCenters(jobId, params = {}) {
    const { data } = await api.get(`${BASE}print-jobs/${jobId}/centers/`, { params })
    return data
  },

  async getPrintJobCenterItems(jobId, siteKey) {
    const { data } = await api.get(`${BASE}print-jobs/${jobId}/center-items/`, {
      params: { site_key: siteKey },
    })
    return data
  },

  async pausePrintJob(jobId) {
    const { data } = await api.post(`${BASE}print-jobs/${jobId}/pause/`)
    return data
  },

  async resumePrintJob(jobId) {
    const { data } = await api.post(`${BASE}print-jobs/${jobId}/resume/`)
    return data
  },

  async retryPrintJobEnvelope(jobId, envelopeId) {
    const { data } = await api.post(`${BASE}print-jobs/${jobId}/retry-envelope/`, {
      envelope_id: envelopeId,
    })
    return data
  },

  async retryPrintJobCenter(jobId, siteKey) {
    const { data } = await api.post(`${BASE}print-jobs/${jobId}/retry-center/`, {
      site_key: siteKey,
    })
    return data
  },

  async cancelPrintJob(jobId) {
    const { data } = await api.post(`${BASE}print-jobs/${jobId}/cancel/`)
    return data
  },

  async confirmPrintJobPrinted(jobId, payload = {}) {
    const { data } = await api.post(`${BASE}print-jobs/${jobId}/confirm-printed/`, payload)
    return data
  },

  async createDownloadToken(jobId) {
    const { data } = await api.post(`${BASE}print-jobs/${jobId}/download-token/`)
    return data
  },

  /**
   * Trigger a zero-RAM native browser streaming download (supports multi-GB ZIPs
   * with official Arabic filenames and HTTP Range resume).
   */
  async triggerStreamDownload(jobId, { kind = 'archive', siteKey = '', envelopeId = '' } = {}) {
    const res = await this.createDownloadToken(jobId)
    const token = res?.token
    if (!token) throw new Error('تعذّر إنشاء رابط التنزيل الآمن.')
    const qs = new URLSearchParams({ token, kind })
    if (siteKey) qs.set('site_key', String(siteKey))
    if (envelopeId) qs.set('envelope_id', String(envelopeId))
    const url = `${resolveApiBaseUrl()}/${BASE}print-jobs/${jobId}/stream-download/?${qs.toString()}`
    const a = document.createElement('a')
    a.href = url
    a.rel = 'noopener'
    a.style.display = 'none'
    document.body.appendChild(a)
    a.click()
    setTimeout(() => a.remove(), 1500)
  },
}
