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
      <v-row>
        <custom-text-field
          v-model="data.code"
          label="رمز المركز"
          placeholder="مثال: CTR-001"
          icon="identifier"
          cols="12" :max-length="50" :counter="50"
          :rules="[$required, $max_length(50)]"
        />

        <custom-text-field
          v-model="data.name_ar"
          label="اسم المركز الامتحاني"
          placeholder="يُشتق من المدرسة المستضيفة إذا تُرك فارغاً"
          icon="office-building-marker-outline"
          cols="12" :max-length="150" :counter="150" :rules="[$max_length(150)]"
        />

        <auto-list
          v-model="data.academic_year"
          name="AcademicYear"
          placeholder="اختر العام الدراسي"
          label="العام الدراسي"
          cols="12"
          :add="false"
          :rules="[$required]"
        />

        <auto-list
          v-model="data.governorate"
          name="Governorate"
          placeholder="اختر المحافظة لتحديد المدرسة"
          label="المحافظة"
          cols="12"
          :add="false"
          :rules="[$required]"
          @update:model-value="onGovernorateChange"
        />

        <auto-list
          :key="`dir-${data?.id || 'new'}`"
          v-model="data.directorate"
          name="Directorate"
          :param="data.governorate"
          :placeholder="data.governorate ? 'اختر المديرية' : 'اختر المحافظة أولاً'"
          label="المديرية"
          cols="12"
          :add="false"
          :disabled="!data.governorate"
          @update:model-value="onDirectorateChange"
        />

        <auto-list
          :key="`org-${data?.id || 'new'}`"
          v-model="data.organization"
          name="Organization"
          :param="organizationParam"
          :placeholder="!data.governorate ? 'اختر المحافظة أولاً' : 'اختر المدرسة المستضيفة'"
          label="المدرسة المستضيفة / مقر المركز"
          cols="12"
          :add="false"
          :disabled="!data.governorate"
          :rules="[$required]"
        />

        <custom-text-field
          v-model="data.manager_name"
          label="اسم مدير المركز"
          placeholder="الاسم الكامل لمدير المركز"
          icon="account-tie-outline"
          cols="12" :max-length="150" :counter="150" :rules="[$max_length(150)]"
        />

        <custom-text-field
          :model-value="data.students_capacity"
          label="سعة الطلاب"
          type="number"
          min="0"
          max="50000"
          :rules="[v => v === null || v === '' || (Number(v) >= 0 && Number(v) <= 50000) || 'سعة الطلاب يجب أن تكون بين 0 و 50000']"
          icon="account-group-outline"
          cols="12"
          @update:model-value="(v) => { data.students_capacity = v === '' || v == null ? null : Number(v) }"
        />

        <custom-text-field
          :model-value="data.reserve_capacity"
          label="السعة الاحتياطية"
          type="number"
          min="0"
          max="10000"
          :rules="[v => v === null || v === '' || (Number(v) >= 0 && Number(v) <= 10000) || 'السعة الاحتياطية يجب أن تكون بين 0 و 10000']"
          icon="account-plus-outline"
          cols="12"
          @update:model-value="(v) => { data.reserve_capacity = v === '' || v == null ? null : Number(v) }"
        />

        <custom-text-field
          :model-value="data.committees_num"
          label="عدد اللجان"
          type="number"
          min="0"
          max="2000"
          :rules="[v => v === null || v === '' || (Number(v) >= 0 && Number(v) <= 2000) || 'عدد اللجان يجب أن يكون بين 0 و 2000']"
          icon="door-open"
          cols="12"
          @update:model-value="(v) => { data.committees_num = v === '' || v == null ? null : Number(v) }"
        />

        <custom-text-field
          :model-value="data.teacher_committee_capacity"
          label="عدد المراقبين"
          type="number"
          min="0"
          max="10000"
          :rules="[v => v === null || v === '' || (Number(v) >= 0 && Number(v) <= 10000) || 'عدد المراقبين يجب أن يكون بين 0 و 10000']"
          icon="account-supervisor-outline"
          cols="12"
          @update:model-value="(v) => { data.teacher_committee_capacity = v === '' || v == null ? null : Number(v) }"
        />

        <custom-check-box v-model="data.is_active" label="مفعل" cols="12" />
        <custom-check-box v-model="data.is_backup" label="احتياطي" cols="12" />
        <custom-check-box v-model="data.use_reserve_capacity" label="استخدام الاحتياط" cols="12" />
      </v-row>
    </template>
  </drawer>
</template>

<script>
export default {
  name: "AddExamCenters",
  props: {
    data: Object,
    items: [Array, Object],
    getData: Function,
  },
  data() {
    return {
      isInitializing: false,
      _prevGovernorate: undefined,
      _prevDirectorate: undefined,
    };
  },
  computed: {
    organizationParam() {
      return {
        institution_type: "school",
        governorate: this.data?.governorate || undefined,
        directorate: this.data?.directorate || undefined,
      };
    },
  },
  watch: {
    data: {
      immediate: true,
      handler(val) {
        if (!val) return;
        this.isInitializing = true;
        if (val.is_active === undefined || val.is_active === null) val.is_active = true;
        if (val.is_backup === undefined || val.is_backup === null) val.is_backup = false;
        if (val.use_reserve_capacity === undefined || val.use_reserve_capacity === null) val.use_reserve_capacity = false;
        this._prevGovernorate = val.governorate ?? null;
        this._prevDirectorate = val.directorate ?? null;
        this.$nextTick(() => {
          this.isInitializing = false;
        });
      },
    },
  },
  methods: {
    onGovernorateChange(val) {
      if (!this.data || this.isInitializing) return;
      if (this._prevGovernorate !== undefined && this._prevGovernorate === val) return;
      this._prevGovernorate = val;
      this.data.directorate = null;
      this.data.organization = null;
    },
    onDirectorateChange(val) {
      if (!this.data || this.isInitializing) return;
      if (this._prevDirectorate !== undefined && this._prevDirectorate === val) return;
      this._prevDirectorate = val;
      this.data.organization = null;
    },
    async saveCenter() {
      const url = "api/academic/exam-centers/";
      const payload = { ...this.data };
      const isEdit = Boolean(payload.id);
      for (const k of ["students_capacity", "reserve_capacity", "committees_num", "teacher_committee_capacity"]) {
        if (payload[k] === "" || payload[k] === undefined) payload[k] = null;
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
