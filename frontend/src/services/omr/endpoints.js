  /**
 * API endpoints — organized by module for OMR and Exam Management.
 */

import api from './client.js'

// ── Auth ──
export const authAPI = {
  login: (email, password) => api.post('/accounts/auth/login/', { email, password }),
  refresh: (refresh) => api.post('/accounts/auth/refresh/', { refresh }),
  register: (data) => api.post('/accounts/auth/register/', data),
  getProfile: () => api.get('/accounts/profile/'),
  updateProfile: (data) => api.patch('/accounts/profile/', data),
}

// ── Academics ──
export const departmentsAPI = {
  list: (params) => api.get('/academics/departments/', { params }),
  get: (id) => api.get(`/academics/departments/${id}/`),
  create: (data) => api.post('/academics/departments/', data),
  update: (id, data) => api.patch(`/academics/departments/${id}/`, data),
  delete: (id) => api.delete(`/academics/departments/${id}/`),
}

export const coursesAPI = {
  list: (params) => api.get('/academics/courses/', { params }),
  get: (id) => api.get(`/academics/courses/${id}/`),
  create: (data) => api.post('/academics/courses/', data),
  update: (id, data) => api.patch(`/academics/courses/${id}/`, data),
  delete: (id) => api.delete(`/academics/courses/${id}/`),
}

export const studentsAPI = {
  list: (params) => api.get('/academics/students/', { params }),
  get: (id) => api.get(`/academics/students/${id}/`),
  create: (data) => api.post('/academics/students/', data),
  update: (id, data) => api.patch(`/academics/students/${id}/`, data),
  delete: (id) => api.delete(`/academics/students/${id}/`),
}

// ── Exams (Linked to OMR) ──
export const examsAPI = {
  list: (params) => api.get('/api/exams/exams/', { params }),
  get: (id) => api.get(`/api/exams/exams/${id}/`),
  create: (data) => api.post('/api/exams/exams/', data),
  update: (id, data) => api.patch(`/api/exams/exams/${id}/`, data),
  delete: (id) => api.delete(`/api/exams/exams/${id}/`),
  setAnswerKey: (id, data) => api.post(`/api/exams/exams/${id}/answer-key/`, data),
}

// ── Templates ──
export const templatesAPI = {
  list: (params) => api.get('/api/templates-engine/exam-templates/', { params }),
  get: (id) => api.get(`/api/templates-engine/exam-templates/${id}/`),
  create: (data) => api.post('/api/templates-engine/exam-templates/', data),
  update: (id, data) => api.patch(`/api/templates-engine/exam-templates/${id}/`, data),
  delete: (id) => api.delete(`/api/templates-engine/exam-templates/${id}/`),
  validate: (id) => api.post(`/api/templates-engine/exam-templates/${id}/validate/`),
  generate: (data) => api.post('/api/templates-engine/generate/', data),
  createVersion: (id, notes) => api.post(`/api/templates-engine/exam-templates/${id}/create-version/`, { notes }),
}

// ── Submissions & Results ──
export const submissionsAPI = {
  list: (params) => api.get('/api/submissions/submissions/', { params }),
  getStats: (params) => api.get('/api/submissions/submissions/stats/', { params }),
  get: (id) => api.get(`/api/submissions/submissions/${id}/`),
  reprocess: (id) => api.post(`/api/submissions/submissions/${id}/reprocess/`),
  updateReview: (id, data) => api.post(`/api/submissions/submissions/${id}/update_review/`, data),
  delete: (id) => api.delete(`/api/submissions/submissions/${id}/`),
  process: (id) => api.post(`/api/submissions/submissions/${id}/process/`),
  bulkUpload: (formData, config = {}) => api.post('/api/submissions/submissions/bulk-upload/', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
    ...config,
  }),
  getBatchProgress: (token) => api.get(`/api/omr/batch-progress/${encodeURIComponent(token)}/`),
  listDiscrepancyReports: (params) => api.get('/api/omr/envelope-discrepancy/', { params }),
  createDiscrepancyReport: (data) => api.post('/api/omr/envelope-discrepancy/', data),
}

export const batchesAPI = {
  list: (params) => api.get('/api/submissions/submission-batches/', { params }),
  get: (id) => api.get(`/api/submissions/submission-batches/${id}/`),
  create: (data) => api.post('/api/submissions/submission-batches/', data),
  process: (id) => api.post(`/api/submissions/submission-batches/${id}/process/`),
}

// ── 1. شاشة المراجعة البشرية والتدقيق ──
export const humanReviewAPI = {
  list: (params) => api.get('/api/omr/human-review/', { params }),
  getStats: (params) => api.get('/api/omr/human-review/stats/', { params }),
  approveReview: (id) => api.post(`/api/omr/human-review/${id}/approve-review/`),
  overrideQuestion: (id, data) => api.post(`/api/omr/human-review/${id}/override-question/`, data),
}

// ── 2. شاشة الاستخراج الكامل المباشر ──
export const omrExtractionAPI = {
  uploadAndExtract: (formData) => api.post('/api/omr/omr-extraction/upload-and-extract/', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  }),
}

