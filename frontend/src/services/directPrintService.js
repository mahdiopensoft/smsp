import api from './api'

const BASE = 'api/exams/'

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
    const { data } = await api.delete(`${BASE}printers/${id}/`)
    return data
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

  // ── 2. طابور مهام الطباعة المباشرة للمراكز والمظاريف (api/exams/print-jobs/) ──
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

  async getPrintJobProgress(jobId) {
    const { data } = await api.get(`${BASE}print-jobs/${jobId}/progress/`)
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

  async cancelPrintJob(jobId) {
    const { data } = await api.post(`${BASE}print-jobs/${jobId}/cancel/`)
    return data
  },

  async confirmPrintJobPrinted(jobId) {
    const { data } = await api.post(`${BASE}print-jobs/${jobId}/confirm-printed/`)
    return data
  },

  async downloadPrintJobPdf(jobId) {
    const res = await api.get(`${BASE}print-jobs/${jobId}/download/`, {
      params: { mode: 'blob' },
      responseType: 'blob',
      timeout: 180000,
    })
    return new Blob([res.data], { type: 'application/pdf' })
  },
}
