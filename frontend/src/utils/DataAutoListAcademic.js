import shared from "external-components";

const DEFAULT_CLASS_PHASES = [
  { id: 1, name: "أساسي", name_ar: "أساسي", name_en: "Primary" },
  { id: 2, name: "إعدادي", name_ar: "إعدادي", name_en: "Preparatory" },
  { id: 3, name: "ثانوي", name_ar: "ثانوي", name_en: "Secondary" },
];

const DEFAULT_CLASS_TYPES = [
  { id: 1, name: "منتظم", name_ar: "منتظم", name_en: "Regular" },
  { id: 2, name: "مخصص", name_ar: "مخصص", name_en: "Special" },
];

function fetchClassPhases() {
  return shared
    .getData({ path: "choices/ClassPhaseChoice/" })
    .then((res) => (Array.isArray(res) && res.length ? res : DEFAULT_CLASS_PHASES))
    .catch(() => DEFAULT_CLASS_PHASES);
}

function fetchClassTypes() {
  return shared
    .getData({ path: "choices/ClassTypeChoice/" })
    .then((res) => (Array.isArray(res) && res.length ? res : DEFAULT_CLASS_TYPES))
    .catch(() => DEFAULT_CLASS_TYPES);
}

function fetchCoreBranches(raw) {
  if (!raw) return Promise.resolve([]);

  if (typeof raw === "object" && (raw.id || raw.value)) {
    const idVal = raw.id || raw.value;
    return shared
      .getData({ path: `api/common/branch/${idVal}/` })
      .then((item) => {
        if (Array.isArray(item)) return item;
        if (item && typeof item === "object") return [item];
        return [];
      });
  }

  let instType = "school";
  let govVal = null;
  let dirVal = null;
  let parentVal = null;
  let isActive;

  if (typeof raw === "object") {
    if (raw.institution_type === "__none__") return Promise.resolve([]);
    if (raw.institution_type && raw.institution_type !== "all") {
      instType = raw.institution_type;
    }
    govVal = raw.governorate || raw.governorate_id || raw.fk_governorate || null;
    dirVal = raw.directorate || raw.directorate_id || raw.fk_directorate || null;
    parentVal = raw.parent || null;
    isActive = raw.is_active;
  } else if (typeof raw === "string") {
    if (raw === "__none__") return Promise.resolve([]);
    if (raw !== "all") instType = raw;
  }

  if (instType === "school" && (!govVal || !dirVal)) {
    return Promise.resolve([]);
  }
  if ((instType === "university" || instType === "institute" || instType !== "school") && !govVal) {
    return Promise.resolve([]);
  }

  const isDeleted =
    isActive === false || isActive === "false" || isActive === 0 || isActive === "0";
  const filters = [{ field: "is_deleted", value: isDeleted }];

  if (instType === "university") {
    filters.push({
      field: "type_of_main_system",
      value: "access-login-role-university-management-system",
    });
  } else if (instType === "institute") {
    filters.push({
      field: "type_of_main_system",
      value: "access-login-role-institute",
    });
  } else {
    filters.push({
      field: "company_level",
      operation: "in",
      value: [50, 60],
    });
  }

  if (govVal) {
    filters.push({ field: "fk_governorate", value: Number(govVal) || govVal });
  }
  if (instType === "school" && dirVal) {
    filters.push({ field: "fk_directorate", value: Number(dirVal) || dirVal });
  }
  if (parentVal) {
    filters.push({ field: "fk_parent_organization", value: Number(parentVal) || parentVal });
  }

  return shared.getData({
    path: "api/common/branch/filter/",
    filters,
  });
}

