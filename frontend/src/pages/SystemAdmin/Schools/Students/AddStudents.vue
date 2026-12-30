<template>
  <custom-dialog
    v-model="dialogOpen"
    :title="data?.id ? 'تعديل بيانات طالب' : 'إضافة طالب جديد'"
    width="980"
    height="auto"
  >
    <v-form ref="form" :key="cascadeFormKey" @submit.prevent="handleSubmit">
      <div class="add-student-form">
        <!-- ── نوع المؤسسة التعليمية ── -->
        <div class="form-panel">
          <div class="panel-title"><v-icon size="16" color="primary">mdi-office-building-outline</v-icon><span>نوع المؤسسة التعليمية</span></div>
          <div class="segmented-control sector-segmented w-100" role="tablist" aria-label="نوع المؤسسة التعليمية">
            <button
              type="button"
              class="d-inline-flex align-center justify-center gap-2 flex-grow-1"
              :class="{ active: studentType === 'school' }"
              @click="selectStudentType('school')"
            >
              <v-icon size="20">mdi-school-outline</v-icon>
              <span>المدارس</span>
            </button>
            <button
              type="button"
              class="d-inline-flex align-center justify-center gap-2 flex-grow-1"
              :class="{ active: studentType === 'university' }"
              @click="selectStudentType('university')"
            >
              <v-icon size="20">mdi-town-hall</v-icon>
              <span>الجامعات</span>
            </button>
            <button
              type="button"
              class="d-inline-flex align-center justify-center gap-2 flex-grow-1"
              :class="{ active: studentType === 'institute' }"
              @click="selectStudentType('institute')"
            >
              <v-icon size="20">mdi-certificate-outline</v-icon>
              <span>المعاهد</span>
            </button>
          </div>
        </div>

        <!-- ── 1. البيانات الأساسية والشخصية + صورة الطالب ── -->
        <div class="form-panel">
          <div class="panel-title"><v-icon size="16" color="primary">mdi-account-details-outline</v-icon><span>البيانات الأساسية والشخصية</span></div>
          <div class="personal-section-grid">
            <div class="student-photo-card d-flex flex-column align-center justify-center pa-3 rounded-lg border">
              <custom-image :model-value="studentImageForCore" width="160" height="160" @update:model-value="(val) => { data.student_image = val; }" />
              <span class="text-body-2 font-weight-medium text-high-emphasis mt-2">صورة الطالب</span>
              <span class="text-caption text-medium-emphasis text-center">اضغط للإضافة أو التعديل</span>
            </div>
            <div class="flex-grow-1 min-w-0 d-flex flex-column gap-2">
              <v-row dense>
                <custom-text-field v-model="data.name_ar" label="اسم الطالب كاملاً (عربي)" placeholder="الاسم الرباعي (4 كلمات على الأقل)" icon="format-title" cols="6" hideDetails="auto" :max-length="150" :counter="150" :rules="[$required, $ar_person_name, $wordCount(4), $max_length(150)]" />
                <custom-text-field v-model="data.name_en" label="اسم الطالب (إنجليزي)" placeholder="Full Name in English" icon="alphabetical" cols="6" dir="ltr" hideDetails="auto" :max-length="150" :counter="150" :rules="[$en, $max_length(150)]" />
              </v-row>
              <v-row dense>
                <custom-text-field v-model="data.academic_number" label="الرقم الأكاديمي / رقم القيد" placeholder="مثال: 20261001" icon="card-account-details-outline" type="text" inputmode="numeric" cols="4" hideDetails="auto" :max-length="18" :counter="18" :rules="[digitsOnlyRule, $max_length(18)]" />
                <custom-text-field v-model="data.student_id" label="معرف الطالب / الرقم الوطني" placeholder="مثال: 0101002345" icon="identifier" cols="4" hideDetails="auto" :max-length="50" :counter="50" :rules="[codeFormatRule, $max_length(50)]" />
                <auto-list v-model="data.gender" name="LocalTextOption" :objects="genderChoices" label="الجنس" placeholder="اختر الجنس" cols="4" :add="false" :clearable="false" hideDetails="auto" :rules="[$required]" />
              </v-row>
              <v-row dense>
                <custom-date v-model="data.birthdate" label="تاريخ الميلاد" cols="4" hideDetails="auto" />
                <custom-text-field v-model="data.birth_place" label="مكان الميلاد" placeholder="المدينة / المحافظة" icon="map-marker-outline" cols="4" hideDetails="auto" :max-length="100" :counter="100" :rules="[$ar_text, $max_length(100)]" />
                <custom-text-field v-model="data.religion" label="الديانة" placeholder="الديانة (اختياري)" icon="book-open-variant" cols="4" hideDetails="auto" :max-length="50" :counter="50" :rules="[$ar_person_name, $max_length(50)]" />
              </v-row>
              <v-row dense>
                <auto-list v-model="data.nationality" name="Country" placeholder="اختر الجنسية" label="الجنسية" cols="6" :add="false" hideDetails="auto" />
                <auto-list v-model="data.country" name="Country" placeholder="اختر الدولة" label="الدولة / بلد الإقامة" cols="6" :add="false" hideDetails="auto" :rules="[$required]" />
              </v-row>
            </div>
          </div>
        </div>

        <!-- ── 2. بيانات ولي الأمر وأرقام التواصل (اختياري) ── -->
        <div class="form-panel">
          <div class="panel-title"><v-icon size="16" color="primary">mdi-account-tie-outline</v-icon><span>بيانات ولي الأمر وأرقام التواصل</span><span class="optional-tag">(إضافي / اختياري)</span></div>
          <v-row dense>
            <auto-list v-model="data.guardian" name="Guardian" placeholder="اختر ولي أمر مسجل (اختياري)" label="ولي الأمر المسجل (مرجعي)" cols="4" :add="false" hideDetails="auto" />
            <custom-text-field v-model="data.parent_name" label="اسم ولي الأمر" placeholder="الاسم الكامل لولي الأمر" icon="account-tie-outline" cols="4" hideDetails="auto" :max-length="150" :counter="150" :rules="[$ar_person_name, $max_length(150)]" />
            <custom-text-field v-model="data.parent_relation" label="صلة القرابة" placeholder="أب / أم / أخ / عم..." icon="account-switch-outline" cols="4" hideDetails="auto" :max-length="100" :counter="100" :rules="[$ar_person_name, $max_length(100)]" />
          </v-row>
          <v-row dense class="mt-1">
            <custom-text-field v-model="data.phone_number" label="رقم الهاتف / الجوال" placeholder="05XXXXXXXX" icon="phone-outline" cols="4" dir="ltr" hideDetails="auto" :max-length="15" :counter="15" :rules="[phoneRule, $max_length(15)]" />
            <custom-text-field v-model="data.home_number" label="هاتف المنزل / الثابت" placeholder="01XXXXXX" icon="deskphone" cols="4" dir="ltr" hideDetails="auto" :max-length="15" :counter="15" :rules="[phoneRule, $max_length(15)]" />
            <custom-text-field v-model="data.address" label="العنوان ومحل السكن" placeholder="المدينة - الحي - الشارع" icon="home-outline" cols="4" hideDetails="auto" :max-length="255" :counter="255" :rules="[$max_length(255)]" />
          </v-row>
        </div>

        <!-- ── 3. المؤسسة التعليمية والهيكل الإداري ── -->
        <div class="form-panel">
          <div class="panel-title"><v-icon size="16" color="primary">mdi-domain</v-icon><span>المؤسسة التعليمية والهيكل الإداري</span></div>
          <v-row dense>
            <auto-list v-model="selectedGovernorate" name="Governorate" placeholder="اختر المحافظة" label="المحافظة" :cols="studentType === 'school' ? '4' : '6'" :add="false" hideDetails="auto" :rules="[$required]" :selected-label="data.governorate_name || ''" @update:model-value="onGovernorateChange" />
            <auto-list v-if="studentType === 'school'" v-model="data.directorate" name="Directorate" :param="selectedGovernorate" :placeholder="selectedGovernorate ? 'اختر المديرية التابعة' : 'اختر المحافظة أولاً'" label="المديرية" cols="4" :add="false" :disabled="!selectedGovernorate" hideDetails="auto" :rules="[$required]" :selected-label="data.directorate_name || ''" @update:model-value="onDirectorateChange" />
            <auto-list v-model="data.organization" name="Organization" :param="organizationParam" :placeholder="orgPlaceholder" :label="orgFieldLabel" :cols="studentType === 'school' ? '4' : '6'" :add="false" :disabled="isOrgDisabled" hideDetails="auto" :rules="[$required]" :selected-label="data.organization_name || ''" />
          </v-row>
        </div>

        <!-- ── 4. القيد والتصنيف الأكاديمي ── -->
        <div v-if="studentType === 'school'" class="form-panel">
          <div class="panel-title"><v-icon size="16" color="primary">mdi-school-outline</v-icon><span>القيد والتصنيف الأكاديمي (مدرسي)</span></div>
          <v-row dense>
            <auto-list v-model="selectedStage" name="Stage" placeholder="اختر المرحلة الدراسية" label="المرحلة الدراسية" cols="4" :add="false" hideDetails="auto" :rules="[$required]" :selected-label="data.stage_name || ''" @update:model-value="onStageChange" />
            <auto-list v-model="data.class_track" name="ClassTrackByStage" :param="selectedStage" :placeholder="selectedStage ? 'اختر الصف والمسار' : 'اختر المرحلة أولاً'" label="الصف والمسار الدراسي" cols="4" :add="false" :disabled="!selectedStage" hideDetails="auto" :rules="[$required]" :selected-label="data.class_track_name || ''" />
            <auto-list v-model="data.exam_center" name="ExamCenter" :param="examCenterParam" placeholder="المركز الامتحاني (اختياري)" label="المركز الامتحاني" cols="4" :add="false" hideDetails="auto" :selected-label="data.exam_center_name || ''" />
          </v-row>
        </div>

        <div v-if="studentType === 'university'" class="form-panel">
          <div class="panel-title"><v-icon size="16" color="primary">mdi-town-hall</v-icon><span>القيد والتصنيف الأكاديمي (جامعي)</span></div>
          <v-row dense>
            <auto-list v-model="data.university_college" name="College" placeholder="اختر الكلية الجامعية" label="الكلية الجامعية" cols="3" :add="false" hideDetails="auto" :rules="[$required]" :selected-label="data.university_college_name || ''" @update:model-value="onCollegeChange" />
            <auto-list v-model="data.university_department" name="DepartmentByCollege" :param="data.university_college" :placeholder="data.university_college ? 'اختر القسم الأكاديمي' : 'اختر الكلية أولاً'" label="القسم الأكاديمي" cols="3" :add="false" :disabled="!data.university_college" hideDetails="auto" :rules="[$required]" :selected-label="data.university_department_name || ''" @update:model-value="onDepartmentChange" />
            <auto-list v-model="data.university_specialization" name="Specialization" :param="data.university_department || data.university_college" :placeholder="data.university_department ? 'اختر التخصص والبرنامج' : 'اختر القسم أو الكلية أولاً'" label="التخصص والبرنامج الجامعي" cols="3" :add="false" :disabled="!data.university_department && !data.university_college" hideDetails="auto" :rules="[$required]" :selected-label="data.university_specialization_name || ''" />
            <auto-list v-model="data.university_level" name="EducationalLevels" placeholder="اختر المستوى الدراسي" label="المستوى والدرجة الجامعية" cols="3" :add="false" hideDetails="auto" :rules="[$required]" :selected-label="data.university_level_name || ''" />
          </v-row>
        </div>

        <div v-if="studentType === 'institute'" class="form-panel">
          <div class="panel-title"><v-icon size="16" color="primary">mdi-certificate-outline</v-icon><span>القيد والتصنيف الأكاديمي (معاهد وتدريب)</span></div>
          <v-row dense>
            <auto-list v-model="data.institute_field" name="InstituteField" placeholder="اختر المجال المهني / التقني" label="المجال المهني / التقني" cols="3" :add="false" hideDetails="auto" :rules="[$required]" :selected-label="data.institute_field_name || ''" @update:model-value="onInstituteFieldChange" />
            <auto-list v-model="data.institute_education_system" name="InstituteEducationSystem" :param="data.institute_field" :placeholder="data.institute_field ? 'اختر نظام التعليم' : 'اختر المجال أولاً'" label="نظام التعليم والتدريب" cols="3" :add="false" :disabled="!data.institute_field" hideDetails="auto" :rules="[$required]" :selected-label="data.institute_education_system_name || ''" @update:model-value="onInstituteEducationSystemChange" />
            <auto-list v-model="data.institute_specialization" name="InstituteSpecialization" :param="data.institute_education_system || data.institute_field" :placeholder="data.institute_field ? 'اختر التخصص المهني' : 'اختر المجال أولاً'" label="التخصص المهني / التقني" cols="3" :add="false" :disabled="!data.institute_field" hideDetails="auto" :rules="[$required]" :selected-label="data.institute_specialization_name || ''" />
            <auto-list v-model="data.institute_level" name="InstituteLevel" placeholder="اختر المستوى التدريبي" label="المستوى التدريبي للمعهد" cols="3" :add="false" hideDetails="auto" :rules="[$required]" :selected-label="data.institute_level_name || ''" />
          </v-row>
        </div>

        <!-- ── 5. التسجيل والحساب والتفعيل ── -->
        <div class="form-panel">
          <div class="panel-title"><v-icon size="16" color="primary">mdi-card-account-details-outline</v-icon><span>بيانات التسجيل والحساب</span></div>
          <v-row dense class="align-center">
            <auto-list v-model="data.registration_date" name="AcademicYear" placeholder="سنة التسجيل الأكاديمية" label="سنة التسجيل الأكاديمية" cols="4" :add="false" hideDetails="auto" :rules="[$required]" />
            <custom-text-field v-model="data.plain_password" label="كلمة المرور الأولية (للمزامنة)" placeholder="كلمة مرور الحساب المبدئية" icon="lock-outline" cols="4" hideDetails="auto" :max-length="50" :counter="50" :rules="[$max_length(50)]" />
            <custom-check-box v-model="data.is_active" label="تفعيل سجل الطالب في النظام" cols="4" hide-details />
          </v-row>
          <v-row dense class="mt-1">
            <custom-file v-model="data.registration_form" label="نموذج التسجيل (PDF / صورة)" accept="image/*,.pdf" cols="12" hideDetails="auto" />
          </v-row>
        </div>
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
        :click="() => handleSubmit(false)"
        :loading="saving"
        :disabled="saving"
      />
    </template>
  </custom-dialog>

  <confirm-dialog
    v-model="duplicateConfirmDialog"
    type="warning"
    title="تنبيه: تشابه في اسم الطالب"
    :message="duplicateWarningMessage"
    text_right="استمرار وحفظ الطالب"
    text_left="إلغاء"
    :confirmBtn="confirmDuplicateSubmit"
  />
