import api from './api'

const BASE = 'api/academic/'

const fetchAllPages = async (endpoint) => {
    let results = []
    let url = endpoint
    while (url) {
        // Strip absolute domain and keep relative api/ path intact for Axios baseURL
        const cleanUrl = url.replace(/^https?:\/\/[^\/]+\//, '')
        const { data } = await api.get(cleanUrl)
        if (data && data.results) {
            results = results.concat(data.results)
            url = data.next ? data.next : null
        } else {
            return data // Fallback if not paginated
        }
    }
    return results
}

export const academicService = {
    // Organizations (Core: api/common/branch/)
    async getOrganizations() {
        const { data } = await api.get('api/common/branch/')
        return data?.data || data?.results || (Array.isArray(data) ? data : [])
    },
    async createOrganization(payload) {
        const { data } = await api.post('api/common/branch/', payload)
        return data?.data ?? data
    },
    async updateOrganization(id, payload) {
        const { data } = await api.patch(`api/common/branch/${id}/`, payload)
        return data?.data ?? data
    },
    async deleteOrganization(id) {
        await api.delete(`api/common/branch/${id}/`)
    },

    // Academic Years
    async getAcademicYears() {
        return await fetchAllPages(`${BASE}academic-years/`)
    },
    async createAcademicYear(payload) {
        const { data } = await api.post(`${BASE}academic-years/`, payload)
        return data
    },
    async updateAcademicYear(id, payload) {
        const { data } = await api.patch(`${BASE}academic-years/${id}/`, payload)
        return data
    },
    async deleteAcademicYear(id) {
        await api.delete(`${BASE}academic-years/${id}/`)
    },

    // Tracks (المسارات الدراسية)
    async getTracks() {
        return await fetchAllPages(`${BASE}tracks/`)
    },
    async createTrack(payload) {
        const { data } = await api.post(`${BASE}tracks/`, payload)
        return data
    },
    async updateTrack(id, payload) {
        const { data } = await api.patch(`${BASE}tracks/${id}/`, payload)
        return data
    },
    async deleteTrack(id) {
        await api.delete(`${BASE}tracks/${id}/`)
    },

    // Stages (المراحل الدراسية — قائمة منسدلة ثابتة متطابقة مع الكنترول)
    async getStages() {
        try {
            const { data } = await api.get('/choices/ClassPhaseChoice/')
            return data?.data || data || [
                { id: 1, name: 'أساسي', name_ar: 'أساسي', name_en: 'Primary' },
                { id: 2, name: 'إعدادي', name_ar: 'إعدادي', name_en: 'Preparatory' },
                { id: 3, name: 'ثانوي', name_ar: 'ثانوي', name_en: 'Secondary' },
            ]
        } catch {
            return [
                { id: 1, name: 'أساسي', name_ar: 'أساسي', name_en: 'Primary' },
                { id: 2, name: 'إعدادي', name_ar: 'إعدادي', name_en: 'Preparatory' },
                { id: 3, name: 'ثانوي', name_ar: 'ثانوي', name_en: 'Secondary' },
            ]
        }
    },

    async getClassTypes() {
        try {
            const { data } = await api.get('/choices/ClassTypeChoice/')
            return data?.data || data || [
                { id: 1, name: 'منتظم', name_ar: 'منتظم', name_en: 'Regular' },
                { id: 2, name: 'مخصص', name_ar: 'مخصص', name_en: 'Special' },
            ]
        } catch {
            return [
                { id: 1, name: 'منتظم', name_ar: 'منتظم', name_en: 'Regular' },
                { id: 2, name: 'مخصص', name_ar: 'مخصص', name_en: 'Special' },
            ]
        }
    },

    // Levels (الصفوف الدراسية)
    async getLevels() {
        return await fetchAllPages(`${BASE}levels/`)
    },
    async createLevel(payload) {
        const { data } = await api.post(`${BASE}levels/`, payload)
        return data
    },
    async updateLevel(id, payload) {
        const { data } = await api.patch(`${BASE}levels/${id}/`, payload)
        return data
    },
    async deleteLevel(id) {
        await api.delete(`${BASE}levels/${id}/`)
    },

    // Class Tracks (ربط الصفوف بالمسارات)
    async getClassTracks() {
        return await fetchAllPages(`${BASE}class-tracks/`)
    },
    async createClassTrack(payload) {
        const { data } = await api.post(`${BASE}class-tracks/`, payload)
        return data
    },
    async updateClassTrack(id, payload) {
        const { data } = await api.patch(`${BASE}class-tracks/${id}/`, payload)
        return data
    },
    async deleteClassTrack(id) {
        await api.delete(`${BASE}class-tracks/${id}/`)
    },

    // Subjects (المواد الدراسية)
    async getSubjects() {
        return await fetchAllPages(`${BASE}subjects/`)
    },
    async createSubject(payload) {
        const { data } = await api.post(`${BASE}subjects/`, payload)
        return data
    },
    async updateSubject(id, payload) {
        const { data } = await api.patch(`${BASE}subjects/${id}/`, payload)
        return data
    },
    async deleteSubject(id) {
        await api.delete(`${BASE}subjects/${id}/`)
    },

    // Class Subjects (مواد مسارات الصفوف)
    async getClassSubjects() {
        return await fetchAllPages(`${BASE}class-subjects/`)
    },
    async createClassSubject(payload) {
        const { data } = await api.post(`${BASE}class-subjects/`, payload)
        return data
    },
    async updateClassSubject(id, payload) {
        const { data } = await api.patch(`${BASE}class-subjects/${id}/`, payload)
        return data
    },
    async deleteClassSubject(id) {
        await api.delete(`${BASE}class-subjects/${id}/`)
    },

    // Semesters (الفصول الدراسية)
    async getSemesters() {
        return await fetchAllPages(`${BASE}semesters/`)
    },
    async createSemester(payload) {
        const { data } = await api.post(`${BASE}semesters/`, payload)
        return data
    },
    async updateSemester(id, payload) {
        const { data } = await api.patch(`${BASE}semesters/${id}/`, payload)
        return data
    },
    async deleteSemester(id) {
        await api.delete(`${BASE}semesters/${id}/`)
    },

    // School Units (وحدات المدارس)
    async getSchoolUnits(params = {}) {
        try {
            const { data } = await api.get(`${BASE}school-units/all/`, { params })
            if (Array.isArray(data)) return data
            if (Array.isArray(data?.data)) return data.data
            if (Array.isArray(data?.results)) return data.results
        } catch (e) {
            console.warn("getSchoolUnits all endpoint fallback:", e)
        }
        const query = params && Object.keys(params).length ? '?' + new URLSearchParams(params).toString() : ''
        return await fetchAllPages(`${BASE}school-units/${query}`)
    },

    // Institute Units (وحدات المعاهد)
    async getInstituteUnits(params = {}) {
        try {
            const { data } = await api.get(`${BASE}institutes/units/all/`, { params })
            if (Array.isArray(data)) return data
            if (Array.isArray(data?.data)) return data.data
            if (Array.isArray(data?.results)) return data.results
        } catch (e) {
            console.warn("getInstituteUnits all endpoint fallback:", e)
        }
        const query = params && Object.keys(params).length ? '?' + new URLSearchParams(params).toString() : ''
        return await fetchAllPages(`${BASE}institutes/units/${query}`)
    },

    // Units (الوحدات)
    async getUnits(params = {}) {
        const isSchool = params.institution_type === 'school' || params.school_subject || params.class_track_id || params.class_track || params.stage_id || params.stage
        if (isSchool) {
            return await this.getSchoolUnits(params)
        }
        if (params.institution_type === 'institute' || params.institute_subject) {
            return await this.getInstituteUnits(params)
        }
        try {
            const { data } = await api.get(`${BASE}units/all/`, { params })
            if (Array.isArray(data)) return data
            if (Array.isArray(data?.data)) return data.data
            if (Array.isArray(data?.results)) return data.results
        } catch (e) {
            console.warn("getUnits all endpoint fallback:", e)
        }
        const query = params && Object.keys(params).length ? '?' + new URLSearchParams(params).toString() : ''
        return await fetchAllPages(`${BASE}units/${query}`)
    },
    async createUnit(payload) {
        const { data } = await api.post(`${BASE}units/`, payload)
        return data
    },
    async updateUnit(id, payload) {
        const { data } = await api.patch(`${BASE}units/${id}/`, payload)
        return data
    },
    async deleteUnit(id) {
        await api.delete(`${BASE}units/${id}/`)
    },

    // School Lessons (دروس المدارس)
    async getSchoolLessons(params = {}) {
        try {
            const { data } = await api.get(`${BASE}school-lessons/all/`, { params })
            const list = Array.isArray(data) ? data : (data?.data || data?.results || [])
            if (list.length > 0) return list
        } catch (e) {
            console.warn("getSchoolLessons all endpoint fallback:", e)
        }
        const query = params && Object.keys(params).length ? '?' + new URLSearchParams(params).toString() : ''
        return await fetchAllPages(`${BASE}school-lessons/${query}`)
    },

    // Lessons (الدروس)
    async getLessons(params = {}) {
        const isSchool = params.institution_type === 'school' || params.school_subject || params.class_track_id || params.class_track || params.stage_id || params.stage
        if (isSchool) {
            return await this.getSchoolLessons(params)
        }
        try {
            const { data } = await api.get(`${BASE}lessons/all/`, { params })
            const list = Array.isArray(data) ? data : (data?.data || data?.results || [])
            if (list.length > 0) return list
        } catch (e) {
            console.warn("getLessons all endpoint fallback:", e)
        }
        // Fallback: load all available lessons
        try {
            const [schoolRes, univRes] = await Promise.all([
                api.get(`${BASE}school-lessons/all/`).catch(() => ({ data: [] })),
                api.get(`${BASE}lessons/all/`).catch(() => ({ data: [] }))
            ])
            const sList = Array.isArray(schoolRes.data) ? schoolRes.data : (schoolRes.data?.data || schoolRes.data?.results || [])
            const uList = Array.isArray(univRes.data) ? univRes.data : (univRes.data?.data || univRes.data?.results || [])
            const map = new Map()
            for (const item of [...(univRes ? uList : []), ...(schoolRes ? sList : [])]) {
                if (item && item.id) map.set(item.id, item)
            }
            if (map.size > 0) return Array.from(map.values())
        } catch (e) {
            console.warn("getLessons dual fallback:", e)
        }
        const query = params && Object.keys(params).length ? '?' + new URLSearchParams(params).toString() : ''
        return await fetchAllPages(`${BASE}lessons/${query}`)
    },
    async createLesson(payload) {
        const { data } = await api.post(`${BASE}lessons/`, payload)
        return data
    },
    async updateLesson(id, payload) {
        const { data } = await api.patch(`${BASE}lessons/${id}/`, payload)
        return data
    },
    async deleteLesson(id) {
        await api.delete(`${BASE}lessons/${id}/`)
    },

    // Learning Outcomes (مخرجات التعلم)
    async getLearningOutcomes() {
        return await fetchAllPages(`${BASE}learning-outcomes/`)
    },
    async createLearningOutcome(payload) {
        const { data } = await api.post(`${BASE}learning-outcomes/`, payload)
        return data
    },
    async updateLearningOutcome(id, payload) {
        const { data } = await api.patch(`${BASE}learning-outcomes/${id}/`, payload)
        return data
    },
    async deleteLearningOutcome(id) {
        await api.delete(`${BASE}learning-outcomes/${id}/`)
    },



    // Students (الطلاب)
    async getStudents() {
        return await fetchAllPages(`${BASE}students/`)
    },
    async createStudent(payload) {
        const { data } = await api.post(`${BASE}students/`, payload)
        return data
    },
    async updateStudent(id, payload) {
        const { data } = await api.patch(`${BASE}students/${id}/`, payload)
        return data
    },
    async deleteStudent(id) {
        await api.delete(`${BASE}students/${id}/`)
    },

    // Exam Periods
    async getExamPeriods(params = {}) {
        return await fetchAllPages(`${BASE}exam-periods/`, params)
    },
    async getSchoolExamPeriods(params = {}) {
        return await fetchAllPages(`${BASE}school-exam-periods/`, params)
    },
    async getGuardians(params = {}) {
        return await fetchAllPages(`${BASE}guardians/`, params)
    },
    async getExamSchedules(params = {}) {
        return await fetchAllPages('exams/exam-schedules/', params)
    },
}
