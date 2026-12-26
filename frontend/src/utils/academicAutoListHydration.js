import shared from "external-components";

/**
 * Maps DataAutoListAcademic list names to their canonical single-record detail API prefix.
 * Used by shared-project-v4 AutoList's built-in `hydrateMissingSelectedIds` (`item.fetchById`),
 * guaranteeing that any selected ID (e.g. in Edit dialogs or paginated lists) resolves cleanly
 * to its display record without showing raw numeric IDs.
 */
const DETAIL_ENDPOINTS = {
  Subject: "api/academic/school-subjects",
  SchoolSubject: "api/academic/school-subjects",
  SubjectByClassTrack: "api/academic/school-subjects",
  SchoolSubjectByClassTrack: "api/academic/school-subjects",
  SubjectByStage: "api/academic/school-subjects",
  ClassTrack: "api/academic/class-tracks",
  ClassTrackByStage: "api/academic/class-tracks",
  ClassSubject: "api/academic/class-subjects",
  ClassSubjectByTrack: "api/academic/class-subjects",
  Level: "api/academic/levels",
  LevelByStage: "api/academic/levels",
  Track: "api/academic/tracks",
  TrackByLevel: "api/academic/tracks",
  SchoolUnit: "api/academic/school-units",
  Unit: "api/academic/school-units",
  UnitBySubject: "api/academic/school-units",
  SchoolLesson: "api/academic/school-lessons",
  LessonByUnit: "api/academic/school-lessons",
  Semester: "api/academic/semesters",
  AcademicYear: "api/academic/academic-years",
  ExamCenter: "api/academic/exam-centers",
  SchoolExamPeriod: "api/academic/school-exam-periods",
  College: "api/academic/colleges",
  DepartmentByCollege: "api/academic/departments",
  UniversitySection: "api/academic/departments",
  Specialization: "api/academic/specializations",
  UniversityCourse: "api/academic/university-courses",
  UniversityCourseBySpecialization: "api/academic/university-courses",
  InstituteField: "api/academic/institute-fields",
  InstituteEducationSystem: "api/academic/institute-education-systems",
  InstituteSpecialization: "api/academic/institute-specializations",
  InstituteCurriculum: "api/academic/institute-curricula",
  Organization: "api/common/branch",
  Governorate: "api/common/governorate",
  Directorate: "api/common/directorate",
  Guardian: "api/academic/guardians",
};

function makeFetchById(basePath) {
  return async (id) => {
    if (id === null || id === undefined || id === "") return null;
    const res = await shared.getData({ path: `${basePath}/${id}/` });
    if (!res || typeof res !== "object") return null;
    return res.data && typeof res.data === "object" && !Array.isArray(res.data)
      ? res.data
      : res;
  };
}

export function withAcademicHydration(lists) {
  for (const [name, basePath] of Object.entries(DETAIL_ENDPOINTS)) {
    if (lists[name] && typeof lists[name].fetchById !== "function") {
      lists[name].fetchById = makeFetchById(basePath);
    }
  }
  return lists;
}
