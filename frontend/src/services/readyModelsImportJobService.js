import api from './api'

const BASE = '/api/exams/imported-models/'

export const readyModelsImportJobService = {
  async startCommitJob(payload) {
    const { data } = await api.post(`${BASE}start-commit-job/`, payload)
    return data
  },

  async startAppendJob(examId, payload) {
    const { data } = await api.post(`${BASE}${examId}/start-append-job/`, payload)
    return data
  },

  async getJobStatus(jobId) {
    const { data } = await api.get(`${BASE}import-job-status/${jobId}/`)
    return data
  },

  async getActiveJob(examId = null) {
    const params = examId ? { exam_id: examId } : {}
    const { data } = await api.get(`${BASE}active-import-job/`, { params })
    return data
  },
}
