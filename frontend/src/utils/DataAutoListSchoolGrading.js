import shared from "external-components";

const DEFAULT_GRADE_CATEGORIES = [
  { id: 1, name: "محصلة أعمال سنة", name_ar: "محصلة أعمال سنة" },
  { id: 2, name: "امتحان نهائي", name_ar: "امتحان نهائي" },
  { id: 3, name: "أنشطة / أخرى", name_ar: "أنشطة / أخرى" },
];

export default function DataAutoListSchoolGrading() {
  return {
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
