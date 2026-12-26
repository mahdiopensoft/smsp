<template>
  <drawer
    :data="data"
    :getData="getData"
    :click="saveCenter"
    :items="items"
    title="مركز امتحاني"
    :re_open="false"
  >
    <template v-slot>
      <v-row :key="cascadeFormKey">
        <fields
          :data="data"
          url="exam-centers"
          :attr="fieldsAttr"
        />
      </v-row>
    </template>
  </drawer>
</template>

<script>
import { createCascadeMixin } from "@/utils/cascadingForm";

export default {
  name: "AddExamCenters",
  mixins: [
    createCascadeMixin({
      prefix: "exam-center-form",
      fields: ["governorate", "directorate"],
    }),
  ],
  props: {
    data: Object,
    items: [Array, Object],
    getData: Function,
  },
  computed: {
    organizationParam() {
      return {
        institution_type: "school",
        governorate: this.data?.governorate || undefined,
        directorate: this.data?.directorate || undefined,
      };
    },
    fieldsAttr() {
      return {
        code: {
          placeholder: "مثال: CTR-001",
          null: false,
        },
        name_ar: {
          placeholder: "يُشتق من المدرسة المستضيفة إذا تُرك فارغاً",
          null: true,
        },
        academic_year: {
          name_list: "AcademicYear",
          add: false,
          null: false,
          placeholder: "اختر العام الدراسي",
          selectedLabel: this.data?.year_name || "",
        },
        governorate: {
          name_list: "Governorate",
          add: false,
          null: false,
          placeholder: "اختر المحافظة لتحديد المدرسة",
          selectedLabel: this.data?.governorate_name || "",
          update: (val) => this.onGovernorateChange(val),
        },
        directorate: {
          name_list: "Directorate",
          add: false,
          param: this.data?.governorate,
          disabled: !this.data?.governorate,
          placeholder: this.data?.governorate ? "اختر المديرية" : "اختر المحافظة أولاً",
          selectedLabel: this.data?.directorate_name || "",
          update: (val) => this.onDirectorateChange(val),
        },
        organization: {
          name_list: "Organization",
          add: false,
          null: false,
          param: this.organizationParam,
          disabled: !this.data?.governorate,
          placeholder: !this.data?.governorate ? "اختر المحافظة أولاً" : "اختر المدرسة المستضيفة",
          selectedLabel: this.data?.organization_name || "",
        },
        manager_name: {
          placeholder: "الاسم الكامل لمدير المركز",
        },
        students_capacity: {
          min: 0,
          max: 50000,
          rules: [(v) => v === null || v === "" || (Number(v) >= 0 && Number(v) <= 50000) || "سعة الطلاب يجب أن تكون بين 0 و 50000"],
        },
        reserve_capacity: {
          min: 0,
          max: 10000,
          rules: [(v) => v === null || v === "" || (Number(v) >= 0 && Number(v) <= 10000) || "السعة الاحتياطية يجب أن تكون بين 0 و 10000"],
        },
        committees_num: {
          min: 0,
          max: 2000,
          rules: [(v) => v === null || v === "" || (Number(v) >= 0 && Number(v) <= 2000) || "عدد اللجان يجب أن يكون بين 0 و 2000"],
        },
        teacher_committee_capacity: {
          min: 0,
          max: 10000,
          rules: [(v) => v === null || v === "" || (Number(v) >= 0 && Number(v) <= 10000) || "عدد المراقبين يجب أن يكون بين 0 و 10000"],
        },
        is_active: { default: true },
        is_backup: { default: false },
        use_reserve_capacity: { default: false },
      };
    },
  },
  watch: {
    data: {
      immediate: true,
      handler(val) {
        if (!val) return;
        if (val.is_active === undefined || val.is_active === null) val.is_active = true;
        if (val.is_backup === undefined || val.is_backup === null) val.is_backup = false;
        if (val.use_reserve_capacity === undefined || val.use_reserve_capacity === null) val.use_reserve_capacity = false;
        this.beginCascadeHydration(val);
      },
    },
  },
  methods: {
    onGovernorateChange(val) {
      this.handleCascadeChange("governorate", val, ["directorate", "organization"]);
    },
    onDirectorateChange(val) {
      this.handleCascadeChange("directorate", val, ["organization"]);
    },
    async saveCenter() {
      const url = "api/academic/exam-centers/";
      const payload = { ...this.data };
      const isEdit = Boolean(payload.id);
      for (const k of ["students_capacity", "reserve_capacity", "committees_num", "teacher_committee_capacity"]) {
        if (payload[k] === "" || payload[k] === undefined) payload[k] = null;
        else if (payload[k] !== null) payload[k] = Number(payload[k]);
      }
      try {
        const resp = isEdit
          ? await this.$axios.put(`${url}${payload.id}/`, payload)
          : await this.$axios.post(url, payload);
        if (resp?.data?.success === false) {
          this.$alert?.("error", {
            title: "تعذر حفظ المركز الامتحاني",
            message: resp.data.message || "فشلت عملية الحفظ في الخادم.",
          });
          throw new Error(resp.data.message || "Save failed");
        }
        return resp;
      } catch (err) {
        const errData = err?.response?.data;
        if (errData) {
          const details = errData.details || errData;
          const detailText =
            typeof details === "object"
              ? Object.values(details).flat().filter(Boolean).join(" | ")
              : "";
          this.$alert?.("error", {
            title: errData.message || "تعذر حفظ المركز الامتحاني",
            message: detailText || errData.detail || err.message || "يرجى التحقق من البيانات المدخلة.",
          });
        }
        throw err;
      }
    },
  },
};
</script>