export default function DataAutoListAcademic(param) {
  return {
    // ═══════════════════════════════════════════════════════════════════════════════
    // 🏛️ نوع المؤسسة التعليمية الموحد (مدارس / جامعات / معاهد)
    // ═══════════════════════════════════════════════════════════════════════════════
    InstitutionType: {
      label: "نوع المؤسسة التعليمية",
      icon: "domain",
      method: () => Promise.resolve([
        { id: "all", name_ar: "الكل (مدارس وجامعات ومعاهد)" },
        { id: "school", name_ar: "مدارس التعليم العام" },
        { id: "university", name_ar: "الجامعات والكليات" },
        { id: "institute", name_ar: "المعاهد ومراكز التدريب" },
      ]),
      title: "name_ar",
      value: "id",
    },

    SectionGender: {
      label: "نوع الشعبة",
      icon: "gender-male-female",
      method: () => Promise.resolve([
        { id: 1, value: 1, name: "بنين", name_ar: "بنين", title: "بنين", text: "بنين", label: "بنين" },
        { id: 2, value: 2, name: "بنات", name_ar: "بنات", title: "بنات", text: "بنات", label: "بنات" },
        { id: 3, value: 3, name: "مشترك", name_ar: "مشترك", title: "مشترك", text: "مشترك", label: "مشترك" },
      ]),
      title: "name",
      value: "id",
    },

    // ═══════════════════════════════════════════════════════════════════════════════
    // 🏫 قوائم المدارس المستقلة (Independent School Lists)
    // ═══════════════════════════════════════════════════════════════════════════════
    Subject: {
      label: "المادة الدراسية",
      icon: "book-open-page-variant",
      method: (p) => {
        const raw = (p !== undefined && p !== null) ? p : param;
        const queryParams = {};
        if (raw) {
          if (typeof raw === 'object') {
            if (raw.class_track || raw.classTrackId || raw.class_track_id) {
              queryParams.class_track = raw.class_track || raw.classTrackId || raw.class_track_id;
            }
            if (raw.stage || raw.stageId || raw.stage_id) {
              queryParams.stage = raw.stage || raw.stageId || raw.stage_id;
            }
            if (raw.level || raw.levelId || raw.level_id) {
              queryParams.level = raw.level || raw.levelId || raw.level_id;
            }
            if (!Object.keys(queryParams).length && raw.id) {
              queryParams.class_track = raw.id;
            }
          } else {
            queryParams.class_track = raw;
          }
        }

        // إذا تم تمرير كائن محدد فارغ، لا تجلب كافة المواد
        if (raw !== undefined && !Object.keys(queryParams).length) {
          return Promise.resolve([]);
        }

        return shared.getData({
          path: "api/academic/school-subjects/all/",
          params: Object.keys(queryParams).length ? queryParams : undefined,
        });
      },
      title: "name_ar",
      value: "id",
    },

    SchoolSubject: {
      label: "المادة الدراسية المدرسية",
      icon: "book-open-page-variant",
      method: (p) => {
        const raw = (p !== undefined && p !== null) ? p : param;
        const queryParams = {};
        if (raw && typeof raw === 'object') {
          if (raw.class_track || raw.classTrackId) queryParams.class_track = raw.class_track || raw.classTrackId;
          if (raw.stage || raw.stageId) queryParams.stage = raw.stage || raw.stageId;
          if (raw.level || raw.levelId) queryParams.level = raw.level || raw.levelId;
        } else if (raw) {
          queryParams.class_track = raw;
        }
        return shared.getData({
          path: "api/academic/school-subjects/all/",
          params: Object.keys(queryParams).length ? queryParams : undefined,
        });
      },
      title: "name_ar",
      value: "id",
    },

    SubjectByClassTrack: {
      label: "المادة الدراسية",
      icon: "book-open-page-variant",
      method: (p) => {
        const raw = (p !== undefined && p !== null) ? p : param;
        const trackId = (raw && typeof raw === 'object') ? (raw.class_track || raw.classTrackId || raw.id || raw.value) : raw;
        return trackId ?
          shared.getData({
            path: "api/academic/school-subjects/all/",
            params: { class_track: trackId }
          }) : Promise.resolve([]);
      },
      title: "name_ar",
      value: "id",
    },

    SchoolSubjectByClassTrack: {
      label: "المادة الدراسية",
      icon: "book-open-page-variant",
      method: (p) => {
        const raw = (p !== undefined && p !== null) ? p : param;
        const trackId = (raw && typeof raw === 'object') ? (raw.class_track || raw.classTrackId || raw.id || raw.value) : raw;
        return trackId ? shared.getData({
          path: "api/academic/school-subjects/all/",
          params: { class_track: trackId }
        }) : Promise.resolve([]);
      },
      title: "name_ar",
      value: "id",
    },

    SubjectByStage: {
      label: "المادة الدراسية",
      icon: "book-open-page-variant",
      method: (p) => {
        const raw = (p !== undefined && p !== null) ? p : param;
        const stageId = (raw && typeof raw === 'object') ? (raw.stage || raw.stageId || raw.id || raw.value) : raw;
        return stageId ?
          shared.getData({
            path: "api/academic/school-subjects/all/",
            params: { stage: stageId }
          }) : Promise.resolve([]);
      },
      title: "name_ar",
      value: "id",
    },

    ClassSubjectByTrack: {
      label: "مادة مسار الصف",
      icon: "book-open-variant",
      method: (p) => {
        const raw = (p !== undefined && p !== null) ? p : param;
        const trackId = (raw && typeof raw === 'object') ? (raw.class_track || raw.classTrackId || raw.stage || raw.stageId || raw.id || raw.value) : raw;
        return trackId ?
          shared.getData({
            path: "api/academic/class-subjects/all/",
            params: (typeof raw === 'object' && raw.class_track) ? { class_track: raw.class_track } : { stage: trackId }
          }) : Promise.resolve([]);
      },
      title: "subject_name",
      value: "id",
    },

    ClassSubject: {
      label: "مادة مسار الصف",
      icon: "book-education-outline",
      method: (p) => {
        const raw = (p !== undefined && p !== null) ? p : param;
        const trackId = (raw && typeof raw === 'object') ? (raw.class_track || raw.classTrackId || raw.stage || raw.stageId || raw.id || raw.value) : raw;
        return trackId ?
          shared.getData({
            path: "api/academic/class-subjects/all/",
            params: (typeof raw === 'object' && raw.class_track) ? { class_track: raw.class_track } : { stage: trackId }
          }) : Promise.resolve([]);
      },
      title: "subject_name",
      value: "id",
    },

    ClassTrack: {
      label: "مسار الصف",
      icon: "book-education-outline",
      method: () =>
        shared.getData({
          path: "api/academic/class-tracks/all/",
        }),
      title: "full_name",
      value: "id",
    },

    ClassTrackByStage: {
      label: "الصف والمسار",
      icon: "source-branch",
      method: (p) => {
        const raw = (p !== undefined && p !== null) ? p : param;
        const stageId = (raw && typeof raw === 'object') ? (raw.stage || raw.stageId || raw.id || raw.value) : raw;
        const queryParams = stageId ? { stage: stageId } : undefined;
        return shared.getData({
          path: "api/academic/class-tracks/all/",
          params: queryParams
        });
      },
      title: "full_name",
      value: "id",
    },

    ClassPhase: {
      label: "المرحلة الدراسية",
      icon: "school",
      add: false,
      method: () => fetchClassPhases(),
      title: "name_ar",
      value: "id",
    },

    ClassType: {
      label: "نوع الصف",
      icon: "star",
      add: false,
      method: () => fetchClassTypes(),
      title: "name_ar",
      value: "id",
    },

    ClassTypeChoice: {
      label: "نوع الصف",
      icon: "star",
      add: false,
      method: () => fetchClassTypes(),
      title: "name_ar",
      value: "id",
    },

    EducationalStage: {
      label: "المرحلة الدراسية",
      icon: "school",
      add: false,
      method: () => fetchClassPhases(),
      title: "name_ar",
      value: "id",
    },

    Stage: {
      label: "المرحلة الدراسية",
      icon: "school",
      add: false,
      method: () => fetchClassPhases(),
      title: "name_ar",
      value: "id",
    },

    Level: {
      label: "الصف الدراسي",
      icon: "stairs",
      method: () =>
        shared.getData({
          path: "api/academic/levels/all/",
        }),
      title: "name_ar",
      value: "id",
    },

    LevelByStage: {
      label: "الصف الدراسي",
      icon: "stairs",
      method: (p) => {
        const raw = (p !== undefined && p !== null) ? p : param;
        const stageId = (raw && typeof raw === 'object') ? (raw.stage || raw.stageId || raw.id || raw.value) : raw;
        return stageId ?
          shared.getData({
            path: "api/academic/levels/all/",
            params: { stage: stageId }
          }) : Promise.resolve([]);
      },
      title: "name_ar",
      value: "id",
    },

    Track: {
      label: "المسار التعليمي",
      icon: "routes",
      method: () =>
        shared.getData({
          path: "api/academic/tracks/all/",
        }),
      title: "name_ar",
      value: "id",
    },

    TrackByLevel: {
      label: "المسار التعليمي",
      icon: "routes",
      method: (p) => {
        const raw = (p !== undefined && p !== null) ? p : param;
        const levelId = (raw && typeof raw === 'object') ? (raw.level || raw.levelId || raw.id || raw.value) : raw;
        return shared.getData({
          path: "api/academic/tracks/all/",
          params: levelId ? { level: levelId } : undefined,
        });
      },
      title: "name_ar",
      value: "id",
    },

    Unit: {
      label: "الوحدة الدراسية",
      icon: "folder-outline",
      method: (p) => {
        const raw = (p !== undefined && p !== null) ? p : param;
        const queryParams = {};
        let isUniversity = false;
        if (raw) {
          if (typeof raw === 'object') {
            if (raw.institution_type === 'university' || raw.institutionType === 'university') {
              isUniversity = true;
            }
            if (raw.semester_subject || raw.semesterSubjectId) {
              queryParams.semester_subject = raw.semester_subject || raw.semesterSubjectId;
              isUniversity = true;
            } else if (raw.course || raw.courseId) {
              queryParams.semester_subject = raw.course || raw.courseId;
              isUniversity = true;
            }
            if (raw.school_subject || raw.subject || raw.subjectId) {
              queryParams.school_subject = raw.school_subject || raw.subject || raw.subjectId;
              queryParams.subject = queryParams.school_subject;
            }
            if (raw.class_subject || raw.classSubjectId) {
              queryParams.class_subject = raw.class_subject || raw.classSubjectId;
            }
            if (raw.class_track || raw.classTrackId) {
              queryParams.class_track = raw.class_track || raw.classTrackId;
            }
            if (raw.semester || raw.semesterId) {
              queryParams.semester = raw.semester || raw.semesterId;
            }
            if (raw.stage || raw.stageId) {
              queryParams.stage = raw.stage || raw.stageId;
            }
            if (raw.id && !queryParams.subject && !queryParams.semester_subject && !queryParams.class_subject) {
              queryParams.subject = raw.id;
              queryParams.school_subject = raw.id;
            }
          } else {
            queryParams.subject = raw;
            queryParams.school_subject = raw;
          }
        }
        if (isUniversity) {
          return (queryParams.semester_subject || queryParams.subject) ? shared.getData({
            path: "api/academic/university-units/all/",
            params: queryParams,
          }) : Promise.resolve([]);
        }
        return (queryParams.school_subject || queryParams.subject || queryParams.class_subject || queryParams.class_track) ?
          shared.getData({
            path: "api/academic/school-units/all/",
            params: queryParams,
          }) : Promise.resolve([]);
      },
      title: "name_ar",
      value: "id",
    },

    UnitBySubject: {
      label: "الوحدة الدراسية",
      icon: "folder-outline",
      method: (p) => {
        const raw = (p !== undefined && p !== null) ? p : param;
        const queryParams = {};
        let isUniversity = false;
        let isInstitute = false;
        if (raw) {
          if (typeof raw === 'object') {
            if (raw.institution_type === 'university' || raw.institutionType === 'university') {
              isUniversity = true;
            } else if (raw.institution_type === 'institute' || raw.institutionType === 'institute') {
              isInstitute = true;
            }
            if (raw.semester_subject || raw.semesterSubjectId) {
              queryParams.semester_subject = raw.semester_subject || raw.semesterSubjectId;
              isUniversity = true;
            } else if (raw.course || raw.courseId) {
              queryParams.semester_subject = raw.course || raw.courseId;
              isUniversity = true;
            }
            if (raw.school_subject || raw.subject || raw.subjectId) {
              queryParams.school_subject = raw.school_subject || raw.subject || raw.subjectId;
              queryParams.subject = queryParams.school_subject;
            }
            if (raw.institute_subject || raw.instituteSubjectId) {
              queryParams.subject = raw.institute_subject || raw.instituteSubjectId;
              isInstitute = true;
            }
            if (raw.class_subject || raw.classSubjectId) {
              queryParams.class_subject = raw.class_subject || raw.classSubjectId;
            }
            if (raw.class_track || raw.classTrackId) {
              queryParams.class_track = raw.class_track || raw.classTrackId;
            }
            if (raw.semester || raw.semesterId) {
              queryParams.semester = raw.semester || raw.semesterId;
            }
            if (raw.stage || raw.stageId) {
              queryParams.stage = raw.stage || raw.stageId;
            }
            if (raw.id && !queryParams.subject && !queryParams.semester_subject && !queryParams.class_subject) {
              queryParams.subject = raw.id;
              queryParams.school_subject = raw.id;
            }
          } else {
            queryParams.subject = raw;
            queryParams.school_subject = raw;
          }
        }
        if (isUniversity) {
          return (queryParams.semester_subject || queryParams.subject) ? shared.getData({
            path: "api/academic/university-units/all/",
            params: queryParams,
          }) : Promise.resolve([]);
        }
        if (isInstitute) {
          return queryParams.subject ? shared.getData({
            path: "api/academic/institute-units/all/",
            params: queryParams,
          }) : Promise.resolve([]);
        }
        return (queryParams.school_subject || queryParams.subject || queryParams.class_subject || queryParams.class_track) ?
          shared.getData({
            path: "api/academic/school-units/all/",
            params: queryParams,
          }) : Promise.resolve([]);
      },
      title: "name_ar",
      value: "id",
    },

    SchoolUnit: {
      label: "الوحدة المدرسية",
      icon: "folder-outline",
      method: (p) => {
        const raw = (p !== undefined && p !== null) ? p : param;
        const queryParams = {};
        if (raw && typeof raw === 'object') {
          if (raw.school_subject || raw.subject) queryParams.school_subject = raw.school_subject || raw.subject;
          if (raw.class_subject) queryParams.class_subject = raw.class_subject;
          if (raw.class_track) queryParams.class_track = raw.class_track;
          if (raw.semester) queryParams.semester = raw.semester;
          if (raw.stage) queryParams.stage = raw.stage;
        } else if (raw) {
          queryParams.school_subject = raw;
        }
        return (queryParams.school_subject || queryParams.class_subject || queryParams.class_track) ? shared.getData({
          path: "api/academic/school-units/all/",
          params: queryParams,
        }) : Promise.resolve([]);
      },
      title: "name_ar",
      value: "id",
    },

    LessonByUnit: {
      label: "الدرس",
      icon: "file-document-outline",
      method: (p) => {
        const raw = (p !== undefined && p !== null) ? p : param;
        let unitId = null;
        let isUniversity = false;
        let isInstitute = false;
        if (raw && typeof raw === 'object') {
          unitId = raw.unit || raw.unitId || raw.id || raw.value;
          if (raw.institution_type === 'university' || raw.institutionType === 'university') {
            isUniversity = true;
          } else if (raw.institution_type === 'institute' || raw.institutionType === 'institute') {
            isInstitute = true;
          }
        } else {
          unitId = raw;
        }
        if (!unitId) return Promise.resolve([]);
        if (isUniversity) {
          return shared.getData({
            path: "api/academic/university-lessons/all/",
            params: { unit: unitId }
          });
        }
        if (isInstitute) {
          return shared.getData({
            path: "api/academic/institute-lessons/all/",
            params: { unit: unitId }
          });
        }
        return shared.getData({
          path: "api/academic/school-lessons/all/",
          params: { unit: unitId }
        });
      },
      title: "name_ar",
      value: "id",
    },

    SchoolLesson: {
      label: "الدرس المدرسي",
      icon: "file-document-outline",
      method: (p) => {
        const raw = (p !== undefined && p !== null) ? p : param;
        const unitId = (raw && typeof raw === 'object') ? (raw.unit || raw.unitId || raw.id || raw.value) : raw;
        return unitId ? shared.getData({
          path: "api/academic/school-lessons/all/",
          params: { unit: unitId }
        }) : Promise.resolve([]);
      },
      title: "name_ar",
      value: "id",
    },

    LearningOutcome: {
      label: "مخرج التعلم",
      icon: "bullseye-arrow",
      method: (p) => {
        const raw = (p !== undefined && p !== null) ? p : param;
        const unitId = (raw && typeof raw === 'object') ? (raw.unit || raw.unitId || raw.id || raw.value) : raw;
        return unitId ?
          shared.getData({
            path: "api/academic/learning-outcomes/all/",
            params: { unit: unitId }
          }) : Promise.resolve([]);
      },
      title: "name_ar",
      value: "id",
    },

    SchoolLearningOutcome: {
      label: "أهداف الوحدة والدرس (الصم والبكم)",
      icon: "bullseye-arrow",
      method: (p) => {
        const raw = (p !== undefined && p !== null) ? p : param;
        const unitId = (raw && typeof raw === 'object') ? (raw.unit_id || raw.unit || raw.unitId || raw.id || raw.value) : raw;
        const lessonId = (raw && typeof raw === 'object') ? (raw.lesson_id || raw.lesson || raw.lessonId || null) : null;
        if (!unitId && !lessonId) return Promise.resolve([]);
        const params = { include_unit_objectives: 'true' };
        if (unitId) params.unit_id = unitId;
        if (lessonId) params.lesson_id = lessonId;
        return shared.getData({
          path: "api/academic/school-learning-outcomes/all/",
          params,
        });
      },
      title: "display_label",
      value: "id",
    },

    // ═══════════════════════════════════════════════════════════════════════════════
    // 🏛️ قوائم الجامعات المستقلة (Independent University Lists)
    // ═══════════════════════════════════════════════════════════════════════════════
    College: {
      label: "الكلية",
      icon: "school",
      method: () =>
        shared.getData({
          path: "api/academic/colleges/all/",
        }),
      title: "name_ar",
      value: "id",
    },

    DepartmentByCollege: {
      label: "القسم الأكاديمي",
      icon: "domain",
      method: (p) => {
        const raw = (p !== undefined && p !== null) ? p : param;
        const collegeId = (raw && typeof raw === 'object') ? (raw.college || raw.collegeId || raw.fk_college || raw.id || raw.value) : raw;
        return collegeId ?
          shared.getData({
            path: "api/academic/departments/all/",
            params: { college: collegeId }
          }) : shared.getData({
            path: "api/academic/departments/all/",
          });
      },
      title: "name_ar",
      value: "id",
    },

    UniversitySection: {
      label: "القسم الأكاديمي",
      icon: "domain",
      method: (p) => {
        const raw = (p !== undefined && p !== null) ? p : param;
        const collegeId = (raw && typeof raw === 'object') ? (raw.college || raw.collegeId || raw.fk_college || raw.id || raw.value) : raw;
        return collegeId ?
          shared.getData({
            path: "api/academic/departments/all/",
            params: { college: collegeId }
          }) : shared.getData({
            path: "api/academic/departments/all/",
          });
      },
      title: "name_ar",
      value: "id",
    },

    Specialization: {
      label: "التخصص الأكاديمي",
      icon: "book-open-variant",
      method: (p) => {
        const raw = (p !== undefined && p !== null) ? p : param;
        const queryParams = {};
        if (raw) {
          if (typeof raw === 'object') {
            if (raw.section || raw.department || raw.departmentId || raw.fk_section) {
              queryParams.section = raw.section || raw.department || raw.departmentId || raw.fk_section;
            }
            if (raw.college || raw.collegeId || raw.fk_college) {
              queryParams.college = raw.college || raw.collegeId || raw.fk_college;
            }
            if (!Object.keys(queryParams).length && raw.id) {
              queryParams.section = raw.id;
            }
          } else {
            queryParams.section = raw;
          }
        }
        return (queryParams.section || queryParams.college) ?
          shared.getData({
            path: "api/academic/specializations/all/",
            params: queryParams,
          }) : Promise.resolve([]);
      },
      title: "name_ar",
      value: "id",
    },

    UniversitySubject: {
      label: "المقرر الجامعي",
      icon: "book-education",
      method: () =>
        shared.getData({
          path: "api/academic/university-subjects/all/",
        }),
      title: "name_ar",
      value: "id",
    },

    UniversityCourse: {
      label: "المقرر الجامعي",
      icon: "book-education",
      method: (p) => {
        const raw = (p !== undefined && p !== null) ? p : param;
        const queryParams = {};
        if (raw && typeof raw === 'object') {
          if (raw.college || raw.collegeId || raw.fk_college) queryParams.college = raw.college || raw.collegeId || raw.fk_college;
          if (raw.department || raw.departmentId || raw.fk_section) queryParams.department = raw.department || raw.departmentId || raw.fk_section;
          if (raw.specialization || raw.specializationId || raw.fk_specialization) queryParams.specialization = raw.specialization || raw.specializationId || raw.fk_specialization;
        } else if (raw) {
          queryParams.specialization = raw;
        }
        return shared.getData({
          path: "api/academic/university-courses/all/",
          params: Object.keys(queryParams).length ? queryParams : undefined,
        });
      },
      title: "name_ar",
      value: "id",
    },

    UniversityCourseBySpecialization: {
      label: "المقرر الجامعي",
      icon: "book-education",
      method: (p) => {
        const raw = (p !== undefined && p !== null) ? p : param;
        const specId = (raw && typeof raw === 'object') ? (raw.specialization || raw.specializationId || raw.fk_specialization || raw.id || raw.value) : raw;
        return specId ? shared.getData({
          path: "api/academic/university-courses/all/",
          params: { specialization: specId }
        }) : Promise.resolve([]);
      },
      title: "name_ar",
      value: "id",
    },

    SemesterSubject: {
      label: "مقرر الفصل الجامعي",
      icon: "book-cog",
      method: (p) => {
        const raw = (p !== undefined && p !== null) ? p : param;
        const queryParams = {};
        if (raw) {
          if (typeof raw === 'object') {
            const specId = raw.specialization || raw.specializationId || raw.fk_specialization || raw.id || raw.value;
            if (specId) queryParams.specialization = specId;
            if (raw.college || raw.collegeId) queryParams.college = raw.college || raw.collegeId;
            if (raw.department || raw.departmentId || raw.section) queryParams.department = raw.department || raw.departmentId || raw.section;
          } else {
            queryParams.specialization = raw;
          }
        }
        return shared.getData({
          path: "api/academic/semester-subjects/all/",
          params: Object.keys(queryParams).length ? queryParams : undefined,
        });
      },
      title: "name_ar",
      value: "id",
    },

    SemesterSubjectBySpec: {
      label: "المقرر الدراسي",
      icon: "book-cog",
      method: (p) => {
        const raw = (p !== undefined && p !== null) ? p : param;
        const queryParams = {};
        if (raw) {
          if (typeof raw === 'object') {
            const specId = raw.specialization || raw.specializationId || raw.fk_specialization || raw.id || raw.value;
            if (specId) queryParams.specialization = specId;
            if (raw.college || raw.collegeId) queryParams.college = raw.college || raw.collegeId;
            if (raw.department || raw.departmentId || raw.section) queryParams.department = raw.department || raw.departmentId || raw.section;
          } else {
            queryParams.specialization = raw;
          }
        }
        return shared.getData({
          path: "api/academic/semester-subjects/all/",
          params: Object.keys(queryParams).length ? queryParams : undefined,
        });
      },
      title: "name_ar",
      value: "id",
    },

    CourseTopic: {
      label: "موضوع / مفردة المقرر",
      icon: "file-tree",
      method: (p) => {
        const raw = (p !== undefined && p !== null) ? p : param;
        const courseId = (raw && typeof raw === 'object') ? (raw.course || raw.courseId || raw.course_id || raw.id || raw.value) : raw;
        return courseId ? shared.getData({
          path: "api/academic/course-topics/all/",
          params: { course: courseId }
        }) : Promise.resolve([]);
      },
      title: "name_ar",
      value: "id",
    },

    CourseCLO: {
      label: "مخرج تعلم المقرر (CLO)",
      icon: "bullseye-arrow",
      method: (p) => {
        const raw = (p !== undefined && p !== null) ? p : param;
        const courseId = (raw && typeof raw === 'object') ? (raw.course || raw.courseId || raw.course_id || raw.id || raw.value) : raw;
        return courseId ? shared.getData({
          path: "api/academic/course-clos/all/",
          params: { course: courseId }
        }) : Promise.resolve([]);
      },
      title: "clo_code",
      value: "id",
    },

    EducationalLevels: {
      label: "المستويات التعليمية والدرجات",
      icon: "certificate",
      method: () =>
        shared.getData({
          path: "api/academic/educational-levels/all/",
        }),
      title: "name_ar",
      value: "id",
    },

    StudySystem: {
      label: "نظام الدراسة",
      icon: "cog-transfer",
      method: () =>
        shared.getData({
          path: "api/academic/study-systems/all/",
        }),
      title: "name_ar",
      value: "id",
    },

    GradingSystem: {
      label: "نظام الدرجات",
      icon: "chart-box-outline",
      method: () =>
        shared.getData({
          path: "api/academic/grading-systems/all/",
        }),
      title: "name_ar",
      value: "id",
    },

    TypeOfGrade: {
      label: "نوع الدرجة",
      icon: "format-list-numbered",
      method: () =>
        shared.getData({
          path: "api/academic/type-of-grades/all/",
        }),
      title: "name_ar",
      value: "id",
    },

    TypeOfGradeChoices: {
      label: "طريقة إدخال الدرجة",
      icon: "format-list-checks",
      method: () => Promise.resolve([
        { name: "درجة صحيحة (رقم)", id: 1 },
        { name: "نظام التقديرات (رموز A, B...)", id: 2 },
      ]),
      title: "name",
      value: "id",
    },

    GradeSystemTypeChoices: {
      label: "نوع النظام التقديري",
      icon: "format-list-numbered",
      method: () => Promise.resolve([
        { name: "يونيو", id: 1 },
        { name: "اكتوبر", id: 2 },
        { name: "معفيين", id: 3 },
        { name: "المتنازلين", id: 4 },
      ]),
      title: "name",
      value: "id",
    },

    Period: {
      label: "الفترة الامتحانية",
      icon: "calendar-range",
      method: (p) => {
        const raw = (p !== undefined && p !== null) ? p : param;
        let semId = null;
        let instType = null;
        if (raw && typeof raw === 'object') {
          semId = raw.semester || raw.semesterId || raw.fk_semester;
          instType = raw.institution_type || raw.institutionType;
          if (!semId && !instType && (raw.id || raw.value)) {
            semId = raw.id || raw.value;
          }
        } else if (typeof raw === 'string') {
          if (['school', 'university', 'institute'].includes(raw.toLowerCase())) {
            instType = raw;
          } else {
            semId = raw;
          }
        } else if (raw) {
          semId = raw;
        }
        const queryParams = {};
        if (semId) queryParams.semester = semId;
        if (instType) queryParams.institution_type = instType;
        return shared.getData({
          path: "api/academic/exam-periods/all/",
          params: Object.keys(queryParams).length ? queryParams : undefined,
        });
      },
      title: "name_ar",
      value: "id",
    },

    ExamPeriod: {
      label: "الفترة الامتحانية",
      icon: "calendar-range",
      method: (p) => {
        const raw = (p !== undefined && p !== null) ? p : param;
        let semId = null;
        let instType = null;
        if (raw && typeof raw === 'object') {
          semId = raw.semester || raw.semesterId || raw.fk_semester;
          instType = raw.institution_type || raw.institutionType;
          if (!semId && !instType && (raw.id || raw.value)) {
            semId = raw.id || raw.value;
          }
        } else if (typeof raw === 'string') {
          if (['school', 'university', 'institute'].includes(raw.toLowerCase())) {
            instType = raw;
          } else {
            semId = raw;
          }
        } else if (raw) {
          semId = raw;
        }
        const queryParams = {};
        if (semId) queryParams.semester = semId;
        if (instType) queryParams.institution_type = instType;
        return shared.getData({
          path: "api/academic/exam-periods/all/",
          params: Object.keys(queryParams).length ? queryParams : undefined,
        });
      },
      title: "name_ar",
      value: "id",
    },

    SchoolExamPeriod: {
      label: "الفترة الامتحانية المدرسية",
      icon: "calendar-range",
      method: (p) => {
        const raw = (p !== undefined && p !== null) ? p : param;
        const yearId = (raw && typeof raw === 'object') ? (raw.academic_year || raw.year || raw.fk_year || raw.id) : raw;
        return shared.getData({
          path: "api/academic/school-exam-periods/all/",
          params: yearId ? { academic_year: yearId } : undefined,
        });
      },
      title: "name_ar",
      value: "id",
    },

    InstituteExamPeriod: {
      label: "الفترة الامتحانية للمعاهد",
      icon: "calendar-range",
      method: (p) => {
        const raw = (p !== undefined && p !== null) ? p : param;
        const semId = (raw && typeof raw === 'object') ? (raw.semester || raw.semesterId || raw.fk_semester || raw.id || raw.value) : raw;
        return shared.getData({
          path: "api/academic/institute-exam-periods/all/",
          params: semId ? { semester: semId } : undefined,
        });
      },
      title: "name_ar",
      value: "id",
    },

    UniversityExamPeriod: {
      label: "الفترة الامتحانية الجامعية",
      icon: "calendar-range",
      method: (p) => {
        const raw = (p !== undefined && p !== null) ? p : param;
        const semId = (raw && typeof raw === 'object') ? (raw.semester || raw.semesterId || raw.fk_semester || raw.id || raw.value) : raw;
        return shared.getData({
          path: "api/academic/university-exam-periods/all/",
          params: semId ? { semester: semId } : undefined,
        });
      },
      title: "name_ar",
      value: "id",
    },

    // ═══════════════════════════════════════════════════════════════════════════════
    // 🌐 القوائم المشتركة والعامة (Common & General Lists)
    // ═══════════════════════════════════════════════════════════════════════════════
    AcademicYear: {
      label: "العام الدراسي / الأكاديمي",
      icon: "calendar-clock",
      method: () =>
        shared.getData({
          path: "api/academic/academic-years/all/",
        }),
      title: "name",
      value: "id",
    },

    Semester: {
      label: "الفصل الدراسي",
      icon: "calendar-range",
      method: () =>
        shared.getData({
          path: "api/academic/semesters/all/",
        }),
      title: "name_ar",
      value: "id",
    },

    SemesterByStage: {
      label: "الفصل الدراسي",
      icon: "calendar-range",
      method: () =>
        shared.getData({
          path: "api/academic/semesters/all/",
        }),
      title: "name_ar",
      value: "id",
    },

    Organization: {
      label: "المؤسسة / المدرسة",
      icon: "domain",
      method: (p) => {
        const raw = (p !== undefined && p !== null) ? p : param;
        return fetchCoreBranches(raw);
      },
      title: "name_ar",
      value: "id",
    },

    ExamCenter: {
      label: "المركز الامتحاني",
      icon: "office-building-marker-outline",
      method: (p) => {
        const raw = (p !== undefined && p !== null) ? p : param;
        const query = {};
        if (raw && typeof raw === "object") {
          if (raw.governorate) query.governorate = raw.governorate;
          if (raw.directorate) query.directorate = raw.directorate;
          if (raw.organization) query.organization = raw.organization;
          if (raw.academic_year) query.academic_year = raw.academic_year;
        }
        return shared.getData({
          path: "api/academic/exam-centers/all/",
          params: query,
        });
      },
      title: "name_ar",
      value: "id",
    },

    ExamCommittee: {
      label: "اللجنة الامتحانية",
      icon: "account-group-outline",
      method: (p) => {
        const raw = (p !== undefined && p !== null) ? p : param;
        const query = {};
        if (raw && typeof raw === "object") {
          if (raw.exam_center) query.exam_center = raw.exam_center;
          if (raw.academic_year) query.academic_year = raw.academic_year;
        } else if (raw) {
          query.exam_center = raw;
        }
        return shared.getData({
          path: "api/academic/exam-committees/all/",
          params: query,
        });
      },
      title: "name",
      value: "id",
    },

    Difficulty: {
      label: "مستوى الصعوبة",
      icon: "speedometer",
      method: () => Promise.resolve([
        { name: "سهل", id: 1 },
        { name: "متوسط", id: 2 },
        { name: "صعب", id: 3 },
      ]),
      title: "name",
      value: "id",
    },

    QuestionType: {
      label: "نوع السؤال",
      icon: "shape-outline",
      method: () => Promise.resolve([
        { name: "اختيار مفرد", id: "Single Choice" },
        { name: "اختيار متعدد", id: "Multiple Choice" },
        { name: "صواب / خطأ", id: "True/False" },
        { name: "مقالي", id: "Essay" },
        { name: "فراغات", id: "Fill in the Blanks" },
      ]),
      title: "name",
      value: "id",
    },

    Exam: {
      label: "الاختبار",
      icon: "file-document-edit-outline",
      method: async (p) => {
        const raw = (p !== undefined && p !== null) ? p : param;
        const queryParams = {};
        if (raw) {
          if (typeof raw === 'object') {
            // معايير المدارس
            if (raw.subject || raw.subjectId || raw.subject_id) {
              queryParams.subject = raw.subject || raw.subjectId || raw.subject_id;
            } else if (raw.id) {
              queryParams.subject = raw.id;
            }
            if (raw.stage || raw.stageId || raw.stage_id) {
              queryParams.stage = raw.stage || raw.stageId || raw.stage_id;
            }
            if (raw.level || raw.levelId || raw.level_id) {
              queryParams.level = raw.level || raw.levelId || raw.level_id;
            }
            if (raw.class_track || raw.classTrackId) {
              queryParams.class_track = raw.class_track || raw.classTrackId;
            }

            // معايير الجامعات
            if (raw.course || raw.courseId || raw.course_id) {
              queryParams.course = raw.course || raw.courseId || raw.course_id;
            }
            if (raw.specialization || raw.specializationId) {
              queryParams.specialization = raw.specialization || raw.specializationId;
            }
            if (raw.college || raw.collegeId) {
              queryParams.college = raw.college || raw.collegeId;
            }
            if (raw.semester_subject || raw.semesterSubjectId) {
              queryParams.semester_subject = raw.semester_subject || raw.semesterSubjectId;
            }

            // معايير مشتركة
            if (raw.institution_type) {
              queryParams.institution_type = raw.institution_type;
            }
            if (raw.semester || raw.semesterId) {
              queryParams.semester = raw.semester || raw.semesterId;
            }
            if (raw.year || raw.yearId || raw.year_id) {
              queryParams.year = raw.year || raw.yearId || raw.year_id;
            }
            if (raw.is_approved !== undefined && raw.is_approved !== null) {
              queryParams.is_approved = raw.is_approved;
            }
          } else {
            queryParams.subject = raw;
          }
        }

        let res = await shared.getData({
          path: "api/exams/exams/all/",
          params: Object.keys(queryParams).length ? queryParams : undefined,
        });

        let list = [];
        if (Array.isArray(res)) list = res;
        else if (res?.data && Array.isArray(res.data)) list = res.data;
        else if (res?.results && Array.isArray(res.results)) list = res.results;
        else {
          const fallback = await shared.getData({
            path: "api/exams/exams/",
            params: Object.keys(queryParams).length ? queryParams : undefined,
          });
          if (Array.isArray(fallback)) list = fallback;
          else if (fallback?.data && Array.isArray(fallback.data)) list = fallback.data;
          else if (fallback?.results && Array.isArray(fallback.results)) list = fallback.results;
        }

        if (raw && typeof raw === 'object' && raw.is_approved === true) {
          list = list.filter(item => item.is_approved === true || item.isApproved === true);
        }

        return list.map(item => ({
          ...item,
          name: item.name || (item.title ? `${item.title} (${item.uniqueCode || item.id})` : `اختبار #${item.id}`),
          name_ar: item.name_ar || item.name || (item.title ? `${item.title} (${item.uniqueCode || item.id})` : `اختبار #${item.id}`),
        }));
      },
      title: "name_ar",
      value: "id",
    },

    ExamVersionByExam: {
      label: "النموذج",
      icon: "file-tree-outline",
      method: async (p) => {
        const raw = (p !== undefined && p !== null) ? p : param;
        if (!raw) return [];
        let examId = null;
        if (typeof raw === "object") {
          examId = raw.exam || raw.exam_id || raw.id;
        } else {
          examId = raw;
        }
        if (!examId) return [];

        let res = await shared.getData({
          path: "api/exams/exam-versions/all/",
          params: { exam: examId },
        });

        let list = [];
        if (Array.isArray(res)) list = res;
        else if (res?.data && Array.isArray(res.data)) list = res.data;
        else if (res?.results && Array.isArray(res.results)) list = res.results;

        return list.map(item => ({
          ...item,
          title: `نموذج (${item.versionCode})`,
          name_ar: `نموذج (${item.versionCode})`,
        }));
      },
      title: "name_ar",
      value: "id",
    },

    // ═══════════════════════════════════════════════════════════════════════════════
    // 🏢 قوائم المعاهد ومراكز التدريب المهني (Institutes Auto Lists)
    // ═══════════════════════════════════════════════════════════════════════════════
    Institute: {
      label: "المعهد / المركز التعليمي",
      icon: "domain",
      method: (p) => {
        const raw = (p !== undefined && p !== null) ? p : param;
        const gov = (raw && typeof raw === "object") ? raw.governorate : raw;
        if (!gov) return Promise.resolve([]);
        return fetchCoreBranches({
          institution_type: "institute",
          governorate: gov,
        });
      },
      title: "name_ar",
      value: "id",
    },

    InstituteField: {
      label: "المجال المهني / التقني",
      icon: "shape-outline",
      method: () =>
        shared.getData({
          path: "api/academic/institutes/fields/all/",
        }),
      title: "name_ar",
      value: "id",
    },

    InstituteEducationSystem: {
      label: "نظام التعليم والتدريب",
      icon: "cogs",
      method: (p) => {
        const raw = (p !== undefined && p !== null) ? p : param;
        const queryParams = {};
        if (raw && typeof raw === "object") {
          if (raw.field || raw.fieldId) queryParams.field = raw.field || raw.fieldId;
        } else if (raw) {
          queryParams.field = raw;
        }
        return shared.getData({
          path: "api/academic/institutes/education-systems/all/",
          params: Object.keys(queryParams).length ? queryParams : undefined,
        });
      },
      title: "name_ar",
      value: "id",
    },

    InstituteSpecialization: {
      label: "التخصص المهني / التقني",
      icon: "school-outline",
      method: (p) => {
        const raw = (p !== undefined && p !== null) ? p : param;
        const queryParams = {};
        if (raw && typeof raw === "object") {
          if (raw.field || raw.fieldId) queryParams.field = raw.field || raw.fieldId;
          if (raw.education_system || raw.educationSystemId) {
            queryParams.education_system = raw.education_system || raw.educationSystemId;
          }
        } else if (raw) {
          if (typeof raw === "string" && raw.includes("_")) {
            const [f, es] = raw.split("_");
            if (f) queryParams.field = f;
            if (es) queryParams.education_system = es;
          } else {
            queryParams.education_system = raw;
          }
        }
        return shared.getData({
          path: "api/academic/institutes/specializations/all/",
          params: Object.keys(queryParams).length ? queryParams : undefined,
        });
      },
      title: "name_ar",
      value: "id",
    },

    InstituteCurriculum: {
      label: "الخطة الدراسية للمعهد",
      icon: "notebook-outline",
      method: (p) => {
        const raw = (p !== undefined && p !== null) ? p : param;
        const queryParams = {};
        if (raw && typeof raw === "object") {
          if (raw.specialization || raw.specializationId) {
            queryParams.specialization = raw.specialization || raw.specializationId;
          }
          if (raw.academic_year || raw.academicYearId) {
            queryParams.academic_year = raw.academic_year || raw.academicYearId;
          }
        } else if (raw) {
          queryParams.specialization = raw;
        }
        return shared.getData({
          path: "api/academic/institutes/curricula/all/",
          params: Object.keys(queryParams).length ? queryParams : undefined,
        });
      },
      title: "name_ar",
      value: "id",
    },


    InstituteSubject: {
      label: "المادة الدراسية للمعهد",
      icon: "book-open-page-variant",
      method: (p) => {
        const raw = (p !== undefined && p !== null) ? p : param;
        const queryParams = {};
        if (raw && typeof raw === "object") {
          if (raw.field || raw.fieldId) queryParams.field = raw.field || raw.fieldId;
          if (raw.curriculum || raw.curriculumId) queryParams.curriculum = raw.curriculum || raw.curriculumId;
        } else if (raw) {
          queryParams.curriculum = raw;
        }
        return shared.getData({
          path: "api/academic/institutes/subjects/all/",
          params: Object.keys(queryParams).length ? queryParams : undefined,
        });
      },
      title: "name_ar",
      value: "id",
    },

    InstituteLevel: {
      label: "المستوى الدراسي للمعهد",
      icon: "stairs",
      method: () =>
        shared.getData({
          path: "api/academic/institutes/levels/all/",
        }),
      title: "name_ar",
      value: "id",
    },

    InstituteSemester: {
      label: "الفصل / الفترة الدراسية للمعهد",
      icon: "calendar-range",
      method: () =>
        shared.getData({
          path: "api/academic/institutes/semesters/all/",
        }),
      title: "name_ar",
      value: "id",
    },

    InstituteCurriculumSubject: {
      label: "مقرر الخطة الدراسية للمعهد",
      icon: "book-cog",
      method: (p) => {
        const raw = (p !== undefined && p !== null) ? p : param;
        const queryParams = {};
        if (raw && typeof raw === "object") {
          if (raw.curriculum || raw.curriculumId) {
            queryParams.curriculum = raw.curriculum || raw.curriculumId;
          }
        } else if (raw) {
          queryParams.curriculum = raw;
        }
        return shared.getData({
          path: "api/academic/institutes/curriculum-subjects/all/",
          params: Object.keys(queryParams).length ? queryParams : undefined,
        });
      },
      title: "name_ar",
      value: "id",
    },

    InstituteUnit: {
      label: "الوحدة الدراسية للمعهد",
      icon: "folder-outline",
      method: (p) => {
        const raw = (p !== undefined && p !== null) ? p : param;
        const queryParams = {};
        if (raw && typeof raw === 'object') {
          if (raw.subject || raw.institute_subject) queryParams.subject = raw.subject || raw.institute_subject;
        } else if (raw) {
          queryParams.subject = raw;
        }
        return shared.getData({
          path: "api/academic/institute-units/all/",
          params: Object.keys(queryParams).length ? queryParams : undefined,
        });
      },
      title: "name_ar",
      value: "id",
    },

    InstituteLesson: {
      label: "الدرس المهني للمعهد",
      icon: "file-document-outline",
      method: (p) => {
        const raw = (p !== undefined && p !== null) ? p : param;
        let unitId = (raw && typeof raw === 'object') ? (raw.unit || raw.unitId || raw.id) : raw;
        return unitId ? shared.getData({
          path: "api/academic/institute-lessons/all/",
          params: { unit: unitId },
        }) : Promise.resolve([]);
      },
      title: "name_ar",
      value: "id",
    },

    // ═══════════════════════════════════════════════════════════════════════════════
    // 🏫 أسماء مطابقة لمدخلات نماذج المدارس (Schools Aliases)
    // ═══════════════════════════════════════════════════════════════════════════════
    SchoolStage: {
      label: "المرحلة الدراسية",
      icon: "school",
      add: false,
      method: () => fetchClassPhases(),
      title: "name_ar",
      value: "id",
    },

    SchoolLevel: {
      label: "الصف الدراسي",
      icon: "bookshelf",
      method: (p) => {
        const raw = (p !== undefined && p !== null) ? p : param;
        const queryParams = {};
        if (raw && typeof raw === "object") {
          Object.assign(queryParams, raw);
        } else if (raw !== null && raw !== undefined && raw !== "") {
          queryParams.stage = raw;
        }
        return shared.getData({
          path: "api/academic/levels/all/",
          params: queryParams,
        });
      },
      title: "name_ar",
      value: "id",
    },

    SchoolTrack: {
      label: "المسار التعليمي",
      icon: "routes",
      method: () =>
        shared.getData({
          path: "api/academic/tracks/all/",
        }),
      title: "name_ar",
      value: "id",
    },

    SchoolClassTrack: {
      label: "مسار الصف",
      icon: "routes",
      method: (p) => {
        const raw = (p !== undefined && p !== null) ? p : param;
        const queryParams = {};
        if (raw && typeof raw === "object") {
          if (raw.level || raw.levelId) queryParams.level = raw.level || raw.levelId;
          if (raw.track || raw.trackId) queryParams.track = raw.track || raw.trackId;
        } else if (raw) {
          queryParams.level = raw;
        }
        return shared.getData({
          path: "api/academic/class-tracks/all/",
          params: Object.keys(queryParams).length ? queryParams : undefined,
        });
      },
      title: "name_ar",
      value: "id",
    },

    SchoolClassSubject: {
      label: "مادة مسار الصف",
      icon: "link-variant",
      method: (p) => {
        const raw = (p !== undefined && p !== null) ? p : param;
        const queryParams = {};
        if (raw && typeof raw === "object") {
          if (raw.class_track || raw.classTrackId) queryParams.class_track = raw.class_track || raw.classTrackId;
        } else if (raw) {
          queryParams.class_track = raw;
        }
        return shared.getData({
          path: "api/academic/class-subjects/all/",
          params: Object.keys(queryParams).length ? queryParams : undefined,
        });
      },
      title: "name_ar",
      value: "id",
    },

    Religion: {
      label: "الديانة",
      icon: "book-cross",
      method: () => shared.getData({ path: "api/academic/religions/all/" }),
      title: "name_ar",
      value: "id",
    },

    Sections: {
      label: "الشعبة",
      icon: "google-classroom",
      method: () => shared.getData({ path: "api/academic/school-sections/all/" }),
      title: "name_ar",
      value: "id",
    },

    StudentClassification: {
      label: "تصنيف الطالب",
      icon: "tag-multiple-outline",
      method: () => shared.getData({ path: "api/academic/student-classifications/all/" }),
      title: "name",
      value: "id",
    },

    Guardian: {
      label: "ولي الأمر",
      icon: "account-tie",
      method: () => shared.getData({ path: "api/academic/guardians/all/" }),
      title: "name",
      value: "id",
    },

    SpecialCaseType: {
      label: "نوع الحالة الخاصة",
      icon: "account-alert-outline",
      method: () => shared.getData({ path: "api/academic/special-case-types/all/" }),
      title: "name",
      value: "id",
    },

    ExamSchedule: {
      label: "جدول الامتحانات",
      icon: "calendar-clock-outline",
      method: (p) => {
        const raw = (p !== undefined && p !== null) ? p : param;
        const queryParams = {};
        if (raw && typeof raw === "object") {
          if (raw.academic_year || raw.year) queryParams.academic_year = raw.academic_year || raw.year;
          if (raw.class_subject) queryParams.class_subject = raw.class_subject;
        }
        return shared.getData({
          path: "api/exams/exam-schedules/all/",
          params: Object.keys(queryParams).length ? queryParams : undefined,
        });
      },
      title: "name",
      value: "id",
    },
  };
}