// ── 3. شاشة المختبر والمسح الضوئي ──
export const omrScannerLabAPI = {
  getAnswerKey: (params) => api.get('/api/omr/omr-scanner/answer-key/', { params }),
  scanSheet: (data) => api.post('/api/omr/omr-scanner/scan-sheet/', data),
}

// ── 4. شاشة أوراق الإجابة ومكتبة القوالب ──
export const omrBubbleSheetsAPI = {
  list: (params) => api.get('/api/omr/omr-bubble-sheets/', { params }),
  getQualityAudit: (id) => api.get(`/api/omr/omr-bubble-sheets/${id}/quality-audit/`),
}

// ── 5. شاشة تصميم القوالب الهندسية (CAD) ومعايرة القوالب الخارجية ──
export const omrTemplatesAPI = {
  list: (params) => api.get('/api/omr/omr-templates/', { params }),
  get: (id) => api.get(`/api/omr/omr-templates/${id}/`),
  create: (data) => api.post('/api/omr/omr-templates/', data),
  update: (id, data) => api.patch(`/api/omr/omr-templates/${id}/`, data),
  delete: (id) => api.delete(`/api/omr/omr-templates/${id}/`),
  validateLayout: (data) => api.post('/api/omr/omr-templates/validate-layout/', data),
  exportJson: (id) => api.get(`/api/omr/omr-templates/${id}/export-json/`),
  calibrateExternal: (formData) => api.post('/api/omr/omr-templates/calibrate-external/', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  }),
}

// ── 5.1 المراقبة الزمنية الحية والعتاد والذكاء الاصطناعي ──
export const omrTelemetryAPI = {
  getTelemetry: () => api.get('/api/omr/telemetry/'),
  resetTelemetry: () => api.post('/api/omr/telemetry/reset/'),
  getAiMetrics: () => api.get('/api/omr/ai-metrics/'),
  runModelArena: (formData) => api.post('/api/omr/model-arena/', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
    timeout: 120000,
  }),
  getHotFolderStatus: () => api.get('/api/omr/hotfolder/status/'),
  saveHotFolderConfig: (data) => api.post('/api/omr/hotfolder/config/', data),
  triggerHotFolderScan: (data = {}) => api.post('/api/omr/hotfolder/scan-now/', data, { timeout: 180000 }),
  runRemarkAudit: (formData) => api.post('/api/omr/remark-audit/', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
    timeout: 120000,
  }),
}

// ── 6. شاشة سجل الدرجات والترحيل لنظام الكنترول ──
export const gradebookAPI = {
  getScopeOptions: (params, config = {}) => api.get('/api/omr/gradebook/scope-options/', { params, skipInterceptor: true, ...config }),
  list: (params, config = {}) => api.get('/api/omr/gradebook/', { params, skipInterceptor: true, ...config }),
  getByOffice: (params, config = {}) => api.get('/api/omr/gradebook/by-office/', { params, skipInterceptor: true, ...config }),
  getBySchool: (params, config = {}) => api.get('/api/omr/gradebook/by-school/', { params, skipInterceptor: true, ...config }),
  getByDirectorate: (params, config = {}) => api.get('/api/omr/gradebook/by-directorate/', { params, skipInterceptor: true, ...config }),
  getRoster: (examId, params, config = {}) => api.get(`/api/omr/gradebook/${examId}/`, { params, skipInterceptor: true, ...config }),
  getCenters: (examId, params, config = {}) => api.get(`/api/omr/gradebook/${examId}/centers/`, { params, skipInterceptor: true, ...config }),
  getReceipts: (examId, params, config = {}) => api.get(`/api/omr/gradebook/${examId}/receipts/`, { params, skipInterceptor: true, ...config }),
  getSubjects: (params, config = {}) => api.get('/api/omr/gradebook/subjects/', { params, skipInterceptor: true, ...config }),
  dispatchToControl: (examId, data, config = {}) => api.post(`/api/omr/gradebook/${examId}/dispatch-to-control/`, data, config),
  rollbackDispatch: (examId, data, config = {}) => api.post(`/api/omr/gradebook/${examId}/rollback-dispatch/`, data, config),
  getPsychometrics: (examId, params, config = {}) => api.get(`/api/omr/gradebook/${examId}/psychometrics/`, { params, skipInterceptor: true, ...config }),
  exportControlSheetUrl: (examId) => `/api/omr/gradebook/${examId}/export-control-sheet/`,
}

// ── 7. شاشة المطابقة والتحقق من الأوراق المفقودة والرقابة الشاملة ──
export const verificationAPI = {
  list: (params) => api.get('/api/omr/verification/', { params }),
  getByOffice: (params) => api.get('/api/omr/verification/by-office/', { params }),
  getByDirectorate: (params) => api.get('/api/omr/verification/by-directorate/', { params }),
  getBySchool: (params) => api.get('/api/omr/verification/by-school/', { params }),
  getRoster: (examId, params) => api.get(`/api/omr/verification/${examId}/`, { params }),
  getSubjects: (params) => api.get('/api/omr/verification/subjects/', { params }),
}
