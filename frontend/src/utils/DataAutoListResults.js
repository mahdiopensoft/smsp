export default function DataAutoListResults() {
  return {
    ResultsEligibleExam: {
      label: "الاختبار المدرسي الوزاري",
      icon: "file-document-outline",
      add: false,
      method: () => Promise.resolve([]),
      title: "displayLabel",
      value: "id",
    },

    ResultsDistributionPlan: {
      label: "بند توزيع الامتحان النهائي",
      icon: "chart-box-outline",
      add: false,
      method: () => Promise.resolve([]),
      title: "label",
      value: "id",
    },

    GradeLifecycleStatus: {
      label: "حالة الاعتماد",
      icon: "shield-check-outline",
      add: false,
      method: () =>
        Promise.resolve([
          { id: "POSTED", name: "مرصود" },
          { id: "APPROVED", name: "معتمد ومقفل" },
          { id: "DISPATCHED", name: "مُرحّل للكنترول" },
          { id: "REOPENED", name: "مفتوح للتظلم / التعديل" },
        ]),
      title: "name",
      value: "id",
    },

    GradePassResult: {
      label: "النتيجة",
      icon: "check-decagram-outline",
      add: false,
      method: () =>
        Promise.resolve([
          { id: "true", name: "ناجح" },
          { id: "false", name: "راسب" },
        ]),
      title: "name",
      value: "id",
    },

    GradeAdjustmentType: {
      label: "نوع الإجراء",
      icon: "file-document-edit-outline",
      add: false,
      method: () =>
        Promise.resolve([
          { id: "GRIEVANCE", name: "تظلم وإعادة فحص" },
          { id: "REMARK", name: "إعادة تصحيح (تعديل مفتاح / مراجعة)" },
          { id: "STATUS_CHANGE", name: "تعديل حالة امتحانية (غياب / مخالفة / حضور)" },
          { id: "MANUAL_ESSAY", name: "إدخال / تعديل درجة مقالي" },
        ]),
      title: "name",
      value: "id",
    },

    StudentSubjectStatus: {
      label: "الحالة الامتحانية",
      icon: "account-check-outline",
      add: false,
      method: () => Promise.resolve([]),
      title: "name",
      value: "id",
    },
  };
}
