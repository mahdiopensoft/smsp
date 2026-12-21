<template>
  <custom-dialog
    v-model="dialogOpen"
    :title="data?.id ? 'تعديل بيانات طالب' : 'إضافة طالب جديد'"
    width="1240"
    height="auto"
  >
    <v-form ref="form" @submit.prevent="handleSubmit">
      <div class="add-student-form">
        <!-- ── نوع المؤسسة التعليمية (عرض كامل مستقل) ── -->
        <div class="mb-3">
          <div class="text-caption text-medium-emphasis mb-2 d-flex align-center gap-1">
            <v-icon size="15" color="secondary">mdi-office-building-outline</v-icon>
            <span>نوع المؤسسة التعليمية</span>
          </div>
          <v-btn-toggle
            v-model="studentType"
            mandatory
            color="primary"
            variant="outlined"
            density="compact"
            rounded="lg"
            class="w-100 d-flex"
            @update:model-value="onStudentTypeChange"
          >
            <v-btn value="school" class="flex-grow-1" size="small" prepend-icon="mdi-school-outline">
              تعليم مدرسي
            </v-btn>
            <v-btn value="university" class="flex-grow-1" size="small" prepend-icon="mdi-domain">
              تعليم جامعي
            </v-btn>
            <v-btn value="institute" class="flex-grow-1" size="small" prepend-icon="mdi-tools">
              معاهد وتدريب مهني
            </v-btn>
          </v-btn-toggle>
        </div>

        <v-divider class="my-3" />

        <!-- ── 1. البيانات الأساسية والشخصية + بطاقة صورة الطالب ── -->
        <div class="section-heading d-flex align-center gap-2 mb-3">
          <v-icon size="18" color="primary">mdi-account-details-outline</v-icon>
          <span class="text-body-2 font-weight-bold">البيانات الأساسية والشخصية</span>
        </div>

        <div class="personal-section-grid mb-2">
          <!-- بطاقة صورة الطالب (مستقلة وبحجم واضح) -->
          <div class="student-photo-card d-flex flex-column align-center justify-center pa-3 rounded-lg border">
            <custom-image
              :model-value="studentImageForCore"
              width="172"
              height="172"
              @update:model-value="(val) => { data.student_image = val; }"
            />
            <span class="text-body-2 font-weight-medium text-high-emphasis mt-2">صورة الطالب</span>
            <span class="text-caption text-medium-emphasis text-center">اضغط للإضافة أو التعديل</span>
          </div>

          <!-- حقول البيانات الشخصية -->
          <v-row dense class="flex-grow-1 my-0">
          <custom-text-field
            v-model="data.name_ar"
            label="اسم الطالب كاملاً (عربي)"
            placeholder="الاسم الرباعي أو الثلاثي"
            icon="format-title"
            cols="4"
            hideDetails="auto"
            :rules="[$required]"
          />

          <custom-text-field
            v-model="data.name_en"
            label="اسم الطالب (إنجليزي)"
            placeholder="Full Name in English"
            icon="alphabetical"
            cols="4"
            dir="ltr"
            hideDetails="auto"
          />

          <custom-text-field
            v-model="data.academic_number"
            label="الرقم الأكاديمي / رقم القيد"
            placeholder="مثال: 20261001"
            icon="card-account-details-outline"
            type="number"
            cols="4"
            hideDetails="auto"
          />

          <custom-text-field
            v-model="data.student_id"
            label="معرف الطالب / الرقم الوطني"
            placeholder="مثال: 0101002345"
            icon="identifier"
            cols="4"
            hideDetails="auto"
          />

          <auto-list
            v-model="data.gender"
            name="LocalTextOption"
            :objects="genderChoices"
            label="الجنس"
            placeholder="اختر الجنس"
            cols="4"
            :add="false"
            :clearable="false"
            hideDetails="auto"
            :rules="[$required]"
          />

          <custom-date
            v-model="data.birthdate"
            label="تاريخ الميلاد"
            cols="4"
            hideDetails="auto"
          />

          <custom-text-field
            v-model="data.birth_place"
            label="مكان الميلاد"
            placeholder="المدينة / المحافظة"
            icon="map-marker-outline"
            cols="4"
            hideDetails="auto"
          />

          <auto-list
            v-model="data.religion_fk"
            name="Religion"
            placeholder="اختر الديانة"
            label="الديانة"
            cols="4"
            :add="false"
            hideDetails="auto"
          />

          <auto-list
            v-model="data.nationality"
            name="Country"
            placeholder="اختر الجنسية"
            label="الجنسية"
            cols="4"
            :add="false"
            hideDetails="auto"
          />

          <auto-list
            v-model="data.country"
            name="Country"
            placeholder="اختر الدولة"
            label="الدولة / بلد الإقامة"
            cols="4"
            :add="false"
            hideDetails="auto"
          />

          <auto-list
            v-model="data.classifications"
            name="StudentClassification"
            placeholder="تصنيفات الطالب (اختياري)"
            label="تصنيفات الطالب"
            cols="8"
            multiple
            chips
            :add="false"
            hideDetails="auto"
          />
        </v-row>
        </div>

        <v-divider class="my-2" />

        <!-- ── 2. بيانات ولي الأمر وأرقام التواصل ── -->
        <div class="section-heading d-flex align-center gap-2 mb-2">
          <v-icon size="18" color="primary">mdi-account-tie-outline</v-icon>
          <span class="text-body-2 font-weight-bold">بيانات ولي الأمر وأرقام التواصل</span>
        </div>

        <v-row dense class="mb-2">
          <auto-list
            v-model="data.guardian"
            name="Guardian"
            placeholder="اختر ولي أمر مسجل (اختياري)"
            label="ولي الأمر المسجل (مرجعي)"
            cols="4"
            :add="false"
            hideDetails="auto"
          />

          <custom-text-field
            v-model="data.parent_name"
            label="اسم ولي الأمر"
            placeholder="الاسم الكامل لولي الأمر"
            icon="account-tie-outline"
            cols="4"
            hideDetails="auto"
          />

          <custom-text-field
            v-model="data.parent_relation"
            label="صلة القرابة"
            placeholder="أب / أم / أخ / عم..."
            icon="account-switch-outline"
            cols="4"
            hideDetails="auto"
          />

          <custom-text-field
            v-model="data.phone_number"
            label="رقم الهاتف / الجوال"
            placeholder="05XXXXXXXX"
            icon="phone-outline"
            cols="4"
            dir="ltr"
            hideDetails="auto"
          />

          <custom-text-field
            v-model="data.home_number"
            label="هاتف المنزل / الثابت"
            placeholder="01XXXXXX"
            icon="deskphone"
            cols="4"
            dir="ltr"
            hideDetails="auto"
          />

          <custom-text-field
            v-model="data.address"
            label="العنوان ومحل السكن"
            placeholder="المدينة - الحي - الشارع"
            icon="home-outline"
            cols="4"
            hideDetails="auto"
          />
        </v-row>

        <v-divider class="my-2" />

        <!-- ── 3. المؤسسة التعليمية والهيكل الإداري ── -->
        <div class="section-heading d-flex align-center gap-2 mb-2">
          <v-icon size="18" color="primary">mdi-domain</v-icon>
          <span class="text-body-2 font-weight-bold">المؤسسة التعليمية والهيكل الإداري</span>
        </div>

        <v-row dense class="mb-2">
          <auto-list
            v-model="selectedGovernorate"
            name="Governorate"
            placeholder="اختر المحافظة"
            label="المحافظة"
            :cols="studentType === 'school' ? '4' : '6'"
            :add="false"
            hideDetails="auto"
            @update:model-value="onGovernorateChange"
          />

          <auto-list
            v-if="studentType === 'school'"
            v-model="data.directorate"
            name="Directorate"
            :param="selectedGovernorate"
            :placeholder="selectedGovernorate ? 'اختر المديرية التابعة' : 'اختر المحافظة أولاً'"
            label="المديرية"
            cols="4"
            :add="false"
            :disabled="!selectedGovernorate"
            hideDetails="auto"
            @update:model-value="onDirectorateChange"
          />

          <auto-list
            v-model="data.organization"
            name="Organization"
            :param="organizationParam"
            :placeholder="orgPlaceholder"
            :label="orgFieldLabel"
            :cols="studentType === 'school' ? '4' : '6'"
            :add="false"
            :disabled="isOrgDisabled"
            hideDetails="auto"
          />
        </v-row>

        <v-divider class="my-2" />

        <!-- ── 4. القيد والتصنيف الأكاديمي ── -->
        <template v-if="studentType === 'school'">
          <div class="section-heading d-flex align-center gap-2 mb-2">
            <v-icon size="18" color="primary">mdi-school-outline</v-icon>
            <span class="text-body-2 font-weight-bold">القيد والتصنيف الأكاديمي (مدرسي)</span>
          </div>

          <v-row dense class="mb-2">
            <auto-list
              v-model="selectedStage"
              name="Stage"
              placeholder="اختر المرحلة الدراسية"
              label="المرحلة الدراسية"
              cols="4"
              :add="false"
              hideDetails="auto"
              @update:model-value="onStageChange"
            />

            <auto-list
              v-model="data.class_track"
              name="ClassTrackByStage"
              :param="selectedStage"
              :placeholder="selectedStage ? 'اختر الصف والمسار' : 'اختر المرحلة أولاً'"
              label="الصف والمسار الدراسي"
              cols="4"
              :add="false"
              :disabled="!selectedStage"
              hideDetails="auto"
              :rules="selectedStage ? [$required] : []"
            />

            <auto-list
              v-model="data.exam_center"
              name="ExamCenter"
              :param="examCenterParam"
              placeholder="المركز الامتحاني (اختياري)"
              label="المركز الامتحاني"
              cols="4"
              :add="false"
              hideDetails="auto"
            />
          </v-row>
        </template>

        <template v-if="studentType === 'university'">
          <div class="section-heading d-flex align-center gap-2 mb-2">
            <v-icon size="18" color="primary">mdi-domain</v-icon>
            <span class="text-body-2 font-weight-bold">القيد والتصنيف الأكاديمي (جامعي)</span>
          </div>

          <v-row dense class="mb-2">
            <auto-list
              v-model="data.university_college"
              name="College"
              placeholder="اختر الكلية الجامعية"
              label="الكلية الجامعية"
              cols="3"
              :add="false"
              hideDetails="auto"
              @update:model-value="onCollegeChange"
            />

            <auto-list
              v-model="data.university_department"
              name="DepartmentByCollege"
              :param="data.university_college"
              :placeholder="data.university_college ? 'اختر القسم الأكاديمي' : 'اختر الكلية أولاً'"
              label="القسم الأكاديمي"
              cols="3"
              :add="false"
              :disabled="!data.university_college"
              hideDetails="auto"
              @update:model-value="data.university_specialization = null"
            />

            <auto-list
              v-model="data.university_specialization"
              name="Specialization"
              :param="data.university_department || data.university_college"
              :placeholder="data.university_department ? 'اختر التخصص والبرنامج' : 'اختر القسم أو الكلية أولاً'"
              label="التخصص والبرنامج الجامعي"
              cols="3"
              :add="false"
              :disabled="!data.university_department && !data.university_college"
              hideDetails="auto"
              :rules="(data.university_department || data.university_college) ? [$required] : []"
            />

            <auto-list
              v-model="data.university_level"
              name="EducationalLevels"
              placeholder="اختر المستوى الدراسي"
              label="المستوى والدرجة الجامعية"
              cols="3"
              :add="false"
              hideDetails="auto"
            />
          </v-row>
        </template>

        <template v-if="studentType === 'institute'">
          <div class="section-heading d-flex align-center gap-2 mb-2">
            <v-icon size="18" color="primary">mdi-tools</v-icon>
            <span class="text-body-2 font-weight-bold">القيد والتصنيف الأكاديمي (معاهد وتدريب)</span>
          </div>

          <v-row dense class="mb-2">
            <auto-list
              v-model="data.institute_field"
              name="InstituteField"
              placeholder="اختر المجال المهني / التقني"
              label="المجال المهني / التقني"
              cols="3"
              :add="false"
              hideDetails="auto"
              @update:model-value="onInstituteFieldChange"
            />

            <auto-list
              v-model="data.institute_education_system"
              name="InstituteEducationSystem"
              :param="data.institute_field"
              :placeholder="data.institute_field ? 'اختر نظام التعليم' : 'اختر المجال أولاً'"
              label="نظام التعليم والتدريب"
              cols="3"
              :add="false"
              :disabled="!data.institute_field"
              hideDetails="auto"
            />

            <auto-list
              v-model="data.institute_specialization"
              name="InstituteSpecialization"
              :param="data.institute_education_system || data.institute_field"
              :placeholder="data.institute_field ? 'اختر التخصص المهني' : 'اختر المجال أولاً'"
              label="التخصص المهني / التقني"
              cols="3"
              :add="false"
              :disabled="!data.institute_field"
              hideDetails="auto"
            />

            <auto-list
              v-model="data.institute_level"
              name="InstituteLevel"
              placeholder="اختر المستوى التدريبي"
              label="المستوى التدريبي للمعهد"
              cols="3"
              :add="false"
              hideDetails="auto"
            />
          </v-row>
        </template>

        <v-divider class="my-2" />

        <!-- ── 5. التسجيل والحساب والتفعيل ── -->
        <div class="section-heading d-flex align-center gap-2 mb-2">
          <v-icon size="18" color="primary">mdi-card-account-details-outline</v-icon>
          <span class="text-body-2 font-weight-bold">بيانات التسجيل والحساب</span>
        </div>

        <v-row dense class="align-start">
          <auto-list v-model="data.registration_date" name="AcademicYear" placeholder="سنة التسجيل الأكاديمية" label="سنة التسجيل الأكاديمية" cols="4" :add="false" hideDetails="auto" />
          <custom-text-field v-model="data.plain_password" label="كلمة المرور الأولية (للمزامنة)" placeholder="كلمة مرور الحساب المبدئية" icon="lock-outline" cols="4" hideDetails="auto" />
          <custom-check-box v-model="data.is_active" label="تفعيل سجل الطالب في النظام" cols="4" />
          <custom-file v-model="data.registration_form" label="نموذج التسجيل (PDF / صورة)" accept="image/*,.pdf" cols="12" hideDetails="auto" />
        </v-row>
      </div>
    </v-form>

    <template #actions>
      <custom-btn
        type="cancel"
        :click="handleCancel"
        :disabled="saving"
        elevation="0"
      />
      <custom-btn
        :type="data?.id ? 'update' : 'save'"
        :color="data?.id ? 'warning' : 'primary'"
        :click="handleSubmit"
        :loading="saving"
        :disabled="saving"
      />
    </template>
  </custom-dialog>
