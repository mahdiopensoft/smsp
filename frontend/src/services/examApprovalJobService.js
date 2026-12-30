import api from './api'

const BASE = '/api/exams/'

export const examApprovalJobService = {
  async getStatus(examId, { includeEligible = true } = {}) {
    const { data } = await api.get(`${BASE}exam-archive/${examId}/approval-job-status/`, {
      params: { include_eligible: includeEligible ? 'true' : 'false' },
    })
    return data
  },

  async startJob(examId) {
    const { data } = await api.post(`${BASE}exam-archive/${examId}/start-approval-job/`)
    return data
  },
}