</template>

<script>
import { createCascadeMixin } from '@/utils/cascadingForm';
import { codeFormatRule, digitsOnlyRule, phoneRule } from '@/utils/screenFieldLimits';

export default {
  name: 'AddStudents',
  mixins: [
    createCascadeMixin({
      prefix: 'student-form',
      fields: [
        'selectedGovernorate',
        'directorate',
        'selectedStage',
        'university_college',
        'university_department',
        'institute_field',
        'institute_education_system',
      ],
    }),
  ],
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
      duplicateConfirmDialog: false,
      duplicateWarningMessage: '',
      studentType: 'school',
      selectedGovernorate: null,
      selectedStage: null,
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
        if (val.is_active === undefined || val.is_active === null) val.is_active = true;
        if (val.gender === undefined || val.gender === null) val.gender = 1;
        if (!val.id && (val.country === undefined || val.country === null)) val.country = 1;
        if (!val.id && (val.nationality === undefined || val.nationality === null)) val.nationality = 1;

        if (val.university_college || val.university_specialization) this.studentType = 'university';
        else if (val.institute_field || val.institute_specialization) this.studentType = 'institute';
        else if (val.class_track || val.stage_id) this.studentType = 'school';
        else if (val.institution_type) this.studentType = val.institution_type;

        this.selectedStage = val.stage_id || null;
        this.selectedGovernorate = val.governorate_id || val.governorate || null;

        this.beginCascadeHydration(val, {
          selectedGovernorate: this.selectedGovernorate,
          selectedStage: this.selectedStage,
        });
      },
    },
  },
  methods: {
    selectStudentType(newType) {
      if (this.studentType === newType) return;
      this.studentType = newType;
      this.onStudentTypeChange(newType);
      this.$nextTick(() => this.$refs.form?.resetValidation());
    },
    onStudentTypeChange(newType) {
      if (this.isHydrating) return;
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
      this.handleCascadeChange('selectedGovernorate', val, ['directorate', 'organization'], (v) => {
        this.selectedGovernorate = v;
      });
    },
    onDirectorateChange(val) {
      this.handleCascadeChange('directorate', val, ['organization']);
    },
    onStageChange(stageVal) {
      this.handleCascadeChange('selectedStage', stageVal, ['class_track'], (v) => {
        this.selectedStage = v;
      });
    },
    onCollegeChange(val) {
      this.handleCascadeChange('university_college', val, ['university_department', 'university_specialization']);
    },
    onDepartmentChange(val) {
      this.handleCascadeChange('university_department', val, ['university_specialization']);
    },
    onInstituteFieldChange(val) {
      this.handleCascadeChange('institute_field', val, ['institute_education_system', 'institute_specialization']);
    },
    onInstituteEducationSystemChange(val) {
      this.handleCascadeChange('institute_education_system', val, ['institute_specialization']);
    },
    handleCancel() {
      if (this.$refs.form) {
        this.$refs.form.resetValidation();
      }
      this.dialogOpen = false;
    },
    digitsOnlyRule,
    codeFormatRule,
    phoneRule,
    buildRequest(ignoreDuplicationWarning = false) {
      const payload = { ...this.data, governorate: this.selectedGovernorate ?? this.data?.governorate ?? null };
      if (payload.academic_number === '' || payload.academic_number === undefined) payload.academic_number = null;
      if (payload.birthdate === '' || payload.birthdate === undefined) payload.birthdate = null;
      if (ignoreDuplicationWarning) {
        payload.ignore_duplication_warning = true;
      } else {
        delete payload.ignore_duplication_warning;
      }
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
      if (!hasFiles) return { body: payload, config: { skipInterceptor: true }, hasFiles: false };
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
      return { body: fd, config: { headers: { 'Content-Type': 'multipart/form-data' }, skipInterceptor: true }, hasFiles: true };
    },
    openDuplicateWarning(errData) {
      const rawMsg = errData?.message || 'يوجد طالب مسجل مسبقاً بنفس الاسم في هذه المؤسسة. هل تريد الاستمرار وإضافته كطالب جديد؟';
      const cleanMsg = String(rawMsg).replace(/^WARNING_DUPLICATE:\s*/i, '').trim();
      const existing = Array.isArray(errData?.existing_students) ? errData.existing_students : [];
      if (existing.length > 0) {
        const preview = existing.slice(0, 3).map((st) => {
          const parts = [st.name_ar];
          if (st.academic_number) parts.push(`رقم القيد: ${st.academic_number}`);
          if (st.birthdate) parts.push(`الميلاد: ${st.birthdate}`);
          return parts.join(' — ');
        });
        this.duplicateWarningMessage = [cleanMsg, ...preview];
      } else {
        this.duplicateWarningMessage = cleanMsg;
      }
      this.duplicateConfirmDialog = true;
    },
    async confirmDuplicateSubmit() {
      await this.handleSubmit(true);
    },
    async handleSubmit(ignoreDuplicationWarning = false) {
      if (this.saving) return;
      const formRef = this.$refs.form;
      if (formRef && !(await formRef.validate()).valid) {
        this.$nextTick(() => {
          const firstErr = formRef.$el?.querySelector?.('.v-input--error');
          firstErr?.scrollIntoView?.({ behavior: 'smooth', block: 'center' });
        });
        return;
      }
      this.saving = true;
      try {
        const { body, config, hasFiles } = this.buildRequest(ignoreDuplicationWarning);
        const isEdit = Boolean(this.data?.id);
        const url = isEdit ? `api/academic/students/${this.data.id}/` : 'api/academic/students/';
        const resp = isEdit
          ? (hasFiles ? await this.$axios.patch(url, body, config) : await this.$axios.put(url, body, config))
          : await this.$axios.post(url, body, config);
        if (resp?.data?.code === 'WARNING_DUPLICATE' || resp?.data?.requires_confirmation) {
          this.openDuplicateWarning(resp.data);
          return;
        }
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
        const status = err?.response?.status;
        const errData = err?.response?.data;
        if (status === 409 && (errData?.code === 'WARNING_DUPLICATE' || errData?.requires_confirmation)) {
          this.openDuplicateWarning(errData);
          return;
        }
        const detailErrors = errData?.details && typeof errData.details === 'object'
          ? Object.values(errData.details).flat().filter(Boolean).join(' | ')
          : null;
        const msg = detailErrors || errData?.message || errData?.detail || (errData && typeof errData === 'object' ? Object.values(errData).flat().join(' | ') : null) || err?.message || 'حدث خطأ أثناء حفظ بيانات الطالب.';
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
.min-w-0 { min-width: 0; }
.segmented-control {
  display: flex;
  flex-wrap: wrap;
  background: rgb(var(--v-theme-background));
  border: 1px solid rgba(var(--v-border-color), 0.14);
  padding: 4px;
  border-radius: 10px;
  gap: 4px;
}
.segmented-control button {
  border: 1px solid transparent;
  background: transparent;
  padding: 8px 18px;
  font-size: 0.88rem;
  font-weight: 700;
  color: rgba(var(--v-theme-on-surface), 0.68);
  border-radius: 7px;
  cursor: pointer;
  transition: background-color 0.18s ease, color 0.18s ease, border-color 0.18s ease, box-shadow 0.18s ease;
}
.segmented-control button:not(.active):hover {
  color: rgb(var(--v-theme-on-surface));
  background: rgba(var(--v-theme-on-surface), 0.04);
}
.segmented-control button.active {
  background: rgb(var(--v-theme-surface));
  color: rgb(var(--v-theme-primary));
  border-color: rgba(var(--v-theme-primary), 0.18);
  box-shadow: 0 1px 4px rgba(15, 23, 42, 0.08);
}
.add-student-form {
  padding: 4px 6px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.form-panel {
  padding: 12px;
  border-radius: 6px;
  border: 1px solid rgba(var(--v-border-color), var(--v-border-opacity, 0.14));
  background-color: rgb(var(--v-theme-surface));
}
.panel-title {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12.5px;
  font-weight: 700;
  color: rgb(var(--v-theme-on-surface));
  margin-bottom: 8px;
}
.optional-tag {
  font-size: 11px;
  font-weight: 500;
  color: rgba(var(--v-theme-on-surface), 0.55);
}
.personal-section-grid {
  display: flex;
  align-items: stretch;
  gap: 12px;
}
.student-photo-card {
  width: 184px;
  flex-shrink: 0;
  background: rgba(var(--v-theme-on-surface), 0.02);
}
.student-photo-card :deep(.main-image .v-img__img) { object-fit: contain !important; background: rgb(var(--v-theme-surface)); }
@media (max-width: 760px) {
  .personal-section-grid { flex-direction: column; align-items: center; }
  .student-photo-card { width: 100%; }
}
</style>
