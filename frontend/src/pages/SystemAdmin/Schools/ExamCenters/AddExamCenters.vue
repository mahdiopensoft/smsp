<template>
  <drawer
    :data="data"
    :getData="getData"
    click="api/academic/exam-centers/"
    :items="items"
  >
    <template v-slot>
      <v-row>
        <custom-text-field
          v-model="data.code"
          label="رمز المركز"
          placeholder="مثال: CTR-001"
          icon="identifier"
          cols="12"
          :rules="[$required]"
        />

        <custom-text-field
          v-model="data.name_ar"
          label="اسم المركز الامتحاني"
          placeholder="يُشتق من المدرسة المستضيفة إذا تُرك فارغاً"
          icon="office-building-marker-outline"
          cols="12"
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
          placeholder="اختر المحافظة"
          label="المحافظة"
          cols="12"
          :add="false"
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
          cols="12"
        />

        <custom-text-field
          :model-value="data.students_capacity"
          label="سعة الطلاب"
          type="number"
          icon="account-group-outline"
          cols="12"
          @update:model-value="(v) => { data.students_capacity = v === '' || v == null ? null : Number(v) }"
        />

        <custom-text-field
          :model-value="data.reserve_capacity"
          label="السعة الاحتياطية"
          type="number"
          icon="account-plus-outline"
          cols="12"
          @update:model-value="(v) => { data.reserve_capacity = v === '' || v == null ? null : Number(v) }"
        />

        <custom-text-field
          :model-value="data.committees_num"
          label="عدد اللجان"
          type="number"
          icon="door-open"
          cols="12"
          @update:model-value="(v) => { data.committees_num = v === '' || v == null ? null : Number(v) }"
        />

        <custom-text-field
          :model-value="data.teacher_committee_capacity"
          label="عدد المراقبين"
          type="number"
          icon="account-supervisor-outline"
          cols="12"
          @update:model-value="(v) => { data.teacher_committee_capacity = v === '' || v == null ? null : Number(v) }"
        />

        <v-col cols="12" class="py-1">
          <div class="d-flex flex-wrap align-center gap-4">
            <v-switch v-model="data.is_active" label="مفعل" color="success" density="compact" hide-details />
            <v-switch v-model="data.is_backup" label="احتياطي" color="warning" density="compact" hide-details />
            <v-switch v-model="data.use_reserve_capacity" label="استخدام الاحتياط" color="primary" density="compact" hide-details />
          </div>
        </v-col>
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
  },
};
</script>
