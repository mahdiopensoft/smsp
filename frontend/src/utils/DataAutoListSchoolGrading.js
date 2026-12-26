import shared from "external-components";

const DEFAULT_GRADE_CATEGORIES = [
  { id: 1, name: "محصلة أعمال سنة", name_ar: "محصلة أعمال سنة" },
  { id: 2, name: "امتحان نهائي", name_ar: "امتحان نهائي" },
  { id: 3, name: "أنشطة / أخرى", name_ar: "أنشطة / أخرى" },
];

const DEFAULT_EXAM_PERIODS = [
  { id: 1, name: "الفترة الأولى", name_ar: "الفترة الأولى" },
  { id: 2, name: "الفترة الثانية", name_ar: "الفترة الثانية" },
  { id: 3, name: "الفترة الثالثة", name_ar: "الفترة الثالثة" },
  { id: 4, name: "الفترة الرابعة", name_ar: "الفترة الرابعة" },
  { id: 5, name: "الفترة الخامسة", name_ar: "الفترة الخامسة" },
  { id: 6, name: "الفترة السادسة", name_ar: "الفترة السادسة" },
  { id: 7, name: "الفترة السابعة", name_ar: "الفترة السابعة" },
  { id: 8, name: "الفترة الثامنة", name_ar: "الفترة الثامنة" },
];

export default function DataAutoListSchoolGrading() {
  return {
    ExamPeriodChoice: {
      label: "الفترة",
      icon: "format-list-numbered",
      add: false,
      method: () =>
        shared
          .getData({ path: "choices/ExamPeriodChoice/" })
          .then((res) => (Array.isArray(res) && res.length ? res : DEFAULT_EXAM_PERIODS))
          .catch(() => DEFAULT_EXAM_PERIODS),
      title: "name_ar",
      value: "id",
    },

    GradeCategoryChoice: {
      label: "تصنيف البند",
      icon: "tag-outline",
      add: false,
      method: () =>
        shared
          .getData({ path: "choices/GradeCategoryChoice/" })
          .then((res) => (Array.isArray(res) && res.length ? res : DEFAULT_GRADE_CATEGORIES))
          .catch(() => DEFAULT_GRADE_CATEGORIES),
      title: "name_ar",
      value: "id",
    },

    SchoolTypeOfGrade: {
      label: "نوع الدرجة",
      icon: "format-list-bulleted-type",
      add: false,
      method: () =>
        shared.getData({
          path: "api/academic/school-type-of-grades/all/",
        }),
      title: "name_ar",
      value: "id",
    },

    SchoolMarksSystem: {
      label: "نظام الدرجات",
      icon: "chart-box-outline",
      add: false,
      method: () =>
        shared.getData({
          path: "api/academic/school-marks-systems/all/",
        }),
      title: "display_name",
      value: "id",
    },
  };
}