</template>

<script>
export default {
  name: 'AddStudents',
  props: {
    modelValue: {
      type: Boolean,
      default: false,
    },
    data: {
      type: Object,
      default: () => ({}),
    },
    items: [Array, Object],
    getData: Function,
  },
  emits: ['update:modelValue', 'after-post', 'after-put'],
  data() {
    return {
      saving: false,
      studentType: 'school',
      selectedGovernorate: null,
      selectedStage: null,
      isInitializing: false,
      prevGovernorate: null,
      prevDirectorate: null,
      prevStage: null,
      genderChoices: [
        { id: 1, name: 'ذكر', text: 'ذكر', value: 1 },
        { id: 2, name: 'أنثى', text: 'أنثى', value: 2 },
      ],
    };
  },
  computed: {
    dialogOpen: {
      get() {
        return this.modelValue;
      },
      set(val) {
        this.$emit('update:modelValue', val);
      },
    },
    studentImageForCore() {
      const val = this.data?.student_image;
      if (!val) return null;
      if (val instanceof File) return val;
      if (Array.isArray(val)) return val[0] || null;
      if (typeof val === 'string') {
        if (val.startsWith('http://') || val.startsWith('https://')) {
          try {
            return new URL(val).pathname;
          } catch (e) {
            return val;
          }
        }
        return val;
      }
      return null;
    },
    isOrgDisabled() {
      if (this.studentType === 'school') {
        return !this.selectedGovernorate || !this.data.directorate;
      }
      return !this.selectedGovernorate;
    },
    orgFieldLabel() {
      if (this.studentType === 'university') return 'الكلية / الجامعة التابعة لها';
      if (this.studentType === 'institute') return 'المعهد / المركز المهني التابع له';
      return 'المدرسة التابع لها';
    },
    orgPlaceholder() {
      if (this.studentType === 'university') {
        return this.selectedGovernorate ? 'اختر الكلية / الجامعة' : 'اختر المحافظة أولاً...';
      }
      if (this.studentType === 'institute') {
        return this.selectedGovernorate ? 'اختر المعهد / المركز' : 'اختر المحافظة أولاً...';
      }
      if (!this.selectedGovernorate) return 'اختر المحافظة أولاً...';
      if (!this.data.directorate) return 'اختر المديرية أولاً...';
      return 'اختر المدرسة';
    },
    organizationParam() {
      return {
        institution_type: this.studentType,
        governorate: this.selectedGovernorate || undefined,
        directorate: this.studentType === 'school' ? (this.data.directorate || undefined) : undefined,
      };
    },
    examCenterParam() {
      return {
        governorate: this.selectedGovernorate || undefined,
        directorate: this.data.directorate || undefined,
      };
    },
  },
  watch: {
    data: {
      immediate: true,
      handler(val) {
        if (!val || !Object.keys(val).length) {
          this.selectedGovernorate = null;
          this.selectedStage = null;
          return;
        }
        this.isInitializing = true;
        if (val.is_active === undefined || val.is_active === null) val.is_active = true;
        if (val.gender === undefined || val.gender === null) val.gender = 1;
        if (val.classifications === undefined || val.classifications === null) val.classifications = [];

        if (val.university_college || val.university_specialization) this.studentType = 'university';
        else if (val.institute_field || val.institute_specialization) this.studentType = 'institute';
        else if (val.class_track || val.stage_id) this.studentType = 'school';
        else if (val.institution_type) this.studentType = val.institution_type;

        if (val.stage_id) this.selectedStage = val.stage_id;
        if (val.governorate_id) this.selectedGovernorate = val.governorate_id;

        this.prevGovernorate = val.governorate_id || null;
        this.prevDirectorate = val.directorate || null;
        this.prevStage = val.stage_id || null;

        this.$nextTick(() => {
          this.isInitializing = false;
        });
      },
    },
  },
  methods: {
    onStudentTypeChange(newType) {
      if (this.isInitializing) return;
      this.data.organization = null;
      if (newType !== 'school') this.data.directorate = null;
      if (newType !== 'school') {
        this.data.class_track = null;
        this.data.exam_center = null;
        this.selectedStage = null;
      }
      if (newType !== 'university') {
        this.data.university_college = null;
        this.data.university_department = null;
        this.data.university_specialization = null;
        this.data.university_level = null;
      }
      if (newType !== 'institute') {
        this.data.institute_field = null;
        this.data.institute_education_system = null;
        this.data.institute_specialization = null;
        this.data.institute_level = null;
      }
    },
    onGovernorateChange(val) {
      if (this.isInitializing || this.prevGovernorate === val) return;
      this.prevGovernorate = val;
      this.selectedGovernorate = val;
      this.data.directorate = null;
      this.data.organization = null;
    },
    onDirectorateChange(val) {
      if (this.isInitializing || this.prevDirectorate === val) return;
      this.prevDirectorate = val;
      this.data.organization = null;
    },
    onStageChange(stageVal) {
      if (this.isInitializing || this.prevStage === stageVal) return;
      this.prevStage = stageVal;
      this.selectedStage = stageVal;
      this.data.class_track = null;
    },
    onCollegeChange() {
      if (this.isInitializing) return;
      this.data.university_department = null;
      this.data.university_specialization = null;
    },
    onInstituteFieldChange() {
      if (this.isInitializing) return;
      this.data.institute_education_system = null;
      this.data.institute_specialization = null;
    },
    handleCancel() {
      if (this.$refs.form) {
        this.$refs.form.resetValidation();
      }
      this.dialogOpen = false;
    },
    buildRequest() {
      const payload = { ...this.data };
      if (payload.academic_number === '' || payload.academic_number === undefined) payload.academic_number = null;
      if (payload.birthdate === '' || payload.birthdate === undefined) payload.birthdate = null;
      if (payload.classifications === null || payload.classifications === undefined) payload.classifications = [];
      let hasFiles = false;
      for (const fKey of ['student_image', 'registration_form']) {
        const raw = Array.isArray(payload[fKey]) ? payload[fKey][0] : payload[fKey];
        if (raw instanceof File) {
          payload[fKey] = raw;
          hasFiles = true;
        } else if (typeof raw === 'string' || raw === undefined) {
          delete payload[fKey];
        } else {
          payload[fKey] = raw ?? null;
        }
      }
      if (!hasFiles) return { body: payload, config: undefined, hasFiles: false };
      const fd = new FormData();
      Object.entries(payload).forEach(([k, v]) => {
        if (v === undefined) return;
        if (Array.isArray(v)) {
          v.forEach((item) => {
            if (item !== null && item !== undefined && typeof item !== 'object') fd.append(k, item);
          });
        } else if (v instanceof File) {
          fd.append(k, v);
        } else if (v === null) {
          if (['academic_number', 'birthdate', 'student_image', 'registration_form'].includes(k)) fd.append(k, '');
        } else if (typeof v !== 'object') {
          fd.append(k, v);
        }
      });
      return { body: fd, config: { headers: { 'Content-Type': 'multipart/form-data' } }, hasFiles: true };
    },
    async handleSubmit() {
      if (this.saving) return;
      const formRef = this.$refs.form;
      if (formRef && !(await formRef.validate()).valid) {
        this.$alert?.('warning', { title: 'بيانات ناقصة', message: 'يرجى استكمال الحقول الإلزامية قبل الحفظ.' });
        return;
      }
      this.saving = true;
      try {
        const { body, config, hasFiles } = this.buildRequest();
        const isEdit = Boolean(this.data?.id);
        const url = isEdit ? `api/academic/students/${this.data.id}/` : 'api/academic/students/';
        const resp = isEdit
          ? (hasFiles ? await this.$axios.patch(url, body, config) : await this.$axios.put(url, body, config))
          : await this.$axios.post(url, body, config);
        if (resp?.data?.success === false) {
          this.$alert?.('error', { title: 'تعذر حفظ الطالب', message: resp.data.message || 'فشلت عملية الحفظ في الخادم.' });
          return;
        }
        this.$snack?.(isEdit ? 'update' : 'add');
        this.dialogOpen = false;
        if (formRef) formRef.resetValidation();
        if (this.getData) this.getData();
        this.$emit(isEdit ? 'after-put' : 'after-post', resp?.data?.data || resp?.data);
      } catch (err) {
        const errData = err?.response?.data;
        const msg = errData?.message || errData?.detail || (errData && typeof errData === 'object' ? Object.values(errData).flat().join(' | ') : null) || err?.message || 'حدث خطأ أثناء حفظ بيانات الطالب.';
        this.$alert?.('error', { title: 'خطأ في الحفظ', message: msg });
      } finally {
        this.saving = false;
      }
    },
  },
};
</script>

<style scoped>
.gap-1 { gap: 4px; }
.gap-2 { gap: 8px; }
.add-student-form {
  max-height: calc(100vh - 220px);
  overflow-y: auto;
  overflow-x: hidden;
  padding-inline: 2px;
}
.personal-section-grid {
  display: flex;
  align-items: stretch;
  gap: 16px;
}
.student-photo-card {
  width: 196px;
  flex-shrink: 0;
  background: rgb(var(--v-theme-background));
}
.student-photo-card :deep(.main-image .v-img__img) { object-fit: contain !important; background: rgb(var(--v-theme-surface)); }
@media (max-width: 760px) {
  .personal-section-grid {
    flex-direction: column;
    align-items: center;
  }
  .student-photo-card {
    width: 100%;
  }
}
</style>
